# -*- coding: utf-8 -*-
"""Связка смысла и критик: проверка формы карточки, английский запрос модели-критика,
разбор жёсткого вердикта и решение кодом. Модель предлагает, решает код: статусы pass,
weak, fail и form считаются здесь, а не моделью. Только stdlib; тяжёлые импорты — внутри
функций команд, чтобы тесты и остальной код не тянули сетевые модули.
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PRESET = ROOT / 'presets' / 'meaning_chain.json'
LANGUAGE_PRESET = ROOT / 'presets' / 'product_language.json'
CRITIC_MODEL = 'anthropic/claude-sonnet-5.5'
MIN_FIELD = 15


def load(path=PRESET):
    """Читает пресет связки смысла и проверяет схему."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    if data.get('schema') != 'persprotect.meaning-chain/v1':
        raise ValueError('meaning_chain_tool: неизвестная схема')
    return data


def _language(path=LANGUAGE_PRESET):
    """Выражения продукта дословно: для product_link берутся только функции сайта и Notion."""
    return json.loads(Path(path).read_text(encoding='utf-8'))


def check_form(card, language):
    """Список замечаний формы: поля fields заполнены, не короче 15 символов, не равны друг
    другу; product_link дословно есть в functions (без учёта регистра); headline и cta
    заполнены; together не совпадает с headline. Пустой список — форма в порядке."""
    remarks = []
    if not isinstance(card, dict):
        return ['карточка не объект']
    spec = load()
    fields = spec['fields']
    chain = card.get('chain') if isinstance(card.get('chain'), dict) else {}
    if not isinstance(chain, dict):
        remarks.append('chain: не объект')
        chain = {}
    for name in fields:
        value = chain.get(name)
        if not isinstance(value, str) or not value.strip():
            remarks.append(f'chain.{name}: не заполнено')
        elif len(value.strip()) < MIN_FIELD:
            remarks.append(f'chain.{name}: короче {MIN_FIELD} символов')
    # все заполненные поля не должны совпадать друг с другом
    seen = {}
    for name in fields:
        value = chain.get(name)
        if isinstance(value, str) and value.strip():
            key = value.strip().lower()
            if key in seen:
                remarks.append(f'chain.{name} совпадает с chain.{seen[key]}')
            else:
                seen[key] = name
    funcs = [str(x) for x in (language.get('functions') or {}).get('site', [])] + \
            [str(x) for x in (language.get('functions') or {}).get('notion', [])]
    allowed = {f.lower() for f in funcs}
    link = chain.get('product_link')
    if not (isinstance(link, str) and link.strip() and link.strip().lower() in allowed):
        remarks.append('chain.product_link: нет в functions сайта или Notion')
    lines = card.get('lines') if isinstance(card.get('lines'), dict) else {}
    if not (isinstance(lines, dict) and str(lines.get('headline') or '').strip()):
        remarks.append('lines.headline: не заполнено')
    if not (isinstance(lines, dict) and str(lines.get('cta') or '').strip()):
        remarks.append('lines.cta: не заполнено')
    headline = str((lines.get('headline') if isinstance(lines, dict) else None) or '').strip().lower()
    if isinstance(chain.get('together'), str) and headline and \
            chain['together'].strip().lower() == headline:
        remarks.append('chain.together совпадает с lines.headline')
    return remarks


