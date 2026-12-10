"""Offline, registry-only art resolution. No user paths or generation calls."""
from __future__ import annotations

import re
import struct
import math
import json
import shutil
import zlib
from contextlib import contextmanager
from pathlib import Path

from anim_compile import HERE, PRESETS, Refusal, digest, file_hash, read

REGISTRY = HERE / 'assets' / 'anim_art' / 'registry.json'


@contextmanager
def store(root):
    """Scoped registry, pixel root and configuration paths, including personas.

    CLI uses the staging defaults. Mutation tests supply a complete private root.
    """
    global HERE, PRESETS, REGISTRY
    previous=HERE,PRESETS,REGISTRY
    HERE=Path(root).resolve();PRESETS=HERE/'presets/anim';REGISTRY=HERE/'assets/anim_art/registry.json'
    try:
        yield
    finally:
        HERE,PRESETS,REGISTRY=previous


def norm_box(value, where):
    if (not isinstance(value,list) or len(value)!=4 or
        any(type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=1 for v in value) or
        min(value[2:])<=0 or value[0]+value[2]>1 or value[1]+value[3]>1):
        raise Refusal('art_roi',where)
    return value


def alpha_bounds(raw):
    """Decode noninterlaced 8-bit RGBA PNG alpha, including all five PNG filters.

    No optional imaging dependency at offline ingest. Other PNG encodings refuse
    honestly; the incoming art must be exported as ordinary RGBA PNG.
    """
    width,height,depth,color,compression,filtering,interlace=struct.unpack('>IIBBBBB',raw[16:29])
    if (depth,color,compression,filtering,interlace)!=(8,6,0,0,0):raise Refusal('art_alpha','8-bit noninterlaced RGBA PNG required')
    if not 0<width<=8192 or not 0<height<=8192:raise Refusal('art_alpha','size limit 8192')
    pos=8;parts=[]
    while pos<len(raw):
        if pos+12>len(raw):raise Refusal('art_png','truncated chunk')
        n=struct.unpack('>I',raw[pos:pos+4])[0];typ=raw[pos+4:pos+8];chunk=raw[pos+8:pos+8+n]
        if pos+12+n>len(raw) or zlib.crc32(typ+chunk)&0xffffffff!=struct.unpack('>I',raw[pos+8+n:pos+12+n])[0]:raise Refusal('art_png','chunk CRC')
        if typ==b'IDAT':parts.append(chunk)
        pos+=n+12
        if typ==b'IEND':break
    limit=(width*4+1)*height;dec=zlib.decompressobj();pixels=dec.decompress(b''.join(parts),limit+1)
    if len(pixels)!=limit or not dec.eof:raise Refusal('art_png','invalid decompressed size')
    prev=bytearray(width*4);offset=0;left=width;right=0;top=height;bottom=0;minimum=255
    for y in range(height):
        f=pixels[offset];row=bytearray(pixels[offset+1:offset+1+width*4]);offset+=1+width*4
        if f>4:raise Refusal('art_png','unknown filter')
        for x in range(len(row)):
            a=row[x-4] if x>=4 else 0;b=prev[x];c=prev[x-4] if x>=4 else 0
            if f==1:predict=a
            elif f==2:predict=b
            elif f==3:predict=(a+b)//2
            elif f==4:
                p=a+b-c;pa,pb,pc=abs(p-a),abs(p-b),abs(p-c)
                predict=a if pa<=pb and pa<=pc else b if pb<=pc else c
            else:predict=0
            row[x]=(row[x]+predict)&255
        for x in range(width):
            alpha=row[x*4+3];minimum=min(minimum,alpha)
            if alpha:left=min(left,x);right=max(right,x+1);top=min(top,y);bottom=max(bottom,y+1)
        prev=row
    if right<=left or bottom<=top or minimum!=0:raise Refusal('art_alpha','nonempty object on transparent background required')
    return [left/width,top/height,(right-left)/width,(bottom-top)/height]


