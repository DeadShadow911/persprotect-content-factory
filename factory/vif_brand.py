"""Concept render contract: frozen brand, measured beats, visible honesty labels.

Legacy timelines never enter this module. No generated media or network calls.
"""
from __future__ import annotations

import copy
import hashlib
import math
import re
import shutil
import struct
from functools import lru_cache
from pathlib import Path

from vif_assets import digest

HERE = Path(__file__).resolve().parent
FONT_DIR = HERE / 'assets' / 'fonts'
FONT_HASHES = {
    'Geist-Regular.ttf': '5c8968eafb98a4c4f47033daf29e38e284a6f2a82eb017d171ab040fe7c4b615',
    'Geist-SemiBold.ttf': '612ec98df33935354f39e81e54101656961ab6e5549f64b63eb57868ba7bab8d',
    'Geist-Bold.ttf': 'e866b423b755233cae8bce6a37519f6fe630be9772fa08fc3114bff15bc8580f',
}
PALETTE = dict(ink='#16181B', body='#363B41', accent='#0E93B8', accent_light='#16AAD2',
               surface='#FBFCFD', surface_alt='#F4F6F8', danger='#C23B3B', success='#0E8A5E', white='#FFFFFF')
ACTOR = 'Actor portrayal · AI-generated'
EXAMPLE = 'Illustrative example'


def font_records(font_dir=None):
    records = []
    for name, expected in FONT_HASHES.items():
        path = Path(font_dir or FONT_DIR) / name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError('Missing/changed packaged Geist font: ' + str(path))
        records.append({'file': str(path.resolve()), 'sha256': expected, 'family': 'Geist'})
    return records


def snapshot(brand):
    """Resolve numeric values from the frozen preset, verifying the 17a palette."""
    preset = brand['preset']
    if digest(preset) != brand['preset_sha256']:
        raise ValueError('Brand preset hash changed')
    found = {k:re.search(r'\b'+k+r'\s+(#[0-9A-Fa-f]{6})',preset['palette']).group(1)
             for k in ('ink','body','accent','danger','success')}
    # The prose uses "light accent" and "surfaces", with the alternate surface adjacent.
    found['accent_light'] = re.search(r'light accent\s+(#[0-9A-Fa-f]{6})', preset['palette']).group(1)
    surfaces = re.search(r'surfaces\s+(#[0-9A-Fa-f]{6})\s+and\s+(#[0-9A-Fa-f]{6})', preset['palette'])
    found.update(surface=surfaces.group(1), surface_alt=surfaces.group(2), white='#FFFFFF')
    if found != PALETTE or brand.get('palette') != PALETTE:
        raise ValueError('Brand numeric palette differs from frozen preset')
    if preset['cta_button'] != 'solid #0E93B8 rounded button with white text':
        raise ValueError('Unsupported brand CTA geometry')
    return {'palette': found, 'fonts': font_records(), 'preset_sha256': digest(preset),
            'cta': {'fill': found['accent'], 'text': found['white'], 'radius_px': 28}, 'enabled': brand['enabled']}


def ass_color(hex_color):
    r, g, b = hex_color.lstrip('#')[0:2], hex_color.lstrip('#')[2:4], hex_color.lstrip('#')[4:6]
    return '&H00' + b.upper() + g.upper() + r.upper()


def styles(brand):
    import vif_edit as E
    p = brand['palette']
    result = copy.deepcopy(E.DEFAULT_STYLES)
    for s in result.values():
        s.update(font='Geist', shadow=0)
    result['screen_text'] = copy.deepcopy(result['hook'])
    for name in ('captions', 'hook', 'cta', 'label','screen_text'):
        result[name].update(border_style=3, outline=12, primary=ass_color(p['ink']),
                            outline_color=ass_color(p['surface']), back=ass_color(p['surface']), align=5,
                            margin_l=90, margin_r=90, margin_v=0)
    result['captions'].update(size=60, primary=ass_color(p['body']))
    result['hook'].update(size=68)
    result['label'].update(size=38, bold=False)
    result['screen_text'].update(size=54, primary=ass_color(p['body']))
    result['cta'].update(size=60, primary=ass_color(p['white']), border_style=1, outline=0,
                         outline_color=ass_color(p['accent']), back=ass_color(p['accent']))
    return result


