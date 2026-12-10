"""Constant Chromium text layer + independent local ffmpeg background.

All timings belong to the wall-text preset. No legacy anim duration/audio gates
are changed. Dependency injection marks outputs non-live, never production QA.
"""
import base64
import html
import json
import math
from pathlib import Path
import re
import tempfile

from anim_compile import Refusal, digest, file_hash
from core import write_json, state_lock
from wall_text import ROOT, local, preset, fonts, emoji_spans, validate_spec, load_pack


def editorial_parts(text, maximum):
    """Only a complete first sentence may use the handwritten face."""
    end = None
    for candidate in re.finditer(r'[.!?]+[\"\u201d\u2019\)]*(?=\s|$)', text):
        prefix = text[:candidate.end()].rstrip('"”’)')
        # Do not style half of a sentence after a title, initial or abbreviation.
        if candidate.group().startswith('.') and re.search(
                r'\b(?:Mr|Mrs|Ms|Dr|Prof|Sr|Jr|St|vs|etc|[A-Za-z]|(?:[A-Za-z]\.)+[A-Za-z])\.$', prefix, re.I):
            continue
        end = candidate
        break
    if end and len(re.findall(r"[A-Za-z0-9]+(?:['’][A-Za-z]+)*", text[:end.end()])) <= maximum:
        return text[:end.end()], text[end.end():]
    return '', text


def hand_opening(spec, style):
    """The handwritten opening of `editorial`, or ('', text) when the style keeps it off (the default)."""
    if spec['style'] != 'editorial' or not style.get('hand_enabled', False):
        return '', spec['text']
    return editorial_parts(spec['text'], style['hand_sentence_max_words'])


def text_nodes(text):
    spans, pos = [], 0
    for e in emoji_spans(text):
        spans.append(html.escape(text[pos:e['start']]))
        spans.append('<span class="emoji">' + html.escape(e['text']) + '</span>')
        pos = e['end']
    spans.append(html.escape(text[pos:]))
    return ''.join(spans)


def html_document(spec, root=ROOT):
    p = preset(root)
    fs = fonts(p, spec['style'], root)
    faces = ''.join('@font-face{font-family:"' + r['family'] + '";src:url(data:font/ttf;base64,' +
                    base64.b64encode((Path(root) / r['file']).read_bytes()).decode('ascii') + ')}' for r in fs)
    x, y, w, h = spec['zones']['safe_box']
    style = p['styles'][spec['style']]
    font_px = spec.get('font_px') or style['font_px']
    decoration = {
        'shadow': 'text-shadow:0 3px 7px #000,0 1px 3px #000;',
        'outline': '-webkit-text-stroke:3px #000;paint-order:stroke fill;',
        'box': 'background:#080808;border-radius:16px;',
        'editorial': 'text-shadow:0 2px 3px #000;',
    }[spec['style']]
    if spec['style'] == 'shadow':
        opacity, blur = style['backdrop_opacity'], style['backdrop_blur_px']
        decoration += (f'background:rgba(0,0,0,{opacity});border-radius:20px;'
                       f'box-shadow:0 0 calc({blur}px * var(--s)) calc(8px * var(--s)) rgba(0,0,0,{opacity});')
    # Escaped text nodes; no template label, CTA or generated sentence.
    body = text_nodes(spec['text'])
    opening, rest = hand_opening(spec, style)
    if opening:
        body = '<span class="hand">' + text_nodes(opening) + '</span>' + text_nodes(rest)
    return f'''<!doctype html><meta charset="utf-8"><style>
{faces}
*{{box-sizing:border-box}} html,body{{margin:0;width:100%;height:100%;background:transparent;overflow:hidden}}
#stage{{--s:1;width:calc(1080px * var(--s));height:calc(1920px * var(--s));position:relative}}
#safe{{position:absolute;left:calc({x}px * var(--s));top:calc({y}px * var(--s));width:calc({w}px * var(--s));height:calc({h}px * var(--s));display:flex;align-items:{'center' if spec['placement']=='center' else 'flex-start'};padding-top:calc({0 if spec['placement']=='center' else 60}px * var(--s))}}
#paragraph{{margin:0;width:100%;padding:calc(20px * var(--s));font-family:"{fs[0]['family']}";font-size:calc(var(--font-px,{font_px}) * 1px * var(--s));line-height:1.16;text-wrap:pretty;text-align:{spec['align']};color:{style['color']};white-space:normal;overflow-wrap:normal;word-break:normal;{decoration}}}
.hand{{font-family:"hand";display:block}} .emoji{{font-family:"{p.get('emoji_font', {}).get('family', 'sans') if p.get('emoji_font') else 'sans'}"}}
body.mask #paragraph{{background:transparent!important;box-shadow:none!important;text-shadow:none!important;-webkit-text-stroke:0!important;color:white!important}}
body.mask .emoji{{visibility:hidden}}
body.backdrop #paragraph{{text-shadow:none!important;-webkit-text-stroke:0!important;color:transparent!important}}
body.backdrop .emoji{{visibility:hidden}}
body.emoji-only #paragraph{{background:transparent!important;box-shadow:none!important;text-shadow:none!important;-webkit-text-stroke:0!important;color:transparent!important}}
body.emoji-only .emoji{{color:{style['color']}}}
</style><div id="stage"><div id="safe"><p id="paragraph" data-style="{spec['style']}">{body}</p></div></div>'''


