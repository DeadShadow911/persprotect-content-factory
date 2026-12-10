"""Comparison statics: a finite interview, paired scenes, compiler and human gates.

No transport is called here. Both routes go through the ordinary gen executor.
"""
from copy import deepcopy
import json
import math
from pathlib import Path
import re

from core import read_json, write_json, load_registry, now_iso, state_lock
from provider_request import digest, file_sha
import comparisons_policy as P

ROOT = Path(__file__).resolve().parent
FIELDS = ('product', 'benefit', 'audience', 'logic', 'direction', 'left', 'right',
          'placement', 'labels', 'headline', 'cta', 'constraints', 'references', 'concepts')
REMINDER = 'Это примеры: можно выбрать, совместить или описать своё.'
STEPS = (('product', 'benefit'), ('audience',), ('logic',), ('direction',), ('left', 'right'),
         ('placement', 'references'), ('labels',), ('headline',), ('cta',), ('constraints', 'concepts'))
QUESTIONS = ('Какой продукт и главная выгода?', 'В какой ситуации находится аудитория?',
             'Какую логику сравниваем?', 'Как показать это в буквальной сцене?',
             'Что конкретно видно на обеих половинах?', 'Как показать продукт, есть ли референс?',
             'Какая точная пара подписей или без подписей?', 'Какой хук банка или без заголовка?',
             'Какая CTA банка или без кнопки?', 'Какие ограничения и сколько концептов: 1, 2 или 3?')
AUDIENCES = {'self_privacy': 'An adult managing their own privacy tasks',
             'parent_help': 'An adult helping an adult relative with privacy tasks',
             'compare_methods': 'An adult comparing ways to handle privacy requests'}
PLACEMENTS = {'as_scene': 'Сохранить предметы и свет одобренной пары.'}
CONSTRAINTS = {'none': '', 'no_face': 'Frame only hands and objects; exclude all faces on both halves.',
               'calm_light': 'Use calm natural soft light in both halves.',
               'no_brand': 'No branded objects in either half.'}


def catalogue():
    return read_json(ROOT / 'presets/comparisons.json')


def checked_catalogue():
    cat = catalogue()
    bad = P.validate_catalogue(cat)
    if bad:
        raise ValueError('comparison_catalogue: ' + ', '.join(bad))
    return cat


def label_fragments():
    cat = checked_catalogue()
    result = {}
    for row in cat['label_pairs']:
        if P.decision(cat, 'labels:' + row['id']) and (not row.get('first_person') or P.decision(cat, 'first_person:' + row['id'])):
            for side in ('left', 'right'):
                result[row[side]] = ['comparisons.json:label_pairs:' + row['id'] + ':' + side]
    return result


def pairs(angle=None, logic=None, state=None):
    cat = checked_catalogue()
    rows = [deepcopy(r) for r in cat['pairs'] if P.available(cat, r)]
    if state:
        for row in read_json(Path(state) / 'comparison-drafts.json', []):
            if row.get('status') == 'active' and approved_pair(row):
                rows.append(deepcopy(row['pair']))
    return [r for r in rows if (not angle or r['angle'] == angle) and (not logic or r['logic'] == logic)]


def approved_pair(row):
    review = row.get('review', {})
    return (review.get('sha256') == digest(row.get('pair')) and review.get('reviewer') == 'Max'
            and len(review.get('evidence', '')) >= 12 and not P.validate_pair(row.get('pair', {}), frozen=False))


def draft(spec, state):
    if P.validate_pair(spec, frozen=False) or not re.fullmatch(r'[a-z][a-z0-9_]{2,70}', spec.get('id', '')):
        raise ValueError('Нужна конкретная снимаемая пара с шестью полями каждой сцены, same и changed')
    if spec['id'] in P.SCENE_SHA256:
        raise ValueError('Нельзя заменить сцену каталога черновиком')
    path = Path(state) / 'comparison-drafts.json'
    with state_lock(Path(state)):
        rows = [r for r in read_json(path, []) if r['pair']['id'] != spec['id']]
        rows.append(dict(pair=deepcopy(spec), status='draft'))
        write_json(path, rows)
    return rows[-1]


def approve(sid, state, reviewer, evidence):
    human(reviewer, evidence)
    path = Path(state) / 'comparison-drafts.json'
    with state_lock(Path(state)):
        rows = read_json(path, [])
        row = next((r for r in rows if r['pair']['id'] == sid), None)
        if row is None or P.validate_pair(row['pair'], frozen=False):
            raise ValueError('Нет допустимого черновика')
        row.update(status='active', review=dict(reviewer='Max', evidence=evidence, sha256=digest(row['pair']), at=now_iso()))
        write_json(path, rows)
    return row


def human(reviewer, evidence):
    from surfaces import check_reviewer
    check_reviewer(reviewer, evidence)
    if reviewer.strip().lower() != 'max':
        raise ValueError('comparison: решение принимает Max')


