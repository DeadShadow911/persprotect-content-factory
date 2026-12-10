"""Independent animated-static technical/audio/layout/copy/text/rights checks."""
from __future__ import annotations

import json
import math
import re
import subprocess
from fractions import Fraction
from pathlib import Path

from anim_compile import PRESETS, Refusal, digest, file_hash, read, validate_spec
from anim_music import loudness_json, track, verify
from core import write_json

CHECKS = ('technical', 'audio', 'layout', 'copy', 'text', 'rights')


def result(issues=(), verified=True, **evidence):
    return dict(status='FAIL' if issues else 'PASS' if verified else 'UNVERIFIED', issues=list(issues), **evidence)


def aggregate(checks):
    statuses = [v.get('status', 'UNVERIFIED') for v in checks.values()]
    if 'FAIL' in statuses:
        return 'FAIL'
    return 'PASS' if statuses and all(s == 'PASS' for s in statuses) else 'UNVERIFIED'


def transform_box(box, transform, width, height):
    x, y, w, h = box
    scale, dx, dy = transform['scale'], transform['x']*width, transform['y']*height
    # zoompan translates the crop center in the opposite direction to the pixels.
    return [(x-width/2)*scale+width/2-dx, (y-height/2)*scale+height/2-dy, w*scale, h*scale]


def readability_role(layer):
    if layer['id'].startswith('label_'):
        return 'honesty_label'
    if layer['id'] == 'hook':
        return 'hook'
    if layer['id'] == 'wordmark':
        return 'label'
    if layer['id'] == 'kicker':
        return 'kicker'
    if layer['type'] == 'cta':
        return 'cta'
    if layer.get('ocr') == 'structural' or layer['id'].startswith('panel_label_'):
        return 'body'
    return 'label' if layer['type'] == 'label' else 'body'


def hero_geometry_issues(spec,layout):
    issues=[]
    image=next((l for l in spec['layers'] if l.get('hero_crop')),None)
    if not image:return issues
    face=spec['art_rois']['face'];w,h=spec['canvas']['width'],spec['canvas']['height']
    artbox=image['bbox']
    for tr in spec['keyframes']:
        f=transform_box(face,tr,w,h);a=transform_box(artbox,tr,w,h)
        if f[0]<max(16,a[0]+16) or f[1]<max(16,a[1]+16) or f[0]+f[2]>min(w-16,a[0]+a[2]-16) or f[1]+f[3]>min(h-16,a[1]+a[3]-16):
            issues.append('hero face cropped at motion extreme');break
        for l in spec['layers']:
            if not l['copy_ref']:continue
            b=layout.get('effective_boxes',{}).get(l['id'],l['bbox']) if l.get('local_scrim') else next((e['bbox'] for e in layout.get('elements',[]) if e['id']==l['id']),l['bbox'])
            if f[0]<b[0]+b[2] and b[0]<f[0]+f[2] and f[1]<b[1]+b[3] and b[1]<f[1]+f[3]:
                issues.append('hero face covered by '+l['id']);break
    return sorted(set(issues))


def readability_issues(spec, layer, e):
    rules = read(PRESETS/'readability.json')
    role = readability_role(layer)
    r = rules['roles'][role]
    factor = spec['canvas']['width']/rules['canvas_width']
    issues = []
    px = e.get('font_px')
    if type(px) not in (int,float) or not math.isfinite(px) or px < r['min_px']*factor:
        issues.append('below minimum rendered font')
    contrast = e.get('contrast') if isinstance(e.get('contrast'),dict) else {}
    minimum = contrast.get('minimum')
    threshold = r['contrast']
    if role == 'cta':
        weight=e.get('font_weight',400)
        threshold=3 if isinstance(px,(int,float)) and (px/factor>=32 or (weight>=700 and px/factor>=24)) else 4.5
    if (type(minimum) not in (int,float) or not math.isfinite(minimum)
            or minimum < threshold or contrast.get('method') != 'rendered-pixels/v1'
            or type(contrast.get('samples')) is not int or contrast['samples'] <= 0):
        issues.append('low/missing rendered contrast')
    expected = spec['copy'][layer['copy_ref']]
    if e.get('text') != expected:
        issues.append('DOM text differs from copy')
    if layer.get('ocr') == 'structural':
        if expected not in ('1','2','3','4','01','02','03','04') or not re.fullmatch(r'ui_number_[0-3]', layer['copy_ref']) or e.get('ocr') != 'structural':
            issues.append('structural OCR requires a template-owned ordinal')
    elif e.get('ocr') != 'required':
        issues.append('string must remain OCR checked')
    marker = e.get('marker')
    if marker and (not isinstance(marker,dict) or marker.get('z') != -1 or marker.get('start') != .55 or marker.get('end') != .92):
        issues.append('marker must stay behind glyphs')
    if role == 'hook':
        from anim_compile import profiles
        fit = e.get('auto_fit') if isinstance(e.get('auto_fit'),dict) else {}
        maximum = profiles()['font_profile'][spec['font_profile']]['hook_px']*factor
        if (fit.get('algorithm') != 'binary-search-dom/v1' or fit.get('chosen_px') != px
                or fit.get('min_px') != r['min_px']*factor or fit.get('max_px') != maximum
                or fit.get('max_lines') != r['max_lines'] or type(px) not in (int,float) or px > maximum
                or fit.get('next_fits') is not False):
            issues.append('missing/invalid hook auto-fit evidence')
    return issues


