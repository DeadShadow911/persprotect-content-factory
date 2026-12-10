"""Lesson 6: the emotional hook — a UGC clip whose first two seconds are a strong, real-feeling emotion.

The lesson as a factory route, built like lesson 4 (`physical_hook.py`): catalog → locked card → subscription first frame →
actual-frame QC → model-aware image-to-video prompt → Max's request review and amount consent → finished-video QC → optional
caption burned in locally → human verdict on the final file's SHA-256.
Lesson elements: five emotions (crying, anger, breakdown, laugh of relief, joy), first- or third-person delivery, a speech or a
no-speech branch (no speech: emotion → visible consequences → final point; speech: 1–2 short context lines → main message →
resolution), an optional one-line caption, native domestic staging. Rules the factory adds: the hero is a synthetic actor and never
a real customer; spoken lines and the caption are exact bank strings in their role ("free" only in the closing CTA); nothing in frame
carries readable text; a positive emotion ends only in a decision (no product screen, no promised result); the catalog's content
is pinned (`REVIEWED`) so an edited JSON never becomes generator prose; nothing a critic writes reaches a prompt.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import sys

from core import HERE, read_json, write_json, now_iso, unattended, state_lock
from lesson_models import digest, sha
from physical_catalog import VIDEO_MODELS as _PHYSICAL_MODELS
# Lesson 6 part 2: Kling 3.0 per the captured Higgsfield schemas (19.10.2026); physical_catalog keeps its own entries untouched.
VIDEO_MODELS = dict(_PHYSICAL_MODELS,
                    kling3_0=dict(name='Kling 3.0 I2V', schema='captured 19.10.2026', start_frame='start_image', min_duration=3, max_duration=15,
                                  params={'sound': 'on', 'mode': 'pro'}),
                    kling_o3_image_reference=dict(name='Kling 3.0 Omni', schema='captured 19.10.2026', start_frame='image_references', min_duration=3,
                                                  max_duration=15, params={'sound': 'on', 'mode': 'pro'}))

CATALOG = HERE / 'presets/emotion_hooks.json'
VERSION = 2
# sha256 of json.dumps(catalog, sort_keys=True, ensure_ascii=False) for the reviewed lesson-6 catalog (wave 47, 19.10.2026).
REVIEWED = 'f1f0875861b5d6f2575526ac82f286a55503541456324ca4baa758859abfab81'
FACTS = dict(emotion=('crying', 'anger', 'breakdown', 'relief_laugh', 'joy', 'neutral', 'other'),
             intensity=('low', 'medium', 'high'), face_size=('closeup', 'medium', 'wide', 'not_visible'),
             perspective=('selfie', 'observer', 'unclear'), setting=('domestic', 'other'), people=('one', 'two_or_more'),
             readable_text=(False, True), product_screen=(False, True), scene_match=(True, False), hands_match=(True, False))
VIDEO_FACTS = dict(emotion_at_start=FACTS['emotion'], intensity_at_start=FACTS['intensity'], consequence_visible=(True, False),
                   ending=('calm', 'decision', 'contrast', 'other'), readable_text=(False, True), product_screen=(False, True),
                   single_shot=(True, False), same_room=(True, False), same_hero=(True, False), extra_people=(False, True),
                   speaker=('hero_to_lens', 'observer_offscreen', 'nobody'))
FIRST = re.compile(r"\b(i|i'm|i've|i'd|i'll|me|my|mine|myself|we|our|us)\b", re.I)
HERO3 = re.compile(r"\b(he|she|him|her|his|hers)\b", re.I)
WORD = re.compile(r"[A-Za-z0-9']+")
TOKEN = re.compile(r"\w+(?:'\w+)*", re.U)
INVARIANTS = ['the same hero, face and clothes as the first frame', 'the same room, light and camera position', 'the same props on the table']
MAX_WORDS_PER_SECOND = 3.3   # a natural emotional delivery; faster reads as rushed, and a scripted line would be cut by the model
MAX_HEARD_WORDS_PER_SECOND = 4.5   # a heard line faster than this is gabbled, whatever its span
ASR_OVERLAP = 0.15           # seconds two consecutive lines may overlap in ASR timing
SPAN_SLACK = 0.8             # seconds a spoken line may start early or run late against its span
HERO = 'a real-looking synthetic adult actor (casting only; never presented as a real customer or a testimonial)'


def canonical(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()


def catalog():
    data = read_json(CATALOG, None)
    if not isinstance(data, dict) or data.get('lesson') != 'L6':
        raise ValueError('presets/emotion_hooks.json missing or not the lesson-6 catalog')
    if canonical(data) != REVIEWED:
        raise ValueError('presets/emotion_hooks.json differs from the reviewed catalog pinned in emotion_hook.REVIEWED; change it only in a development task')
    return data


def catalog_findings(data):
    """Prose the generator will read must not carry product promises, testimonials or quoted text."""
    bad = []
    rules = [w.lower() for w in data.get('catalog_rules', {}).get('forbidden_prose', [])]
    def walk(v, where):
        if isinstance(v, dict):
            for k, x in v.items():
                if k not in ('catalog_rules', 'note', 'positive_rule_ru', 'line_roles_ru') and not k.endswith('_ru'):
                    walk(x, where + '.' + k)
        elif isinstance(v, list):
            for i, x in enumerate(v):
                walk(x, f'{where}[{i}]')
        elif isinstance(v, str):
            low = v.lower()
            bad.extend(f'{where}: «{w}»' for w in rules if w in low)
            if '"' in v or '“' in v:
                bad.append(f'{where}: quoted text')
    walk(data, 'catalog')
    return bad


def words(text):
    return len(WORD.findall(text))


def tokens(text):
    import unicodedata
    return TOKEN.findall(unicodedata.normalize('NFKC', text).casefold().replace('’', "'"))


def pronoun_fit(text, perspective):
    """The hero speaks as "I" (others may be "they"); an observer never speaks as the hero (no I/my/we) and never as "he/she" is
    needed either — third-person lines are neutral or about the scene."""
    if perspective == 'third_person':
        return not FIRST.search(text)
    return not HERO3.search(text)


def role_fit(presets, text, role):
    """'free' belongs to the closing CTA only (lint field rule); context, message and caption never carry it."""
    return role == 'cta' or 'free' not in text.lower()


def bank_lines(presets, angle, perspective, limits, role='line'):
    from surfaces import plannable
    lo, hi = limits
    return [h for h in presets['hooks'] if h['angle'] == angle and h.get('use', True) and h.get('status') != 'draft'
            and lo <= words(h['text']) <= hi and plannable(presets, h) and pronoun_fit(h['text'], perspective) and role_fit(presets, h['text'], role)]


def bank_ctas(presets):
    from copy_bank import fragments
    return sorted({t for t, src in fragments(presets).items() if any(':cta' in s or s.endswith('cta') for s in src)})


def start(angle):
    from prompt_builder import load_presets
    p, cat = load_presets(), catalog()
    if angle not in cat['situations']:
        raise ValueError('unknown angle; one of ' + ', '.join(cat['situations']))
    sit = cat['situations'][angle]
    return dict(angle=angle, scene=sit['scene'], emotions={e: dict(label_ru=cat['emotions'][e]['label_ru'], endings=cat['emotions'][e]['endings'],
                                                                     consequence=sit['consequences'][e]) for e in sit['emotions']},
                perspectives={k: v['label_ru'] for k, v in cat['perspectives'].items()}, speech={k: v['label_ru'] for k, v in cat['speech'].items()},
                endings={k: v['label_ru'] for k, v in cat['endings'].items()}, positive_rule_ru=cat['positive_rule_ru'], line_roles_ru=cat['line_roles_ru'],
                lines={k: [dict(id=h['id'], text=h['text']) for h in bank_lines(p, angle, k, cat['line_words'])] for k in cat['perspectives']},
                captions={k: [dict(id=h['id'], text=h['text']) for h in bank_lines(p, angle, k, cat['caption_words'], 'caption')] for k in cat['perspectives']},
                ctas=bank_ctas(p), durations=cat['durations'], models=list(VIDEO_MODELS),
                note='Hero = synthetic adult actor, never a real customer; spoken lines and caption are exact bank strings; no readable text in frame.')


def lock(angle, emotion, perspective, speech, ending, model='seedance_2_0', duration=10, context=None, message=None, resolution=None, caption=None,
         shots='single'):
    """shots=None re-creates a card locked before wave 49 (no Kling timing contract; it keeps the wave-47 emotion_v1 prompt)."""
    from prompt_builder import load_presets
    p, cat = load_presets(), catalog()
    problems = catalog_findings(cat)
    if problems:
        raise ValueError('catalog prose breaks the product rules: ' + '; '.join(problems[:3]))
    if angle not in cat['situations']:
        raise ValueError('unknown angle')
    sit = cat['situations'][angle]
    if emotion not in sit['emotions']:
        raise ValueError(f'{emotion} does not fit the {angle} situation; choose from ' + ', '.join(sit['emotions']))
    if ending not in cat['emotions'][emotion]['endings']:
        raise ValueError(f'{emotion} ends only in ' + ', '.join(cat['emotions'][emotion]['endings']) + ': ' + cat['positive_rule_ru'])
    if perspective not in cat['perspectives'] or speech not in cat['speech']:
        raise ValueError('perspective: first_person | third_person; speech: none | speech')
    if model not in VIDEO_MODELS:
        raise ValueError('model: ' + ', '.join(VIDEO_MODELS))
    limits = VIDEO_MODELS[model]
    import kling_route as K
    kling = model in K.MODELS and shots is not None
    if shots is not None and shots not in (K.MODELS[model]['shots'] if model in K.MODELS else ('single',)):
        raise ValueError(f"{limits['name']}: shots " + ', '.join(K.MODELS[model]['shots'] if model in K.MODELS else ('single',)))
    allowed = range(limits['min_duration'], limits['max_duration'] + 1) if kling else cat['durations']
    if type(duration) is not int or duration not in allowed or not limits['min_duration'] <= duration <= limits['max_duration']:
        raise ValueError(f"duration: {'whole seconds' if kling else 'one of ' + str(cat['durations'])} within {limits['name']} "
                         f"{limits['min_duration']}..{limits['max_duration']} s")
    pool = {h['id']: h for h in bank_lines(p, angle, perspective, cat['line_words'])}
    lines = None
    if speech == 'none':
        if context or message or resolution:
            raise ValueError('the no-speech branch carries no spoken lines')
    else:
        ctx = list(context or [])
        sp = cat['speech']['speech']
        if not sp['context_min'] <= len(ctx) <= sp['context_max'] or any(c not in pool for c in ctx) or message not in pool or message in ctx:
            raise ValueError(f"speech: {sp['context_min']}–{sp['context_max']} context lines and one different message line, all bank hook IDs of "
                             f"{angle} that fit {perspective} and carry no 'free' (see start --angle {angle})")
        if resolution not in bank_ctas(p):
            raise ValueError('resolution: one exact bank CTA (see start)')
        from lint import lint_item
        script = dict(hook=pool[message]['text'], sub=' '.join(pool[c]['text'] for c in ctx), cta=resolution)
        blocks = [f['rule'] for f in lint_item(script, pool[message], p['guardrails']) if f['level'] == 'block']
        if blocks:
            raise ValueError('the spoken script as a whole fails the dossier lint: ' + ', '.join(blocks))
        lines = dict(context=[pool[c]['text'] for c in ctx], context_ids=ctx, message=pool[message]['text'], message_id=message, resolution=resolution)
    cap = None
    if caption:
        caps = {h['id']: h for h in bank_lines(p, angle, perspective, cat['caption_words'], 'caption')}
        if caption not in caps:
            raise ValueError("caption: one bank hook ID of 3–12 words for this angle and delivery, without 'free', or none")
        cap = dict(id=caption, text=caps[caption]['text'])
    e, per, end = cat['emotions'][emotion], cat['perspectives'][perspective], cat['endings'][ending]
    body = e['body_selfie'] if perspective == 'first_person' else e['body']      # one hand holds the phone in a selfie
    hold = 0.6
    t_end = duration - hold
    t_cons = cat['qc']['hook_seconds']
    t_final = round(max(t_cons + 1.5, t_end - 2.5), 2)
    spans = None
    if lines:                                     # the speech gets the time its words need; the visual resolution starts with the message
        n_ctx = sum(len(tokens(c)) for c in lines['context'])
        n_end = len(tokens(lines['message'])) + len(tokens(lines['resolution']))
        s0 = round(t_cons + 0.2, 2)
        if (n_ctx + n_end) / (t_end - s0) > MAX_WORDS_PER_SECOND:
            raise ValueError(f'{n_ctx + n_end} spoken words do not fit {t_end - s0:.1f} s at a natural pace (≤ {MAX_WORDS_PER_SECOND} words/s): '
                             'choose shorter bank lines, one context line or a longer duration')
        split = round(s0 + (t_end - s0) * n_ctx / (n_ctx + n_end), 2)
        spans = dict(context=[s0, split], final=[split, t_end])
        t_final = round(min(max(split, t_cons + 1.5), t_end - 1.5), 2)
    beats = [dict(start=0, end=t_cons, role='hook', action=f"{e['face']}; {body} — the emotion is already at its peak in the first frame"),
             dict(start=t_cons, end=t_final, role='consequence', action=sit['consequences'][emotion]),
             dict(start=t_final, end=t_end, role='final', action=end['action']),
             dict(start=t_end, end=duration, role='hold', action=end['rest'])]
    if lines:
        who = 'the hero says' if perspective == 'first_person' else 'the observer behind the camera says'
        beats[1]['action'] += f"; {who} the context line{'s' if len(lines['context']) > 1 else ''}"
        beats[2]['action'] += f'; {who} the main message, then the closing line'
    card = dict(recipe='emotion_hook', catalog=VERSION, catalog_sha256=REVIEWED, angle=angle, emotion=emotion, perspective=perspective, speech=speech,
                ending=ending, model=model, target_video_model=limits['name'], duration=duration, ratio='9:16', scene=sit['scene'], trigger=sit['trigger'],
                face=e['face'], body=body, emotion_sound=e['sound'], valence=e['valence'], consequence=sit['consequences'][emotion],
                ending_action=end['action'], rest=end['rest'], camera=per['camera'], camera_key=per['camera_key'], staging=cat['staging'],
                first_frame_rule=cat['first_frame_rule'], beats=beats, lines=lines, speech_spans=spans, caption=cap, hero=HERO,
                **({'shots': shots} if kling else {}))
    if kling:                                     # the lesson's timing and language rules for Kling, checked when the card is locked
        K.card_language(card)
        K.check_timing(card, model)
    return card


def verify_card(card):
    """Every field of a card is the catalog compiler's own; anything else is refused at every later step."""
    if card.get('catalog') != VERSION or card.get('recipe') != 'emotion_hook':
        raise ValueError('not a current lesson-6 card: lock it again')
    lines = card.get('lines') or {}
    expected = lock(card['angle'], card['emotion'], card['perspective'], card['speech'], card['ending'], card['model'], card['duration'],
                    lines.get('context_ids'), lines.get('message_id'), lines.get('resolution'), (card.get('caption') or {}).get('id'),
                    card.get('shots'))
    changed = sorted(k for k in set(expected) | set(card) if card.get(k) != expected.get(k))
    if changed:
        raise ValueError('card differs from the catalog compiler: ' + ', '.join(changed))
    return expected