def critic_prompt(card, spec):
    """Английский запрос критику: оценивает рекламу глазами обычного зрителя.
    Оценки: 2 (работает), 1 (есть слабое место), 0 (сломано), na (неприменимо).
    Цитата обязательна при любой оценке."""
    lines = card.get('lines') if isinstance(card.get('lines'), dict) else {}
    chain = card.get('chain') if isinstance(card.get('chain'), dict) else {}
    fields = '\n'.join(f'- {name}: {chain.get(name, "")}' for name in spec['fields'])
    tests = '\n'.join(f'- {name} (hard={t.get("hard")}): {t.get("ask", "")}'
                      for name, t in spec['tests'].items())
    blind = card.get('blind', False)
    if blind:
        return f"""You are a creative director reviewing an ad. You only see the picture; you have no knowledge of the product beyond this description: PersProtect is a subscription service that removes personal data from broker sites and monitors for leaks.

Here is the picture of the ad. It may contain text, an image, or both. Look at it as an ordinary viewer for three seconds. Your task: first describe what you see, then evaluate each test.

AD PICTURE:
IMAGE: {card.get('image') or 'no picture attached'}

TESTS:
{tests}

For EACH test answer with exactly three fields:
- "grade": 2, 1, 0, or "na";
- "evidence": a verbatim quote of any visible ad text (in quotation marks) or a concrete description of a specific part of the picture;
- "why": one short phrase in Russian explaining the grade.

Grading rules:
- 2: works for an ordinary viewer, the intent is clear.
- 1: works partially, has a weak spot but does not break understanding.
- 0: broken — an ordinary viewer will not understand or will misunderstand.
- na: the test is not applicable (e.g. "picture_alone" for a text-only ad where no image was intended).

Important: real ads with real purchases are rarely perfect. Judge through the eyes of an ordinary viewer in three seconds, not against an ideal. Only grade 0 for a real breakdown. A logo, brand name, label, or small caption is NOT grounds for 0. A quote from the picture is required for every non-na grade.

Also answer:
- "strongest_attack" in Russian: the single main reason this ad will not work for its audience;
- "fix" in Russian: one concrete change (text or picture) and what exactly it is.

Answer with JSON only, no other text:
{{"tests":{{"<test name>":{{"grade":2|1|0|"na","evidence":"...","why":"..."}}}},"strongest_attack":"...","fix":"..."}}
"""
    return f"""You are a strict creative director who does not trust this ad and actively looks for reasons it will fail.

Here is the ad text, the meaning chain that was written before the text and the picture, and a set of tests.
The chain is the intent; the question of every test is whether the final ad actually carries that intent.

AD TEXT:
HEADLINE: {lines.get('headline', '')}
SUB: {lines.get('sub', '')}
CTA: {lines.get('cta', '')}
IMAGE: {card.get('image') or 'no picture attached'}

MEANING CHAIN (written before the ad):
{fields}

TESTS:
{tests}

For EACH test answer with exactly three fields:
- "grade": 2, 1, 0, or "na";
- "evidence": a verbatim quote of the ad text (in quotation marks) or a concrete description of a specific part of the picture;
- "why": one short phrase in Russian explaining the grade.

Grading rules:
- 2: works for an ordinary viewer, the intent is clear.
- 1: works partially, has a weak spot but does not break understanding.
- 0: broken — an ordinary viewer will not understand or will misunderstand.
- na: the test is not applicable (e.g. "picture_alone" for a text-only ad where no image was intended).

Important: real ads with real purchases are rarely perfect. Judge through the eyes of an ordinary viewer in three seconds, not against an ideal. Only grade 0 for a real breakdown. A logo, brand name, label, or small caption is NOT grounds for 0. A quote from the ad text or a concrete description of the picture is required for every non-na grade.

Also answer:
- "strongest_attack" in Russian: the single main reason this ad will not work for its audience;
- "fix" in Russian: one concrete change (text or picture) and what exactly it is.

Answer with JSON only, no other text:
{{"tests":{{"<test name>":{{"grade":2|1|0|"na","evidence":"...","why":"..."}}}},"strongest_attack":"...","fix":"..."}}
"""


def parse_verdict(data, spec):
    """Проверяет ответ критика: grade только 0, 1, 2, 'na'; нет цитаты при grade не na →
    grade снижается на 1, но не ниже 0. Отсутствие теста — ValueError.
    Старое поле verdict не поддерживается."""
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except ValueError as exc:
            raise ValueError('критик вернул не JSON: ' + str(exc)[:200])
    if not isinstance(data, dict) or not isinstance(data.get('tests'), dict):
        raise ValueError('в ответе критика нет tests')
    got = data['tests']
    out = {}
    for name in spec['tests']:
        if name not in got:
            raise ValueError('нет теста ' + name)
        t = got[name]
        if not isinstance(t, dict):
            raise ValueError('тест ' + name + ' — не объект')
        grade = t.get('grade')
        evidence = str(t.get('evidence') or '').strip()
        why = str(t.get('why') or '').strip()
        # coerce {'verdict':…} from old-model responses — treat as error
        if 'verdict' in t and 'grade' not in t:
            raise ValueError('тест ' + name + ' содержит verdict вместо grade')
        # validate grade
        if grade == 'na':
            pass  # na is valid
        elif grade in (0, 1, 2):
            pass  # valid numeric
        elif isinstance(grade, str) and grade in ('0', '1', '2'):
            grade = int(grade)
        else:
            grade = 0  # unknown → 0
        # no evidence for non-na → demote by 1
        if grade != 'na' and not evidence:
            if isinstance(grade, int) and grade > 0:
                grade -= 1
        out[name] = dict(grade=grade, evidence=evidence, why=why)
    result = dict(tests=out)
    for key in ('strongest_attack', 'fix'):
        result[key] = data.get(key) if isinstance(data.get(key), str) else ''
    return result


