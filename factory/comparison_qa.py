"""Fail-closed comparison PNG QA; perceptual understanding belongs to Max.

OCR is performed on the full PNG and every text role in five transforms. Only
whitespace is normalized; case, punctuation, repetitions and sides are exact.
"""
from collections import Counter
from copy import deepcopy
import math
from pathlib import Path

from core import read_json, write_json, now_iso, state_lock
from provider_request import file_sha, digest
import comparisons as C
import comparison_render as R
import static_edit_pixels as PX
from textcheck import ocr_structured, valid_ocr_evidence, evidence_lines

from functools import lru_cache
import inspect
import re
from wall_text_ocr import OCRBatch, VARIANTS, variant_file
from wall_text import preset as ocr_preset

VERSION = 'comparison-qa-fix1'
RUBRIC = ('what_is_compared', 'what_changed', 'implied_promise', 'continuity', 'hands', 'anatomy',
          'reflections', 'materials', 'light', 'mobile_hierarchy', 'one_second_read')


def result(status, **evidence): return dict(status=status, **evidence)


def overlap(a,b):
    return a[0]<b[0]+b[2] and b[0]<a[0]+a[2] and a[1]<b[1]+b[3] and b[1]<a[1]+a[3]


def inside(box,area):
    return box[0]>=area[0]-.2 and box[1]>=area[1]-.2 and box[0]+box[2]<=area[0]+area[2]+.2 and box[1]+box[3]<=area[1]+area[3]+.2


def pixel_box(box,size,padding=0):
    x,y,w,h=box; x0=max(0,math.floor(x-padding)); y0=max(0,math.floor(y-padding))
    return [x0,y0,min(size[0],math.ceil(x+w+padding))-x0,min(size[1],math.ceil(y+h+padding))-y0]


def transformed(image,name):
    """Real local OCR transforms; no ffmpeg or generation, all five attempts kept."""
    if name=='original': return image
    w,h,p=image; rows=[]
    for y in range(h):
        row=bytearray()
        for x in range(w):
            i=(y*w+x)*4
            value=round(.2126*p[i]+.7152*p[i+1]+.0722*p[i+2])
            if name.startswith('binary'): value=255 if value>=180 else 0
            if name in ('inv_x2','binary_inv_x2'): value=255-value
            row.extend(bytes((value,value,value,255))*2)
        rows.extend((row,row))
    return w*2,h*2,bytearray().join(rows)


class LocalOCRBatch(OCRBatch):
    def transform_frame(self):
        for job in self.jobs.values():
            if job['prepared']: continue
            try:
                image=PX.read(job['file'])
                for name,_ in VARIANTS[1:]: PX.write(variant_file(job['file'],name),transformed(image,name))
            except (OSError,ValueError,RuntimeError) as exc:
                job['errors']={name:str(exc) for name,_ in VARIANTS[1:]}
            job['prepared']=True