def layout_qa(spec, layout):
    profile_data = read(PRESETS / 'placements.json')
    profile = profile_data['profiles'].get(spec['canvas']['placement'])
    if profile is None or not isinstance(layout, dict) or not isinstance(layout.get('elements'), list):
        return result(verified=False, reason='placement/layout unavailable')
    sx, sy, sw, sh = profile['box']
    width, height = spec['canvas']['width'], spec['canvas']['height']
    expected = {l['id']:l for l in spec['layers'] if l['copy_ref']}
    actual = {e['id']:e for e in layout['elements']}
    issues = hero_geometry_issues(spec,layout)
    if set(expected) != set(actual) or len(actual) != len(layout['elements']):
        issues.append('missing/duplicate/unexpected text elements')
    if not spec['editable_text']:
        # Baked text cannot inherit the safe boxes of editable DOM text.
        return result(issues, verified=False, reason='legacy text bounds require pixel review', profile_status=profile_data['status'])
    for iid, layer in expected.items():
        e = actual.get(iid)
        if not e:
            continue
        if e.get('copy_ref') != layer['copy_ref'] or e.get('group') != layer['group']:
            issues.append(iid + ': wrong copy/group')
        if e.get('font_family', '').strip('"\'') != 'Geist':
            issues.append(iid + ': font substitution')
        issues.extend(iid+': '+issue for issue in readability_issues(spec, layer, e))
        for a, b in (('scrollWidth','clientWidth'), ('scrollHeight','clientHeight')):
            if a not in e or b not in e:
                issues.append(iid + ': missing overflow evidence')
            elif e[a] > e[b] + 1:
                issues.append(iid + ': overflow')
        boxes = [e.get('bbox')] + e.get('line_boxes', [])
        lines = e.get('line_boxes', [])
        if not lines:
            issues.append(iid + ': missing line boxes')
        else:
            distinct = {round(b[1]) for b in lines}
            if len(distinct) > e.get('max_lines', 0):
                issues.append(iid + ': too many lines')
        transforms = spec['keyframes'] if spec['motion_scope']=='frame' or layer['group']=='world' or layer['group'].startswith('surface:') else [dict(scale=1,x=0,y=0)]
        for box in boxes:
            if not box or len(box) != 4 or not all(isinstance(v,(int,float)) and math.isfinite(v) for v in box):
                issues.append(iid + ': invalid bounds')
                continue
            if box[2] <= 0 or box[3] <= 0:
                issues.append(iid + ': empty text')
            for tr in transforms:
                x,y,w,h = transform_box(box,tr,width,height)
                offsets = [0, layer['motion'].get('offset_px', 0)]
                if any(x<sx or y+off<sy or x+w>sx+sw or y+h+off>sy+sh for off in offsets):
                    issues.append(iid + ': outside safe zone at motion extreme')
                    break
            if layer.get('surface'):
                from anim_art import surface_box
                image_box=next(l['bbox'] for l in spec['layers'] if l['id']=='art')
                surface = surface_box(spec['art'], width, height, image_box)
                for tr in spec['keyframes']:
                    x,y,w,h = transform_box(surface,tr,width,height)
                    bx,by,bw,bh = transform_box(box,tr,width,height) if layer['group'].startswith('surface:') else box
                    inset=16*tr['scale']
                    if bx<x+inset or by<y+inset or bx+bw>x+w-inset or by+bh>y+h-inset:
                        issues.append(iid+': outside art surface at motion extreme')
                        break
                if layer['group'] != 'surface:'+spec['art']['art_id']:
                    issues.append(iid+': surface anchor registration mismatch >2 px')
    # Detect obscured/intersecting text independently of DOM overflow.
    ids = list(actual)
    for i, iid in enumerate(ids):
        a = actual[iid].get('bbox')
        for other in ids[i+1:]:
            b = actual[other].get('bbox')
            if a and b and a[0] < b[0]+b[2] and b[0] < a[0]+a[2] and a[1] < b[1]+b[3] and b[1] < a[1]+a[3]:
                issues.append(iid + '/' + other + ': overlapping text')
    entries=spec.get('visible_role_manifest',{}).get('entries',[])
    for entry in entries:
        if entry['settled_hold_s']<4:issues.append(entry['source_key']+': settled hold below 4 s')
    hook=actual.get('hook',{});hb=hook.get('bbox',[0,0,0,0]);warnings=[]
    if hb[2]*hb[3]/(sw*sh)<.10:warnings.append('hook prominence below .10')
    semantic=[e['bbox'] for e in actual.values() if e.get('role') in ('hook','body','cta') and e.get('ocr')!='structural']
    semantic+=list(spec.get('art_rois',{}).values())
    occupied=union_area(semantic)/(sw*sh)
    if not .40<=occupied<=.75:warnings.append('semantic density outside .40..75')
    runs=sorted((max(sy,b[1]),min(sy+sh,b[1]+b[3])) for b in semantic)
    cursor=sy;blank=0
    for a,b in runs:blank=max(blank,a-cursor);cursor=max(cursor,b)
    blank=max(blank,sy+sh-cursor)
    if blank>.18*sh:warnings.append('empty vertical zone above .18 safe-height')
    return result(sorted(set(issues)), warnings=warnings,density=occupied,empty_run_px=blank,
                  profile_status=profile_data['status'], profile_version=profile_data['version'])


