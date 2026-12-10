"""Lesson 11 scene policy. Frozen catalogue prose is not human PNG approval."""
from datetime import date, datetime
import re
from provider_request import digest

SCENE_FIELDS = ('subject', 'action', 'state', 'environment', 'product_visibility', 'details')
SCENE_SHA256 = {'diy_kitchen_table': 'e99f969a88d25c12e58161c4a24b79ffe08879171caa471ea8e18fb489bf9ae3', 'envelopes_by_hand': '50232a3773b09323d4c388c8cf7aeca66f8c25585f3376e04e8c0d97f3678ac7', 'two_ways_same_chore': 'eabf334e72fb57338b5370492b67a48a45864cc352d46908b6a6a9ec6e5dce0d', 'directory_line': '2e69326dd1a07a0f4066d8bb608945856c54743314478cad65bf9e244c33d0cf', 'listing_row_requested': '1aff3d21d64d1d836c58c185eea5dc3714341750d589312f23f5f34ff15681ca', 'helping_parent': '4e14b82b97b4c0025e652167c8d95f32f8ff3c6ffba401fe96c42e2c1edc854a', 'card_on_the_call': '1d0b0ca2d52467897df43faae34adab7febd32998ce8b1c6ade13da04b5b7546', 'link_and_parcel': '49aabc772ad7ab263d455a7385401a99e1e88d62d0de2d36306312baca6be8c3', 'dinner_table_phone': '5342944ed549064089ed6496f85ea1c12b54788de6f5e3f873d49b3ec34911aa', 'nightstand_phone': '42bcaad35d6817175fe79c702a17d12600c3cefdec16199f734dc3349f31338d'}
LABEL_SHA256 = {'before_after': '327c09db589d1dcded57134d5afdaff1139d23b5dc5ec3a86e16e0371480e3b5', 'old_new_way': 'a038526e57954d1448db4166b91c87a3b5db40046af5d59155d46f276eb2e990', 'without_with': 'd159b7dddc306483a2766baa4bc0c1c6a8b03b79c33f0134aabc3c5cc9e790b1', 'not_try': '685322829192785743dc62a510a8e4f83363b68cde08fe6ac56b54f751ae8bb4', 'manual_simplified': '4d493c3eba7b5710c9b8944ab9ad7884ae7a1aba7dcd8b0b2ac350d23ea7dd0c', 'them_us': 'f55a7ad1c6173389520c61bd177bd04ff25f44ef8997fe7d8a165736d9cbc91c', 'old_me_new_me': 'c9875c8614e18155805acfdb4181fdc262289bc4b34e4fb1ee4bf35cba2c7a28'}
LOCKED = {'dinner_table_phone', 'nightstand_phone'}
FORBIDDEN = (r'\b(panic|fear|tears|terrified|frightened|humiliation|shame|suffering)\b',
             r'\b(scammer|criminal|hacker)\b', r'\b(all gone|0 threats|empty call (?:log|history)|all green)\b',
             r'\b(logos?|watermarks?|badges?|testimonials?|statistics|competitor brands?)\b',
             r'\b(service packaging|product packaging|floating icons?|metaphor|magical|dissolv\w*)\b',
             r'\b(guaranteed|guarantees|calls (?:will )?stop|all data (?:deleted|removed)|miraculous|victim.blame)\b',
             r'\b(incogni|deleteme|optery|norton|aura|lifelock)\b',
             r'\b(packaging for (?:persprotect|the service)|persprotect (?:bottle|box|package))\b',
             r'страх|паник|сл[её]зы|мошенник|пустой журнал|логотип|упаковк[аи] сервиса')
SENSITIVE = re.compile(r'\b(poor|poverty|depressed|depression|diabetes|disabled|ethnic|religion|mental illness)\b|'
                       r'болез|бедн|этнос|религ|психичес|депресс', re.I)


def decision(cat, key):
    value = cat.get('max_decisions', {}).get(key, '')
    if not isinstance(value, str):
        return False
    match = re.fullmatch(r'(\d{2}\.\d{2}\.\d{4}) Max: (\S.{7,})', value.strip())
    if not match:
        return False
    try:
        return datetime.strptime(match[1], '%d.%m.%Y').date() <= date.today()
    except ValueError:
        return False


