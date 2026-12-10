"""Explicit hash-bound text-free exceptions; never inferred from visual flags."""
import math
import re
import struct
from pathlib import Path
from datetime import datetime
from anim_compile import Refusal, file_hash, digest

POLICY='reviewed-false-positive/v1'


def validate_review(review,item,root):
    if not isinstance(review,dict) or review.get('policy')!=POLICY or review.get('decision')!='reviewed_false_positive':
        raise Refusal('art_text_review','versioned explicit decision required')
    if review.get('asset_sha256')!=item['sha256'] or review.get('size')!=item['size']:
        raise Refusal('art_text_review','asset hash/size changed')
    reviewer=review.get('reviewer','')
    if not isinstance(reviewer,str) or not reviewer.strip() or re.search(r'^(auto|visual flag|unknown)$',reviewer,re.I):
        raise Refusal('art_text_review','named reviewer required')
    if not isinstance(review.get('reason'),str) or not review['reason'].strip():raise Refusal('art_text_review','reason required')
    try:
        dt=datetime.fromisoformat(review['at'].replace('Z','+00:00'))
        if dt.tzinfo is None:raise ValueError()
    except (KeyError,ValueError,TypeError):raise Refusal('art_text_review','timestamp with timezone required')
    root=Path(root).resolve()
    def artifact(rec):
        p=(root/rec.get('file','')).resolve()
        if not p.is_relative_to(root/'assets') or not p.is_file() or file_hash(p)!=rec.get('sha256'):
            raise Refusal('art_text_review','missing/tampered evidence artifact')
        if rec.get('source_sha256')!=item['sha256']:raise Refusal('art_text_review','evidence source hash changed')
        raw=p.read_bytes()
        if raw[:8]!=b'\x89PNG\r\n\x1a\n' or raw[12:16]!=b'IHDR':raise Refusal('art_text_review','PNG evidence required')
        return list(struct.unpack('>II',raw[16:24]))
    attempts=review.get('attempts',[])
    if [a.get('variant') for a in attempts]!=['original','x2','inv_x2']:
        raise Refusal('art_text_review','fixed full-image attempts required')
    def evidence(rec):
        size=artifact(rec)
        raw=rec.get('raw_ocr')
        if not isinstance(raw,dict) or raw.get('schema')!='windows.ocr-geometry/v1' or not raw.get('engine_version'):
            raise Refusal('art_text_review','raw structured OCR required')
        if size!=[raw.get('width'),raw.get('height')]:raise Refusal('art_text_review','OCR dimensions differ from pixels')
        if digest(raw)!=rec.get('raw_ocr_sha256'):raise Refusal('art_text_review','raw OCR evidence changed')
        hits=[]
        for line in raw.get('lines',[]):
            if line.get('text') and not line.get('words'):raise Refusal('art_text_review','unlocalized hit')
            for word in line.get('words',[]):
                b=word.get('bbox')
                if not isinstance(b,list) or len(b)!=4 or any(type(v) not in (int,float) or not math.isfinite(v) for v in b) or min(b[2:])<=0:
                    raise Refusal('art_text_review','invalid hit bbox')
                if b[0]<0 or b[1]<0 or b[0]+b[2]>size[0] or b[1]+b[3]>size[1]:raise Refusal('art_text_review','hit outside evidence pixels')
                hits.append(dict(text=word['text'],bbox=b))
        decisions=rec.get('hit_reviews',[])
        if len(decisions)!=len(hits):raise Refusal('art_text_review','every hit requires review')
        for hit,decision in zip(hits,decisions):
            if decision.get('hit')!=hit or decision.get('decision')!='non_text_texture' or not decision.get('reason','').strip() or decision.get('readable_text') is not False:
                raise Refusal('art_text_review','real text/unreviewed hit cannot be waived')
    for attempt in attempts:
        evidence(attempt)
        multiplier=1 if attempt['variant']=='original' else 2
        if artifact(attempt)!=[v*multiplier for v in item['size']]:raise Refusal('art_text_review','fixed scale attempt has wrong dimensions')
        transform={'original':'identity','x2':'scale=iw*2:-1:flags=lanczos','inv_x2':'format=gray,negate,scale=iw*2:-1:flags=lanczos'}[attempt['variant']]
        if attempt.get('transform')!=transform:raise Refusal('art_text_review','fixed transform required')
    if attempts[0]['sha256']!=item['sha256']:
        raise Refusal('art_text_review','original pixels differ')
    original=attempts[0]['raw_ocr']
    if [l['text'] for l in original['lines']]!=item['text_free']['ocr_lines']:
        raise Refusal('art_text_review','raw lines must remain unchanged')
    tiles=review.get('tiles',[]);w,h=item['size'];boxes=[]
    edge=review.get('tile_edge_px');overlap=review.get('tile_overlap_px')
    if type(edge) is not int or not 512<=edge<=768 or type(overlap) is not int or not 64<=overlap<=96:
        raise Refusal('art_text_review','fixed overlapping tile policy required')
    for tile in tiles:
        evidence(tile);b=tile.get('bbox')
        if not isinstance(b,list) or len(b)!=4 or any(type(v) is not int for v in b) or min(b[2:])<=0 or b[0]<0 or b[1]<0 or b[0]+b[2]>w or b[1]+b[3]>h:
            raise Refusal('art_text_review','invalid tile coverage')
        boxes.append(b)
        if artifact(tile)!=b[2:]:raise Refusal('art_text_review','tile pixels differ from coverage bbox')
    # Sweep every tile edge: union must cover every source pixel including edges.
    from anim_qa import union_area
    if not boxes or union_area(boxes)!=w*h:raise Refusal('art_text_review','incomplete whole-asset tile coverage')
    grid=[[x,y,min(edge,w-x),min(edge,h-y)] for y in range(0,h,edge-overlap) for x in range(0,w,edge-overlap)]
    if sorted(boxes)!=sorted(grid):raise Refusal('art_text_review','tile coverage differs from fixed overlapping grid')
    if review.get('native_resolution_inspected') is not True or review.get('disputed_tiles_inspected') is not True:
        raise Refusal('art_text_review','native and enlarged disputed tiles must be inspected')
    return review