def headline_fit(text, ratio='4:5'):
    """Conservative preflight, not a claim about measured browser glyphs."""
    from surfaces import word_count
    p = catalogue()['headline_layout']; lines = []
    for font in range(p['max_font_px'][ratio], p['min_font_px']-1, -1):
        lines = []; current = ''; width = 1080-108
        for word in text.split():
            candidate = (current+' '+word).strip()
            if len(word)*font*p['average_advance_em'] > width:
                break
            if len(candidate)*font*p['average_advance_em'] > width:
                lines.append(current); current = word
            else: current = candidate
        else:
            if current: lines.append(current)
            height = math.ceil(len(lines)*font*1.08+60) if text else 0
            if height <= p['max_height_px'][ratio]:
                return dict(fits=True, words=word_count(text), word_limit=10, font_px=font,
                            lines=lines, estimated_height_px=height, max_height_px=p['max_height_px'][ratio],
                            minimum_font_px=p['min_font_px'], estimate=True)
    return dict(fits=False, words=word_count(text), word_limit=10, minimum_font_px=p['min_font_px'],
                lines=lines, max_height_px=p['max_height_px'][ratio], estimate=True)


def hooks(presets, angle, ratios=('4:5',)):
    from surfaces import bank, word_count
    if isinstance(ratios, str): ratios = ratios.split(',')
    return [h for h in bank(presets, angle, gated=True) if word_count(h['text']) <= 10
            and all(headline_fit(h['text'], r)['fits'] for r in ratios)]


def compatible_constraints(row):
    # An option may only restate the frozen scene, never silently restage it.
    choices = ['none', 'no_brand']
    if all('hands' in row[s]['subject'] for s in ('left', 'right')): choices.append('no_face')
    if all(re.search(r'(?:soft|overcast) daylight', row[s]['environment']) for s in ('left', 'right')):
        choices.append('calm_light')
    return choices


def ctas(presets, angle):
    from lint import strings
    from surfaces import tone_findings
    from outputs import copy_policy
    values = [v for k, v in strings(presets['angles'][angle], '') if k.split('.')[-1] in ('cta', 'ma_cta')]
    return [v for v in dict.fromkeys(values) if not tone_findings(v) and not copy_policy(dict(copy={'cta': v}, angle=angle))]


def source_context(presets, angle):
    import dossier
    body = dossier.text()
    return dict(product='PersProtect', benefit=presets['angles'][angle]['promise'],
                source='angles.json:' + angle + ':promise', dossier_sha256=digest(body),
                audience_source='dossier:§3,§11; situational adaptations, no sensitive targeting')


def resolve_pair(sid, state=None):
    cat = checked_catalogue()
    row = next((r for r in cat['pairs'] if r['id'] == sid), None)
    if row:
        if not P.available(cat, row):
            raise ValueError('scene_needs_max_decision: нужна датированная запись Max для ' + sid)
        return deepcopy(row)
    row = next((r for r in pairs(state=state) if r['id'] == sid), None)
    if row is None:
        raise ValueError('Неизвестная пара или нет одобрения человека: ' + str(sid))
    return row