def image_prompt(card):
    """The first frame: the emotion at its peak, nothing explained, no readable text anywhere."""
    observer = (' The person filming stays behind the camera; nobody else is in frame.' if card['perspective'] == 'third_person'
                else ' One hand holds the phone that films; nobody else is in frame.')
    return (f"Vertical 9:16 photograph: the first frame of an unpolished phone clip, {card['camera']}. {card['staging'][0].upper() + card['staging'][1:]}. "
            f"Scene: {card['scene']}. The hero, {card['hero']}, is at the peak of the moment: {card['face']}; {card['body']}. "
            f"The emotion reads instantly; nothing is explained.{observer} "
            "No text, letters, numbers, captions, logos or watermarks anywhere; every screen, page and package stays unreadable. "
            "Natural window or lamp light, true-to-life skin, no beauty retouching, no studio lighting.")


def keyframe(card, out, state):
    """A subscription (0-credit) first frame through the static pipeline; the card rides in the snapshot and is re-verified at send."""
    import explore
    from lessons_static import save_items
    verify_card(card)
    it = deepcopy(explore.plan(4, angle=card['angle'], no_refs=True, out=out, state=state)['items'][0])
    it.update(prompt=image_prompt(card), hook='', hook_id=None, copy={}, ratio='9:16', model='chatgpt_imagegen', est_credits=0, refs=[],
              kind='emotion_keyframe', textless=True)
    it['effective_snapshot'].update(emotion_hook=deepcopy(card), copy={}, hook='', hook_id=None, ratio='9:16', refs=[])
    return save_items([it], out, state, 'emotion_keyframe', recipe='emotion_hook')


