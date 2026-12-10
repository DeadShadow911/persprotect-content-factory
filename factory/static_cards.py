# -*- coding: utf-8 -*-
"""Управляемый процесс копирования статики: карточки по этапам, каждая в своём файле,
атомарная запись, история действий, ворота на переходах с одобрением Max.

Этапы (порядок строгий):
  1. ref        — выбран образец
  2. idea       — одна мысль креатива
  3. base       — основа без текста (пропускается если no_photo)
  4. render     — собранная картинка
  5. critic     — результат критика
  6. approved   — одобрено Max
  7. variations — разрешено размножать

Использование::

    from static_cards import new_card, load, save, set_fields, advance, back, board, report_md

    card = new_card(root, 'my_card', ref_image='img.jpg', ref_note='пример с цифрой')
    card = set_fields(root, 'my_card', 'idea', {
        'direction': 'SP',
        'pattern': 'specific_number',
        'idea': 'Показать конкретную цифру утечек',
        'chain': {...},
    }, by='agent')
    card = advance(root, 'my_card', by='max', evidence='Max одобрил идею')

Каждое действие пишется в history карточки.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRESETS = HERE / 'presets'

# ──────────────────────────────────────────────────────────────
#  Этапы (порядок важен)
# ──────────────────────────────────────────────────────────────
STAGES = ('ref', 'idea', 'base', 'render', 'critic', 'approved', 'variations')

# Допустимые направления
DIRECTIONS = ('SP', 'SC', 'LK', 'DB', 'FS', 'ID')

# Поля, допустимые для каждого этапа (для set_fields)
STAGE_FIELDS = {
    'ref':        frozenset({'ref_image', 'ref_url', 'ref_score', 'ref_note'}),
    'idea':       frozenset({'direction', 'pattern', 'pattern_why', 'idea', 'chain'}),
    'base':       frozenset({'base_prompt', 'base_image'}),
    'render':     frozenset({'image', 'lines'}),
    'critic':     frozenset({'critic'}),
    'approved':   frozenset({'approved_by', 'evidence'}),
    'variations': frozenset(),
}

# Поля связки смысла (meaning_chain.json fields)
CHAIN_FIELDS = (
    'person', 'tension', 'belief_now', 'belief_after',
    'picture_job', 'text_job', 'together', 'product_link',
    'next_step', 'objection',
)

# Ворота: какие переходы требуют by='max' и evidence >= 15 символов
# Этапы, выйти с которых можно только со словом Max. Проверка по этапу, а не по паре этапов:
# карточка без фото идёт с идеи сразу на сборку и не должна обходить одобрение.
GATE_FROM = frozenset({'idea', 'critic', 'approved'})


def _mark_stale(card: dict, tgt_idx: int) -> None:
    """Данные этапов позже tgt_idx остаются в файле, но считаются устаревшими."""
    stale = set(card.get('stale_fields') or [])
    for stage in STAGES[tgt_idx + 1:]:
        for key in STAGE_FIELDS.get(stage, frozenset()):
            if card.get(key) not in (None, '', {}, []):
                stale.add(key)
    card['stale_fields'] = sorted(stale)


# ──────────────────────────────────────────────────────────────
#  Внутренние утилиты
# ──────────────────────────────────────────────────────────────

def _now_iso() -> str:
    """Текущее время в ISO формате (MSK, без микросекунд)."""
    import datetime as dt
    tz = dt.timezone(dt.timedelta(hours=3))
    return dt.datetime.now(tz).replace(microsecond=0).isoformat()


def _atomic_write(path: Path, data) -> None:
    """Атомарная запись JSON: временный файл -> замена, чтобы крах не оставил половину."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f'{path.name}.{os.getpid()}.tmp')
    try:
        with open(tmp, 'w', encoding='utf-8', newline='\n') as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def _card_dir(root: Path) -> Path:
    return Path(root) / 'state' / 'static_cards'


