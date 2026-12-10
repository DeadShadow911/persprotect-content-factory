"""Lesson 7: diagnostic / calculator preview statics (the "Adaptive Diagnostic Ad Prompt Builder" as a factory route).

The meta-prompt's nine questions run as a state machine (`interview`). Its creative freedom is bounded by the factory's text rule:
the headline is a bank hook, the CTA a bank CTA or the chosen quiz funnel's own button, and every parameter row with its answer
options is copied verbatim from presets/quiz_snapshot.json — the live quiz. The first row is always the funnel's first screen, so
the preview promises exactly what the quiz shows first (project invariant 2). Two routes:

* local (default): the preview is drawn by the local Chromium engine (`diagnostic_render.py`) with exact text, 0 credits;
  photo and printed-sheet styles use approved text-free plates from the art registry;
* generated: exactly one English image prompt (the meta-prompt's final output) → Max's exact request review → `gen`.
"""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import re
import sys

from core import HERE, read_json, write_json, state_lock, now_iso, unattended
from lesson_models import digest
import diagnostic_quiz as Q

CATALOGUE = HERE / 'presets/diagnostics.json'
STEPS = ('niche', 'subniche', 'audience', 'problem', 'parameters', 'cta', 'style', 'constraints', 'language', 'placement')
NUMBER = {'niche': '1/9', 'subniche': '1/9 · подниша', 'audience': '2/9', 'problem': '3/9', 'parameters': '4/9', 'cta': '5/9',
          'style': '6/9', 'constraints': '7/9', 'language': '8/9', 'placement': '9/9'}
QUESTIONS = {
    'niche': ('Какая широкая ниша или тема у рекламы?', 'What is the broad niche or topic of the advertisement?'),
    'subniche': ('Какая конкретная подниша? Выберите, объедините, измените или предложите свою.',
                 'Select, combine, modify, or replace these with a custom sub-niche.'),
    'audience': ('Для кого реклама?', 'Who is the advertisement intended for?'),
    'problem': ('Какую главную проблему, желаемый результат или обещание показать?',
                'What main problem, desired outcome, or promise should the advertisement highlight?'),
    'parameters': ('Какие 3–7 параметров будут внутри превью диагностики?', 'What 3–7 parameters should appear inside the diagnostic preview?'),
    'cta': ('Какой CTA будет внизу?', 'What CTA should appear at the bottom?'),
    'style': ('Какой визуальный стиль?', 'Which visual style should the advertisement use?'),
    'constraints': ('Есть ли ограничения, требования бренда или обязательные элементы?',
                    'Are there any restrictions, brand requirements, or must-have elements?'),
    'language': ('На каком языке видимый текст?', 'What language should be used for the visible text inside the advertisement?'),
    'placement': ('Где будет реклама и какие пропорции?', 'Where will the advertisement be used, and what aspect ratio should it have?'),
}
SKIP = {'skip', 'no preference', 'any', 'пропустить', 'без разницы', 'неважно', ''}
MORE = {'more', 'другие', 'ещё', 'еще'}
from static_ratios import ALL as _ALL_RATIOS
RATIOS = tuple(_ALL_RATIOS)          # 1:1, 4:5, 9:16 + 2:3, 16:9 (Max 19.10.2026)
AWARE_ORDER = ('UA', 'PA', 'SA', 'PrA', 'MA')
AGENT = re.compile(r'claude|codex|agent|assistant|hermes|бот|агент', re.I)
MIN_EVIDENCE = 12
WORD = re.compile(r"[a-zа-яё0-9']+", re.I)
STOP = {'the', 'a', 'an', 'to', 'of', 'and', 'or', 'your', 'you', 'my', 'is', 'are', 'in', 'on', 'for', 'with', 'it', 'i', 'me'}


def catalogue():
    data = read_json(CATALOGUE, None)
    if not isinstance(data, dict) or data.get('lesson') != 'L7':
        raise ValueError('presets/diagnostics.json missing or not the lesson-7 catalogue')
    return data


def words(text):
    return {w for w in WORD.findall(str(text).lower()) if w not in STOP}


def count_words(text):
    return len(WORD.findall(str(text)))


# ---------------------------------------------------------------- sources of visible text

def lint_clean(presets, text, meta=None, quiz=False):
    """Dossier lint, authority and tone gates. Quiz strings may skip only the filler words Max exempted by a dated decision
    (`quiz_lint_exempt_words`); claims, brands and every other rule still apply."""
    from lint import lint_item, authority_findings
    from surfaces import tone_findings
    guards = presets['guardrails']
    exempt = set(catalogue().get('quiz_lint_exempt_words') or []) if quiz else set()
    if exempt:
        guards = dict(guards, forbidden_words=[w for w in guards.get('forbidden_words', []) if w not in exempt])
    copy = {'sub': text}
    findings = lint_item(copy, meta or {}, guards) + authority_findings(copy)
    return not tone_findings(copy) and not any(f['level'] == 'block' for f in findings)


def persona_code(presets, persona):
    """Hooks are tagged with dossier segment codes (P1…P4); a persona carries its code in the label, e.g. "(P1 Worn-Down …)"."""
    m = re.search(r'\(P(\d)', (presets['personas'].get(persona) or {}).get('label', ''))
    return 'P' + m.group(1) if m else None


def for_persona(presets, hook, persona):
    tags = hook.get('personas') or []
    return persona in tags or persona_code(presets, persona) in tags


def hook_pool(presets, angle, persona=None):
    """Bank hooks of the angle that pass the plan gates and fit a diagnostic headline; persona-tagged first, then by awareness."""
    from surfaces import plannable
    lo, hi = catalogue()['headline_words']
    pool = [h for h in presets['hooks'] if h['angle'] == angle and h.get('use', True) and h.get('status') != 'draft'
            and lo <= count_words(h['text']) <= hi and plannable(presets, h)]
    def key(h):
        aw = h.get('awareness') or ['PA']
        aw = aw[0] if isinstance(aw, list) else aw
        return (not for_persona(presets, h, persona), AWARE_ORDER.index(aw) if aw in AWARE_ORDER else 9, h['id'])
    return sorted(pool, key=key)


def awareness_of(hook):
    aw = hook.get('awareness') or ['PA']
    return aw[0] if isinstance(aw, list) else aw


def shown_row(presets, q):
    """A quiz question shown exactly as the visitor sees it: its text and every answer option, unshortened. None when the
    question is an intro or carries a personalization placeholder, has fewer than two or more than `max_options` options, or
    any of its strings fails the copy gates — a question is never trimmed to pass."""
    lim = catalogue()['parameters']
    if q.get('intro') or q.get('placeholder') or not isinstance(q.get('text'), str):
        return None
    if not 2 <= len(q['options']) <= lim['max_options']:
        return None
    if not all(lint_clean(presets, t, quiz=True) for t in [q['text'], *q['options']]):
        return None
    row = dict(id=q['id'], text=q['text'], options=list(q['options']))
    if q.get('multi'):
        row['multi'] = True
    return row