def keyframe_flags(item):
    try:
        s = item['effective_snapshot']
        card = s['emotion_hook']
        verify_card(card)
        from lesson_models import visible_strings
        if (item['prompt'] != image_prompt(card) or item.get('copy') != {} or s.get('copy') != {} or item['model'] != 'chatgpt_imagegen'
                or item['est_credits'] != 0 or item.get('refs') or visible_strings(item['prompt'])):
            return ['emotion_keyframe_contract']
    except (ValueError, KeyError, TypeError):
        return ['emotion_keyframe_contract']
    return []


def english(answer, where):
    from physical_hook import english as en
    return en(answer, where)


def frame_defects(card, facts):
    want = 'selfie' if card['perspective'] == 'first_person' else 'observer'
    bad = []
    if facts['emotion'] != card['emotion']:
        bad.append(f"the frame shows {facts['emotion']}, the card asks for {card['emotion']}")
    if facts['intensity'] == 'low':
        bad.append('the emotion is too weak to be the hook')
    if facts['face_size'] in ('wide', 'not_visible'):
        bad.append('the face is not large enough to read the emotion')
    if facts['perspective'] != want:
        bad.append(f"the camera reads as {facts['perspective']}, the card asks for {want}")
    if facts['setting'] != 'domestic':
        bad.append('not a domestic interior')
    if facts['people'] != 'one':
        bad.append('more than one person in frame')
    if facts['readable_text']:
        bad.append('readable text in frame')
    if facts['product_screen']:
        bad.append('a product screen or result is shown')
    if not facts['scene_match']:
        bad.append('the scene is not the catalog situation')
    if not facts['hands_match']:
        bad.append('the hands contradict the card (a selfie keeps one hand on the phone)')
    return bad


def check_facts(facts, table):
    if not isinstance(facts, dict) or set(facts) != set(table) or any(type(facts[k]) is not type(table[k][0]) or facts[k] not in table[k] for k in table):
        raise ValueError('QC facts must use exactly the listed values')


def ratio_ok(path):
    from imagecheck import read_dimensions
    w, h = read_dimensions(path)
    q = catalog()['qc']
    return abs(w / h - q['ratio'][0] / q['ratio'][1]) <= q['ratio_tolerance'] * q['ratio'][0] / q['ratio'][1]


def ocr_consistent(read):
    """An OCR record whose status follows from its own lines: pass only for an empty reading, fail for any text."""
    if not isinstance(read, dict) or not isinstance(read.get('ocr_lines'), list) or any(not isinstance(x, str) for x in read['ocr_lines']):
        return False
    return read.get('status') == ('pass' if not [x for x in read['ocr_lines'] if x.strip()] else 'fail')


def ocr_empty(path, reader=None):
    from textcheck import ocr
    lines = (reader or ocr)(Path(path))
    if lines is None:
        return dict(status='unavailable', ocr_lines=None)
    return dict(status='pass' if not [l for l in lines if l.strip()] else 'fail', ocr_lines=lines)