def critical_tokens(text):
    import vif_qa as Q
    negations = {'no', 'not', 'never', 'neither', 'nor', 'without', 'cannot', 'nothing', 'none', 'nobody', 'nowhere',
                 "can't", "isn't", "don't", "doesn't", "won't", "didn't", "wouldn't", "shouldn't", "wasn't", "aren't",
                 "hasn't", "haven't", "couldn't", "weren't", "mustn't", "needn't"}
    numeric = set(Q.ONES + Q.TENS + ['hundred', 'thousand', 'million', 'percent'])
    return [t for t in Q.normalize(text) if t in negations | numeric | {'free', 'email', 'removal', 'request', 'requests'} or any(c.isdigit() for c in t)]


def speech_check(output, words):
    """Actual ASR is checked before script spelling is used for captions. Fail closed.

    Only documented brand homophones, number spelling and token splits may differ.
    Unknown ASR words go through the existing copy gate, never a whitelist.
    """
    from vif_copycheck import validate_video_copy
    import vif_qa as Q
    if words is None or not words:
        return {'status': 'UNVERIFIED', 'issues': ['ASR missing']}
    script = output['script']['spoken']
    heard = ' '.join(w['w'] for w in words)
    expected, actual = critical_tokens(script), critical_tokens(heard)
    checked = validate_video_copy(output)
    raw_output = dict(output, effective_snapshot={}, labels=output.get('labels', []),
                      script=dict(output['script'], spoken=heard, lines=[{'beat': 'asr', 'text': heard}], segments={}))
    # Sentence boundaries are supplied only after exact normalized agreement. The
    # aggregate raw line can otherwise combine body and CTA into a false scope.
    equivalent = Q.normalize(script, Q.HOMOPHONES) == Q.normalize(heard, Q.HOMOPHONES)
    raw = checked if equivalent else validate_video_copy(raw_output)
    issues = list(checked['issues']) + ([] if equivalent else list(raw['issues']))
    foreign = [w['w'] for w in words if any(c.isalpha() and not c.isascii() for c in w['w'])]
    if foreign:
        issues.append({'rule':'unknown_asr_tokens','words':foreign})
    if expected != actual:
        issues.append({'rule': 'critical_tokens', 'expected': expected, 'heard': actual})
    if not equivalent:
        issues.append({'rule': 'speech_script_difference', 'diff': Q.compare_text(script, heard)})
    return {'status': 'FAIL' if checked['status'] != 'pass' or issues else 'PASS', 'issues': issues,
            'heard': heard, 'critical_expected': expected, 'critical_heard': actual,
            'copy_sha256': checked['copy_sha256'], 'policy_sha256': checked['policy_sha256']}


def checked_alignment(script, words):
    """Every caption token is script copy; ASR supplies timing only, including 30/thirty."""
    import vif_qa as Q
    if Q.normalize(script, Q.HOMOPHONES) != Q.normalize(' '.join(w['w'] for w in words), Q.HOMOPHONES):
        raise ValueError('Speech differs from checked script')
    # Collapse brand homophones first; expand numeric tokens while retaining the
    # input word's timestamp. This avoids counting a merged brand as two beats.
    import vif_edit as E
    aligned = E.align_script(script, words, Q.HOMOPHONES)
    source = aligned['words']
    units = []
    for w in source:
        units.extend((t, w['s'], w['e']) for t in Q.normalize(w['w'], Q.HOMOPHONES))
    out, k = [], 0
    for token in script.split():
        n = len(Q.normalize(token, Q.HOMOPHONES))
        chunk = units[k:k+n]
        if not chunk or [x[0] for x in chunk] != Q.normalize(token, Q.HOMOPHONES):
            raise ValueError('Cannot align checked script token: ' + token)
        out.append({'w': token, 's': chunk[0][1], 'e': chunk[-1][2]})
        k += n
    return out