MEASURE_JS = r'''() => {
 const e=document.getElementById('paragraph'), scale=innerWidth/1080;
 const rect=r=>[r.x/scale,r.y/scale,r.width/scale,r.height/scale];
 const walker=document.createTreeWalker(e,NodeFilter.SHOW_TEXT), rs=[],runs=[]; let n,offset=0;
 while(n=walker.nextNode()) {
   const parent=n.parentElement, face=getComputedStyle(parent).fontFamily.replace(/["']/g,'').trim();
   runs.push({text:n.textContent,font_family:face,hand:!!parent.closest('.hand')});
   for(let i=0;i<n.textContent.length;i++) {
     if(/\s/.test(n.textContent[i])) continue;
     const r=document.createRange();r.setStart(n,i);r.setEnd(n,i+1);
     for(const b of r.getClientRects()) if(b.width&&b.height)rs.push({box:rect(b),start:offset+i,end:offset+i+1});
   }
   offset+=n.textContent.length;
 }
 const rows=[];
 for(const item of rs){const b=item.box;let row=rows.find(r=>Math.abs(r.box[1]-b[1])<18);if(row){let right=Math.max(row.box[0]+row.box[2],b[0]+b[2]);row.box[0]=Math.min(row.box[0],b[0]);row.box[2]=right-row.box[0];row.box[3]=Math.max(row.box[3],b[3]);row.start=Math.min(row.start,item.start);row.end=Math.max(row.end,item.end);}else rows.push({...item,box:b.slice()});}
 rows.sort((a,b)=>a.box[1]-b.box[1]);
 const er=rect(e.getBoundingClientRect()), cs=getComputedStyle(e);
 const outside=rs.some(({box:b})=>b[0]<er[0]-1||b[0]+b[2]>er[0]+er[2]+1||b[1]<er[1]-1||b[1]+b[3]>er[1]+er[3]+1);
 const hands=[...e.querySelectorAll('.hand')];
 return {width:innerWidth,text:e.textContent,style:e.dataset.style,text_runs:runs,
 hand_opening:{enabled:hands.length>0,text:hands.map(n=>n.textContent).join('')},
 lines:rows.map(r=>r.box),line_texts:rows.map(r=>e.textContent.slice(r.start,r.end).trim()),box:er,font_px:parseFloat(cs.fontSize)/scale,align:cs.textAlign,
 overflow:outside||e.scrollWidth>e.clientWidth+1||e.scrollHeight>e.clientHeight+1,
 emoji:[...e.querySelectorAll('.emoji')].map(n=>({text:n.textContent,box:rect(n.getBoundingClientRect())})),
 fonts_loaded:document.fonts.status==='loaded'};
}'''


def expected_text_runs(spec, p):
    """Expected exact text/faces, independently compared to measured DOM runs."""
    style = p['styles'][spec['style']]
    opening, rest = hand_opening(spec, style)
    chunks = ([(opening, 'hand', True)] if opening else []) + [
        (rest, p['fonts'][style['fonts'][0]]['family'], False)]
    runs = []
    for text, family, hand in chunks:
        pos = 0
        for emoji in emoji_spans(text):
            if emoji['start'] > pos:
                runs.append(dict(text=text[pos:emoji['start']], font_family=family, hand=hand))
            runs.append(dict(text=emoji['text'], font_family=(p.get('emoji_font') or {}).get('family', 'sans'), hand=hand))
            pos = emoji['end']
        if pos < len(text):
            runs.append(dict(text=text[pos:], font_family=family, hand=hand))
    return runs