def qc(card, image, state, runner=None, reader=None):
    """The actual first frame is the source of truth: the critic states enumerated facts only; OCR independently confirms no text;
    the pixel size confirms 9:16. Status is derived from those facts, never taken from the critic."""
    from cp_runtime import codex_json, config
    from imagecheck import verify_image
    verify_card(card)
    image = Path(image)
    if not verify_image(image)['ok']:
        raise ValueError('actual decoded image required')
    before = sha(image)
    hands = 'one hand holds the phone that films' if card['perspective'] == 'first_person' else 'both hands free as described'
    prompt = ('Inspect the ACTUAL image. Answer in English only. Return JSON {facts:{' + ', '.join(
        k + ':' + ('boolean' if type(v[0]) is bool else '|'.join(v)) for k, v in FACTS.items()) + '}}. '
        'emotion: the dominant emotion on the face. intensity: how strong it reads at a glance. face_size: closeup when the face fills a large part of the frame. '
        'perspective: selfie when the person holds the camera or looks into it; observer when someone else films them. setting: domestic for a real home interior. '
        'people: how many people are visible. readable_text: any letters, numbers or words can be read anywhere. product_screen: a product screen, a result, a logo or an app UI is shown. '
        f'scene_match: the scene is the one described in the plan. hands_match: {hands}. State facts only. Plan: '
        + json.dumps(dict(scene=card['scene'], emotion=card['emotion'], perspective=card['perspective']), ensure_ascii=False))
    answer = (runner or codex_json)(prompt, [image], state, model=config()['critic_model'])
    if not isinstance(answer, dict) or set(answer) != {'facts'}:
        raise ValueError('QC schema mismatch: only enumerated facts are accepted')
    check_facts(answer['facts'], FACTS)
    if sha(image) != before:
        raise ValueError('image changed during QC')
    read = ocr_empty(image, reader)
    if read['status'] == 'unavailable':
        raise ValueError('OCR engine unavailable: "no text in frame" is not confirmed; run QC where Windows OCR works')
    blocking = derive_blocking(card, answer['facts'], read, ratio_ok(image))
    result = dict(facts=answer['facts'], ocr=read, ratio_9x16=ratio_ok(image), blocking=blocking, status='FIX FIRST' if blocking else 'PASS',
                  image_sha256=before, card_sha256=digest(card), advisory=True)
    result['qc_sha256'] = digest(result)
    return result


def derive_blocking(card, facts, read, ratio):
    return (frame_defects(card, facts) + (['OCR reads text in the frame: ' + ' / '.join(read['ocr_lines'])] if read.get('status') == 'fail' else [])
            + ([] if read.get('status') == 'pass' else ['no OCR confirmation that the frame carries no text'] if read.get('status') != 'fail' else [])
            + ([] if ratio else ['the image is not 9:16']))


def spoken(card):
    lines = card.get('lines')
    return [] if not lines else lines['context'] + [lines['message'], lines['resolution']]


def sound(card):
    cat = catalog()
    if card['speech'] == 'none':
        return cat['speech']['none']['sound'] + '; ' + card['emotion_sound']
    voice = 'the hero speaks to the lens' if card['perspective'] == 'first_person' else 'the observer behind the camera speaks quietly'
    return (f"{card['emotion_sound']}; then {voice}, in order and word for word: " + ' / '.join(json.dumps(l, ensure_ascii=False) for l in spoken(card))
            + '; natural room tone, no music, no voice-over narrator')


def verify_qc(card, qc_result, image):
    """A QC record is accepted only if its status follows from its own facts, OCR and pixel size — a hand-edited PASS is refused."""
    if qc_result.get('qc_sha256') != digest({k: v for k, v in qc_result.items() if k != 'qc_sha256'}):
        raise ValueError('QC record changed')
    check_facts(qc_result.get('facts'), FACTS)
    if qc_result['card_sha256'] != digest(card) or sha(image) != qc_result['image_sha256']:
        raise ValueError('QC/card/frame changed')
    if qc_result.get('ratio_9x16') != ratio_ok(image) or not ocr_consistent(qc_result.get('ocr')) or qc_result['ocr']['status'] != 'pass':
        raise ValueError('QC lacks the OCR and size confirmation of this frame')
    derived = derive_blocking(card, qc_result['facts'], qc_result['ocr'], qc_result['ratio_9x16'])
    if derived or qc_result['status'] != 'PASS' or qc_result['blocking']:
        raise ValueError('actual-frame QC PASS required: ' + '; '.join(derived or qc_result['blocking'] or ['status']))


def video_spec(card, qc_result, image, request_review=None, elements=()):
    verify_card(card)
    verify_qc(card, qc_result, image)
    limits = (VIDEO_MODELS if 'shots' in card else _PHYSICAL_MODELS)[card['model']]   # a pre-wave-49 card keeps its old model limits
    import kling_route as K
    if card['model'] in K.MODELS and 'shots' in card:
        return kling_spec(card, qc_result, image, request_review, elements)
    spec = dict(script='emotion_v1', mode='i2v', duration=card['duration'], ratio='9:16', camera=card['camera_key'],
                action=card['beats'][0]['action'], beats=[b['action'] for b in card['beats'][:3]], spans=deepcopy(card['beats']),
                perspective=card['perspective'], speech=card['speech'], lines=spoken(card), rest=card['rest'],
                subject='the hero of the inspected first frame', scene='the inspected first frame', style='unpolished phone footage, natural light',
                framing='the inspected first frame, unchanged', lighting='the inspected first frame, unchanged',
                invariants=list(INVARIANTS), references=[dict(id='Image1', role='layout')], sound=sound(card),
                constraints=['Do not show any lettering, captions, logos or readable screens.', 'Do not show a product screen, an app or a result.',
                             'Do not cut away or change the room.', 'Do not bring in another person.'])
    copy = None
    if card['lines']:
        lines = card['lines']
        copy = dict(hook=lines['message'], explain=list(lines['context']), cta=lines['resolution'])
    return dict(model=card['model'], recipe='emotion_hook', prompt_spec=spec, media={limits['start_frame']: [str(Path(image).resolve())]},
                params=dict(limits['params']), copy=copy, emotion_qc=deepcopy(qc_result), emotion_card=deepcopy(card), request_review=request_review)


def kling_spec(card, qc_result, image, request_review=None, elements=()):
    """Lesson 6 part 2: the same locked card and actual-frame QC, compiled for Kling 3.0 by the lesson's guide (kling_route)."""
    import kling_route as K
    if card.get('shots') == 'custom':
        raise ValueError('Kling Custom multi-scene: the Omni contract for prompt + multi_prompt is not captured (the guide forbids both fields '
                         'together) — preview it with kling_route.request, plan Auto on kling3_0 instead')
    refs = K.check_elements(elements)
    if refs and card['model'] != 'kling_o3_image_reference':
        raise ValueError('photo elements ride on Kling 3.0 Omni (image_references); kling3_0 takes the first frame only')
    req = K.request(card, card['model'], card.get('shots', 'single'), refs)
    if req['problems']:
        raise ValueError('Kling prompt fails the guide self-check: ' + '; '.join(req['problems']))
    frame = str(Path(image).resolve())
    media = {'start_image': [frame]} if card['model'] == 'kling3_0' else {'image_references': [frame] + refs}
    spec = dict(script='kling_v3', mode='i2v', duration=card['duration'], ratio='9:16', camera=card['camera_key'],
                action=card['beats'][0]['action'], beats=[b['action'] for b in card['beats'][:3]], spans=deepcopy(card['beats']),
                perspective=card['perspective'], speech=card['speech'], lines=spoken(card), rest=card['rest'],
                subject='the hero of the inspected first frame', scene='the inspected first frame', style='unpolished phone footage, natural light',
                framing='the inspected first frame, unchanged', lighting='the inspected first frame, unchanged',
                invariants=list(INVARIANTS), references=[dict(id='Image1', role='layout')] + [dict(id=f'Image{i}', role='identity') for i in range(2, len(refs) + 2)],
                sound=sound(card), kling_card=deepcopy(card), kling_elements=list(refs),
                constraints=['Do not show any lettering, captions, logos or readable screens.', 'Do not show a product screen, an app or a result.',
                             'Do not cut away or change the room.', 'Do not bring in another person.'])
    copy = None
    if card['lines']:
        lines = card['lines']
        copy = dict(hook=lines['message'], explain=list(lines['context']), cta=lines['resolution'])
    return dict(model=card['model'], recipe='emotion_hook', prompt_spec=spec, media=media, params=dict(req['params']), copy=copy,
                emotion_qc=deepcopy(qc_result), emotion_card=deepcopy(card), request_review=request_review, kling_flags=req['flags'])