def contract(item):
    """New kind contracts; legacy background/rectangle surface records stay valid."""
    kind=item['kind']
    tf=item.get('text_free',{})
    if isinstance(tf,dict) and 'ocr_lines' in tf and tf['ocr_lines']!=[]:
        from anim_art_review import validate_review
        validate_review(tf.get('review'),item,HERE)
    if kind=='hero':
        for key in ('hero_bbox','face_roi','negative_space_roi'):norm_box(item.get(key),key)
        p=item.get('focal_point')
        if not isinstance(p,list) or len(p)!=2 or any(type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=1 for v in p):
            raise Refusal('art_roi','focal_point')
        box=item['hero_bbox'];face=item['face_roi']
        if not box[0]<=p[0]<=box[0]+box[2] or not box[1]<=p[1]<=box[1]+box[3]:raise Refusal('art_roi','focal point outside hero')
        if face[0]<box[0] or face[1]<box[1] or face[0]+face[2]>box[0]+box[2] or face[1]+face[3]>box[1]+box[3]:
            raise Refusal('art_roi','face outside hero')
        if item.get('persona_id') not in read(HERE/'presets'/'personas.json') or not item.get('casting_label'):
            raise Refusal('art_persona')
    elif kind=='object':
        norm_box(item.get('alpha_bbox'),'alpha_bbox')
        if item.get('color_mode')!='RGBA':raise Refusal('art_alpha','RGBA required')
    elif kind=='surface' and 'corners' in item:
        cs=item['corners'];b=norm_box(item.get('surface_norm'),'surface_norm')
        # Current compositor is centre-cover + affine camera, no homography/skew.
        expected=[[b[0],b[1]],[b[0]+b[2],b[1]],[b[0]+b[2],b[1]+b[3]],[b[0],b[1]+b[3]]]
        if item.get('transform')!='affine' or not isinstance(cs,list) or len(cs)!=4 or any(
            not isinstance(p,list) or len(p)!=2 or any(type(v) not in (int,float) or not math.isfinite(v) for v in p) for p in cs):
            raise Refusal('art_surface','affine corners required')
        if any(abs(a-b)>1e-6 for p,q in zip(cs,expected) for a,b in zip(p,q)):
            raise Refusal('unsupported_surface_geometry','frontal affine rectangle required; no perspective fallback')
    if kind in ('hero','object') or 'corners' in item:
        tf=item.get('text_free',{})
        if not isinstance(tf,dict) or not tf.get('visual_checked') or not tf.get('visual_by') or not tf.get('visual_note'):
            raise Refusal('art_visual_check','text-free OCR and explicit visual evidence required')
        if tf.get('ocr_lines')!=[]:
            from anim_art_review import validate_review
            validate_review(tf.get('review'),item,HERE)
        if not item.get('allowed_families') or any(t not in __import__('anim_compile').TEMPLATES for t in item['allowed_families']):
            raise Refusal('art_families')


def layout_policy(tmpl, layout):
    policy=dict(tmpl)
    requirement=tmpl.get('art_requirements',{}).get(layout)
    if requirement:
        policy['art_kinds']=requirement.get('kinds', [requirement['kind']])
        if 'art_ids' in requirement:
            policy['_art_ids']=requirement['art_ids']
        policy['_reuse_families']=requirement.get('reuse_families', [])
    elif tmpl['id'] in ('A15','A16'):
        policy['art_kinds']=[]
    elif tmpl['id'] in ('A05','A10','A14'):
        policy['art_kinds']=[]
    else:
        policy['art_kinds']=[k for k in tmpl['art_kinds'] if k!='hero']
    policy['_layout']=layout
    return policy


