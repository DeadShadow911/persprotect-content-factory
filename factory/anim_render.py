"""Chromium layer rasterizer + ffmpeg compositor. All external work injectable."""
from __future__ import annotations

import concurrent.futures
import base64
import contextlib
import json
import math
import os
import subprocess
import sys
from pathlib import Path

from anim_compile import (HERE, PRESETS, Refusal, cache_keys, digest, file_hash, profiles, read, validate_spec)
from anim_music import loudness_json, track, verify
from core import write_json


def run_ffmpeg(args):
    return subprocess.run(args, check=True, capture_output=True, timeout=600)


def tool_versions(runner=run_ffmpeg):
    return {name: runner([name, '-version']).stdout.decode(errors='replace').splitlines()[0]
            for name in ('ffmpeg', 'ffprobe')}


class ChromiumStates:
    """One browser/context per batch; one page per template/ratio, lazy dependency."""
    def __init__(self, batch, check_music=True):
        self.batch, self.pages = Path(batch), {}
        self.check_music = check_music

    def __enter__(self):
        original_path = list(sys.path)
        project = HERE.parent.parent
        if not (project / 'competitors').exists():
            project = HERE.parent
        sys.path.insert(0, str(project))
        site = project / 'competitors' / '.venv' / 'Lib' / 'site-packages'
        if site.exists():
            sys.path.insert(0, str(site))
        scratch = self.batch / 'scratch'
        scratch.mkdir(exist_ok=True)
        previous = sys.dont_write_bytecode
        sys.dont_write_bytecode = True
        try:
            from playwright.sync_api import sync_playwright
            from competitors.browser import launch_chromium
        finally:
            sys.dont_write_bytecode = previous
            # The parent is only a source of the installed browser dependencies.
            # Leaving it first would make a later plan import production factory
            # instead of this staging copy (different snapshot, same pixels).
            sys.path[:] = original_path
        # The Playwright driver creates its own temporary artifact directory.
        # Set its inherited temp root as well as Chromium's, confined to batch.
        original_temp = {key: os.environ.get(key) for key in ('TEMP', 'TMP')}
        import tempfile
        original_tempdir = tempfile.tempdir  # gettempdir() caches; a cached scratch path would outlive the scratch dir
        try:
            os.environ.update(TEMP=str(scratch), TMP=str(scratch))
            self.pw = sync_playwright().start()
        finally:
            tempfile.tempdir = original_tempdir
            for key, value in original_temp.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
        try:
            self.browser = launch_chromium(self.pw.chromium, headless=True, persistent=str(scratch / 'chromium'),
                                           env={**os.environ, 'TEMP': str(scratch), 'TMP': str(scratch)},
                                           downloads_path=str(scratch / 'downloads'),
                                           device_scale_factor=1,
                                           args=['--disable-background-networking', '--disable-component-update'])
        except Exception:
            self.pw.stop()
            raise
        self.browser.route('**/*', lambda route: route.continue_() if route.request.url.startswith(('file:', 'data:', 'about:')) else route.abort())
        return self

    def __exit__(self, *args):
        self.browser.close()
        self.pw.stop()

    def measure(self, spec):
        """The sole font/image/fit pipeline, shared by planning and rasterization."""
        validate_spec(spec, check_music=self.check_music)
        key = (spec['template']['id'], spec['canvas']['ratio'])
        if key not in self.pages:
            # persistent context (launch_chromium persistent=...) takes no per-page viewport; scale factor is set at launch
            pg = self.browser.new_page()
            pg.set_viewport_size({'width': spec['canvas']['width'], 'height': spec['canvas']['height']})
            pg.goto((HERE / 'presets' / 'anim' / 'templates' / key[0] / 'template.html').as_uri())
            self.pages[key] = pg
        page = self.pages[key]
        payload = json.loads(json.dumps(spec))
        if payload['source']:
            payload['source']['file'] = Path(payload['source']['file']).as_uri()
        if payload['art']:
            from anim_art import record, path
            payload['art_uri'] = path(record(payload['art']['art_id'])).as_uri()
        rules = read(PRESETS/'readability.json')
        from anim_layout import style_tokens
        payload['resolved_style'] = style_tokens(spec)
        payload['font_max_px'] = profiles()['font_profile'][spec['font_profile']]['hook_px']*spec['canvas']['width']/rules['canvas_width']
        page.evaluate('([s,p,r])=>fill(s,p,r)', [payload, profiles(), rules])
        try:
            page.evaluate('()=>fit()')
        except Exception as exc:
            if 'overflow:' in str(exc):
                reason='capacity' if spec['template']['id'] in ('A05','A10','A14','A15','A16') or spec['layout_variant'] in ('message','photo_scenario') else 'overflow'
                raise Refusal(reason, str(exc), 4) from exc
            raise
        page.evaluate("()=>state('all')")
        layout = page.evaluate('(s)=>layout(s)', payload)
        bad=[e['id'] for e in layout['elements'] if e['scrollWidth']>e['clientWidth']+1 or e['scrollHeight']>e['clientHeight']+1]
        if bad:
            raise Refusal('capacity','rendered role overflow at approved size: '+','.join(bad),4)
        from anim_qa import hero_geometry_issues
        issues=hero_geometry_issues(spec,layout)
        if issues:raise Refusal('hero_geometry',issues,4)
        return page, payload, layout

    def still(self, spec, media):
        """Capture the final settled DOM directly: no ffmpeg or video render."""
        from anim_compile import motion_value
        page, payload, layout = self.measure(spec)
        t = spec['canvas']['duration_s'] - 1/spec['canvas']['fps']
        page.evaluate('(t)=>{state("all");atTime(t)}', t)
        final = page.evaluate('(s)=>layout(s)', payload)
        page.screenshot(path=str(media), omit_background=False)
        page.evaluate("()=>{document.body.classList.add('no-text');for(const e of document.querySelectorAll('.layer'))if(e.dataset.group!=='world'&&!e.dataset.group.startsWith('surface:'))e.style.visibility='hidden';}")
        world = page.screenshot(omit_background=True)
        page.evaluate("()=>{for(const e of document.querySelectorAll('.layer'))e.style.visibility=e.dataset.group==='world'||e.dataset.group.startsWith('surface:')?'hidden':'visible';}")
        under = page.screenshot(omit_background=True)
        uris = ['data:image/png;base64,'+base64.b64encode(b).decode('ascii') for b in (world, under)]
        contrasts = page.evaluate('([w,u,e,s])=>measureContrast(w,u,e,s)', [*uris, final['elements'], payload])
        for element, contrast in zip(layout['elements'], contrasts):
            element['contrast'] = contrast
        return dict(layout=layout, final_elements=final['elements'], settled_time_s=t,
                    camera=motion_value(spec['motion'], t, spec['canvas']['duration_s']))

    def __call__(self, spec, dest):
        page, payload, layout = self.measure(spec)
        dest = Path(dest)
        dest.mkdir(parents=True, exist_ok=True)
        raster = {'base': str(dest / 'base.png'), 'sprites': {}, 'layout': layout}
        raster['preview']=str(dest/'all.png')
        page.screenshot(path=raster['preview'],omit_background=True)
        raster['visible_sha256']=file_hash(raster['preview'])
        page.evaluate("()=>state('base')")
        world_bytes = page.screenshot(path=raster['base'], omit_background=True)
        page.evaluate("()=>{state('under');for(const e of document.querySelectorAll('.layer'))if(e.dataset.group!=='world'&&!e.dataset.group.startsWith('surface:'))e.style.visibility='hidden';}")
        contrast_world_bytes = page.screenshot(omit_background=True)
        page.evaluate("()=>{state('under');for(const e of document.querySelectorAll('.layer'))if(e.dataset.group==='world'||e.dataset.group.startsWith('surface:'))e.style.visibility='hidden';}")
        under_bytes = page.screenshot(omit_background=True)
        uris = ['data:image/png;base64,'+base64.b64encode(b).decode('ascii') for b in (contrast_world_bytes,under_bytes)]
        contrasts = page.evaluate('([world,under,e,s])=>measureContrast(world,under,e,s)',
                                  [*uris, layout['elements'], payload])
        if spec['template']['id'] in ('A05','A10'):
            page.evaluate("()=>{state('under');for(const l of currentSpec.layers){const e=document.getElementById(l.id);if(l.motion.preset==='sequential_highlight')e.classList.add('current');if(l.group==='world'||l.group.startsWith('surface:'))e.style.visibility='hidden';}}")
            active_under=page.screenshot(omit_background=True)
            active=page.evaluate('([world,under,e,s])=>measureContrast(world,under,e,s)',
                [uris[0],'data:image/png;base64,'+base64.b64encode(active_under).decode('ascii'),layout['elements'],payload])
            contrasts=[a if a['minimum']<b['minimum'] else b for a,b in zip(contrasts,active)]
        for element, contrast in zip(layout['elements'], contrasts):
            element['contrast'] = contrast
        for layer in spec['layers']:
            if layer['id'] in ('background', 'source', 'art'):
                continue
            x, y, w, h = layout.get('effective_boxes', {}).get(layer['id'],layer['bbox'])
            clip = dict(x=max(0, x-6), y=max(0, y-6), width=min(spec['canvas']['width'], x+w+6)-max(0,x-6),
                        height=min(spec['canvas']['height'], y+h+6)-max(0,y-6))
            path = dest / (layer['id'] + '.png')
            page.evaluate("id=>state('sprite',id)", layer['id'])
            page.screenshot(path=str(path), clip=clip, omit_background=True)
            idle = None
            past = None
            if layer['motion']['preset'] == 'sequential_highlight' and layer.get('ocr') != 'structural':
                idle = dest / (layer['id'] + '_idle.png')
                page.evaluate("id=>document.getElementById(id).classList.remove('current','cumulative')", layer['id'])
                page.screenshot(path=str(idle), clip=clip, omit_background=True)
                if spec['template']['id']=='A05':
                    past=dest/(layer['id']+'_past.png')
                    page.evaluate("id=>document.getElementById(id).classList.add('past')",layer['id'])
                    page.screenshot(path=str(past),clip=clip,omit_background=True)
            raster['sprites'][layer['id']] = dict(file=str(path), idle=str(idle) if idle else None,past=str(past) if past else None,
                                                 bbox=[clip[k] for k in ('x', 'y', 'width', 'height')])
        write_json(dest / 'layout.json', layout)
        write_json(dest / 'raster.json', raster)
        return raster