def funnel_status(presets, f):
    """(usable, reason) for one funnel: excluded by project rules, no plain first screen, or a first screen the gates refuse."""
    cat = catalogue()
    excluded = cat.get('excluded_funnels', {})
    reason = excluded.get(f) or (excluded.get('g-*') if f.startswith('g-') else None)
    if reason:
        return False, reason
    first = Q.first_screen(f)
    if first is None:
        return False, 'у воронки есть интро-экран: первый экран — не вопрос, превью его не повторит'
    if shown_row(presets, first) is None:
        words = [w for w in (presets['guardrails'].get('forbidden_words') or []) if re.search(r'\b' + re.escape(w) + r'\b', ' '.join([first['text'], *first['options']]).lower())]
        return False, ('первый экран квиза нельзя показать целиком: ' + (f"запрещённое линтером слово «{', '.join(words)}»" if words else 'строка не проходит ворота текста')
                       + ' — ждёт решения Max (quiz_lint_exempt_words)')
    return True, None


def usable_funnels(presets, subs):
    return [f for x in subs for f in catalogue()['subniches'][x]['funnels'] if funnel_status(presets, f)[0]]


def cta_pool(presets, funnels, hook=None):
    """Bank CTAs (minus excluded ones) plus the chosen funnels' own check-starting buttons. Nothing is composed."""
    from copy_bank import fragments
    cat = catalogue()['cta']
    bank = fragments(presets)
    seen, rows = set(), []
    for text, sources in bank.items():
        if text in cat['bank_exclude'] or not any(':cta' in s or s.endswith('cta') for s in sources):
            continue
        key = text.rstrip('.').casefold()
        if key not in seen and lint_clean(presets, text):
            seen.add(key)
            rows.append(dict(value=text, source='bank', origin=sources[0]))
    pattern = re.compile(cat['button_pattern'], re.I)
    for f in funnels:
        for b in Q.funnel(f)['buttons']:
            key = b.rstrip('.').casefold()
            if pattern.search(b) and key not in seen and lint_clean(presets, b):
                seen.add(key)
                rows.append(dict(value=b, source='quiz:' + f, origin=f'quiz_snapshot.json:{f}:buttons'))
    aw = awareness_of(hook) if hook else 'PA'
    from prompt_builder import AWARENESS
    own = AWARENESS.get(aw, AWARENESS['PA'])['cta']
    order = {'UA': ('check', 'free'), 'PA': ('check', 'free'), 'SA': ('result', 'see'), 'PrA': ('result', 'show'), 'MA': ('result', 'show')}[aw if aw in AWARE_ORDER else 'PA']
    return sorted(rows, key=lambda r: (r['value'] != own, not any(w in r['value'].lower() for w in order), r['source'] != 'bank', r['value']))


def cta_allowed(presets, cta, funnels):
    return any(r['value'] == cta for r in cta_pool(presets, funnels))


def parameter_sets(presets, subniches, persona=None, hook=None):
    """Candidate sets of 3–7 quiz questions. Each set belongs to one funnel and opens with that funnel's first screen; the rest is
    the funnel's own order, or the questions closest to the persona's situation and the headline. Rows that fail the copy gates
    are left out, and so is any question with more answer options than the layout can hold."""
    cat = catalogue()
    lim = cat['parameters']
    pw = set(cat['persona_words'].get(persona, []))
    hw = words(hook['text']) if hook else set()
    out, seen = [], set()
    chosen = []
    for sub in subniches:
        for f in usable_funnels(presets, [sub]):
            first = shown_row(presets, Q.first_screen(f))
            rest = [r for r in (shown_row(presets, q) for q in Q.funnel(f)['questions'][1:]) if r]
            order = {q['id']: n for n, q in enumerate(Q.funnel(f)['questions'])}
            scored = sorted(rest, key=lambda q: (-len((pw | hw) & words(q['text'] + ' ' + ' '.join(q['options']))), order[q['id']]))
            # Follow-ups come in disjoint chunks of the funnel's order plus the persona's closest questions, so no offered set is
            # merely a longer or shorter copy of another.
            from itertools import combinations
            # Then any other pair of the funnel's own questions in quiz order: pairs are never nested in one another, so a short quiz
            # still yields five genuinely different sets (each is a whole-question subset of the same funnel, nothing invented).
            pairs = [('pair', list(c)) for c in combinations(sorted(rest, key=lambda q: order[q['id']]), 2)]
            for name, picked in [('persona', scored[:2]), ('order_a', rest[:2]), ('order_b', rest[2:4]), ('order_c', rest[4:6]),
                                 ('order_d', rest[6:9]), ('persona_wide', scored[:4])] + pairs:
                if name == 'pair' and sum(1 for o in out if o['funnel'] == f) >= 5:
                    break
                rows = [first] + picked
                if not lim['min'] <= len(rows) <= lim['max']:
                    continue
                ids = tuple(q['id'] for q in rows)
                content = tuple((q['text'], tuple(q['options'])) for q in rows)
                follow = {q['text'] for q in picked}
                if (f, ids) in seen or content in seen or any(follow <= c[1] or c[1] <= follow for c in chosen):
                    continue                  # the same screens, or a nested copy of an offered set, is not a different option
                seen.update({(f, ids), content})
                chosen.append((f, follow))
                out.append(dict(value=f + ':' + ','.join(ids), funnel=f, subniche=sub, rows=deepcopy(rows), kind=name, size=len(rows),
                                first_screen=first['text']))
    # Round-robin over funnels so five options differ in substance, not only in length.
    by = {}
    for s_ in out:
        by.setdefault(s_['funnel'], []).append(s_)
    mixed = []
    while any(by.values()):
        for f in list(by):
            if by[f]:
                mixed.append(by[f].pop(0))
    return mixed


def parse_set(value):
    if not isinstance(value, str) or ':' not in value:
        raise ValueError('parameter set must look like funnel:q1,q2,q3')
    f, ids = value.split(':', 1)
    ids = [x for x in ids.split(',') if x]
    return f, ids


def rows_for(presets, funnel, ids):
    lim = catalogue()['parameters']
    if not lim['min'] <= len(ids) <= lim['max'] or len(set(ids)) != len(ids):
        raise ValueError(f"a diagnostic needs {lim['min']}–{lim['max']} different parameters, got {len(ids)}")
    first = Q.first_screen(funnel)
    if first is None:
        raise ValueError(f'{funnel} opens with an intro screen; a diagnostic preview cannot repeat it')
    if ids[0] != first['id']:
        raise ValueError(f"the first parameter must be the funnel's first screen ({first['id']}: {first['text']})")
    rows = []
    for qid in ids:
        row = shown_row(presets, Q.question(funnel, qid))
        if row is None:
            raise ValueError(f"{funnel}:{qid}: not shown whole — intro, placeholder, fewer than 2 or more than {lim['max_options']} options, or a string the gates refuse")
        rows.append(row)
    return rows


# ---------------------------------------------------------------- options (5 new, adapted to all previous answers)

def persona_card(presets, pid, angle):
    from surfaces import objection_for
    p = presets['personas'][pid]
    hooks = hook_pool(presets, angle, pid)
    mine = [h for h in hooks if for_persona(presets, h, pid)]
    doubt = objection_for(presets, angle) or {}
    return dict(value=pid, label=re.sub(r'\s*\(.*?\)\s*$', '', p['label']), situation=(p.get('situations') or [''])[0],
                awareness=awareness_of(mine[0]) if mine else 'PA', motivation=presets['angles'][angle].get('after_context'),
                pain=presets['angles'][angle].get('pain') or (p.get('situations') or [''])[-1], objection=doubt.get('objection'),
                persona_hooks=len(mine))


