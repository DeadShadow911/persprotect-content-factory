# -*- coding: utf-8 -*-
"""Смысл образца до отрисовки (команда `factory.py meaning`).

Здесь карточки разбора: завод сначала отвечает, почему у образца такой текст и
что у нас такое же, и только потом рисует. Данные — в четырёх пресетах:
meaning_cards.json (карточки), meaning_cases.json (примеры «это хорошо / это
плохо»), meaning_defects.json (словарь ошибок смысла), meaning_decisions.json
(решения Max). Черновик промпта собирается из presets/meaning_read.md.
Только stdlib, без сети.
"""
from __future__ import annotations

import hashlib
import json
import os
import difflib
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent

DIRECTIONS = ('SP', 'SC', 'LK', 'DB', 'FS', 'ID')
MAX_DIRECTIONS = 3

THINK_FIELDS = {
    'why_text': 'Почему у них такой текст?',
    'how_it_works': 'Как это работает в голове у человека?',
    'why_picture': 'Зачем такая картинка?',
    'offer': 'Что обещают и что человек получит?',
    'ours': 'Что у нас такое же? Есть ли настоящий аналог?',
}

DIR_FIELDS = {
    'why_fits': 'Почему это направление ложится?',
    'offer_because': 'Чего человек захочет сразу после этой мысли? Почему такая концовка?',
    'scene': 'Что на картинке и зачем?',
    'quiz': 'Куда ведёт клик?',
    'first_screen': 'Что человек увидит первым?',
}

GLUED = ('start with a free email check', 'we go after the lists', 'go to the source')

# Max 06.11.2026: креатив, картинка или видео, не уходит на генерацию без карточки смысла, которая ссылается на досье
# второй версии. Партии, созданные раньше этой даты, проверка не трогает.
DOSSIER_GATE_SINCE = '2026-11-06'
DOSSIER_NEED = (('A', 'угол A…'), ('P', 'персона P…'), ('PR', 'обещание PR…'))

VERDICTS = ('bad', 'good', 'better', 'ok')

REPAIR_RULES = ('harm_missing', 'story_wordy', 'they_unanchored', 'brand_unnamed', 'scene_mood', 'chain_jump', 'email_unnamed',
                'jargon', 'hook_missing', 'cta_missing', 'hook_too_long', 'sub_too_long', 'cta_too_long', 'free_outside_cta',
                'hook_type_missing', 'motivation_missing', 'unknown_line_key',
                'bridge_missing', 'result_missing', 'no_person', 'it_unanchored')

CARD_REPAIR_RULES = ('number_no_source', 'lint_number', 'dossier_claim_unlinked', 'dossier_unknown')

REPAIR_HINTS = {  # one line per rule, English; {hook_max} {sub_max} {cta_max} {types} {motivations} are filled from banner_rules
    'harm_missing': "The big text (hook + subtext) never says what went wrong. Put the harm from story.moment into the hook: money, an account someone got into, a scam, a scare, a missed real call. 'My email was in a leak' or 'I never asked for that reset' alone is not harm: say what it cost or threatened.",
    'story_wordy': "Too many words in the big text (hook + subtext + body). Aim for 12, never more than 18. Cut words, keep the moment with its harm, PersProtect and the result.",
    'they_unanchored': "The first line says they/them/their and the reader does not know who. Name who it is (a scammer, a stranger, my bank).",
    'brand_unnamed': "PersProtect is not named in the big text. The subtext starts with PersProtect and the one thing it did, true by the promise table.",
    'scene_mood': "The scene shows a calm, relaxed or smiling face over trouble. The face shows the feeling of the moment: worry, alarm, confusion.",
    'chain_jump': "The lines talk about calls or a phone number, the button talks about email or leaks, and nothing connects them. Say how the email or the leak is part of this story.",
    'email_unnamed': "The button leads to the leak check, which looks at an email, but the ad never says email. Put the word email into the PersProtect line of the story (for example '...showed which leaks had my email'). Do not explain the product.",
    'jargon': "A word a normal person does not use. Replace it with the plain word.",
    'hook_missing': "There is no hook. Write it: the moment with its harm.",
    'cta_missing': "There is no button. Write it, at most {cta_max} words.",
    'hook_too_long': "The hook is over the limit: at most {hook_max} words.",
    'sub_too_long': "The subtext is over the limit: at most {sub_max} words.",
    'cta_too_long': "The button is at most {cta_max} words.",
    'free_outside_cta': "The word free is allowed only on the button.",
    'hook_type_missing': "hook_type must be one of: {types}.",
    'motivation_missing': "motivation must be one of: {motivations}.",
    'unknown_line_key': "lines may only have the keys hook, subtext, cta and body.",
    'promise': "This line promises what the product does not do for this audience. Rewrite it so it is true.",
    'truth': "A claim about the product is not true or needs a hedge for this audience. Rewrite the claim so it is true.",
    'bridge_missing': "The pain in the hook is a phone number, a name or an address, but the PersProtect line only says email, so the reader sees a jump. The free check looks at an email and shows what each leak held: say the leaks with the email also had that data (for example '...which leaks had my email and my number').",
    'result_missing': "The story stops at PersProtect's step. Add what the person did or now knows, naming the thing: 'I changed my password in time', 'I hung up on the \"bank\"', 'I didn't click the link'. Never a vague 'I fixed it'.",
    'no_person': "The hook has no person. Tell it as someone's moment with I, my or my mum (for example 'A scam text used my full name').",
    'it_unanchored': "The subtext says 'it'. Name the thing instead: my password, my email, the text, my number.",
    'number_no_source': "A digit in the lines (a time, an amount, a count) needs a source. Write it in words without a digit ('in the middle of the night', 'hundreds of pounds') or drop it.",
    'lint_number': "A digit in the lines (a time, an amount, a count) needs a source. Write it in words without a digit ('in the middle of the night', 'hundreds of pounds') or drop it.",
    'dossier_claim_unlinked': "The lines make a claim that the dossier records under a promise id (named in the finding). Add that PR id to this direction's `dossier` list, or drop the claim.",
    'dossier_unknown': "The direction's `dossier` list has an id the dossier does not know. Keep only ids that exist (the PR ids are in the promise table above).",
}

# (ключ в data, имя файла в presets/)
_FILES = (
    ('cards', 'meaning_cards.json'),
    ('cases', 'meaning_cases.json'),
    ('defects', 'meaning_defects.json'),
    ('decisions', 'meaning_decisions.json'),
)
_DEFAULTS = {'cards': [], 'cases': [], 'defects': {}, 'decisions': []}

_ID_RE = re.compile(r'^[a-z0-9_]+$')
_DID_RE = re.compile(r'^D(\d+)$')

# слова-числа для шаблона «<число> in <число>» (пример: one in five)
_NUMBER_WORDS = frozenset((
    'zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine',
    'ten', 'eleven', 'twelve', 'thirteen', 'fourteen', 'fifteen', 'sixteen',
    'seventeen', 'eighteen', 'nineteen', 'twenty', 'thirty', 'forty', 'fifty',
    'sixty', 'seventy', 'eighty', 'ninety', 'hundred', 'thousand', 'million',
    'billion', 'half', 'percent',
))
_NUMBER_IN_RE = re.compile(r'(\d+|[a-z]+)\s+in\s+(\d+|[a-z]+)', re.I)
_IGNORED_KEYS = frozenset({'tag', 'badge', 'source', 'screen', 'search', 'rows',
                           'figures', 'marked'})


# ---------------------------------------------------------------- хранение

def _root(root=None):
    """Папка с presets/: root или папка рядом с этим файлом."""
    if root is None or str(root).strip() == '':
        return ROOT
    return Path(root)


def _read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return default