def probe_media(video):
    from creative_control.tixu_zoom import probe
    info = probe(video)
    streams = info.get('streams', [])
    v = [s for s in streams if s.get('codec_type') == 'video']
    a = [s for s in streams if s.get('codec_type') == 'audio']
    duration = float(info['format']['duration'])
    if v and v[0].get('duration'):
        duration = min(duration, float(v[0]['duration']))
    return dict(duration=duration, width=int(v[0]['width']) if v else None, height=int(v[0]['height']) if v else None, audio=bool(a))


def ocr_frames(video, folder, step, duration):
    """Every `step` seconds across the whole clip (and its last frame), for the text check only."""
    from creative_control.tixu_zoom import run, tool
    out = []
    t, n = 0.0, 0
    while t < duration:
        f = Path(folder) / f'ocr-{n:03d}.png'
        run([tool('ffmpeg'), '-v', 'error', '-y', '-ss', f'{t:.3f}', '-i', str(video), '-frames:v', '1', str(f)])
        if f.is_file():
            out.append(dict(second=round(t, 3), path=f))
        t += step
        n += 1
    last = Path(folder) / f'ocr-{n:03d}.png'
    run([tool('ffmpeg'), '-v', 'error', '-y', '-sseof', '-0.05', '-i', str(video), '-frames:v', '1', str(last)])
    if last.is_file():
        out.append(dict(second=round(max(0.0, duration - 0.05), 3), path=last))
    return out


def critic_frames(frames):
    """Six frames for the critic: the first, ~5 %, the middle, ~75 % and the two end samples; the quarter frame is the one left out
    (the hook and the ending are never dropped)."""
    if len(frames) > 6:
        frames = [f for i, f in enumerate(frames) if i != 2]
    return frames[:6]


def asr_problems(words_, duration):
    """ASR words must be finite, ordered and inside the clip: 0 ≤ s ≤ e ≤ duration, starts never going back."""
    import math
    last = 0.0
    for w in words_:
        st, en = w.get('s'), w.get('e')
        if not all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in (st, en)):
            return ['an ASR word has no numeric start and end']
        if not 0 <= st <= en <= duration + 0.05 or st < last:
            return [f"ASR timing outside the clip or out of order at «{w.get('w', '')}» ({st}–{en} s of {duration} s)"]
        last = st
    return []


def speech_check(card, asr, media):
    q = catalog()['qc']
    words_ = asr.get('words', [])
    heard = [dict(t=t, s=w.get('s'), e=w.get('e')) for w in words_ for t in tokens(w.get('w', ''))]
    if card['speech'] == 'none':
        return [] if not heard else ['speech heard in the no-speech branch: ' + ' '.join(h['t'] for h in heard)[:80]]
    if not media.get('audio'):
        return ['the speech branch has no audio track']
    found = asr_problems(words_, media.get('duration') or 0)
    if found:
        return found
    seq = [h['t'] for h in heard]
    from vif_qa import compare_text
    cmp_ = compare_text(' '.join(spoken(card)), ' '.join(seq))
    if cmp_['wer'] > 0.15:
        found.append(f"spoken lines differ from the bank lines (WER {cmp_['wer']:.2f})")

    def at(phrase, after=0):
        want = tokens(phrase)
        for i in range(after, len(seq) - len(want) + 1):
            if seq[i:i + len(want)] == want:
                return i
        return None
    sp = card['speech_spans']
    windows = dict(context=sp['context'], message=sp['final'], cta=sp['final'])
    pos, prev_end = 0, None
    if len(heard) >= 2 and len(heard) / max(1e-9, heard[-1]['e'] - heard[0]['s']) > MAX_HEARD_WORDS_PER_SECOND:
        found.append(f"the whole take is too fast: {len(heard)} words in {heard[-1]['e'] - heard[0]['s']:.2f} s")
    for role, key, phrase in ([('context', 'context', c) for c in card['lines']['context']]
                              + [('message', 'message', card['lines']['message']), ('closing CTA', 'cta', card['lines']['resolution'])]):
        i = at(phrase, pos)
        if i is None:
            found.append(f'the {role} is not heard word for word in its place: «{phrase}»')
            continue
        n = len(tokens(phrase))
        lo, hi = windows[key]
        start, end = heard[i]['s'], heard[i + n - 1]['e']
        # A natural take may finish early: a line must not start before its span or run past it; finishing sooner is fine.
        if (key == 'context' and start < lo - SPAN_SLACK) or end > hi + SPAN_SLACK:
            found.append(f'the {role} is heard {start:.1f}–{end:.1f} s, outside its span {lo:.1f}–{hi:.1f} s')
        if n >= 2 and (end <= start or n / (end - start) > MAX_HEARD_WORDS_PER_SECOND):
            found.append(f'the {role} is rushed or has no duration: {n} words in {max(0.0, end - start):.2f} s')
        if prev_end is not None and start < prev_end - ASR_OVERLAP:
            found.append(f'the {role} starts at {start:.1f} s, before the previous line ends at {prev_end:.1f} s')
        prev_end = max(prev_end or 0.0, end)
        pos = i + n
    if heard and heard[0]['s'] < q['speech_not_before']:
        found.append(f"speech starts at {heard[0]['s']:.1f} s: the first two seconds belong to the emotion")
    from prompt_builder import load_presets
    from lint import lint_item
    p = load_presets()
    blocks = [f['rule'] for f in lint_item({'sub': ' '.join(seq)}, {}, p['guardrails']) if f['level'] == 'block' and f['rule'] != 'forbidden_words']
    if blocks:
        found.append('what is heard fails the dossier lint: ' + ', '.join(blocks))
    return found


def ocr_coverage(reads, duration, step):
    """The OCR samples cover the clip: the first at its start, the last at its end, seconds in order and no gap wider than a step."""
    secs = [r.get('second') for r in reads]
    if not secs:
        return ['no OCR samples were decoded']
    if any(not isinstance(x, (int, float)) or isinstance(x, bool) or not 0 <= x <= duration for x in secs) or secs != sorted(secs):
        return ['OCR samples are outside the clip or out of order']
    gaps = [b - a for a, b in zip(secs, secs[1:])]
    if secs[0] > 0.05 or secs[-1] < duration - step or any(g > step + 0.05 for g in gaps):
        return [f'OCR samples do not cover the clip every {step:g} s from 0 to {duration:g} s']
    return []