def measurement_key(spec):
    visual = {k:v for k,v in spec.items() if k not in ('id','variation','qa','audio','music_ref')}
    return digest(dict(policy='capacity-dom/v1', visual=visual,
                       js=file_hash(PRESETS/'template.js'), css=file_hash(PRESETS/'template.css')))


def preflight(specs):
    """No pack is committed if the actual packaged font/DOM cannot fit.

    Scratch is isolated and discarded, no successful-cache claim across changes.
    Tests inject this boundary explicitly; CLI never skips it.
    """
    import tempfile
    root=os.environ.get('FACTORY_SCRATCH') or None
    with tempfile.TemporaryDirectory(prefix='preflight27-',dir=root) as tmp:
        try:
            with ChromiumStates(tmp) as browser:
                return [dict(status='PASS',key=measurement_key(s),layout=browser.measure(s)[2]) for s in specs]
        except (ImportError, OSError) as exc:
            raise Refusal('preflight_unavailable',str(exc),5) from exc


def camera_filter(spec):
    c, m = spec['canvas'], spec['motion']
    width, height, fps, duration = c['width'], c['height'], c['fps'], c['duration_s']
    u = f'min(on/({duration}*{fps}),1)'
    ease = f'(1-cos(PI*{u}))/2'
    kind = m['preset']
    if kind == 'breathe':
        zoom = f"1+{m['amplitude']/2:g}*(1-cos(2*PI*(on/{fps}-{m['phase_s']:g})/{m['period_s']:g}))"
    elif kind == 'push':
        zoom = f"1+{m['to']-1:.8g}*{ease}"
    elif kind == 'drift':
        zoom = f"{1+2*max(abs(m['x']),abs(m['y'])):g}"
    else:
        zoom = '1'
    x, y = 'iw/2-iw/zoom/2', 'ih/2-ih/zoom/2'
    if kind == 'drift':
        x += f"+iw/zoom*{m['x']:g}*(2*{ease}-1)"
        y += f"+ih/zoom*{m['y']:g}*(2*{ease}-1)"
    ss = spec['supersampling']
    return (f"scale={round(width*ss)//2*2}:{round(height*ss)//2*2},"
            f"zoompan=z='{zoom}':x='{x}':y='{y}':d=1:s={width}x{height}:fps={fps}")