def reconcile(expected, attempts, root=C.ROOT, junk_allowed=False, unordered=False):
    """Adapter for old/new wall-text contracts; keep exact case and punctuation.

    Encoding tokens lets the shared family-vote reconciler keep exact spelling
    instead of its wall-text casefolding. Original OCR geometry stays untouched.
    """
    from wall_text_qa import reconcile_ocr, junk_token, ocr_tokens
    original=deepcopy(attempts); evidence=deepcopy(attempts)
    def texture(word):
        found=ocr_tokens(word,'')
        return all(junk_token(token) for token in found)
    families={v:f for f,vs in ocr_preset(root)['ocr_variant_families'].items() for v in vs}
    def tokens(text): return sorted(text.split()) if unordered else text.split()
    def encode(text): return ' '.join('w'+word.encode('utf-8').hex() for word in tokens(text))
    exact=set(); weird={}
    for a in original:
        if a.get('ocr_lines') is None or a.get('error'): continue
        text=' '.join(a['ocr_lines'])
        if tokens(text)==tokens(expected): exact.add(families.get(a['variant']))
        for word in text.split(): weird.setdefault(word,set()).add(families.get(a['variant']))
    for a in evidence:
        if a.get('ocr_lines') is None: continue
        raw=' '.join(a['ocr_lines'])
        # Photo texture read by one family (-3kn). Judged here on the raw word: after
        # encoding every word looks like a letter-digit mix. A real word, # or the
        # same token in two families stays and fails below.
        if not expected and junk_allowed:
            raw=' '.join(w for w in raw.split() if not (len(weird[w])==1 and texture(w)))
        a['ocr_lines']=[encode(raw)]; a['raw_ocr']=None  # no geometric recovery of encoded words
    checked=reconcile_ocr(encode(expected),evidence,root)
    wanted_variants={name for name,_ in VARIANTS}
    unavailable=(len(original)!=len(VARIANTS) or {a['variant'] for a in original}!=wanted_variants or
                 any(a.get('ocr_lines') is None or a.get('error') for a in original))
    conflict=bool(checked.get('conflicts'))
    status='FAIL' if conflict else 'UNVERIFIED' if unavailable or len(exact)<2 else 'PASS'
    for a in original:
        a['exact']=a.get('ocr_lines') is not None and not a.get('error') and tokens(' '.join(a['ocr_lines']))==tokens(expected)
        a['family']=families.get(a['variant']);a['available']=a.get('ocr_lines') is not None and not a.get('error')
    checked.update(status=status,exact_families=sorted(f for f in exact if f),attempts=original,ocr_attempts=original)
    return checked


def recognize(path,expected,engine=None,unordered=False,runner=None):
    batch=OCRBatch(runner,engine,root=C.ROOT) if runner else LocalOCRBatch(None,engine,root=C.ROOT)
    found=batch.add(Path(path),expected)
    batch.finish()
    return reconcile(expected,found['ocr_attempts'],junk_allowed=not bool(expected),unordered=unordered)


def erased(image,boxes):
    w,h,p=image; out=bytearray(p)
    for box in boxes:
        x,y,bw,bh=pixel_box(box,(w,h),2)
        for yy in range(y,y+bh): out[(yy*w+x)*4:(yy*w+x+bw)*4]=bytes((128,128,128,255))*bw
    return w,h,out


def exact_words(reading,size):
    """Only exact full readings can supply coordinates; scale x2 back to native."""
    for a in reading['attempts']:
        raw=a.get('raw_ocr')
        if not a['exact'] or not valid_ocr_evidence(raw): continue
        sx,sy=size[0]/raw['width'],size[1]/raw['height']
        if abs(sx-sy)>.002: continue
        yield a,[dict(word,text=word['text'],bbox=[word['bbox'][0]*sx,word['bbox'][1]*sy,word['bbox'][2]*sx,word['bbox'][3]*sy],line=n)
                 for n,line in enumerate(raw['lines']) for word in line['words']]


def generated_mask(item,final,folder,engine=None):
    image=PX.read(final); expected=' '.join(r['text'] for r in C.roles(item['effective_snapshot']))
    reading=recognize(final,expected,engine,unordered=True)
    readings=list(exact_words(reading,image[:2])); boxes=[]; valid=reading['status']=='PASS'
    if readings: boxes=[w['bbox'] for w in readings[0][1]]
    elif expected: valid=False
    geo=R.layout(item,image[:2])
    if any(any(overlap(b,a) for a in geo['actions']) for b in boxes): valid=False
    target=folder/'textless.png';PX.write(target,erased(image,boxes))
    write_json(folder/'generated-mask.json',dict(ocr=reading,boxes=boxes,valid=valid,media_sha256=file_sha(final),textless_sha256=file_sha(target)))
    return target,valid