def union_area(boxes):
    xs=sorted({x for b in boxes for x in (b[0],b[0]+b[2])});area=0
    for x0,x1 in zip(xs,xs[1:]):
        spans=sorted((b[1],b[1]+b[3]) for b in boxes if b[0]<x1 and b[0]+b[2]>x0)
        end=-math.inf;length=0
        for a,b in spans:length+=max(0,b-max(a,end));end=max(end,b)
        area+=(x1-x0)*length
    return area


def probe(path):
    r = subprocess.run(['ffprobe','-v','error','-count_frames','-show_streams','-show_format','-of','json',str(path)],
                       check=True,capture_output=True,timeout=180)
    return json.loads(r.stdout)


def technical_qa(spec, info, decoded=None):
    c = spec['canvas']
    videos = [s for s in info.get('streams',[]) if s.get('codec_type')=='video']
    audios = [s for s in info.get('streams',[]) if s.get('codec_type')=='audio']
    issues = []
    if len(videos)!=1:
        return result(['expected one video stream'])
    v = videos[0]
    for key,wanted in dict(codec_name='h264',pix_fmt='yuv420p',width=c['width'],height=c['height'],sample_aspect_ratio='1:1').items():
        if v.get(key)!=wanted:
            issues.append(key + ': unexpected')
    try:
        if Fraction(v['avg_frame_rate']) != c['fps'] or Fraction(v['r_frame_rate']) != c['fps']:
            issues.append('fps')
        if abs(float(info['format']['duration'])-c['duration_s']) > 1/c['fps'] + 1e-6:
            issues.append('duration')
        if int(v['nb_read_frames']) != round(c['duration_s']*c['fps']):
            issues.append('frame count')
    except (KeyError,ValueError,ZeroDivisionError):
        issues.append('missing timing/frame count evidence')
    if len(audios)!=1:
        issues.append('audio stream missing/extra')
    elif any(audios[0].get(k)!=wanted for k,wanted in dict(codec_name='aac',sample_rate='48000',channels=2).items()):
        issues.append('audio format')
    elif audios[0].get('duration') is not None and abs(float(audios[0]['duration'])-c['duration_s']) > 1/c['fps']+1e-6:
        issues.append('audio/video duration mismatch')
    if decoded is None:
        return result(issues,verified=False,reason='full decode/blank-frame evidence missing')
    if not decoded.get('ok'):
        issues.append('full decode')
    if decoded.get('blank_frames'):
        issues.append('blank frames')
    if not decoded.get('faststart'):
        issues.append('faststart')
    return result(issues,verified=decoded.get('blank_verified',False))