def normalized(presets, spec, state=None):
    spec = deepcopy(spec)
    ids = spec.get('pairs', spec.get('pair'))
    if isinstance(ids, str):
        ids = [x.strip() for x in ids.split(',') if x.strip()]
    if not ids and isinstance(spec.get('left'),dict) and isinstance(spec.get('right'),dict):
        matches = [r['id'] for r in pairs(spec.get('angle'),spec.get('logic'),state)
                   if r['left']==spec['left'] and r['right']==spec['right']]
        if len(matches)==1: ids=matches
    if not ids:
        raise ValueError('Нужна конкретная пара --pair; свободную пару сначала comparison draft/approve')
    rows = [resolve_pair(sid, state) for sid in ids]
    n = spec.get('concepts', len(rows))
    if type(n) is not int or n not in (1, 2, 3) or len(rows) != n:
        raise ValueError('concepts: нужны 1–3 конкретные пары; 0 и 4 запрещены')
    signatures = {(r['group'], r['left']['environment'], r['left']['action'], r['right']['action']) for r in rows}
    if len(signatures) != n:
        raise ValueError('concepts_not_distinct: нужны разные сцены, среда или история')
    angle = spec.get('angle', rows[0]['angle'])
    if angle not in presets['angles'] or any(r['angle'] != angle for r in rows):
        raise ValueError('Несопоставимые задачи/направления в одной паре')
    context = source_context(presets, angle)
    if spec.get('product', 'PersProtect') != 'PersProtect' or spec.get('benefit', context['benefit']) != context['benefit']:
        raise ValueError('Непроверенный продукт или обещание; нужны проверенные dossier/angles')
    logic = spec.get('logic', rows[0]['logic'])
    if any(r['logic'] != logic for r in rows):
        raise ValueError('Логика не соответствует действиям пары')
    audience = spec.get('audience', 'self_privacy')
    if audience not in AUDIENCES or P.SENSITIVE.search(str(audience)):
        raise ValueError('Чувствительные признаки и непроверенная аудитория запрещены')
    placement = spec.get('placement', 'as_scene')
    if any(placement not in r['placements'] for r in rows):
        raise ValueError('placement_incompatible: размещение конфликтует с парой; допустимо только '+
                         ', '.join(sorted(set.intersection(*(set(r['placements']) for r in rows)))))
    refs = spec.get('references', 'none')
    if refs not in ('none', []):
        raise ValueError('Точный UI не реализован: нужен утверждённый снимок с состоянием, воронкой, датой и SHA; выберите references=none')
    constraints = spec.get('constraints', ['none'])
    if isinstance(constraints, str):
        constraints = constraints.split(',')
    if not constraints or any(c not in CONSTRAINTS for c in constraints) or ('none' in constraints and len(constraints) > 1):
        raise ValueError('Неизвестные или конфликтующие ограничения')
    for row in rows:
        if any(c not in compatible_constraints(row) for c in constraints):
            raise ValueError('constraint_incompatible: свет или кадрирование конфликтует с парой '+row['id'])
    visual = spec.get('visual', 'photo')
    if visual != 'photo':
        raise ValueError('visual: photo; fix1 использует только фотографический шаблон')
    theme = spec.get('theme', 'dark')
    if theme not in ('dark', 'light'): raise ValueError('theme: dark | light')
    route = spec.get('route', 'overlay')
    if route not in ('overlay', 'generated'):
        raise ValueError('route: overlay | generated')
    ratios = spec.get('ratios', ['4:5'])
    if isinstance(ratios, str):
        ratios = ratios.split(',')
    if not ratios or len(set(ratios)) != len(ratios) or any(r not in ('4:5', '9:16') for r in ratios):
        raise ValueError('Пропорции: 4:5,9:16; отдельный промпт на каждую')
    header = spec.get('headline', 'none')
    hook = next((h for h in hooks(presets, angle, ratios) if h['id'] == header), None)
    if header != 'none' and not hook:
        from surfaces import bank, word_count
        raw = next((h for h in bank(presets, angle, gated=True) if h['id'] == header), None)
        reason = 'headline_word_limit' if raw and word_count(raw['text']) > 10 else 'headline_does_not_fit' if raw else 'headline_not_in_bank'
        alternatives = [h['id']+': '+h['text'] for h in sorted(hooks(presets, angle, ratios), key=lambda h:len(h['text']))[:3]]
        raise ValueError(reason+': нужен хук до 10 слов; альтернативы: '+'; '.join(alternatives))
    cta = spec.get('cta', 'none')
    if cta != 'none' and cta not in ctas(presets, angle):
        raise ValueError('CTA только из банка выбранного направления или none')
    label_id = spec.get('labels')
    if label_id is None:
        raise ValueError('Укажите точную пару подписей или --labels none')
    label_text = P.labels(checked_catalogue(), label_id, logic, spec.get('labels_explicit', False))
    for key, side in (('left', 'left'), ('right', 'right')):
        if key in spec and spec[key] != rows[0][side]:
            raise ValueError('Сцена не равна одобренной паре: ' + key)
    direction = spec.get('direction', rows[0]['group'])
    if direction != rows[0]['group']:
        raise ValueError('Зрительное направление не соответствует выбранной паре')
    brief = dict(product='PersProtect', benefit=context['benefit'], audience=audience, logic=logic,
                 direction=direction, left=rows[0]['left'], right=rows[0]['right'], placement=placement,
                 labels=label_id, headline=header, cta=cta, constraints=constraints, references='none', concepts=n)
    copy = dict(hook=hook['text'] if hook else '', cta='' if cta == 'none' else cta, labels=label_text)
    return dict(brief=brief, rows=rows, angle=angle, route=route, ratios=ratios, visual=visual, copy=copy, theme=theme,
                headline_preflight={r:headline_fit(copy['hook'], r) for r in ratios},
                source=context, labels_explicit=bool(spec.get('labels_explicit')), plate=spec.get('plate'),
                deviations=['L11.44: illustration explicitly selected; deviates from photorealistic master prompt'] if visual == 'illustration' else [])


def roles(snapshot):
    copy = snapshot['copy']
    out = []
    if copy.get('hook'):
        out.append(dict(role='headline', text=copy['hook']))
    if copy.get('labels'):
        out += [dict(role=role, text=text) for role, text in zip(('left_label', 'right_label'), copy['labels'])]
    if copy.get('cta'):
        out.append(dict(role='cta', text=copy['cta']))
    return out


NO_TEXT = ('NO TEXT\nNo text of any kind anywhere in the image: no letters, numbers, logos, signs, labels or watermarks. '
           'Paper, screens, book covers, clothes and packaging stay blank, show only abstract shapes, turn away from the camera or stay out of focus. '
           'Do not add advertising graphics over the photograph: no divider line, overlay button, panel or caption; those are added separately.')