def _card_path(root: Path, id: str) -> Path:
    return _card_dir(root) / f'{id}.json'


def _load_proven_voice() -> list:
    """Возвращает список паттернов из proven_voice.json."""
    path = PRESETS / 'proven_voice.json'
    data = json.loads(path.read_text(encoding='utf-8'))
    return data.get('patterns', [])


def _valid_pattern_ids() -> set:
    """Множество допустимых id паттернов."""
    return {p['id'] for p in _load_proven_voice()}


ID_RE = re.compile(r'^[a-zA-Z0-9_-]+$')


# ──────────────────────────────────────────────────────────────
#  Основные функции
# ──────────────────────────────────────────────────────────────

def new_card(root: Path, id: str, *,
             ref_image: str = '', ref_url: str = '',
             ref_note: str = '', ref_score=None,
             no_photo: bool = False) -> dict:
    """Создать новую карточку на этапе ``ref``.

    ``id`` — только буквы, цифры, ``_``, ``-``.
    Если карточка с таким ``id`` уже существует — ``ValueError``.
    """
    if not ID_RE.fullmatch(id):
        raise ValueError(f'недопустимый id: {id!r}')
    path = _card_path(root, id)
    if path.exists():
        raise ValueError(f'карточка с id {id!r} уже существует')
    card = {
        'id': id,
        'stage': 'ref',
        'no_photo': bool(no_photo),
        'history': [],
        'ref_image': ref_image,
        'ref_url': ref_url,
        'ref_note': ref_note,
        'ref_score': ref_score,
    }
    card['history'].append({
        'at': _now_iso(),
        'stage': 'ref',
        'action': 'created',
        'by': 'system',
        'note': 'карточка создана',
    })
    _atomic_write(path, card)
    return card


def load(root: Path, id: str) -> dict:
    """Загрузить карточку из файла. Если нет — ``ValueError``."""
    path = _card_path(root, id)
    if not path.exists():
        raise ValueError(f'карточка {id!r} не найдена')
    return json.loads(path.read_text(encoding='utf-8'))


def save(root: Path, card: dict) -> None:
    """Сохранить карточку (атомарно) в её файл."""
    path = _card_path(root, card['id'])
    _atomic_write(path, card)


def list_cards(root: Path) -> list[dict]:
    """Вернуть список всех карточек (загруженных)."""
    d = _card_dir(root)
    if not d.exists():
        return []
    out = []
    for f in sorted(d.glob('*.json')):
        try:
            out.append(json.loads(f.read_text(encoding='utf-8')))
        except (json.JSONDecodeError, OSError):
            continue
    return out


def _stage_index(stage: str) -> int:
    """Индекс этапа в STAGES. Неизвестный этап — ValueError."""
    try:
        return STAGES.index(stage)
    except ValueError:
        raise ValueError(f'неизвестный этап: {stage!r}')


def set_fields(root: Path, id: str, stage: str, fields: dict, by: str) -> dict:
    """Заполнить поля этапа ``stage``.

    ``fields`` — словарь поле -> значение.
    Неизвестное для этого этапа поле — ``ValueError``.
    Менять поля можно только для текущего или более раннего этапа.
    Правка более раннего этапа откатывает карточку на этот этап с записью в историю;
    этапы позже получают ``stale: true``, но их данные остаются в файле.
    """
    card = load(root, id)
    known = STAGE_FIELDS.get(stage, frozenset())
    unknown = set(fields) - known
    if unknown:
        raise ValueError(f'неизвестные поля для этапа {stage!r}: {sorted(unknown)}')
    cur_idx = _stage_index(card['stage'])
    tgt_idx = _stage_index(stage)
    if tgt_idx > cur_idx:
        raise ValueError(
            f'нельзя заполнять поля этапа {stage!r}: текущий этап {card["stage"]!r}'
        )
    # Применяем поля: заново заполненное перестаёт быть устаревшим
    stale = set(card.get('stale_fields') or [])
    for k, v in fields.items():
        card[k] = v
        stale.discard(k)
    card['stale_fields'] = sorted(stale)
    # Если заполняем поля более раннего этапа — откатываем
    if tgt_idx < cur_idx:
        card['stage'] = stage
        _mark_stale(card, tgt_idx)
    card.setdefault('history', []).append({
        'at': _now_iso(),
        'stage': stage,
        'action': 'set_fields',
        'by': by,
        'note': f'установлены поля: {", ".join(sorted(fields))}',
    })
    save(root, card)
    return card