def audio_qa(measurements):
    if not measurements:
        return result(verified=False,reason='audio measurement unavailable')
    issues=[]
    try:
        lufs=float(measurements['integrated_lufs'])
        tp=float(measurements['true_peak_dbtp'])
        if not math.isfinite(lufs) or not -19<=lufs<=-16:
            issues.append('integrated LUFS outside -19..-16')
        if not math.isfinite(tp) or tp>-1.5:
            issues.append('true peak above -1.5 dBTP')
        if not measurements['stream_present']:
            issues.append('audio stream missing')
        if any(w['silent'] for w in measurements['windows']):
            issues.append('silent audio window')
        if not measurements['windows']:
            return result(issues,verified=False,reason='window silence evidence missing')
    except (KeyError,ValueError,TypeError):
        return result(['invalid audio evidence'])
    return result(issues,measurements=measurements)


def mp4_faststart(path):
    """Parse top-level boxes without reading the whole bitstream into memory."""
    boxes=[]
    import struct
    with Path(path).open('rb') as fh:
        while True:
            header=fh.read(8)
            if len(header)<8:
                break
            size,name=struct.unpack('>I4s',header)
            header_size=8
            if size==1:
                large=fh.read(8)
                if len(large)<8: break
                size=struct.unpack('>Q',large)[0];header_size=16
            if size<header_size: break
            boxes.append(name)
            fh.seek(size-header_size,1)
    return b'moov' in boxes and b'mdat' in boxes and boxes.index(b'moov')<boxes.index(b'mdat')


def decode_evidence(media, runner):
    r=runner(['ffmpeg','-hide_banner','-xerror','-i',str(media),'-an','-vf',
              'signalstats,metadata=mode=print','-f','null','-'])
    raw=r.stderr.decode(errors='replace') if isinstance(r.stderr,bytes) else r.stderr
    lows=re.findall(r'lavfi.signalstats.YMIN=([\d.]+)',raw)
    highs=re.findall(r'lavfi.signalstats.YMAX=([\d.]+)',raw)
    return dict(ok=True,blank_verified=bool(lows) and len(lows)==len(highs),
                blank_frames=[i for i,(a,b) in enumerate(zip(lows,highs)) if float(b)-float(a)<2],
                faststart=mp4_faststart(media))


def measure_audio(spec,media,runner):
    r=runner(['ffmpeg','-hide_banner','-i',str(media),'-af',
              'loudnorm=I=-18:TP=-1.5:LRA=11:print_format=json','-f','null','-'])
    data=loudness_json(r)
    r=runner(['ffmpeg','-hide_banner','-i',str(media),'-af',
              'silencedetect=noise=-60dB:d=0.5','-f','null','-'])
    raw=r.stderr.decode(errors='replace') if isinstance(r.stderr,bytes) else r.stderr
    starts=[float(t) for t in re.findall(r'silence_start: ([\d.]+)',raw)]
    # Fades may approach zero only at the very ends; half-second silence remains a failure.
    windows=[dict(start_s=i,end_s=min(i+1,spec['canvas']['duration_s']),
                  silent=any(i<=t<i+1 for t in starts)) for i in range(math.ceil(spec['canvas']['duration_s']))]
    return dict(integrated_lufs=float(data['input_i']),true_peak_dbtp=float(data['input_tp']),stream_present=True,windows=windows)


def settled_times(spec):
    duration=spec['canvas']['duration_s']
    times={0,.1,.5,1,1.5,3,duration-1/30, .75, duration/2}
    if spec['template']['id']=='A04' and duration==15:times.add(449/30)
    for l in spec['layers']:
        m=l['motion']
        if m['preset']=='sequential_highlight':
            times.update(t+m['fade_s']+1/30 for t in m['at_s'])
        elif m['preset'] in ('text_pop','text_slide'):
            times.add(m['at_s']+(.25 if m['preset']=='text_pop' else .35)+1/30)
    if spec['motion']['preset']=='breathe':
        m=spec['motion'];peak=m['phase_s']+m['period_s']/2
        if 0<=peak<duration:times.add(peak)
    return sorted(t for t in times if 0<=t<duration)