def candidates(presets, step, n):
    cat = catalogue()
    if step == 'niche':
        return []
    if step == 'subniche':
        text = str(n.get('niche_text', '')).lower()
        rows = []
        for k, v in cat['subniches'].items():
            usable = usable_funnels(presets, [k])
            reasons = {f: funnel_status(presets, f)[1] for f in v['funnels'] if f not in usable}
            row = dict(value=k, label_ru=v['label_ru'], label_en=v['label_en'], available=bool(usable), quizzes=usable)
            if usable:
                row['first_screen'] = Q.first_screen(usable[0])['text']
            else:
                row['reason'] = '; '.join(f'{f}: {r}' for f, r in reasons.items())
            rows.append(row)
        return sorted(rows, key=lambda r: (not r['available'], not any(a in text for a in cat['subniches'][r['value']]['aliases'])))
    angle = cat['subniches'][n['subniche'][0]]['angle']
    if step == 'audience':
        return [persona_card(presets, pid, angle) for pid in cat['audiences'][n['subniche'][0]] if pid in presets['personas']]
    if step == 'problem':
        return [dict(value=h['id'], text=h['text'], awareness=awareness_of(h), type=h.get('type'),
                     for_persona=for_persona(presets, h, n['audience'])) for h in hook_pool(presets, angle, n['audience'])]
    hook = next(h for h in presets['hooks'] if h['id'] == n['problem'])
    if step == 'parameters':
        return [dict(value=s['value'], funnel=s['funnel'], size=s['size'], rows=[f"{r['text']} — " + ' / '.join(r['options']) for r in s['rows']],
                     first_screen=s['first_screen']) for s in parameter_sets(presets, n['subniche'], n['audience'], hook)]
    funnels = [n['parameters']['funnel']]
    if step == 'cta':
        return [dict(value=r['value'], source=r['source']) for r in cta_pool(presets, funnels, hook)]
    if step == 'style':
        order = cat['style_order'].get(n['audience'], list(cat['styles']))
        size = len(n['parameters']['ids'])
        out = []
        for k in order:
            reason = None
            if size > cat['style_capacity'][k]:
                reason = f'стиль вмещает {cat["style_capacity"][k]} строк, в наборе {size}'
            elif cat['styles'][k].get('plate') == 'hero' and not hero_art(n['audience'], '4:5'):
                reason = 'нет одобренного фото героя этой персоны в реестре фонов'
            out.append(dict(value=k, label_ru=cat['styles'][k]['label_ru'], available=reason is None, reason=reason,
                            **{f: cat['styles'][k][f] for f in ('typography', 'palette', 'grid', 'cards', 'iconography', 'dataviz', 'imagery', 'mood')},
                            rows_as=cat['styles'][k]['element'], fits_rows=f"{size}/{cat['style_capacity'][k]}"))
        # A longer set favours the roomier layouts; the CTA's length favours a full-width button.
        return sorted(out, key=lambda r: (not r['available'], 0 if size <= 3 else cat['style_capacity'][r['value']] < 5, order.index(r['value'])))
    if step == 'constraints':
        return [dict(value=k, label_ru=cat['constraints'][k]['label_ru']) for k in cat['constraint_order'][n['style']['id']]]
    if step == 'language':
        return [dict(value=k, label_ru=v['label_ru'], available=v['available'], reason=v.get('reason_ru')) for k, v in cat['languages'].items()]
    if step == 'placement':
        pref = cat['ratio_preference'].get(n['audience'], '4:5')
        rows = []
        for p in cat['placements']:
            fits = n['style']['id'] in p.get('fits', [])
            rows.append(dict(value=p['id'], label_ru=p['label_ru'], ratio=p['ratio'], recommended=bool(fits and p['ratio'] == pref),
                             available=not p.get('unavailable') and fits,
                             reason=p.get('reason_ru') or (None if fits else f"стиль {n['style']['id']} не собирается в {p['ratio']}")))
        return sorted(rows, key=lambda r: (not r['recommended'], not r['available']))
    raise ValueError('unknown step ' + step)


def page(rows, offered, k=5):
    """Up to k available options never shown before for this step; fewer only when the catalogue honestly runs out."""
    shown = set(offered or [])
    fresh = [r for r in rows if r.get('available', True) and json.dumps(r['value'], sort_keys=True) not in shown]
    return fresh[:k]


def hero_art(persona, ratio):
    import anim_art as A
    return [i for i in A.load()['items'] if i['kind'] == 'hero' and i['ratio'] == ratio and i.get('persona_id') == persona
            and i.get('hero_bbox') and i.get('face_roi')]


# ---------------------------------------------------------------- answers: select, combine, modify, custom, skip

def nearest(rows, text, field):
    t = words(text)
    scored = sorted(rows, key=lambda r: -len(t & words(r.get(field, '') if isinstance(r.get(field), str) else json.dumps(r.get(field)))))
    best = scored[0] if scored else None
    if best is None or not t & words(best.get(field, '') if isinstance(best.get(field), str) else json.dumps(best.get(field))):
        return None
    return best