def missing(card: dict) -> list[str]:
    """Проверить, чего не хватает для прохода текущего этапа.

    Возвращает список описаний проблем (пустой — всё в порядке).
    """
    issues = []
    stage = card.get('stage', 'ref')
    no_photo = card.get('no_photo', False)

    if stage == 'ref':
        if not card.get('ref_image'):
            issues.append('ref_image: не указано изображение образца')
        # ref_url, ref_note, ref_score — необязательные

    elif stage == 'idea':
        direction = card.get('direction', '')
        if direction not in DIRECTIONS:
            issues.append(f'direction: должно быть одно из {DIRECTIONS}')
        # Проверка паттерна
        pattern = card.get('pattern', '')
        valid_ids = _valid_pattern_ids()
        if pattern and pattern != 'none':
            if pattern not in valid_ids:
                issues.append(f'pattern {pattern!r} не найден в presets/proven_voice.json')
        elif pattern == 'none':
            if not card.get('pattern_why'):
                issues.append('pattern_why: обязательно, если pattern=none')
        else:
            issues.append('pattern: укажите id из proven_voice.json или "none"')
        # idea — одна фраза
        if not card.get('idea'):
            issues.append('idea: не заполнено')
        # chain — все поля связки
        chain = card.get('chain')
        if not isinstance(chain, dict):
            issues.append('chain: не заполнено (ожидается словарь)')
        else:
            for fname in CHAIN_FIELDS:
                val = chain.get(fname, '')
                if not isinstance(val, str) or len(val.strip()) < 15:
                    issues.append(f'chain.{fname}: короче 15 символов или не заполнено')
            # Все поля разные
            vals = [chain.get(f, '') for f in CHAIN_FIELDS]
            vals = [v.strip().lower() if isinstance(v, str) else '' for v in vals]
            if len(set(vals)) < len(vals):
                duplicates = set()
                for i, v in enumerate(vals):
                    if vals.count(v) > 1:
                        duplicates.add(CHAIN_FIELDS[i])
                issues.append(f'chain: поля не должны повторяться: {sorted(duplicates)}')

    elif stage == 'base':
        if not no_photo:
            if not card.get('base_prompt'):
                issues.append('base_prompt: не заполнено')
            if not card.get('base_image'):
                issues.append('base_image: не заполнено')

    elif stage == 'render':
        if not card.get('image'):
            issues.append('image: не заполнено')
        lines = card.get('lines')
        if not isinstance(lines, dict):
            issues.append('lines: не заполнено (ожидается словарь)')
        else:
            for lf in ('headline', 'sub', 'cta'):
                if not lines.get(lf):
                    issues.append(f'lines.{lf}: не заполнено')

    elif stage == 'critic':
        critic = card.get('critic')
        if not isinstance(critic, dict):
            issues.append('critic: не заполнено')
        else:
            if 'score' not in critic:
                issues.append('critic.score: не заполнено')
            if 'status' not in critic:
                issues.append('critic.status: не заполнено')

    elif stage == 'approved':
        if not card.get('approved_by'):
            issues.append('approved_by: не заполнено')
        if not card.get('evidence'):
            issues.append('evidence: не заполнено')

    elif stage == 'variations':
        pass  # ничего не требуется

    # Устаревшее после возврата назад готовым не считается
    stale = set(card.get('stale_fields') or [])
    for key in sorted(STAGE_FIELDS.get(stage, frozenset()) & stale):
        issues.append(f'{key}: устарело после возврата назад, заполните заново')
    return issues