def decide(verdict, spec):
    """Итог считает код: points = сумма grade без na, max_points = 2 × применимые,
    score = points/max_points×10, округление 0.1.
    broken — имена жёстких тестов с grade 0.
    status: fail, если в broken есть together, promise или next_step, либо broken содержит
    2 и больше имён; иначе pass при score ≥ 7; иначе weak.
    Поля passed, total, hard_failed удалены."""
    names = list(spec['tests'])
    got = verdict.get('tests') if isinstance(verdict, dict) else {}
    hard_names = {n for n, t in spec['tests'].items() if t.get('hard')}
    points = 0
    max_points = 0
    broken = []
    for name in names:
        t = got.get(name)
        if not isinstance(t, dict):
            continue
        grade = t.get('grade')
        if grade == 'na':
            continue  # not applicable, skip
        if isinstance(grade, str) and grade in ('0', '1', '2'):
            grade = int(grade)
        if not isinstance(grade, (int, float)) or grade not in (0, 1, 2):
            continue
        points += grade
        max_points += 2
        if grade == 0 and name in hard_names:
            broken.append(name)
    score = round(points / max_points * 10, 1) if max_points else 0.0
    broken_set = set(broken)
    if 'together' in broken_set or 'promise' in broken_set or 'next_step' in broken_set:
        status = 'fail'
    elif len(broken_set) >= 2:
        status = 'fail'
    elif score >= 7:
        status = 'pass'
    else:
        status = 'weak'
    return dict(score=score, status=status, broken=broken)


def critique(card, *, spec, vision, write):
    """Одна карточка: форма, запрос критику, разбор вердикта. Если форма не в порядке,
    модель не вызывается, status='form'. При ValueError — один повтор с припиской.
    Для карточек с ключом blind=True проверка формы пропускается."""
    if not isinstance(card, dict):
        return dict(id=None, form=['карточка не объект'], verdict=None,
                    decision=dict(status='form', score=0.0, broken=[]))
    blind = card.get('blind', False)
    if not blind:
        remarks = check_form(card, _language())
    else:
        remarks = []
    card_id = card.get('id')
    if remarks:
        return dict(id=card_id, form=remarks, verdict=None,
                    decision=dict(status='form', score=0.0, broken=[]))
    prompt = critic_prompt(card, spec)
    image = card.get('image')
    raw = None
    last = None
    for _ in range(2):
        try:
            answer = vision(prompt, image) if image else write(prompt)
            raw = parse_verdict(answer, spec)
            break
        except ValueError as exc:
            last = exc
            prompt = prompt + ('\n\nYour previous answer was rejected. Answer again with JSON only, '
                               'every test present, "grade" exactly 2, 1, 0, or "na", and a non-empty '
                               '"evidence" for every non-na grade.')
    if raw is None:
        raise RuntimeError('критик не ответил валидным JSON: %s' % (last,))
    return dict(id=card_id, form=remarks, verdict=raw, decision=decide(raw, spec))


def _critique_one(kw, card):
    try:
        return critique(card, **kw)
    except Exception as exc:  # noqa: BLE001 - одна карточка не роняет остальные
        return dict(id=card.get('id') if isinstance(card, dict) else None, error=str(exc))


def critique_all(cards, **kw):
    """Пул на 4 потока; ошибка одной карточки даёт {id, error} и не роняет остальные."""
    with ThreadPoolExecutor(4) as ex:
        return list(ex.map(lambda c: _critique_one(kw, c), cards))


def _cell(value):
    return str(value or '').replace('|', '\\|').replace('\n', ' ')


