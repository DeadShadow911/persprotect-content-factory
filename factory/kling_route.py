"""Lesson 6, part 2 (L6.13–L6.20): the emotional-hook clip on Kling 3.0, compiled by the lesson's own prompt guide.

The lesson recommends Kling 3.0 (cheaper than Seedance, strong emotions), says its sweet spot is 10–12 s of a ≤15 s clip, that the prompt
timing must equal the clip length, that lip-sync speaks only Chinese, English, Japanese, Korean and Spanish (generate in English), that a
clip may be built from several scenes — Custom (one prompt and duration per scene) or Auto (one prompt with Scene tags and timings) — that
emotion is steered by the emotional tone and by the punctuation of the lines, and that characters stay consistent through reference
elements. The attached KLING_PROMPT_GUIDELINE.md (presets/video/kling_prompt_guideline.md, pinned by SHA-256) fixes the prompt shape; this
module applies it deterministically to a locked lesson-6 card — no model writes the prompt, and the card's spoken lines stay word for word.

Timing: every spoken line gets its own scene whose length comes from the guide's table (≈2.4 words/s); the clip is exactly the sum (Auto,
Custom) or exactly the table value of all words plus the opening emotion (single take) — no padding, no compression, over 36 words refused.

Routes on Higgsfield (schemas captured read-only 19.10.2026, presets/video/kling-facts-2026-10-19.json):
- `kling3_0` — I2V from the inspected first frame (`start_image`), single take or Auto multi-scene inside one prompt;
- `kling_o3_image_reference` (Kling 3.0 Omni) — Custom multi-scene: `multi_shots` + `multi_prompt` [{prompt, duration}], identity from up to
  seven `image_references` (the first frame plus element photos, global for the clip — the schema has no per-shot references). Kling on
  Higgsfield takes no reference video; a 3–8 s video element is validated and refused with that reason (Seedance 2.0 takes video_references).
Neither Higgsfield Kling route has a negative-prompt field, so the guide's negative string travels inside the prompt as an Exclude line.
"""
import hashlib
import re
from pathlib import Path

from core import HERE

GUIDE = HERE / 'presets/video/kling_prompt_guideline.md'
GUIDE_SHA256 = '638432d1cb8f19f7e9730f48d99750fd0001e12247ec087081123c336f3e2b6b'   # the lesson's guide as captured 19.10.2026
MODELS = {'kling3_0': dict(name='Kling 3.0 I2V', start_frame='start_image', shots=('single', 'auto')),
          'kling_o3_image_reference': dict(name='Kling 3.0 Omni', start_frame='image_references', shots=('single', 'custom'))}
LANGUAGES = {'en': 'English', 'es': 'Spanish', 'zh': 'Chinese', 'ja': 'Japanese', 'ko': 'Korean'}
SPOKEN_HERE = ('en', 'es')     # the factory's banks are English (Spanish allowed); CJK lines have no bank and no word-timing rule here
# Guide §6: ≈2.4 words per second; Kling never trims speech and never stretches the clip.
TABLE = ((7, 3), (9, 4), (12, 5), (14, 6), (16, 7), (19, 8), (21, 9), (24, 10), (26, 11), (28, 12), (31, 13), (33, 14), (36, 15))
HOOK_WORDS = 2                 # the emotional vocalization before the first line counts as about two words (guide §6)
HOOK_SECONDS = 2               # the lesson's hook: the emotion alone, first two seconds
MAX_PROMPT, MAX_SHOT, MAX_SHOTS, MAX_SECONDS = 2500, 512, 6, 15
NEGATIVE_BASE = ('blur, distort, low quality, watermark, text overlay, subtitles, identity drift, face change, costume change, morphing, '
                 'crossfade, frozen frame, cartoon, anime, 3D render')
NEG_DIALOGUE = 'frozen lips, unnatural mouth, stiff jaw, unnatural voice, robotic speech, audio distortion'
NEG_SILENT = 'dialogue, speech'
TONE = {'crying': 'voice cracking, near-sob', 'anger': 'tight, frustrated', 'breakdown': 'overwhelmed, breaking',
        'relief_laugh': 'breathless, relieved', 'joy': 'bright, delighted'}