def video_blocking(card, facts, reads, asr, media):
    q = catalog()['qc']
    blocking = []
    if abs(media['duration'] - card['duration']) > q['duration_tolerance']:
        blocking.append(f"the clip lasts {media['duration']:.2f} s, the card asks for {card['duration']} s")
    if not media.get('width') or abs(media['width'] / media['height'] - 9 / 16) > 0.02 * 9 / 16:
        blocking.append('the clip is not 9:16')
    f = facts
    if f['emotion_at_start'] != card['emotion'] or f['intensity_at_start'] == 'low':
        blocking.append('the planned emotion is not strong in the first two seconds')
    if not f['consequence_visible']:
        blocking.append('the visible consequence does not appear')
    if f['ending'] != card['ending']:
        blocking.append(f"the clip ends as {f['ending']}, the card asks for {card['ending']}")
    for k, msg in (('readable_text', 'readable text appears'), ('product_screen', 'a product screen or result appears'), ('extra_people', 'another person appears')):
        if f[k]:
            blocking.append(msg)
    multi = card.get('shots') in ('auto', 'custom')     # Kling multi-scene: planned cuts are the format; room and hero stay the same
    for k, msg in (('single_shot', 'the clip cuts'), ('same_room', 'the room changes'), ('same_hero', 'the hero changes')):
        if not f[k] and not (multi and k == 'single_shot'):
            blocking.append(msg)
    want_speaker = 'nobody' if card['speech'] == 'none' else ('hero_to_lens' if card['perspective'] == 'first_person' else 'observer_offscreen')
    if f['speaker'] != want_speaker:
        blocking.append(f"the speaker reads as {f['speaker']}, the card asks for {want_speaker}")
    blocking += ocr_coverage(reads, media.get('duration') or 0, q['ocr_step_seconds'])
    if any(not ocr_consistent(r) for r in reads):
        blocking.append('an OCR record contradicts its own lines')
    if any(r.get('status') == 'fail' for r in reads):
        blocking.append('OCR reads text at ' + ', '.join(f"{r['second']:g} s" for r in reads if r.get('status') == 'fail'))
    return blocking + speech_check(card, asr, media)


def validate_video_qc(card, qc_result, video_sha):
    """A video-QC record is accepted only if its own facts, OCR lines and ASR words re-derive an empty blocking list."""
    if not isinstance(qc_result, dict) or qc_result.get('qc_sha256') != digest({k: v for k, v in qc_result.items() if k != 'qc_sha256'}):
        raise ValueError('video QC record changed or missing')
    if qc_result.get('card_sha256') != digest(card) or qc_result.get('video_sha256') != video_sha:
        raise ValueError('video QC belongs to another card or clip')
    facts = qc_result.get('facts')
    if 'shots' not in card and isinstance(facts, dict) and 'same_room' not in facts and set(facts) == set(VIDEO_FACTS) - {'same_room'}:
        # a record made before wave 49: its single_shot meant "no cut and no change of room", so the room verdict is that same answer
        facts = dict(facts, same_room=facts.get('single_shot'))
    check_facts(facts, VIDEO_FACTS)
    frames = qc_result.get('frames') or []
    if len(frames) < 4 or any(not Path(fr.get('path', '')).is_file() or sha(Path(fr['path'])) != fr.get('sha256') for fr in frames):
        raise ValueError('video QC lacks the frames the critic saw (at least four, unchanged)')
    derived = video_blocking(card, facts, qc_result.get('ocr') or [], dict(words=qc_result.get('asr_words') or []), qc_result.get('media') or {})
    if derived or qc_result.get('status') != 'PASS' or qc_result.get('blocking'):
        raise ValueError('video QC PASS required: ' + '; '.join(derived or qc_result.get('blocking') or ['status']))
    return True


def video_qc(card, video, state, runner=None, extractor=None, reader=None, transcriber=None, prober=None, ocr_sampler=None):
    """The finished clip: measured length and 9:16; the critic's enumerated facts on six frames (start, end kept); OCR every half
    second across the whole clip; ASR — silence for the no-speech branch, the exact lines in order after the hook for speech."""
    from cp_runtime import codex_json, config
    from imagecheck import verify_image
    from physical_hook import extract_video_frames
    verify_card(card)
    q = catalog()['qc']
    video = Path(video)
    before = sha(video)
    folder = Path(state) / 'lessons/emotion-qc' / before[:16]
    folder.mkdir(parents=True, exist_ok=True)
    media = (prober or probe_media)(video)
    frames = (extractor or extract_video_frames)(video, folder)
    if len(frames) < 4 or any(not verify_image(Path(f))['ok'] for f in frames):
        raise ValueError('at least four decoded video frames required')
    picked = critic_frames(frames)
    prompt = ('Inspect these frames of the ACTUAL finished video in chronological order (the first frame, about 5 %, 50 %, 75 % and the last two). '
              'Answer in English only. Return JSON {facts:{' + ', '.join(k + ':' + ('boolean' if type(v[0]) is bool else '|'.join(v)) for k, v in VIDEO_FACTS.items())
              + '}}. emotion_at_start and intensity_at_start: in the first two frames. consequence_visible: a middle frame shows the planned visible '
              'consequence. ending: what the last two frames show. single_shot: no cut at all. same_room: the same room in every frame. same_hero: the same person throughout. '
              'extra_people: anyone else appears. speaker: who talks — the hero to the lens, an unseen observer behind the camera, or nobody. Plan: '
              + json.dumps(dict(emotion=card['emotion'], consequence=card['consequence'], ending=card['ending']), ensure_ascii=False))
    answer = (runner or codex_json)(prompt, picked, state, model=config()['critic_model'])
    if not isinstance(answer, dict) or set(answer) != {'facts'}:
        raise ValueError('invalid video QC schema: only enumerated facts are accepted')
    check_facts(answer['facts'], VIDEO_FACTS)
    f = answer['facts']
    samples = (ocr_sampler or (lambda v, d: ocr_frames(v, d, q['ocr_step_seconds'], media['duration'])))(video, folder)
    reads = []
    for s in samples:
        r = ocr_empty(s['path'], reader)
        if r['status'] == 'unavailable':
            raise ValueError('OCR engine unavailable: run video QC where Windows OCR works')
        reads.append(dict(second=s['second'], **r))
    from vif_qa import run_asr
    if not media['audio']:                       # no audio track: nothing to transcribe; the speech branch fails on it in speech_check
        asr = {'words': []}
    else:
        asr = (transcriber or (lambda v: run_asr(v, folder / 'asr.json')))(video)
    asr_words = [dict(w=w.get('w', ''), s=w.get('s', 0), e=w.get('e', 0)) for w in asr.get('words', [])]
    blocking = video_blocking(card, f, reads, dict(words=asr_words), media)
    if sha(video) != before:
        raise ValueError('video changed during QC')
    result = dict(facts=f, blocking=blocking, ocr=[{k: str(v) if isinstance(v, Path) else v for k, v in r.items()} for r in reads], asr_words=asr_words,
                  heard=' '.join(w['w'] for w in asr_words),
                  media=media, status='FIX FIRST' if blocking else 'PASS', video_sha256=before, card_sha256=digest(card),
                  frames=[dict(path=str(fr), sha256=sha(fr)) for fr in picked], advisory=True)
    result['qc_sha256'] = digest(result)
    write_json(folder / 'qc.json', result)
    return result