def normalize(presets, step, value, n):
    """(value, assumption) or raises Clarify. Vague answers get the most reasonable reading, written down as an assumption."""
    cat = catalogue()
    skip = isinstance(value, str) and value.strip().lower() in SKIP
    if step == 'niche':
        text = str(value).lower()
        if skip:
            return cat['niche']['id'], 'ниша не указана — завод делает только PersProtect: приватность персональных данных'
        if any(a in text for a in cat['niche']['aliases']):
            return cat['niche']['id'], None if text.strip() == cat['niche']['id'] else f"«{value}» читается как ниша PersProtect: {cat['niche']['label_ru']}"
        raise Clarify(cat['niche']['out_of_scope_ru'], [])
    rows = candidates(presets, step, n)
    if step == 'subniche':
        values = value if isinstance(value, list) else [value]
        out, notes = [], []
        for v in values:
            if skip:
                out.append(rows[0]['value']); notes.append('подниша не выбрана — взята первая по смыслу ниши: ' + rows[0]['value']); break
            if v in cat['subniches']:
                if not usable_funnels(presets, [v]):
                    raise Clarify('Эта подниша сейчас недоступна: ' + next(r['reason'] for r in rows if r['value'] == v), page(rows, []))
                out.append(v); continue
            hit = next((k for k, s in cat['subniches'].items() if any(a in str(v).lower() for a in s['aliases'])), None)
            if hit is None:
                raise Clarify('Свою поднишу завод сопоставляет с проверками PersProtect; эта не совпала ни с одной', page(rows, []))
            out.append(hit); notes.append(f'«{v}» → {hit}')
        out = list(dict.fromkeys(out))
        if len(out) > 1:
            notes.append(f"комбинация: основная {out[0]} (угол и заголовок), параметры из воронок {', '.join(out)}")
        return out, '; '.join(notes) or None
    if step == 'audience':
        values = value if isinstance(value, list) else [value]
        if skip:
            return rows[0]['value'], 'аудитория не выбрана — взят первый сегмент для этой подниши: ' + rows[0]['value']
        ids = [v for v in values if v in presets['personas']]
        if len(ids) > 1:
            raise Clarify('Одно превью — один сегмент: заголовок, стиль и фото подбираются под одну персону. Выберите основную.',
                          [r for r in rows if r['value'] in ids])
        if ids:
            return ids[0], None
        hit = nearest(rows, ' '.join(map(str, values)), 'label') or nearest(rows, ' '.join(map(str, values)), 'situation')
        if hit is None:
            raise Clarify('Аудиторию завод берёт из персон досье; описание не совпало ни с одной', page(rows, []))
        return hit['value'], f"«{value}» → персона {hit['value']} ({hit['label']})"
    if step == 'problem':
        if skip:
            return rows[0]['value'], 'обещание не выбрано — взят первый хук банка для этой персоны: ' + rows[0]['text']
        if isinstance(value, list):
            return normalize(presets, step, value[0], n)[0], 'на картинке один заголовок: взят первый из комбинации'
        hit = next((r for r in rows if value in (r['value'], r['text'])), None)
        if hit:
            return hit['value'], None
        near = nearest(rows, value, 'text')
        if near is None:
            raise Clarify('Свой заголовок завод не сочиняет: нужен хук банка (новый — hooks draft → approve Max)', page(rows, []))
        return near['value'], f"свой текст не из банка — взят ближайший по смыслу хук банка {near['value']} «{near['text']}»; новый текст — только hooks draft + approve Max"
    if step == 'parameters':
        sets = parameter_sets(presets, n['subniche'], n['audience'], next(h for h in presets['hooks'] if h['id'] == n['problem']))
        if skip:
            s = sets[0]
            return dict(funnel=s['funnel'], ids=[r['id'] for r in s['rows']]), 'параметры не выбраны — взят первый набор: ' + s['value']
        if isinstance(value, dict):                 # modify: {"base": "funnel:q1,…", "add": [...], "remove": [...]}
            f, ids = parse_set(value.get('base'))
            ids = [i for i in ids if i not in set(value.get('remove') or [])] + [i for i in (value.get('add') or []) if i not in ids]
            rows_for(presets, f, ids)
            return dict(funnel=f, ids=ids), 'изменённый набор: ' + f + ':' + ','.join(ids)
        if isinstance(value, list):                 # combine sets of one funnel; first screen stays first
            parsed = [parse_set(v) for v in value]
            funnels = {f for f, _ in parsed}
            if len(funnels) != 1:
                raise Clarify('Объединять можно наборы одной воронки: одно объявление ведёт в один квиз', page(rows, []))
            f = parsed[0][0]
            ids = list(dict.fromkeys(i for _, part in parsed for i in part))
            lim = cat['parameters']['max']
            note = None
            if len(ids) > lim:
                ids, note = ids[:lim], f'объединено больше {lim} параметров — оставлены первые {lim}'
            rows_for(presets, f, ids)
            return dict(funnel=f, ids=ids), note or 'объединённый набор: ' + f + ':' + ','.join(ids)
        if isinstance(value, str) and ':' in value:
            f, ids = parse_set(value)
            note = None
            first = Q.first_screen(f)['id']
            if ids and ids[0] != first:
                ids = [first] + [i for i in ids if i != first]
                note = f'первым поставлен первый экран квиза ({first}) — обещание креатива = первый экран'
            rows_for(presets, f, ids)
            return dict(funnel=f, ids=ids), note
        best = max(sets, key=lambda s: len(words(value) & words(' '.join(r['text'] for r in s['rows']))), default=None)
        if best is None or not words(value) & words(' '.join(r['text'] for r in best['rows'])):
            raise Clarify('Параметры — вопросы реального квиза; описание не совпало ни с одним набором', page(rows, []))
        return dict(funnel=best['funnel'], ids=[r['id'] for r in best['rows']]), f"«{value}» → набор {best['value']}"
    if step == 'cta':
        if skip:
            return rows[0]['value'], 'CTA не выбран — взят первый подходящий: ' + rows[0]['value']
        if isinstance(value, list):
            value = value[0]
        hit = next((r for r in rows if r['value'] == value), None)
        if hit:
            return hit['value'], None
        near = nearest(rows, value, 'value')
        if near is None:
            raise Clarify('CTA — строка банка или кнопка квиза; свой текст не сочиняется', page(rows, []))
        return near['value'], f"«{value}» → ближайший CTA из банка/квиза «{near['value']}»"
    if step == 'style':
        def chosen(d, note):                  # an explicitly chosen style this audience cannot get is a question back, not a crash later
            row = next((r for r in rows if r['value'] == d['id']), None)
            if row is not None and not row.get('available', True):
                raise Clarify(f"Стиль {d['id']} сейчас недоступен для этой аудитории: {row['reason']}. Выберите другой.", page(rows, []))
            return d, note
        if skip:
            return chosen(dict(id=rows[0]['value']), 'стиль не выбран — взят первый для этой аудитории: ' + rows[0]['value'])
        if isinstance(value, list):
            return chosen(dict(id=normalize(presets, step, value[0], n)[0]['id'], palette_from=value[1] if len(value) > 1 and value[1] in cat['styles'] else None),
                          'комбинация стилей: раскладка первого, палитра второго')
        if isinstance(value, dict):
            base, pal = value.get('base'), value.get('palette_from')
            if base not in cat['styles'] or (pal is not None and pal not in cat['styles']):
                raise Clarify('Изменение стиля: base и palette_from — стили каталога', page(rows, []))
            return chosen(dict(id=base, palette_from=pal), 'изменённый стиль: раскладка ' + base + (', палитра ' + pal if pal else ''))
        if value in cat['styles']:
            return chosen(dict(id=value), None)
        near = nearest([dict(r, text=' '.join(str(r[f]) for f in ('label_ru', 'typography', 'palette', 'mood', 'imagery'))) for r in rows], value, 'text')
        if near is None:
            raise Clarify('Свой стиль завод сопоставляет с пятью исполнимыми направлениями; описание не совпало', page(rows, []))
        return chosen(dict(id=near['value']), f"«{value}» → стиль {near['value']}")
    if step == 'constraints':
        if skip or value in (None, [], 'none'):
            return [], None
        names = [x for x in value.split(',') if x] if isinstance(value, str) else list(value)
        bad = [x for x in names if x not in cat['constraints']]
        if bad:
            raise Clarify('Неизвестные ограничения: ' + ', '.join(bad) + '. Обязательные элементы — только из каталога: свой текст не добавляется', page(rows, []))
        names = list(dict.fromkeys(names))
        problem = constraint_problem(cat, names, n.get('cta'), len(n['parameters']['ids']))
        if problem:
            raise Clarify(problem, page(rows, []))
        return names, None
    if step == 'language':
        if skip:
            return 'en-US', 'язык не выбран — американский английский (язык квиза и банка)'
        v = value[0] if isinstance(value, list) else value
        lang = cat['languages'].get(v)
        if lang is None:
            low = str(v).lower()
            v = 'es-US' if ('span' in low or 'испан' in low) else 'en-US' if ('engl' in low or 'англ' in low) else None
            if v is None:
                raise Clarify('Язык — из списка; другие языки требуют согласованного банка и квиза', page(rows, []))
            lang = cat['languages'][v]
        if not lang['available']:
            raise Clarify(lang['reason_ru'], [r for r in rows if r['available']])
        return v, None
    if step == 'placement':
        if skip:
            rec = next((r for r in rows if r['recommended']), next(r for r in rows if r['available']))
            return rec['value'], 'площадка не выбрана — взята рекомендованная: ' + rec['label_ru']
        v = value[0] if isinstance(value, list) else value
        hit = next((r for r in rows if v in (r['value'], r['ratio'])), None)
        if hit is None or not hit['available']:
            raise Clarify((hit or {}).get('reason') or 'площадка/пропорция не из списка', [r for r in rows if r['available']])
        return hit['value'], None
    raise ValueError('unknown step ' + step)