def layout_issues(spec, layout, root=ROOT):
    p = preset(root)
    issues = []
    if set(layout) != {'desktop', 'mobile'}:
        return ['desktop_and_mobile_dom_required']
    for name, size in (('desktop', 1080), ('mobile', p['mobile_width'])):
        row = layout[name]
        if row.get('width') != size or not row.get('fonts_loaded'):
            issues.append('font_or_viewport_unverified')
        if row.get('text') != spec['text']:
            issues.append('dom_text_changed')
        if row.get('style') != spec['style']:
            issues.append('dom_style_mismatch')
        opening, _ = hand_opening(spec, p['styles'][spec['style']])
        if row.get('hand_opening') != dict(enabled=bool(opening), text=opening):
            issues.append('dom_hand_opening_mismatch')
        if row.get('text_runs') != expected_text_runs(spec, p):
            issues.append('dom_text_font_mismatch')
        nominal, measured = row.get('nominal_font_px', 0), row.get('font_px', 0)
        if (row.get('overflow') or not p['visual_lines'][0] <= len(row.get('lines', [])) <= p['visual_lines'][1] or
                not p['min_font_px'] <= nominal <= p['styles'][spec['style']]['font_px']):
            issues.append('paragraph_overflow')
        if not math.isfinite(measured) or abs(measured-nominal) > p['font_measurement_tolerance_px']:
            issues.append('font_measurement_mismatch')
        if spec.get('font_px') is not None and nominal != spec['font_px']:
            issues.append('pack_font_mismatch')
        if row.get('align') != spec['align']:
            issues.append('paragraph_alignment_changed')
        if (len(row.get('line_texts', [])) != len(row.get('lines', [])) or
                ' '.join(' '.join(row.get('line_texts', [])).split()) != ' '.join(spec['text'].split())):
            issues.append('dom_line_text_changed')
        sx, sy, sw, sh = spec['zones']['safe_box']
        for x, y, w, h in [row['box'], *row['lines']]:
            if x < sx-1 or y < sy-1 or x+w > sx+sw+1 or y+h > sy+sh+1:
                issues.append('platform_zone_overlap')
        if [e['text'] for e in row.get('emoji', [])] != [e['text'] for e in emoji_spans(spec['text'])]:
            issues.append('emoji_missing')
        bg = spec['background']
        if bg.get('protected_roi'):
            from anim_compile import motion_value
            def inside(a, b):
                return a[0]>=b[0] and a[1]>=b[1] and a[0]+a[2]<=b[0]+b[2] and a[1]+a[3]<=b[1]+b[3]
            for fraction in p['sample_fractions']:
                m = motion_value(spec['motion'], spec['canvas']['duration_s']*fraction, spec['canvas']['duration_s'])
                def mapped(roi):
                    rx,ry,rw,rh=roi;z=m['scale']
                    return [(rx-.5-m['x'])*1080*z+540,(ry-.5-m['y'])*1920*z+960,rw*1080*z,rh*1920*z]
                protected = mapped(bg['protected_roi'])
                if not inside(protected,[0,0,1080,1920]):
                    issues.append('art_protected_region_cropped')
                if bg['role']=='surface' and not inside(row['box'],protected):
                    issues.append('art_surface_text_outside')
                if bg['role']=='hero' and (not bg.get('negative_space_roi') or not inside(row['box'],mapped(bg['negative_space_roi']))):
                    issues.append('art_hero_text_outside_negative_space')
    if layout['desktop'].get('nominal_font_px') != layout['mobile'].get('nominal_font_px'):
        issues.append('pack_font_mismatch')
    return sorted(set(issues))


def measure_layout(page, size, p):
    page.evaluate('(s)=>document.getElementById("stage").style.setProperty("--font-px",s)', size)
    layout = {}
    for name, width in (('desktop', 1080), ('mobile', p['mobile_width'])):
        page.set_viewport_size(dict(width=width, height=round(1920*width/1080)))
        page.evaluate('(s)=>document.getElementById("stage").style.setProperty("--s",s)', width/1080)
        layout[name] = dict(page.evaluate(MEASURE_JS), nominal_font_px=size)
    return layout