def cta_mode(resolved, recipe=None):
    policy = resolved.get('caption_policy', {})
    recipe = recipe or resolved.get('recipe', {})
    research = recipe.get('research', recipe.get('research_contract', {}))
    # Research evidence takes precedence over the generic 17a caption default.
    text = str(research).lower()
    if ('no end card' in text or 'no end-card' in text or 'without an end card' in text
            or recipe.get('source') in ('research','research_variant') and recipe.get('spoken_cta')):
        return 'spoken_only'
    mode = policy.get('cta_mode', 'spoken_only')
    if mode not in ('spoken_only', 'spoken_and_plate', 'plate'):
        raise ValueError('Unknown CTA mode: ' + str(mode))
    return mode


def label_windows(tl):
    """Derive requirements from frozen AST and actual shot windows, never edited labels."""
    resolved = tl['concept_snapshot']['resolved']
    requirements = []
    dur = tl['duration']
    required = set(resolved.get('label_requirements', [])) | set(resolved.get('labels', []))
    allow = tl['concept_snapshot'].get('controls', {}).get('disclosure') == 'allow'
    if allow and any(v.get('role') == 'aroll' for v in tl['video']):
        required.add(ACTOR)
    for b in resolved['beats']:
        required.update(b.get('label_requirements', []))
        if allow and b.get('semantic_role') == 'story': required.add('Dramatization')
    for label in sorted(required):
        if label not in ('Illustrative B-roll', EXAMPLE):
            requirements.append({'text': label, 'start': 0.0, 'end': dur})
    t = 0.0
    for shot in tl['video']:
        end = round(t + shot['out'] - shot['in'], 3)
        if allow and (shot.get('role') == 'insert' or tl['template'] == 'montage'):
            requirements.append({'text': EXAMPLE, 'start': round(t, 3), 'end': end})
        t = end
    return requirements


def _box(text, style, y, max_width=880):
    """Measure packaged glyphs and wrap within a safe ROI (no ASS automatic wrap)."""
    path = FONT_DIR / ('Geist-Bold.ttf' if style.get('bold') else 'Geist-Regular.ttf')
    advances, units = _font_metrics(str(path))
    def width(value): return sum(advances.get(ord(c),units) for c in value)*style['size']/units
    rows, line = [], ''
    for word in text.replace('\\N', ' ').split():
        candidate = (line + ' ' + word).strip()
        if width(candidate) > max_width and line:
            rows.append(line); line = word
        else: line = candidate
        if width(word) > max_width:
            raise ValueError('Overlay word exceeds safe width')
    if line: rows.append(line)
    height = len(rows) * math.ceil(style['size'] * 1.35) + 24
    return '\\N'.join(rows), [80, int(y-height/2), 920, height]


@lru_cache(maxsize=3)
def _font_metrics(path):
    """Read TrueType cmap/hmtx advances with stdlib; no optional Pillow dependency.

    Advance sums conservatively omit negative kerning. The ROI has additional
    padding; raster OCR remains the final check for clipping and readability.
    """
    data = Path(path).read_bytes()
    u16 = lambda pos: struct.unpack_from('>H',data,pos)[0]
    u32 = lambda pos: struct.unpack_from('>I',data,pos)[0]
    tables = {}
    for n in range(u16(4)):
        pos = 12+n*16
        tables[data[pos:pos+4].decode('ascii')] = u32(pos+8)
    units = u16(tables['head']+18)
    count = u16(tables['hhea']+34)
    widths = [u16(tables['hmtx']+i*4) for i in range(count)]
    cmap = tables['cmap']
    subtables = [cmap+u32(cmap+4+i*8+4) for i in range(u16(cmap+2))]
    start = next((p for p in subtables if u16(p)==12),None)
    glyphs = {}
    if start is not None:
        for i in range(u32(start+12)):
            lo,hi,gid = struct.unpack_from('>III',data,start+16+i*12)
            for cp in range(lo,hi+1): glyphs[cp] = gid+cp-lo
    else:
        start = next(p for p in subtables if u16(p)==4)
        n = u16(start+6)//2
        ends = start+14
        starts = ends+2*n+2
        deltas = starts+2*n
        ranges = deltas+2*n
        for i in range(n):
            for cp in range(u16(starts+2*i),u16(ends+2*i)+1):
                offset = u16(ranges+2*i)
                gid = u16(ranges+2*i+offset+2*(cp-u16(starts+2*i))) if offset else cp
                glyphs[cp] = (gid+u16(deltas+2*i))%65536 if gid else 0
    return {cp:widths[min(gid,count-1)] for cp,gid in glyphs.items()},units