def load():
    data = read(REGISTRY)
    if data.get('schema') != 'persprotect.anim-art/v1' or not isinstance(data.get('items'), list):
        raise Refusal('art_registry')
    if not all(isinstance(i,dict) for i in data['items']):
        raise Refusal('art_registry', 'item must be an object')
    ids = [i.get('art_id') for i in data['items']]
    if len(set(ids)) != len(ids):
        raise Refusal('art_registry', 'duplicate art ID')
    for i in data['items']:
        if not isinstance(i,dict):
            raise Refusal('art_registry', 'item must be an object')
        if (not re.fullmatch(r'[A-Za-z0-9_-]+', i.get('art_id', ''))
                or i.get('ratio') not in ('9:16', '4:5', '1:1') or i.get('kind') not in ('background', 'surface','hero','object')
                or not re.fullmatch(r'[a-f0-9]{64}', i.get('sha256', ''))
                or not i.get('provenance') or not i.get('text_free')):
            raise Refusal('art_registry', i.get('art_id'))
        size=i.get('size')
        if not isinstance(size,list) or len(size)!=2 or any(type(v) is not int or v<=0 for v in size):
            raise Refusal('art_registry', 'invalid size')
        surface = i.get('surface_norm')
        if i['kind'] == 'surface':
            if (not isinstance(surface, list) or len(surface) != 4
                    or any(type(v) not in (int, float) or not 0 <= v <= 1 for v in surface)
                    or min(surface[2:]) <= 0 or surface[0]+surface[2] > 1 or surface[1]+surface[3] > 1):
                raise Refusal('art_surface', i['art_id'])
        elif surface is not None:
            raise Refusal('art_surface', i['art_id'])
        contract(i)
    return data


def record(art_id):
    item = next((i for i in load()['items'] if i['art_id'] == art_id), None)
    if item is None:
        raise Refusal('unknown_art', art_id)
    return item


def path(item):
    candidate = (HERE / item['file']).resolve()
    if not candidate.is_relative_to((HERE / 'assets' / 'anim_art').resolve()) or candidate.suffix != '.png':
        raise Refusal('art_path')
    return candidate


def verify(item, text=False, ocr=None, *, pixel_path=None):
    issues = []
    try:
        p = Path(pixel_path) if pixel_path is not None else path(item)
        raw = p.read_bytes()
        if file_hash(p) != item['sha256']:
            issues.append('sha256 mismatch')
        if raw[:8] != b'\x89PNG\r\n\x1a\n' or raw[12:16] != b'IHDR':
            issues.append('invalid PNG')
        else:
            size = list(struct.unpack('>II', raw[16:24]))
            if size != item['size']:
                issues.append('size mismatch')
            a, b = map(int, item['ratio'].split(':'))
            if min(size)<=0 or abs(size[0]/max(1,size[1]) - a/b) > .01:
                issues.append('ratio mismatch')
        contract(item)
        if item['kind']=='object':
            bounds=alpha_bounds(raw)
            if any(abs(a-b)>1/max(item['size']) for a,b in zip(item['alpha_bbox'],bounds)):issues.append('alpha bbox mismatch')
        lines = None
        if text:
            if ocr is None:
                from textcheck import ocr as line_ocr,ocr_structured
                ocr=ocr_structured if item.get('text_free',{}).get('review') else line_ocr
            lines = ocr(p)
            from textcheck import evidence_lines
            raw=lines;lines=evidence_lines(lines)
            if lines:
                review=item.get('text_free',{}).get('review')
                if not review or not isinstance(raw,dict) or raw!=review['attempts'][0]['raw_ocr']:
                    issues.append('art contains text/new or unlocalized hits require review')
        return dict(status='FAIL' if issues else 'UNVERIFIED' if text and lines is None else 'PASS',
                    issues=issues, sha256=item['sha256'], size=item['size'], ocr_lines=lines)
    except (OSError, ValueError, KeyError, struct.error, zlib.error, Refusal) as exc:
        return dict(status='FAIL', issues=[str(exc)])


def reference(item):
    if verify(item)['status'] != 'PASS':
        raise Refusal('art_tamper', item['art_id'])
    return dict(art_id=item['art_id'], sha256=item['sha256'], record_sha256=digest(item))


