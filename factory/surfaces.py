"""Lesson 5 — text on a surface. Catalogue-driven plans; the only advertising copy is one bank hook.

Routes: `generated` (surface and text in one picture; model text, exact OCR afterwards) and `overlay`
(a textless plate plus the local Chromium overlay of wave 41, planned as a real wave-41 `static_formats` batch).
Surface prose — catalogue or human-authored — is staging text that reaches the generator, so no surface item is
trusted by the compiler alone: before any send Max reads the exact prompts (`surface review`), the review is
recorded in the state ledger, and the executors re-check ledger and draft registry at send time. Policy (which
surfaces need Max's decision, which ratios exist) lives in code, not in the editable catalogue prose.
Nothing here spends: `gen` still needs `--confirm-images` / `--confirm-credits`.
"""
from copy import deepcopy
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import sys

from core import HERE, read_json, write_json, state_lock, load_registry, now_iso, unattended
from lesson_models import digest
from surfaces_policy import SCENE_SHA256

CATALOGUE = HERE / 'presets/surfaces.json'
AGENT = re.compile(r'claude|codex|agent|assistant|hermes|бот|агент', re.I)
STEPS = ('product', 'audience', 'message', 'surfaces', 'mood', 'material', 'ratio', 'constraints')
PEOPLE = ('none', 'hand_only', 'body', 'face')
STATUSES = ('active', 'needs_max_decision', 'draft')
from static_ratios import ALL as _ALL_RATIOS
RATIOS = tuple(_ALL_RATIOS)              # 1:1, 4:5, 9:16 + 2:3, 16:9 (Max 19.10.2026); not a catalogue setting
# Policy is code: which catalogue surfaces need a dated Max decision, and which may legitimately describe bodies or interfaces.
POLICY = {'face_skin': ['text_on_face_requires_max'], 'back_skin': ['body_focus_requires_max'], 'belly_skin': ['body_focus_requires_max'],
          'legs_skin': ['body_focus_requires_max'], 'system_dialog': ['system_alert_ui_requires_max'], 'push_notification': ['push_ui_requires_max'],
          'store_receipt': ['price_format_requires_max']}
BODY_IDS = {'palms', 'forearm_tattoo', 'back_skin', 'belly_skin', 'legs_skin', 'face_skin', 'clothing_print'}
INTERFACE_IDS = {'notes_app', 'social_post', 'system_dialog', 'message_thread', 'sms_thread', 'push_notification', 'store_receipt'}
MODELS = {'chatgpt': ('chatgpt_imagegen', {}, 'chatgpt', 'chatgpt'),
          'nano_banana_pro': ('nano_banana_pro', {'resolution': '1k'}, 'default', 'higgsfield'),
          'nano_banana_2': ('nano_banana_pro', {'resolution': '1k'}, 'default', 'higgsfield'),   # lesson name of the same route
          'gpt_image_2': ('gpt_image_2', {'resolution': '1k', 'quality': 'high'}, 'grid', 'higgsfield')}
TYPOGRAPHY = {'sans': 'sans', 'serif': 'serif', 'handwritten': 'handwritten', 'marker': 'meme_caps', 'stencil': 'condensed', 'script': 'handwritten'}
QUESTIONS = {
    'product': ('1/8 — Что рекламируем? Выгода продукта одной фразой (угол досье PersProtect).',
                '1/8 — What product or service are we advertising? Describe its clearest benefit in one short sentence.'),
    'audience': ('2/8 — Кто аудитория? Возраст, главная боль, желаемый результат, идентичность, возражение (персона досье).',
                 '2/8 — Who is the target audience? Include age, main frustration, desired outcome, and identity if relevant.'),
    'message': ('3/8 — Какое точное сообщение появится на картинке? 3–10 слов, только строка банка хуков.',
                '3/8 — What exact message should appear on the image? Aim for 3–10 words.'),
    'surfaces': ('4/8 — Ровно три заметно разные поверхности с окружением; каждая станет отдельным креативом.',
                 '4/8 — Choose exactly three surface + setting ideas. Each will become a separate final creative.'),
    'mood': ('5/8 — Визуальный стиль и настроение?', '5/8 — What visual style and emotional mood should the ads have?'),
    'material': ('6/8 — Как выглядит текст и чем он создан? Один материал на все три или совместимый для каждой поверхности.',
                 '6/8 — How should the text look, and what should create it?'),
    'ratio': ('7/8 — Какие пропорции?', '7/8 — What aspect ratio do you need?'),
    'constraints': ('8/8 — Ограничения кампании и желаемое действие?', '8/8 — Are there any final constraints or desired actions the creatives should support?'),
}
DIRECTIVE = re.compile(r"\b(?:reads?|reading|says?|saying|written|writes?|writing|spell(?:s|ed|ing)?|words?|caption|slogan|headline|typed|lettered|lettering|printed with|that says|displayed|displaying|showing|shows|bearing|inscribed|inscription|message|phrase|sentence|type|decorated with|wording|logo|logotype)\b", re.I)
AUTHORITY_EXTRA = re.compile(r"\b(?:uniform|officer|police|nurse|judge|badge|military|soldier|guard|firefighter|paramedic|lab coat|stethoscope|sheriff|detective|agent)\b", re.I)
BODY_WORDS = re.compile(r"\b(?:face|visage|cheeks?|forehead|lips?|mouth|nose|chin|thighs?|belly|stomach|abdomen|tummy|navel|midriff|torso|chest|breast|buttocks|hips?|bare legs?|skin|tattoo|upper back|lower back|bare back|portrait)\b", re.I)
INTERFACE_WORDS = re.compile(r"\b(?:dialog|dialogue|modal|prompt box|alert box|notification|push|alert|pop-?up|receipt|price|prices|invoice|lock screen|system window|operating system|warning|(?:accept|ok|cancel|yes|no) (?:and (?:accept|ok|cancel|yes|no) )?buttons?)\b", re.I)
# Only an unambiguous "no face" (end of clause, or followed by visible/shown/anywhere/in the frame) is a negation; "no face is left unmarked" is not.
NEGATED_FACE = re.compile(r"\b(?:no|without a|without any|no visible|no reflected)\s+face(?=\s*(?:[,.;:)]|$)|\s+(?:visible|shown|anywhere|in (?:the )?frame|in view)\b)|\bface outside the frame\b", re.I)
SCENE_FIELDS = ('setting', 'text_zone', 'interaction', 'camera', 'people', 'category')
# Which body/interface words a catalogue id may use in its prose: the scene type is the policy decision (a portrait is a
# face decision wherever it is written, a system dialog is a fake-UI decision), so a permitted neighbour id cannot carry it.
SCENE_ALLOWANCE = {
    'face_skin': r"face|cheek|forehead|lips?|mouth|nose|chin|portrait|skin",
    'back_skin': r"upper back|lower back|bare back|skin",
    'belly_skin': r"belly|stomach|midriff|torso|skin",
    'legs_skin': r"thighs?|bare legs?|skin",
    'palms': r"skin",
    'forearm_tattoo': r"skin|tattoo",
    'clothing_print': r"(?!x)x",
    'system_dialog': r"dialog|dialogue|system window|operating system|alert|pop-?up|warning",
    'push_notification': r"notification|push|lock screen",
    'store_receipt': r"receipt|price|prices|invoice",
    'notes_app': r"(?!x)x", 'social_post': r"(?!x)x", 'message_thread': r"(?!x)x", 'sms_thread': r"(?!x)x",
}
CAPS_ALLOWED = {'SMS', 'UGC', 'DSLR', 'TV', 'ID', 'OK', 'US', 'USA', 'UI', 'LED', 'PNG', 'MP4'}
PROSE_KEYS = ('setting', 'text_zone', 'interaction', 'camera')
MIN_EVIDENCE = 12


def catalogue():
    return read_json(CATALOGUE)


def drafts(state):
    data = read_json(Path(state) / 'surface-drafts.json', {'surfaces': []})
    if not isinstance(data, dict) or not isinstance(data.get('surfaces'), list):
        raise ValueError('invalid surface-drafts.json')
    return data


def blocking_risks(row):
    risks = list(row.get('risk', [])) + list(POLICY.get(row.get('id'), []))
    return sorted({r for r in risks if str(r).endswith('_requires_max')})


def today():
    return dt.date.fromisoformat(now_iso()[:10])


def decision_for(cat, row):
    """A Max decision is a dated catalogue record: a real calendar date not later than today, naming Max, apart from the editable prose."""
    value = (cat.get('max_decisions') or {}).get(row['id'])
    if not isinstance(value, str):
        return None
    m = re.match(r'\s*(\d{2})\.(\d{2})\.(\d{4})\b', value)
    if not m or not re.search(r'\bMax\b', value):
        return None
    try:
        when = dt.date(int(m[3]), int(m[2]), int(m[1]))
    except ValueError:
        return None
    return value if when <= today() else None


def usable(cat, row):
    """Active for planning: status active, and every blocking risk (row or code policy) covered by a dated Max decision."""
    return row.get('status') == 'active' and (not blocking_risks(row) or bool(decision_for(cat, row)))


def surfaces(state=None):
    cat = catalogue()
    rows = {r['id']: dict(deepcopy(r), source='catalogue') for r in cat['surfaces']}
    if state is not None:
        for r in drafts(state)['surfaces']:
            if r['id'] in rows:
                continue                       # a draft never shadows a catalogue surface
            rows[r['id']] = deepcopy(r)
    return rows


def get(sid, state=None, planning=True):
    cat = catalogue()
    row = surfaces(state).get(sid)
    if row is None:
        raise ValueError('unknown surface ' + str(sid))
    if planning and not usable(cat, row):
        risk = (' (' + ', '.join(blocking_risks(row) or row.get('risk', [])) + ')') if (blocking_risks(row) or row.get('risk')) else ''
        status = row['status'] if row['status'] != 'active' else 'needs_max_decision'
        raise ValueError(f"{sid}: {status}; требуется решение человека{risk}")
    if planning and row.get('source') == 'catalogue':
        frozen = check_frozen(row)
        if frozen:
            raise ValueError(f'{sid}: {frozen}')
    return row


def scene_digest(row):
    return digest({k: row.get(k) for k in SCENE_FIELDS})


def check_frozen(row):
    """Catalogue prose is frozen in code (surfaces_policy.SCENE_SHA256): a scene is a policy decision, so a prose or people edit in the JSON
    is refused by the validator, the plan and the gate until the code table is updated in a reviewed wave (surface freeze --print)."""
    expected = SCENE_SHA256.get(row['id'])
    if expected is None:
        return 'no frozen scene for this surface in surfaces_policy.SCENE_SHA256 (surface freeze --print, then a reviewed code update)'
    if scene_digest(row) != expected:
        return 'scene prose or people changed since the policy snapshot: a scene-type decision and a reviewed update of surfaces_policy.SCENE_SHA256 are required'
    return None