def sprite_filter(layer, input_id, spec):
    m = layer['motion']
    kind = m['preset']
    filters = ['format=rgba']
    if kind == 'sequential_highlight':
        index = m['order'].index(layer['id'])
        at = layer.get('reveal_at_s',m['at_s'][index]) if layer.get('ocr')=='structural' else m['at_s'][index]
        if at > 0:
            filters.append(f"fade=t=in:st={at:g}:d={m['fade_s']:g}:alpha=1")
        if layer.get('ocr')!='structural' and not m['retain'] and index+1 < len(m['at_s']):
            filters.append(f"fade=t=out:st={m['at_s'][index+1]:g}:d={m['fade_s']:g}:alpha=1")
    elif kind in ('text_pop', 'text_slide'):
        d = .25 if kind == 'text_pop' else .35
        filters.append(f"fade=t=in:st={m['at_s']:g}:d={d:g}:alpha=1")
        if kind == 'text_pop':
            u = f"max(0,min((t-{m['at_s']:g})/.25,1))"
            filters.append(f"scale=w='iw*(.92+.08*{u})':h='ih*(.92+.08*{u})':eval=frame")
    return f"[{input_id}:v]" + ','.join(filters)


def audio_filter(spec, measured=None):
    a, duration = spec['audio'], spec['canvas']['duration_s']
    filters = [f"atrim=start={a['offset_s']:g}:duration={duration:g}", 'asetpts=PTS-STARTPTS',
               f"afade=t=in:d={a['fade_in_s']:g}",
               f"afade=t=out:st={duration-a['fade_out_s']:g}:d={a['fade_out_s']:g}"]
    norm = 'loudnorm=I=-18:TP=-1.5:LRA=11'
    if measured:
        for field, name in (('input_i','measured_I'),('input_tp','measured_TP'),('input_lra','measured_LRA'),
                            ('input_thresh','measured_thresh'),('target_offset','offset')):
            value = float(measured[field])
            if not math.isfinite(value):
                raise Refusal('audio_measurement')
            norm += f':{name}={value:g}'
        norm += ':linear=true'
    filters.append(norm + ':print_format=json')
    return ','.join(filters)


