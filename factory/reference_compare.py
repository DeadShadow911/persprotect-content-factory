"""Fidelity check: how close a generated image is to the reference card it was compiled from.

The pure part compares two stored reference records (card values, measured palette, layout boxes,
observed phrases). The IO part decomposes the new image with the ordinary vision path and writes one
technical report. Nothing here approves anything: the note says so.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

try:
    from . import core, reference, reference_measure, textcheck
except ImportError:  # pragma: no cover - script mode
    import core
    import reference
    import reference_measure
    import textcheck

WEIGHTS = {'medium': 15, 'structure': 15, 'native_feel': 5, 'shot_size': 5, 'angle': 5, 'device_look': 5,
           'subject': 5, 'palette': 20, 'zones': 15, 'lettering': 10}
LETTER_ROLES = ('headline', 'subhead', 'cta')
NEAR_COPY_DISTANCE = 6
NOTE = 'Это техническая сверка, не одобрение.'
BLOCKER_RU = {'copied_words': 'Слова из референса скопированы.', 'copied_brand': 'На картинке виден чужой бренд.',
              'near_copy': 'Картинка почти копия референса.', 'missing_text': 'Ожидаемый текст не найден.'}


# ---------------------------------------------------------------- pure helpers

def _norm(text):
    text = re.sub(r'[^\w\s]', ' ', str(text or '').lower())
    return ' '.join(text.split())


def _rgb(value):
    text = str(value or '').strip().lstrip('#')
    if len(text) == 3:
        text = ''.join(part * 2 for part in text)
    return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))


def _distance(a, b):
    return math.dist(_rgb(a), _rgb(b))


def palette_similarity(a, b):
    """Nearest-colour similarity of two palettes, weighted by share and averaged over both directions."""
    a, b = list(a or []), list(b or [])
    if not a or not b:
        return 0.0

    def one(source, target, total):
        score = 0.0
        for row in source:
            nearest = min(_distance(row['hex'], other['hex']) for other in target)
            score += (row.get('share') or 0) / total * max(0.0, 1 - nearest / 160)
        return score
    total_a = sum(row.get('share') or 0 for row in a) or 1
    total_b = sum(row.get('share') or 0 for row in b) or 1
    return (one(a, b, total_a) + one(b, a, total_b)) / 2


def iou(box_a, box_b):
    if not box_a or not box_b:
        return 0.0
    overlap_w = max(0, min(box_a[2], box_b[2]) - max(box_a[0], box_b[0]))
    overlap_h = max(0, min(box_a[3], box_b[3]) - max(box_a[1], box_b[1]))
    overlap = overlap_w * overlap_h
    area_a = (box_a[2] - box_a[0]) * (box_a[3] - box_a[1])
    area_b = (box_b[2] - box_b[0]) * (box_b[3] - box_b[1])
    union = area_a + area_b - overlap
    return overlap / union if union > 0 else 0.0


def zone_match(ref_rows, new_rows, skip=('background',)):
    """Mean best IoU per usable reference row; None when the reference has no usable row."""
    usable = [row for row in ref_rows or [] if row.get('box') and row.get('role') not in skip]
    if not usable:
        return None
    total = 0.0
    for row in usable:
        best = 0.0
        for other in new_rows or []:
            if other.get('role') == row['role'] and other.get('box'):
                best = max(best, iou(row['box'], other['box']))
        total += best
    return total / len(usable)


def _text_of(lines, card):
    parts = list(lines or [])
    parts += [block.get('text') or '' for block in ((card or {}).get('typography') or [])]
    return _norm(' '.join(parts))


def _whole_word(needle, haystack):
    value = _norm(needle)
    if not value:
        return False
    return re.search(r'(?<!\w)' + re.escape(value) + r'(?!\w)', haystack) is not None


def copied(ref_record, new_lines, new_card, brands, allowed=()):
    """Observed phrases and brands of the reference that appear in the new image; `allowed` phrases are skipped."""
    card = (ref_record or {}).get('card') or {}
    new_text = _text_of(new_lines, new_card)
    allowed_norm = {_norm(text) for text in allowed or ()}
    phrases = [block.get('text') for block in (card.get('typography') or [])]
    phrases += list((ref_record or {}).get('ocr_lines') or [])
    words = []
    for phrase in phrases:
        value = _norm(phrase)
        if not value or len(value.split()) < 3 or value in allowed_norm:
            continue
        if value in new_text and value not in words:
            words.append(value)
    brand_words = list(brands or []) + [block.get('text') for block in (card.get('typography') or [])
                                        if block.get('role') == 'logo']
    found = []
    for brand in brand_words:
        value = _norm(brand)
        if value and value not in allowed_norm and _whole_word(value, new_text) and value not in found:
            found.append(value)
    return dict(words=words, brands=found)


def _found_expected(text, new_text):
    value = _norm(text)
    if not value:
        return True
    if value in new_text:
        return True
    present = set(new_text.split())
    return all(word in present for word in value.split())


def _letter_boxes(card):
    return [block for block in (card.get('typography') or [])
            if block.get('box') and block.get('role') in LETTER_ROLES]


def compare(ref_record, new_record, *, expected=(), brands=(), allowed_phrases=()):
    """Score 0..100 plus blockers; a technical comparison of the new image against the reference card."""
    ref, new = ref_record['card'], new_record['card']
    ref_measured = ref_record.get('measured') or {}
    new_measured = new_record.get('measured') or {}

    def equal(ref_value, new_value):
        if ref_value == 'none':
            return None
        return 1 if ref_value == new_value else 0

    parts = {
        'medium': equal(ref['what_it_is']['medium'], new['what_it_is']['medium']),
        'structure': equal(ref['layout']['structure'], new['layout']['structure']),
        'native_feel': equal(ref['what_it_is']['native_feel'], new['what_it_is']['native_feel']),
        'shot_size': equal(ref['camera']['shot_size'], new['camera']['shot_size']),
        'angle': equal(ref['camera']['angle'], new['camera']['angle']),
        'device_look': equal(ref['camera']['device_look'], new['camera']['device_look']),
        'subject': 1 if ref['subject']['present'] == new['subject']['present'] else 0,
        'palette': palette_similarity(ref_measured.get('palette') or [], new_measured.get('palette') or []),
        'zones': zone_match(ref['layout'].get('zones') or [], new['layout'].get('zones') or []),
        'lettering': zone_match(_letter_boxes(ref), _letter_boxes(new), skip=()),
    }
    used = {key: value for key, value in parts.items() if value is not None}
    total_weight = sum(WEIGHTS[key] for key in used)
    score = round(100 * sum(WEIGHTS[key] * value for key, value in used.items()) / total_weight) if total_weight else 0

    hits = copied(ref_record, new_record.get('ocr_lines') or [], new, brands, allowed=allowed_phrases)
    distance = None
    if ref_measured.get('dhash') and new_measured.get('dhash'):
        distance = reference_measure.hamming(ref_measured['dhash'], new_measured['dhash'])
    new_text = _text_of(new_record.get('ocr_lines') or [], new)
    blockers = []
    if hits['words']:
        blockers.append('copied_words')
    if hits['brands']:
        blockers.append('copied_brand')
    if distance is not None and distance <= NEAR_COPY_DISTANCE:
        blockers.append('near_copy')
    if any(not _found_expected(text, new_text) for text in expected):
        blockers.append('missing_text')

    if blockers:
        level = 'blocked'
    elif score >= 70:
        level = 'close'
    elif score >= 45:
        level = 'loose'
    else:
        level = 'off'

    differences = []
    if parts['medium'] == 0:
        differences.append('Вид другой: в референсе %s, здесь %s.' % (ref['what_it_is']['medium'],
                                                                      new['what_it_is']['medium']))
    if parts['structure'] == 0:
        differences.append('Композиция другая.')
    if parts['native_feel'] == 0:
        differences.append('Ощущение другое: в референсе %s, здесь %s.' % (ref['what_it_is']['native_feel'],
                                                                          new['what_it_is']['native_feel']))
    if parts['shot_size'] == 0:
        differences.append('План другой.')
    if parts['angle'] == 0:
        differences.append('Ракурс другой.')
    if parts['device_look'] == 0:
        differences.append('Съёмка другая.')
    if parts['subject'] == 0:
        differences.append('Герой другой.')
    if parts['palette'] is not None and parts['palette'] < 0.6:
        differences.append('Цвета ушли от референса.')
    if parts['zones'] is not None and parts['zones'] < 0.4:
        differences.append('Области не совпали.')
    if parts['lettering'] is not None and parts['lettering'] < 0.4:
        differences.append('Текст стоит не там.')
    for code in blockers:
        differences.append(BLOCKER_RU[code])

    return dict(ref_id=ref_record.get('id'), new_id=new_record.get('id'), score=score, level=level, parts=parts,
                blockers=blockers, copied=hits, dhash_distance=distance if distance is not None else 0,
                differences_ru=differences, note=NOTE)


# ---------------------------------------------------------------- IO

def _brands(record):
    import json
    from prompt_builder import load_presets
    guard = load_presets()['guardrails']
    presets = json.loads(reference._preset(None, 'reference.json').read_text(encoding='utf-8'))
    return list(guard.get('forbidden_brands') or []) + list(presets.get('extra_brands') or []) \
        + reference.source_brand(record.get('source'))


def _load_record(state, ref_id):
    record = reference._load_record(state, ref_id)
    if record is None:
        record = reference._load_record(state, reference._resolve(state, ref_id))
    if not record:
        raise ValueError('unknown reference id: ' + str(ref_id))
    if record.get('media') == 'video':
        raise ValueError('compare works on image cards only: ' + str(ref_id))
    return record


def _stored_ids(state):
    folder = Path(state) / 'reference' / 'cards'
    return {path.stem for path in folder.glob('*.json')} if folder.exists() else set()


def compare_files(ref_id, image, *, state, expected=(), backend=None, model=None, max_cost=None, http=None,
                  runner=None, ocr=None):
    """Decompose the new image and write one comparison report; a repeat of a stored image does not spend."""
    state = Path(state)
    record = _load_record(state, ref_id)
    before = _stored_ids(state)
    new_record = reference.analyze_image(image, state=state, source='own:compare', backend=backend, model=model,
                                         max_cost=max_cost, http=http, runner=runner, ocr=ocr)
    spent = 0.0
    if new_record.get('id') not in before:
        spent = float((new_record.get('vision') or {}).get('cost') or 0.0)
    result = compare(record, new_record, expected=tuple(expected), brands=_brands(record),
                     allowed_phrases=tuple(expected))
    result['spent'] = spent
    core.write_json(state / 'reference' / 'compare' / ('%s__%s.json' % (record['id'], new_record['id'])), result)
    return result


def item_image(bdir, item, state=None):
    """The local image of one batch item: the state registry path when present, else img/<id>.png."""
    bdir = Path(bdir)
    local = None
    if state is not None:
        local = (core.load_registry(Path(state)).get('items', {}).get(item['id']) or {}).get('local_path')
    return bdir / local if local else bdir / 'img' / (item['id'] + '.png')


def batch_images(bdir, *, state=None):
    batch = core.read_json(Path(bdir) / 'batch.json')
    if not isinstance(batch, dict):
        raise ValueError('batch.json required: ' + str(bdir))
    return [item_image(bdir, item, state) for item in batch.get('items', [])]


def compare_batch(bdir, *, state, expected=(), backend=None, model=None, max_cost=None, http=None, runner=None,
                  ocr=None):
    """Compare every item of a reference_copy batch with a local image; missing images are listed, not fatal."""
    bdir = Path(bdir)
    batch = core.read_json(bdir / 'batch.json')
    if not isinstance(batch, dict) or not isinstance(batch.get('items'), list):
        raise ValueError('batch.json with items required: ' + str(bdir))
    rows = []
    spent = 0.0
    for item in batch['items']:
        image = item_image(bdir, item, state)
        if not image.is_file():
            rows.append(dict(item_id=item['id'], missing=True, reason='image not found: ' + str(image)))
            continue
        if max_cost is not None and spent >= max_cost:
            rows.append(dict(item_id=item['id'], skipped=True, reason='spend limit reached'))
            continue
        row = compare_files(item['reference_card']['id'], image, state=state,
                            expected=tuple(expected) + tuple(textcheck.expected_strings(item)),
                            backend=backend, model=model,
                            max_cost=(max_cost - spent) if max_cost is not None else None,
                            http=http, runner=runner, ocr=ocr)
        spent += float(row.get('spent') or 0.0)
        rows.append(row)
    return rows


# ---------------------------------------------------------------- variety

def measure_for_variety(path):
    """The cheap thumbnail signature of one image: 16x16 gray, palette and dhash."""
    from reference_measure import dhash, palette, rgb_thumb
    data = rgb_thumb(path, 16, 16)
    gray = bytes(int(0.299 * data[i] + 0.587 * data[i + 1] + 0.114 * data[i + 2])
                 for i in range(0, len(data), 3))
    return {'gray': gray, 'palette': palette(path), 'dhash': dhash(path)}


def _pearson(a, b):
    a, b = list(a), list(b)
    n = min(len(a), len(b))
    if not n:
        return 0.0
    a, b = a[:n], b[:n]
    mean_a, mean_b = sum(a) / n, sum(b) / n
    covariance = sum((x - mean_a) * (y - mean_b) for x, y in zip(a, b))
    spread_a = math.sqrt(sum((x - mean_a) ** 2 for x in a))
    spread_b = math.sqrt(sum((y - mean_b) ** 2 for y in b))
    return covariance / (spread_a * spread_b) if spread_a and spread_b else 0.0


def pair_similarity(a, b):
    layout = max(0.0, _pearson(a.get('gray') or bytes(), b.get('gray') or bytes()))
    colors = palette_similarity(a.get('palette') or [], b.get('palette') or [])
    distance = reference_measure.hamming(a['dhash'], b['dhash']) if a.get('dhash') and b.get('dhash') else 32
    hashed = max(0.0, 1 - distance / 32)
    return 0.5 * layout + 0.3 * colors + 0.2 * hashed


def _find(parent, key):
    while parent[key] != key:
        parent[key] = parent[parent[key]]
        key = parent[key]
    return key


def variety(paths, *, threshold=0.68, measure=None):
    """Union-find over pairwise similarity; returns the visual clusters and the closest pairs."""
    paths = [str(path) for path in paths]
    measure = measure or measure_for_variety
    data = [measure(path) for path in paths]
    parent = list(range(len(paths)))

    def union(a, b):
        root_a, root_b = _find(parent, a), _find(parent, b)
        if root_a != root_b:
            parent[root_b] = root_a

    pairs = []
    for i in range(len(paths)):
        for j in range(i + 1, len(paths)):
            similarity = pair_similarity(data[i], data[j])
            pairs.append(dict(a=paths[i], b=paths[j], similarity=round(similarity, 3)))
            if similarity >= threshold:
                union(i, j)
    clusters = {}
    for i in range(len(paths)):
        clusters.setdefault(_find(parent, i), []).append(paths[i])
    groups = sorted([group for group in clusters.values() if len(group) >= 2], key=len, reverse=True)
    closest = sorted(pairs, key=lambda row: -row['similarity'])[:5]
    distinct = len(clusters)
    share = round(distinct / len(paths), 3) if paths else 0.0
    return dict(images=len(paths), groups=groups, distinct=distinct, closest=closest, share_distinct=share,
                note_ru='Из %d картинок разных по виду %d.' % (len(paths), distinct))