OVERLAY_DESIGN = 'A natural photographic diptych with a clear visual contrast between the two actions; clean, restrained color, instantly readable at small mobile size.'
GENERATED_DESIGN = 'Editorial performance-ad aesthetic, strong visual hierarchy, clear at small mobile size, believable Facebook/Instagram feed creative, restrained color treatment, realistic spacing, sufficient contrast, and uncluttered text-safe areas.'
HARD_CONSTRAINTS = """- The comparison must remain understandable if all overlay text is removed.
- Use photorealistic people and environments when people are shown.
- Use realistic objects, anatomy, hands, reflections, materials, and lighting.
- No symbolic metaphors, floating icons, diagrams, fantasy effects, or impossible scenes.
- No caricature, humiliation, shame, fear, or exaggerated distress.
- No implausible transformation or unsupported result.
- No unrequested logo, watermark, badge, statistic, testimonial, or decorative copy.
- Do not show a recognizable competitor's branding.
- Everything in the scene must be photographable."""


def render(presets, snapshot):
    d = snapshot['comparison']; pair = d['pair']
    def scene(side):
        s = pair[side]
        return '{subject}: {action}. {state}. {environment}. {product_visibility}. {details}.'.format(**s)
    text = NO_TEXT
    if d['route'] == 'generated':
        by = {r['role']:r['text'] for r in roles(snapshot)}
        text = '\n'.join(['TEXT OVERLAY'] + [
            '- '+label+': '+json.dumps(by[role], ensure_ascii=False)
            for role,label in [('left_label','Left label'),('right_label','Right label'),('headline','Headline'),('cta','CTA')]
            if role in by] + ['- Render no additional words, logos, watermarks, or interface copy.'])
    return '\n\n'.join([
        'Aspect ratio: '+snapshot['ratio']+' portrait.',
        'AD FORMAT\nSide-by-side comparison photograph for a Facebook or Instagram feed: two equal vertical halves of one image.',
        'CORE VISUAL IDEA\n'+pair['idea'],
        'COMPOSITION\n'+pair['framing']+' Keep both main actions close to the central seam with generous outer margins. Leave calm, uncluttered background in the top fifth and the bottom fifth of the image, with no faces or key objects there.',
        'LEFT SIDE\n'+scene('left'), 'RIGHT SIDE\n'+scene('right'),
        'CONTINUITY\nBoth halves keep the same: '+', '.join(pair['same'])+'. Only these change: '+', '.join(pair['changed'])+'.',
        'CAMERA AND LIGHTING\nRealistic lens perspective, believable shadows, authentic skin and material textures. Use the light described in each half.',
        text, 'DESIGN\n'+(OVERLAY_DESIGN if d['route']=='overlay' else GENERATED_DESIGN),
        'HARD CONSTRAINTS\n'+HARD_CONSTRAINTS])


def snapshot(presets, n, pair, ratio):
    b = deepcopy(n['brief']); b.update(left=pair['left'], right=pair['right'], direction=pair['group'])
    d = dict(brief=b, pair=deepcopy(pair), route=n['route'], visual=n['visual'], source=n['source'],
             labels_explicit=n['labels_explicit'], deviations=n['deviations'], theme=n['theme'])
    return dict(comparison=d, ratio=ratio, angle=n['angle'], hook=n['copy']['hook'], hook_id=b['headline'],
                copy=deepcopy(n['copy']), persona=None, style='comparison', refs=[])


def item_for(presets, s):
    return dict(angle=s['angle'], format='comparison', kind='comparison', comparison=True, style='comparison',
                persona=None, scene=None, emotion=None, ratio=s['ratio'], hook=s['hook'], hook_id=s['hook_id'],
                copy=deepcopy(s['copy']), textless=not bool(s['hook']), refs=[], brand='off', prompt=render(presets, s),
                model='chatgpt_imagegen', provider='chatgpt', params={'aspect_ratio': s['ratio']}, est_credits=0, risk_flags=[],
                route=s['comparison']['route'], requires_request_review=True, effective_snapshot=s, media={}, depends_on=[],
                copy_lines=[r['text'] for r in roles(s)], awareness='PA', lesson='L11')