def constraint_problem(cat, names, cta, rows):
    for c in cat.get('constraint_conflicts', []):
        if set(c['pair']) <= set(names):
            return c['reason_ru']
    if 'no_logo' in names and cta and any(w.lower() in cta.lower() for w in cat.get('brand_words', [])):
        return f'«без логотипа и названия бренда» противоречит выбранному CTA «{cta}»: смените CTA или ограничение'
    maxr = min([cat['constraints'][c]['max_rows'] for c in names if cat['constraints'][c].get('max_rows')] or [99])
    if rows > maxr:
        return f'ограничение «не больше {maxr} строк», а в наборе {rows}: смените набор или ограничение'
    return None


class Clarify(Exception):
    def __init__(self, reason, options):
        super().__init__(reason)
        self.reason, self.options = reason, options


def label_of(step, value):
    if isinstance(value, dict):
        return value.get('id') or value.get('funnel', '') + ':' + ','.join(value.get('ids', []))
    return ', '.join(value) if isinstance(value, list) else str(value)


def interview(presets, answers, state=None):
    """One question per call. Answers given earlier are never asked again; `_offered` remembers what each step showed so that
    'more' (and any repeat call) brings five options not shown before. The final prompt appears only when all nine are answered."""
    answers = dict(answers or {})
    offered = deepcopy(answers.pop('_offered', {}) or {})
    unknown = set(answers) - set(STEPS)
    if unknown:
        raise ValueError('unknown interview keys: ' + ', '.join(sorted(unknown)))
    n, assumptions, ack = {}, [], None
    for step in STEPS:
        ru, en = QUESTIONS[step]
        given = answers.get(step)
        if step in answers and not (isinstance(given, str) and given.strip().lower() in MORE):
            try:
                value, note = normalize(presets, step, given, n)
            except Clarify as c:
                return dict(done=False, step=NUMBER[step], key=step, question_en=en, question_ru=ru, answered_as=given, clarify=c.options,
                            reason=c.reason, offered=offered, note='Нужно уточнение: без него ответ не исполним.')
            if step == 'niche':
                n['niche_text'] = given
            n[step] = value
            if step == 'parameters':
                n['parameters'] = dict(value)
            if note:
                assumptions.append(dict(step=step, assumption=note))
            ack = f'Принято: {label_of(step, value)}.'
            continue
        opts = page(candidates(presets, step, n), offered.get(step))
        offered.setdefault(step, []).extend(json.dumps(o['value'], sort_keys=True) for o in opts)
        allrows = candidates(presets, step, n)
        unavailable = [dict(value=r['value'], reason=r.get('reason')) for r in allrows if not r.get('available', True)]
        exhausted = step != 'niche' and len(opts) < 5
        return dict(done=False, step=NUMBER[step], key=step, question_en=en, question_ru=ru, ack=ack, options=opts,
                    assumptions=assumptions, offered=offered, shortage=exhausted, unavailable=unavailable,
                    exhausted_reason=(f'исполнимых вариантов на этом шаге {len(opts)}: остальные уже показаны или недоступны (см. unavailable)'
                                      if exhausted else None),
                    rule='Один вопрос за сообщение. Ответ: значение варианта, список (объединить), объект {"base", …} (изменить), '
                         'свой текст (завод сопоставит и запишет допущение), "skip" или "more" (пять новых вариантов).'
                         + (' Примеров до первого ответа нет — так в уроке.' if step == 'niche' else ''))
    spec = spec_from(n)
    preview = plan(presets, spec, (Path(state).parent / 'out') if state else HERE / 'out', state or HERE / 'state', write=False)
    item = preview['items'][0]
    return dict(done=True, ack=ack, assumptions=assumptions, spec=spec, prompt=item['prompt'], visible_text=item['copy_lines'],
                next='python factory.py diagnostic plan --file spec.json',
                rule='Ровно один английский промпт; весь видимый текст — в кавычках, из банка и квиза.')


def spec_from(n):
    return dict(subniche=n['subniche'], persona=n['audience'], hook=n['problem'], funnel=n['parameters']['funnel'],
                parameters=n['parameters']['ids'], cta=n['cta'], style=n['style']['id'], palette_from=n['style'].get('palette_from'),
                constraints=n['constraints'], language=n['language'], placement=n['placement'], route='local', model='chatgpt')


# ---------------------------------------------------------------- snapshot, copy and the single English prompt

def placement_row(cat, pid):
    row = next((p for p in cat['placements'] if p['id'] == pid), None)
    if row is None:
        raise ValueError('unknown placement ' + str(pid))
    if row.get('unavailable') or row['ratio'] not in RATIOS:
        raise ValueError(f"{pid}: {row.get('reason_ru') or 'ratio outside the static inventory'}")
    return row


def compile_copy(presets, s):
    """Rebuild every visible string from selector IDs; stored copy is never trusted."""
    d = s['diagnostic']
    hook = next(h for h in presets['hooks'] if h['id'] == s['hook_id'] and h.get('use', True) and h.get('status') != 'draft')
    rows = rows_for(presets, d['funnel'], [r['id'] for r in d['rows']])
    if not cta_allowed(presets, d['cta'], [d['funnel']]):
        raise ValueError('CTA is neither a bank CTA nor a check button of the chosen funnel')
    labels = [x for r in rows for x in [r['text'], *r['options']]]
    labels += matrix_labels(d['style'], rows)
    return {'hook': hook['text'], 'labels': labels, 'cta': d['cta']}


def matrix_labels(style, rows):
    """selector_matrix (the lesson's example 2): an empty selection grid of the second parameter's answers against the third's.
    Its headers repeat those answer strings; no cell carries a value."""
    if style != 'selector_matrix' or len(rows) < 3:
        return []
    return list(rows[1]['options']) + list(rows[2]['options'])


def audience_text(presets, persona):
    """Staging prose about who the quiz is for — never ad copy: quotation marks are dropped so the words read as description, not as
    a string to draw (the visible-text gate still sees only the copy lines)."""
    p = presets['personas'][persona]
    label = re.sub(r'\s*\(.*?\)\s*$', '', p['label'])
    return re.sub(r"(?<!\w)['\"“”‘’]([^'\"“”‘’]+)['\"“”‘’](?!\w)", r'\1', label)


def style_fields(cat, d):
    st = dict(cat['styles'][d['style']])
    if d.get('palette_from'):
        st['palette'] = cat['styles'][d['palette_from']]['palette']
    return st


ELEMENT = {'grid_cells': 'a spreadsheet row whose answer options sit in empty grid cells',
           'pill_row': 'a labelled row of rounded option pills, none selected',
           'tick_cells': 'a hand-drawn table row with each option in its own empty hand-drawn cell',
           'box_row': 'a selector row of neutral option boxes, none highlighted',
           'table_rows': 'a printed table row with each option in an empty answer cell'}


def qt(text):
    """Quote a visible string for the prompt; a quiz string that itself contains straight quotes (Got a "your data leaked" notice) is
    delimited by curly quotes so the copy gate extracts it whole."""
    if '"' in text and '“' not in text and '”' not in text:
        return '“' + text + '”'
    return '"' + text + '"'