def role_regions(spec,layout,t,roi=(0,0,0,0),factor=1):
    from anim_compile import motion_value
    tr=motion_value(spec['motion'],t,spec['canvas']['duration_s']);regions=[]
    for layer in spec['layers']:
        if not layer['copy_ref']:continue
        entry=next(e for e in spec['visible_role_manifest']['entries'] if layer['id'] in e['layer_ids'])
        if t+1e-6<entry['full_visible_from_s']:continue
        e=next((e for e in (layout or {}).get('elements',[]) if e['id']==layer['id']),None)
        if not e:continue
        moving=layer['group']=='world' or layer['group'].startswith('surface:')
        lines=[]
        for line in e.get('lines',[]):
            b=transform_box(line['bbox'],tr,spec['canvas']['width'],spec['canvas']['height']) if moving else line['bbox']
            lines.append(dict(text=line['text'],padding_px=8*factor,bbox=[b[0]*factor-roi[0],b[1]*factor-roi[1],b[2]*factor,b[3]*factor]))
        regions.append(dict(id=layer['id'],text=spec['copy'][layer['copy_ref']],lines=lines))
    return regions


def mask_primitives(primitives,regions):
    """Reject unknown/broad regions and any expanded glyph overlap before masking."""
    good=[];issues=[]
    for p in primitives:
        if p.get('kind')!='svg_stroke' or not p.get('d') or p.get('padding_px')!=2:
            issues.append('unknown primitive');continue
        a=p['bbox']
        if any(a[0]<b[0]+b[2]+2 and b[0]-2<a[0]+a[2] and a[1]<b[1]+b[3]+2 and b[1]-2<a[1]+a[3]
               for r in regions for line in r['lines'] for b in [line['bbox']]):
            issues.append(p['id']+': primitive overlaps glyph bounds');continue
        good.append(p)
    return good,issues


def spatial_full_frame(spec,media,layout,dest,gate):
    """Encoded unmasked audit at every settled/extreme time, plus exact SVG masks.

    A disappearing orphan is diagnostic only: masks never exonerate real text in
    an icon/rail. Such evidence remains UNVERIFIED for named pixel review.
    """
    from textcheck import check_frame,robust_compare
    from anim_render import ChromiumStates
    import base64
    dest=Path(dest);dest.mkdir(parents=True,exist_ok=True);out=[]
    for t in settled_times(spec):
        regions=role_regions(spec,layout,t)
        expected=' '.join(r['text'] for r in regions)
        full=check_frame(media,t,[0,0,spec['canvas']['width'],spec['canvas']['height']],expected,
                         dest/f'full-frame-{t:.3f}.png',robust=True,allow_downscale=False,readiness=gate,regions=regions)
        full.update(id='full_frame',role='full_frame',regions=regions,unmasked_sha256=full.get('crop_sha256'))
        out.append(full)
    # Avoid a browser dependency when decoding is unavailable. Evidence is still preserved.
    if not any(r.get('frame') and Path(r['frame']).is_file() for r in out):return out
    try:
        with ChromiumStates(dest) as browser:
            page,_,_=browser.measure(spec)
            for full in out:
                t=full['time_s'];page.evaluate('t=>atTime(t)',t)
                primitives=page.evaluate('()=>primitives()')
                accepted,issues=mask_primitives(primitives,full['regions'])
                manifest=dict(policy='tight-svg-stroke/v1',time_s=t,regions=accepted,issues=issues,
                              spec_sha256=digest(spec),source_sha256=full.get('crop_sha256'))
                full['mask_manifest']=manifest
                if not accepted:continue
                svg=page.evaluate('p=>primitiveMask(p)',accepted)
                uri='data:image/svg+xml;base64,'+base64.b64encode(svg.encode()).decode()
                png=page.evaluate('([u,w])=>resizedFrame(u,w)',[uri,spec['canvas']['width']])
                mask=dest/f'mask-{t:.3f}.png';mask.write_bytes(base64.b64decode(png.split(',')[1]))
                manifest['mask_sha256']=file_hash(mask);manifest['mask_file']=str(mask)
                masked=dest/f'masked-{t:.3f}.png'
                r=subprocess.run(['ffmpeg','-v','error','-y','-i',full['frame'],'-i',str(mask),
                    '-filter_complex','[1:v]lutrgb=r=0:g=0:b=0[m];[0:v][m]overlay','-frames:v','1',str(masked)],capture_output=True,timeout=60)
                if r.returncode or not masked.is_file():
                    full['mask_error']='encoded mask transform failed';continue
                full['masked']=robust_compare(masked,full['expected'],regions=full['regions'],readiness=gate)
                full['masked_sha256']=file_hash(masked)
                # Mandatory unmasked orphans/contradictions and missing geometry persist.
                if full['status']!='PASS':full['mask_resolution']='requires localized pixel review; no automatic waiver'
                if issues:full.update(status='UNVERIFIED',reason='mask_geometry')
                write_json(dest/f'mask-{t:.3f}.json',manifest)
    except (ImportError,OSError,Refusal,subprocess.SubprocessError) as exc:
        for full in out:full['mask_error']=str(exc)
    return out