def advance(root: Path, id: str, by: str, evidence: str = '') -> dict:
    """Перевести карточку на следующий этап.

    Если ``missing`` не пуст — ``ValueError`` с описанием.
    Для переходов ``idea→base``, ``critic→approved``, ``approved→variations``
    требуется ``by='max'`` и ``evidence`` не короче 15 символов.
    Возвращает обновлённую карточку.
    """
    card = load(root, id)
    issues = missing(card)
    if issues:
        raise ValueError('не хватает данных: ' + '; '.join(issues))
    cur_idx = _stage_index(card['stage'])
    if cur_idx >= len(STAGES) - 1:
        raise ValueError(f'уже на последнем этапе ({STAGES[-1]})')
    # Определяем следующий этап
    next_stage = STAGES[cur_idx + 1]
    # no_photo пропускает base
    if card.get('no_photo') and next_stage == 'base':
        next_stage = STAGES[cur_idx + 2] if cur_idx + 2 < len(STAGES) else STAGES[-1]
    # Ворота
    if card['stage'] in GATE_FROM:
        if by != 'max':
            raise ValueError(
                f'переход {card["stage"]!r} → {next_stage!r} требует by="max"'
            )
        if not evidence or len(evidence.strip()) < 15:
            raise ValueError(
                f'переход {card["stage"]!r} → {next_stage!r} требует evidence '
                f'не короче 15 символов'
            )
    card['stage'] = next_stage
    card.setdefault('history', []).append({
        'at': _now_iso(),
        'stage': next_stage,
        'action': 'advance',
        'by': by,
        'note': f'переход на этап {next_stage!r}' + (f'; evidence: {evidence}' if evidence else ''),
    })
    # Если evidence — сохраняем его в карточке, если применимо
    if next_stage in ('approved', 'variations') and evidence:
        card['evidence'] = evidence
        if by:
            card['approved_by'] = by
        card['stale_fields'] = sorted(set(card.get('stale_fields') or []) - {'evidence', 'approved_by'})
    save(root, card)
    return card


def back(root: Path, id: str, stage: str, by: str, note: str) -> dict:
    """Вернуть карточку на более ранний этап ``stage``.

    ``note`` (причина) обязателен и не должен быть пустым.
    """
    if not note or not note.strip():
        raise ValueError('note обязателен для возврата на этап назад')
    card = load(root, id)
    cur_idx = _stage_index(card['stage'])
    tgt_idx = _stage_index(stage)
    if tgt_idx >= cur_idx:
        raise ValueError(
            f'нельзя вернуться на этап {stage!r}: текущий {card["stage"]!r}'
        )
    card['stage'] = stage
    _mark_stale(card, tgt_idx)
    card.setdefault('history', []).append({
        'at': _now_iso(),
        'stage': stage,
        'action': 'back',
        'by': by,
        'note': note,
    })
    save(root, card)
    return card


def board(root: Path) -> dict[str, list[dict]]:
    """Вернуть словарь: этап -> список карточек на этом этапе (без поля history)."""
    result = {s: [] for s in STAGES}
    for card in list_cards(root):
        s = card.get('stage', 'ref')
        if s in result:
            # Для краткости убираем историю из вывода
            display = {k: v for k, v in card.items() if k != 'history'}
            result[s].append(display)
    return result


# ──────────────────────────────────────────────────────────────
#  Отчёт
# ──────────────────────────────────────────────────────────────

# Названия этапов по-русски
STAGE_RU = {
    'ref': 'образец',
    'idea': 'идея',
    'base': 'основа',
    'render': 'сборка',
    'critic': 'критик',
    'approved': 'одобрено',
    'variations': 'размножение',
}
DIRECTION_RU = {
    'SP': 'спам-звонки',
    'SC': 'мошеннические звонки',
    'LK': 'утечки',
    'DB': 'брокеры данных',
    'FS': 'фейк-сайты',
    'ID': 'кража личности',
}