def report_md(results):
    """Русский отчёт: сводка pass/weak/fail/form/error сверху, таблица под ней."""
    counts = {'pass': 0, 'weak': 0, 'fail': 0, 'form': 0, 'error': 0}
    for r in results:
        if 'error' in r:
            counts['error'] += 1
        else:
            st = (r.get('decision') or {}).get('status')
            counts[st] = counts.get(st, 0) + 1
    summary = ('Сводка: pass %d, weak %d, fail %d, form %d, error %d.'
               % (counts['pass'], counts['weak'], counts['fail'], counts['form'], counts['error']))
    lines = ['# Критик связки смысла', '', summary, '',
             '| id | статус | балл | сломанные тесты | главная атака | правка |',
             '|---|---|---|---|---|---|']
    for r in results:
        if 'error' in r:
            lines.append('| %s | error | — | — | — | %s |'
                         % (_cell(r.get('id')), _cell(r.get('error'))))
            continue
        decision = r.get('decision') or {}
        verdict = r.get('verdict') or {}
        lines.append('| %s | %s | %s | %s | %s | %s |' % (
            _cell(r.get('id')), _cell(decision.get('status')),
            _cell(decision.get('score')), _cell(', '.join(decision.get('broken') or [])),
            _cell(verdict.get('strongest_attack')), _cell(verdict.get('fix'))))
    return '\n'.join(lines)


def blind_card(id_, image, direction=''):
    """Создаёт карточку для слепого режима: без chain и lines.
    Ключ blind: true заставляет critique пропускать check_form."""
    card = {'id': id_, 'image': image, 'blind': True}
    if direction:
        card['direction'] = direction
    return card


# ---------------- команды ----------------

def cmd_chain_check(a):
    """Только форма, без денег: код 1 при любых замечаниях."""
    data = json.loads(Path(a.file).read_text(encoding='utf-8'))
    cards = data if isinstance(data, list) else [data]
    language = _language()
    bad = 0
    for card in cards:
        remarks = check_form(card, language)
        if not remarks:
            continue
        bad += 1
        print('id: ' + str(card.get('id') if isinstance(card, dict) else '?'))
        for r in remarks:
            print('  - ' + r)
    print(f'Проверено {len(cards)}, замечаний у {bad}.')
    return 1 if bad else 0


def cmd_critic(a):
    """Настоящие vision и write через reference_vision; тяжёлые импорты — здесь."""
    import reference_vision
    import copy_meaning
    spec = load()
    language = _language()
    data = json.loads(Path(a.file).read_text(encoding='utf-8'))
    cards = data if isinstance(data, list) else [data]
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    state = Path(a.state)
    state.mkdir(parents=True, exist_ok=True)
    key = reference_vision.load_key()
    results = []
    for card in cards:
        card_id = card.get('id')

        def vision(prompt, path, _cid=card_id):
            res = reference_vision.run(prompt, [str(path)], state=state, model=a.model,
                                       kind='critic', ref_id=_cid, max_cost=a.max_cost)
            return res['json']

        def write(prompt, _cid=card_id):
            try:
                # пустой список картинок: проверяем, что путь без картинок допустим
                res = reference_vision.run(prompt, [], state=state, model=a.model,
                                           kind='critic', ref_id=_cid, max_cost=a.max_cost)
                return res['json']
            except reference_vision.VisionError:
                # запасной путь как в copy_meaning._call, с моделью MODEL
                if not key:
                    raise
                data_out, _cost = copy_meaning._call(prompt, key, model=a.model)
                return data_out

        try:
            results.append(critique(card, spec=spec, vision=vision, write=write))
        except Exception as exc:  # noqa: BLE001 - одна карточка не роняет всю команду
            results.append(dict(id=card_id, error=str(exc)))
    (out / 'critic.json').write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding='utf-8')
    (out / 'critic.md').write_text(report_md(results), encoding='utf-8')
    print(report_md(results))
    if any('error' in r for r in results):
        print('Файлы: ' + str(out / 'critic.json') + ', ' + str(out / 'critic.md'), file=sys.stderr)
        return 1
    print('Файлы: ' + str(out / 'critic.json') + ', ' + str(out / 'critic.md'))
    return 0