def _atomic_write(path, payload):
    """Атомарная запись JSON: временный файл рядом и os.replace."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, indent=1)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(text + '\n', encoding='utf-8', newline='\n')
    os.replace(tmp, path)


def load(root=None):
    """Читает четыре пресета смысла: cards (список), cases (список),
    defects (словарь), decisions (список)."""
    root = _root(root)
    out = {}
    for key, fname in _FILES:
        data = _read_json(root / 'presets' / fname)
        if data is None:
            out[key] = _DEFAULTS[key]
        else:
            out[key] = data.get(key, _DEFAULTS[key])
    return out


def save(data, root=None):
    """Пишет обратно только изменившиеся по содержимому файлы, сохраняя
    остальные ключи верхнего уровня файлов (schema, note и другие)."""
    root = _root(root)
    for key, fname in _FILES:
        path = root / 'presets' / fname
        old = _read_json(path)
        merged = dict(old or {})
        merged[key] = data.get(key, _DEFAULTS[key])
        if old == merged:
            continue
        _atomic_write(path, merged)


# ---------------------------------------------------------------- строки карточки

def lines_text(lines):
    """Все строковые значения словаря lines и элементы списков через пробел,
    кроме ключа source."""
    parts = []
    if not isinstance(lines, dict):
        return ''
    for key, value in lines.items():
        if key == 'source':
            continue
        if isinstance(value, str):
            if value:
                parts.append(value)
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, str) and item:
                    parts.append(item)
    return ' '.join(parts)


def _empty(value):
    """Пусто: None, строка из пробелов, пустой список/словарь."""
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, (list, dict, tuple, set)):
        return len(value) == 0
    return False


def _is_number_word(token):
    token = str(token).lower()
    return token.isdigit() or token in _NUMBER_WORDS


def _has_number(text):
    """Есть ли в тексте «число»: цифра, слово half/percent или шаблон
    <слово-число> in <слово-число>."""
    if re.search(r'\d', text):
        return True
    words = set(re.findall(r'[a-z]+', text.lower()))
    if 'half' in words or 'percent' in words:
        return True
    for left, right in _NUMBER_IN_RE.findall(text):
        if _is_number_word(left) and _is_number_word(right):
            return True
    return False


# ---------------------------------------------------------------- правила текста баннера (banner-copy)

def banner_rules(root=None):
    """Лимиты и списки навыка banner-copy: presets/banner_rules.json; в чужой папке без файла берутся живые."""
    rules = _read_json(_root(root) / 'presets' / 'banner_rules.json')
    if rules is None:
        rules = _read_json(ROOT / 'presets' / 'banner_rules.json') or {}
    return rules


ROLE_NAMES = ('hook', 'sub', 'cta', 'body', 'not_copy')


def effective_mode(card, entry):
    """Режим креатива: своё поле направления, иначе поле карточки. У одной карточки бывает и B, и A."""
    own = entry.get('mode') if isinstance(entry, dict) else None
    return own or (card.get('mode') if isinstance(card, dict) else None)


def hook_sameness(ref_hook, hook_lines):
    """Насколько наш хук совпадает с хуком образца, от 0 до 1: режим B обещает сохранить его, меняя только предмет."""
    norm = lambda t: re.findall(r"[a-z0-9']+", str(t).lower())  # noqa: E731
    return difflib.SequenceMatcher(None, norm(ref_hook), norm(' '.join(hook_lines or []))).ratio()


def _whole_word(text, words):
    """Есть ли слово из списка как целое: First call не содержит irs, Groups не содержит ups."""
    return any(re.search(r'(?<!\w)' + re.escape(str(w).strip()) + r'(?!\w)', str(text or ''), re.I) for w in words or [] if str(w).strip())


def word_count(text):
    """Слова так, как их читает человек: 1-800-MEDICARE и opt-out по одному, знаки препинания не считаются."""
    return sum(1 for token in str(text or '').split() if re.search(r'[0-9A-Za-zА-Яа-я]', token))


def copy_parts(lines, roles=None, rules=None):
    """Строки креатива по ролям навыка: {'hook': [...], 'sub': [...], 'cta': [...], 'body': [...]}.
    Роль поля берётся из карточки (copy_roles), затем из rules['roles']; неизвестное поле считается телом."""
    rules = rules or banner_rules()
    by_key = {}
    for role, keys in (rules.get('roles') or {}).items():
        for key in keys:
            by_key[key] = role
    by_key.update(roles or {})
    out = {'hook': [], 'sub': [], 'cta': [], 'body': []}
    for key, value in (lines or {}).items():
        role = by_key.get(key, 'body')
        if role == 'not_copy' or not isinstance(value, str) or not value.strip():
            continue
        out.setdefault(role, []).append(value.strip())
    return out


def banner_counts(parts):
    """Число слов по ролям. Кнопок бывает две: у cta длина самой длинной, в итог идут обе."""
    hook = sum(word_count(x) for x in parts['hook'])
    sub = sum(word_count(x) for x in parts['sub'])
    cta = max((word_count(x) for x in parts['cta']), default=0)
    total = hook + sub + sum(word_count(x) for x in parts['cta']) + sum(word_count(x) for x in parts['body'])
    return {'hook': hook, 'sub': sub, 'cta': cta, 'total': total}


# calm и peaceful в промптах основ значат «ровное место под текст», а не лицо (07.11: 5 ложных из 7) — не считаются
MOOD_RE = re.compile(r"\b(?:smil\w*|grin\w*|cheerful|happ(?:y|ily)|relaxed|content(?:ed)?|amused|laugh\w*|joyful)\b"
                     r"|(?:улыб\w*|спокойн\w*(?!\s+(?:фон|цвет|област))|довольн\w*|радост\w*|смеёт\w*|смеет\w*|весел\w*|безмятежн\w*)", re.I)
PAIN_RE = re.compile(r"\b(?:spam|scam\w*|leak\w*|block\w*|fraud\w*|hack\w*|stolen|fake|phish\w*|calls?|texts?|breach\w*)\b", re.I)
NO_MOOD_RE = re.compile(r"(?:без|no|not|never|не)\s+(?:\w+\s+)?$", re.I)
HARM_RE = re.compile(
    r"\b(?:someone|stranger|scam\w*|fake|stole\w*|steal\w*|lost|lose|paid|pay|money|account|tried|trying|almost|nearly|called|calling|"
    r"knew\s+my|used\s+my|hack\w*|fraud\w*|spam\w*|missed|card|phish\w*|bank|threat\w*|risk|danger\w*|broke\s+in|got\s+in)\b|[£$€]", re.I)

CALLS_PAIN_RE = re.compile(r"\b(?:calls?|callers?|calling|called|phone|number|texts?|sms)\b", re.I)
NAME_PAIN_RE = re.compile(r"\b(?:full\s+name|my\s+name|her\s+name|his\s+name)\b", re.I)
ADDRESS_PAIN_RE = re.compile(r"\baddress\b", re.I)
EMAIL_WORD_RE = re.compile(r"\be-?mails?\b", re.I)
RESULT_RE = re.compile(r"\b(?:now|in\s+time|hung\s+up|didn'?t|did\s+not|deleted|ignored|changed|knew|know|stopped|saved|kept|locked)\b", re.I)
PERSON_RE = re.compile(r"\b(?:i|i'm|i've|i'd|my|me|mine|you|your|you're|we|our|us|mum|mom|dad|husband|wife|son|daughter|grandma|grandpa|nan|neighbou?r|friend)\b", re.I)
IT_RE = re.compile(r"\bit\b", re.I)
_RESULT_STOP = frozenset({'that', 'this', 'with', 'from', 'have', 'what', 'when', 'then', 'than', 'were', 'will', 'just', 'into', 'about',
                          'been', 'also', 'only', 'over', 'some', 'very', 'which', 'there', 'here', 'where', 'because', 'after', 'before'})


def check_banner(card, rules=None):
    """Правила навыка banner-copy для одной карточки: длина строк, режим, тип хука, мотивация, имитация.
    Правила продукта главнее навыка: цифры, запретные слова и обещания проверяют check_card и lint_card.
    Предупреждения warn: jargon (внутреннее слово без пояснения, список — plain_words), chain_jump
    (строки про звонки/номер, а кнопка про почту, без слова про почту/утечку в начале), first_screen_partial
    (первый экран квиза совпадает с обещанием только частично), email_unnamed
    (кнопка про утечки, а слово email нигде не сказано — человек решит, что проверят номер телефона),
    story_wordy (крупного текста больше 18 слов — Max: «очень много текста»; цель до 12, §27),
    they_unanchored (в первой строке they/them/their без анкера — Max: «не понятно, у кого номер», §27.1),
    brand_unnamed (PersProtect не назван крупным текстом — в истории нет шага продукта, §27.1),
    scene_mood (на картинке улыбка или спокойствие, а строки про беду — чувство должно совпадать с моментом, §27.1),
    harm_missing (крупный текст ни словом о том, что пошло не так — деньги, аккаунт, мошенник, испуг; Max режет такие до 3 из 10, §27.1),
    bridge_missing (боль про номер, имя или адрес, а PersProtect показал только почту — скажи, что в тех же утечках был номер, §27.7),
    result_missing (история обрывается на шаге PersProtect — нет итога для человека, §27.1),
    no_person (в первой строке нет человека — чья это история?, §27.1),
    it_unanchored (во второй строке «it» без явного предмета — назови вещь, §27.1)."""
    rules = rules or banner_rules()
    limits = rules.get('limits') or {}
    types = rules.get('hook_types') or []
    motives = rules.get('motivations') or {}
    agencies = rules.get('agencies') or []
    markers = rules.get('not_imitation_markers') or []
    out = []

    def add(level, rule, where, text):
        out.append({'level': level, 'rule': rule, 'where': where, 'text': text})

    market = card.get('ref_market')
    entries = [e for e in (card.get('directions') if isinstance(card.get('directions'), list) else []) if isinstance(e, dict)]
    used = {effective_mode(card, e) for e in entries} or {card.get('mode')}
    if any(m not in (rules.get('modes') or {}) for m in used):
        add('block', 'mode_missing', 'mode', 'не указан режим: A с нуля, B адаптация 1:1, C вариации сработавшего')
    if market not in (rules.get('ref_markets') or []):
        add('block', 'ref_market_missing', 'ref_market', 'не указано, чей рынок у образца: ours, other или own_winner')
    if 'B' in used and market != 'ours':
        add('block', 'mode_b_other_market', 'mode', 'копия 1:1 только с нашего рынка; с чужого рынка это «взял обложку», нужен режим A')
    if 'B' in used and _empty(card.get('ref_hook')):
        add('block', 'ref_hook_missing', 'ref_hook', 'режим B: нет хука образца дословно, сверять не с чем')
    if 'C' in used and (market != 'own_winner' or _empty(card.get('what_worked'))):
        add('block', 'mode_c_no_analysis', 'what_worked', 'режим C только для нашего креатива с покупками и с разбором, что в нём сработало')

    roles_map = card.get('copy_roles') if isinstance(card.get('copy_roles'), dict) else {}
    for key, role in roles_map.items():
        if role not in ROLE_NAMES:
            add('block', 'bad_copy_role', 'copy_roles', f'{key}: роль {role!r} не из списка ' + ', '.join(ROLE_NAMES) + ': строка выпала бы из счёта')
    known = {k for keys in (rules.get('roles') or {}).values() for k in keys} | set(roles_map)
    picture_fields = rules.get('picture_fields') or []
    heads = []
    for entry in entries:
        d = str(entry.get('d') or '?')
        lines = entry.get('lines') if isinstance(entry.get('lines'), dict) else {}
        if not lines:
            continue
        mode = effective_mode(card, entry)
        parts = copy_parts(lines, card.get('copy_roles'), rules)
        # простые предупреждения человеческим языком: jargon, chain_jump, first_screen_partial (warn, не block)
        plain_words = rules.get('plain_words') or {}
        if plain_words:
            flagged = set()
            for s in parts['hook'] + parts['sub'] + parts['cta'] + parts['body']:
                for pattern, hint in plain_words.items():
                    if pattern in flagged:
                        continue
                    m = re.search(pattern, s, re.I)
                    if m:
                        flagged.add(pattern)
                        add('warn', 'jargon', d + '.lines', f'{d}: «{m.group(0)}» — {hint}')
        head = ' '.join(parts['hook'] + parts['sub'])
        cta = ' '.join(parts['cta'])
        if (re.search(r'\b(?:calls?|caller|number|texts?|sms)\b', head, re.I) and
                re.search(r'\b(?:email|leak(?:ed|s)?)\b', cta, re.I) and
                not re.search(r'\b(?:email|leak(?:ed|s)?|breach(?:es)?)\b', head, re.I)):
            add('warn', 'chain_jump', d + '.lines', f'{d}: строки про звонки/номер, а кнопка про почту — между ними нет связи (§24.1, PR01)')
        if re.search(r'partial|частич', str(entry.get('first_screen') or ''), re.I):
            add('warn', 'first_screen_partial', d + '.first_screen', f'{d}: обещание совпадает с первым экраном квиза только частично (инвариант 2)')
        text_all = ' '.join(parts['hook'] + parts['sub'] + parts['body'] + parts['cta'])
        if (re.search(r'\b(?:leak(?:ed|s)?|breach(?:es)?)\b', cta, re.I) and
                not re.search(r'\be-?mails?\b', text_all, re.I)):
            add('warn', 'email_unnamed', d + '.lines', f'{d}: кнопка ведёт на проверку утечек, а слово email нигде не сказано — человек решит, что проверят номер телефона (PR01)')
        big = parts['hook'] + parts['sub'] + parts['body']
        _big_text = ' '.join(big)
        n = len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'’\-]*", _big_text))
        if n > 18:
            add('warn', 'story_wordy', d + '.lines', f'{d}: крупного текста {n} слов — Max: «очень много текста» на 22 словах; цель до 12 (§27)')
        first = next((s for s in big if s.strip()), '')
        m = re.search(r"\b(?:they|them|their)\b", first, re.I)
        if m:
            add('warn', 'they_unanchored', d + '.lines', f'{d}: «{m.group(0)}» в первой строке — кто это? Max: «не понятно, у кого номер» (§27.1)')
        if not any(re.search(r"\bPersProtect\b", s, re.I) for s in big):
            add('warn', 'brand_unnamed', d + '.lines', f'{d}: PersProtect не назван крупным текстом — история без шага продукта (§27.1, Max: «нужно было пройти квиз PersProtect»)')
        scene = str(entry.get('scene') or '')
        if scene:
            for m in MOOD_RE.finditer(scene):
                preceding = scene[max(0, m.start() - 14):m.start()]
                if NO_MOOD_RE.search(preceding):
                    continue
                if PAIN_RE.search(text_all):
                    add('warn', 'scene_mood', d + '.scene', f'{d}: на картинке «{m.group(0)}», а строки про беду — чувство должно совпадать с моментом (Max: улыбающийся мужчина над жалобой, §27.1)')
                break
        big_text = ' '.join(parts['hook'] + parts['sub'] + parts['body'])
        if big_text.strip() and not HARM_RE.search(big_text):
            add('warn', 'harm_missing', d + '.lines', f'{d}: крупный текст не говорит, что пошло не так (деньги, аккаунт, мошенник, испуг) — Max режет такие до 3 из 10 (§27.1)')
        # --- три новых предупреждения (warn, не block) ---
        hook_text = ' '.join(parts['hook'])
        after_text = ' '.join(parts['sub'] + parts['body'])
        # bridge_missing: боль в первой строке, в after есть email, но нет слова про сами данные
        for pain_re, data_re, en, ru in [
            (CALLS_PAIN_RE, re.compile(r"\b(?:number|phone)\b", re.I), 'number', 'номер'),
            (NAME_PAIN_RE, re.compile(r"\bname\b", re.I), 'name', 'имя'),
            (ADDRESS_PAIN_RE, re.compile(r"\baddress\b", re.I), 'address', 'адрес'),
        ]:
            if pain_re.search(hook_text) and EMAIL_WORD_RE.search(after_text) and not data_re.search(after_text):
                add('warn', 'bridge_missing', d + '.lines', f'{d}: боль про {ru} в первой строке, а PersProtect показал только почту — скажи, что в тех же утечках был {ru}: «…which leaks had my email and my {en}» (§27.7, PR01)')
                break
        # result_missing: история есть, after не пуст, в after есть PersProtect, нет слова-результата
        #              и ни одно слово из result не «в» after
        story = entry.get('story') if isinstance(entry.get('story'), dict) else {}
        result = story.get('result') if isinstance(story, dict) else None
        if result and isinstance(result, str) and result.strip() and after_text.strip() \
                and re.search(r'\bPersProtect\b', after_text, re.I) and not RESULT_RE.search(after_text):
            rwords = re.findall(r"[a-z][a-z']+", result.lower())
            awds = re.findall(r"[a-z][a-z']+", after_text.lower())
            found = False
            for w in rwords:
                if len(w) < 4 or w in _RESULT_STOP or w == 'persprotect':
                    continue
                for c in awds:
                    if c == w or (len(c) >= 5 and len(w) >= 5 and c[:5] == w[:5]):
                        found = True
                        break
                if found:
                    break
            if not found:
                add('warn', 'result_missing', d + '.lines', f'{d}: история обрывается на шаге PersProtect — нет итога для человека (что изменилось: «I changed it in time», «I hung up») (§27.1)')
        # no_person: в первой строке нет слов человека
        if hook_text.strip() and not PERSON_RE.search(hook_text):
            add('warn', 'no_person', d + '.lines', f'{d}: в первой строке нет человека — чья это история? («A scam text used my full name», а не «One breach letter is rarely the only leak») (§27.1)')
        # it_unanchored: «it» во второй строке без явного предмета
        m_it = IT_RE.search(after_text)
        if m_it:
            add('warn', 'it_unanchored', d + '.lines', f'{d}: «it» во второй строке — что именно? Назови предмет (my password, my email, the text) — судья: «the leaks that had it», «I fixed it first» (§27.1)')
        counts = banner_counts(parts)
        unknown = sorted(k for k in lines if k not in known)
        if unknown:
            add('block', 'unknown_line_key', d + '.lines', f'{d}: поля {", ".join(unknown)} нет ни в одной роли: слова ушли бы мимо лимита')
        if not counts['hook']:
            add('block', 'hook_missing', d + '.lines', d + ': нет хука: человеку нечего прочитать первым')
        if not parts['cta']:
            add('block', 'cta_missing', d + '.lines', d + ': нет кнопки: человек не понимает, что делать дальше')
        if mode == 'B' and not _empty(card.get('ref_hook')):
            same = hook_sameness(card.get('ref_hook'), parts['hook'])
            if same < float(rules.get('b_min_sameness', 0.7)):
                add('warn', 'mode_b_hook_changed', d + '.lines', f'{d}: режим B, а хук совпадает с образцом на {same:.2f}: это уже режим A, новый текст')
        if counts['hook'] > limits.get('hook_max', 12):
            add('block', 'hook_too_long', d + '.lines', f"{d}: хук {counts['hook']} слов, можно {limits.get('hook_max', 12)}: «{' / '.join(parts['hook'])}»")
        if counts['sub'] > limits.get('sub_max', 12):
            add('block', 'sub_too_long', d + '.lines', f"{d}: подтекст {counts['sub']} слов, можно {limits.get('sub_max', 12)}: «{' / '.join(parts['sub'])}»")
        for cta in parts['cta']:
            if word_count(cta) > limits.get('cta_max', 3):
                add('block', 'cta_too_long', d + '.lines', f"{d}: кнопка {word_count(cta)} слов, можно {limits.get('cta_max', 3)}: «{cta}»")
        if counts['total'] > limits.get('total_target_max', 20):
            add('warn', 'total_long', d + '.lines', f"{d}: всего {counts['total']} слов, ориентир до {limits.get('total_target_max', 20)}")
        if entry.get('hook_type') not in types:
            add('block', 'hook_type_missing', d + '.hook_type', f'{d}: тип хука не указан или не из списка: {entry.get("hook_type")!r}')
        if entry.get('motivation') not in motives:
            add('block', 'motivation_missing', d + '.motivation', f'{d}: мотивация не указана или не из списка: {entry.get("motivation")!r}')
        for field in picture_fields:
            shown = lines.get(field)
            if isinstance(shown, str) and _whole_word(shown, agencies) and not _whole_word(shown, markers):
                add('block', 'imitation', d + '.lines', f"{d}: в поле {field} имя госоргана или бренда, это имитация: «{shown}». Покажи, что имя ненастоящее")
        # решение Max и правило AGENTS.md: free только на кнопке
        outside = parts['hook'] + parts['sub'] + parts['body'] + [str(lines.get(k)) for k in picture_fields + ['badge'] if isinstance(lines.get(k), str)]
        for text in outside:
            if re.search(r'\bfree\b', text, re.I):
                add('block', 'free_outside_cta', d + '.lines', f'{d}: free вне кнопки: «{text}»')
        risky = [w for w in rules.get('policy_risk_words') or [] if _whole_word(' '.join(parts['hook'] + parts['sub'] + parts['body']), [w])]
        if risky:
            add('warn', 'policy_risk', d + '.lines', f'{d}: слова, которые Meta может отклонить: {", ".join(risky)}. Перевернуть в цель или действие')
        series = entry.get('series')
        if series:
            ideas = [json.dumps(x, ensure_ascii=False, sort_keys=True) if isinstance(x, dict) else str(x).strip().lower() for x in series] if isinstance(series, list) else None
            if ideas is None or len(ideas) > int(limits.get('series_max', 9)):
                add('block', 'series_too_long', d + '.series', f'{d}: серия это список, не длиннее {limits.get("series_max", 9)} картинок на один месседж')
            elif len(set(ideas)) < len(ideas):
                add('warn', 'series_same_visual', d + '.series', f'{d}: в серии повторяется картинка: серия меняет картинку кардинально')
        heads.append((d, str(entry.get('rev') or ''), [t.lower() for t in ' '.join(parts['hook']).split()], mode))

    # подмена одного слова не вариация; разные версии одного направления тоже считаем.
    # В режиме B замена предмета и есть суть, поэтому там не предупреждаем.
    for i, (d1, r1, h1, m1) in enumerate(heads):
        for d2, r2, h2, m2 in heads[i + 1:]:
            if m1 == 'B' and m2 == 'B':
                continue
            if h1 and len(h1) == len(h2) and sum(1 for a, b in zip(h1, h2) if a != b) == 1:
                add('warn', 'one_word_variation', d1 + '.lines', f'{d1} {r1} и {d2} {r2}: хуки отличаются одним словом, это не настоящая вариация')

    taken = {e.get('motivation') for e in card.get('directions') or [] if isinstance(e, dict) and e.get('motivation')}
    n = len(card.get('directions') or [])
    need = rules.get('min_motivations_in_series', 3)
    if n >= need and len(taken) < need:
        add('warn', 'few_motivations', 'directions', f'в серии из {n} креативов мотиваций {len(taken)}, нужно от {need}')
    return out


# ---------------------------------------------------------------- проверки

def check_card(card, defects=None):
    """Находки в одной карточке: {level, rule, where, text}. level — block или warn.

    Правила block: thinking_empty, no_refusal_reason, direction_empty,
    number_no_source, glued_offer, same_line, плюс правила check_banner.
    Правила warn: too_many_directions, dead_core, overload, плюс правила check_banner
    (в том числе jargon, chain_jump, first_screen_partial).
    """
    out = []
    if not isinstance(card, dict):
        return [{'level': 'block', 'rule': 'thinking_empty', 'where': '',
                 'text': 'карточка не объект'}]

    # thinking_empty: пустое поле из THINK_FIELDS или пустой must_keep
    for field in THINK_FIELDS:
        if _empty(card.get(field)):
            out.append({'level': 'block', 'rule': 'thinking_empty', 'where': field,
                        'text': f'поле {field} пустое: {THINK_FIELDS[field]}'})
    if _empty(card.get('must_keep')):
        out.append({'level': 'block', 'rule': 'thinking_empty', 'where': 'must_keep',
                    'text': 'must_keep пуст: что без этого образец перестанет работать?'})

    directions = card.get('directions') if isinstance(card.get('directions'), list) else []
    not_taken = card.get('not_taken') if isinstance(card.get('not_taken'), list) else []

    # too_many_directions: разных d больше MAX_DIRECTIONS; rev не считается новым d
    taken = set()
    for entry in directions:
        if isinstance(entry, dict) and entry.get('d'):
            taken.add(entry['d'])
    if len(taken) > MAX_DIRECTIONS:
        # решение Max D10: покрытие широкое, если у каждого направления своя причина; поэтому предупреждение, а не запрет
        out.append({'level': 'warn', 'rule': 'too_many_directions', 'where': 'directions',
                    'text': 'взято направлений ' + str(len(taken)) + ' (можно максимум '
                            + str(MAX_DIRECTIONS) + '): ' + ', '.join(sorted(taken))})

    # no_refusal_reason: направление не взято и в not_taken нет его причины
    refused = {e.get('d') for e in not_taken
               if isinstance(e, dict) and e.get('d') and not _empty(e.get('why'))}
    for d in DIRECTIONS:
        if d not in taken and d not in refused:
            out.append({'level': 'block', 'rule': 'no_refusal_reason', 'where': 'not_taken',
                        'text': f'направление {d} не взято, а в not_taken нет причины отказа'})

    # поля образца для dead_core и overload
    ref_text = str(card.get('ref_text') or '')
    first_block = re.split(r'\s*·\s*', ref_text, maxsplit=1)[0] if ref_text else ''
    core_has_digit = bool(re.search(r'\d', first_block))
    overload_limit = ref_text.count(' · ') + 2  # блоков в образце плюс 1

    seen_lines = {}
    for entry in directions:
        if not isinstance(entry, dict):
            continue
        d = entry.get('d') or '?'
        where = str(d)

        # direction_empty: пустое поле из DIR_FIELDS или пустой lines
        for field in DIR_FIELDS:
            if _empty(entry.get(field)):
                out.append({'level': 'block', 'rule': 'direction_empty', 'where': f'{where}.{field}',
                            'text': f'{d}: поле {field} пустое: {DIR_FIELDS[field]}'})
        lines = entry.get('lines') if isinstance(entry.get('lines'), dict) else {}
        if not lines:
            out.append({'level': 'block', 'rule': 'direction_empty', 'where': f'{where}.lines',
                        'text': f'{d}: строки lines пустые'})

        ltext = lines_text(lines).strip()
        low = ltext.lower()

        # number_no_source: число в тексте, а источника именно для этого креатива нет
        if ltext and _has_number(ltext) and not entry_sourced(card, entry):
            out.append({'level': 'block', 'rule': 'number_no_source', 'where': f'{where}.lines',
                        'text': f'{d}: в тексте есть число, а в evidence нет записи с источником и полем source_for: {d}'})

        # glued_offer: приклеенная концовка
        for phrase in GLUED:
            if phrase in low:
                out.append({'level': 'block', 'rule': 'glued_offer', 'where': f'{where}.lines',
                            'text': f'{d}: приклеенная концовка «{phrase}»'})

        # dead_core (warn): в образце цифра, в наших строках цифры и half нет
        if core_has_digit and ltext and not re.search(r'\d', ltext) and 'half' not in low:
            out.append({'level': 'warn', 'rule': 'dead_core', 'where': where,
                        'text': f'{d}: образец держится на цифре, а в этих строках цифры (и слова half) нет'})

        # overload (warn): строк-ключей больше, чем блоков в образце, плюс 1
        count = sum(1 for key in lines if key not in _IGNORED_KEYS)
        if count > overload_limit:
            out.append({'level': 'warn', 'rule': 'overload', 'where': f'{where}.lines',
                        'text': f'{d}: строк-ключей {count}, блоков в образце {overload_limit - 1}; похоже, больше одной мысли'})

        # same_line: одинаковая head или sub у записей с разным d
        for kind in ('head', 'sub'):
            value = lines.get(kind)
            if isinstance(value, str) and value.strip():
                key = (kind, value.strip().lower())
                if key in seen_lines and seen_lines[key] != d:
                    out.append({'level': 'block', 'rule': 'same_line', 'where': f'{where}.lines',
                                'text': f'{d}: строка {kind} повторяет строку направления {seen_lines[key]}'})
                else:
                    seen_lines.setdefault(key, d)

    out.extend(check_banner(card))
    out.extend(check_dossier(card))
    return out


def check_dossier(card):
    """Карточка опирается на досье второй версии (решение Max 06.11.2026). На первой версии досье проверка молчит.

    block dossier_missing: у направления нет списка `dossier`, в нём нет угла A…, персоны P…, обещания PR… или связки L…,
                           когда в §23 есть связка для этого направления.
    block dossier_unknown: такого id в досье нет.
    block dossier_wrong_direction: связка L… из другого направления.
    warn  dossier_angle_direction: угол A… в §11 записан за другим направлением.
    block promise_PR…: строки нарушают строку таблицы обещаний §19 (статус no, unknown, hedge); owner-ok — warn.
    block promise_geo / promise_geo_missing: обещание удаления для аудитории не только из США или без поля geo.
    block dossier_unreadable: досье не читается или таблица §19 сломана.
    """
    try:
        import dossier as DS
        if not DS.is_v2():
            return []
        known = DS.refs()
        bundle_of = {b['id']: set(b['directions']) for b in DS.bundles()}
        bundle_dirs = {d for dirs in bundle_of.values() for d in dirs}
        angle_dirs = {a['id']: set(re.findall(r'\b(SP|SC|LK|DB|FS|ID)\b', str(a.get('direction') or ''))) for a in DS.angles()}
    except (OSError, ValueError) as exc:
        return [{'level': 'block', 'rule': 'dossier_unreadable', 'where': '', 'text': f'досье не читается: {exc}'}]
    out = []
    for entry in card.get('directions') if isinstance(card.get('directions'), list) else []:
        if not isinstance(entry, dict):
            continue
        d = str(entry.get('d') or '?')
        cited = entry.get('dossier')
        if not isinstance(cited, list) or not [x for x in cited if str(x).strip()]:
            out.append({'level': 'block', 'rule': 'dossier_missing', 'where': f'{d}.dossier',
                        'text': f'{d}: нет ссылок на досье. Список dossier: угол A…, персона P…, связка L…, обещания PR… (factory.py dossier refs)'})
            cited = []
        cited = [str(x).strip() for x in cited if str(x).strip()]
        unknown = [x for x in cited if not DS.ref_kind(x) or x not in known.get(DS.ref_kind(x), set())]
        if unknown:
            out.append({'level': 'block', 'rule': 'dossier_unknown', 'where': f'{d}.dossier',
                        'text': f'{d}: в досье нет {", ".join(unknown)} (factory.py dossier refs)'})
        kinds = {DS.ref_kind(x) for x in cited}
        need = list(DOSSIER_NEED) + ([('L', 'связка L… этого направления')] if d in bundle_dirs else [])
        missing = [label for kind, label in need if kind not in kinds]
        own_bundles = [x for x in cited if DS.ref_kind(x) == 'L' and d in bundle_of.get(x, set())]
        if d in bundle_dirs and 'L' in kinds and not own_bundles:
            missing.append('связка L… этого направления')
        if cited and missing:
            out.append({'level': 'block', 'rule': 'dossier_missing', 'where': f'{d}.dossier',
                        'text': f'{d}: в ссылках на досье нет: {", ".join(dict.fromkeys(missing))}'})
        foreign = [x for x in cited if DS.ref_kind(x) == 'L' and x in bundle_of and d not in bundle_of[x]]
        if foreign:
            out.append({'level': 'block', 'rule': 'dossier_wrong_direction', 'where': f'{d}.dossier',
                        'text': f'{d}: связка {", ".join(foreign)} в досье относится к ' +
                                ', '.join(sorted({c for x in foreign for c in bundle_of[x]})) + ', а не к ' + d})
        odd = [x for x in cited if DS.ref_kind(x) == 'A' and angle_dirs.get(x) and d not in angle_dirs[x]]
        if odd:
            out.append({'level': 'warn', 'rule': 'dossier_angle_direction', 'where': f'{d}.dossier',
                        'text': f'{d}: угол {", ".join(odd)} в §11 записан за ' + ', '.join(sorted({c for x in odd for c in angle_dirs[x]}))})
        lines = entry.get('lines') if isinstance(entry.get('lines'), dict) else {}
        geo = entry.get('geo') if entry.get('geo') not in (None, '', []) else card.get('geo')
        for found in DS.promise_findings(lines_text(lines), geo, require_geo=True):
            out.append({'level': found['level'], 'rule': found['rule'], 'where': f'{d}.lines',
                        'text': f"{d}: «{found['text']}» — {found['fix']}"})
        # обещание в строках должно опираться именно на свою строку §19 (ревью 06.11: ссылка на любое PR ничего не доказывает)
        unlinked = [pid for pid in DS.claimed_promises(lines_text(lines)) if pid not in cited]
        if unlinked:
            out.append({'level': 'block', 'rule': 'dossier_claim_unlinked', 'where': f'{d}.dossier',
                        'text': f'{d}: строки обещают то, что в досье записано как {", ".join(unlinked)}; добавь эти id в dossier'})
    return out


# поля партии, где лежит текст креатива. Промпт картинки целиком — указание модели; из него берутся только надписи:
# слова в кавычках и после «Render exactly:» / «text:» (ревью 06.11: AIF-партии кладут точные надписи в prompt).
_TEXT_KEYS = ('copy', 'copy_lines', 'hook', 'sub', 'subtext', 'cta', 'labels', 'tiles', 'story', 'caption', 'text', 'script', 'lines',
              'voice', 'dialogue', 'turns', 'speech', 'body', 'headline', 'big', 'tag', 'card', 'card_title', 'card_btn', 'overlay',
              'subtitles', 'captions', 'narration', 'vo', 'say')
_PARAM_TEXT_KEYS = ('dialogue', 'text', 'speech', 'script', 'voice', 'narration', 'lines', 'caption', 'captions', 'subtitles')
_PROMPT_TEXT = re.compile(r'"([^"\n]{3,300})"|“([^”\n]{3,300})”|\b(?:render\s+exactly|exact\s+text|text|headline|caption|words?)\s*:\s*([^\n]{3,300})', re.I)


def _strings(value):
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    if isinstance(value, (list, tuple)):
        return [s for v in value for s in _strings(v)]
    return []


def batch_texts(batch):
    """Слова креатива во всех элементах партии: поля _TEXT_KEYS вложенно, речь в params и надписи из промпта."""
    out = []
    for item in batch.get('items') or []:
        if not isinstance(item, dict):
            continue
        for key in _TEXT_KEYS:
            if key in item:
                out.extend(_strings(item[key]))
        params = item.get('params') if isinstance(item.get('params'), dict) else {}
        for key in _PARAM_TEXT_KEYS:
            if key in params:
                out.extend(_strings(params[key]))
        for prompt in _strings(item.get('prompt')) + _strings(params.get('prompt')):
            for m in _PROMPT_TEXT.finditer(prompt):
                out.append(next(g for g in m.groups() if g))
    return [s for s in out if s and s.strip() and s.strip().lower() != 'no text']


def _created_day(batch):
    """Дата создания партии или None, если её нет или это не дата ISO целиком (ревью 06.11: «2026-11-05junk» освобождения не даёт)."""
    raw = str(batch.get('created') or '').strip()
    if not raw:
        return None
    try:
        from datetime import datetime
        return datetime.fromisoformat(raw).date().isoformat()
    except ValueError:
        return None


def _geo_list(value):
    import dossier as DS
    return sorted(DS.countries(value)) if value not in (None, '', []) else []


def send_gate(batch_dir, card_id='', no_meaning='', root=None, geo=None):
    """Проверка перед отправкой на генерацию картинки или видео (gen, vif.py submit, cp produce, edit run и сами исполнители),
    Max 06.11.2026.

    Партия, созданная с DOSSIER_GATE_SINCE (дата ISO целиком; иначе освобождения нет), уходит только так:
    - с карточкой смысла без находок уровня block (со вторым досье: ссылки на досье, обещания по §19, geo);
      направления партии (угол элементов) должны быть среди взятых направлений карточки;
    - или с осознанной причиной обхода (--no-meaning): обход снимает требование карточки, но не таблицу обещаний.
    В обоих случаях сами слова партии сверяются с таблицей обещаний §19, а обещание удаления требует названной аудитории (geo):
    флаг --geo, запись в meaning.json, поле geo партии или geo карточки. Решение пишется в meaning.json рядом с batch.json
    (сам batch.json не меняется). Возвращает запись; отказ — ValueError."""
    bdir = Path(batch_dir)
    batch = _read_json(bdir / 'batch.json') or {}
    created = _created_day(batch)
    if created and created < DOSSIER_GATE_SINCE:
        return {'exempt': f'партия создана {created}, до {DOSSIER_GATE_SINCE}'}
    side = _read_json(bdir / 'meaning.json') or {}
    etalon = {}
    if bdir.parent.name == 'out' and (bdir.parent.parent / 'etalon.json').is_file():
        etalon = _read_json(bdir.parent.parent / 'etalon.json') or {}
    # порядок: флаг обхода, флаг карточки, потом записи meaning.json, batch.json, etalon.json — первая найденная
    reason, card_id = str(no_meaning or '').strip(), str(card_id or '').strip()
    if not reason and not card_id:
        for source in (side, batch, etalon):
            card_id = str(source.get('meaning') or '').strip()
            reason = '' if card_id else str(source.get('no_meaning') or '').strip()
            if card_id or reason:
                break
    card = None
    if not reason:
        if not card_id:
            raise ValueError('Нет карточки смысла. Креатив, картинка или видео, уходит на генерацию только после разбора смысла со ссылками '
                             'на досье (решение Max 06.11.2026): factory.py meaning new … , ссылки — factory.py dossier refs, проверка — '
                             'factory.py meaning check <карточка>. Потом --meaning <карточка>. Обход только с причиной: --no-meaning "почему".')
        card = next((c for c in load(root).get('cards') or [] if isinstance(c, dict) and c.get('id') == card_id), None)
        if card is None:
            raise ValueError(f'Нет карточки смысла {card_id}.')
        blocks = [f for f in check_card(card) + lint_card(card, root) if f.get('level') == 'block']
        if blocks:
            rows = '; '.join(f"{f.get('rule')} ({f.get('where')})" for f in blocks[:8])
            raise ValueError(f'Карточка смысла {card_id} не проходит проверку: {rows}. factory.py meaning check {card_id}.')
        taken = {str(e.get('d')) for e in card.get('directions') or [] if isinstance(e, dict) and e.get('d')}
        by_angle = {'spam_calls': 'SP', 'scammers': 'SC', 'leaks': 'LK', 'data_brokers': 'DB', 'fake_sites': 'FS', 'identity_theft': 'ID'}
        wanted = {by_angle[it.get('angle')] for it in batch.get('items') or [] if isinstance(it, dict) and it.get('angle') in by_angle}
        if wanted - taken:
            raise ValueError(f'Партия про {", ".join(sorted(wanted - taken))}, а карточка {card_id} это направление не берёт '
                             f'(взяты: {", ".join(sorted(taken)) or "ничего"}).')
    # слова самой партии против таблицы обещаний и страны аудитории
    import dossier as DS
    try:
        audience = _geo_list(geo) or _geo_list(side.get('geo')) or _geo_list(batch.get('geo'))
        if not audience and card is not None:
            audience = sorted({c for e in card.get('directions') or [] if isinstance(e, dict)
                               for c in DS.countries(e.get('geo') if e.get('geo') not in (None, '', []) else card.get('geo'))})
        found = [f for t in batch_texts(batch) for f in DS.promise_findings(t, audience, require_geo=True) if f['level'] == 'block']
    except (OSError, ValueError) as exc:
        raise ValueError(f'Досье не читается, партия не уходит: {exc}') from exc
    if found:
        rows = '; '.join(f"{f['rule']} «{f['text']}»" for f in found[:6])
        raise ValueError(f'Слова партии нарушают таблицу обещаний досье §19: {rows}. factory.py dossier promises; '
                         f'страна аудитории для обещаний удаления — --geo US.')
    record = ({'no_meaning': reason} if reason else {'meaning': card_id, 'approved': is_approved(card)})
    if audience:
        record['geo'] = audience
    record['checked'] = date.today().isoformat()
    _atomic_write(bdir / 'meaning.json', record)
    return record


def require_sent(batch_dir, root=None):
    """Проверка у самих исполнителей (ChatGPT по подписке, Higgsfield): партия уходит только с решением, которое проходит send_gate
    сейчас (записанная карточка проверяется заново). Выключателя в рабочем коде нет: тесты подменяют функцию у себя
    (factory/tests/__init__.py), настоящая лежит в _require_sent_checked."""
    return _send_gate_checked(batch_dir, root=root)


_require_sent_checked = require_sent
_send_gate_checked = send_gate


def _source_rows(card):
    evidence = card.get('evidence') if isinstance(card, dict) and isinstance(card.get('evidence'), list) else []
    return [e for e in evidence if isinstance(e, dict) and not _empty(e.get('source')) and isinstance(e.get('source_for'), list)]


def entry_sourced(card, entry):
    """Есть ли источник для цифр именно этого креатива: запись evidence с source_for, где названо его направление
    или направление.версия. Любой источник в карточке раньше снимал запрет на любую цифру."""
    d = str(entry.get('d') or '')
    names = {d, d + '.' + str(entry.get('rev') or '')}
    return any(names & {str(x) for x in row['source_for']} for row in _source_rows(card))


def direction_sourced(card, d):
    """То же для сборки: у неё в copy.json одно направление без версии."""
    prefix = str(d) + '.'
    return any(str(x) == str(d) or str(x).startswith(prefix) for row in _source_rows(card) for x in row['source_for'])


def card_copy(card, entry, rules=None):
    """Строки креатива так, как их видит сборка картинки: хук и кнопка отдельно, всё остальное одним телом."""
    lines = entry.get('lines') if isinstance(entry, dict) and isinstance(entry.get('lines'), dict) else {}
    parts = copy_parts(lines, card.get('copy_roles'), rules)
    extra = [str(lines[k]) for k in lines if k not in ('rows',) and isinstance(lines[k], str) and lines[k].strip() and not _in_parts(lines[k], parts)]
    body = '\n'.join(parts['sub'] + parts['body'] + extra)
    return {'hook': '\n'.join(parts['hook']), 'sub': body, 'cta': '\n'.join(parts['cta'])}


def _in_parts(text, parts):
    return any(text.strip() in rows for rows in parts.values())


def lint_card(card, root=None):
    """Строки карточки теми же проверками, что и при сборке картинки (outputs.copy_policy): разбор смысла и сборка
    не должны спорить. Находки block: lint_<правило>, lint_brand, lint_claim, lint_number.
    Источник снимает запрет только на цифру этого креатива (решение Max D3), на слово Medicare нет: оно только в кавычках и как подделка."""
    import lint
    try:
        from outputs import copy_policy
    except ImportError:
        copy_policy = None
    try:
        from etalon import ANGLES
    except ImportError:
        ANGLES = {}
    guards = _read_json(_root(root) / 'presets' / 'guardrails.json')
    if guards is None:
        guards = _read_json(ROOT / 'presets' / 'guardrails.json') or {}
    out = []
    for entry in card.get('directions') if isinstance(card.get('directions'), list) else []:
        if not isinstance(entry, dict):
            continue
        d = str(entry.get('d'))
        sourced = entry_sourced(card, entry)
        copy = card_copy(card, entry)
        seen = {}
        for found in lint.lint_item(copy, {'source_checked': sourced}, guards):
            if found.get('level') == 'block' and found.get('rule') not in seen:
                seen[found.get('rule')] = found
                out.append({'level': 'block', 'rule': 'lint_' + str(found.get('rule')), 'where': d + '.lines',
                            'text': d + ': ' + str(found.get('text')) + ' (' + str(found.get('fix')) + ')'})
        if copy_policy is None:
            continue
        rec = dict(copy=dict(copy, labels=[]), hook=copy['hook'], angle=ANGLES.get(d, d), persona=None)
        for name in sorted(copy_policy(rec)):
            kind, _, rest = str(name).partition(':')
            key = rest if kind == 'lint' else kind
            if key in seen or (sourced and (key == 'number_source' or kind == 'number')):
                continue
            seen[key] = True
            out.append({'level': 'block', 'rule': 'lint_' + key, 'where': d + '.lines', 'text': d + ': ' + str(name)})
    return out


def check_all(data):
    """Находки по всем карточкам: к where добавляется id карточки, плюс same_cta
    (warn): одна и та же концовка встречается больше 3 раз."""
    out = []
    cards = data.get('cards') if isinstance(data.get('cards'), list) else []
    for card in cards:
        card_id = card.get('id') if isinstance(card, dict) else '?'
        for finding in check_card(card):
            finding = dict(finding)
            base = finding.get('where') or ''
            finding['where'] = f'{card_id}.{base}' if base else card_id
            out.append(finding)

    # same_cta: одинаковые без учёта регистра lines['cta'] по всем карточкам
    counts = {}
    for card in cards:
        if not isinstance(card, dict):
            continue
        for entry in card.get('directions') if isinstance(card.get('directions'), list) else []:
            lines = entry.get('lines') if isinstance(entry, dict) else {}
            if isinstance(lines, dict):
                cta = lines.get('cta')
                if isinstance(cta, str) and cta.strip():
                    counts.setdefault(cta.strip().lower(), []).append(cta.strip())
    for key, rows in sorted(counts.items()):
        if len(rows) > 3:
            out.append({'level': 'warn', 'rule': 'same_cta', 'where': 'cta',
                        'text': f'одинаковая концовка «{rows[0]}» встречается {len(rows)} раз'})

    # вся партия: от трёх разных мотиваций (навык banner-copy)
    rules = banner_rules()
    need = rules.get('min_motivations_in_series', 3)
    taken = {e.get('motivation') for c in cards if isinstance(c, dict) for e in c.get('directions') or []
             if isinstance(e, dict) and e.get('motivation')}
    total = sum(len(c.get('directions') or []) for c in cards if isinstance(c, dict))
    if total >= need and len(taken) < need:
        out.append({'level': 'warn', 'rule': 'few_motivations', 'where': 'cards',
                    'text': f'во всей партии мотиваций {len(taken)}, нужно от {need}'})
    return out


def banner_rows(data):
    """Строки партии для таблицы по форме навыка banner-copy: по одной на креатив."""
    rules = banner_rules()
    rows = []
    n = 0
    for card in data.get('cards') or []:
        if not isinstance(card, dict):
            continue
        findings = check_card(card) + lint_card(card)
        for entry in card.get('directions') or []:
            if not isinstance(entry, dict) or not isinstance(entry.get('lines'), dict):
                continue
            n += 1
            d = str(entry.get('d') or '')
            key = d + (('_' + str(entry['rev'])) if entry.get('rev') else '')
            parts = copy_parts(entry['lines'], card.get('copy_roles'), rules)
            counts = banner_counts(parts)
            # флаги этого креатива, а не всех версий одного направления
            rev = str(entry.get('rev') or '')
            own = check_card(dict(card, directions=[entry]))
            flags = {f['rule'] for f in own if str(f.get('where') or '').split('.')[0] == d}
            flags |= {f['rule'] for f in findings if f['rule'].startswith('lint_') and str(f.get('where') or '').split('.')[0] == d}
            flags |= {f['rule'] for f in findings if f['rule'] == 'one_word_variation' and (f'{d} {rev} ' in f['text'])}
            flags = sorted(flags)
            rows.append({'n': n, 'id': f"{card.get('id')}_{key}", 'direction': d, 'group': str(card.get('title') or ''),
                         'mode': str(effective_mode(card, entry) or ''), 'hook_type': str(entry.get('hook_type') or ''),
                         'motivation': str(entry.get('motivation') or ''), 'hook': ' / '.join(parts['hook']),
                         'sub': ' / '.join(parts['sub'] + parts['body']), 'cta': ' / '.join(parts['cta']),
                         'words': counts['total'], 'flags': ', '.join(flags)})
    return rows


# ---------------------------------------------------------------- вопросы

def open_questions(card):
    """Вопросы к человеку: по пустым полям карточки и направлений (<D>: вопрос),
    плюс card['question'], если ответа q с заметкой ещё нет."""
    questions = []
    if not isinstance(card, dict):
        return questions
    for field, question in THINK_FIELDS.items():
        if _empty(card.get(field)):
            questions.append(question)
    if _empty(card.get('must_keep')):
        questions.append('Что обязательно сохранить из образца?')
    for entry in card.get('directions') if isinstance(card.get('directions'), list) else []:
        if not isinstance(entry, dict):
            continue
        d = entry.get('d') or '?'
        for field, question in DIR_FIELDS.items():
            if _empty(entry.get(field)):
                questions.append(f'{d}: {question}')
        if not isinstance(entry.get('lines'), dict) or not entry['lines']:
            questions.append(f'{d}: Какие строки на креативе?')
    answers = card.get('answers') if isinstance(card.get('answers'), dict) else {}
    q = answers.get('q')
    answered = isinstance(q, dict) and not _empty(q.get('note'))
    if not answered and card.get('question'):
        questions.append(card['question'])
    return questions


# ---------------------------------------------------------------- карточки

def new_card(data, card_id, image, text, title=''):
    """Новая карточка со всеми полями пустыми: status='draft', num = максимум + 1,
    directions/not_taken/evidence/must_keep пустые, old={}, question=''.
    card_id — только [a-z0-9_]+; повтор — ValueError."""
    card_id = str(card_id or '')
    if not _ID_RE.fullmatch(card_id):
        raise ValueError(f'id карточки допустим только [a-z0-9_]+: {card_id!r}')
    cards = data.get('cards') if isinstance(data.get('cards'), list) else []
    for card in cards:
        if isinstance(card, dict) and card.get('id') == card_id:
            raise ValueError(f'карточка {card_id} уже есть')
    nums = [c.get('num') for c in cards if isinstance(c, dict) and isinstance(c.get('num'), int)]
    return {
        'id': card_id,
        'num': (max(nums) if nums else 0) + 1,
        'status': 'draft',
        'title': str(title or ''),
        'ref_image': str(image or ''),
        'ref_text': str(text or ''),
        'why_text': '', 'how_it_works': '', 'why_picture': '', 'offer': '',
        'mode': '', 'ref_market': '',
        'must_keep': [], 'ours': '', 'evidence': [], 'directions': [], 'not_taken': [],
        'old': {}, 'question': '', 'created': date.today().isoformat(),
    }


def content_sha(card):
    """sha256 канонического JSON карточки без ключей status, approved, answers."""
    clone = dict(card or {})
    for key in ('status', 'approved', 'answers'):
        clone.pop(key, None)
    blob = json.dumps(clone, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode('utf-8')).hexdigest()


def approve(data, card_id, by, evidence, today=None):
    """Одобрение: пустые by/evidence, неизвестная карточка или находка уровня
    block — ValueError с перечислением правил. Иначе status='approved' и
    approved={by, evidence, date, sha}."""
    if _empty(by):
        raise ValueError('approve: пустое by')
    if _empty(evidence):
        raise ValueError('approve: пустое evidence')
    cards = data.get('cards') if isinstance(data.get('cards'), list) else []
    card = next((c for c in cards if isinstance(c, dict) and c.get('id') == card_id), None)
    if card is None:
        raise ValueError(f'нет карточки {card_id}')
    blocks = [f for f in check_card(card) + lint_card(card) if f.get('level') == 'block']
    if blocks:
        rules = ', '.join(sorted({f.get('rule') for f in blocks}))
        raise ValueError(f'есть находки уровня block: {rules}')
    card['status'] = 'approved'
    card['approved'] = {
        'by': by,
        'evidence': evidence,
        'date': today or date.today().isoformat(),
        'sha': content_sha(card),
    }
    return card


def is_approved(card):
    """Одобрена и sha одобрения совпадает с текущим содержимым: правка после
    одобрения снимает одобрение."""
    if not isinstance(card, dict) or card.get('status') != 'approved':
        return False
    approved = card.get('approved')
    if not isinstance(approved, dict) or not approved.get('sha'):
        return False
    return approved['sha'] == content_sha(card)


def gate(card_id='', no_meaning='', root=None):
    """Образец размножается только после разбора смысла, одобренного человеком (Никита и Max 05.11.2026).
    Возвращает поля для записи в партию: {'meaning': id} или {'no_meaning': причина}. Нет ни того, ни другого: ValueError."""
    reason = str(no_meaning or '').strip()
    if reason:
        return {'no_meaning': reason}
    card_id = str(card_id or '').strip()
    if not card_id:
        raise ValueError('Нет разбора смысла. Сначала factory.py meaning new, ответы на meaning ask, meaning approve. Потом --meaning <карточка>. '
                         'Обойти можно только с причиной: --no-meaning "почему".')
    card = next((c for c in load(root).get('cards') or [] if isinstance(c, dict) and c.get('id') == card_id), None)
    if card is None:
        raise ValueError(f'Нет карточки смысла {card_id}.')
    if not is_approved(card):
        raise ValueError(f'Карточка смысла {card_id} не одобрена человеком или менялась после одобрения: factory.py meaning approve {card_id}.')
    return {'meaning': card_id}


def set_answers(data, answers):
    """Ответы человека: doc_id → {verdict, note}. Форматы doc_id: <card>__read,
    <card>__q, <card>__<D>, <card>__<D>__<rev>. В card['answers'][ключ] кладётся
    {verdict, note}, ключ — часть после первого __. Возвращает
    {'saved': N, 'unknown': [doc_id, ...]}."""
    cards = data.get('cards') if isinstance(data.get('cards'), list) else []
    by_id = {}
    for card in cards:
        if isinstance(card, dict) and card.get('id') is not None:
            by_id[card['id']] = card
    saved = 0
    unknown = []
    for doc_id, value in (answers or {}).items():
        if not isinstance(doc_id, str) or '__' not in doc_id:
            unknown.append(doc_id)
            continue
        card_id, key = doc_id.split('__', 1)
        card = by_id.get(card_id)
        if card is None:
            unknown.append(doc_id)
            continue
        store = card.setdefault('answers', {})
        store[key] = dict(value) if isinstance(value, dict) else {'verdict': value}
        saved += 1
    return {'saved': saved, 'unknown': unknown}


# ---------------------------------------------------------------- кейсы и решения

def add_case(data, *, case_id, verdict, who, lines, ref_image, ref_text, why, defects,
             fix='', quote='', ours_image='', ours_text=''):
    """Пример разбора как в meaning_cases.json. verdict из bad/good/better/ok;
    defects — известные имена из data['defects']; why и who непустые; повтор
    case_id — ValueError."""
    if verdict not in VERDICTS:
        raise ValueError(f'verdict должен быть одним из {", ".join(VERDICTS)}: {verdict!r}')
    if _empty(who):
        raise ValueError('add_case: пустой who')
    if _empty(why):
        raise ValueError('add_case: пустой why')
    cases = data.get('cases') if isinstance(data.get('cases'), list) else []
    if any(isinstance(c, dict) and c.get('id') == case_id for c in cases):
        raise ValueError(f'кейс {case_id} уже есть')
    known = data.get('defects') if isinstance(data.get('defects'), dict) else {}
    unknown = [d for d in defects if d not in known]
    if unknown:
        raise ValueError('неизвестные дефекты: ' + ', '.join(unknown))
    case = {
        'id': case_id,
        'verdict': verdict,
        'who': who,
        'lines': str(lines or ''),
        'ref': {'image': str(ref_image or ''), 'text': str(ref_text or '')},
        'ours': {'image': str(ours_image or ''), 'text': str(ours_text or '')},
        'quote': str(quote or ''),
        'why': why,
        'defects': list(defects),
        'fix': str(fix or ''),
    }
    cases.append(case)
    data['cases'] = cases
    return case


def add_decision(data, question, answer, rule, today=None):
    """Новое решение Max: id следующий D<n>, все поля непустые."""
    for name, value in (('question', question), ('answer', answer), ('rule', rule)):
        if _empty(value):
            raise ValueError(f'add_decision: пустое поле {name}')
    decisions = data.get('decisions') if isinstance(data.get('decisions'), list) else []
    n = 0
    for decision in decisions:
        if isinstance(decision, dict) and isinstance(decision.get('id'), str):
            m = _DID_RE.fullmatch(decision['id'])
            if m:
                n = max(n, int(m.group(1)))
    decision = {
        'id': f'D{n + 1}',
        'date': today or date.today().isoformat(),
        'question': question,
        'answer': answer,
        'rule': rule,
    }
    decisions.append(decision)
    data['decisions'] = decisions
    return decision


# ---------------------------------------------------------------- черновик промпта

def _render_truth(root):
    """Поля what_it_is, free_step, paid_step, audience и not_true из product_truth.json."""
    truth = _read_json(root / 'presets' / 'product_truth.json') or {}
    parts = [str(truth.get(field) or '') for field in ('what_it_is', 'free_step',
                                                       'paid_step', 'audience')]
    not_true = truth.get('not_true') if isinstance(truth.get('not_true'), list) else []
    for item in not_true:
        parts.append('Не правда: ' + str(item))
    return '\n'.join(part for part in parts if part)


def _render_first_screens(root, geo=''):
    """first_screen из product_language.json: направление → вопрос и ответ.
    Если geo не пусто и среди стран есть не только US — worldwide first screens."""
    import dossier as DS
    lang = _read_json(root / 'presets' / 'product_language.json') or {}
    # Надо ли worldwide first screens?
    need_ww = False
    if geo:
        try:
            codes = DS.countries(geo)
        except Exception:
            codes = {'US'}
        if codes - {'US'}:
            need_ww = True
    if not need_ww:
        # старый код — byte-identical
        screens = lang.get('first_screen') if isinstance(lang.get('first_screen'), dict) else {}
        rows = []
        for d in DIRECTIONS:
            s = screens.get(d) if isinstance(screens.get(d), dict) else {}
            rows.append(f'{d}: вопрос «{s.get("question", "")}» — ответ «{s.get("answer", "")}»')
        return '\n'.join(rows)
    ww = lang.get('first_screen_ww')
    if not isinstance(ww, dict):
        # fallback — старый вывод
        screens = lang.get('first_screen') if isinstance(lang.get('first_screen'), dict) else {}
        rows = []
        for d in DIRECTIONS:
            s = screens.get(d) if isinstance(screens.get(d), dict) else {}
            rows.append(f'{d}: вопрос «{s.get("question", "")}» — ответ «{s.get("answer", "")}»')
        return '\n'.join(rows)
    rows = [f'Worldwide quiz {ww["quiz"]} — the first screen answers:']
    for d in DIRECTIONS:
        if d in ww.get('answers', {}):
            rows.append(f'{d}: ответ «{ww["answers"][d]}»')
        elif d in ww.get('none', []):
            rows.append(f'{d}: worldwide quiz has no answer for this')
    rows.append(ww.get('note', ''))
    return '\n'.join(rows)


def _render_chains(root):
    """Цепочка подводки из брифов CP: правило и звенья с примерами."""
    chains = _read_json(root / 'presets' / 'meaning_chains.json') or {}
    rows = [str(chains.get('rule') or '')]
    for step in chains.get('steps') or []:
        rows.append(f"{step.get('ru', '')}: " + ' / '.join(str(x) for x in step.get('examples') or []))
    return '\n'.join(r for r in rows if r)


def _render_facts(root):
    """Проверенные факты и живые вопросы из hot_questions.json."""
    hot = _read_json(root / 'presets' / 'hot_questions.json') or {}
    rows = [f"Факт: {x.get('claim', '')} ({x.get('source', '')})" for x in hot.get('facts') or []]
    for q in hot.get('questions') or []:
        rows.append(f"Живой вопрос ({q.get('d', '')}): {' '.join(q.get('rows') or [])} Ответ: {q.get('answer', '')}")
    return '\n'.join(rows)


def _render_voice(root):
    """Что реально продало: заходы из proven_voice.json и слова клиентов из product_language.json."""
    voice = _read_json(root / 'presets' / 'proven_voice.json') or {}
    rows = [f"{x.get('ru', '')}: " + ' / '.join(str(t) for t in x.get('lines') or []) for x in voice.get('patterns') or []]
    words = (_read_json(root / 'presets' / 'product_language.json') or {}).get('customer_words') or {}
    if words.get('pain'):
        rows.append('Слова клиентов: ' + ' / '.join(str(t) for t in words['pain']))
    return '\n'.join(rows)


def _render_cases(data, n_cases):
    """Первые n_cases примеров: вердикт, текст образца, наш текст, почему, как править."""
    cases = data.get('cases') if isinstance(data.get('cases'), list) else []
    rows = []
    for case in cases[:max(0, n_cases)]:
        ref = case.get('ref') if isinstance(case.get('ref'), dict) else {}
        ours = case.get('ours') if isinstance(case.get('ours'), dict) else {}
        rows.append(
            f"Пример (вердикт: {case.get('verdict', '')}, кто: {case.get('who', '')}): "
            f"образец — «{ref.get('text', '')}»; наш текст — «{ours.get('text', '')}». "
            f"Почему: {case.get('why', '')}. Как править: {case.get('fix', '')}.")
    return '\n'.join(rows)


def _render_defects(data):
    """Название ошибки, как узнать, как править из meaning_defects.json."""
    defects = data.get('defects') if isinstance(data.get('defects'), dict) else {}
    rows = []
    for name, d in defects.items():
        rows.append(f"{name} — {d.get('ru', '')}. Как узнать: {d.get('how_to_see', '')}. "
                    f"Как править: {d.get('how_to_fix', '')}.")
    return '\n'.join(rows)


def _render_banner(root):
    """Правила текста баннера для задания модели: presets/banner_rules.json, поле copy_rules_en и списки."""
    rules = banner_rules(root)
    rows = ['- ' + str(x) for x in rules.get('copy_rules_en') or []]
    rows.append('Words to turn into a goal or an action instead of using them: ' + ', '.join(rules.get('policy_risk_words') or []) + '.')
    rows.append('Hook types to name for each direction: ' + ', '.join(rules.get('hook_types') or []) + '.')
    rows.append('Motivations to name for each direction: ' + ', '.join(rules.get('motivations') or {}) + '.')
    for key, text in (rules.get('modes') or {}).items():
        rows.append(f'Mode {key}: {text}')
    return '\n'.join(rows)


def _render_decisions(data):
    """Поле rule каждого решения."""
    decisions = data.get('decisions') if isinstance(data.get('decisions'), list) else []
    rows = []
    for d in decisions:
        if isinstance(d, dict) and d.get('rule'):
            rows.append(f"{d.get('id', '')}: {d['rule']}")
    return '\n'.join(rows)


def draft_prompt(data, ref_text, root=None, n_cases=6, geo=''):
    """Черновик промпта разбора образца: presets/meaning_read.md с подстановкой
    {{REF_TEXT}}, {{CASES}}, {{DEFECTS}}, {{DECISIONS}}, {{TRUTH}}, {{FIRST_SCREENS}}, {{CHAINS}}, {{BANNER}}.
    Если geo не пусто, добавляет блок целевой аудитории."""
    root = _root(root)
    template = (root / 'presets' / 'meaning_read.md').read_text(encoding='utf-8')
    import dossier as DS
    # досье не читается или §19 сломана: задание не собирается молча без досье, ошибка уходит наверх (ревью 06.11.2026)
    block = DS.prompt_block()
    # на первой версии досье строки {{DOSSIER}} нет совсем: задание то же байт в байт
    template = template.replace('{{DOSSIER}}\n\n', block + '\n\n' if block else '').replace('{{DOSSIER}}', block)
    keys = (', `dossier` (the list of dossier ids behind this direction: one angle A…, one persona P…, the bundle L… if the direction '
            'has one, and every promise PR… behind a claim), `geo` (the audience: US for every line that promises removal; AU, CA or GB only without any removal promise)') if block else ''
    template = template.replace('{{DOSSIER_KEYS}}', keys)
    result = (template
              .replace('{{TRUTH}}', _render_truth(root))
              .replace('{{FIRST_SCREENS}}', _render_first_screens(root, geo))
              .replace('{{CHAINS}}', _render_chains(root))
              .replace('{{FACTS}}', _render_facts(root))
              .replace('{{VOICE}}', _render_voice(root))
              .replace('{{BANNER}}', _render_banner(root))
              .replace('{{DECISIONS}}', _render_decisions(data))
              .replace('{{DEFECTS}}', _render_defects(data))
              .replace('{{CASES}}', _render_cases(data, n_cases))
              .replace('{{REF_TEXT}}', str(ref_text or '')))
    if geo:
        result += ('\n\n## Target audience\n'
                   f'Every direction is for: {geo}. Write geo = "{geo}" in each direction. '
                   'Outside the US nothing is removed and nothing stops calls or texts (PR11): '
                   'talk about leaks, alerts, fake emails, sign-in warnings and the assistant.')
    return result


# ---------------------------------------------------------------- команды factory

def _guard(fn):
    """Обработчик команды: ValueError печатается одной строкой, код 2."""
    def wrapper(a):
        try:
            return fn(a)
        except ValueError as exc:
            print(str(exc))
            return 2
    return wrapper


def _data(a):
    root = getattr(a, 'root', None)
    return load(None if not root else root)


def _find_card(data, card_id):
    for card in data.get('cards', []):
        if isinstance(card, dict) and card.get('id') == card_id:
            return card
    raise ValueError(f'нет карточки {card_id}')


def cmd_list(a):
    data = _data(a)
    for card in data.get('cards', []):
        card_id = card.get('id') if isinstance(card, dict) else '?'
        status = card.get('status') if isinstance(card, dict) else ''
        dirs = {e.get('d') for e in card.get('directions', []) if isinstance(e, dict)}
        findings = check_card(card) if isinstance(card, dict) else []
        blocks = sum(1 for f in findings if f.get('level') == 'block')
        print(f'{card_id} · {status} · направлений: {len(dirs)} · находок: {len(findings)} (block {blocks})')
    return 0


def cmd_show(a):
    data = _data(a)
    card = _find_card(data, a.id)
    print(f'Карточка {card.get("id")} · №{card.get("num")} · {card.get("status")} · {card.get("title")}')
    print('Образец: ' + str(card.get('ref_text') or '—'))
    for field in THINK_FIELDS:
        print(f'{field}: ' + str(card.get(field) or '—'))
    print('must_keep: ' + '; '.join(card.get('must_keep') or []) or '—')
    print('ours: ' + str(card.get('ours') or '—'))
    for i, evidence in enumerate(card.get('evidence') or [], 1):
        print(f'evidence {i}: {evidence.get("claim")} — {evidence.get("source")}')
    for entry in card.get('directions') or []:
        d = entry.get('d')
        print(f'Направление {d}:')
        for field in DIR_FIELDS:
            value = entry.get(field)
            if value:
                print(f'  {field}: {value}')
        lines = entry.get('lines') or {}
        if lines:
            print(f"  lines: «{lines_text(lines)}»")
    for entry in card.get('not_taken') or []:
        print(f'Не взято {entry.get("d")}: {entry.get("why")}')
    if card.get('old'):
        print('Старое: ' + str(card.get('old')))
    if card.get('question'):
        print('Вопрос: ' + str(card.get('question')))
    return 0


def cmd_ask(a):
    data = _data(a)
    card = _find_card(data, a.id)
    questions = open_questions(card)
    if not questions:
        print(f'Вопросов к человеку нет: {a.id} отвечена.')
        return 0
    print(f'Вопросы по {a.id}:')
    for question in questions:
        print('  — ' + question)
    return 0


def cmd_new(a):
    data = _data(a)
    card = new_card(data, a.id, a.image, a.text, getattr(a, 'title', ''))
    data.setdefault('cards', []).append(card)
    save(data, getattr(a, 'root', None) or None)
    print(f'Карточка {a.id} создана, №{card["num"]}. Дальше: meaning ask {a.id}')
    return 0


def cmd_check(a):
    data = _data(a)
    if a.id:
        card = _find_card(data, a.id)
        card_id = card.get('id')
        findings = []
        for finding in check_card(card) + lint_card(card, getattr(a, 'root', None) or None):
            finding = dict(finding)
            base = finding.get('where') or ''
            finding['where'] = f'{card_id}.{base}' if base else card_id
            findings.append(finding)
    else:
        findings = check_all(data)
        for card in data.get('cards') or []:
            for finding in lint_card(card, getattr(a, 'root', None) or None):
                finding = dict(finding)
                finding['where'] = str(card.get('id')) + '.' + str(finding.get('where') or '')
                findings.append(finding)
    blocks = [f for f in findings if f.get('level') == 'block']
    warns = [f for f in findings if f.get('level') == 'warn']
    if not findings:
        print('Находок нет.')
        return 0
    for finding in findings:
        where = f'[{finding.get("where")}] ' if finding.get('where') else ''
        print(f'{finding.get("level")}: {finding.get("rule")} {where}— {finding.get("text")}')
    print(f'block: {len(blocks)}, warn: {len(warns)}.')
    return 1 if blocks else 0


def cmd_approve(a):
    data = _data(a)
    card = approve(data, a.id, a.by, a.evidence)
    save(data, getattr(a, 'root', None) or None)
    print(f'Карточка {a.id} одобрена ({card["approved"]["date"]}, {card["approved"]["by"]}).')
    return 0


def cmd_defects(a):
    data = _data(a)
    defects = data.get('defects') if isinstance(data.get('defects'), dict) else {}
    if not defects:
        print('Словарь дефектов пуст.')
        return 0
    for name, d in sorted(defects.items()):
        print(f'{name} — {d.get("ru", "")}')
        if d.get('how_to_see'):
            print(f'  Как узнать: {d.get("how_to_see")}')
        if d.get('how_to_fix'):
            print(f'  Как править: {d.get("how_to_fix")}')
    return 0


def cmd_cases(a):
    data = _data(a)
    cases = data.get('cases') if isinstance(data.get('cases'), list) else []
    if not cases:
        print('Кейсов нет.')
        return 0
    for case in cases:
        print(f'{case.get("id")} · {case.get("verdict")} · {case.get("who", "")}')
        if case.get('why'):
            print('  Почему: ' + str(case.get('why')))
    return 0


def cmd_case_add(a):
    data = _data(a)
    defects = [d.strip() for d in str(a.defects).split(',') if d.strip()]
    case = add_case(data, case_id=a.id, verdict=a.verdict, who=a.who, lines=a.lines,
                    ref_image=a.ref_image, ref_text=a.ref_text, why=a.why, defects=defects,
                    fix=a.fix, quote=a.quote, ours_image=a.ours_image, ours_text=a.ours_text)
    save(data, getattr(a, 'root', None) or None)
    print(f'Кейс {case["id"]} добавлен (вердикт: {case["verdict"]}).')
    return 0


def cmd_decide(a):
    data = _data(a)
    decision = add_decision(data, a.question, a.answer, a.rule)
    save(data, getattr(a, 'root', None) or None)
    print(f'Решение {decision["id"]} записано ({decision["date"]}).')
    return 0


def cmd_answers(a):
    data = _data(a)
    payload = json.loads(Path(a.file).read_text(encoding='utf-8'))
    result = set_answers(data, payload)
    save(data, getattr(a, 'root', None) or None)
    print(f'Сохранено ответов: {result["saved"]}.')
    if result['unknown']:
        print('Неизвестные документы: ' + ', '.join(str(x) for x in result['unknown']))
    return 0


def cmd_prompt(a):
    data = _data(a)
    text = draft_prompt(data, a.text, root=getattr(a, 'root', None) or None, n_cases=6)
    if getattr(a, 'out', ''):
        Path(a.out).write_text(text, encoding='utf-8', newline='\n')
        print(f'Черновик промпта: {a.out}')
    else:
        print(text)
    return 0


def hot_questions(root=None):
    """Живые вопросы по матрице из presets/hot_questions.json: вопрос, краткий ответ, источник."""
    data = _read_json(_root(root) / 'presets' / 'hot_questions.json') or {}
    return data.get('questions') or []


DRAFT_MODEL = 'anthropic/claude-sonnet-5.5'  # слепая проверка 05.11: 6 из 6 верных чтений, около $0,03; дешёвая модель в 5 из 8 вернула пустой ответ
TRUTH_MODEL = 'deepseek/deepseek-v4-flash'


def draft_findings(answer, *, geo='', rules=None, truth=None, root=None) -> list:
    """Findings in a model draft that the writer can fix itself. answer: the draft JSON (dict with 'directions').
    1) check_banner on a pseudo card {'ref_market','mode','ref_hook','directions'} taken from the answer, kept only if rule in REPAIR_RULES;
    1b) card-level check_card + lint_card on the pseudo card filled with the answer's thinking/dossier fields, kept only if rule in CARD_REPAIR_RULES;
    2) for each direction and each string value of its 'lines': dossier.promise_findings(text, entry_geo) with level 'block' →
       {'level':'block','rule': f['rule'], 'where': d+'.lines', 'text': f"{d}: «{f['text']}» — {f['fix']}"}; entry_geo = entry['geo'] or geo;
       if dossier raises OSError or ValueError, skip this part;
    3) plus every item of `truth` (a list of findings from truth_check) as is.
    Returns a list of {level, rule, where, text}; [] when the answer has no directions."""
    if not isinstance(answer, dict) or not isinstance(answer.get('directions'), list):
        return []
    entries = answer['directions']
    # 1) check_banner rules in REPAIR_RULES
    pseudo_card = {
        'ref_market': answer.get('ref_market', 'other'),
        'mode': answer.get('mode', 'A'),
        'ref_hook': answer.get('ref_hook', ''),
        'directions': entries,
    }
    raw = check_banner(pseudo_card, rules=rules)
    out = [f for f in raw if f.get('rule') in REPAIR_RULES]
    # 1b) card-level blocks the writer can fix itself (number rules, dossier claim/link rules)
    full = dict(pseudo_card)
    for key in list(THINK_FIELDS) + ['must_keep', 'not_taken', 'evidence', 'copy_roles']:
        if key in answer:
            full[key] = answer[key]
    try:
        extra = check_card(full) + lint_card(full, root)
    except Exception:  # the lint module may be missing in a copy: the draft must still work
        extra = []
    seen = {(f.get('rule'), f.get('where')) for f in out}
    for f in extra:
        key = (f.get('rule'), f.get('where'))
        if f.get('rule') in CARD_REPAIR_RULES and key not in seen:
            out.append(f)
            seen.add(key)
    # 2) promise_findings per direction
    import dossier as DS
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        d = str(entry.get('d') or '?')
        lines = entry.get('lines')
        if not isinstance(lines, dict):
            continue
        entry_geo = entry.get('geo') or geo
        for key, value in lines.items():
            if not isinstance(value, str) or not value.strip():
                continue
            try:
                finds = DS.promise_findings(value, entry_geo)
            except (OSError, ValueError):
                continue
            for f in finds:
                if f.get('level') == 'block':
                    out.append({'level': 'block', 'rule': f['rule'], 'where': f'{d}.lines',
                                'text': f"{d}: «{f['text']}» — {f['fix']}"})
    # 3) truth items
    if truth:
        out.extend(truth)
    return out


# Вес замечания при выборе исправленного черновика — по шкале Max (RUBRIC_v2): то, из-за чего судья срезает до 3
# (ситуация не развёрнута, непонятно кто), весит 5; конец истории и мост — 3; длина и прочее — 1; block — 10 (09.11.2026:
# при «все warn по 1» исправление, которое вернуло вред, но добавило слово, отбраковывалось, и оставался черновик с потолком 3).
REPAIR_WEIGHTS = {'harm_missing': 5, 'no_person': 5, 'they_unanchored': 5,
                  'it_unanchored': 3, 'bridge_missing': 3, 'result_missing': 3, 'brand_unnamed': 3, 'scene_mood': 3,
                  'email_unnamed': 2, 'chain_jump': 2, 'truth_hedge': 2}


def repair_weight(findings) -> int:
    """10 per block; a warn weighs REPAIR_WEIGHTS[rule] (default 1)."""
    return sum(10 if f.get('level') == 'block' else REPAIR_WEIGHTS.get(f.get('rule'), 1)
               for f in findings if f.get('level') in ('block', 'warn'))


def repair_prompt(answer, findings, *, root=None, geo='') -> str:
    """The repair task for the writer model (English). Order:
    1. "You wrote the JSON answer below for a reference ad. A checker found problems in some directions. Fix exactly these problems and keep everything else as it is: the same keys, the same directions, the same thinking fields. Change a direction's lines, story, scene, hook_type or motivation only where a finding points. Return the whole JSON object and nothing else."
    2. "## How to fix" — one line "- <rule>: <hint>" per DISTINCT rule present in findings, in order of first appearance; a rule that starts with
       'promise' uses REPAIR_HINTS['promise'], a rule that starts with 'truth' uses REPAIR_HINTS['truth']; placeholders filled from banner_rules(root)
       (limits hook_max, sub_max, cta_max; ', '.join(hook_types); ', '.join(motivations keys)). Rules without a hint get no line.
    3. "## Rules that stay" — four fixed lines [...]
    4. "## Product truth" — [...]
    5. "## Findings" — [...]
    6. "## Your answer" — json.dumps(answer, ...)
    """
    rules = banner_rules(root)
    limits = rules.get('limits') or {}
    hook_max = limits.get('hook_max', 12)
    sub_max = limits.get('sub_max', 12)
    cta_max = limits.get('cta_max', 3)
    types = ', '.join(rules.get('hook_types') or [])
    motivations = ', '.join(rules.get('motivations') or {})

    lines = [
        "You wrote the JSON answer below for a reference ad. A checker found problems in some directions. "
        "Fix exactly these problems and keep everything else as it is: the same keys, the same directions, the same thinking fields. "
        "Change a direction's lines, story, scene, hook_type or motivation only where a finding points. "
        "Return the whole JSON object and nothing else.",
        "",
        "## How to fix",
    ]
    seen_rules = []
    for f in findings:
        rule = f.get('rule', '')
        if rule in seen_rules:
            continue
        seen_rules.append(rule)
        if rule.startswith('promise'):
            hint = REPAIR_HINTS.get('promise', '')
        elif rule.startswith('truth'):
            hint = REPAIR_HINTS.get('truth', '')
        else:
            hint = REPAIR_HINTS.get(rule, '')
        if hint:
            filled = hint.format(hook_max=hook_max, sub_max=sub_max, cta_max=cta_max, types=types, motivations=motivations)
            lines.append(f"- {rule}: {filled}")

    lines.extend([
        "",
        "## Rules that stay",
        f"- Big text (hook + subtext + body): aim for 12 words, never more than 18. Hook at most {hook_max} words, subtext at most {sub_max}, button at most {cta_max}.",
        "- The word free only on the button. Plain words, 6th to 8th grade.",
        "- Tell a whole story: the moment with its harm, then PersProtect by name and the one thing it did, then what changed for the person. Never copy example lines word for word.",
        "- Outside the US nothing is removed and nothing stops calls or texts (PR11).",
        "- The ad is the person's story, not a manual: never paste an explanation of the product into the lines (like 'the check looks at an email only').",
        "- Read the big text once as a tired 65-year-old who sees nothing else: every it, they or this points to a word on the ad, and the result names what the person did ('I changed my password', not 'I fixed it').",
    ])
    if geo:
        lines.append(f"- Every direction is for: {geo}. Keep geo = \"{geo}\" in each direction.")

    # 4. Product truth + Promise table
    import dossier as DS
    try:
        product_truth = '\n'.join(DS._subsections(25, ('25.1', '25.2', '25.3'), DS.text()))
    except (OSError, ValueError):
        product_truth = ''
    lines.extend([
        "",
        "## Product truth",
        product_truth,
        "",
        "## Promise table",
    ])
    try:
        promise_lines = DS.promises()
    except (OSError, ValueError):
        promise_lines = []
    for r in promise_lines:
        lines.append(f"{r['id']} ({r['status']}; {r['countries']}): {r['say']} Reality: {r['reality']}")

    # 5. Findings
    lines.extend([
        "",
        "## Findings",
    ])
    for f in findings:
        where = f.get('where', '')
        rule = f.get('rule', '')
        text = f.get('text', '')
        lines.append(f"- [{where}] {rule}: {text}")

    # 6. Your answer
    lines.extend([
        "",
        "## Your answer",
        json.dumps(answer, ensure_ascii=False, indent=1),
    ])
    return '\n'.join(lines)


def repair(answer, findings, *, model=DRAFT_MODEL, max_cost=0.05, root=None, run=None, geo='', card_id=''):
    """One repair call. run: the same callable signature as reference_vision.run (default: import reference_vision as V; V.run).
    Calls run(repair_prompt(...), [], model=model, state=_root(root) / 'state', kind='meaning_repair', ref_id=card_id or 'draft', max_cost=max_cost).
    Returns (new_answer, cost): new_answer is result['json'] when it is a dict with a list 'directions', else None; cost = float(result.get('cost') or 0)."""
    import reference_vision as V
    call = run or V.run
    prompt = repair_prompt(answer, findings, root=root, geo=geo)
    result = call(prompt, [], model=model, state=_root(root) / 'state', kind='meaning_repair', ref_id=card_id or 'draft', max_cost=max_cost)
    new = result.get('json') if isinstance(result, dict) else None
    if isinstance(new, dict) and isinstance(new.get('directions'), list):
        return (new, float(result.get('cost') or 0))
    return (None, float(result.get('cost') or 0))


def autolink_claims(answer):
    """A copy of the draft answer where every direction gets the PR ids that check_dossier says its lines claim but its `dossier`
    list lacks (rule 'dossier_claim_unlinked'; the ids are the PR\\d+ tokens in the finding text, the direction is where.split('.')[0]).
    Returns (new_answer, added) where added = {d: [ids added, in order]}; the input is never modified. If check_dossier raises or the
    answer has no list 'directions', returns (copy, {})."""
    import copy
    if not isinstance(answer, dict) or not isinstance(answer.get('directions'), list):
        return (copy.deepcopy(answer), {})
    pseudo = {
        'ref_market': answer.get('ref_market', 'other'),
        'mode': answer.get('mode', 'A'),
        'ref_hook': answer.get('ref_hook', ''),
        'directions': answer['directions'],
    }
    try:
        findings = check_dossier(pseudo)
    except Exception:
        return (copy.deepcopy(answer), {})
    added = {}
    to_update = {}  # direction d -> set of ids to add
    for f in findings:
        if f.get('rule') != 'dossier_claim_unlinked':
            continue
        d = f.get('where', '').split('.')[0]
        ids = re.findall(r'\bPR\d+\b', f.get('text', ''))
        if not ids:
            continue
        to_update.setdefault(d, set()).update(ids)
    if not to_update:
        return (copy.deepcopy(answer), {})
    new_answer = copy.deepcopy(answer)
    for entry in new_answer.get('directions', []):
        if not isinstance(entry, dict):
            continue
        d = str(entry.get('d') or '')
        ids = to_update.get(d)
        if not ids:
            continue
        dossier = entry.get('dossier')
        if not isinstance(dossier, list):
            dossier = []
            entry['dossier'] = dossier
        for pid in sorted(ids):
            if pid not in dossier:
                dossier.append(pid)
                added.setdefault(d, []).append(pid)
    return (new_answer, added)


def self_repair(answer, *, geo='', rounds=2, model=DRAFT_MODEL, root=None, run=None, truth_run=None, use_truth=True, card_id=''):
    """Up to `rounds` repair rounds on a draft answer. Returns (answer, audit) where audit =
    {'before': [rules], 'after': [rules], 'kept': 'none'|'first'|'repaired', 'cost': float, 'rounds': int, 'note': str}.
    Round loop: findings of the current best answer (draft_findings with truth when use_truth, as draft does today, including the 90 s
    truth timeout when truth_run is None); stop when there are none; repair(current, findings, ...); a new answer is kept only if
    repair_weight(new findings) < repair_weight(current findings), otherwise stop. 'kept' is 'none' when the first findings were empty,
    'repaired' when at least one round was kept, else 'first'. Exceptions from repair → stop, note 'repair_error: <Type>'; from the
    truth check → [] and note 'truth_error: <Type>' (as today)."""
    import reference_vision as V
    call = run or V.run
    _truth_run = truth_run
    note = ''
    # self-repair: add missing PR ids to dossier before any findings
    answer, _ = autolink_claims(answer)
    if use_truth and _truth_run is None:
        import functools
        cfg = V.load_config()
        vis = dict(cfg.get('vision', cfg), timeout_s=90)
        _truth_run = functools.partial(V.run, config=dict(cfg, vision=vis))

    def truth_of(ans):
        nonlocal note
        if not use_truth:
            return []
        try:
            return truth_check({'id': card_id or 'draft', 'directions': ans.get('directions')}, root=root, run=_truth_run)
        except Exception as exc:
            note = f'truth_error: {type(exc).__name__}'
            return []

    best = answer
    best_findings = draft_findings(best, geo=geo, truth=truth_of(best), root=root)
    first_findings = best_findings  # «до» — те же находки, по которым шёл первый раунд (без второго вызова проверки правды)
    if not best_findings:
        audit = {'before': [], 'after': [], 'kept': 'none', 'cost': 0.0, 'rounds': 0, 'note': note}
        return (best, audit)

    total_cost = 0.0
    round_n = 0
    kept = 'first'
    for round_n in range(1, rounds + 1):
        try:
            new_answer, repair_cost = repair(best, best_findings, model=model, root=root, run=call, geo=geo, card_id=card_id)
        except Exception as exc:
            note = (note + '; ' if note else '') + f'repair_error: {type(exc).__name__}'
            break
        total_cost += repair_cost
        if new_answer is None:
            break
        # self-repair the new answer's dossier before computing its findings
        new_answer, _ = autolink_claims(new_answer)
        new_findings = draft_findings(new_answer, geo=geo, truth=truth_of(new_answer), root=root)
        if not new_findings:
            # perfect
            best = new_answer
            best_findings = new_findings
            kept = 'repaired'
            break
        if repair_weight(new_findings) < repair_weight(best_findings):
            best = new_answer
            best_findings = new_findings
            kept = 'repaired'
        else:
            break

    audit = {'before': [f['rule'] for f in first_findings],
             'after': [f['rule'] for f in best_findings],
             'kept': kept, 'cost': total_cost, 'rounds': round_n, 'note': note}
    return (best, audit)


def draft(data, image, text, *, card_id='', model=DRAFT_MODEL, max_cost=0.1, root=None, run=None, n_cases=16, geo='', repair_rounds=2, truth_run=None, use_truth=True):
    """Черновик разбора моделью по картинке и тексту образца. Только подсказка человеку: карточку не меняет.
    Если repair_rounds > 0, после первого ответа модель сама исправляет найденные проверками проблемы."""
    import reference_vision as V
    prompt = draft_prompt(data, text, root=root, n_cases=n_cases, geo=geo)
    call = run or V.run
    result = call(prompt, [str(image)], model=model, state=_root(root) / 'state', kind='meaning', ref_id=card_id or 'draft', max_cost=max_cost)
    answer = result.get('json') if isinstance(result, dict) else None

    if repair_rounds == 0 or not isinstance(answer, dict) or not isinstance(answer.get('directions'), list):
        return result

    # Use self_repair for the given number of rounds
    new_answer, audit = self_repair(answer, geo=geo, rounds=repair_rounds, model=model, root=root, run=call,
                                     truth_run=truth_run, use_truth=use_truth, card_id=card_id)
    result['json'] = new_answer
    result['repair'] = audit
    result['cost'] = float(result.get('cost') or 0) + audit['cost']
    return result


def cmd_draft(a):
    data = _data(a)
    result = draft(data, a.image, a.text, card_id=a.id, model=a.model, max_cost=a.max_cost,
                   root=getattr(a, 'root', None) or None, geo=getattr(a, 'geo', ''),
                   repair_rounds=0 if getattr(a, 'no_repair', False) else getattr(a, 'repair_rounds', 2))
    answer = result.get('json') if isinstance(result, dict) else None
    print(json.dumps(answer, ensure_ascii=False, indent=1))
    print(f"Модель: {result.get('model')}, цена ${float(result.get('cost') or 0):.3f}. Это черновик: решает человек.")
    repair_info = result.get('repair')
    if repair_info:
        level = repair_info.get('kept', '')
        note = repair_info.get('note', '')
        if level == 'none':
            print('Самопроверка: замечаний нет.')
        else:
            before = repair_info.get('before', [])
            after = repair_info.get('after', [])
            def fmt(rules_list):
                if not rules_list:
                    return 'нет'
                counts = {}
                order = []
                for r in rules_list:
                    if r not in counts:
                        counts[r] = 0
                        order.append(r)
                    counts[r] += 1
                parts = []
                for r in order:
                    c = counts[r]
                    parts.append(r if c == 1 else f'{r} ×{c}')
                return ', '.join(parts)
            b_str = fmt(before)
            a_str = fmt(after)
            if level == 'repaired':
                verdict = 'взят исправленный вариант'
            else:
                verdict = 'исправление не лучше, оставлен первый вариант'
            line = f'Самопроверка: до — {b_str}; после — {a_str}; {verdict}.'
            if repair_info.get('rounds', 1) > 1:
                line = line.rstrip('.') + f' (раундов: {repair_info["rounds"]}).'
            if note:
                line = line.rstrip('.') + f' ({note}).'
            print(line)
    return 0


def truth_prompt(items) -> str:
    """items: list of dicts {'key': str, 'geo': str, 'text': str}. Returns the prompt: product truth + items + answer format."""
    import dossier as DS
    try:
        product_truth = '\n'.join(DS._subsections(25, ('25.1', '25.2', '25.3'), DS.text()))
    except (OSError, ValueError):
        product_truth = ''
    try:
        promise_lines = DS.promises()
    except (OSError, ValueError):
        promise_lines = []
    lines = [
        "You check ad copy for PersProtect against the product truth below. Judge only claims about what PersProtect does or what will happen thanks to it; a person's own story ('I blocked number after number') is not a claim.",
        "",
        "## Product truth",
        product_truth,
        "",
        "## Promise table",
    ]
    for r in promise_lines:
        lines.append(f"{r['id']} ({r['status']}; {r['countries']}): {r['say']} Reality: {r['reality']}")
    lines.extend([
        "",
        "Outside the US (any geo that is not only US) nothing stops or blocks calls or texts and nothing is removed.",
        "Features that do not exist anywhere: recovering stolen data, credit locks or freezes, watching bank accounts, scanning phones for spyware, reading the body of emails.",
        "",
        "## Items",
    ])
    for item in items:
        lines.append(f"[{item['key']}] geo={item['geo']}: {item['text']}")
    lines.extend([
        "",
        'Return JSON: {"items": [{"key": "...", "verdict": "true"|"false"|"hedge"|"no_claim", "pr": "PR.."|"", "why": "one short sentence"}]} with exactly one entry per item key.',
    ])
    return '\n'.join(lines)


def truth_check(card, *, model=TRUTH_MODEL, max_cost=0.05, root=None, run=None) -> list:
    """Build items from card directions, call model, return findings (card unchanged)."""
    items = []
    for entry in (card.get('directions') or []):
        if not isinstance(entry, dict):
            continue
        lines = entry.get('lines')
        if not isinstance(lines, dict) or not lines:
            continue
        key = str(entry.get('rev') or entry.get('d', ''))  # rev уникален в партии: у b5_chat пять записей SC
        geo = str(entry.get('geo') or '')
        text = ' / '.join(v for v in lines.values() if isinstance(v, str))
        items.append({'key': key, 'geo': geo, 'text': text})
    if not items:
        return []
    if run is None:
        import reference_vision as V
        call = V.run
    else:
        call = run
    result = call(truth_prompt(items), [], model=model, state=_root(root) / 'state', kind='truth', ref_id=str(card.get('id') or 'card'), max_cost=max_cost)
    answer = result.get('json') if isinstance(result, dict) else None
    answer_items = (answer or {}).get('items') if isinstance(answer, dict) else None
    findings = []
    answered = set()
    for ai in (answer_items or []):
        if not isinstance(ai, dict):
            continue
        ak = ai.get('key', '')
        if not ak:
            continue
        answered.add(ak)
        verdict = ai.get('verdict', '')
        why = ai.get('why', '')
        pr = ai.get('pr', '')
        if verdict == 'false':
            findings.append({'level': 'block', 'rule': 'truth_false', 'where': ak + '.lines', 'text': f"{ak}: {why} ({pr})"})
        elif verdict == 'hedge':
            findings.append({'level': 'warn', 'rule': 'truth_hedge', 'where': ak + '.lines', 'text': f"{ak}: {why} ({pr})"})
    for item in items:
        if item['key'] not in answered:
            findings.append({'level': 'warn', 'rule': 'truth_unchecked', 'where': item['key'] + '.lines', 'text': f"{item['key']}: модель не ответила по этим строкам"})
    return findings


def cmd_truth(a):
    data = _data(a)
    card = _find_card(data, a.id)
    findings = truth_check(card, model=a.model, max_cost=a.max_cost, root=getattr(a, 'root', None) or None)
    n_block = 0
    n_warn = 0
    for f in findings:
        level = f.get('level', '')
        rule = f.get('rule', '')
        where = f.get('where', '')
        text = f.get('text', '')
        print(f"{level}: {rule} [{where}] — {text}")
        if level == 'block':
            n_block += 1
        elif level == 'warn':
            n_warn += 1
    print(f"block: {n_block}, warn: {n_warn}.")
    return 1 if n_block else 0


def cmd_table(a):
    """Партия по форме навыка banner-copy: текстом или в CSV для таблицы (от 25 баннеров)."""
    rows = banner_rows(_data(a))
    out = getattr(a, 'out', '')
    if out:
        import csv
        with open(out, 'w', encoding='utf-8-sig', newline='') as fh:
            w = csv.writer(fh)
            w.writerow(['ID', 'Направление', 'Месседж-группа', 'Режим', 'Тип хука', 'Мотивация', 'HOOK', 'SUBTEXT', 'CTA', 'Слов', 'Чек-флаги'])
            for r in rows:
                w.writerow([r['id'], r['direction'], r['group'], r['mode'], r['hook_type'], r['motivation'], r['hook'], r['sub'], r['cta'], r['words'], r['flags']])
        print(f'Таблица: {out}, креативов {len(rows)}.')
        return 0
    for r in rows:
        print(f"BANNER {r['n']} — {r['hook_type']} · {r['motivation']} · {r['direction']} · режим {r['mode']} · {r['id']}")
        print('HOOK: ' + r['hook'])
        print('SUBTEXT: ' + r['sub'])
        print('CTA: ' + r['cta'])
        print(f"Слов: {r['words']}" + (f" · флаги: {r['flags']}" if r['flags'] else ''))
        print()
    if len(rows) >= 25:
        print(f'Баннеров {len(rows)}: от 25 удобнее таблицей: factory.py meaning table --out banners.csv')
    return 0


def cmd_hot(a):
    want = str(getattr(a, 'direction', '') or '')
    rows = [q for q in hot_questions(getattr(a, 'root', None) or None) if not want or q.get('d') == want]
    if not rows:
        print('Живых вопросов нет.')
        return 0
    for q in rows:
        print(f"{q.get('d')} · {' '.join(q.get('rows') or [])} · {q.get('answer')} · кнопка: {q.get('cta')}")
        print(f"   спор: {q.get('dispute')}")
        for ev in q.get('evidence') or []:
            print(f"   источник: {ev.get('source')} {ev.get('url') or ''}".rstrip())
    return 0


def register(sp):
    """Подпарсер `meaning` и его подкоманды (вызывает factory.py из build_parser)."""
    p = sp.add_parser('meaning',
                      help='смысл образца до отрисовки: почему у них такой текст, что у нас такое же, проверки, одобрение')
    p.add_argument('--root', default='', help='папка с presets/ (по умолчанию рядом с meaning.py)')
    actions = p.add_subparsers(dest='meaning_action', required=True)

    q = actions.add_parser('list', help='список карточек: id, статус, число направлений, число находок')
    q.set_defaults(fn=_guard(cmd_list))

    q = actions.add_parser('show', help='показать карточку целиком')
    q.add_argument('id', help='id карточки')
    q.set_defaults(fn=_guard(cmd_show))

    q = actions.add_parser('ask', help='вопросы к человеку по пустым местам карточки')
    q.add_argument('id', help='id карточки')
    q.set_defaults(fn=_guard(cmd_ask))

    q = actions.add_parser('new', help='новая карточка-разбор')
    q.add_argument('id', help='id карточки, только a-z 0-9 и подчёркивание')
    q.add_argument('--image', required=True, help='путь к файлу образца')
    q.add_argument('--text', required=True, help='текст образца (что читается на картинке)')
    q.add_argument('--title', default='', help='краткое название карточки')
    q.set_defaults(fn=_guard(cmd_new))

    q = actions.add_parser('draft', help='черновик разбора моделью по картинке образца, цена около $0,03; карточку не меняет')
    q.add_argument('id', help='имя образца для журнала расходов')
    q.add_argument('--image', required=True, help='путь к картинке образца')
    q.add_argument('--text', required=True, help='слова на образце')
    q.add_argument('--model', default=DRAFT_MODEL, help='модель OpenRouter')
    q.add_argument('--max-cost', type=float, default=0.1, help='лимит расхода на прогон, $')
    q.add_argument('--geo', default='', help='для какой аудитории писать: US, WW (весь мир без США), GB, AU, CA')
    q.add_argument('--repair-rounds', type=int, default=2, help='сколько раз модель исправляет свой черновик (0 — ни разу)')
    q.add_argument('--no-repair', action='store_true', help='без самопроверки: модель не исправляет свой черновик по замечаниям проверок')
    q.set_defaults(fn=_guard(cmd_draft))

    q = actions.add_parser('truth', help='проверка обещаний карточки моделью по правде о продукте (§25, §19), около $0,002; карточку не меняет')
    q.add_argument('id', help='id карточки')
    q.add_argument('--model', default=TRUTH_MODEL, help='модель OpenRouter')
    q.add_argument('--max-cost', type=float, default=0.05, help='лимит расхода, $')
    q.set_defaults(fn=_guard(cmd_truth))

    q = actions.add_parser('hot', help='живые вопросы по матрице: о чём спорят, краткий ответ, источник')
    q.add_argument('--direction', default='', choices=[''] + list(DIRECTIONS), help='только это направление')
    q.set_defaults(fn=_guard(cmd_hot))

    q = actions.add_parser('check', help='проверка правил: код 1, если есть block; warn код не меняет')
    q.add_argument('id', nargs='?', help='id карточки; без него — все карточки')
    q.set_defaults(fn=_guard(cmd_check))

    q = actions.add_parser('table', help='вся партия по форме навыка banner-copy: хук, подтекст, кнопка, тип хука, мотивация, число слов, флаги')
    q.add_argument('--out', default='', help='файл CSV для таблицы (иначе текст в консоль)')
    q.set_defaults(fn=_guard(cmd_table))

    q = actions.add_parser('approve', help='одобрить карточку после проверок')
    q.add_argument('id', help='id карточки')
    q.add_argument('--by', required=True, help='кто одобрил')
    q.add_argument('--evidence', required=True, help='слова человека, основание одобрения')
    q.set_defaults(fn=_guard(cmd_approve))

    q = actions.add_parser('defects', help='словарь ошибок смысла: название, как узнать, как править')
    q.set_defaults(fn=_guard(cmd_defects))

    q = actions.add_parser('cases', help='примеры «это хорошо, это плохо и почему»')
    q.set_defaults(fn=_guard(cmd_cases))

    q = actions.add_parser('case-add', help='добавить пример разбора')
    q.add_argument('id', help='id кейса')
    q.add_argument('--verdict', required=True, choices=list(VERDICTS),
                   help='bad, good, better или ok')
    q.add_argument('--who', required=True, help='кто сказал')
    q.add_argument('--lines', required=True, help='где это в разборе (страницы/строки)')
    q.add_argument('--ref-image', required=True, help='путь к образцу')
    q.add_argument('--ref-text', required=True, help='текст образца')
    q.add_argument('--why', required=True, help='почему это хорошо или плохо')
    q.add_argument('--defects', required=True, help='имена ошибок через запятую, из словаря defects')
    q.add_argument('--fix', default='', help='как править')
    q.add_argument('--quote', default='', help='дословные слова человека')
    q.add_argument('--ours-image', default='', help='путь к нашей версии')
    q.add_argument('--ours-text', default='', help='текст нашей версии')
    q.set_defaults(fn=_guard(cmd_case_add))

    q = actions.add_parser('decide', help='записать решение Max: новое дописывается, старое не трогается')
    q.add_argument('--question', required=True, help='вопрос, на который отвечает решение')
    q.add_argument('--answer', required=True, help='ответ словами Max')
    q.add_argument('--rule', required=True, help='правило для завода')
    q.set_defaults(fn=_guard(cmd_decide))

    q = actions.add_parser('answers', help='записать ответы человека: doc_id → вердикт и заметка')
    q.add_argument('--file', required=True, help='JSON: {doc_id: {verdict, note}}')
    q.set_defaults(fn=_guard(cmd_answers))

    q = actions.add_parser('prompt', help='собрать черновик промпта разбора образца')
    q.add_argument('--text', required=True, help='текст образца (что читается на картинке)')
    q.add_argument('--out', default='', help='файл, куда записать промпт (иначе в консоль)')
    q.set_defaults(fn=_guard(cmd_prompt))
    return p