def render(presets, s):
    """The meta-prompt's FINAL OUTPUT: exactly one English prompt, nothing else."""
    cat = catalogue()
    d = s['diagnostic']
    st = style_fields(cat, d)
    copy = compile_copy(presets, s)
    sub = cat['subniches'][d['subniche'][0]]
    rows = '; '.join(f'row {i}: {qt(r["text"])} with the options ' + ', '.join(qt(o) for o in r['options'])
                     for i, r in enumerate(d['rows'], 1))
    extra = [cat['constraints'][c]['prompt'] for c in d['constraints']]
    negatives = [cat['constraints'][c]['negative'] for c in d['constraints'] if cat['constraints'][c].get('negative')]
    plate = ''
    if st.get('plate') == 'hero':
        plate = ' Photograph: a natural, unposed text-free photo of the person in a home setting fills one side; the diagnostic panel sits in the empty area beside them.'
    elif st.get('plate') == 'surface':
        plate = ' Scene: a real photographed surface (clipboard, poster or booklet) in a lived-in room; the diagnostic is printed on its blank sheet with believable perspective and paper texture.'
    matrix = matrix_labels(d['style'], d['rows'])
    grid = ''
    if matrix:
        a, b = d['rows'][1]['options'], d['rows'][2]['options']
        grid = (' Under the rows an empty selection matrix: column headers ' + ', '.join(qt(x) for x in a) + '; row headers '
                + ', '.join(qt(x) for x in b) + '; every cell stays empty.')
    parts = [
        f"Static {s['ratio']} advertisement that previews a {sub['label_en']} — a short diagnostic quiz for {audience_text(presets, s['persona'])}.",
        f"Reading order and hierarchy: the headline at the top is the largest text; below it the diagnostic panel with {len(d['rows'])} parameter rows; "
        "under the rows an empty result area; the CTA button at the bottom. Generous, even spacing and clear margins; nothing overlaps.",
        f'Headline, exactly: {qt(copy["hook"])}.',
        f"Diagnostic parameters, each shown as {ELEMENT[st['element']]}: {rows}.{grid}",
        f'CTA button at the bottom, exactly: {qt(copy["cta"])}.',
        f"Visual direction: typography {st['typography']}; palette {st['palette']}; grid {st['grid']}; cards {st['cards']}; "
        f"iconography {st['iconography']}; data visualization {st['dataviz']}; imagery {st['imagery']}; mood {st['mood']}.{plate}",
    ]
    if extra:
        parts.append(' '.join(e[0].upper() + e[1:] + '.' for e in extra))
    parts.append('The preview looks credible and useful but unfinished: no option is selected and the result area is visibly empty, '
                 'so the viewer wants to continue into the quiz. The headline, the diagnostic content and the CTA are clearly distinct.')
    parts.append('All visible text is American English, exactly as quoted, with accurate spelling and highly legible rendering. '
                 'No other text, no extra claims, statistics, badges, logos, brand names, watermarks or AI labels'
                 + ''.join(', ' + x for x in negatives) + '.')
    return ' '.join(parts)


def snapshot_for(presets, spec):
    cat = catalogue()
    subs = spec.get('subniche')
    subs = [subs] if isinstance(subs, str) else list(subs or [])
    if not subs or any(x not in cat['subniches'] for x in subs):
        raise ValueError('subniche must be one or more of ' + ', '.join(cat['subniches']))
    angle = cat['subniches'][subs[0]]['angle']
    persona = spec.get('persona')
    if persona not in presets['personas']:
        raise ValueError('unknown persona ' + str(persona))
    hook = next((h for h in hook_pool(presets, angle, persona) if spec.get('hook') in (h['id'], h['text'])), None)
    if hook is None:
        raise ValueError(f"hook {spec.get('hook')} is not a plannable {angle} bank hook of {cat['headline_words'][0]}–{cat['headline_words'][1]} words")
    funnel = spec.get('funnel')
    if funnel not in {f for x in subs for f in cat['subniches'][x]['funnels']}:
        raise ValueError(f'funnel {funnel} does not belong to the chosen sub-niche(s)')
    ids = spec.get('parameters') or []
    rows = rows_for(presets, funnel, list(ids))
    style = spec.get('style')
    if style not in cat['styles'] or (spec.get('palette_from') and spec['palette_from'] not in cat['styles']):
        raise ValueError('style must be one of ' + ', '.join(cat['styles']))
    constraints = list(spec.get('constraints') or [])
    if any(c not in cat['constraints'] for c in constraints):
        raise ValueError('unknown constraint; one of ' + ', '.join(cat['constraints']))
    problem = constraint_problem(cat, constraints, spec.get('cta'), len(rows))
    if problem:
        raise ValueError(problem)
    if len(rows) > cat['style_capacity'][style]:
        raise ValueError(f"style {style} holds {cat['style_capacity'][style]} parameter rows, the set has {len(rows)}")
    lang = cat['languages'].get(spec.get('language') or 'en-US')
    if not lang or not lang['available']:
        raise ValueError((lang or {}).get('reason_ru') or 'unknown language')
    placement = placement_row(cat, spec.get('placement') or 'meta_feed_4x5')
    if style not in placement['fits']:
        raise ValueError(f"style {style} does not fit placement {placement['id']}")
    cta = spec.get('cta')
    if not cta_allowed(presets, cta, [funnel]):
        raise ValueError(f'CTA «{cta}» is neither a bank CTA nor a check-starting button of quiz {funnel}')
    plate = plate_for(cat, style, placement['ratio'], spec.get('plate'), constraints, persona)
    d = dict(lesson='L7', niche=cat['niche']['id'], subniche=subs, funnel=funnel, rows=rows, first_screen=rows[0]['text'], cta=cta,
             style=style, palette_from=spec.get('palette_from'), constraints=constraints, language=spec.get('language') or 'en-US',
             placement=placement['id'], plate=plate, quiz_js_sha256=Q.snapshot()['js_sha256'], hook_sha256=digest(hook['text']))
    s = dict(angle=angle, format='diagnostic_preview', persona=persona, style=style, scene=None, emotion=None, ratio=placement['ratio'],
             hook=hook['text'], hook_id=hook['id'], awareness=awareness_of(hook), refs=[], brand='off', diagnostic=d)
    s['copy'] = compile_copy(presets, s)
    return s


def plate_for(cat, style, ratio, requested, constraints, persona=None):
    """Photo and printed-sheet styles draw on approved text-free art: a hero with a measured empty area, or a surface whose blank
    sheet has measured corners. Nothing is generated for the plate."""
    kind = cat['styles'][style].get('plate')
    if not kind:
        if requested:
            raise ValueError(f'style {style} draws no photo plate')
        return None
    import anim_art as A
    allowed = cat['styles'][style].get('plate_ids') or []
    items = [i for i in A.load()['items'] if i['kind'] == kind and i['ratio'] == ratio and
             (i.get('hero_bbox') and i.get('face_roi') if kind == 'hero' else i.get('corners'))]
    # Order by the catalogue's preference: paper carriers for a printed sheet (never a phone or laptop screen), heroes with a face box.
    items = sorted([i for i in items if any(a in i['art_id'] for a in allowed)], key=lambda i: next(n for n, a in enumerate(allowed) if a in i['art_id']))
    if kind == 'hero':                        # the photo shows this persona, never a stand-in of another segment
        items = [i for i in items if i.get('persona_id') == persona]
    if requested:
        items = [i for i in items if i['art_id'] == requested]
    if not items:
        raise ValueError(f'no approved {kind} art in {ratio} for style {style}' + (f' with id {requested}' if requested else ''))
    item = items[0]
    return dict(art_id=item['art_id'], sha256=item['sha256'], kind=kind)


MODELS = {'chatgpt': ('chatgpt_imagegen', {}, 0, 'chatgpt'),
          'nano_banana_2': ('nano_banana_pro', {'resolution': '1k'}, 2, 'higgsfield'),
          'nano_banana_pro': ('nano_banana_pro', {'resolution': '1k'}, 2, 'higgsfield'),
          'gpt_image_2': ('gpt_image_2', {'quality': 'high'}, 2, 'higgsfield')}