def text_qa(spec,media,layout,dest,check_frame=None):
    from textcheck import check_frame as default_check
    real_check=check_frame is None
    gate=layout_qa(spec,layout)
    media_hash=file_hash(media) if real_check and Path(media).is_file() else None
    if real_check:
        def check_frame(*args, **kwargs):
            return default_check(*args, robust=spec['editable_text'], readiness=gate if spec['editable_text'] else None,
                                 allow_downscale=kwargs.pop('allow_downscale', False),media_sha256=media_hash, **kwargs)
    results=[]
    if not spec['editable_text']:
        for t in settled_times(spec):
            results.append(check_frame(media,t,[0,0,spec['canvas']['width'],spec['canvas']['height']],
                                       ' '.join(spec['source']['expected_strings']),Path(dest)/f'legacy-{t:.3f}.png'))
    else:
        elements={e['id']:e for e in (layout or {}).get('elements',[])}
        for t in settled_times(spec):
            for layer in spec['layers']:
                if not layer['copy_ref'] or layer['id'] not in elements:
                    continue
                m=layer['motion']
                if m['preset']=='sequential_highlight':
                    at=layer.get('reveal_at_s',m['at_s'][m['order'].index(layer['id'])])
                    if at and t < at+m['fade_s']:
                        continue
                if m['preset'] in ('text_pop','text_slide') and t<m['at_s']+.4:
                    continue
                element = elements[layer['id']]
                if not real_check and (element.get('ocr') == 'structural' or layer.get('ocr') == 'structural'):
                    issues = readability_issues(spec,layer,element)
                    if layer.get('ocr') != 'structural' or spec['copy'][layer['copy_ref']] not in ('1','2','3','4','01','02','03','04'):
                        issues.append('structural bypass forbidden')
                    results.append(result(issues, id=layer['id'], at_s=t, verification='DOM structural glyph'))
                    continue
                box=elements[layer['id']]['bbox']
                if spec['motion_scope']=='frame' or layer['group']=='world' or layer['group'].startswith('surface:'):
                    from anim_compile import motion_value
                    box=transform_box(box,motion_value(spec['motion'],t,spec['canvas']['duration_s']),spec['canvas']['width'],spec['canvas']['height'])
                x,y,w,h=box
                # Include anti-aliasing at the edge of actual glyph bounds.
                roi=[max(0,math.floor(x)-12),max(0,math.floor(y)-12),math.ceil(w)+24,math.ceil(h)+24]
                roi[2]=min(roi[2],spec['canvas']['width']-roi[0]);roi[3]=min(roi[3],spec['canvas']['height']-roi[1])
                expected=spec['copy'][layer['copy_ref']]
                kwargs={'allow_downscale':layer['id']=='hook' and gate['status']=='PASS',
                        'regions':[r for r in role_regions(spec,layout,t,roi) if r['id']==layer['id']]} if real_check else {}
                results.append(dict(check_frame(media,t,roi,expected,Path(dest)/f"{layer['id']}-{t:.3f}.png",**kwargs),
                                    id=layer['id'],role=readability_role(layer),style=spec['style_profile'],ratio=spec['canvas']['ratio']))
    if real_check:
        mobile=mobile_readability_qa(spec,media,layout,dest)
        results.append(mobile)
        if spec['editable_text'] and elements:
            # A crop cannot see accidental text outside its own ROI. Audit the
            # final full frame as additional evidence; a mismatch requires pixel
            # review rather than undoing the per-role checks.
            results.extend(spatial_full_frame(spec,media,layout,dest,gate))
    flat=[r for r in results if 'samples' not in r and r.get('verification')!='DOM structural glyph']+[s for r in results for s in r.get('samples',[])]
    summary={}
    for s in flat:
        key=s.get('role',s.get('id','legacy'))
        row=summary.setdefault(key,dict(samples=0,retries=0,conflicts=0))
        row['samples']+=1;row['retries']+=int(s.get('retry_used',False));row['conflicts']+=int(s.get('reason')=='ocr_conflict')
    retried=sum(s.get('retry_used',False) for s in flat);share=retried/len(flat) if flat else 0
    from production import text_qa_policy
    return text_qa_policy(spec, dict(status=aggregate({str(i):r for i,r in enumerate(results)}),samples=results,
                retry_summary=dict(samples=len(flat),retries=retried,share=share,by_role=summary,
                                   style=spec['style_profile'],ratio=spec['canvas']['ratio']),
                warnings=['OCR retry share > 15% in this video'] if share>.15 else []), spec.get('copy', {}))