CAMERA = {'first_person': 'Handheld selfie at arm\'s length, eye-level, subtle sway.', 'third_person': 'Handheld, eye-level, subtle sway.'}
# One camera move per shot (guide §5): each tuple is one kind of move; framing words are not moves.
MOVES = (('handheld', 'sway', 'shake'), ('push-in', 'push in'), ('pull-out', 'pull out'), ('dolly',), ('tracking',), (' pan ', 'pan left', 'pan right'),
         ('tilt',), ('crane',), ('orbit',), ('zoom',), ('aerial',))
ES_WORDS = {'que', 'de', 'el', 'la', 'los', 'las', 'tu', 'mi', 'es', 'no', 'por', 'para', 'con', 'una', 'un', 'gracias', 'hijo', 'madre'}
EN_WORDS = {'the', 'a', 'an', 'i', 'you', 'my', 'your', 'it', 'is', 'was', 'to', 'of', 'and', 'my', 'me', 'we', 'take', 'check', 'free',
            'what', 'who', 'how', "it's", "wasn't", 'not', 'this', 'that', 'in', 'on', 'for', 'with', 'they', 'calls', 'call'}


def guide_sha():
    return hashlib.sha256(GUIDE.read_bytes()).hexdigest()


def duration_for(n):
    """Seconds the guide's table gives for n spoken words (None above 36 — split the script)."""
    return next((s for limit, s in TABLE if n <= limit), None)


def words(text):
    return len([w for w in re.findall(r"[A-Za-zÀ-ɏ0-9'’-]+", text) if w.strip("'’-")])


def language_of(text):
    """The spoken language of a line. Cyrillic → ru; CJK/Kana/Hangul → zh/ja/ko; otherwise Latin text is English or Spanish only if
    it has their common words or marks — anything else is unknown (never silently taken for English)."""
    if re.search(r'[А-Яа-яЁё]', text):
        return 'ru'
    if re.search(r'[가-힯]', text):
        return 'ko'
    if re.search(r'[぀-ヿ]', text):
        return 'ja'
    if re.search(r'[一-鿿]', text):
        return 'zh'
    if re.search(r'[^\x00-\x7fÀ-ɏ’‘“”—–…¿¡]', text):
        return 'unknown'
    toks = {w.lower().strip("'’.,!?¿¡") for w in text.split()}
    if re.search(r'[ñ¿¡]', text) or (toks & ES_WORDS and not toks & EN_WORDS):
        return 'es'
    return 'en' if toks & EN_WORDS else 'unknown'


BANK_LANGUAGE = 'en'           # presets/hooks.json and the bank CTAs are the English (US-market) bank of the dossier


def bank_strings():
    from prompt_builder import load_presets
    import emotion_hook as E
    p = load_presets()
    return {h['text'] for h in p['hooks']} | set(E.bank_ctas(p))


def card_language(card):
    """The language of a card's speech by provenance: every line is a string of the English bank (emotion_hook.lock only takes bank IDs
    and bank CTAs) — so English, one of Kling's lip-sync languages; a line from anywhere else is refused, never guessed."""
    said = spoken_lines(card)
    if not said:
        return None
    bank = bank_strings()
    if any(t not in bank for t in said):
        raise ValueError('Kling speech must be lines of the English bank (lesson: Kling has no Russian, generate in English)')
    return BANK_LANGUAGE


def check_language(lines):
    """Free text (not used for cards): Kling speaks zh/en/ja/ko/es; script detection refuses Russian and anything unrecognised."""
    found = sorted({language_of(t) for t in lines})
    if any(l not in LANGUAGES for l in found):
        raise ValueError('Kling lip-sync speaks only ' + ', '.join(LANGUAGES.values()) + f'; these lines read as {", ".join(found)} — use English bank lines')
    if any(l not in SPOKEN_HERE for l in found):
        raise ValueError('Chinese/Japanese/Korean lines have no bank and no word-timing rule in the factory; the lesson says to generate in English')
    return found