def report_md(root: Path) -> str:
    """Таблица в Markdown на русском: карточка, направление, этап, идея,
    балл критика, чего не хватает, что дальше.

    Этапы в таблице названы по-русски.
    """
    lines = [
        '| Карточка | Направление | Этап | Идея | Балл критика | Чего не хватает | Что дальше |',
        '|----------|-------------|------|------|--------------|-----------------|------------|',
    ]
    for card in list_cards(root):
        cid = card.get('id', '?')
        direction = card.get('direction', '')
        direction_ru = DIRECTION_RU.get(direction, direction or '—')
        stage = card.get('stage', 'ref')
        stage_ru = STAGE_RU.get(stage, stage)
        idea = card.get('idea', '') or '—'
        # Балл критика
        critic = card.get('critic')
        score = ''
        if isinstance(critic, dict):
            s = critic.get('score')
            if s is not None:
                score = str(s)
        if 'critic' in (card.get('stale_fields') or []):
            score = 'устарело'
        elif not score:
            score = '—'
        # Чего не хватает
        miss = missing(card)
        miss_str = '; '.join(miss) if miss else '—'
        # Что дальше
        cur_idx = _stage_index(stage)
        if cur_idx < len(STAGES) - 1:
            next_stage = STAGES[cur_idx + 1]
            if card.get('no_photo') and next_stage == 'base':
                next_stage = STAGES[cur_idx + 2] if cur_idx + 2 < len(STAGES) else STAGES[-1]
            next_ru = STAGE_RU.get(next_stage, next_stage)
        else:
            next_ru = '—'
        lines.append(
            f'| {cid} | {direction_ru} | {stage_ru} | {idea} | {score} | {miss_str} | {next_ru} |'
        )
    return '\n'.join(lines)


# ──────────────────────────────────────────────────────────────
#  CLI
# ──────────────────────────────────────────────────────────────

def _cmd_card_new(a):
    """Создать новую карточку."""
    root = Path(a.state) if a.state else HERE
    try:
        card = new_card(
            root, a.id,
            ref_image=a.ref_image,
            ref_url=a.ref_url or '',
            ref_note=a.ref_note or '',
            ref_score=a.ref_score,
            no_photo=a.no_photo,
        )
    except ValueError as e:
        print(f'Ошибка: {e}')
        return 3
    print(f'Карточка {a.id!r} создана на этапе «образец».')
    return 0


def _cmd_card_set(a):
    """Заполнить поля этапа."""
    root = Path(a.state) if a.state else HERE
    if a.file:
        import json as _json
        try:
            fields = _json.loads(Path(a.file).read_text(encoding='utf-8'))
        except Exception as e:
            print(f'Ошибка чтения файла {a.file}: {e}')
            return 3
    else:
        fields = {}
        # Можно было бы принимать inline, но для сложных структур проще файл
        print('Укажите поля через --file (JSON)')
        return 3
    try:
        card = set_fields(root, a.id, a.stage, fields, by=a.by)
    except ValueError as e:
        print(f'Ошибка: {e}')
        return 3
    print(f'Поля этапа {a.stage!r} карточки {a.id!r} установлены.')
    return 0


def _cmd_card_advance(a):
    """Перевести на следующий этап."""
    root = Path(a.state) if a.state else HERE
    try:
        card = advance(root, a.id, by=a.by, evidence=a.evidence or '')
    except ValueError as e:
        print(f'Ошибка: {e}')
        return 3
    print(f'Карточка {a.id!r} переведена на этап «{STAGE_RU.get(card["stage"], card["stage"])}».')
    return 0