def mobile_readability_qa(spec, media, layout, dest, decoder=None, engine=None):
    """Resize decoded frames before cropping/OCR; never resize a DOM font estimate."""
    from textcheck import ocr, compare_frame, robust_compare
    from anim_compile import motion_value
    engine=engine or ocr
    def decode(t,roi,path):
        x,y,w,h=map(int,roi)
        try:
            r=subprocess.run(['ffmpeg','-v','error','-y','-ss',str(t),'-i',str(media),'-vf',
                f'scale=360:-1,crop={w}:{h}:{x}:{y}','-frames:v','1',str(path)],capture_output=True,timeout=60)
            return dict(ok=r.returncode==0 and path.is_file(),error=None if r.returncode==0 else
                        (r.stderr.decode(errors='replace') if isinstance(r.stderr,bytes) else str(r.stderr)))
        except (OSError,subprocess.SubprocessError) as exc:return dict(ok=False,error=type(exc).__name__+': '+str(exc))
    decoder=decoder or decode
    actual={e['id']:e for e in (layout or {}).get('elements',[])};samples=[];issues=[]
    dest=Path(dest)/'mobile360';dest.mkdir(parents=True,exist_ok=True)
    media_hash=file_hash(media) if Path(media).is_file() else None
    for t in (0,.5,1.5,spec['canvas']['duration_s']-1/30):
        for l in spec['layers']:
            if not l['copy_ref'] or l['id'] not in actual or l.get('ocr')=='structural':continue
            if t<spec['canvas']['duration_s']-1 and l['id']!='hook' and l['type']!='cta' and not l['id'].startswith('label_'):continue
            e=actual[l['id']];box=e['bbox'];tr=motion_value(spec['motion'],t,spec['canvas']['duration_s'])
            moving=l['group']=='world' or l['group'].startswith('surface:')
            if moving:box=transform_box(box,tr,spec['canvas']['width'],spec['canvas']['height'])
            m=l['motion'];start=l.get('reveal_at_s',m.get('at_s',0)) if m['preset']=='sequential_highlight' else m.get('at_s',0)
            if isinstance(start,list):start=start[m['order'].index(l['id'])]
            if start and t<start+.4:continue
            factor=360/spec['canvas']['width'];px=e['font_px']*factor*(tr['scale'] if moving else 1)
            minimum=read(PRESETS/'readability.json')['roles'][readability_role(l)]['min_px']*factor
            if px+1e-6<minimum:issues.append(l['id']+': below mobile minimum size')
            x,y,w,h=[v*factor for v in box];height=round(spec['canvas']['height']*factor)
            roi=[max(0,math.floor(x)-4),max(0,math.floor(y)-4),math.ceil(w)+8,math.ceil(h)+8]
            roi[2]=min(roi[2],360-roi[0]);roi[3]=min(roi[3],height-roi[1])
            path=dest/f"{l['id']}-{t:.3f}.png"
            decoded=decoder(t,roi,path)
            available=decoded.get('ok',False) if isinstance(decoded,dict) else bool(decoded)
            local_issues=readability_issues(spec,l,e)
            if px+1e-6<minimum:local_issues.append('below mobile minimum size')
            if x<0 or y<0 or x+w>360 or y+h>height:local_issues.append('mobile clipping')
            local_gate=result(local_issues)
            if available and spec['editable_text']:
                checked=robust_compare(path,spec['copy'][l['copy_ref']],engine,allow_downscale=False,readiness=local_gate)
            else:
                checked=compare_frame(spec['copy'][l['copy_ref']],engine(path) if available else None)
                error=decoded.get('error') if isinstance(decoded,dict) else None if available else 'mobile decode/crop unavailable'
                original=dict(checked,lines=checked['ocr_lines'],variant='original',transform='identity',error=error)
                checked.update(ocr_original=original,ocr_attempts=[original],retry_used=False,error=error)
            if local_issues:checked.update(status='FAIL',reason='readability_gate',issues=local_issues)
            issues.extend(l['id']+': '+i for i in local_issues)
            samples.append(dict(id=l['id'],role=readability_role(l),style=spec['style_profile'],ratio=spec['canvas']['ratio'],
                                at_s=t,time_s=t,font_px=px,minimum_px=minimum,roi=roi,frame=str(path),media_sha256=media_hash,**checked))
    # OCR mismatch at preview size requests human reading; it does not prove a
    # human cannot read the glyphs. A size violation is an objective hard failure.
    return result(issues,verified=bool(samples) and all(s['status']=='PASS' for s in samples),
                  verification='decoded-pixels-360px',samples=samples,
                  reason='mobile OCR mismatch/unavailable requires human review' if any(s['status']!='PASS' for s in samples) else None)