def apply(tl, inputs):
    """Concept-only adaptation of editor shots; measured AST spans and per-beat inserts."""
    import vif_edit as E
    snap = copy.deepcopy(inputs['concept_snapshot'])
    r = snap['resolved']
    tl['concept_snapshot'] = snap
    tl['concept_output'] = copy.deepcopy(inputs['concept_output'])
    tl['brand_render'] = snapshot(r['brand'])  # Geist required even when brand is off
    tl['styles'] = styles(tl['brand_render']) if r['brand']['enabled'] else copy.deepcopy(E.DEFAULT_STYLES)
    if not r['brand']['enabled']:
        for s in tl['styles'].values(): s['font'] = 'Geist'
        for n in ('captions', 'hook', 'cta', 'label'): tl['styles'][n]['align'] = 5
        tl['styles']['label'].update(primary='&H00FFFFFF', size=38)
        tl['styles']['screen_text'] = copy.deepcopy(tl['styles']['hook'])
        tl['styles']['screen_text']['size'] = 54
    words = inputs.get('words') or []
    lines = tl['script']['lines']
    spans = []
    k = 0
    for line in lines:
        count = len(line['text'].split())
        chunk = words[k:k+count]
        k += count
        spans.append(dict(line, start=chunk[0]['s'] if chunk else 0,
                          end=chunk[-1]['e'] if chunk else tl['duration']))
    # Only pass two has measured timing; audio-only pass one doesn't need shot edits.
    if words:
        spans[0]['start'] = 0.0
        for a, b in zip(spans, spans[1:]):
            a['end'] = b['start'] = round((a['end']+b['start'])/2, 3)
        spans[-1]['end'] = tl['duration']
        if k != len(words): raise ValueError('Beat alignment lost words')
        tl['beats'] = spans
        old_video = tl['video']
        rebuilt, cursor = [], 0.0
        segment_edges = {}
        for v in old_video:
            end = round(cursor + v['out']-v['in'], 3)
            if v.get('role') == 'aroll':
                v.update(start=cursor, end=end)
                v['beat_ids'] = [b['id'] for b in spans if b.get('segment') == v.get('segment')]
                v['performance_by_beat'] = {b['id']: b['performance'] for b in spans if b['id'] in v['beat_ids']}
                rebuilt.append(v)
            else:
                key = v.get('segment', 'all')
                segment_edges.setdefault(key, [cursor, end])[1] = end
            cursor = end
        media = inputs.get('beat_media', {})
        for segment, (start, end) in segment_edges.items():
            bs = [b for b in spans if segment == 'all' or b.get('segment') == segment]
            for j, b in enumerate(bs):
                lo = start if j == 0 else max(start, b['start'])
                hi = end if j == len(bs)-1 else min(end, b['end'])
                if hi <= lo: raise ValueError('Beat outside its media segment: ' + b['id'])
                m = media.get(b['id'])
                if not m: raise ValueError('No bound B-roll for beat ' + b['id'])
                sid = E._add_source(tl, m['path'], 'image', m['provenance'])
                target = r['pacing']['mean_shot_target_s']
                maximum = r['pacing']['max_broll_shot_s']
                n = max(1, math.ceil((hi-lo)/maximum), round((hi-lo)/target))
                for part in range(n):
                    a, z = round(lo+(hi-lo)*part/n, 3), round(lo+(hi-lo)*(part+1)/n, 3)
                    rebuilt.append({'src': sid, 'in': 0.0, 'out': round(z-a, 3), 'start': a, 'end': z,
                                    'fit': E._fit_for(tl['sources'][sid]), 'motion': {'type':'push_in','from':1.0,'to':1.08},
                                    'role': 'insert', 'segment': segment, 'beat_ids': [b['id']],
                                    'visual_subject': b['visual_subject'], 'performance': b['performance']})
        tl['video'] = sorted(rebuilt, key=lambda v: v['start'])
        tl['sections'] = [{'name':'hook','start':0.0,'end':spans[0]['end']},
                          {'name':'body','start':spans[0]['end'],'end':spans[-1]['start']},
                          {'name':'cta','start':spans[-1]['start'],'end':tl['duration']}]
    tl['overlays'] = []
    def overlay(text, start, end, style, y):
        text, roi = _box(text, tl['styles'][style], y)
        tl['overlays'].append({'text': text, 'start': start, 'end': end, 'style': style,
                               'pos':[540,y], 'roi':roi, 'opacity':1.0})
    overlay(r['hook_plate'], 0.0, min(3.0, tl['sections'][0]['end']), 'hook', 380)
    tl['recipe_render'] = copy.deepcopy(inputs.get('recipe_render',{}))
    tl['cta_mode'] = cta_mode(r,tl['recipe_render'])
    if tl['cta_mode'] in ('spoken_and_plate', 'plate'):
        overlay(tl['script']['cta'], tl['sections'][-1]['start'], tl['duration'], 'cta', 1470)
        tl['overlays'][-1]['rounded_plate'] = bool(r['brand']['enabled'])
    insert_shots = [v for v in tl['video'] if v.get('role')=='insert']
    for text in r.get('plates',[])[2:]:
        if words and insert_shots:
            overlay(text,insert_shots[0]['start'],insert_shots[-1]['end'],'screen_text',820)
    requirements = label_windows(tl)
    texts = sorted({req['text'] for req in requirements})
    for i, text in enumerate(texts):
        for req in [x for x in requirements if x['text'] == text]:
            overlay(text, req['start'], req['end'], 'label', 1560+i*64)
    tl['labels'] = texts
    for c in tl['captions']['cues']:
        c['text'], c['roi'] = _box(c['text'], tl['styles']['captions'], 1260)
        c['pos'] = [540,1260]
    tl['speech_check'] = inputs.get('speech_check', {'status':'UNVERIFIED','issues':['ASR pending']})
    tl['render_binding'] = binding(tl)
    return tl