def compatible(snapshot, tmpl, ratio, concept=None):
    """Scene matches first, then explicitly angle-compatible backgrounds. Stable order."""
    rules = read(PRESETS / 'art_selection.json')
    scenes = [snapshot.get('scene')] + (concept or {}).get('alt_scenes', [])
    scene_rank = {s: i for i, s in enumerate(dict.fromkeys(scenes))}
    desired = '4:5' if ratio == '1:1' else ratio
    candidates = []
    for i in load()['items']:
        if '_art_ids' in tmpl and i['art_id'] not in tmpl['_art_ids']:continue
        if (i['ratio'] != desired and not (ratio=='1:1' and i['ratio']=='1:1')) or i['kind'] not in tmpl['art_kinds']:
            continue
        reused = bool(set(i.get('allowed_families', [])) & set(tmpl.get('_reuse_families', [])))
        if i.get('allowed_families') and tmpl['id'] not in i['allowed_families'] and not reused:continue
        if tmpl.get('_layout')=='photo_band' and i['art_id'] not in rules.get('photo_bands',{}):continue
        if i['kind']=='hero':
            personas=read(HERE/'presets'/'personas.json')
            persona=personas[i['persona_id']]
            if persona.get('dossier') not in (concept or {}).get('personas',[]):continue
        if i['kind'] == 'surface':
            if i['art_id'] not in rules['surfaces'].get(tmpl['id'], []) and tmpl['id'] not in i.get('allowed_families',[]) and not reused:
                continue
            rank = 0
        elif i.get('scene') in scene_rank:
            rank = scene_rank[i.get('scene')]
        elif snapshot['angle'] in rules['scene_angles'].get(i.get('scene'), []):
            rank = len(scene_rank) + 1
        else:
            continue
        candidates.append((rank, i['art_id'], i))
    return [i for _, _, i in sorted(candidates)]


def add_art(file, kind, ratio, roi, art_id, scene, families, provenance, visual_checked=False,
            visual_by='', visual_note='', persona_id=None, casting_label=None, engine=None, text_review=None):
    """Offline ingest. No generation, approvals or mutation of existing entries."""
    from core import state_lock, write_json, now_iso
    src=Path(file).resolve()
    incoming=(HERE/'assets'/'anim_art_incoming').resolve()
    if not src.is_relative_to(incoming) or not src.is_file() or src.suffix.lower()!='.png':
        raise Refusal('art_incoming','PNG under assets/anim_art_incoming required')
    if not visual_checked or not visual_by.strip() or not visual_note.strip():raise Refusal('art_visual_check')
    if not re.fullmatch(r'[A-Za-z0-9_-]+',art_id):raise Refusal('art_id')
    if kind not in ('hero','object','surface','background') or ratio not in ('9:16','4:5','1:1'):raise Refusal('art_kind_ratio')
    if not isinstance(roi,dict) or not isinstance(provenance,dict) or not provenance:raise Refusal('art_metadata')
    if not isinstance(families,list) or not families or len(set(families))!=len(families) or any(t not in __import__('anim_compile').TEMPLATES for t in families):raise Refusal('art_families')
    from textcheck import ocr, ocr_structured, evidence_lines
    raw_ocr=(engine or (ocr_structured if text_review is not None else ocr))(src);lines=evidence_lines(raw_ocr)
    if lines is None:raise Refusal('art_ocr_unavailable',code=5)
    if lines and text_review is None:raise Refusal('art_contains_text',code=4)
    raw=src.read_bytes()
    if raw[:8]!=b'\x89PNG\r\n\x1a\n' or raw[12:16]!=b'IHDR':raise Refusal('art_png')
    size=list(struct.unpack('>II',raw[16:24]))
    allowed={'hero':{'hero_bbox','face_roi','focal_point','negative_space_roi'},'object':{'alpha_bbox'},
             'surface':{'surface_norm','corners'},'background':{'negative_space_roi'}}[kind]
    if set(roi)!=allowed:raise Refusal('art_roi','required: '+','.join(sorted(allowed)))
    if kind=='background':norm_box(roi['negative_space_roi'],'negative_space_roi')
    item=dict(art_id=art_id,file='assets/anim_art/'+art_id+'.png',sha256=file_hash(src),size=size,
              ratio=ratio,kind=kind,scene=scene,allowed_families=families,provenance=provenance,
              text_free=dict(ocr_lines=lines,engine='windows.media.ocr en-US',checked_at=now_iso(),
                             visual_checked=True,visual_by=visual_by,visual_note=visual_note),**roi)
    if kind=='hero':item.update(persona_id=persona_id,casting_label=casting_label)
    if text_review is not None:
        from anim_art_review import validate_review
        validate_review(text_review,item,HERE)
        if not isinstance(raw_ocr,dict) or raw_ocr!=text_review['attempts'][0]['raw_ocr']:
            raise Refusal('art_text_review','incoming OCR differs from reviewed hits')
        item['text_free'].update(review=text_review,verification='reviewed_false_positive')
    if kind=='object':item['color_mode']='RGBA'
    if kind=='surface':item['transform']='affine'
    contract(item)
    dest=path(item)
    # Validate the incoming pixels before copying or committing the registry.
    checked=verify(item,pixel_path=src)
    if checked['status']!='PASS':raise Refusal('art_integrity',checked['issues'])
    with state_lock(REGISTRY.parent):
        data=load()
        if any(i['art_id']==art_id for i in data['items']) or dest.exists():raise Refusal('duplicate_art')
        shutil.copyfile(src,dest)
        try:
            data['items'].append(item);write_json(REGISTRY,data)
        except Exception:
            dest.unlink();raise
    return item