def plan(presets, spec, out, state, write=True):
    n = normalized(presets, spec, state)
    items = [item_for(presets, snapshot(presets, n, pair, ratio)) for pair in n['rows'] for ratio in n['ratios']]
    plate_source = None
    if n['plate']:
        from lessons_static import approved_source
        from comparison_qa import gate
        parent, rec, _, _ = approved_source(n['plate'], out, state)
        if parent.get('kind') != 'comparison' or parent.get('route') != 'overlay' or n['route'] != 'overlay':
            raise ValueError('Текст меняется только на одобренной overlay-подложке')
        bdir = Path(out) / rec['batch_id']; gate(parent, bdir)
        evidence = read_json(bdir / 'comparison' / parent['id'] / 'render.json')
        path = bdir / evidence['plate']; sha = file_sha(path)
        plate_source = dict(id=parent['id'], path=str(path.resolve()), sha256=sha, ratio=parent.get('comparison_plate', {}).get('ratio', parent['ratio']),
                            batch=str(bdir.resolve()), spec_sha256=spec_hash(parent))
        for it in items:
            old, new = deepcopy(parent['effective_snapshot']), deepcopy(it['effective_snapshot'])
            for s in (old, new):
                for k in ('copy', 'hook', 'hook_id'): s.pop(k, None)
                for k in ('labels', 'headline', 'cta', 'concepts'): s['comparison']['brief'].pop(k, None)
                s['comparison'].pop('labels_explicit', None)
                s['comparison'].pop('theme', None)
            if parent['ratio'] == '4:5' and it['ratio'] == '9:16':
                old['ratio'] = new['ratio']
            if old != new:
                raise ValueError('Подложка не соответствует сценам, стилю, пропорции или ограничениям')
            it['comparison_plate'] = deepcopy(plate_source)
    from copy_bank import allowed_copy
    for it in items:
        if it['effective_snapshot']['comparison']['pair']['id'] not in P.SCENE_SHA256:
            it['comparison_state'] = str(Path(state).resolve())
        allowed_copy(it, presets)
        bad = flags(presets, it, state)
        if bad: raise ValueError(', '.join(bad))
    result = dict(items=items, comparison_plan=n, mode='comparison', route=n['route'])
    if not write:
        return result
    import core
    out, state = Path(out), Path(state)
    with core.numbering_lock(out, state), state_lock(out):
        start = core.next_creative_number(out, load_registry(state), 'AIF', state)
        for index, it in enumerate(items):
            concept = f'AIF_{start + index // len(n["ratios"]):03d}'
            it.update(id=concept + '_v1_' + it['ratio'].replace(':', 'x'), concept=concept, index=index)
        bid = core.next_batch_id(out, now_iso()[:10].replace('-', ''))
        result.update(batch_id=bid, created=now_iso(), prefix='AIF', est_credits=0, result_state=str(state.resolve()))
        core.reserve_numbers(out, items, state)
        write_json(out / bid / 'batch.json', result)
    return result


def spec_hash(item):
    return digest({k: item.get(k) for k in ('effective_snapshot', 'prompt', 'copy', 'ratio', 'comparison_plate', 'route')})


def flags(presets, item, state=None):
    try:
        state = state or item.get('comparison_state')
        s = item['effective_snapshot']; d = s['comparison']; b = d['brief']
        if type(b.get('concepts')) is not int or b['concepts'] not in (1,2,3): return ['comparison_concept_count']
        input_spec = dict(b, pair=d['pair']['id'], angle=s['angle'], route=d['route'], ratios=[s['ratio']],
                          visual=d['visual'], theme=d['theme'], labels_explicit=d['labels_explicit'], concepts=1)
        # Concept count is a plan-level dimension, unchanged in each snapshot.
        n = normalized(presets, input_spec, state)
        n['brief']['concepts'] = b['concepts']
        fresh = snapshot(presets, n, n['rows'][0], s['ratio'])
        if fresh != s:
            return ['comparison_contract']
        expected = item_for(presets, fresh)
        if any(item.get(k) != expected[k] for k in expected):
            return ['comparison_contract']
        if item.get('request_review') and item['request_review'].get('spec_sha256') != spec_hash(item):
            return ['comparison_review_stale']
        return []
    except (ValueError, KeyError, TypeError, AttributeError):
        return ['comparison_contract']


def provenance(item, presets):
    return False  # free scene prose always needs exact human request review


def review_items(bdir, state, reviewer, evidence):
    from prompt_builder import load_presets
    from diagnostics import review_record
    human(reviewer, evidence)
    bdir, state = Path(bdir), Path(state)
    with state_lock(bdir), state_lock(state):
        batch = read_json(bdir / 'batch.json'); ledger = read_json(state / 'prompt-reviews.json', [])
        if batch.get('mode') != 'comparison': raise ValueError('Нужен comparison batch')
        for item in batch['items']:
            bad = flags(load_presets(), item, state)
            if bad: raise ValueError('Промпт изменён: перепланируйте; ' + ', '.join(bad))
            record = review_record(item, reviewer, evidence)
            if item['route'] == 'overlay': record['visible_text'] = []
            record.update(spec_sha256=spec_hash(item))
            item['request_review'] = record
            ledger.append(dict(record, batch_id=batch['batch_id']))
        write_json(bdir / 'batch.json', batch); write_json(state / 'prompt-reviews.json', ledger)
    return dict(reviewed=[i['id'] for i in batch['items']], reviewer=reviewer)