def positive(text):
    # Negative clauses in the supplied seed ("no panic", "no logos") are rules,
    # not permission to depict those objects. Hashes close the synonym loophole.
    text = text.replace('printed columns dissolve into soft grey out-of-focus texture',
                        'printed columns are out of focus')
    return re.sub(r'\b(?:no|not|without)\s+(?:readable\s+)?(?:panic|fear|tears|distress|frightened|logos?|brands?|watermarks?)\b', '', text, flags=re.I)


def validate_pair(row, frozen=True):
    errors = []
    for key in ('idea', 'framing'):
        if not isinstance(row.get(key), str) or len(row[key].strip()) < 12:
            errors.append('scene_concrete:' + key)
        elif not frozen and (any(re.search(p, positive(row[key]), re.I) for p in FORBIDDEN)
                             or any(c in row[key] for c in ('"', '“', '”', '«', '»'))):
            errors.append('scene_policy:' + key)
    if row.get('placements') != ['as_scene']:
        errors.append('scene_placements')
    for side in ('left', 'right'):
        scene = row.get(side)
        if not isinstance(scene, dict) or set(scene) != set(SCENE_FIELDS):
            errors.append('scene_fields:' + side)
            continue
        for key, text in scene.items():
            if not isinstance(text, str) or len(text.strip()) < 3:
                errors.append('scene_concrete:' + side + '.' + key)
            elif SENSITIVE.search(positive(text)) or any(re.search(p, positive(text), re.I) for p in FORBIDDEN):
                errors.append('scene_policy:' + side + '.' + key)
            elif not frozen and (re.search(r'\b(?:caption|headline|inscription|lettering)\b|\b(?:reads|says)\s+["\'“«]|\b[A-Z]{3,}\b',text)
                                 or any(char in text for char in ('"','“','”','«','»'))):
                errors.append('scene_copy_directive:' + side + '.' + key)
    for key in ('same', 'changed'):
        if not isinstance(row.get(key), list) or not row[key] or any(not isinstance(x, str) or not x.strip() for x in row[key]):
            errors.append('continuity:' + key)
        elif any(re.search(p, positive(' '.join(row[key])), re.I) for p in FORBIDDEN):
            errors.append('scene_policy:' + key)
    if row.get('left') == row.get('right'):
        errors.append('identical_scenes')
    if row.get('logic') not in ('method', 'before_after', 'process') or row.get('group') not in ('person', 'environment', 'process', 'screen'):
        errors.append('scene_strategy')
    if frozen and SCENE_SHA256.get(row.get('id')) != digest(row):
        errors.append('scene_frozen_drift')
    return errors


def validate_catalogue(cat):
    errors = []
    if {r.get('id') for r in cat.get('pairs', [])} != set(SCENE_SHA256) or len(cat.get('pairs', [])) != len(SCENE_SHA256):
        errors.append('catalogue_cohort')
    for row in cat.get('pairs', []):
        errors += [row.get('id', '?') + ':' + x for x in validate_pair(row)]
    if {r.get('id') for r in cat.get('label_pairs', [])} != set(LABEL_SHA256) or len(cat.get('label_pairs', [])) != len(LABEL_SHA256):
        errors.append('label_cohort')
    for row in cat.get('label_pairs', []):
        if LABEL_SHA256.get(row.get('id')) != digest(row):
            errors.append('label_frozen_drift')
    return errors


def available(cat, row):
    return ((row.get('status') == 'active' and row['id'] not in LOCKED) or
            decision(cat, 'scene:' + row['id']))


def labels(cat, key, logic, explicit=False):
    if key == 'none':
        return []
    row = next((r for r in cat['label_pairs'] if r['id'] == key), None)
    if row is None:
        raise ValueError('Неизвестная пара подписей; используйте --labels none')
    if not decision(cat, 'labels:' + key):
        raise ValueError('label_pair_needs_max_decision: нужна датированная запись Max; используйте --labels none')
    if logic not in row['logics']:
        raise ValueError('Подписи не соответствуют логике сравнения')
    if row.get('explicit_request_only') and not explicit:
        raise ValueError('Them/Us требует явного --labels them_us')
    if row.get('first_person') and not decision(cat, 'first_person:' + key):
        raise ValueError('Первое лицо требует отдельного решения Max; используйте --labels none')
    return [row['left'], row['right']]