def item_for(presets, s, route, model_key):
    from textcheck import expected_strings
    model, params, cost, provider = MODELS[model_key]
    item = dict(angle=s['angle'], format='diagnostic_preview', persona=s['persona'], style=s['style'], scene=None, emotion=None,
                ratio=s['ratio'], hook=s['hook'], hook_id=s['hook_id'], copy=deepcopy(s['copy']), awareness=s['awareness'], refs=[],
                brand='off', prompt=render(presets, s), kind='diagnostic_preview', route=route, lesson='L7',
                effective_snapshot=deepcopy(s), reroll=False, same_prompt=False, changed={}, locked=['hook', 'copy'],
                funnel=s['diagnostic']['funnel'], first_screen=s['diagnostic']['first_screen'], risk_flags=[])
    if route == 'generated':
        from static_ratios import check
        check(model, s['ratio'])
        item.update(model=model, params=params, est_credits=cost, provider=provider, requires_request_review=True,
                    model_reason='lesson 7: ChatGPT by subscription unless Max selects Nano Banana 2 / GPT Image 2')
    else:
        item.update(model='local_chromium', params={}, est_credits=0, provider='local', render_command='diagnostic render')
    item['copy_lines'] = expected_strings(item)
    return item


def gate(presets, item):
    from copy_bank import allowed_copy
    from hero_staging import require_clean
    allowed_copy(item, presets)
    require_clean(item['copy'])
    bad = flags(presets, item)
    if bad:
        raise ValueError('planned item fails its own gate: ' + ', '.join(bad))


def plan(presets, spec, out, state, write=True):
    route = spec.get('route') or 'local'
    if route not in ('local', 'generated'):
        raise ValueError('route: local (default, exact text, 0 credits) | generated (one English prompt → Max review → gen)')
    model_key = spec.get('model') or 'chatgpt'
    if model_key not in MODELS:
        raise ValueError('model: ' + ', '.join(MODELS))
    s = snapshot_for(presets, spec)
    item = item_for(presets, s, route, model_key)
    gate(presets, item)
    result = dict(route=route, spec=spec, items=[item])
    if not write:
        return result
    from lessons_static import save_items
    batch = save_items([item], out, state, 'diagnostic_preview', diagnostic_plan=spec, lesson='L7', route=route)
    bdir = Path(out) / batch['batch_id']
    batch['next'] = (f'python factory.py diagnostic render --batch {bdir}' if route == 'local' else
                     f'python factory.py diagnostic review --batch {bdir} --reviewer Max --evidence "слова Max"')
    return batch


# ---------------------------------------------------------------- the final gate

def flags(presets, item):
    try:
        cat = catalogue()
        s = item['effective_snapshot']
        d = s['diagnostic']
        bad = []
        try:
            fresh = snapshot_for(presets, dict(subniche=d['subniche'], persona=s['persona'], hook=s['hook_id'], funnel=d['funnel'],
                                               parameters=[r['id'] for r in d['rows']], cta=d['cta'], style=d['style'],
                                               palette_from=d.get('palette_from'), constraints=d['constraints'], language=d['language'],
                                               placement=d['placement'], plate=(d.get('plate') or {}).get('art_id')))
        except (ValueError, StopIteration) as exc:
            return ['diagnostic_catalogue:' + str(exc)[:80]]
        if fresh != s:
            bad.append('diagnostic_contract')
        if item['copy'] != s['copy'] or item['hook'] != s['hook'] or item['hook_id'] != s['hook_id'] or item.get('ratio') != s['ratio']:
            bad.append('diagnostic_contract')
        if item.get('refs') or s.get('refs'):
            bad.append('diagnostic_refs')
        if item['prompt'] != render(presets, s):
            bad.append('diagnostic_prompt')
        if d['rows'][0]['id'] != Q.first_screen(d['funnel'])['id']:
            bad.append('diagnostic_first_screen')
        if d['quiz_js_sha256'] != Q.snapshot()['js_sha256']:
            bad.append('diagnostic_quiz_snapshot')
        from lesson_models import visible_strings
        from copy_bank import copy_strings
        quoted = visible_strings(item['prompt'])
        if sorted(set(quoted)) != sorted(copy_strings(item['copy'])):
            bad.append('diagnostic_visible_text')
        if item.get('route') == 'generated' and item.get('model') not in {m[0] for m in MODELS.values()}:
            bad.append('diagnostic_model')
        if item.get('route') == 'local' and item.get('est_credits'):
            bad.append('diagnostic_credits')
        review = item.get('request_review')
        if review is not None and (AGENT.search(str(review.get('reviewer', ''))) or len(str(review.get('evidence', '')).strip()) < MIN_EVIDENCE
                                   or review.get('prompt_sha256') != digest(item['prompt'])):
            bad.append('diagnostic_review')
    except (KeyError, TypeError, ValueError, AttributeError, StopIteration):
        return ['diagnostic_contract']
    return list(dict.fromkeys(bad))


def provenance(item, presets):
    """Staging prose (style, plate scene) is compiler text the gate does not vouch for: generated items need Max's exact request
    review before any send; flags() still audit the whole contract."""
    flags(presets, item)
    return False


def review_record(item, reviewer, evidence):
    import provider_request as G
    payload = dict(item.get('params') or {}, aspect_ratio=item['ratio'], prompt=item['prompt'])
    contract = G.review_payload(item['model'], payload)
    from copy_bank import copy_strings
    return dict(reviewed_by='max' if str(reviewer).strip().lower() == 'max' else 'human', reviewer=str(reviewer).strip(),
                evidence=str(evidence).strip(), request_sha256=G.digest(contract), visible_text=sorted(copy_strings(item['copy'])),
                spoken_text=[], reviewed_at=now_iso(), prompt_sha256=digest(item['prompt']), item_id=item.get('id'))


def check_reviewer(reviewer, evidence):
    if (unattended() or not isinstance(reviewer, str) or not isinstance(evidence, str) or not reviewer.strip() or AGENT.search(reviewer)
            or len(evidence.strip()) < MIN_EVIDENCE or not re.search(r'[A-Za-zА-Яа-я]', evidence)):
        raise ValueError(f'human reviewer and evidence of at least {MIN_EVIDENCE} characters required; agents and unattended runs cannot review')


def review_items(bdir, state, reviewer, evidence):
    from prompt_builder import load_presets
    check_reviewer(reviewer, evidence)
    bdir, state = Path(bdir), Path(state)
    presets = load_presets()
    with state_lock(bdir), state_lock(state):
        batch = read_json(bdir / 'batch.json')
        if not isinstance(batch, dict) or batch.get('mode') != 'diagnostic_preview' or batch.get('route') != 'generated':
            raise ValueError('diagnostic review applies to generated diagnostic_preview batches')
        ledger_path = state / 'prompt-reviews.json'
        ledger = read_json(ledger_path, [])
        if not isinstance(ledger, list):
            raise ValueError('invalid prompt-reviews.json')
        for item in batch['items']:
            if flags(presets, item):
                raise ValueError(item['id'] + ': item differs from the compiler or fails its gate; re-plan')
            record = review_record(item, reviewer, evidence)
            item['request_review'] = record
            ledger.append(dict(record, batch_id=batch['batch_id']))
        write_json(bdir / 'batch.json', batch)
        write_json(ledger_path, ledger)
    return dict(batch_id=batch['batch_id'], reviewed=[i['id'] for i in batch['items']], reviewer=str(reviewer).strip())