def verify_batch(batch, state, sending=True):
    from prompt_builder import load_presets
    if state is None: raise ValueError('comparison: нужен state с реальным review Max')
    ledger = read_json(Path(state) / 'prompt-reviews.json', [])
    cohort = [i for i in batch['items'] if is_comparison(i)]
    concepts = {}
    for item in cohort:
        concepts.setdefault(item.get('concept'), []).append(item)
    if not 1 <= len(concepts) <= 3: raise ValueError('comparison: нужны 1–3 концепта')
    if any(i['effective_snapshot']['comparison']['brief']['concepts']!=len(concepts) for i in cohort):
        raise ValueError('comparison: фактическое число концептов не равно брифу')
    distinct = set()
    for items in concepts.values():
        scene = items[0]['effective_snapshot']['comparison']['pair']
        distinct.add((scene['group'],scene['left']['environment'],scene['left']['action'],scene['right']['action']))
        if len({i['ratio'] for i in items}) != len(items) or any(i['effective_snapshot']['comparison']['pair'] != scene for i in items):
            raise ValueError('comparison: версии концепта не совпадают или повторяют размер')
    if len(distinct) != len(concepts): raise ValueError('concepts_not_distinct')
    for item in batch['items']:
        if not is_comparison(item): continue
        if flags(load_presets(), item, state): raise ValueError('comparison contract changed')
        review = item.get('request_review') or {}
        human(review.get('reviewer', ''), review.get('evidence', ''))
        from diagnostics import review_record
        expected = review_record(item, review['reviewer'], review['evidence'])
        expected.update(reviewed_at=review.get('reviewed_at'), spec_sha256=spec_hash(item))
        if item['route'] == 'overlay': expected['visible_text'] = []
        if review != expected or dict(review, batch_id=batch['batch_id']) not in ledger:
            raise ValueError('comparison: нет актуального review точного запроса; выполните comparison review')
        if sending and item.get('comparison_plate'):
            raise ValueError('Подложка повторно используется локально: comparison render; новая генерация запрещена')
    return True


def is_comparison(item):
    return bool(item.get('comparison') or item.get('kind') == 'comparison' or (item.get('effective_snapshot') or {}).get('comparison'))


def examples(presets, step, answers, state=None):
    angle = answers.get('angle', 'data_brokers'); rows = pairs(angle, answers.get('logic'), state)
    if step == 0:
        available = [a for a in presets['angles'] if pairs(a, state=state)]
        return [dict(angle=a, **source_context(presets, a)) for a in available]
    if step == 1:
        context = source_context(presets, angle)
        return [dict(audience=k, situation=v, source=context['audience_source'], angle=angle) for k, v in AUDIENCES.items()]
    if step == 2:
        return [dict(logic=k, example=next(r['id'] for r in rows if r['logic'] == k)) for k in ('method', 'before_after', 'process') if any(r['logic'] == k for r in rows)]
    if step in (3, 4):
        return [dict(pair=r['id'], direction=r['group'], left=r['left'], right=r['right'], same=r['same'], changed=r['changed']) for r in rows[:5]]
    if step == 5:
        row = resolve_pair(answers['pair'], state) if answers.get('pair') else rows[0]
        return [dict(placement=k, references='none', example=PLACEMENTS[k]) for k in row['placements']]
    if step == 6:
        result = [dict(labels='none')]
        for row in checked_catalogue()['label_pairs']:
            try:
                P.labels(checked_catalogue(), row['id'], answers.get('logic'), False)
                result.append(dict(labels=row['id']))
            except ValueError: pass
        return result[:5]
    if step == 7:
        return [dict(headline='none')] + [dict(headline=h['id'], text=h['text']) for h in hooks(presets, angle, answers.get('ratios', ['4:5']))[:4]]
    if step == 8:
        return [dict(cta='none')] + [dict(cta=v) for v in ctas(presets, angle)[:4]]
    opts=[dict(constraints=['none'], concepts=k) for k in range(1, min(3, len(rows)) + 1)]
    if answers.get('pair'):
        opts += [dict(constraints=[c],concepts=1) for c in compatible_constraints(resolve_pair(answers['pair'],state)) if c!='none']
    return opts