def caption(card, video, state, qc_result, runner=None, prober=None):
    """The lesson's optional explanation line, burned in locally (licensed font, exact bank string) — never drawn by the generator.
    Only a clip whose own video QC passed (bound to its SHA and this card) is captioned."""
    import shutil
    import textwrap
    from creative_control.tixu_zoom import tool
    verify_card(card)
    if not card.get('caption'):
        raise ValueError('this card has no caption (lock with --caption <bank hook ID>)')
    video = Path(video)
    before = sha(video)
    validate_video_qc(card, qc_result, before)
    folder = Path(state) / 'lessons/emotion-caption' / before[:16]
    folder.mkdir(parents=True, exist_ok=True)
    media = (prober or probe_media)(video)
    w, h = media['width'], media['height']
    size = max(18, h // 28)
    width = max(8, int(0.84 * w / (0.56 * size)))    # words wrap inside the frame; drawtext itself never wraps
    (folder / 'caption.txt').write_text(chr(10).join(textwrap.wrap(card['caption']['text'], width)), encoding='utf-8')
    shutil.copyfile(HERE / 'assets/fonts/Geist-Bold.ttf', folder / 'font.ttf')
    out = folder / ('captioned-' + before[:12] + '.mp4')
    draw = (f"drawtext=fontfile=font.ttf:textfile=caption.txt:fontcolor=white:fontsize={size}:line_spacing={size // 3}:box=1:boxcolor=black@0.55:boxborderw={size // 2}:"
            "x=(w-text_w)/2:y=h*0.12")
    command = [tool('ffmpeg'), '-v', 'error', '-y', '-i', str(video.resolve()), '-vf', draw, '-c:a', 'copy', out.name]
    runner(folder, command) if runner else _in(folder, command)
    if sha(video) != before or not out.is_file():
        raise ValueError('caption render failed or the source changed')
    result = dict(video=str(out), sha256=sha(out), source_sha256=before, source_qc_sha256=qc_result['qc_sha256'], caption=card['caption'], card_sha256=digest(card))
    book = Path(state) / 'lessons/emotion-captions.json'
    with state_lock(state):
        data = read_json(book, {}) or {}
        data[result['sha256']] = dict(result, font_sha256=sha(folder / 'font.ttf'), filter=draw, wrapped=(folder / 'caption.txt').read_text(encoding='utf-8'),
                                      at=now_iso())
        write_json(book, data)
    return result


def _in(folder, command):
    """ffmpeg resolves fontfile/textfile relative to its working directory: run it inside the caption folder."""
    import subprocess
    r = subprocess.run(command, cwd=str(folder), capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        raise ValueError('ffmpeg caption failed: ' + r.stderr.strip()[-300:])
    return r


def caption_qc(card, result, state, extractor=None, reader=None):
    """Every decoded frame reads exactly the caption — all scripts counted, nothing more and nothing less."""
    from physical_hook import extract_video_frames
    from textcheck import ocr
    verify_card(card)
    video = Path(result['video'])
    if sha(video) != result['sha256'] or result['card_sha256'] != digest(card) or result['caption'] != card['caption']:
        raise ValueError('captioned clip or card changed')
    overlay_record(state, result['sha256'], result['source_sha256'], result['source_qc_sha256'], card)
    folder = video.parent / 'frames'
    folder.mkdir(exist_ok=True)
    frames = (extractor or extract_video_frames)(video, folder)
    want = tokens(card['caption']['text'])
    reads = []
    for fr in frames:
        lines = (reader or ocr)(Path(fr))
        if lines is None:
            raise ValueError('OCR engine unavailable: run caption QC where Windows OCR works')
        got = tokens(' '.join(lines))
        reads.append(dict(frame=str(fr), lines=lines, status='PASS' if got == want else 'FAIL'))
    if sha(video) != result['sha256']:
        raise ValueError('captioned clip changed during QC')
    status = 'PASS' if reads and all(r['status'] == 'PASS' for r in reads) else 'FIX FIRST'
    out = dict(status=status, frames=reads, video_sha256=result['sha256'], card_sha256=digest(card), source_sha256=result['source_sha256'],
               source_qc_sha256=result['source_qc_sha256'])
    out['qc_sha256'] = digest(out)
    return out


def overlay_record(state, final_sha, source_sha, source_qc_sha, card):
    """The caption overlay that `caption` itself recorded for this exact output: source clip, its QC, caption, font and filter."""
    rec = (read_json(Path(state) / 'lessons/emotion-captions.json', {}) or {}).get(final_sha)
    if (not rec or rec.get('source_sha256') != source_sha or rec.get('source_qc_sha256') != source_qc_sha or rec.get('caption') != card.get('caption')
            or rec.get('card_sha256') != digest(card) or rec.get('font_sha256') != sha(HERE / 'assets/fonts/Geist-Bold.ttf')):
        raise ValueError('no recorded caption overlay links this clip to the QC-passed source: caption it with emotion-hook caption')
    return rec


def validate_caption_qc(card, cqc, final_sha, source_qc, state):
    if not isinstance(cqc, dict) or cqc.get('qc_sha256') != digest({k: v for k, v in cqc.items() if k != 'qc_sha256'}):
        raise ValueError('caption QC record changed or missing')
    want = tokens(card['caption']['text'])
    frames_ok = bool(cqc.get('frames')) and all(r.get('status') == ('PASS' if tokens(' '.join(r.get('lines') or [])) == want else 'FAIL') for r in cqc['frames'])
    if (cqc.get('card_sha256') != digest(card) or cqc.get('video_sha256') != final_sha or cqc.get('source_qc_sha256') != source_qc['qc_sha256']
            or cqc.get('source_sha256') != source_qc['video_sha256'] or not frames_ok or cqc.get('status') != 'PASS'
            or any(r['status'] != 'PASS' for r in cqc['frames'])):
        raise ValueError('caption QC must pass, read exactly the caption on every frame and chain to the source clip QC')
    if len(cqc['frames']) < 4:
        raise ValueError('caption QC read fewer than four frames')
    overlay_record(state, final_sha, source_qc['video_sha256'], source_qc['qc_sha256'], card)
    return True


def verdict(card, video, qc_result, state, value, reviewer, reason, caption_qc_result=None):
    """A human watches the final clip: naturalness of the emotion and the whole lesson structure. Bound to that file's SHA."""
    from diagnostics import AGENT
    verify_card(card)
    if unattended() or not str(reviewer).strip() or AGENT.search(str(reviewer)) or value not in ('approve', 'reject', 'rework'):
        raise ValueError('human verdict required (agents and unattended runs cannot judge)')
    video = Path(video)
    final = sha(video)
    if card.get('caption'):                       # the final clip is the captioned one; its source clip carries the video QC
        validate_video_qc(card, qc_result, qc_result.get('video_sha256'))
        validate_caption_qc(card, caption_qc_result, final, qc_result, state)
    else:
        validate_video_qc(card, qc_result, final)
    path = Path(state) / 'lessons/emotion-verdicts.json'
    data = read_json(path, {})
    data[final] = dict(v=value, reviewer=str(reviewer).strip(), reason=reason, at=now_iso(), card_sha256=digest(card), video_sha256=final)
    write_json(path, data)
    return data[final]


def export(card, video, out, state):
    """The human-approved final clip becomes a numbered factory file (VIV_nnn_v1_9x16.mp4) registered with its lesson-6 axes."""
    import shutil
    from core import load_registry, numbering_lock, next_creative_number
    verify_card(card)
    video = Path(video)
    final = sha(video)
    v = (read_json(Path(state) / 'lessons/emotion-verdicts.json', {}) or {}).get(final)
    if not v or v.get('v') != 'approve' or v.get('card_sha256') != digest(card):
        raise ValueError('export needs a human approve verdict on this exact clip and card (emotion-hook verdict)')
    out, state = Path(out), Path(state)
    with numbering_lock(out, state):               # this lock already holds the state; the registry is written inside it
        reg = load_registry(state)
        n = next_creative_number(out, reg, 'VIV', state)
        vid = f'VIV_{n:03d}_v1_9x16'
        dest = out / 'emotion-export'
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(video, dest / (vid + '.mp4'))
        hook = (card.get('lines') or {}).get('message_id') or (card.get('caption') or {}).get('id')
        reg['items'][vid] = dict(id=vid, status='exported_video', lesson='L6', format='emotion_hook', angle=card['angle'], hook_id=hook, emotion=card['emotion'],
                                 perspective=card['perspective'], speech=card['speech'], ending=card['ending'], ratio='9:16',
                                 local_path=str(dest / (vid + '.mp4')), sha256=final, verdict=v)
        write_json(state / 'registry.json', reg)
    return dict(id=vid, path=str(dest / (vid + '.mp4')), sha256=final)


def caption_record(data):
    """`--caption-qc` takes the saved caption result (its `qc`) or the caption QC itself."""
    return data['qc'] if isinstance(data, dict) and 'frames' not in data and isinstance(data.get('qc'), dict) else data


def cmd(a):
    try:
        if a.action == 'start':
            result = start(a.angle)
        elif a.action == 'lock':
            result = lock(a.angle, a.emotion, a.perspective, a.speech, a.ending, a.model, a.duration,
                          a.context.split(',') if a.context else None, a.message, a.resolution, a.caption, a.shots)
        elif a.action == 'keyframe':
            result = keyframe(read_json(Path(a.file)), a.out, a.state)
        elif a.action == 'qc':
            result = qc(read_json(Path(a.file)), Path(a.image), a.state)
        elif a.action == 'video':
            from lesson_models import plan
            result = plan(video_spec(read_json(Path(a.file)), read_json(Path(a.qc)), a.image,
                                     read_json(Path(a.request_review)) if a.request_review else None,
                                     [x for x in (a.elements or '').split(',') if x]), a.out, a.state)
        elif a.action == 'caption':
            card = read_json(Path(a.file))
            result = caption(card, Path(a.video), a.state, read_json(Path(a.qc)))
            result['qc'] = caption_qc(card, result, a.state)
        elif a.action == 'export':
            result = export(read_json(Path(a.file)), Path(a.video), a.out, a.state)
        elif a.action == 'verdict':
            result = verdict(read_json(Path(a.file)), Path(a.video), read_json(Path(a.qc)), a.state, a.value, a.reviewer, a.reason,
                             caption_record(read_json(Path(a.caption_qc))) if a.caption_qc else None)
        else:
            result = video_qc(read_json(Path(a.file)), Path(a.video), a.state)
        if a.save:
            write_json(Path(a.save), result)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, KeyError) as exc:
        print(str(exc), file=sys.stderr)
        return 3


def register(sp, common):
    s = sp.add_parser('emotion-hook', help='lesson 6 emotional hook: catalog card, subscription first frame, actual-frame QC, paid HF video by consent')
    sub = s.add_subparsers(dest='action', required=True)
    for name in ('start', 'lock', 'keyframe', 'qc', 'video', 'video-qc', 'caption', 'verdict', 'export'):
        p = sub.add_parser(name, help='emotion hook ' + name)
        common(p)
        p.set_defaults(fn=cmd)
        p.add_argument('--save', help='save local JSON result')
        if name in ('start', 'lock'):
            p.add_argument('--angle', required=True, help='product angle: spam_calls, scammers, data_brokers, identity_theft, leaks, fake_sites')
        if name == 'lock':
            p.add_argument('--emotion', required=True, help='crying, anger, breakdown, relief_laugh or joy (as the angle allows)')
            p.add_argument('--perspective', required=True, choices=['first_person', 'third_person'], help='who films: the hero or an observer')
            p.add_argument('--speech', required=True, choices=['none', 'speech'], help='no-speech branch or 1–2 context lines → message → resolution')
            p.add_argument('--ending', required=True, choices=['calm', 'decision', 'contrast'], help='final point')
            p.add_argument('--model', default='seedance_2_0', choices=list(VIDEO_MODELS), help='target video model')
            p.add_argument('--duration', type=int, default=10, help='seconds: 8, 10, 12 or 15 within the model limits')
            p.add_argument('--context', help="speech: 1–2 bank hook IDs without 'free', comma-separated")
            p.add_argument('--message', help="speech: one bank hook ID without 'free', the main message")
            p.add_argument('--resolution', help='speech: one exact bank CTA')
            p.add_argument('--caption', help="optional one-line caption: a bank hook ID of 3–12 words without 'free'")
            p.add_argument('--shots', default='single', choices=['single', 'auto', 'custom'],
                           help='Kling: single take, auto (Scene tags in one prompt, kling3_0) or custom (multi_prompt, kling_o3_image_reference)')
        if name in ('keyframe', 'qc', 'video', 'video-qc', 'caption', 'verdict', 'export'):
            p.add_argument('--file', required=True, help='locked card JSON')
        if name in ('qc', 'video'):
            p.add_argument('--image', required=True, help='actual generated first frame')
        if name == 'video':
            p.add_argument('--qc', required=True, help='hash-bound QC JSON')
            p.add_argument('--request-review', help='human review JSON for the exact request-preview.json payload')
            p.add_argument('--elements', help='Kling Omni: 1–4 photos of the same hero (comma-separated) as identity references')
        if name in ('video-qc', 'caption', 'verdict', 'export'):
            p.add_argument('--video', required=True, help='completed local video (caption: the clip that passed video QC; verdict: the final clip)')
        if name in ('caption', 'verdict'):
            p.add_argument('--qc', required=True, help='the passing video QC JSON of the source clip')
        if name == 'verdict':
            p.add_argument('--caption-qc', help='saved caption result (caption --save) or its QC, when the card has a caption')
            p.add_argument('--value', required=True, choices=('approve', 'reject', 'rework'), help='human verdict')
            p.add_argument('--reviewer', required=True, help='human reviewer, never an agent')
            p.add_argument('--reason', default='', help='what the human saw')