def fit_layout(page, spec, root=ROOT):
    """Descending integer sizes: one chosen size must fit BOTH viewports."""
    p = preset(root)
    attempts = []
    sizes = ([spec['font_px']] if spec.get('font_px') is not None else
             range(math.floor(p['styles'][spec['style']]['font_px']), math.ceil(p['min_font_px'])-1, -1))
    for size in sizes:
        layout = measure_layout(page, size, p)
        issues = layout_issues(spec, layout, root)
        attempts.append(dict(font_px=size, issues=issues))
        if not issues:
            for row in layout.values():
                row['font_fit_attempts'] = attempts
            return layout
    raise Refusal('paragraph_overflow' if 'paragraph_overflow' in issues else 'layout_invalid', attempts)


def fit_pack_layout(pages, specs, root=ROOT):
    """Largest single nominal size accepted by every text and BOTH viewports."""
    p = preset(root)
    if len(pages) != len(specs) or not specs:
        raise Refusal('pack_size')
    attempts = []
    maximum = min(p['styles'][s['style']]['font_px'] for s in specs)
    for size in range(math.floor(maximum), math.ceil(p['min_font_px'])-1, -1):
        layouts = [measure_layout(page, size, p) for page in pages]
        issues = {s['id']: layout_issues(dict(s, font_px=size), row, root) for s, row in zip(specs, layouts)}
        attempts.append(dict(font_px=size, issues=issues))
        if not any(issues.values()):
            return size
    raise Refusal('paragraph_overflow', attempts)


def rasterize(browser, spec, dest, root=ROOT):
    validate_spec(spec, root)
    dest = local(dest)
    dest.mkdir(parents=True, exist_ok=True)
    p = preset(root)
    page = browser.new_page()
    try:
        page.set_viewport_size(dict(width=1080, height=1920))
        page.set_content(html_document(spec, root))
        page.evaluate('async()=>{await document.fonts.ready}')
        layout = fit_layout(page, spec, root)
        page.set_viewport_size(dict(width=1080, height=1920))
        page.evaluate('()=>document.getElementById("stage").style.setProperty("--s",1)')
        page.screenshot(path=str(dest/'layer.png'), omit_background=True)
        page.evaluate('()=>document.body.classList.add("backdrop")')
        page.screenshot(path=str(dest/'backdrop.png'), omit_background=True)
        page.evaluate('()=>{document.body.classList.remove("backdrop");document.body.classList.add("mask")}')
        page.screenshot(path=str(dest/'glyph-mask.png'), omit_background=True)
        page.evaluate('()=>{document.body.classList.remove("mask");document.body.classList.add("emoji-only")}')
        page.screenshot(path=str(dest/'emoji-mask.png'), omit_background=True)
        # Verify custom emoji glyphs against an explicit font-render probe. A
        # missing glyph (same pixels as U+FFFD) is a refusal, even if DOM has text.
        for e in layout['desktop']['emoji']:
            probe = page.evaluate('''(s)=>{const c=document.createElement('canvas');c.width=160;c.height=160;const x=c.getContext('2d');x.font='80px "'+s.family+'"';x.fillText(s.text,10,100);const a=c.toDataURL();x.clearRect(0,0,160,160);x.fillText('\ufffd',10,100);return {valid:a!==c.toDataURL(),png:a.split(',')[1]}}''',
                                  dict(text=e['text'], family=p['emoji_font']['family']))
            import hashlib
            if not probe['valid'] or hashlib.sha256(base64.b64decode(probe['png'])).hexdigest() != p['emoji_font']['verified_glyphs'][e['text']]:
                raise Refusal('emoji_glyph_missing')
        write_json(dest/'layout.json', layout)
        return layout
    finally:
        page.close()


def preflight(specs, root=ROOT):
    from anim_render import ChromiumStates
    scratch = local(Path(root) / '.tmp')
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='wall-preflight-', dir=scratch) as tmp:
        with ChromiumStates(tmp, check_music=False) as browser:
            pages = []
            try:
                for s in specs:
                    page = browser.browser.new_page()
                    pages.append(page)
                    page.set_viewport_size(dict(width=1080, height=1920))
                    page.set_content(html_document(s, root))
                    page.evaluate('async()=>{await document.fonts.ready}')
                size = fit_pack_layout(pages, specs, root)
            finally:
                for page in pages:
                    page.close()
            for s in specs:
                rasterize(browser.browser, dict(s, font_px=size), Path(tmp)/s['id'], root)
    return size