def select(snapshot, tmpl, ratio, concept=None):
    candidates = compatible(snapshot, tmpl, ratio, concept)
    return reference(candidates[0]) if candidates else None


def validate(ref, snapshot, tmpl, ratio, concept=None):
    if ref is None:
        return None
    if not isinstance(ref, dict) or set(ref) != {'art_id', 'sha256', 'record_sha256'}:
        raise Refusal('art_reference')
    item = record(ref['art_id'])
    if reference(item) != ref:
        raise Refusal('art_tamper', ref['art_id'])
    if item['art_id'] not in [i['art_id'] for i in compatible(snapshot, tmpl, ratio, concept)]:
        raise Refusal('incompatible_art', ref['art_id'])
    return item


def surface_box(ref, width, height, bbox=None):
    """Map the registered blank rectangle through the same centre-cover crop as CSS."""
    item = record(ref['art_id'])
    iw, ih = item['size']
    bx,by,bw,bh = bbox or [0,0,width,height]
    scale = max(bw/iw, bh/ih)
    x, y, w, h = item['surface_norm']
    x,y,w,h = [(x*iw-iw/2)*scale+bw/2+bx, (y*ih-ih/2)*scale+bh/2+by,
               w*iw*scale, h*ih*scale]
    # The CSS image viewport clips the cover crop. Only its visible blank surface
    # can contain text (important for the booklet hero above the bottom cards).
    right,bottom=min(x+w,bx+bw),min(y+h,by+bh)
    x,y=max(x,bx),max(y,by)
    return [x,y,max(0,right-x),max(0,bottom-y)]


def hero_mapping(item, viewport, layout):
    """Explicit face/context cover; independent from the historical hero-contain."""
    x,y,w,h=viewport;iw,ih=item['size'];scale=max(w/iw,h/ih)
    ox=x+(w-iw*scale)/2;oy=y+(h-ih*scale)/2
    if layout=='hero_top_band':
        # Width-preserving top crop, bounded by image edges and full face inset.
        scale=w/iw;ox=x
        face_bottom=(item['face_roi'][1]+item['face_roi'][3])*ih*scale
        oy=min(y,y+h-16-face_bottom)
        if ih*scale+oy<y+h:raise Refusal('hero_crop','photo cannot fill viewport')
    def mapped(box):
        a,b,c,d=box;return [ox+a*iw*scale,oy+b*ih*scale,c*iw*scale,d*ih*scale]
    face=mapped(item['face_roi']);hero=mapped(item['hero_bbox'])
    if face[0]<x+16-1e-6 or face[1]<y+16-1e-6 or face[0]+face[2]>x+w-16+1e-6 or face[1]+face[3]>y+h-16+1e-6:
        raise Refusal('hero_crop','face+16px inset cannot be preserved')
    visible=[max(x,hero[0]),max(y,hero[1]),min(x+w,hero[0]+hero[2])-max(x,hero[0]),min(y+h,hero[1]+hero[3])-max(y,hero[1])]
    return dict(policy='face-context-cover/v1',scale=scale,origin=[ox,oy],face=face,visible_hero=visible,
                context_roi=item['hero_bbox'],context_may_crop=True,face_inset_px=16)