def geometry(item,geo,measured=None):
    expected=R.layout(item,geo['size']);issues=[];w,h=geo['size'];s=w/1080
    if geo['safe']!=expected['safe'] or geo['actions']!=expected['actions']:issues.append('layout_contract')
    roles=geo['roles'];by={r['role']:r['text'] for r in C.roles(item['effective_snapshot'])}
    if {r['role']:r['text'] for r in roles}!=by:issues.append('measured_roles_missing')
    if any(not inside(r['box'],expected['safe']) or r.get('overflow') for r in roles):issues.append('glyph_overflow')
    if any(overlap(a['box'],b['box']) for n,a in enumerate(roles) for b in roles[n+1:]):issues.append('text_overlap')
    if any(not inside(a,expected['safe']) for a in geo['actions']):issues.append('action_outside_safe_zone')
    if item['route']=='overlay':
        if not isinstance(measured,dict) or not measured.get('fonts_loaded'):issues.append('fonts_unverified')
        elif not measured.get('headline_fits'):issues.append('headline_does_not_fit')
        if isinstance(measured,dict) and (roles!=measured['roles'] or geo['divider']!=measured['divider'] or geo['photo']!=measured['photo']):issues.append('dom_binding')
        headline=next((r for r in roles if r['role']=='headline'),None)
        bottom=(headline['panel_box'][1]+headline['panel_box'][3]) if headline and 'panel_box' in headline else geo['photo'][1]
        expected_divider=[w/2-3*s,max(bottom,geo['photo'][1]),6*s,geo['photo'][1]+geo['photo'][3]-max(bottom,geo['photo'][1])]
        if any(abs(a-b)>1 for a,b in zip(geo['divider'],expected_divider)):issues.append('divider_geometry')
        for r in roles:
            if r.get('font_family','').strip('"')!='Geist':issues.append('font_family')
            if item['ratio']=='9:16' and not inside(r['box'],[.04*w,240*s,.92*w,1344*s]):issues.append('meta_ui_zone')
            if r['role']=='headline':
                panel=r.get('panel_box',[0,0,0,0]);p=C.catalogue()['headline_layout']
                if (abs(panel[0])>.1 or abs(panel[2]-w)>.1 or abs(panel[1]-(0 if item['ratio']=='4:5' else 240*s))>.1 or
                    panel[3]>p['max_height_px'][item['ratio']]*s+.1 or r.get('font_px',0)<p['min_font_px']*s-.1):issues.append('headline_band')
            if r['role'] in ('left_label','right_label'):
                centre=(.25 if r['role']=='left_label' else .75)*w
                panel=r.get('panel_box',r['box'])
                if abs(panel[0]+panel[2]/2-centre)>1:issues.append('label_side')
                if abs(panel[1]-(max(bottom,0 if item['ratio']=='4:5' else 240*s)+26*s))>1:issues.append('label_top')
                if abs(r.get('font_px',0)-R.ROLE_FONT_PX*s)>.1:issues.append('label_font')
            if r['role']=='cta':
                panel=r.get('panel_box',r['box'])
                if abs(panel[0]+panel[2]/2-w/2)>1 or abs(panel[1]-(h-150*s if item['ratio']=='4:5' else 1420*s))>1:issues.append('cta_position')
                if abs(r.get('font_px',0)-R.ROLE_FONT_PX*s)>.1:issues.append('cta_font')
    return result('FAIL' if issues else 'PASS',issues=issues,crop=expected['safe'],actions=geo['actions'])


@lru_cache(maxsize=4096)
def luminance(rgb):
    vals = [v/255/12.92 if v/255 <= .04045 else ((v/255+.055)/1.055)**2.4 for v in rgb[:3]]
    return sum(v*c for v, c in zip(vals, (.2126, .7152, .0722)))