def background_args(spec, output):
    from anim_render import camera_filter
    c, bg = spec['canvas'], spec['background']
    args = ['ffmpeg', '-hide_banner', '-v', 'error', '-y']
    if bg['kind'] == 'image':
        args += ['-loop', '1', '-framerate', str(c['fps']), '-i', bg['file']]
        filters = camera_filter(dict(spec, supersampling=1.5))
    else:
        if bg['repeat'] == 'loop':
            args += ['-stream_loop', '-1']
        args += ['-i', bg['file']]
        filters = f"fps={c['fps']},scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1"
        if bg['repeat'] == 'pingpong':
            # Decode one short source forward/backward then loop those frames;
            # no tpad/clone freeze and no source audio in either direction.
            count = max(1, round(bg['metadata']['duration_s']*c['fps']))
            filters += f',split[f][r];[r]reverse[rev];[f][rev]concat=n=2:v=1:a=0,loop=loop=-1:size={2*count}:start=0,setpts=N/({c["fps"]}*TB)'
    args += ['-filter_complex', filters + '[bg]', '-map', '[bg]', '-t', str(c['duration_s']), '-an',
             '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', str(c['fps']),
             '-movflags', '+faststart', str(output)]
    return args


def composite_args(spec, folder, root=ROOT):
    folder = Path(folder)
    darken = preset(root)['styles'][spec['style']]['darken']
    c = spec['canvas']
    return ['ffmpeg', '-hide_banner', '-v', 'error', '-y', '-i', str(folder/'background.mp4'),
            '-loop', '1', '-framerate', str(c['fps']), '-i', str(folder/'layer.png'),
            '-filter_complex', f'[0:v]drawbox=x=0:y=0:w=iw:h=ih:color=black@{darken}:t=fill[bg];[bg][1:v]overlay=0:0:shortest=1,setsar=1[v]',
            '-map', '[v]', '-an', '-t', str(c['duration_s']), '-r', str(c['fps']), '-c:v', 'libx264',
            '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(folder/'output.mp4')]


def render_batch(batch, root=ROOT, rasterizer=None, runner=None):
    from anim_render import ChromiumStates, run_ffmpeg
    b = local(batch)
    data = load_pack(b, root)
    if any(s.get('font_px') is None for s in data['specs']):
        raise Refusal('pack_font_unfitted', 'save_pack must freeze the common font before render')
    live = rasterizer is None and runner is None
    runner = runner or run_ffmpeg
    outputs = []
    with state_lock(b):
        # Background key intentionally excludes all text and typography.
        cache = b / 'background-cache'
        cache.mkdir(exist_ok=True)
        for s in data['specs']:
            folder = b/s['id']
            folder.mkdir(exist_ok=True)
            for name in ('qa.json', 'verdict.json', 'render.json'):
                (folder/name).unlink(missing_ok=True)
            if rasterizer is None:
                with ChromiumStates(folder, check_music=False) as browser:
                    layout = rasterize(browser.browser, s, folder, root)
            else:
                layout = rasterizer(s, folder)
                write_json(folder/'layout.json', layout)
            issues = layout_issues(s, layout, root)
            if issues:
                raise Refusal('layout_invalid', issues)
            key = digest(dict(background=s['background'], motion=s['motion'], canvas=s['canvas'], renderer=file_hash(__file__)))
            cached = cache/(key+'.mp4')
            meta = cache/(key+'.json')
            from core import read_json
            cached_meta = read_json(meta, {})
            if not cached.is_file() or cached_meta.get('sha256') != file_hash(cached) or cached_meta.get('live') != live:
                runner(background_args(s, cached))
                write_json(meta, dict(sha256=file_hash(cached), live=live))
            # A failed mock must never establish reusable live evidence.
            import shutil
            shutil.copyfile(cached, folder/'background.mp4')
            runner(composite_args(s, folder, root))
            validate_spec(s, root)
            record = dict(schema='persprotect.wall-text-render/v1', live=live, spec_sha256=digest(s),
                          text_sha256=s['text_sha256'], source_sha256=s['background']['sha256'],
                          media_sha256=file_hash(folder/'output.mp4'), background_sha256=file_hash(folder/'background.mp4'),
                          layer_sha256=file_hash(folder/'layer.png'), mask_sha256=file_hash(folder/'glyph-mask.png'),
                          backdrop_sha256=file_hash(folder/'backdrop.png'),
                          emoji_mask_sha256=file_hash(folder/'emoji-mask.png'),
                          layout_sha256=file_hash(folder/'layout.json'), renderer_sha256=file_hash(__file__),
                          adaptation=s['background']['adaptation'], audio='none')
            write_json(folder/'render.json', record)
            outputs.append(record)
    return dict(status='rendered', live=live, outputs=outputs)