def qa_batch(batch,probe=probe,run_ffmpeg=None,check_frame=None):
    from anim import inside,load_pack
    from anim_render import run_ffmpeg as default_runner
    runner=run_ffmpeg or default_runner
    batch=inside(batch)
    pack=load_pack(batch)
    state=read(batch/'render.json') if (batch/'render.json').exists() else {'raster':{}}
    results={}
    for spec in pack['specs']:
        iid=spec['id'];media=batch/(iid+'.mp4')
        checks={}
        try:
            validate_spec(spec)
            checks['copy']=result()
        except Refusal as exc:
            checks['copy']=result([str(exc)])
        try:
            info=probe(media)
            checks['technical']=technical_qa(spec,info,decode_evidence(media,runner))
        except subprocess.CalledProcessError as exc:
            checks['technical']=result(['probe/full decode failed: '+str(exc)])
        except (OSError,ValueError,subprocess.SubprocessError,Refusal) as exc:
            checks['technical']=result(verified=False,reason=str(exc))
        try:
            checks['audio']=audio_qa(measure_audio(spec,media,runner))
        except (subprocess.CalledProcessError, Refusal) as exc:
            checks['audio']=result(['audio decode/measurement failed: '+str(exc)])
        except (OSError,ValueError,subprocess.SubprocessError,Refusal) as exc:
            checks['audio']=result(verified=False,reason=str(exc))
        layout=next((r['raster']['layout'] for r in state['raster'].values()
                     if r['raster'].get('layout') and Path(r['raster']['base']).parent.name==iid),None)
        # Music-only outputs share their base's raster. Resolve via their raster key.
        if layout is None:
            from anim_compile import cache_keys
            key=cache_keys(spec,track(spec['audio']['track_id']))['raster']
            rec=state['raster'].get(key)
            layout=rec['raster']['layout'] if rec else None
        checks['layout']=layout_qa(spec,layout)
        checks['text']=text_qa(spec,media,layout,batch/'qa-frames'/iid,check_frame)
        checks['rights']=verify(track(spec['audio']['track_id']),production=True)
        if not media.is_file():
            checks['technical']=result(['missing rendered video'])
            checks['audio']=result(['missing rendered audio'])
        spec['qa']={key:checks[key] for key in CHECKS}
        checks.update(status=aggregate(checks),spec_sha256=digest(spec),
                      media_sha256=file_hash(media) if media.exists() else None)
        results[iid]=checks
        pack['spec_hashes'][iid]=digest(spec)
    for spec in pack['specs']:
        write_json(batch/'specs'/(spec['id']+'.json'),spec)
    write_json(batch/'pack.json',pack)
    write_json(batch/'qa.json',results)
    return results