def interview(presets, answers, state=None, previous=None):
    if not isinstance(answers, dict): raise ValueError('Ответы: JSON object')
    previous = previous or {}
    explicit = deepcopy(previous.get('explicit_answers', previous.get('answers', {})))
    proposed = deepcopy(previous.get('proposed', []))
    allowed = set(FIELDS) | {'angle', 'pair', 'pairs', 'route', 'ratios', 'visual', 'theme', 'labels_explicit', 'choose'}
    metadata = {'source', 'dossier_sha256', 'audience_source', 'situation', 'example', 'text', 'same', 'changed'}
    answers = {k:v for k,v in answers.items() if k not in metadata}
    if set(answers)-allowed: raise ValueError('Неизвестные поля интервью: '+', '.join(sorted(set(answers)-allowed)))
    changed = {k for k in ('angle','logic','pair') if k in answers and k in previous.get('answers', {})
               and answers[k] != previous['answers'][k]}
    if previous and changed:
        dependent = {'left','right','direction','pairs','placement','constraints'}
        if changed & {'angle','logic'}: dependent |= {'pair','labels'}
        if 'angle' in changed:
            dependent |= {'logic','benefit'}
            dependent |= {k for k in ('headline','cta') if explicit.get(k) != 'none'}
        for k in dependent: explicit.pop(k, None)
        proposed = []
    explicit.update({k:v for k,v in answers.items() if k != 'choose'})
    derived = {}
    if explicit.get('product') and explicit['product'] != 'PersProtect': raise ValueError('Непроверенный продукт')
    if explicit.get('audience') and explicit['audience'] not in AUDIENCES: raise ValueError('Непроверенная аудитория')
    angle = explicit.get('angle')
    if angle and angle not in presets['angles']: raise ValueError('Неизвестное направление')
    if angle and explicit.get('product') == 'PersProtect':
        benefit = source_context(presets, angle)['benefit']
        if explicit.get('benefit', benefit) != benefit: raise ValueError('Непроверенное обещание')
        explicit.pop('benefit', None); derived['benefit'] = benefit
    if explicit.get('pair'):
        row = resolve_pair(explicit['pair'], state)
        if explicit.get('logic', row['logic']) != row['logic'] or angle and angle != row['angle']:
            raise ValueError('Пара не соответствует выбранной логике/направлению')
        for k in ('left','right'):
            if k in explicit and explicit[k] != row[k]: raise ValueError('Сцена изменена: нужен draft/approve')
            explicit.pop(k, None); derived[k] = deepcopy(row[k])
        for key,value in dict(direction=row['group'], logic=row['logic']).items():
            explicit.pop(key, None); derived[key] = value
    saved = dict(explicit, **derived)
    def response(**extra):
        return dict(answers=saved, explicit_answers=explicit, derived_answers=derived,
                    complete=False, confirmation='Ответы сохранены.', reminder=REMINDER,
                    proposed=proposed, review=None, **extra)
    if any(k in saved and not isinstance(saved[k],dict) for k in ('left','right')):
        for k in ('left','right','pair'): explicit.pop(k,None); saved.pop(k,None)
        offered = examples(presets,4,saved,state)[:3]
        return response(proposals=offered, shortage=len(offered)<3)
    if angle and not pairs(angle, state=state):
        if answers.get('choose') in ('skip','пропусти','выбери сам'):
            option = examples(presets,0,{},state)[0]
            return interview(presets,option,state,response())
        return response(shortage=True, unavailable_angles=[angle],
            question=dict(step=1, text='Для этого направления нет доступных пар: выберите другое направление или comparison draft → approve.',
                          examples=examples(presets,0,{},state)), next_actions=['comparison draft','comparison approve','choose another angle'])
    missing = next((i for i,keys in enumerate(STEPS) if any(k not in saved for k in keys)),None)
    if missing is not None:
        opts = examples(presets,missing,saved,state)
        if answers.get('choose') in ('skip','пропусти','выбери сам') and opts:
            chosen = {k:v for k,v in opts[0].items() if k in allowed}
            proposed.append(dict(step=missing+1,value=chosen,status='proposed',reason='Первый совместимый вариант; производства не разрешает.'))
            return interview(presets,chosen,state,response())
        return response(question=dict(step=missing+1,text=QUESTIONS[missing],examples=opts),shortage=len(opts)<3)
    selected = saved.get('pairs', [saved['pair']] if saved.get('pair') else [])
    if isinstance(selected,str): selected = [x.strip() for x in selected.split(',') if x.strip()]
    count = saved['concepts']
    if type(count) is not int or count not in (1,2,3): raise ValueError('concepts: 1, 2 или 3')
    if len(selected) != len(set(selected)): raise ValueError('concepts_not_distinct')
    if selected and len(selected) < count:
        opts = [dict(pairs=selected+[r['id']]) for r in pairs(angle,saved.get('logic'),state) if r['id'] not in selected
                and all(c in compatible_constraints(r) for c in saved['constraints']) and saved['placement'] in r['placements']]
        if answers.get('choose') in ('skip','пропусти','выбери сам') and opts:
            return interview(presets,opts[0],state,response())
        return response(question=dict(step=11,text=f'Выбрано {len(selected)} из {count}: добавьте другую пару.',examples=opts),
                        shortage=len(opts)<count-len(selected))
    planned = plan(presets,saved,Path('.'),state,write=False)
    result = response(); result.update(complete=True,spec=deepcopy(saved),prompts=[it['prompt'] for it in planned['items']])
    return result