def _cmd_card_back(a):
    """Вернуть на более ранний этап."""
    root = Path(a.state) if a.state else HERE
    try:
        card = back(root, a.id, a.stage, by=a.by, note=a.note)
    except ValueError as e:
        print(f'Ошибка: {e}')
        return 3
    print(f'Карточка {a.id!r} возвращена на этап «{STAGE_RU.get(card["stage"], card["stage"])}».')
    return 0


def _cmd_card_show(a):
    """Показать карточку."""
    root = Path(a.state) if a.state else HERE
    try:
        card = load(root, a.id)
    except ValueError as e:
        print(f'Ошибка: {e}')
        return 3
    import json as _json
    print(_json.dumps(card, ensure_ascii=False, indent=1))
    return 0


def _cmd_card_board(a):
    """Показать доску: карточки по этапам."""
    root = Path(a.state) if a.state else HERE
    b = board(root)
    print('=== Доска карточек ===')
    for s in STAGES:
        items = b.get(s, [])
        if items:
            names = ', '.join(c.get('id', '?') for c in items)
            print(f'{STAGE_RU.get(s, s)} ({len(items)}): {names}')
        else:
            print(f'{STAGE_RU.get(s, s)}: (нет)')
    return 0


def register(actions):
    """Зарегистрировать подкоманды ``card-*`` в parser'е действий.

    По условию задачи, если подкоманда ``card`` усложняет регистрацию,
    можно сделать плоско: ``card-new``, ``card-set`` и т.д.
    Выбран плоский вариант для простоты.
    """
    # new
    p = actions.add_parser('card-new', help='create a new static card at ref stage')
    p.add_argument('id', help='card id (letters, digits, underscore, hyphen)')
    p.add_argument('--ref-image', required=True, help='path or URL to the reference image')
    p.add_argument('--ref-url', default='', help='URL of the reference ad')
    p.add_argument('--ref-note', default='', help='one-phrase human note why this reference works')
    p.add_argument('--ref-score', type=float, default=None, help='optional reference score')
    p.add_argument('--no-photo', action='store_true', help='skip base stage (text-only creative)')
    p.add_argument('--state', default='', help='state root folder (default: ROOT/state)')
    p.set_defaults(fn=_cmd_card_new)

    # set
    p = actions.add_parser('card-set', help='set fields for a stage')
    p.add_argument('id', help='card id')
    p.add_argument('--stage', required=True, choices=STAGES, help='stage to set fields for')
    p.add_argument('--file', required=True, help='JSON file with fields')
    p.add_argument('--by', required=True, help='who sets the fields (agent or max)')
    p.add_argument('--state', default='', help='state root folder')
    p.set_defaults(fn=_cmd_card_set)

    # advance
    p = actions.add_parser('card-advance', help='advance card to the next stage')
    p.add_argument('id', help='card id')
    p.add_argument('--by', required=True, help='who approves (use "max" for gates)')
    p.add_argument('--evidence', default='', help='evidence for gate transitions')
    p.add_argument('--state', default='', help='state root folder')
    p.set_defaults(fn=_cmd_card_advance)

    # back
    p = actions.add_parser('card-back', help='return card to an earlier stage')
    p.add_argument('id', help='card id')
    p.add_argument('--stage', required=True, choices=STAGES, help='target stage to roll back to')
    p.add_argument('--note', required=True, help='reason for the rollback')
    p.add_argument('--by', required=True, help='who orders the rollback')
    p.add_argument('--state', default='', help='state root folder')
    p.set_defaults(fn=_cmd_card_back)

    # show
    p = actions.add_parser('card-show', help='show card details as JSON')
    p.add_argument('id', help='card id')
    p.add_argument('--state', default='', help='state root folder')
    p.set_defaults(fn=_cmd_card_show)

    # board
    p = actions.add_parser('card-board', help='show all cards grouped by stage')
    p.add_argument('--state', default='', help='state root folder')
    p.set_defaults(fn=_cmd_card_board)