def letter_metrics(image, mask, box, role, minimum, min_contrast):
    crop = PX.crop(image, box); glyph = PX.crop(mask, box)
    w, h, data = crop; m = glyph[2]; coords = []; contrasts = []
    for y in range(h):
        for x in range(w):
            p = (y*w+x)*4
            if max(m[p:p+3]) < 180: continue
            coords.append((x, y))
            # Contrast is measured on the solid core of a letter against clean background:
            # anti-aliased edge pixels are a blend of the two and always understate it.
            if max(m[p:p+3]) < 250: continue
            fg = luminance(tuple(data[p:p+3]))
            # Nearest background pixels outside the letter mask, in four directions.
            neighbours = []
            for dx, dy in ((-1,0),(1,0),(0,-1),(0,1)):
                for distance in range(1, 25):
                    xx, yy = x+dx*distance, y+dy*distance
                    if not (0 <= xx < w and 0 <= yy < h): break
                    q = (yy*w+xx)*4
                    if max(m[q:q+3]) < 10:
                        bg = luminance(tuple(data[q:q+3])); neighbours.append((max(fg,bg)+.05)/(min(fg,bg)+.05)); break
            if neighbours: contrasts.append(min(neighbours))
    if not coords or not contrasts:
        return result('UNVERIFIED', reason='нет маски букв/локального фона')
    # Measure contiguous ink rows per line; a two-line headline cannot double the cap height.
    ys = sorted({y for _, y in coords}); runs = []; start = last = ys[0]
    for y in ys[1:]:
        if y > last+1: runs.append(last-start+1); start = y
        last = y
    runs.append(last-start+1)
    ink_height = min(n for n in runs if n >= 3) if any(n >= 3 for n in runs) else min(runs)
    phone_height = ink_height*360/image[0]
    crop_width = .703125*image[0] if image[0]/image[1] == .8 else image[0]
    cropped_height = ink_height*360/crop_width
    contrasts.sort(); contrast = contrasts[int((len(contrasts)-1)*.1)]
    return result('PASS' if phone_height >= minimum and contrast >= min_contrast else 'FAIL',
                  role=role, ink_height_px=ink_height, mobile_px=phone_height, cropped_mobile_px=cropped_height,
                  contrast_p10=contrast, minimum_px=minimum, samples=len(coords))