def freeze_table():
    """The frozen scene table for the current catalogue, as Python source for surfaces_policy.py, plus the drift against the installed one."""
    cat = catalogue()
    table = {r['id']: scene_digest(r) for r in cat['surfaces']}
    drift = [r['id'] for r in cat['surfaces'] if check_frozen(r)] + [sid for sid in SCENE_SHA256 if sid not in table]
    source = ('"""Frozen scene policy of presets/surfaces.json (generated by `python factory.py surface freeze --print`; BRIEF-45 r4, 09.10.2026).\n\n'
              'A surface scene (setting, text zone, interaction, camera, people, category) is a policy decision, not free prose: a JSON edit is\n'
              'refused by the validator, the plan and the gate until this table is updated in a reviewed wave, with the scene decision recorded\n'
              'in docs/decisions.md. Human drafts are frozen by their approval hash instead (state/surface-drafts.json).\n"""\n'
              f"FROZEN_AT = '{today().strftime('%d.%m.%Y')}'\n"
              'SCENE_SHA256 = {\n' + ''.join(f'    {k!r}: {v!r},\n' for k, v in table.items()) + '}\n')
    return dict(fields=list(SCENE_FIELDS), surfaces=len(table), drift=drift, module_source=source,
                rule='Проза сцены каталога — политика: правка JSON отклоняется, пока таблица в коде не обновлена в проверенной волне с записью решения в docs/decisions.md.')


def validate_row(row, cat=None):
    cat = cat or catalogue()
    required = {'id', 'category', 'tier', 'status', 'label_ru', 'setting', 'text_zone', 'interaction', 'materials', 'default_material', 'camera', 'people', 'risk'}
    errors = []
    if not isinstance(row, dict) or required - set(row):
        return ['missing surface fields: ' + ','.join(sorted(required - set(row or {})))]
    if not re.fullmatch(r'[a-z][a-z0-9_]{1,47}', str(row['id'])):
        errors.append('invalid surface id')
    if row['category'] not in cat['categories']:
        errors.append('unknown category')
    if row['tier'] not in cat['tiers']:
        errors.append('unknown tier')
    if row['status'] not in STATUSES:
        errors.append('invalid status')
    if row['people'] not in PEOPLE:
        errors.append('invalid people')
    if not isinstance(row['materials'], list) or not row['materials'] or any(m not in cat['materials'] for m in row['materials']):
        errors.append('unknown materials')
    elif row['default_material'] not in row['materials']:
        errors.append('default material incompatible')
    if not isinstance(row['risk'], list):
        errors.append('risk must be a list')
    if row.get('default_objects') is not None and row['default_objects'] not in cat['materials']['arranged_objects']['objects']:
        errors.append('unknown default_objects')
    for key in ('label_ru', 'setting', 'text_zone', 'interaction', 'camera'):
        value = row.get(key)
        if not isinstance(value, str) or not value.strip():
            errors.append('empty ' + key)
        elif key != 'label_ru' and re.search(r'["“”«»]|(?<!\w)\'|\'(?!\w)', value):
            errors.append(key + ' must not quote text: copy comes only from the hook bank')
    if row.get('format') is not None and not re.fullmatch(r'F\d{2,}', str(row['format'])):
        errors.append('invalid format id')
    return errors


def directive_findings(row):
    """Staging prose may describe a surface, never dictate text on it."""
    found = []
    for key in PROSE_KEYS:
        text = str(row.get(key) or '')
        caps = [w for w in re.findall(r'\b[A-Z][A-Z0-9]{1,}\b', text) if w not in CAPS_ALLOWED]
        if DIRECTIVE.search(text) or caps:
            found.append(key)
    return found


def lint_row(row, presets=None, human=True):
    """Content gate for surface prose. Body/face and interface/price descriptions are allowed only for the catalogue ids the
    code policy names (human drafts never). This is a guard against careless prose, not proof of absence of smuggled text:
    that proof is Max's exact prompt review before any send."""
    from prompt_builder import load_presets
    from hero_staging import require_clean
    p = presets or load_presets()
    errors = list(validate_row(dict(row, status='active')))
    directives = directive_findings(row)
    if directives:
        errors.append('surface prose must describe the surface, not dictate text on it: ' + ', '.join(directives))
    text = ' '.join(str(row.get(k) or '') for k in PROSE_KEYS + ('label_ru', 'idea'))
    brands = [b for b in p['guardrails']['forbidden_brands'] if re.search(r'(?<![\w-])' + re.escape(b) + r'(?![\w-])', text, re.I)]
    if brands:
        errors.append('surface idea names a forbidden brand: ' + ', '.join(brands))
    try:
        require_clean(text)
    except ValueError as exc:
        errors.append(str(exc))
    if AUTHORITY_EXTRA.search(text):
        errors.append('authority_claim: uniforms, officers and professional props are forbidden')
    if tone_findings(text):
        errors.append('surface idea reads as shame, manipulation or profanity')
    allowance = re.compile(r"^(?:%s)$" % SCENE_ALLOWANCE[row['id']], re.I) if (not human and row.get('id') in SCENE_ALLOWANCE) else None
    scanned = ' '.join(NEGATED_FACE.sub(' ', str(row.get(k) or '')) for k in PROSE_KEYS + ('label_ru', 'idea'))   # negations end with their field
    body_hits = [m.group(0) for m in BODY_WORDS.finditer(scanned)]
    if (row.get('people') == 'face' and (human or row.get('id') != 'face_skin')) or any(not (allowance and allowance.match(w)) for w in body_hits):
        errors.append('faces and body surfaces are catalogue decisions for Max (code policy by scene type), never a human-authored draft, a relabelled row or a neighbouring id')
    interface_hits = [m.group(0) for m in INTERFACE_WORDS.finditer(scanned)]
    if any(not (allowance and allowance.match(w)) for w in interface_hits):
        errors.append('system interfaces, alerts and price surfaces are catalogue decisions for Max (code policy by scene type), never a human-authored draft, a relabelled row or a neighbouring id')
    return errors


def validate_catalogue(cat=None):
    cat = cat or catalogue()
    errors = []
    ids = [r['id'] for r in cat['surfaces']]
    if len(ids) != len(set(ids)):
        errors.append('duplicate surface ids')
    try:
        tone_rules(cat)
        tone_ok = True
    except ValueError as exc:
        errors.append(str(exc))
        tone_ok = False
    for row in cat['surfaces']:
        errors += [row['id'] + ': ' + e for e in validate_row(row, cat)]
        if tone_ok:
            try:
                errors += [row['id'] + ': ' + e for e in lint_row(row, None, human=False)]
            except ValueError as exc:          # the live catalogue's tone rules are broken: reported once, prose lint cannot run
                errors.append(str(exc))
                tone_ok = False
        frozen = check_frozen(row)
        if frozen:
            errors.append(row['id'] + ': ' + frozen)
        if row['status'] == 'active' and blocking_risks(row) and not decision_for(cat, row):
            errors.append(row['id'] + ': active with a blocking risk but no dated Max decision in max_decisions')
    for sid in POLICY:
        if sid not in ids:
            errors.append('policy names an unknown surface: ' + sid)
    for sid in SCENE_SHA256:
        if sid not in ids:
            errors.append('frozen scene without a surface: ' + sid)
    pc = cat.get('psychology_cues') or {}
    if any(not isinstance(pc.get(k), list) or not pc[k] for k in ('specific', 'bridge', 'loss')) or not isinstance(pc.get('loss_harms'), dict):
        errors.append('psychology_cues: specific, bridge, loss lists and loss_harms per angle are required')
    for hid, r in (pc.get('reviewed') or {}).items():
        if not isinstance(r, dict) or r.get('role') not in ('bridge', 'pain', 'result', 'other') or any(w not in pc.get('bridge', []) for w in r.get('bridge', [])) \
                or (r.get('role') == 'bridge') != bool(r.get('bridge')):
            errors.append(hid + ': reviewed psychology needs role bridge|pain|result|other and bridge words only for the bridge role')
    for sid, cues in (cat.get('surface_context_cues') or {}).items():
        if sid not in ids or not isinstance(cues, list) or any(not isinstance(w, str) or not re.fullmatch(r'[a-z]+', w) for w in cues):
            errors.append(sid + ': surface_context_cues need a known surface and lowercase single words')
    for key, c in cat['categories'].items():
        cues = c.get('context_cues')
        if not isinstance(cues, list) or any(not isinstance(w, str) or not re.fullmatch(r'[a-z]+', w) for w in cues):
            errors.append(key + ': context_cues must be a list of lowercase single words')
    for key, table in cat['materials'].items():
        if any(l not in cat['letterforms'] for l in table['letterforms']) or any(t not in cat['textures'] for t in table['textures']):
            errors.append(key + ': unknown letterform/texture')
    from prompt_builder import load_presets
    styles = load_presets()['styles']
    for key, mood in cat['moods'].items():
        if mood['style'] not in styles:
            errors.append(key + ': unknown style')
    for example in cat['lesson_examples']:
        if example['surface'] not in ids:
            errors.append('lesson example without surface: ' + str(example['surface']))
        f = HERE / example['file'] if example.get('file') else None
        if f is not None and (not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest() != example.get('sha256')):
            errors.append('lesson example file missing or changed: ' + example['file'])
    if set(cat['ratio']['allowed']) - set(RATIOS) or cat['ratio']['default'] not in RATIOS:
        errors.append('catalogue ratios outside the static inventory ' + ', '.join(RATIOS))
    active = [r for r in cat['surfaces'] if usable(cat, r)]
    for category in cat['categories']:
        if not any(r['category'] == category for r in active):
            errors.append('category without an active surface: ' + category)
    return errors


# ---------------------------------------------------------------- hooks

def words(text):
    return re.findall(r"[\w'’-]+", text or '')


def word_count(text):
    return len(words(text))


def content_words(text):
    stop = {'the', 'a', 'an', 'and', 'or', 'of', 'to', 'in', 'on', 'for', 'is', 'are', 'you', 'your', 'it', 'that', 'this', 'with', 'did', 'do', 'not',
            'be', 'was', 'were', 'i', 'my', 'we', 'our', 'they', 'them', 'he', 'she', 'his', 'her', 'at', 'by', 'from', 'as', 'but', 'if', 'so', 'no', 'yes',
            'can', 'what', 'who', 'how', 'why', 'when', 'all', 'any', 'one', 'still', 'again', 'now', 'just', 'too', 'than', 'then', 'into', 'up', 'out'}
    return {w.lower().strip("'’-") for w in words(text) if w.lower().strip("'’-") not in stop and len(w) > 2}