def cmd_critic_blind(a):
    """Слепой критик: карточки без связки, только картинка.
    FILE — JSON-список {id, image, group?, purchases?, spend?}.
    Поля group, purchases, spend переносятся в результат, не попадают в промпт.
    Пишет critic.json, critic.md, печатает средний score по каждой group."""
    import reference_vision
    import copy_meaning
    spec = load()
    data = json.loads(Path(a.file).read_text(encoding='utf-8'))
    cards_input = data if isinstance(data, list) else [data]
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    state = Path(a.state)
    state.mkdir(parents=True, exist_ok=True)
    key = reference_vision.load_key()
    results = []
    for item in cards_input:
        card = blind_card(item.get('id'), item.get('image'), item.get('direction', ''))
        # store passthrough fields in extra, they don't go into prompt
        passthrough = {k: item[k] for k in ('group', 'purchases', 'spend') if k in item}

        def vision(prompt, path, _cid=item.get('id')):
            res = reference_vision.run(prompt, [str(path)], state=state, model=a.model,
                                       kind='critic', ref_id=_cid, max_cost=a.max_cost)
            return res['json']

        def write(prompt, _cid=item.get('id')):
            try:
                res = reference_vision.run(prompt, [], state=state, model=a.model,
                                           kind='critic', ref_id=_cid, max_cost=a.max_cost)
                return res['json']
            except reference_vision.VisionError:
                if not key:
                    raise
                data_out, _cost = copy_meaning._call(prompt, key, model=a.model)
                return data_out

        try:
            result = critique(card, spec=spec, vision=vision, write=write)
        except Exception as exc:  # noqa: BLE001
            result = dict(id=item.get('id'), error=str(exc))
        result.update(passthrough)
        results.append(result)
    (out / 'critic.json').write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding='utf-8')
    (out / 'critic.md').write_text(report_md(results), encoding='utf-8')
    print(report_md(results))
    # average score per group
    by_group = {}
    for r in results:
        group = r.get('group', '__none__')
        score = (r.get('decision') or {}).get('score')
        if isinstance(score, (int, float)):
            by_group.setdefault(group, []).append(score)
    if by_group:
        print('\nСредний score по группам:')
        for group, scores in sorted(by_group.items(), key=lambda x: x[0] if x[0] != '__none__' else ''):
            avg = sum(scores) / len(scores)
            label = group if group != '__none__' else '(без группы)'
            print(f'  {label}: {avg:.1f} ({len(scores)} карточек)')
    print('Файлы: ' + str(out / 'critic.json') + ', ' + str(out / 'critic.md'))
    return 1 if any('error' in r for r in results) else 0


def register(actions):
    """Команды factory: chain-check (форма, без денег), critic (модель-критик),
    critic-blind (слепой критик без связки)."""
    p = actions.add_parser('chain-check', help='проверить только форму связки смысла: поля fields, product_link, headline, cta; денег не тратит')
    p.add_argument('file', help='JSON карточки или списка карточек')
    p.set_defaults(fn=cmd_chain_check)

    q = actions.add_parser('critic', help='критик связки смысла: форма, модель-критик, решение кодом; пишет critic.json и critic.md')
    q.add_argument('file', help='JSON одной карточки или списка карточек')
    q.add_argument('--out', required=True, help='куда писать critic.json и critic.md')
    q.add_argument('--model', default=CRITIC_MODEL, help='модель критика (по умолчанию ' + CRITIC_MODEL + ')')
    q.add_argument('--max-cost', type=float, default=0.5, help='потолок трат на один запрос')
    q.add_argument('--state', default=str(ROOT / 'state'), help='папка состояния (журнал трат)')
    q.set_defaults(fn=cmd_critic)

    r = actions.add_parser('critic-blind', help='слепой критик без связки: карточки {id, image, group?, purchases?, spend?}; пишет critic.json и critic.md')
    r.add_argument('file', help='JSON-список карточек {id, image, group?, purchases?, spend?}')
    r.add_argument('--out', required=True, help='куда писать critic.json и critic.md')
    r.add_argument('--model', default=CRITIC_MODEL, help='модель критика (по умолчанию ' + CRITIC_MODEL + ')')
    r.add_argument('--max-cost', type=float, default=1.0, help='потолок трат на один запрос')
    r.add_argument('--state', default=str(ROOT / 'state'), help='папка состояния (журнал трат)')
    r.set_defaults(fn=cmd_critic_blind)