def inferred_mask(image,box):
    """Only an OCR word box is accepted; no whole-role background thresholding."""
    w,h,p=image; x,y,bw,bh=pixel_box(box,(w,h));out=bytearray(bytes((0,0,0,255))*(w*h))
    if bw<2 or bh<2:return None
    border=[];values=[]
    for yy in range(y,y+bh):
        for xx in range(x,x+bw):
            i=(yy*w+xx)*4;v=sum(p[i:i+3])/3;values.append(v)
            if yy in (y,y+bh-1) or xx in (x,x+bw-1):border.append(v)
    bg=sorted(border)[len(border)//2]
    if max(values)-min(values)<80 or sum(abs(v-bg)<30 for v in border)/len(border)<.65:return None
    count=0
    for yy in range(y,y+bh):
        for xx in range(x,x+bw):
            i=(yy*w+xx)*4
            if abs(sum(p[i:i+3])/3-bg)>=80:out[i:i+4]=bytes((255,255,255,255));count+=1
    if not .015<count/(bw*bh)<.65:return None
    return w,h,out


def generated_checks(item,image,reading):
    checks={};geo=R.layout(item,image[:2]);readings=list(exact_words(reading,image[:2]))
    if reading['status']!='PASS' or len({a['family'] for a,_ in readings})<2:
        return dict(generated_geometry=result('UNVERIFIED',reason='Нет точных OCR-боксов двух семей'))
    roles=C.roles(item['effective_snapshot']); all_metrics=[]
    for a,words in readings:
        remaining=list(words)
        for role in roles:
            selected=[]
            for token in role['text'].split():
                candidates=[w for w in remaining if w['text']==token and
                    (role['role']!='left_label' or w['bbox'][0]+w['bbox'][2]<=image[0]/2) and
                    (role['role']!='right_label' or w['bbox'][0]>=image[0]/2)]
                if not candidates:
                    checks['generated_geometry']=result('FAIL',reason='Подпись на неверной стороне или пропущено слово');continue
                # Headline above the labels, CTA below them; duplicates consume one occurrence.
                word=sorted(candidates,key=lambda w:w['bbox'][1],reverse=role['role']=='cta')[0]
                remaining.remove(word);selected.append(word)
            metrics=[];lines={}
            for word in selected:
                box=word['bbox']
                if not inside(box,geo['safe']):checks['generated_geometry']=result('FAIL',reason='outside_9x16_safe_zone')
                lines.setdefault(word['line'],[]).append(word)
            minimum=C.catalogue()['min_letter_px'][role['role']]
            # One big word must not hide small ones: every word is measured. A word of
            # x-height letters is about 0.6 of the full letter height.
            for word in selected:
                word_px=word['bbox'][3]*360/image[0]
                if word_px<minimum*.6:
                    metrics.append(result('FAIL',mobile_px=word_px,reason='OCR word letters too small',word=word['text']))
            for line,words_in_line in lines.items():
                boxes=[w['bbox'] for w in words_in_line]
                x=min(b[0] for b in boxes);y=min(b[1] for b in boxes)
                line_box=[x,y,max(b[0]+b[2] for b in boxes)-x,max(b[1]+b[3] for b in boxes)-y]
                if line_box[3]*360/image[0]<minimum:
                    metrics.append(result('FAIL',mobile_px=line_box[3]*360/image[0],reason='OCR line letters too small',line=line))
                    continue
                mask=(image[0],image[1],bytearray(bytes((0,0,0,255))*(image[0]*image[1])))
                verified=True
                for box in boxes:
                    word_mask=inferred_mask(image,box)
                    if word_mask is None:verified=False;break
                    bx,by,bw,bh=pixel_box(box,image[:2])
                    for yy in range(by,by+bh):
                        start=(yy*image[0]+bx)*4;end=start+bw*4
                        mask[2][start:end]=word_mask[2][start:end]
                metric=(letter_metrics(image,mask,pixel_box(line_box,image[:2],2),role['role'],minimum,C.catalogue()['min_contrast'])
                        if verified else result('UNVERIFIED',reason='Буквы нельзя отделить от фотографии'))
                metric.update(line=line,ocr_box=line_box);metrics.append(metric)
            statuses=[m['status'] for m in metrics]
            status='FAIL' if 'FAIL' in statuses else 'UNVERIFIED' if not statuses or 'UNVERIFIED' in statuses else 'PASS'
            all_metrics.append(dict(role=role['role'],variant=a['variant'],family=a['family'],status=status,words=selected,metrics=metrics))
    checks.setdefault('generated_geometry',result('PASS'))
    statuses=[m['status'] for m in all_metrics]
    checks['generated_letters']=result('FAIL' if 'FAIL' in statuses else 'UNVERIFIED' if 'UNVERIFIED' in statuses or not statuses else 'PASS',readings=all_metrics)
    return checks


def difference(image, areas):
    a, b = [PX.crop(image, box) for box in areas]
    if a[:2] != b[:2]: return result('UNVERIFIED', reason='action regions are not aligned')
    changed = sum(max(abs(a[2][i+c]-b[2][i+c]) for c in range(3)) > 20 for i in range(0,len(a[2]),4))
    fraction = changed/(a[0]*a[1])
    return result('PASS' if fraction >= C.catalogue()['min_changed_fraction'] else 'FAIL',
                  changed_fraction=fraction, reason='Pixel difference is not semantic understanding')


def divider(image,box,route,panels=()):
    w,h,p=image;x,y,bw,bh=pixel_box(box,(w,h));hits=0;count=0
    if not bh:return result('FAIL',reason='empty divider')
    for yy in range(y,y+bh):
        if any(inside([x+bw/2,yy,0,0],panel) for panel in panels):continue
        count+=1
        i=(yy*w+x+bw//2)*4
        if min(p[i:i+3])>=240:hits+=1
    fraction=hits/count if count else 0
    return result('PASS' if fraction>=.95 else 'FAIL' if route=='overlay' else 'UNVERIFIED',observed_fraction=fraction,box=box)


def binding(item, bdir, evidence):
    if evidence.get('spec_sha256') != C.spec_hash(item): raise ValueError('stale specification SHA')
    for field, sha in (('final','media_sha256'),('plate','plate_sha256'),('textless','textless_sha256'),('mask','mask_sha256')):
        if field == 'mask' and evidence.get(field) is None: continue
        path = R.contained(Path(bdir) / evidence[field], bdir)
        if file_sha(path) != evidence.get(sha): raise ValueError('stale SHA: ' + field)
    return True


def qa_one(item,bdir,engine=None,runner=None):
    from prompt_builder import load_presets
    bdir=Path(bdir);folder=bdir/'comparison'/item['id'];e=read_json(folder/'render.json',{})
    try:
        binding(item,bdir,e)
        if C.flags(load_presets(),item,read_json(bdir/'batch.json').get('result_state')):raise ValueError('contract changed')
    except (ValueError,KeyError,OSError,TypeError) as exc:return result('UNVERIFIED',reason=str(exc),version=VERSION)
    image=PX.read(bdir/e['final']);plate=PX.read(bdir/e['plate']);geo=e['layout'];checks={}
    rw,rh=map(int,item['ratio'].split(':'))
    checks['technical']=result('PASS' if (image[:2]==R.RATIOS[item['ratio']] if item['route']=='overlay' else min(image[:2])>=360 and abs(image[0]/image[1]-rw/rh)<=.003) else 'FAIL')
    batch=OCRBatch(runner,engine,root=C.ROOT) if runner else LocalOCRBatch(None,engine,root=C.ROOT)
    queued=[]
    def queue(key,path,text,unordered=False):
        found=batch.add(path,text);queued.append((key,text,found,unordered))
    if item['route']=='overlay':
        checks['geometry']=geometry(item,geo,e.get('measured'))
        checks['fonts']=result('PASS' if e.get('fonts')=={k:v['sha256'] for k,v in R.fonts().items()} else 'FAIL')
        queue('plate_ocr',bdir/e['plate'],'')
        mask=PX.read(bdir/e['mask']) if e.get('mask') else None
        for row in geo['roles']:
            role=row['role'];box=pixel_box(row['box'],image[:2],8*image[0]/1080)
            path=folder/(role+'.png');PX.write(path,PX.crop(image,box));queue(role+'_ocr',path,row['text'])
            checks[role+'_letters']=letter_metrics(image,mask,box,role,C.catalogue()['min_letter_px'][role],C.catalogue()['min_contrast']) if mask else result('UNVERIFIED',reason='Нет маски букв')
        outside=folder/'outside.png';PX.write(outside,erased(image,[r['box'] for r in geo['roles']]+[geo['divider']]))
        queue('outside_ocr',outside,'')
        checks['divider']=divider(image,geo['divider'],item['route'],[r.get('panel_box',r['box']) for r in geo['roles']])
    else:
        all_text=' '.join(r['text'] for r in C.roles(item['effective_snapshot']))
        queue('full_ocr',bdir/e['final'],all_text,True)
        checks['textless']=result('PASS' if e.get('mask_valid') else 'UNVERIFIED',reason='Generated mask must not hide action')
    batch.finish()
    for key,text,found,unordered in queued:checks[key]=reconcile(text,found['ocr_attempts'],junk_allowed=not bool(text),unordered=unordered)
    if item['route']=='generated':checks.update(generated_checks(item,image,checks['full_ocr']))
    # Photo action rectangles are evaluated in the final canvas coordinate system.
    photo=PX.read(bdir/e['textless']) if item['route']=='overlay' else image
    checks['difference']=difference(photo,geo['actions'])
    checks['continuity']=result('UNVERIFIED',same=item['effective_snapshot']['comparison']['pair']['same'],
        changed=item['effective_snapshot']['comparison']['pair']['changed'],reason='Identity and meaning require human blind observation')
    technical=[v['status'] for k,v in checks.items() if k!='continuity']
    status='FAIL' if 'FAIL' in technical else 'UNVERIFIED' if 'UNVERIFIED' in technical else 'PASS'
    injected=engine is not None or runner is not None or e.get('injected',False)
    if injected and status=='PASS':status='UNVERIFIED'
    artifacts={str(path.relative_to(bdir)):file_sha(path) for path in folder.glob('*.png')}
    return result(status,checks=checks,version=VERSION,spec_sha256=C.spec_hash(item),media_sha256=e['media_sha256'],
        textless_sha256=e['textless_sha256'],render_sha256=digest(e),artifacts=artifacts,ocr_work=batch.stats,
        policy_sha256=digest(C.catalogue()),injected=injected,at=now_iso())


def qa_batch(batch, engine=None):
    bdir=Path(batch); manifest=read_json(bdir/'batch.json'); output={}
    if manifest.get('mode')!='comparison':raise ValueError('Нужен comparison batch')
    with state_lock(bdir):
        for item in manifest['items']:
            q=qa_one(item,bdir,engine); write_json(bdir/'comparison'/item['id']/'qa.json',q); output[item['id']]=q
    return output


def current(item,bdir):
    bdir=Path(bdir); folder=bdir/'comparison'/item['id']; e=read_json(folder/'render.json',{})
    binding(item,bdir,e); q=read_json(folder/'qa.json',{})
    if (q.get('version')!=VERSION or q.get('status')!='PASS' or q.get('injected') or e.get('injected') or q.get('spec_sha256')!=C.spec_hash(item) or
            q.get('media_sha256')!=e['media_sha256'] or q.get('textless_sha256')!=e['textless_sha256'] or
            q.get('render_sha256')!=digest(e) or q.get('policy_sha256')!=digest(C.catalogue())):
        raise ValueError('comparison QA missing, failed or stale')
    for path,sha in q.get('artifacts',{}).items():
        if file_sha(R.contained(bdir/path,bdir))!=sha:raise ValueError('comparison evidence SHA changed')
    C.verify_batch(read_json(bdir/'batch.json'),read_json(bdir/'batch.json').get('result_state'),sending=False)
    return e,q


def blind(batch,iid,reviewer,seen,understood):
    C.human(reviewer,seen)
    if understood not in ('yes','no'):raise ValueError('understood: yes|no')
    bdir=Path(batch); manifest=read_json(bdir/'batch.json'); item=next(i for i in manifest['items'] if i['id']==iid)
    with state_lock(bdir):
        e,q=current(item,bdir)
        record=dict(reviewer=reviewer,seen=seen,understood=understood,media_sha256=e['media_sha256'],
                    textless_sha256=e['textless_sha256'],spec_sha256=C.spec_hash(item),qa_sha256=digest(q),
                    protocol='Look at textless PNG for one second before reading the brief; describe comparison, change and implied promise.',at=now_iso())
        write_json(bdir/'comparison'/iid/'blind.json',record)
    return record


def gate(item,bdir):
    e,q=current(item,bdir); record=read_json(Path(bdir)/'comparison'/item['id']/'blind.json',{})
    C.human(record.get('reviewer',''),record.get('seen',''))
    if (record.get('understood')!='yes' or record.get('media_sha256')!=e['media_sha256'] or
            record.get('textless_sha256')!=e['textless_sha256'] or record.get('spec_sha256')!=C.spec_hash(item) or record.get('qa_sha256')!=digest(q)):
        raise ValueError('Нужно актуальное comparison blind --understood yes от Max')
    return True


def critic(batch,iid,runner=None):
    bdir=Path(batch); manifest=read_json(bdir/'batch.json'); item=next(i for i in manifest['items'] if i['id']==iid)
    folder=bdir/'comparison'/iid; e=read_json(folder/'render.json'); binding(item,bdir,e)
    if not e.get('mask_valid'):raise ValueError('Версия без текста скрывает действие или не проверена')
    path=bdir/e['textless']; before=file_sha(path)
    prompt='Describe only this textless image, without inferring a product. Return a JSON object with string observations for: '+', '.join(RUBRIC)+'. No verdict, no approval. This is advisory only.'
    if runner is None:
        from cp_runtime import codex_json
        answer=codex_json(prompt,[str(path)],Path(manifest['result_state']))
    else:answer=runner(prompt,[str(path)])
    if not isinstance(answer,dict) or set(answer)!=set(RUBRIC) or any(not isinstance(v,str) or not v for v in answer.values()):
        raise ValueError('Нужны наблюдения по всем пунктам рубрики сравнения')
    binding(item,bdir,e)
    if file_sha(path)!=before:raise ValueError('PNG changed during critic')
    record=dict(observations=answer,advisory_only=True,media_sha256=e['media_sha256'],textless_sha256=before,spec_sha256=C.spec_hash(item))
    write_json(folder/'critic.json',record)
    return record