def fits_length(cat, text):
    lo, hi = cat['word_range']
    return lo <= word_count(text) <= hi


def plannable(presets, hook):
    """A hook the plan gates would accept as hook-only copy: no shame/profanity, no guardrail or dossier-lint block."""
    from prompt_builder import check_guardrails, GuardrailError
    from lint import lint_item
    copy = {'hook': hook['text']}
    if '"' in hook['text'] or tone_findings(copy) or psychology(catalogue(), hook)['loss_fit'] == 'not_the_angle_harm':
        return False
    try:
        check_guardrails(copy, hook['text'], presets['guardrails'], presets['angles'][hook['angle']].get('proof_points', []), False)
    except GuardrailError:
        return False
    return not any(f['level'] == 'block' for f in lint_item(copy, hook, presets['guardrails']))


def bank(presets, angle=None, gated=True):
    rows = [h for h in presets['hooks'] if h.get('use', True) and h.get('status') != 'draft' and '"' not in h['text']]
    if angle:
        rows = [h for h in rows if h['angle'] == angle]
    return [h for h in rows if plannable(presets, h)] if gated else rows


NEGATIONS = {'not', "can't", 'cant', 'cannot', "don't", 'dont', "won't", 'wont', 'never', 'no', "isn't", "doesn't", "didn't", 'nothing', 'without'}
BRIDGE_LEADS = {'we', 'it', 'to', 'can', 'will', 'you', 'then', 'and', 'persprotect', 'just', 'now', 'first', 'quickly', 'free'}
NUMBER_WORDS = {'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'twenty', 'hundred', 'hundreds', 'thousand', 'thousands'}


def psychology(cat, hook, cta=None):
    """Lesson 5 psychology read off a bank line (never a rewrite): specificity (a number or a named piece of personal data), the
    bridge (the product action from pain to outcome — in the hook or in the CTA it ships with) and loss framing with its fit to the
    angle (appropriate only when the lost thing is the angle's real harm; shame is a separate block in tone_findings)."""
    cues = cat['psychology_cues']
    toks = {w.lower().strip("'’.,!?-") for w in words(hook['text'])}
    cta_toks = {w.lower().strip("'’.,!?-") for w in words(cta or '')}
    specific = sorted(toks & set(cues['specific']) | {t for t in toks if any(c.isdigit() for c in t) or t in NUMBER_WORDS})
    found = []
    for sentence in re.split(r'[.!?]+', hook['text']):
        seq = [w.lower().strip("'’,-") for w in re.findall(r"[A-Za-z0-9'’+-]+", sentence)]
        found += [(w, any(n in NEGATIONS for n in seq[max(0, i - 3):i])) for i, w in enumerate(seq) if w in cues['bridge']]
    seen = (cues.get('reviewed') or {}).get(hook.get('id'))
    if seen:                                   # the reviewed reading of this line: who acts, negation, pain vs bridge
        role, bridge = seen['role'], sorted(seen['bridge'])
        negated = sorted({w for w, neg in found if neg and w not in bridge})
        unclear = []
    else:                                      # no reviewed reading: an action word is never claimed as the bridge
        role, bridge = ('unknown' if found else None), []
        negated = sorted({w for w, neg in found if neg})
        unclear = sorted({w for w, neg in found if not neg})
    loss = sorted(toks & set(cues['loss']))
    harms = sorted(toks & set(cues['loss_harms'].get(hook.get('angle'), []))) if loss else []
    fit = None if not loss else ('appropriate' if harms else 'not_the_angle_harm')
    return dict(specific=specific, action_role=role, bridge_in_hook=bridge, bridge_negated=negated, bridge_unknown=unclear,
                bridge_in_cta=sorted(cta_toks & set(cues['bridge'])) if cta else None,
                loss=loss, loss_names=harms, loss_fit=fit)


def technique_of(cat, hook):
    return next((t for t, row in cat['techniques'].items() if hook['type'] in row['hook_types']), None)


def resolve_hook(presets, value):
    hook = next((h for h in bank(presets, gated=False) if h['id'] == value or h['text'] == value), None)
    if hook is None:
        raise ValueError('hook must be an approved bank hook (ID or exact text): ' + str(value))
    return hook


def shorter(presets, hook, k=3):
    """Up to three plannable bank strings close in meaning (≥2 shared content words, or the same technique with ≥1) and within 3–10
    words. The factory never rewrites; fewer than three is reported as a shortage."""
    cat = catalogue()
    base = content_words(hook['text'])
    pool = []
    for h in bank(presets, hook['angle']):
        if h['id'] == hook['id'] or not fits_length(cat, h['text']):
            continue
        overlap = len(base & content_words(h['text']))
        if overlap >= 2 or (overlap >= 1 and h['type'] == hook['type']):
            pool.append((overlap, h))
    pool.sort(key=lambda pair: (-pair[0], pair[1]['type'] != hook['type'], word_count(pair[1]['text']), pair[1]['id']))
    return [dict(h, overlap=o) for o, h in pool[:k]]


def hooks(presets, angle, persona=None, technique=None):
    cat = catalogue()
    if angle not in presets['angles']:
        raise ValueError('unknown angle ' + str(angle))
    if persona is not None and persona not in presets['personas']:
        raise ValueError('unknown persona ' + str(persona))
    if technique is not None and technique not in cat['techniques']:
        raise ValueError('unknown technique ' + str(technique))
    dossier = presets['personas'].get(persona, {}).get('dossier') if persona else None
    rows = [h for h in bank(presets, angle) if fits_length(cat, h['text'])]
    rows.sort(key=lambda h: (not (dossier and dossier in (h.get('personas') or [])), word_count(h['text']), h['id']))
    out = {}
    for name, row in cat['techniques'].items():
        if technique and name != technique:
            continue
        pool = [h for h in rows if h['type'] in row['hook_types']]
        pool.sort(key=lambda h: not psychology(cat, h)['specific'])      # stable: dossier fit and length order kept inside each group
        out[name] = dict(label_ru=row['label_ru'], shortage=not pool,
                         hooks=[dict(id=h['id'], text=h['text'], type=h['type'], words=word_count(h['text']), psychology=psychology(cat, h)) for h in pool])
    five = [dict(v['hooks'][0], technique=t) for t, v in out.items() if v['hooks']]
    seen = {h['id'] for h in five}
    for h in rows:                       # a technique without a bank hook is filled from the angle's other short hooks, never invented
        if len(five) >= 5:
            break
        if h['id'] not in seen:
            five.append(dict(id=h['id'], text=h['text'], type=h['type'], words=word_count(h['text']), technique=technique_of(cat, h),
                             psychology=psychology(cat, h)))
            seen.add(h['id'])
    shortage = [t for t, v in out.items() if v['shortage']]
    return dict(angle=angle, persona=persona, word_range=list(cat['word_range']), techniques=out, five=five[:5], shortage=shortage,
                note=('Точное написание выбранного хука фиксируется; завод не переписывает текст, только предлагает строки банка, проходящие ворота плана.'
                      + (' Нехватка строк банка по техникам: ' + ', '.join(shortage) + ' — новые хуки добавляются через hooks draft/approve.' if shortage else '')))


# ---------------------------------------------------------------- compatibility

def alternatives(cat, surface, material=None, k=3, state=None):
    """Three believable moves: other materials on this surface, then nearby surfaces where the chosen material fits, then nearby
    surfaces with their own default material. Every entry is believable where it is proposed."""
    result = [dict(material=m, surface=surface['id'], label_ru=cat['materials'][m]['label_ru']) for m in surface['materials'] if m != material]
    rows = [r for r in surfaces(state).values() if r['id'] != surface['id'] and usable(cat, r)]
    rows.sort(key=lambda r: (r['category'] != surface['category'], r['tier'] != surface['tier'], r['id']))
    if material in cat['materials']:
        result += [dict(material=material, surface=r['id'], label_ru=r['label_ru'] + ' · ' + cat['materials'][material]['label_ru']) for r in rows if material in r['materials']]
    result += [dict(material=r['default_material'], surface=r['id'], label_ru=r['label_ru'] + ' · ' + cat['materials'][r['default_material']]['label_ru'])
               for r in rows if not any(a['surface'] == r['id'] for a in result)]
    return result[:k]


def letterform_for(cat, material, requested=None):
    allowed = cat['materials'][material]['letterforms']
    if requested is None:
        return allowed[0]
    if requested not in allowed:
        raise ValueError(f"letterform {requested} is not believable in {material}; compatible: {', '.join(allowed)}")
    return requested


def texture_for(cat, material, requested=None):
    allowed = cat['materials'][material]['textures']
    if requested is None:
        return allowed[0]
    if requested not in allowed:
        raise ValueError(f"texture {requested} is not believable in {material}; compatible: {', '.join(allowed)}")
    return requested


def check_ratio(cat, ratio):
    if ratio not in RATIOS or ratio not in cat['ratio']['allowed']:
        raise ValueError('ratio must be one of ' + ', '.join(RATIOS))
    return ratio


def check_constraints(cat, rows, constraints):
    for name in constraints:
        if name not in cat['constraints']:
            raise ValueError('unknown constraint ' + str(name) + '; available: ' + ', '.join(cat['constraints']))
        for row in rows:
            if row['people'] in cat['constraints'][name].get('forbids_people', []):
                raise ValueError(f"{row['id']} shows a face and conflicts with constraint {name}")
    return list(dict.fromkeys(constraints))


def clean(text):
    return re.sub(r'\s+', ' ', re.sub('["“”«»\']', '', str(text or ''))).strip().rstrip('.')


def audience_text(presets, persona, angle):
    if persona:
        label = re.sub(r'\s*\(.*?\)\s*$', '', presets['personas'][persona]['label'])
        return clean(label)
    return clean('adults troubled by ' + presets['angles'][angle]['before_context'])


def cues_text(presets, persona, angle):
    row = presets['personas'].get(persona) if persona else None
    if row and row.get('situations'):
        return clean('audience cue: ' + row['situations'][0])
    return clean('audience cue: ' + presets['angles'][angle]['after_context'])


# ---------------------------------------------------------------- compiler

def render(presets, snapshot):
    cat = catalogue()
    s = snapshot['surface']
    row = s['row']
    material = cat['materials'][s['material']]
    hook = snapshot['copy']['hook']
    objects = (' made of ' + s['objects']) if s.get('objects') else ''
    style = re.sub(r'^Use (?:a |an )?', '', presets['styles'][cat['moods'][s['mood']]['style']]['prompt'].rstrip('.'))
    extras = [cat['constraints'][c]['prompt'] for c in s['constraints'] if cat['constraints'][c].get('prompt')]
    negatives = [cat['constraints'][c]['negative'] for c in s['constraints'] if cat['constraints'][c].get('negative')]
    parts = [
        f"Performance ad photograph for {s['audience']}: {row['setting']}, {cat['tiers'][row['tier']]['prompt']}.",
        (f'The exact text "{hook}" appears once on {row["text_zone"]}, rendered as {cat["letterforms"][s["letterform"]]} '
         f'made with {material["prompt"]}{objects}, {cat["textures"][s["texture"]]}, accurate spelling, natural surface interaction '
         f'({row["interaction"]}) and strong contrast against the surface.'),
        f"{row['camera'][0].upper() + row['camera'][1:]}; the text is the single focal point with a clear focal hierarchy; {s['cues']}.",
        f"{cat['moods'][s['mood']]['prompt'][0].upper() + cat['moods'][s['mood']]['prompt'][1:]}; {style}; realistic lighting, natural shadows, "
        f"tactile textures, intentional human imperfections, native social-ad aesthetic.",
    ]
    if extras:
        parts.append(' '.join(e[0].upper() + e[1:] + '.' for e in extras))
    parts.append('No other visible text, no letters or numerals anywhere else, no logos, no watermarks, no AI labels, no brand names'
                 + ''.join(', ' + n for n in negatives) + f". {snapshot['ratio']} frame.")
    return ' '.join(parts)


def framework_terms(cat, prompt):
    text = prompt.lower()
    return [t for t in cat['framework_terms'] if t in text]


def tone_rules(cat=None):
    """Compiled tone patterns of the catalogue. A broken list (empty, control character instead of a JSON \\b, syntax error) raises:
    the planning and sending routes fail closed instead of passing everything."""
    cat = cat or catalogue()
    rules = []
    for key, name in (('shame_patterns', 'shame_manipulation'), ('profanity_patterns', 'profanity')):
        patterns = cat.get(key) or []
        if not patterns:
            raise ValueError(key + ': empty — the tone gate would pass everything')
        for pattern in patterns:
            if not isinstance(pattern, str) or any(ord(ch) < 32 for ch in pattern):
                raise ValueError(f'{key}: control character inside a pattern (JSON spells a word boundary as \\b): {pattern!r}')
            try:
                rules.append((name, re.compile(pattern, re.I)))
            except re.error as exc:
                raise ValueError(f'{key}: pattern does not compile ({exc}): {pattern!r}')
    return rules


def tone_findings(value):
    """Shame, manipulation or profanity anywhere in the given strings (lesson: loss aversion never through shame)."""
    from lint import strings
    rules = tone_rules()
    return [dict(level='block', rule=rule, where=where, text=text, fix='Loss aversion only without shame, manipulation or profanity; choose another bank hook.')
            for where, text in strings(value, '') for rule, pattern in rules if pattern.search(text)]


shame_findings = tone_findings


def frozen_row(row):
    return {k: v for k, v in row.items() if k not in ('review', 'status', 'source', 'idea', 'drafted_at')}


def model_profile(presets, key):
    if key not in MODELS:
        raise ValueError('model must be one of ' + ', '.join(MODELS))
    model, params, cost_key, provider = MODELS[key]
    return model, dict(params), presets['models'][cost_key]['cost_credits'], provider


def snapshot_for(presets, cat, hook, row, material, letterform, texture, mood, ratio, constraints, persona, objects):
    angle = hook['angle']
    awareness = hook.get('awareness')
    awareness = awareness[0] if isinstance(awareness, list) and awareness else (awareness if isinstance(awareness, str) else 'PA')
    return dict(angle=angle, format='text_on_surface', persona=persona, style=cat['moods'][mood]['style'], scene=None, emotion=None,
                ratio=ratio, hook=hook['text'], hook_id=hook['id'], copy={'hook': hook['text']}, awareness=awareness, refs=[], brand='off',
                surface=dict(id=row['id'], row=frozen_row(row), source=row.get('source', 'catalogue'),
                             review=deepcopy(row.get('review')) if row.get('source') == 'draft' else None,
                             material=material, letterform=letterform, texture=texture, mood=mood, constraints=list(constraints),
                             audience=audience_text(presets, persona, angle), cues=cues_text(presets, persona, angle),
                             objects=objects, lesson='L5', hook_sha256=digest(hook['text'])))


def item_for(presets, snapshot, model_key):
    model, params, cost, provider = model_profile(presets, model_key)
    s = snapshot['surface']
    return dict(angle=snapshot['angle'], format='text_on_surface', persona=snapshot['persona'], style=snapshot['style'], scene=None, emotion=None,
                ratio=snapshot['ratio'], hook=snapshot['hook'], hook_id=snapshot['hook_id'], copy=deepcopy(snapshot['copy']),
                awareness=snapshot['awareness'], refs=[], brand='off', prompt=render(presets, snapshot), model=model, params=params,
                est_credits=cost, provider=provider, risk_flags=list(s['row']['risk']), kind='text_on_surface', surface_id=s['id'],
                surface_label_ru=s['row']['label_ru'], tier=s['row']['tier'], category=s['row']['category'], route='generated',
                model_reason='lesson 5: ChatGPT by subscription unless Max selects Nano Banana 2 / GPT Image 2',
                requires_request_review=True, effective_snapshot=deepcopy(snapshot), reroll=False, same_prompt=False, changed={}, locked=['hook', 'copy'])


def concept_for_hook(presets, hook):
    return next((c for c in presets.get('concepts', []) if hook['id'] in (c.get('hook_ids') or []) and c.get('angle') == hook['angle']), None)


def overlay_items(presets, hook, rows, ratio, mood, letterform, persona, state, out, copy_mode='hook'):
    """Lesson variant 1 as a real wave-41 snapshot: textless plate + local text. Visible copy is the chosen hook alone unless the
    human asks for the concept's bank lines (copy_mode='concept'); formats whose template needs body lines are blocked for hook-only."""
    import static_formats as S
    import static_format_plan as FP
    from hero_staging import require_clean
    concept = concept_for_hook(presets, hook)
    cat = catalogue()
    items, handoffs = [], []
    for row in rows:
        fid = row.get('format')
        if not fid:
            handoffs.append(dict(surface=row['id'], route='generated_only', reason='no local overlay template: use route generated'))
            continue
        status = S.catalogue().get(fid, {}).get('status')
        if status not in ('active', 'needs_font'):
            handoffs.append(dict(surface=row['id'], format=fid, route='blocked', reason=f'{fid}: {status}; требуется решение Max'))
            continue
        if concept is None:
            handoffs.append(dict(surface=row['id'], format=fid, route='blocked', reason='no approved concept carries this hook; overlay copy comes from a concept bank'))
            continue
        changes = dict(format=fid, hook=hook['id'], render_style=cat['moods'][mood]['style'], typography=TYPOGRAPHY[letterform or 'sans'])
        if persona:
            changes['persona'] = persona
        dropped = None
        try:
            snapshot = FP.base_snapshot(presets, concept['id'], dict(changes), ratio, state)
        except ValueError as exc:
            dropped = str(exc)[:160]
            try:
                changes.pop('persona', None); changes.pop('render_style', None)
                snapshot = FP.base_snapshot(presets, concept['id'], dict(changes), ratio, state)
            except ValueError as inner:
                handoffs.append(dict(surface=row['id'], format=fid, concept=concept['id'], route='blocked', reason=str(inner)))
                continue
        if snapshot['hook_id'] != hook['id'] or snapshot['copy'].get('hook') != hook['text']:
            handoffs.append(dict(surface=row['id'], format=fid, concept=concept['id'], route='blocked', reason='concept freezes another hook'))
            continue
        if copy_mode == 'hook':              # the lesson's rule: no extra visible copy unless explicitly requested
            snapshot['copy'] = {'hook': snapshot['copy']['hook']}
            snapshot['copy_scope'] = 'hook'
            snapshot['approved_copy'] = deepcopy(snapshot['copy'])
            snapshot['copy_source_sha256'] = digest(snapshot['copy'])
            try:
                FP.validate(presets, snapshot)
            except ValueError as exc:
                handoffs.append(dict(surface=row['id'], format=fid, concept=concept['id'], route='blocked',
                                     reason=f'{fid} needs more than the hook ({str(exc)[:120]}); ask for copy=concept to add the concept bank lines'))
                continue
        # The lesson's text rules apply to the overlay copy too: the concept's bank lines are refused when they carry shame or authority.
        try:
            require_clean(snapshot['copy'])
        except ValueError as exc:
            handoffs.append(dict(surface=row['id'], format=fid, concept=concept['id'], route='blocked', reason=str(exc)))
            continue
        if tone_findings(snapshot['copy']):
            handoffs.append(dict(surface=row['id'], format=fid, concept=concept['id'], route='blocked', reason='concept copy reads as shame, manipulation or profanity'))
            continue
        item = FP.item(presets, snapshot, len(items), 1)
        from textcheck import expected_strings
        item.update(surface_id=row['id'], surface_label_ru=row['label_ru'], category=row['category'], tier=row['tier'], route='overlay',
                    not_transferred=['material', 'texture', 'constraints'], copy_lines=expected_strings(item), lesson='L5',
                    changed={}, interaction=False, vary=None)
        items.append(item)
        handoffs.append(dict(surface=row['id'], format=fid, concept=concept['id'], route='overlay', hook=hook['id'],
                             render_style=snapshot['render_style'], typography=snapshot['typography'], persona=snapshot.get('persona'),
                             copy_lines=item['copy_lines'], **({'dropped': dropped} if dropped else {})))
    return items, handoffs


def save_overlay(items, out, state, plan_spec, handoffs, concept_id):
    """Write the wave-41 batch contract (`mode=static_formats`) so `formats plates` and `formats render` accept the batch."""
    import core
    from core import numbering_lock, load_registry, next_batch_id, reserve_numbers
    out, state = Path(out), Path(state)
    with numbering_lock(out, state), state_lock(out):
        start = core.next_creative_number(out, load_registry(state), 'AIF', state)
        for i, it in enumerate(items):
            it.update(id=f'AIF_{start + i:03d}_v1_{it["ratio"].replace(":", "x")}', concept=f'AIF_{start + i:03d}', index=i)
        created = now_iso(); bid = next_batch_id(out, created[:10].replace('-', ''))
        batch = dict(batch_id=bid, created=created, mode='static_formats', prefix='AIF', est_credits=0, items=items,
                     pack=dict(concept=concept_id, size=len(items), mode='test', axes=[], interaction=False, sample=len(items) == 1, copy_frozen=True),
                     render_command='anim still --batch ' + str(out / bid), requires_visual_review=True,
                     surface_plan=plan_spec, handoffs=handoffs, lesson='L5', route='overlay')
        reserve_numbers(out, items, state); write_json(out / bid / 'batch.json', batch)
    return batch


def plan(presets, spec, out, state, write=True):
    cat = catalogue()
    hook = resolve_hook(presets, spec.get('hook'))
    if not plannable(presets, hook):
        raise ValueError(f"hook {hook['id']} cannot be hook-only copy: it fails the shame/profanity, guardrail or dossier-lint gate")
    if not fits_length(cat, hook['text']):
        near = shorter(presets, hook)
        options = '; '.join(f"{h['id']} «{h['text']}»" for h in near)
        raise ValueError(f"hook {hook['id']} has {word_count(hook['text'])} words; lesson 5 asks {cat['word_range'][0]}–{cat['word_range'][1]}. "
                         f"Shorter bank hooks nearest in meaning: {options or 'none'}"
                         + ('' if len(near) >= 3 else f" (only {len(near)} close strings in the bank; add hooks via hooks draft/approve)"))
    persona = spec.get('persona')
    if persona is not None and persona not in presets['personas']:
        raise ValueError('unknown persona ' + str(persona))
    ids = spec.get('surfaces')
    if isinstance(ids, str):
        ids = [x for x in ids.split(',') if x]
    if not isinstance(ids, list) or len(ids) not in (1, cat['campaign_size']):
        raise ValueError(f"surfaces: one sample or exactly {cat['campaign_size']} surfaces (lesson 5: one creative per surface)")
    if len(set(ids)) != len(ids):
        raise ValueError('three clearly different surfaces required: the same surface is listed twice')
    rows = [get(sid, state) for sid in ids]
    notes = []
    if len(rows) == cat['campaign_size']:
        if len({r['category'] for r in rows}) < cat['campaign_size']:
            notes.append('two surfaces share one category; the lesson asks for three clearly different choices — your call')
        if len({r['tier'] for r in rows}) == 1:
            notes.append('all three surfaces share one tier; the lesson suggests mixing clean/credible, relatable/native and bold/disruptive')
    material = spec.get('material')
    letterform = spec.get('letterform')
    texture = spec.get('texture')
    mood = spec.get('mood') or 'clean_ugc'
    if mood not in cat['moods']:
        raise ValueError('mood must be one of ' + ', '.join(cat['moods']))
    ratio = check_ratio(cat, spec.get('ratio') or cat['ratio']['default'])
    constraints = check_constraints(cat, rows, spec.get('constraints') or [])
    model_key = spec.get('model') or 'chatgpt'
    model_profile(presets, model_key)
    route = spec.get('route') or 'generated'
    if route not in ('generated', 'overlay'):
        raise ValueError('route: generated | overlay')
    if route == 'overlay' and ratio not in ('1:1', '4:5', '9:16'):
        raise ValueError(f'{ratio}: the overlay route renders through the wave-41 plates in 1:1, 4:5 and 9:16 only; use the generated route')
    if route == 'generated':
        from static_ratios import check
        check(model_profile(presets, model_key)[0], ratio)
    if route == 'overlay':
        if letterform is not None and (not isinstance(letterform, str) or letterform not in TYPOGRAPHY):
            raise ValueError('overlay letterform must be one of ' + ', '.join(TYPOGRAPHY))
        copy_mode = spec.get('copy') or 'hook'
        if copy_mode not in ('hook', 'concept'):
            raise ValueError('copy: hook (default, the chosen hook alone) | concept (add the concept bank lines)')
        plan_spec = dict(hook=hook['id'], hook_text=hook['text'], technique=technique_of(cat, hook), persona=persona, surfaces=ids, mood=mood,
                         ratio=ratio, constraints=constraints, route=route, model='chatgpt', lesson='L5', notes=notes, letterform=letterform or 'sans', copy=copy_mode)
        items, handoffs = overlay_items(presets, hook, rows, ratio, mood, letterform, persona, state, out, copy_mode)
        result = dict(route='overlay', plan=plan_spec, items=items, handoffs=handoffs,
                      note='Вариант 1 урока 5: плита без текста + локальный оверлей волны 41 (далее formats plates → formats render). '
                           + ('Видимая копия — только выбранный хук (copy=hook); ' if copy_mode == 'hook' else 'Копия — строки банка концепта (hook + sub/cta, см. copy_lines); ')
                           + 'материал, текстура и ограничения в оверлей не переносятся.')
        if not write or not items:
            return result
        concept = concept_for_hook(presets, hook)
        batch = save_overlay(items, out, state, plan_spec, handoffs, concept['id'])
        return dict(batch, note=result['note'])
    resolved = []
    for row in rows:
        chosen = (material.get(row['id']) if isinstance(material, dict) else material) or row['default_material']
        if chosen not in row['materials']:
            alts = '; '.join(f"{a['surface']}:{a['material']}" for a in alternatives(cat, row, chosen, state=state))
            raise ValueError(f"{chosen} is not physically believable on {row['id']}; believable alternatives (surface:material): {alts or 'none'}")
        objects = None
        if chosen == 'arranged_objects':
            objects = spec.get('objects') or row.get('default_objects') or cat['materials']['arranged_objects']['objects'][0]
            if objects not in cat['materials']['arranged_objects']['objects']:
                raise ValueError('objects must be one of ' + ', '.join(cat['materials']['arranged_objects']['objects']))
        lf = letterform_for(cat, chosen, letterform.get(row['id']) if isinstance(letterform, dict) else letterform)
        tx = texture_for(cat, chosen, texture.get(row['id']) if isinstance(texture, dict) else texture)
        resolved.append(snapshot_for(presets, cat, hook, row, chosen, lf, tx, mood, ratio, constraints, persona, objects))
    plan_spec = dict(hook=hook['id'], hook_text=hook['text'], technique=technique_of(cat, hook), persona=persona, surfaces=ids, mood=mood,
                     ratio=ratio, constraints=constraints, route=route, model=model_key, lesson='L5', notes=notes,
                     material={s['surface']['id']: s['surface']['material'] for s in resolved},
                     letterform={s['surface']['id']: s['surface']['letterform'] for s in resolved},
                     texture={s['surface']['id']: s['surface']['texture'] for s in resolved})
    items = [item_for(presets, s, model_key) for s in resolved]
    for item in items:
        bad = framework_terms(cat, item['prompt'])
        if bad:
            raise ValueError('framework terminology leaked into the prompt: ' + ', '.join(bad))
    from copy_bank import allowed_copy
    from prompt_builder import check_guardrails
    from lint import lint_item
    from hero_staging import require_clean
    for item in items:
        allowed_copy(item, presets)
        require_clean(item['copy'])
        if tone_findings(item['copy']):
            raise ValueError('hook reads as shame, manipulation or profanity; lesson 5 forbids it')
        hook_row = next((h for h in presets['hooks'] if h['id'] == item['hook_id']), None)
        if hook_row and psychology(catalogue(), hook_row)['loss_fit'] == 'not_the_angle_harm':
            raise ValueError("loss framing that does not name this angle's harm; lesson 5: loss aversion only when appropriate")
        flags_ = check_guardrails(item['copy'], item['hook'], presets['guardrails'], presets['angles'][item['angle']].get('proof_points', []), False)
        blocks = [f for f in lint_item(item['copy'], next((h for h in presets['hooks'] if h['id'] == item['hook_id']), {}), presets['guardrails']) if f['level'] == 'block']
        if blocks:
            raise ValueError('bank hook blocked by the dossier lint: ' + '; '.join(f['rule'] for f in blocks))
        for flag in flags_:
            if flag not in item['risk_flags']:
                item['risk_flags'].append(flag)
        if flags(presets, item):
            raise ValueError('planned item fails its own gate: ' + ', '.join(flags(presets, item)))
    if not write:
        return dict(route='generated', plan=plan_spec, items=items)
    from lessons_static import save_items
    batch = save_items(items, out, state, 'text_on_surface', surface_plan=plan_spec)
    batch['next'] = (f"Max reads the exact prompts before any send: python factory.py surface review --batch "
                     f"{Path(out) / batch['batch_id']} --reviewer Max --evidence \"слова Max\"")
    return batch


# ---------------------------------------------------------------- audit at the final gate

def flags(presets, item):
    try:
        cat = catalogue()
        s = item['effective_snapshot']
        sf = s['surface']
        row = sf['row']
        bad = []
        if (item['prompt'] != render(presets, s) or item['copy'] != {'hook': s['hook']} or s['copy'] != item['copy']
                or item['hook'] != s['hook'] or item['hook_id'] != s['hook_id'] or item.get('refs') or s.get('refs')
                or item.get('ratio') != s['ratio'] or digest(s['hook']) != sf['hook_sha256']):
            bad.append('surface_contract')
        if not fits_length(cat, s['hook']):
            bad.append('surface_hook_length')
        hook = next((h for h in bank(presets, gated=False) if h['id'] == s['hook_id']), None)
        if hook is None or hook['text'] != s['hook'] or hook['angle'] != s['angle'] or not plannable(presets, hook):
            bad.append('surface_bank_hook')
        for key, table in (('material', 'materials'), ('letterform', 'letterforms'), ('texture', 'textures'), ('mood', 'moods')):
            if sf[key] not in cat[table]:
                bad.append('surface_catalogue')
        if any(c not in cat['constraints'] for c in sf['constraints']) or validate_row(dict(row, status='active'), cat):
            bad.append('surface_catalogue')
        if 'surface_catalogue' not in bad:
            if (sf['material'] not in row['materials'] or sf['letterform'] not in cat['materials'][sf['material']]['letterforms']
                    or sf['texture'] not in cat['materials'][sf['material']]['textures']):
                bad.append('surface_compatibility')
            if sf.get('objects') and sf['objects'] not in cat['materials']['arranged_objects']['objects']:
                bad.append('surface_compatibility')
            if s['style'] != cat['moods'][sf['mood']]['style']:
                bad.append('surface_catalogue')
            for name in sf['constraints']:
                if row['people'] in cat['constraints'][name].get('forbids_people', []):
                    bad.append('surface_constraint')
        if s['ratio'] not in RATIOS or s['ratio'] not in cat['ratio']['allowed']:
            bad.append('surface_ratio')
        if sf['source'] == 'draft':
            review = sf.get('review') or {}
            if (not review.get('reviewer') or AGENT.search(str(review['reviewer'])) or not review.get('reason')
                    or review.get('row_sha256') != digest(frozen_row(row)) or lint_row(row, presets, human=True)
                    or any(r['id'] == sf['id'] for r in cat['surfaces'])):
                bad.append('surface_review')
        else:
            current = next((r for r in cat['surfaces'] if r['id'] == sf['id']), None)
            if current is None or frozen_row(current) != row or lint_row(current, presets, human=False) or check_frozen(current):
                bad.append('surface_catalogue')
            elif not usable(cat, current):
                bad.append('surface_needs_max')
        if item['model'] not in {m[0] for m in MODELS.values()}:
            bad.append('surface_model')
        if framework_terms(cat, item['prompt']):
            bad.append('surface_framework_terms')
        if sf['audience'] != audience_text(presets, s.get('persona'), s['angle']) or sf['cues'] != cues_text(presets, s.get('persona'), s['angle']):
            bad.append('surface_contract')
        from lesson_models import visible_strings
        # The only visible text the prompt may ask for is the one bank hook; staging prose cannot smuggle a second line.
        if visible_strings(item['prompt']) != [s['hook']]:
            bad.append('surface_contract')
        review = item.get('request_review')
        if review is not None and (AGENT.search(str(review.get('reviewer', ''))) or len(str(review.get('evidence', '')).strip()) < MIN_EVIDENCE
                                   or review.get('prompt_sha256') != digest(item['prompt'])):
            bad.append('surface_review')
    except (KeyError, TypeError, ValueError, AttributeError):
        return ['surface_contract']
    return list(dict.fromkeys(bad))


def provenance(item, presets):
    """Surface prose is staging text in the prompt: the compiler never vouches for it. Any text-on-surface item needs Max's exact
    request review (`surface review`) before the generator gate lets it through; flags() still audit the contract."""
    flags(presets, item)
    return False


# ---------------------------------------------------------------- reviews and send-time checks

def review_record(item, reviewer, evidence):
    """The request review of one planned item: exact payload hash as the generator gate recomputes it."""
    import provider_request as G
    payload = dict(item.get('params') or {}, aspect_ratio=item['ratio'], prompt=item['prompt'])
    contract = G.review_payload(item['model'], payload)
    return dict(reviewed_by='max' if str(reviewer).strip().lower() == 'max' else 'human', reviewer=str(reviewer).strip(),
                evidence=str(evidence).strip(), request_sha256=G.digest(contract), visible_text=[item['hook']], spoken_text=[],
                reviewed_at=now_iso(), prompt_sha256=digest(item['prompt']), item_id=item.get('id'))


def check_reviewer(reviewer, evidence):
    if (unattended() or not isinstance(reviewer, str) or not isinstance(evidence, str) or not reviewer.strip() or AGENT.search(reviewer)
            or len(evidence.strip()) < MIN_EVIDENCE or not re.search(r'[A-Za-zА-Яа-я]', evidence)):
        raise ValueError(f'human reviewer and evidence of at least {MIN_EVIDENCE} characters required; agents and unattended runs cannot review')


def review_items(bdir, state, reviewer, evidence, ids=None):
    """Max's exact request review of the final prompts of a text-on-surface batch; recorded on the items and in the state ledger."""
    from prompt_builder import load_presets
    check_reviewer(reviewer, evidence)
    bdir, state = Path(bdir), Path(state)
    presets = load_presets()
    with state_lock(bdir), state_lock(state):
        batch = read_json(bdir / 'batch.json')
        if not isinstance(batch, dict) or batch.get('mode') != 'text_on_surface':
            raise ValueError('surface review applies to text_on_surface batches')
        reviewed = []
        ledger_path = state / 'prompt-reviews.json'
        ledger = read_json(ledger_path, [])
        if not isinstance(ledger, list):
            raise ValueError('invalid prompt-reviews.json')
        for item in batch['items']:
            if ids and item['id'] not in ids:
                continue
            if item['prompt'] != render(presets, item['effective_snapshot']) or flags(presets, item):
                raise ValueError(item['id'] + ': item differs from the compiler or fails its gate; re-plan')
            record = review_record(item, reviewer, evidence)
            item['request_review'] = record
            ledger.append(dict(record, batch_id=batch['batch_id']))
            reviewed.append(item['id'])
        if not reviewed:
            raise ValueError('nothing to review')
        write_json(bdir / 'batch.json', batch)
        write_json(ledger_path, ledger)
    return dict(batch_id=batch['batch_id'], reviewed=reviewed, reviewer=str(reviewer).strip())


def verify_batch(batch, state):
    """Send-time check for text-on-surface items: the review on the item must be the ledger's record (same hashes, reviewer, time),
    and a human-authored surface must be the active, reviewed row of this state's registry."""
    items = [i for i in batch.get('items', []) if ((i.get('effective_snapshot') or {}).get('surface'))]
    if not items:
        return True
    if state is None:
        raise ValueError('state required to send a text-on-surface batch')
    if any(not i.get('id') for i in items):
        raise ValueError('text-on-surface item without an id cannot be sent (plan it with write=True)')
    state = Path(state)
    ledger = read_json(state / 'prompt-reviews.json', [])
    if not isinstance(ledger, list):
        raise ValueError('invalid prompt-reviews.json')
    registry = {r['id']: r for r in drafts(state)['surfaces']}
    for item in items:
        review = item.get('request_review') or {}
        keys = ('request_sha256', 'prompt_sha256', 'reviewer', 'evidence', 'reviewed_at', 'item_id', 'visible_text')
        if (review.get('prompt_sha256') != digest(item['prompt']) or review.get('item_id') != item['id']
                or not any(all(entry.get(k) == review.get(k) for k in keys) and entry.get('batch_id') == batch.get('batch_id') for entry in ledger)):
            raise ValueError(f"{item.get('id')}: no matching Max review of this exact prompt in the state ledger (run surface review)")
        sf = item['effective_snapshot']['surface']
        if sf.get('source') != 'draft':
            continue
        current = registry.get(sf['id'])
        if (current is None or current.get('status') != 'active' or frozen_row(current) != sf['row'] or current.get('review') != sf.get('review')
                or lint_row(current, None, human=True)):
            raise ValueError(f"{item.get('id')}: human-authored surface {sf['id']} is not the reviewed active row of this registry")
    return True


verify_drafts = verify_batch


# ---------------------------------------------------------------- interview (the lesson meta-prompt as a state machine)

def tried(out, state):
    from collections import Counter
    counter = Counter()
    try:
        registry = load_registry(Path(state))
    except (OSError, ValueError):
        return counter
    for rec in registry.get('items', {}).values():
        sid = ((rec.get('effective_snapshot') or {}).get('surface') or {}).get('id')
        if sid:
            counter[sid] += 1
    return counter


def audience_context(presets, angle=None, persona=None):
    """Words of the chosen angle and persona from the dossier presets (situations, label, angle label/promise) — the persona's day."""
    text = []
    if persona and persona in presets.get('personas', {}):
        p = presets['personas'][persona]
        text += [p.get('label', '')] + list(p.get('situations') or [])
    if angle and angle in presets.get('angles', {}):
        a = presets['angles'][angle]
        text += [a.get('label', ''), a.get('promise', '') or '', a.get('after_context', '') or '']
    return content_words(' '.join(text))


def fit(cat, row, context):
    """Which of the persona's/angle's own words make this surface native for them: the surface's own cues (surface_context_cues) and its
    category's cues that occur in the dossier situations. A relevance reading, not a performance claim (results come from learn)."""
    if not context:
        return []
    own = set((cat.get('surface_context_cues') or {}).get(row['id']) or [])
    return sorted(own & context) + sorted((set(cat['categories'][row['category']].get('context_cues') or []) & context) - own)


def recommend(cat, state=None, out=None, per_tier=2, exclude=(), context=None):
    counts = tried(out, state) if state is not None else {}
    rows = [r for r in surfaces(state).values() if usable(cat, r) and r['id'] not in exclude]
    matched = {r['id']: fit(cat, r, context) for r in rows}
    own = {r['id']: len(set(matched[r['id']]) & set((cat.get('surface_context_cues') or {}).get(r['id']) or []))
           for r in rows}
    rows.sort(key=lambda r: (-own[r['id']], -len(matched[r['id']]), counts.get(r['id'], 0), r['category'] == 'plain', r['id']))
    result = []
    for tier in cat['tiers']:
        for row in [r for r in rows if r['tier'] == tier][:per_tier]:
            hit = matched[row['id']]
            result.append(dict(value=row['id'], label_ru=row['label_ru'], tier=tier, tier_ru=cat['tiers'][tier]['label_ru'],
                               category=row['category'], why_ru=cat['categories'][row['category']]['why_ru'], tried=counts.get(row['id'], 0),
                               materials=row['materials'], people=row['people'], audience_fit=hit,
                               fit_ru=('в ситуациях досье этой персоны и угла: ' + ', '.join(hit)) if hit
                               else ('совпадений с ситуациями персоны нет — вариант для контраста' if context else None)))
    return result


def next_surfaces(out, state, n=3):
    cat = catalogue()
    recs = recommend(cat, state, out, per_tier=1)
    return dict(untried_first=True, n=n, recommendations=recs[:n],
                why_ru='Урок 5: необычная поверхность делает простой текст заметнее; завод предлагает ещё не пробованные поверхности из разных тиров.')


def doubts():
    """Real buyer objections researched in the dossier (§8): the quoted doubt, its theme and the ACKNOWLEDGE → REFRAME → NEW PERSPECTIVE
    line. Interview context for step 2 only — never ad copy (the message of step 3 still comes from the hook bank)."""
    from dossier import section
    rows, theme = [], None
    for line in section(8).splitlines():
        heading = re.match(r'^###\s+(.+?)\s*$', line)
        if heading:
            theme = heading.group(1)
            continue
        quote = re.match(r'^\s*\d+\.\s+\*\*"([^"]+)"\*\*', line)
        if quote:
            rows.append(dict(id='D%d' % (len(rows) + 1), doubt=quote.group(1), theme=theme, source='DOSSIER.md §8', status='context_only_not_approved_copy'))
            continue
        copy = re.search(r'\*Copy:\*\s*"([^"]+)"\s*→\s*"([^"]+)"\s*→\s*"([^"]+)"', line)
        if copy and rows and 'reframe' not in rows[-1]:
            rows[-1].update(acknowledge=copy[1], reframe=copy[2], perspective=copy[3])
    return [r for r in rows if r.get('reframe')]


def objection_for(presets, angle):
    """The buyer's doubt for this angle: the first dossier objection whose text matches the angle's route words (catalogue
    `doubt_routes`), with its researched reframe. Without a match — the first dossier doubt, marked unrouted."""
    rows = doubts()
    if not rows:
        return None
    words = [w.lower() for w in (catalogue().get('doubt_routes') or {}).get(angle, [])]
    for word in words:                       # route words in priority order, then dossier order
        for row in rows:
            if word in (row['doubt'] + ' ' + (row.get('theme') or '')).lower():
                return dict(objection=row['doubt'], reframe=row['reframe'], perspective=row['perspective'], theme=row['theme'], source=row['source'], doubt_id=row['id'])
    row = rows[0]
    return dict(objection=row['doubt'], reframe=row['reframe'], perspective=row['perspective'], theme=row['theme'], source=row['source'], doubt_id=row['id'], unrouted=True)


def options_for(presets, cat, step, answers, state=None, out=None):
    if step == 'product':
        return [dict(value=k, label_ru=v['label'], benefit=v.get('short_promise') or v.get('promise'), promise=v.get('promise'),
                     differentiator=(v.get('proof_points') or [None])[0]) for k, v in presets['angles'].items()][:6]
    angle = answers.get('product')
    if step == 'audience':
        rows = [(k, v) for k, v in presets['personas'].items() if v.get('dossier')]
        a = presets['angles'].get(angle, {})
        doubt = objection_for(presets, angle) or {}
        return [dict(value=k, label=re.sub(r'\s*\(.*?\)\s*$', '', v['label']), identity=v.get('dossier'),
                     pain=(v.get('situations') or [''])[0], dream=a.get('after_context'), objection=doubt.get('objection'), reframe=doubt.get('reframe'),
                     perspective=doubt.get('perspective'), objection_source=doubt.get('source'))
                for k, v in rows][:6]
    if step == 'message':
        five = hooks(presets, angle, answers.get('audience'))['five']
        return [dict(value=h['id'], text=h['text'], technique=h['technique'], technique_ru=cat['techniques'][h['technique']]['label_ru'] if h['technique'] else None, words=h['words']) for h in five]
    if step == 'surfaces':
        return recommend(cat, state, out, context=audience_context(presets, angle, answers.get('audience')))
    if step == 'mood':
        return [dict(value=k, label_ru=v['label_ru'], example=v['prompt']) for k, v in cat['moods'].items()]
    if step == 'material':
        rows = [get(sid, state) for sid in answers.get('surfaces', [])]
        common = [m for m in cat['materials'] if all(m in r['materials'] for r in rows)] if rows else list(cat['materials'])
        result = [dict(value={r['id']: r['default_material'] for r in rows}, label_ru='по умолчанию для каждой поверхности')]
        for m in common:                    # distinct applicable sets only; surfaces that allow one material yield fewer than three, honestly
            value = {r['id']: m for r in rows}
            if not any(o['value'] == value for o in result):
                result.append(dict(value=value, label_ru=cat['materials'][m]['label_ru'] + ' на всех трёх', example=cat['materials'][m]['prompt']))
        for r in rows:                      # up to six concrete, applicable examples: one surface changed, the rest at their defaults
            for m in r['materials']:
                if len(result) >= 6:
                    break
                value = {x['id']: x['default_material'] for x in rows}
                value[r['id']] = m
                if not any(o['value'] == value for o in result):
                    result.append(dict(value=value, label_ru=f"{cat['materials'][m]['label_ru']} на {r['label_ru']}, остальные по умолчанию", example=cat['materials'][m]['prompt']))
        return result[:6]
    if step == 'ratio':
        rec = cat['ratio']['recommended']
        return [dict(value='4:5', label_ru='лента Meta (рекомендуется)', recommended=rec['feed'] == '4:5'),
                dict(value='9:16', label_ru='Reels / Stories', recommended=False),
                dict(value='1:1', label_ru='квадрат ленты', recommended=False),
                dict(value='2:3', label_ru='инфографика 2:3 (ChatGPT или Nano Banana 2)', recommended=False),
                dict(value='16:9', label_ru='баннер 16:9 (только Nano Banana 2: ChatGPT не шире 3:2)', recommended=False)]
    if step == 'constraints':
        return [dict(value='none', label_ru='без ограничений — умолчания завода')] + [dict(value=k, label_ru=v['label_ru']) for k, v in cat['constraints'].items()][:5]
    raise ValueError('unknown step ' + step)


def normalize_answer(presets, cat, step, value, answers, state=None):
    """(ok, normalized, clarify). A vague or impossible answer returns three specific, applicable options instead of a rewrite."""
    if step == 'product':
        if value in presets['angles']:
            return True, value, []
        return False, None, [dict(value=k, label_ru=v['label']) for k, v in list(presets['angles'].items())[:3]]
    if step == 'audience':
        if value in presets['personas']:
            return True, value, []
        return False, None, [dict(value=k, label=v['label']) for k, v in list(presets['personas'].items()) if v.get('dossier')][:3]
    angle = answers['product']
    if step == 'message':
        hook = next((h for h in bank(presets, angle, gated=False) if h['id'] == value or h['text'] == value), None)
        if hook is None or not plannable(presets, hook):
            pool = sorted(bank(presets, angle), key=lambda h: (-len(content_words(str(value)) & content_words(h['text'])), word_count(h['text']), h['id']))
            return False, None, [dict(value=h['id'], text=h['text']) for h in pool if fits_length(cat, h['text'])][:3]
        if not fits_length(cat, hook['text']):
            near = shorter(presets, hook)
            if len(near) < 3:
                near += [h for h in sorted(bank(presets, angle), key=lambda h: (word_count(h['text']), h['id'])) if fits_length(cat, h['text']) and h['id'] not in {n['id'] for n in near}][:3 - len(near)]
            return False, None, [dict(value=h['id'], text=h['text'], close=('overlap' in h)) for h in near]
        return True, hook['id'], []
    if step == 'surfaces':
        ids = [x for x in value.split(',') if x] if isinstance(value, str) else list(value or [])
        try:
            rows = [get(sid, state) for sid in ids]
        except ValueError:
            rows = []
        if len(ids) == cat['campaign_size'] and len(set(ids)) == 3 and len(rows) == 3:
            return True, ids, []
        chosen = list(dict.fromkeys(r['id'] for r in rows))[:3]   # a surface listed twice is offered once
        seen = {r['category'] for r in rows}
        for rec in recommend(cat, state, per_tier=99, exclude=chosen, context=audience_context(presets, answers.get('product'), answers.get('audience'))):
            if len(chosen) >= 3:
                break
            if rec['category'] not in seen:
                chosen.append(rec['value']); seen.add(rec['category'])
        return False, None, [dict(value=sid, label_ru=get(sid, state)['label_ru'], category=get(sid, state)['category'], tier=get(sid, state)['tier']) for sid in chosen[:3]]
    if step == 'mood':
        if value in cat['moods']:
            return True, value, []
        return False, None, [dict(value=k, label_ru=v['label_ru']) for k, v in list(cat['moods'].items())[:3]]
    if step == 'material':
        rows = [get(sid, state) for sid in answers['surfaces']]
        if value in (None, 'default'):
            return True, {r['id']: r['default_material'] for r in rows}, []
        chosen = dict(value) if isinstance(value, dict) else {r['id']: value for r in rows}
        for row in rows:
            m = chosen.get(row['id'], row['default_material'])
            if m not in row['materials']:
                clarify = []
                for alt in alternatives(cat, row, m, k=6, state=state):
                    if len(clarify) >= 3:
                        break
                    if alt['surface'] != row['id'] and alt['surface'] in answers['surfaces']:
                        continue                      # a replacement must not duplicate a surface already chosen
                    fixed = {r['id']: (chosen.get(r['id']) if chosen.get(r['id']) in r['materials'] else r['default_material']) for r in rows}
                    if alt['surface'] == row['id']:
                        fixed[row['id']] = alt['material']
                        clarify.append(dict(value=fixed, label_ru=f"{alt['label_ru']} на {row['label_ru']}, остальные как выбрано"))
                    else:
                        swapped = [alt['surface'] if sid == row['id'] else sid for sid in answers['surfaces']]
                        fixed.pop(row['id'], None); fixed[alt['surface']] = alt['material']
                        clarify.append(dict(value=fixed, surfaces=swapped, label_ru=f"заменить {row['label_ru']} на {alt['label_ru']}"))
                return False, None, clarify
        return True, {r['id']: chosen.get(r['id'], r['default_material']) for r in rows}, []
    if step == 'ratio':
        try:                                  # 16:9 is planned on Nano Banana 2 (ChatGPT draws at most 3:2); the spec says so
            return True, check_ratio(cat, value), []
        except ValueError as exc:
            return False, None, [dict(value=r, label_ru=('рекомендуется' if r == cat['ratio']['default'] else ''),
                                      reason=f'{value!r}: {exc}') for r in RATIOS]
    if step == 'constraints':
        names = [] if value in (None, 'none', [], '') else ([x for x in value.split(',') if x] if isinstance(value, str) else list(value))
        try:
            return True, check_constraints(cat, [get(sid, state) for sid in answers['surfaces']], names), []
        except ValueError:
            return False, None, [dict(value=k, label_ru=v['label_ru']) for k, v in list(cat['constraints'].items())[:3]]
    raise ValueError('unknown step ' + step)


def interview(presets, answers, state=None, out=None):
    """One numbered question per call; answers given ahead of time are remembered and never asked again. A clarify option that
    changes the surfaces carries `surfaces`; apply it to the answers together with its `value`."""
    cat = catalogue()
    answers = dict(answers or {})
    unknown = set(answers) - set(STEPS)
    if unknown:
        raise ValueError('unknown interview keys: ' + ', '.join(sorted(unknown)))
    remembered = [k for k in STEPS if k in answers]
    normalized = {}
    for number, step in enumerate(STEPS, 1):
        ru, en = QUESTIONS[step]
        if step in answers:
            ok, value, clarify = normalize_answer(presets, cat, step, answers[step], normalized, state)
            if not ok:
                return dict(done=False, step=number, of=len(STEPS), key=step, question_ru=ru, question_en=en,
                            answered_as=answers[step], clarify=clarify,
                            note='Ответ расплывчатый или неисполнимый: выберите один из трёх конкретных вариантов; завод не переписывает ваш выбор.',
                            remembered=remembered)
            normalized[step] = value
            continue
        examples = options_for(presets, cat, step, normalized, state, out)[:6]
        shortage = len(examples) < 3
        return dict(done=False, step=number, of=len(STEPS), key=step, question_ru=ru, question_en=en, examples=examples,
                    remembered=remembered, shortage=shortage,
                    rule=f'Один вопрос за сообщение; вариантов: {len(examples)}'
                         + (' — меньше трёх: у выбранных значений нет других исполнимых вариантов (например, цифровые поверхности допускают один '
                            'материал); ответьте одним из них, своим значением или смените предыдущий ответ' if shortage else ' (3–6)')
                         + '; ответьте значением из variants или своим, завод проверит.')
    spec = dict(hook=normalized['message'], persona=normalized['audience'], surfaces=normalized['surfaces'], mood=normalized['mood'],
                material=normalized['material'], ratio=normalized['ratio'], constraints=normalized['constraints'], route='generated',
                model='nano_banana_2' if normalized['ratio'] == '16:9' else 'chatgpt')
    preview = plan(presets, spec, out or HERE / 'out', state or HERE / 'state', write=False)
    model_note = ('16:9 рисует только Nano Banana 2 (кредиты Higgsfield по котировке и согласию Max); ChatGPT не шире 3:2'
                  if spec['model'] != 'chatgpt' else None)
    return dict(done=True, step=len(STEPS), of=len(STEPS), spec=spec, remembered=remembered, model_note=model_note,
                prompts=[i['prompt'] for i in preview['items']], technique=preview['plan']['technique'], notes=preview['plan']['notes'],
                next='python factory.py surface plan --file spec.json', rule='Ровно три промпта, по одному на поверхность; сообщение один раз, без терминов фреймворков.')


# ---------------------------------------------------------------- human-authored surfaces (quick idea → prompt)

def draft(spec, state):
    cat = catalogue()
    row = {k: spec.get(k) for k in ('id', 'category', 'tier', 'label_ru', 'setting', 'text_zone', 'interaction', 'materials', 'default_material', 'camera', 'people')}
    row.update(risk=list(spec.get('risk') or []), status='draft', source='draft', idea=str(spec.get('idea') or ''), drafted_at=now_iso())
    if not row['tier']:
        row['tier'] = 'bold_disruptive' if row['category'] in ('nature', 'body', 'unusual', 'city') else 'relatable_native'
    if row['people'] is None:
        row['people'] = 'none'
    if not row['default_material'] and row['materials']:
        row['default_material'] = row['materials'][0]
    errors = lint_row(row, None, human=True)
    if errors:
        raise ValueError('; '.join(errors))
    if any(r['id'] == row['id'] for r in cat['surfaces']) or row['id'] in POLICY:
        raise ValueError('catalogue surface exists: ' + row['id'])
    with state_lock(Path(state)):
        data = drafts(state)
        if any(r['id'] == row['id'] for r in data['surfaces']):
            raise ValueError('draft already exists; do not overwrite human review')
        data['surfaces'].append(row)
        write_json(Path(state) / 'surface-drafts.json', data)
    return row


def approve(sid, state, reviewer, reason):
    check_reviewer(reviewer, reason)
    with state_lock(Path(state)):
        data = drafts(state)
        row = next((r for r in data['surfaces'] if r['id'] == sid), None)
        if row is None or row['status'] != 'draft':
            raise ValueError('only a draft surface can be approved')
        errors = lint_row(row, None, human=True)
        if errors:
            raise ValueError('; '.join(errors))
        row['status'] = 'active'
        row['review'] = dict(reviewer=reviewer, reason=reason, at=now_iso(), row_sha256=digest(frozen_row(row)))
        write_json(Path(state) / 'surface-drafts.json', data)
    return row


# ---------------------------------------------------------------- CLI

def listing(state, category=None):
    cat = catalogue()
    rows = [dict(r, usable=usable(cat, r), blocking_risks=blocking_risks(r)) for r in surfaces(state).values() if category in (None, r['category'])]
    return dict(word_range=cat['word_range'], campaign_size=cat['campaign_size'], ratio=dict(cat['ratio'], inventory=list(RATIOS)),
                categories={k: dict(v, surfaces=[r['id'] for r in rows if r['category'] == k]) for k, v in cat['categories'].items() if category in (None, k)},
                tiers=cat['tiers'], surfaces=rows, materials=cat['materials'], moods=cat['moods'], constraints=cat['constraints'],
                techniques=cat['techniques'], policy=POLICY, max_decisions=cat.get('max_decisions', {}), lesson_examples=cat['lesson_examples'],
                review_rule='every generated-route batch (mode text_on_surface) needs Max\'s exact prompt review (surface review) before gen; '
                            'overlay batches follow the wave-41 route (formats plates → formats render → visual review → verdict)')


def cmd(a):
    from prompt_builder import load_presets
    try:
        presets = load_presets()
        if a.action == 'list':
            result = listing(a.state, a.category)
        elif a.action == 'hooks':
            result = hooks(presets, a.angle, a.persona, a.technique)
        elif a.action == 'interview':
            answers = read_json(Path(a.file)) if a.file else {}
            result = interview(presets, answers, a.state, a.out)
            if a.save and result.get('done'):
                write_json(Path(a.save), result['spec'])
            if a.prompts_only and result.get('done'):
                print('\n\n'.join(result['prompts']))
                return 0
        elif a.action == 'plan':
            spec = read_json(Path(a.file)) if a.file else {}
            if not isinstance(spec, dict):
                raise ValueError('plan file must be a JSON object')
            for key in ('hook', 'surfaces', 'material', 'letterform', 'texture', 'mood', 'ratio', 'persona', 'objects', 'route', 'model', 'copy'):
                value = getattr(a, key, None)
                if value not in (None, []):
                    spec[key] = value
            if a.constraint:
                spec['constraints'] = a.constraint
            result = plan(presets, spec, a.out, a.state)
        elif a.action == 'draft':
            result = draft(read_json(Path(a.file)), a.state)
        elif a.action == 'approve':
            result = approve(a.id, a.state, a.reviewer, a.reason)
        elif a.action == 'review':
            result = review_items(a.batch, a.state, a.reviewer, a.evidence, a.ids.split(',') if a.ids else None)
        elif a.action == 'freeze':
            result = freeze_table()
            if a.print_source:
                print(result['module_source'])
                return 0
            if a.check and result['drift']:
                print('scene drift from surfaces_policy.SCENE_SHA256: ' + ', '.join(result['drift']), file=sys.stderr)
                return 3
            result.pop('module_source')
        else:
            result = next_surfaces(a.out, a.state, a.n)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(str(exc), file=sys.stderr)
        return 3


def register(sp, common):
    p = sp.add_parser('surface', help='lesson 5: text on a surface — catalogue, hooks, interview, plans, Max review; copy only from the hook bank')
    sub = p.add_subparsers(dest='action', required=True)
    helps = {'list': 'surface catalogue with categories, tiers, materials, moods, constraints, code policy and Max decisions',
             'hooks': 'bank hooks of 3–10 words that pass the plan gates, grouped by the five lesson techniques',
             'interview': 'the eight-step lesson interview; answers JSON in, next question or final spec out',
             'plan': 'one sample or exactly three creatives on three different surfaces; nothing is generated; Max review follows',
             'draft': 'register a human-described surface idea; unusable until human approval',
             'approve': 'human approval of a drafted surface',
             'review': 'Max reads the exact prompts of a text-on-surface batch (required before gen; recorded in the state ledger)',
             'next': 'untried surfaces from different tiers',
             'freeze': 'frozen scene table of the catalogue (surfaces_policy.SCENE_SHA256): --print gives the module source, --check exits 3 on drift'}
    for action, text in helps.items():
        s = sub.add_parser(action, help=text)
        common(s)
        s.set_defaults(fn=cmd)
        if action == 'list':
            s.add_argument('--category', help='filter: plain, interfaces, household, city, nature, body, unusual')
        if action == 'hooks':
            s.add_argument('--angle', required=True, help='dossier angle, e.g. spam_calls')
            s.add_argument('--persona', help='persona ID to prefer its hooks')
            s.add_argument('--technique', help='curiosity_gap, pain_dream, value_framing, identity_trigger or pattern_disruption')
        if action == 'interview':
            s.add_argument('--file', help='answers JSON: product, audience, message, surfaces, mood, material, ratio, constraints')
            s.add_argument('--save', help='write the final plan spec JSON here when the interview is complete')
            s.add_argument('--prompts-only', action='store_true', help='when complete, print only the three final prompts as three paragraphs')
        if action == 'plan':
            s.add_argument('--file', help='plan spec JSON (from the interview); flags below override its fields')
            s.add_argument('--hook', help='bank hook ID or exact text, 3–10 words')
            s.add_argument('--surfaces', help='comma-separated surface IDs: one sample or three clearly different surfaces')
            s.add_argument('--material', help='one material for all surfaces; defaults are per surface')
            s.add_argument('--letterform', help='sans, serif, handwritten, marker, stencil or script')
            s.add_argument('--texture', help='clean, rough, smudged, wet, grainy or imperfect')
            s.add_argument('--mood', help='clean_ugc, editorial_minimal, warm_morning, high_contrast, nostalgic_film or raw_smartphone')
            s.add_argument('--ratio', help='1:1, 4:5 (default), 9:16, 2:3 or 16:9 (16:9: Nano Banana 2 only; overlay route: base three only)')
            s.add_argument('--persona', help='persona ID for audience cues')
            s.add_argument('--objects', help='for arranged_objects: which unbranded objects form the letters')
            s.add_argument('--constraint', action='append', help='campaign constraint; repeatable')
            s.add_argument('--route', help='generated (default) or overlay (textless plate + local text, wave-41 static_formats batch)')
            s.add_argument('--copy', help='overlay only: hook (default, the chosen hook alone) or concept (add the concept bank lines)')
            s.add_argument('--model', help='chatgpt (default, 0 credits), nano_banana_2 / nano_banana_pro or gpt_image_2 (credits, consent at gen)')
        if action == 'draft':
            s.add_argument('--file', required=True, help='surface idea JSON: id, category, setting, text_zone, interaction, materials, camera, people, label_ru, idea')
        if action == 'approve':
            s.add_argument('id', help='draft surface ID')
            s.add_argument('--reviewer', required=True, help='human reviewer, never an agent')
            s.add_argument('--reason', required=True, help='human review evidence (at least 12 characters)')
        if action == 'review':
            s.add_argument('--batch', required=True, help='text_on_surface batch directory')
            s.add_argument('--reviewer', required=True, help='Max (or another human), never an agent')
            s.add_argument('--evidence', required=True, help='the words of the human who read the exact prompts (at least 12 characters)')
            s.add_argument('--ids', help='comma-separated item IDs; default all items')
        if action == 'next':
            s.add_argument('--n', type=int, default=3, help='how many untried surfaces to suggest')
        if action == 'freeze':
            s.add_argument('--print', dest='print_source', action='store_true', help='print surfaces_policy.py source for the current catalogue')
            s.add_argument('--check', action='store_true', help='exit 3 when the catalogue scenes drifted from the frozen table')