def cmd(a):
    from prompt_builder import load_presets
    p = load_presets(); action = a.comparison_cmd
    if action == 'list':
        result = dict(pairs=checked_catalogue()['pairs'], labels=checked_catalogue()['label_pairs'])
    elif action == 'freeze':
        if not a.check:
            # Explicit offline maintenance. Never invoked while planning or sending.
            cat = catalogue()
            bad = [e for r in cat['pairs'] for e in P.validate_pair(r, frozen=False)]
            if bad: raise ValueError('freeze: '+', '.join(bad))
            path = ROOT / 'comparisons_policy.py'
            source = path.read_text(encoding='utf-8')
            hashes = {r['id']:digest(r) for r in cat['pairs']}
            source = re.sub(r'^SCENE_SHA256 = .*$', 'SCENE_SHA256 = '+repr(hashes), source, flags=re.M)
            path.write_text(source, encoding='utf-8')
            P.SCENE_SHA256 = hashes
        bad = P.validate_catalogue(catalogue()); print(json.dumps(dict(errors=bad), ensure_ascii=False)); return 3 if bad else 0
    elif action == 'interview':
        answer = read_json(Path(a.file)) if a.file else {}
        prior = read_json(Path(a.resume)) if a.resume else None
        result = interview(p, answer, a.state, prior)
        if a.save: write_json(Path(a.save), result)
        if a.prompts_only:
            if not result['complete']: raise ValueError('Бриф ещё не конкретен; финальных промптов нет')
            print('\n\n'.join(result['prompts'])); return 0
    elif action == 'plan':
        spec = read_json(Path(a.file)) if a.file else {}
        spec = spec.get('spec', spec)
        for key in ('pair', 'angle', 'labels', 'headline', 'cta', 'route', 'ratios', 'visual', 'concepts', 'plate', 'theme'):
            value = getattr(a, key)
            if value is not None: spec[key] = value
        if a.labels is not None: spec['labels_explicit'] = True
        result = plan(p, spec, a.out, a.state, not a.dry_run)
    elif action == 'draft': result = draft(read_json(Path(a.file)), a.state)
    elif action == 'approve': result = approve(a.id, a.state, a.reviewer, a.evidence)
    elif action == 'review': result = review_items(a.batch, a.state, a.reviewer, a.evidence)
    else:
        import comparison_render as R
        import comparison_qa as Q
        if action == 'render': result = R.render_batch(a.batch, a.state)
        elif action == 'qa': result = Q.qa_batch(a.batch)
        elif action == 'blind': result = Q.blind(a.batch, a.id, a.reviewer, a.seen, a.understood)
        elif action == 'critic': result = Q.critic(a.batch, a.id)
        elif action == 'album': result = R.album(a.batch)
        else: raise ValueError('Неизвестное действие comparison')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 3 if action == 'qa' and any(q['status'] != 'PASS' for q in result.values()) else 0


def register(sp, common):
    parser = sp.add_parser('comparison', help='lesson 11: paired static scenes, exact copy and blind human review')
    sub = parser.add_subparsers(dest='comparison_cmd', required=True)
    for name in ('list', 'freeze', 'interview', 'plan', 'draft', 'approve', 'review', 'render', 'qa', 'blind', 'critic', 'album'):
        c = sub.add_parser(name); common(c); c.set_defaults(fn=cmd)
        if name in ('review', 'render', 'qa', 'blind', 'critic', 'album'): c.add_argument('--batch', required=True)
        if name in ('approve', 'blind', 'critic'): c.add_argument('--id', required=True)
        if name in ('approve', 'review', 'blind'): c.add_argument('--reviewer', required=True)
        if name in ('approve', 'review'): c.add_argument('--evidence', required=True)
        if name in ('interview', 'plan', 'draft'): c.add_argument('--file', required=name == 'draft')
        if name == 'freeze': c.add_argument('--check', action='store_true', help='validate frozen scene and label hashes')
        if name == 'interview':
            c.add_argument('--resume'); c.add_argument('--save'); c.add_argument('--prompts-only', action='store_true')
        if name == 'plan':
            for key in ('pair', 'angle', 'labels', 'headline', 'cta', 'route', 'ratios', 'visual', 'plate', 'theme'): c.add_argument('--' + key)
            c.add_argument('--concepts', type=int); c.add_argument('--dry-run', action='store_true')
        if name == 'blind':
            c.add_argument('--seen', required=True); c.add_argument('--understood', required=True, choices=('yes', 'no'))
        help_text = {'batch':'batch directory', 'id':'planned item or custom scene ID', 'reviewer':'Max, after actual words from Max',
                     'evidence':'exact human evidence; agents cannot approve', 'file':'UTF-8 JSON answers, plan or pair',
                     'resume':'saved interview JSON to resume or revise', 'save':'write interview with answers and next question',
                     'prompts_only':'print only complete final prompts; incomplete interview refuses',
                     'pair':'comma-separated approved scene pair IDs', 'angle':'verified angles.json ID',
                     'labels':'exact label pair ID or none; them_us requires explicit selection',
                     'headline':'bank hook ID of at most 10 words, or none', 'cta':'exact bank CTA or none',
                     'route':'overlay (default) or generated', 'ratios':'4:5 (default), 9:16 or 4:5,9:16',
                     'visual':'photo; photographic comparison template', 'theme':'dark (default) or light overlay, bound to specification SHA',
                     'plate':'approved comparison plate; 4:5 can be centred without crop on 9:16',
                     'concepts':'1, 2 or 3 different scene pairs; ratios do not add concepts', 'dry_run':'compile without writing',
                     'seen':'what Max saw before the brief, including change and implied promise', 'understood':'yes or no; no cannot approve/export'}
        for action in c._actions:
            if not action.help and action.dest in help_text: action.help=help_text[action.dest]