def verify_batch(batch, state):
    """Send-time check: a generated diagnostic item goes out only with the ledger's exact Max review; a local one never goes out."""
    items = [i for i in batch.get('items', []) if (i.get('effective_snapshot') or {}).get('diagnostic')]
    if not items:
        return True
    if any(i.get('route') != 'generated' for i in items):
        raise ValueError('local diagnostic items are rendered by `diagnostic render`, never sent to a generator')
    if state is None:
        raise ValueError('state required to send a diagnostic batch')
    ledger = read_json(Path(state) / 'prompt-reviews.json', [])
    if not isinstance(ledger, list):
        raise ValueError('invalid prompt-reviews.json')
    keys = ('request_sha256', 'prompt_sha256', 'reviewer', 'evidence', 'reviewed_at', 'item_id', 'visible_text')
    for item in items:
        review = item.get('request_review') or {}
        if (review.get('prompt_sha256') != digest(item['prompt']) or review.get('item_id') != item.get('id')
                or not any(all(e.get(k) == review.get(k) for k in keys) and e.get('batch_id') == batch.get('batch_id') for e in ledger)):
            raise ValueError(f"{item.get('id')}: no matching Max review of this exact prompt in the state ledger (run diagnostic review)")
    return True


# ---------------------------------------------------------------- CLI

def listing(presets):
    cat = catalogue()
    snap = Q.snapshot()
    return dict(niche=cat['niche'], subniches={k: dict(v, first_screen=Q.first_screen(v['funnels'][0])['text']) for k, v in cat['subniches'].items()},
                styles={k: v['label_ru'] for k, v in cat['styles'].items()}, constraints={k: v['label_ru'] for k, v in cat['constraints'].items()},
                languages=cat['languages'], placements=cat['placements'],
                quiz=dict(source=snap['source_url'], captured_at=snap['captured_at'], js_sha256=snap['js_sha256'], funnels=sorted(snap['funnels'])))


def cmd(a):
    from prompt_builder import load_presets
    try:
        presets = load_presets()
        if a.action == 'list':
            result = listing(presets)
        elif a.action == 'quiz':
            result = Q.funnel(a.funnel) if a.funnel else {k: v['questions'][0]['text'] for k, v in Q.snapshot()['funnels'].items()}
        elif a.action == 'quiz-import':
            result = Q.import_file(a.file, a.url, a.captured_at or now_iso())
            if a.save:
                write_json(Path(a.save), result['snapshot'])
            result = dict(diff=result['diff'], js_sha256=result['js_sha256'], note=result['note'], saved=a.save)
        elif a.action == 'interview':
            answers = read_json(Path(a.file)) if a.file else {}
            result = interview(presets, answers, a.state)
            if a.save and result.get('done'):
                write_json(Path(a.save), result['spec'])
            if a.prompt_only and result.get('done'):
                print(result['prompt'])
                return 0
        elif a.action == 'plan':
            spec = read_json(Path(a.file)) if a.file else {}
            if not isinstance(spec, dict):
                raise ValueError('plan file must be a JSON object')
            for key in ('route', 'model', 'plate'):
                if getattr(a, key, None):
                    spec[key] = getattr(a, key)
            result = plan(presets, spec, a.out, a.state)
        elif a.action == 'review':
            result = review_items(a.batch, a.state, a.reviewer, a.evidence)
        elif a.action in ('render', 'verdict', 'export', 'album'):
            import diagnostic_render as R
            if a.action == 'render':
                result = R.render_batch(a.batch)
            elif a.action == 'album':
                result = R.album(a.batch)
            elif a.action == 'verdict':
                result = R.verdict(a.batch, a.id, a.value, a.reviewer, a.reason, a.confirm_text)
            else:
                result = dict(export=str(R.export(a.batch, a.state)))
        else:
            raise ValueError('unknown action')
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(str(exc), file=sys.stderr)
        return 3


def register(sp, common):
    p = sp.add_parser('diagnostic', help='lesson 7: diagnostic / calculator preview statics grounded in the live quiz; copy only from the bank and the quiz')
    sub = p.add_subparsers(dest='action', required=True)
    helps = {'list': 'catalogue: niche, sub-niches with their quiz first screen, styles, constraints, languages, placements, quiz snapshot',
             'quiz': 'the quiz snapshot: first screens, or one funnel with all questions, options and buttons',
             'quiz-import': 'parse a saved public quiz bundle offline and diff it against presets/quiz_snapshot.json (never overwrites it)',
             'interview': 'the nine-question lesson interview: one question per call, five new adapted options, final single prompt',
             'plan': 'one diagnostic preview (local exact-text render by default, or one generated prompt for Max review)',
             'review': 'Max reads the exact prompt of a generated diagnostic batch (required before gen; recorded in the state ledger)',
             'render': 'local route: draw the preview with exact text (Chromium, 0 credits), then technical, layout and exact OCR checks',
             'album': 'rendered PNGs with their QA and one local HTML page, for showing in chat',
             'verdict': 'human verdict on a rendered local preview, bound to the PNG SHA-256',
             'export': 'copy human-approved, fully passing local previews to export-stills/'}
    for action, text in helps.items():
        s = sub.add_parser(action, help=text)
        common(s)
        s.set_defaults(fn=cmd)
        if action == 'quiz':
            s.add_argument('--funnel', help='quiz funnel key, e.g. spam-a')
        if action == 'quiz-import':
            s.add_argument('--file', required=True, help='saved public quiz bundle (JS) — the factory never downloads it')
            s.add_argument('--url', required=True, help='where the human saved it from')
            s.add_argument('--captured-at', help='ISO time of the capture (default now)')
            s.add_argument('--save', help='write the parsed candidate snapshot here for review (not into presets)')
        if action == 'interview':
            s.add_argument('--file', help='answers JSON: niche, subniche, audience, problem, parameters, cta, style, constraints, language, placement, _offered')
            s.add_argument('--save', help='write the final plan spec JSON here when the interview is complete')
            s.add_argument('--prompt-only', action='store_true', help='when complete, print only the final English prompt')
        if action == 'plan':
            s.add_argument('--file', required=True, help='plan spec JSON (from the interview)')
            s.add_argument('--route', help='local (default) or generated')
            s.add_argument('--model', help='generated route: chatgpt (default, 0 credits), nano_banana_2 / nano_banana_pro or gpt_image_2 (credits, consent at gen)')
            s.add_argument('--plate', help='photo/printed-sheet styles: art_id of an approved text-free plate')
        if action in ('review', 'render', 'verdict', 'export', 'album'):
            s.add_argument('--batch', required=True, help='diagnostic_preview batch directory')
        if action == 'review':
            s.add_argument('--reviewer', required=True, help='Max (or another human), never an agent')
            s.add_argument('--evidence', required=True, help='the words of the human who read the exact prompt (at least 12 characters)')
        if action == 'verdict':
            s.add_argument('--id', required=True, help='item ID')
            s.add_argument('--value', required=True, choices=('approve', 'reject', 'rework'), help='human verdict')
            s.add_argument('--reviewer', required=True, help='human reviewer, never an agent')
            s.add_argument('--reason', default='', help='why')
            s.add_argument('--confirm-text', action='store_true',
                           help='the human read every visible string on this PNG and it matches the item copy (needed when OCR is UNVERIFIED)')
