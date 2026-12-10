"""A/B pixel and exact, spatial OCR checks. PASS is never human approval."""
import re
import unicodedata

import static_edit_pixels as P


def exact(text):
    return ' '.join(unicodedata.normalize('NFKC', text).split())


def text_blocks(blocks, evidence, size):
    if (not isinstance(evidence, dict) or evidence.get('schema') != 'windows.ocr-geometry/v1' or
            not isinstance(evidence.get('lines'),list) or
            (evidence.get('width'), evidence.get('height')) != tuple(size)):
        return dict(status='UNVERIFIED', reason='matching full-frame structured OCR required')
    found = {key: [] for key in blocks}
    issues = []
    for row in evidence.get('lines', []):
        words = row.get('words', [])
        if exact(row.get('text', '')) != exact(' '.join(w.get('text', '') for w in words)):
            issues.append('line/word OCR mismatch')
        grouped = {}
        for word in words:
            box = word.get('bbox')
            if (not isinstance(box, list) or len(box) != 4 or
                    any(type(v) not in (int, float) for v in box) or min(box[2:]) <= 0):
                issues.append('invalid word geometry');continue
            x,y,w,h = box
            hits = [key for key,b in blocks.items() if
                    x >= b['box'][0] and y >= b['box'][1] and
                    x+w <= b['box'][0]+b['box'][2] and y+h <= b['box'][1]+b['box'][3]]
            if len(hits) != 1:
                issues.append('extra/ambiguous/clipped word: '+word.get('text',''));continue
            grouped.setdefault(hits[0], []).append(word)
        for key, words in grouped.items():
            found[key].append(' '.join(w['text'] for w in sorted(words,key=lambda w:w['bbox'][0])))
    checks = {key: dict(expected=b['text'], actual=' '.join(found[key]),
                       status='PASS' if exact(b['text']) == exact(' '.join(found[key])) else 'FAIL')
              for key,b in blocks.items()}
    return dict(status='FAIL' if issues or any(c['status']!='PASS' for c in checks.values()) else 'PASS',
                blocks=checks, issues=issues, ocr_lines=[r.get('text','') for r in evidence.get('lines',[])])