def binding(tl):
    return digest({k:tl.get(k) for k in ('concept_snapshot','concept_output','script','video','sources',
                                         'beats','styles','overlays','captions','brand_render','cta_mode','speech_check','recipe_render')})


def validate(tl):
    bad = []
    try:
        font_records()
        from vif_copycheck import require_copy
        require_copy(tl['concept_output'],tl['concept_snapshot'].get('stages',[]),
                     checked=bool(tl['concept_output'].get('copy_check')))
        if tl.get('render_binding') != binding(tl): bad.append('Concept render binding changed; re-assemble')
        if tl['concept_output']['effective_snapshot'] != tl['concept_snapshot']: bad.append('Concept snapshot mismatch')
        if tl['script'] != tl['concept_output']['script']: bad.append('Concept script mismatch')
        if tl['brand_render'] != snapshot(tl['concept_snapshot']['resolved']['brand']): bad.append('Brand render snapshot mismatch')
        if tl.get('recipe_render') and digest({'recipe':tl['recipe_render'],'contract':'concept-isolated-hook/v1'}) != tl['concept_snapshot']['resolved']['recipe_sha256']:
            bad.append('Frozen recipe binding mismatch')
        r = tl['concept_snapshot']['resolved']
        expected_styles = styles(tl['brand_render']) if r['brand']['enabled'] else None
        if expected_styles is not None and tl['styles'] != expected_styles:
            bad.append('Brand ASS styles differ from frozen numeric snapshot')
        for o in tl['overlays']:
            if o['style']!='label' and o['text'].replace('\\N',' ') not in r['plates']:
                bad.append('Unreviewed rendered copy: '+o['text'])
        hook = [o for o in tl['overlays'] if o['style']=='hook']
        if len(hook)!=1 or hook[0]['text'].replace('\\N',' ') != r['hook_plate']:
            bad.append('Frozen hook plate missing/changed')
        ctas = [o for o in tl['overlays'] if o['style']=='cta']
        if tl['cta_mode'] == 'spoken_only' and ctas: bad.append('Recipe forbids CTA plate')
        if tl['cta_mode'] in ('spoken_and_plate','plate') and (len(ctas)!=1 or ctas[0]['text'].replace('\\N',' ') != tl['script']['cta']):
            bad.append('Required CTA plate missing/changed')
        for source in tl['sources'].values():
            if source.get('path') and hashlib.sha256(Path(source['path']).read_bytes()).hexdigest() != source.get('sha256'):
                bad.append('Source media changed since assembly')
        if tl.get('beats'):
            ast = {b['id']:b for b in tl['concept_snapshot']['resolved']['beats']}
            cursor = 0.0
            for shot in tl['video']:
                end = cursor+shot['out']-shot['in']
                if abs(shot['start']-cursor)>.01 or abs(shot['end']-end)>.01:
                    bad.append('Measured shot timing inconsistent')
                for bid in shot.get('beat_ids',[]):
                    if bid not in ast: bad.append('Shot references unknown beat')
                    elif shot['role']=='insert':
                        if shot['visual_subject'] != ast[bid]['visual_subject'] or shot['performance'] != ast[bid]['performance']:
                            bad.append('B-roll semantic/performance binding mismatch')
                        if shot['out']-shot['in'] > tl['concept_snapshot']['resolved']['pacing']['max_broll_shot_s']+.001:
                            bad.append('B-roll exceeds pacing bound')
                cursor = end
        for req in label_windows(tl):
            matches = [o for o in tl['overlays'] if o['text'].replace('\\N',' ') == req['text'] and o['style']=='label']
            cursor = req['start']
            for o in sorted(matches, key=lambda x:x['start']):
                if o['start'] <= cursor+.001 and o['end'] > cursor: cursor = o['end']
            if cursor < req['end']-.001: bad.append('Required label not visible for whole window: '+req['text'])
        items = list(tl['overlays']) + list(tl['captions']['cues'])
        for o in items:
            s = tl['styles'][o.get('style','captions')]
            x,y,w,h = o['roi']
            px,py = o['pos']
            if not (60 <= x and x+w <= 1020 and 200 <= y and y+h <= 1820 and x <= px <= x+w and y <= py <= y+h):
                bad.append('Overlay outside safe area: '+o['text'])
            alpha = int(s['primary'][2:4],16)
            if alpha or o.get('opacity',1) != 1 or o.get('hidden') or o.get('fade'):
                bad.append('Hidden/transparent/faded required text: '+o['text'])
            if s['size'] < 36 or s['font'] != 'Geist': bad.append('Unreadable concept typography')
            _, measured = _box(o['text'], s, py)
            if measured != o['roi']: bad.append('Text ROI does not match glyph geometry')
        if tl.get('audio') and tl.get('speech_check',{}).get('status') != 'PASS':
            bad.append('Concept speech not checked')
        if tl.get('audio') and ' '.join(c['text'].replace('\\N',' ') for c in tl['captions']['cues']) != tl['script']['spoken']:
            bad.append('Captions differ from checked script')
    except (ValueError,KeyError,TypeError,AttributeError,OSError) as exc:
        bad.append(str(exc))
    return bad


def copy_fonts(tl, dest):
    dest = Path(dest)
    for record in font_records():
        shutil.copyfile(record['file'], dest/Path(record['file']).name)


def rounded_path(width, height, radius=28):
    """ASS vector rounded rectangle; local coordinates with cubic corners."""
    w,h,r = width,height,radius
    k = round(r*.55228475,2)
    return (f'm {r} 0 l {w-r} 0 b {w-r+k} 0 {w} {r-k} {w} {r} l {w} {h-r} '
            f'b {w} {h-r+k} {w-r+k} {h} {w-r} {h} l {r} {h} '
            f'b {r-k} {h} 0 {h-r+k} 0 {h-r} l 0 {r} b 0 {r-k} {r-k} 0 {r} 0')