def build_ffmpeg_args(spec, raster, track):
    """Pure video/composite compiler. track=None emits the reusable silent bitstream."""
    c = spec['canvas']
    args = ['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error']
    graph = []
    def input_png(path):
        index = sum(1 for arg in args if arg == '-i')
        args.extend(['-loop', '1', '-framerate', str(c['fps']), '-i', str(path)])
        return index
    input_png(raster['base'])
    graph.append('[0:v]format=rgba[base]')
    world, pinned = [], []
    for layer in sorted(spec['layers'], key=lambda l: l['z']):
        if layer['id'] not in raster['sprites']:
            continue
        (world if spec['motion_scope'] == 'frame' or layer['group'] == 'world' or layer['group'].startswith('surface:') else pinned).append(layer)
    def overlay(layers, prev, prefix):
        for index, layer in enumerate(layers):
            sprite = raster['sprites'][layer['id']]
            x, y, w, h = sprite['bbox']
            if sprite.get('idle'):
                iid = input_png(sprite['idle'])
                name = f'{prefix}idle{index}'
                enable = ''
                if layer['motion']['preset']=='sequential_highlight':
                    m = layer['motion']
                    at = layer.get('reveal_at_s',m['at_s'][m['order'].index(layer['id'])])
                    enable = f":enable='gte(t,{at:g})'"
                graph.append(f'[{prev}][{iid}:v]overlay=x={x}:y={y}:shortest=1{enable}[{name}]')
                prev = name
            if sprite.get('past') and layer['motion']['preset']=='sequential_highlight':
                m=layer['motion'];idx=m['order'].index(layer['id'])
                if idx+1<len(m['at_s']):
                    iid=input_png(sprite['past']);name=f'{prefix}past{index}'
                    graph.append(f"[{prev}][{iid}:v]overlay=x={x}:y={y}:shortest=1:enable='gte(t,{m['at_s'][idx+1]:g})'[{name}]")
                    prev=name
            iid = input_png(sprite['file'])
            fg, name = f'{prefix}fg{index}', f'{prefix}o{index}'
            active_layer = layer
            if sprite.get('idle'):
                active_layer = dict(layer, motion=dict(layer['motion'], retain=layer.get('highlight_retain',False)))
            graph.append(sprite_filter(active_layer, iid, spec) + '[' + fg + ']')
            xx, yy = str(x), str(y)
            if layer['motion']['preset'] == 'text_pop':
                xx, yy = f'{x}+({w}-overlay_w)/2', f'{y}+({h}-overlay_h)/2'
            elif layer['motion']['preset'] == 'text_slide':
                m = layer['motion']
                yy += f"+{m['offset_px']:g}*pow(1-max(0,min((t-{m['at_s']:g})/.35,1)),3)"
            graph.append(f"[{prev}][{fg}]overlay=x='{xx}':y='{yy}':shortest=1[{name}]")
            prev = name
        return prev
    prev = overlay(world, 'base', 'w')
    graph.append(f'[{prev}]' + camera_filter(spec) + '[camera]')
    prev = overlay(pinned, 'camera', 'p')
    graph.append(f'[{prev}]setsar=1,format=yuv420p[v]')
    if track:
        index = sum(1 for arg in args if arg == '-i')
        args.extend(['-i', str(track['file'])])
        graph.append(f'[{index}:a]' + audio_filter(spec, track.get('measured')) + '[a]')
    args.extend(['-filter_complex', ';'.join(graph), '-map', '[v]'])
    if track:
        args.extend(['-map', '[a]', '-c:a', 'aac', '-ar', '48000', '-ac', '2', '-b:a', '128k'])
    args.extend(['-t', str(c['duration_s']), '-frames:v', str(round(c['duration_s']*c['fps'])),
                 '-r', str(c['fps']), '-c:v', 'libx264', '-crf', '20', '-preset', 'veryfast',
                 '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(raster['output'])])
    return args


def build_mux_args(spec, video, track, output, measured):
    return ['ffmpeg', '-y', '-hide_banner', '-i', str(video), '-i', track['file'],
            '-map', '0:v:0', '-map', '1:a:0', '-af', audio_filter(spec, measured),
            '-c:v', 'copy', '-c:a', 'aac', '-ar', '48000', '-ac', '2', '-b:a', '128k',
            '-t', str(spec['canvas']['duration_s']), '-movflags', '+faststart', str(output)]


def valid_cache(record, key, paths):
    return bool(record and record.get('key') == key and all(Path(p).is_file() and
                record.get('hashes', {}).get(str(p)) == file_hash(p) for p in paths))


def render_batch(batch, only=None, jobs=1, render_states=None, run_ffmpeg=run_ffmpeg, toolchain=None):
    from anim import inside, load_pack
    from anim_qa import layout_qa
    from core import state_lock
    batch = inside(batch)
    pack = load_pack(batch)
    if type(jobs) is not int or not 1 <= jobs <= 8:
        raise Refusal('jobs')
    if only and not set(only) <= {s['id'] for s in pack['specs']}:
        raise Refusal('unknown_only_id')
    toolchain = toolchain or tool_versions(run_ffmpeg)
    with state_lock(batch):
        state_path = batch / 'render.json'
        state = read(state_path) if state_path.exists() else {'raster': {}, 'video': {}, 'mux': {}}
        results, tasks = {}, []
        context = contextlib.nullcontext(render_states) if render_states else ChromiumStates(batch)
        # Resume can skip browser launch completely when all rasters are intact.
        selected = [s for s in pack['specs'] if not only or s['id'] in only]
        reference_only=set()
        if only and pack['specs'][0] not in selected and any(s['variation']['primary_axis'] in ('style_profile','color_profile','layout_variant') for s in selected):
            reference_only.add(pack['specs'][0]['id'])
            selected=[pack['specs'][0]]+selected
        needs_browser = any(not valid_cache(state['raster'].get(cache_keys(s, track(s['audio']['track_id']),toolchain)['raster']),
                          cache_keys(s, track(s['audio']['track_id']),toolchain)['raster'],
                          list(state['raster'].get(cache_keys(s, track(s['audio']['track_id']),toolchain)['raster'],{}).get('hashes',{})))
                            for s in selected)
        if not needs_browser:
            context = contextlib.nullcontext(render_states)
        with context as rasterize:
            for spec in selected:
                validate_spec(spec)
                music = track(spec['audio']['track_id'])
                if verify(music)['status'] != 'PASS':
                    raise Refusal('music_tamper')
                keys = cache_keys(spec, music, toolchain)
                raster_dir = batch / 'raster' / spec['id']
                record = state['raster'].get(keys['raster'])
                if not valid_cache(record, keys['raster'], list((record or {}).get('hashes', {}))):
                    raster = rasterize(spec, raster_dir)
                    files = [raster['base'], str(raster_dir / 'layout.json'), str(raster_dir / 'raster.json')]
                    if raster.get('preview'):files.append(raster['preview'])
                    files += [s[k] for s in raster['sprites'].values() for k in ('file', 'idle','past') if s.get(k)]
                    state['raster'][keys['raster']] = dict(key=keys['raster'], raster=raster,
                                                         hashes={str(p):file_hash(p) for p in files})
                    write_json(state_path, state)
                raster = state['raster'][keys['raster']]['raster']
                if tasks and spec['variation']['primary_axis'] in ('style_profile','color_profile','layout_variant'):
                    base_raster=tasks[0][3]
                    if raster.get('visible_sha256') and raster['visible_sha256']==base_raster.get('visible_sha256'):
                        raise Refusal('no_visual_change', 'identical rendered all-visible pixels', 4)
                # A newly rasterized layer can differ after a browser/toolchain
                # change. Actual raster bytes are video dependencies, too.
                raster_hashes = state['raster'][keys['raster']]['hashes']
                keys['video'] = digest({'visual': keys['video'], 'raster_hashes': raster_hashes})
                keys['mux'] = digest({'mux': keys['mux'], 'video': keys['video']})
                checked = layout_qa(spec, raster['layout'])
                if checked['status'] == 'FAIL':
                    raise Refusal('layout', checked['issues'], 4)
                tasks.append((spec, music, keys, raster))
        tasks=[t for t in tasks if t[0]['id'] not in reference_only]
        # Deduplicate visual keys before scheduling: a music-only variant shares
        # exactly one encode, while different timelines use --jobs workers.
        unique = {task[2]['video']: task for task in tasks}
        def encode(task):
            spec, music, keys, raster = task
            video = batch / 'cache' / (keys['video'] + '.mp4')
            if not valid_cache(state['video'].get(keys['video']), keys['video'], [video]):
                run_ffmpeg(build_ffmpeg_args(spec, dict(raster, output=str(video)), None))
            return keys['video'], dict(key=keys['video'], hashes={str(video):file_hash(video)})
        (batch / 'cache').mkdir(exist_ok=True)
        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
            for key, record in pool.map(encode, unique.values()):
                state['video'][key] = record
                write_json(state_path, state)
        def mux(task):
            spec, music, keys, raster = task
            iid = spec['id']
            output, poster = batch / (iid + '.mp4'), batch / (iid + '.jpg')
            if valid_cache(state['mux'].get(iid), keys['mux'], [output, poster]):
                return iid, 'cached', state['mux'][iid]
            measured = loudness_json(run_ffmpeg(['ffmpeg', '-hide_banner', '-i', music['file'], '-af',
                                                audio_filter(spec), '-f', 'null', '-']))
            run_ffmpeg(build_mux_args(spec, batch / 'cache' / (keys['video'] + '.mp4'), music, output, measured))
            run_ffmpeg(['ffmpeg', '-y', '-v', 'error', '-ss', str((round(spec['canvas']['duration_s']*30)-1)/30),
                        '-i', str(output), '-frames:v', '1', str(poster)])
            return iid, 'rendered', dict(key=keys['mux'], hashes={str(p):file_hash(p) for p in (output, poster)})
        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
            for iid, status, record in pool.map(mux, tasks):
                state['mux'][iid], results[iid] = record, status
                write_json(state_path, state)
        shown=[s for s in pack['specs'] if (batch/(s['id']+'.mp4')).is_file()][:4]
        posters=[]
        for row,time_s in enumerate((0,3,None)):
            for s in shown:
                poster=batch/(s['id']+f'.row{row}.jpg');media=batch/(s['id']+'.mp4')
                key=digest(dict(media=file_hash(media),row=row,sheet_version=2))
                state.setdefault('sheet_frames',{})
                if state['sheet_frames'].get(str(poster))!=dict(key=key,hash=file_hash(poster) if poster.is_file() else None):
                    run_ffmpeg(['ffmpeg','-y','-v','error','-ss',str(time_s if time_s is not None else s['canvas']['duration_s']-1/30),'-i',str(media),'-frames:v','1',str(poster)])
                    state['sheet_frames'][str(poster)]=dict(key=key,hash=file_hash(poster))
                posters.append(poster)
        sheet = batch / 'sheet.jpg'
        sheet_key = {str(p):file_hash(p) for p in posters}
        if posters and (state.get('sheet') != sheet_key or not sheet.exists() or state.get('sheet_sha256') != file_hash(sheet)):
            args = ['ffmpeg', '-y', '-v', 'error']
            graph = []
            for i, poster in enumerate(posters):
                args += ['-i', str(poster)]
                graph.append(f'[{i}:v]scale=270:480:force_original_aspect_ratio=decrease,pad=270:480:(ow-iw)/2:(oh-ih)/2[p{i}]')
            cols=len(shown)
            for row in range(3):
                graph.append(''.join(f'[p{i}]' for i in range(row*cols,(row+1)*cols))+(f'hstack=inputs={cols}[row{row}]' if cols>1 else f'null[row{row}]'))
            graph.append('[row0][row1][row2]vstack=inputs=3[sheet]')
            run_ffmpeg(args + ['-filter_complex', ';'.join(graph), '-map', '[sheet]', '-frames:v', '1', str(sheet)])
            state.update(sheet=sheet_key, sheet_sha256=file_hash(sheet))
            write_json(batch/'sheet.json',dict(rows=['0 s','3 s','final'],columns=[s['id'] for s in shown],source='decoded MP4'))
            write_json(state_path, state)
    return results