def annotation_check(a,b,annotation):
    if a[:2]!=b[:2]:return dict(status='UNVERIFIED',reason='annotation geometry changed')
    w,h,ap=a;bp=b[2]
    # Generate the exact frame/glyph geometry independently of source colours.
    mask=P.annotate((w,h,bytearray(w*h*4)),annotation['box'],annotation['operation'])[2]
    positions={i//4 for i in range(0,len(mask),4) if mask[i+3]}
    near=set(positions)
    for pos in positions:
        x,y=pos%w,pos//w
        near.update(py*w+px for py in range(max(0,y-1),min(h,y+2)) for px in range(max(0,x-1),min(w,x+2)))
    residual,ambiguous,shape=0,0,0
    colour=P.ANNOTATION_COLOUR
    for pos in near:
        off=pos*4;original=ap[off:off+3];actual=bp[off:off+3]
        vector=[colour[c]-original[c] for c in range(3)]
        norm=sum(v*v for v in vector)
        if norm<900:
            ambiguous+=pos in positions
            continue
        delta=[actual[c]-original[c] for c in range(3)]
        blend=sum(d*v for d,v in zip(delta,vector))/norm
        # Includes a one-level colour shift and antialiased blends with A.
        if .08<=blend<=1.15 and max(abs(delta[c]-blend*vector[c]) for c in range(3))<=18:
            residual+=1
        if pos in positions and max(abs(d) for d in delta)>12:
            x,y=pos%w,pos//w
            neighbours=[py*w+px for py in range(max(0,y-1),min(h,y+2)) for px in range(max(0,x-1),min(w,x+2))
                        if py*w+px not in positions]
            if neighbours and any(max(abs(delta[c]-(bp[n*4+c]-ap[n*4+c])) for c in range(3))>24 for n in neighbours):shape+=1
    status='FAIL' if residual else 'UNVERIFIED' if ambiguous or shape>=max(3,len(positions)*.15) else 'PASS'
    return dict(status=status,residual_pixels=residual,geometry_pixels=shape,ambiguous_pixels=ambiguous,
                method='frame/glyph mask, neighbouring antialiased colours and changed-edge geometry')


def compare(a, b, contract, evidence, expected_pixels=None, composite_check=None):
    """The complement of delta is protected, even when no explicit locks are given.

    Explicit face/pose/UI locks stay protected *inside* a broad delta too. Thresholds
    are bounded in the planner; exact local operations use byte equality.
    """
    aw,ah,ap = a
    bw,bh,bp = b
    checks = dict(dimensions=dict(status='PASS' if [bw,bh]==contract['size'] else 'FAIL'),
                  text=text_blocks(contract['blocks'], evidence, (bw,bh)))
    from static_edit_composite import required
    generative=required(contract)
    if generative:
        checks['composite']=composite_check or dict(status='FAIL',reason='вклейка не выполнена')
    if expected_pixels is not None:
        checks['pixels'] = dict(status='PASS' if b==expected_pixels else 'FAIL', method='deterministic reconstruction')
    if (aw,ah) != (bw,bh):
        if contract.get('effective_operation')=='upscale':
            # Independently derive the transformed source; expected_pixels may
            # itself contain a compositor defect. Shared SHA cache avoids work twice.
            reference=P.resample(a,[bw,bh])
            checks['protected']=dict(status='PASS' if b==reference else 'FAIL',method='independent source resampling')
        else:
            known=expected_pixels is not None and not contract.get('protected')
            checks['protected'] = dict(status='PASS' if known and b==expected_pixels else 'UNVERIFIED',
                                       reason='deterministic layout' if known else 'no geometric comparison for resize locks')
    else:
        changed, protected, delta_changed = 0, 0, 0
        locks = contract.get('protected', {})
        named = {key: 0 for key in locks}
        tolerance = 0 if generative else contract.get('pixel_tolerance', 0)
        for y in range(ah):
            spans=[]
            for x0,y0,w,h in contract['delta']:
                if y0<=y<y0+h:spans.append((x0,x0+w))
            merged=[]
            for lo,hi in sorted(spans):
                if merged and lo<=merged[-1][1]:merged[-1]=(merged[-1][0],max(hi,merged[-1][1]))
                else:merged.append((lo,hi))
            protected+=aw-sum(hi-lo for lo,hi in merged)
            row_start=y*aw*4;row_end=row_start+aw*4
            if ap[row_start:row_end]==bp[row_start:row_end]:continue
            for x in range(aw):
                offset = (y*aw+x)*4
                if ap[offset:offset+4]==bp[offset:offset+4]:continue
                in_delta=any(lo<=x<hi for lo,hi in merged)
                if in_delta:delta_changed+=1
                different = not tolerance or any(abs(ap[offset+c]-bp[offset+c]) > tolerance for c in range(4))
                for key,box in locks.items():
                    if different and P.inside(x,y,box):named[key] += 1
                if not in_delta:
                    changed += different
        fraction = changed/protected if protected else 0
        checks['protected'] = dict(status='PASS' if fraction <= (0 if generative else contract.get('changed_fraction',0)) and not any(named.values()) else 'FAIL',
                                   changed=changed,total=protected,changed_fraction=fraction,locks=named)
        if contract.get('effective_operation') in ('replace-text','replace-phrase','localize','wardrobe','person','ui','product'):
            checks['operation']=dict(status='PASS' if delta_changed else 'FAIL',changed_in_delta=delta_changed)
    if contract.get('effective_operation') in ('wardrobe','person'):
        checks['visual']=dict(status='UNVERIFIED',reason='human viewing of clothing/identity, body, pose, scale and light required')
    if contract.get('annotation'):
        checks['annotation'] = annotation_check(a,b,contract['annotation'])
    statuses = [c['status'] for c in checks.values()]
    status = 'FAIL' if 'FAIL' in statuses else 'UNVERIFIED' if 'UNVERIFIED' in statuses else 'PASS'
    return dict(status=status,checks=checks,human_verdict='pending')