def spoken_lines(card):
    lines = card.get('lines') or {}
    return [] if not lines else list(lines['context']) + [lines['message'], lines['resolution']]


def label(card):
    """The speaker's label, reused verbatim (guide §6): the hero speaks to the lens, or the unseen observer behind the camera."""
    return 'Hero' if card['perspective'] == 'first_person' else 'Observer'


def act(text):
    """Catalog actions say "the hero"; the guide wants one verbatim subject label, never a pronoun or synonym."""
    return re.sub(r"\b[Tt]he hero\b", 'Hero', text.split(';')[0].rstrip('.'))


def line(card, text):
    """Guide §6 format; the line is the bank string word for word, its punctuation steering the delivery (lesson: , . ! ?)."""
    return f'[{label(card)}: {TONE[card["emotion"]]}]: "{text}"'


def shot_plan(card):
    """The scenes of a multi-scene clip: the emotion alone first (2 s), then one scene per spoken line, each as long as the table gives
    for its words; without speech — emotion, consequence, final point. Whole seconds; the clip is their sum."""
    b = card['beats']
    plan = [dict(framing='Close-up', action=f"Hero: {card['face']}, {card['emotion_sound']}", say=None, seconds=HOOK_SECONDS)]
    spoken = card.get('lines') or {}
    if spoken:
        actions = [act(b[1]['action'])] * len(spoken['context']) + [act(b[2]['action']), act(card['rest'])]
        framings = ['Medium close-up'] * len(spoken['context']) + ['Medium shot', 'Medium shot']
        for text, action, framing in zip(spoken_lines(card), actions, framings):
            n = words(text)
            sec = duration_for(n)
            if sec is None:
                raise ValueError(f'one line has {n} words — more than one Kling shot can say')
            plan.append(dict(framing=framing, action=action, say=text, seconds=sec))
    else:
        rest = card['duration'] - HOOK_SECONDS
        plan += [dict(framing='Medium close-up', action=act(b[1]['action']), say=None, seconds=rest - rest // 2),
                 dict(framing='Medium shot', action=f"{act(b[2]['action'])}, then {act(card['rest'])}", say=None, seconds=rest // 2)]
    return plan


def required_duration(card):
    """Lesson: the prompt timing equals the clip. Single take: the table value of all words plus the opening emotion; multi-scene:
    the sum of the scenes. None — no speech (any allowed length)."""
    said = spoken_lines(card)
    if not said:
        return None
    if card.get('shots') in ('auto', 'custom'):
        return sum(s['seconds'] for s in shot_plan(card))
    n = sum(words(t) for t in said) + HOOK_WORDS
    sec = duration_for(n)
    if sec is None:
        raise ValueError(f'the spoken lines are {n - HOOK_WORDS} words — more than one Kling clip can say (36); choose shorter bank lines')
    return sec


def check_timing(card, model):
    if model not in MODELS:
        return
    if not spoken_lines(card):
        if card.get('shots') in ('auto', 'custom') and card['duration'] < HOOK_SECONDS + 4:
            raise ValueError('a silent multi-scene clip needs at least 6 s (2 s emotion + two scenes of 2 s)')
        return
    need = required_duration(card)
    plan = shot_plan(card) if card.get('shots') in ('auto', 'custom') else []
    if plan and (len(plan) > MAX_SHOTS or need > MAX_SECONDS):
        raise ValueError(f'{len(plan)} scenes / {need} s exceed Kling\'s {MAX_SHOTS} shots / {MAX_SECONDS} s; use one context line')
    if need > MAX_SECONDS:
        raise ValueError(f'these lines need {need} s — more than one Kling clip')
    if card['duration'] != need:
        raise ValueError(f"Kling: these lines take exactly {need} s (≈2.4 words/s; lesson: the timing of the prompt equals the clip); "
                         f"lock the card with --duration {need}")


def negative(card):
    return ', '.join([NEGATIVE_BASE] + ([NEG_DIALOGUE] if card['speech'] == 'speech' else [NEG_SILENT]))


def anchor(card):
    base = ('Use attached image as first-frame anchor. Preserve face, clothing, room.' if card.get('model') != 'kling_o3_image_reference' else
            'Use the first attached image as the first-frame anchor and the other attached images as the same person. Preserve face, clothing, room.')
    return base + ('' if card['perspective'] == 'first_person' else ' Filmed by an unseen observer behind the camera; Hero never addresses the lens.')


def audio(card):
    return 'Room ambient tone. No music, clean dialogue priority.' if card['speech'] == 'speech' else 'Room ambient tone. No music.'


def closing(card):
    return 'Single continuous take. No cuts. No face drift.' + ('' if card['speech'] == 'speech' else ' No dialogue.')


def exclude(card):
    return ('Exclude: subtitles, on-screen text, UI overlays, watermarks, logos, extra people, dramatic cinematic lighting. Negative prompt: '
            + negative(card) + '.')


def token(card):
    """The ambience/style token repeated verbatim at the end of every scene (guide §11), with the music policy."""
    return audio(card) + ' Handheld camera feel.'


def single(card):
    """One continuous I2V take (guide template A; the vocalization comes before the line, so no 0:00 forcing; constraints last)."""
    b = card['beats']
    parts = [anchor(card), f"Hero: {card['face']} — the emotion is already at its peak in the first frame; {card['emotion_sound']}."]
    if card['speech'] == 'speech':
        parts.append(f"Then {act(b[1]['action'])}.")
        parts += [line(card, t) for t in card['lines']['context']]
        parts.append(f"{act(b[2]['action'])}.")
        parts += [line(card, card['lines']['message']), line(card, card['lines']['resolution'])]
        parts.append(f"Then {act(card['rest'])}, settling.")
    else:
        parts += [f"Then {act(b[1]['action'])}.", f"{act(b[2]['action'])}, then {act(card['rest'])}, settling."]
    parts += [audio(card), CAMERA[card['perspective']], exclude(card), closing(card)]
    return ' '.join(parts)


def scene_text(card, s, first):
    said = (line(card, s['say']) + ' ') if s['say'] else ''
    return ((anchor(card) + ' ') if first else '') + f"{s['action'].rstrip('.')}. {said}{s['framing']}. {token(card)}"


def auto(card):
    """Lesson's Auto Multi-Scene: one prompt, Scene tags with timings."""
    rows = [f"Scene {i} - {s['seconds']} seconds : " + scene_text(card, s, i == 1) for i, s in enumerate(shot_plan(card), 1)]
    return '\n'.join(rows + [exclude(card)])


def custom(card):
    """Lesson's Custom Multi-Scene on Kling Omni: multi_prompt [{prompt, duration}]."""
    return [dict(prompt=scene_text(card, s, i == 0), duration=int(s['seconds'])) for i, s in enumerate(shot_plan(card))]


def units(prompt, shots, multi):
    if multi:
        return [s['prompt'] for s in multi]
    if shots == 'auto':
        return [l for l in prompt.split('\n') if l.startswith('Scene ')]
    return [prompt]


def self_check(card, model, shots, prompt, multi=None):
    """Guide §14, the parts a compiler can verify: lengths per prompt and per shot, timing vs words, one camera move per shot, every line
    labelled, quoted and verbatim, ambience and music policy, the base negative, closing constraints last (single) and none inside shots."""
    problems = []
    low = prompt.lower()
    if len(prompt) > MAX_PROMPT:
        problems.append(f'prompt {len(prompt)} chars > {MAX_PROMPT}')
    parts = units(prompt, shots, multi)
    for u in parts:
        if shots != 'single' and len(u) > MAX_SHOT:
            problems.append(f'a shot is over {MAX_SHOT} chars')
        if sum(1 for kind in MOVES if any(k in u.lower() for k in kind)) > 1:
            problems.append('more than one camera move in a shot')
        if shots != 'single' and 'single continuous take' in u.lower():
            problems.append('closing constraints inside a multi-scene shot')
        if 'room ambient tone' not in u.lower() or 'no music' not in u.lower():
            problems.append('ambience or music policy missing')
    if shots != 'single':
        if len(parts) > MAX_SHOTS:
            problems.append(f'more than {MAX_SHOTS} shots')
        secs = [s['duration'] for s in multi] if multi else [int(re.search(r' - (\d+) seconds', u).group(1)) for u in parts]
        if sum(secs) != card['duration'] or sum(secs) > MAX_SECONDS:
            problems.append('scene durations do not sum to the clip')
        if secs != [s['seconds'] for s in shot_plan(card)]:
            problems.append("a scene's duration is not the time its own line needs")
    texts = ' '.join(parts) if multi else prompt
    for t in spoken_lines(card):
        if line(card, t) not in texts:
            problems.append('a spoken line is not labelled and quoted word for word: ' + t[:40])
    quoted = re.findall(r'"([^"]*)"', texts)
    if any(q not in spoken_lines(card) for q in quoted):
        problems.append('quoted text that is not a card line')
    if shots == 'single' and not prompt.rstrip().endswith(closing(card)):
        problems.append('closing constraints missing or not last')
    if NEGATIVE_BASE not in prompt:
        problems.append('negative base string missing')
    if 'first-frame anchor' not in (parts[0].lower() if parts else low):
        problems.append('first-frame anchor missing')
    return problems


def request(card, model, shots, elements=()):
    """The compiled Kling request for a locked card: prompt (and multi_prompt for Custom), params, a self-check and flags."""
    if model not in MODELS:
        raise ValueError('Kling route: model ' + ', '.join(MODELS))
    if guide_sha() != GUIDE_SHA256:
        raise ValueError('presets/video/kling_prompt_guideline.md differs from the lesson guide pinned in kling_route.GUIDE_SHA256')
    if shots not in MODELS[model]['shots']:
        raise ValueError(f"{model} builds {', '.join(MODELS[model]['shots'])} clips (Custom multi-scene runs on Kling 3.0 Omni)")
    card_language(card)
    check_timing(card, model)
    multi = None
    if shots == 'single':
        prompt = single(card)
    elif shots == 'auto':
        prompt = auto(card)
    else:
        multi = custom(card)
        # The shots live in multi_prompt; the top-level prompt carries only what applies to the whole clip (guide §12: never the same
        # scene text twice). Higgsfield's validation of prompt + multi_prompt is not captured — the executor checks the live schema.
        prompt = f"Kling multi-shot sequence of {len(multi)} shots; each shot's action and line are in multi_prompt. " + exclude(card)
    params = dict(sound='on', mode='pro')
    if multi:
        params.update(multi_shots=True, multi_prompt=multi)
    flags = ['first frame must be 9:16 (I2V output follows the input image)', 'no new on-screen text: captions are composited after the clip']
    if multi:
        flags.append('the Omni contract for prompt + multi_prompt is not captured: run the executor model get before any send')
    problems = self_check(card, model, shots, prompt, multi)
    return dict(model=model, shots=shots, prompt=prompt, params=params, negative_prompt=negative(card), flags=flags, problems=problems,
                elements=list(elements), guide_sha256=guide_sha(), duration=card['duration'])


def check_elements(paths, video=None):
    """Lesson: elements keep the character consistent — photos of the same hero (different angles), or one 3–8 s video. Kling on
    Higgsfield takes no reference video, so a valid video element is refused with that reason."""
    from imagecheck import verify_image
    paths = [Path(p) for p in paths or []]
    if paths and not 1 <= len(paths) <= 4:
        raise ValueError('elements: 1–4 photos of the same hero (front, 3/4 left, 3/4 right, back)')
    if any(not p.is_file() or not verify_image(p)['ok'] for p in paths):
        raise ValueError('elements must be readable local images')
    if video:
        from emotion_hook import probe_media
        d = probe_media(Path(video))['duration']
        if not 3 <= d <= 8:
            raise ValueError(f'a video element must be 3–8 s; this one is {d:.1f} s')
        raise ValueError('Kling on Higgsfield takes no reference video (captured schema 19.10.2026); use photo elements, or Seedance 2.0 video_references')
    return [str(p.resolve()) for p in paths]
