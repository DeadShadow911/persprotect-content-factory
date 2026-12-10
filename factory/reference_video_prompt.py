"""Pure compiler: a validated video card plus approved lines becomes a per-clip prompt pack.

Each real shot is routed by kind: live action is generated as a video clip, a screen insert is a
still shown in editing and a black frame is skipped. Free text is scrubbed against the observed
words and the brand list; fixed rules and speech never go through the scrubber.
"""
from __future__ import annotations

import math
import re

try:
    from .reference_card import CardError, drop_branding, scrub
    from .reference_prompt import (ANGLE_WORDS, DEVICE_WORDS, RATIO_WORDS, SHOT_WORDS, _tidy,
                                   format_section)
    from .reference_video import PURPOSE_DEFAULT, shot_kind
    from .lesson_models import visible_strings
    from .video_prompts import CAMERAS
    from . import ugc_prompts, ugc_timing
except ImportError:
    from reference_card import CardError, drop_branding, scrub
    from reference_prompt import ANGLE_WORDS, DEVICE_WORDS, RATIO_WORDS, SHOT_WORDS, _tidy, format_section
    from reference_video import PURPOSE_DEFAULT, shot_kind
    from lesson_models import visible_strings
    from video_prompts import CAMERAS
    import ugc_prompts
    import ugc_timing

MIN_MAX = {'kling': (3, 10), 'seedance': (4, 15), 'other': (3, 10)}
INVARIANTS = ('same person throughout', 'same room and light', 'same phone and wardrobe')
CONSTRAINTS = ['no text morphing', 'no new people', 'no flicker']
DEFAULT_SOUND = 'natural room tone only, no music'

MOVE_WORDS = {'locked': 'locked camera', 'handheld': 'subtle handheld camera, no abrupt moves',
              'dolly': 'one slow forward dolly', 'pan': 'one slow horizontal pan',
              'tilt': 'one slow vertical tilt', 'rack_focus': 'one rack focus',
              'subtle_push': 'gentle push-in with slight parallax', 'none': 'locked camera'}
CAMERA_MAP = {'locked': 'locked', 'handheld': 'handheld', 'dolly': 'dolly', 'pan': 'pan', 'tilt': 'tilt',
              'rack_focus': 'rack_focus', 'subtle_push': 'subtle_push', 'zoom_in': 'dolly',
              'zoom_out': 'dolly', 'whip': 'handheld', 'none': 'locked'}
PURPOSE_PHRASE = {'hook': 'the hook moment', 'problem': 'the problem is shown', 'agitation': 'the problem grows',
                  'proof': 'the proof is shown', 'solution': 'the solution appears', 'demo': 'the product is used',
                  'social_proof': 'social proof appears', 'offer': 'the offer is shown', 'cta': 'the call to action',
                  'transition': 'a transition shot'}
PERSON_RE = re.compile(r'\b(man|woman|person|people|girl|boy|guy|lady|presenter|speaker|mother|father|couple'
                       r'|hand|hands|face|older|senior|adult)\b', re.I)
RULES_HEAD = ('RULES: No words, captions, logos or marks anywhere in the frame; '
              'captions are added later in editing.')

RECIPE = {'talking_head': ('ugc_talking_presenter', 'a person talks to camera, the factory route is one presenter take'),
          'ugc_story': ('ugc-story', 'a first-person story, the factory vif.py ugc-story route'),
          'voiceover_broll': ('faceless_voiced_montage', 'a voice over pictures, no presenter on camera'),
          'screen_demo': ('faceless_voiced_ui_montage', 'a voice over a screen recording'),
          'text_story': ('living_static_text_story', 'a story carried by on-screen text'),
          'skit_dialogue': ('staged_dialogue_two_roles', 'two roles talk in a staged scene'),
          'slideshow': ('faceless_voiced_montage', 'a voice over stills, the montage route'),
          'animation': ('motion_graphic_ui_card', 'an animated graphic, not a live-action shoot')}


def _min_max(model):
    for key, value in MIN_MAX.items():
        if key != 'other' and model.startswith(key):
            return value
    return MIN_MAX['other']


def recipe_hint(card):
    """Nearest existing factory route, with a short reason."""
    fmt = (card.get('what_it_is') or {}).get('format')
    shots = card.get('shots') or []
    kinds = [shot_kind(shot) for shot in shots]
    share = (kinds.count('screen') / len(kinds)) if kinds else 0.0
    voice = str((card.get('audio') or {}).get('voice') or '')
    on_camera = voice in ('on_camera', 'dialog')
    if fmt in ('mixed', 'talking_head', 'ugc_story') and on_camera and share > 0:
        return {'recipe': 'ugc_talking_head_ui_sandwich',
                'why': 'a presenter take with a screen or overlay insert'}
    if fmt == 'mixed':
        if voice == 'voice_over' and share >= 0.5:
            return {'recipe': 'faceless_voiced_ui_montage', 'why': 'a voice over a screen recording'}
        if voice == 'voice_over':
            return {'recipe': 'faceless_voiced_montage',
                    'why': 'a voice over pictures, no presenter on camera'}
        if voice in ('', 'none'):
            return {'recipe': 'living_static_text_story', 'why': 'a story carried by on-screen text'}
    if fmt in RECIPE:
        recipe, why = RECIPE[fmt]
        return {'recipe': recipe, 'why': why}
    return {'recipe': 'none', 'why': 'no factory route matches this format'}


# ------------------------------------------------------------------ clips

def _duration_of(group):
    return group[-1]['end'] - group[0]['start']


def plan_clips(card, measured, *, model='kling3_0', max_clips=8):
    """Real shots -> generator-sized clips, one route per kind. Only generate clips count."""
    low, high = _min_max(model)
    shots = [s for s in (measured.get('shots') or []) if isinstance(s, dict)]
    card_shots = {row.get('n'): row for row in (card.get('shots') or [])}
    groups = []
    current, current_kind = [], None
    for shot in shots:
        kind = shot_kind(card_shots.get(shot.get('n')) or {})
        if current:
            same = kind == current_kind
            span = shot['end'] - current[0]['start']
            if not same or (kind == 'live' and span > high):
                groups.append((current_kind, current))
                current = []
        if not current:
            current_kind = kind
        current.append(shot)
    if current:
        groups.append((current_kind, current))

    clips = []
    for index, (kind, group) in enumerate(groups, 1):
        start, end = group[0]['start'], group[-1]['end']
        real = end - start
        purpose = (card_shots.get(group[0]['n']) or {}).get('purpose') or PURPOSE_DEFAULT
        if kind == 'black':
            route, target, duration, stretched = 'skip', round(real, 1), round(real, 1), False
        elif kind == 'screen':
            route, target, duration, stretched = 'still_insert', round(real, 1), round(real, 1), False
        else:
            route = 'generate'
            target = round(real, 1)
            duration = int(max(low, min(high, math.ceil(real - 1e-9))))
            stretched = real < low
        clips.append({'clip': index, 'shots': [s['n'] for s in group], 'start': round(start, 3),
                      'end': round(end, 3), 'duration': duration, 'target_seconds': target, 'kind': kind,
                      'route': route, 'purpose': purpose, 'multi_shot': len(group) > 1,
                      'stretched': bool(stretched)})

    kept, dropped, used = [], [], 0
    for clip in clips:
        if clip['route'] == 'generate' and used >= max_clips:
            dropped.append(clip)
            continue
        if clip['route'] == 'generate':
            used += 1
        kept.append(clip)
    return {'clips': kept, 'dropped_clips': dropped}


# ------------------------------------------------------------------ scrub helpers

def _observed(record):
    out = []
    for frame in record.get('frames') or []:
        for line in frame.get('ocr') or []:
            if len(str(line).split()) >= 3:
                out.append(str(line))
    text = (record.get('speech') or {}).get('text') or ''
    for sentence in re.split(r'(?<=[.!?])\s+', text):
        if len(sentence.split()) >= 3:
            out.append(sentence.strip())
    return out


def _safe(text):
    if not text:
        return ''
    try:
        if visible_strings(text):
            return ''
    except ValueError:
        return ''
    return text


def _age(value, presets):
    numbers = re.findall(r'\d+', str(value or ''))
    if numbers and int(numbers[-1]) < presets.get('min_subject_age', 45):
        return presets.get('subject_age', '50-65')
    return value


def _words(text):
    return len(re.findall(r"[\w']+", str(text or '')))


# ------------------------------------------------------------------ frame prompt

def _caption_style(captions, sfree):
    bits = []
    font = sfree(captions.get('font_look'))
    if font:
        bits.append(font)
    bits.append('%s, %s letters' % (captions.get('weight', 'regular'), captions.get('case', 'mixed')))
    if captions.get('color'):
        bits.append('color ' + captions['color'])
    on_background = sfree(captions.get('on_background'))
    if on_background:
        bits.append('on ' + on_background)
    position = sfree(captions.get('position'))
    if position:
        bits.append(position)
    return ', '.join(bits)


def _camera_words(card, shot, sfree):
    parts = [SHOT_WORDS.get(shot.get('shot_size'), ''), ANGLE_WORDS.get(shot.get('angle'), ''),
             MOVE_WORDS.get(shot.get('camera_move'), ''), DEVICE_WORDS.get((card.get('look') or {}).get('device_look'), '')]
    return ', '.join(part for part in parts if part)


def _rules_text(presets):
    body = ' '.join(str(rule) for rule in (presets.get('rules') or []))
    negatives = str(presets.get('style_negatives') or '')
    return ' '.join(part for part in (RULES_HEAD, body, negatives) if part)


def _color_line(card, measured, sfree):
    palette = [row.get('hex') for row in (measured.get('first_frame_palette') or []) if row.get('hex')]
    grade = sfree((card.get('look') or {}).get('grade'))
    color = []
    if palette:
        color.append('main colors ' + ', '.join(palette[:6]))
    if grade:
        color.append(grade)
    return 'COLOR: ' + _tidy(', '.join(color) + '.') if color else ''


def _live_frame_prompt(card, measured, first_shot, *, ratio, presets, sfree, format_rules=None,
                       brands=(), observed=(), hero=None, product_what=''):
    ratio_word = RATIO_WORDS.get(ratio, ratio)
    head = '%s still photo, the first frame of a video clip.' % ratio_word
    looks = sfree(card['what_it_is'].get('looks_like'))
    if looks:
        head += ' It is %s.' % looks
    parts = [head]
    if format_rules:
        section = format_section(format_rules, brands, observed, [])
        if section:
            parts.append(section)

    subject_raw = str(first_shot.get('subject') or '')
    if product_what and product_what.lower() in subject_raw.lower():
        # The reference's product must not reach the prompt; the approved hero stands in for it.
        parts.append('SUBJECT: %s.' % (hero or 'the product'))
    elif PERSON_RE.search(subject_raw):
        subject_text = sfree(first_shot.get('subject'))
        member = next((m for m in (card.get('cast') or []) if m.get('role') != 'narrator_only'), None)
        bits = [subject_text] if subject_text else []
        if member:
            age = _age(sfree(member.get('age_range')), presets)
            if age:
                bits.append('age ' + age)
            wardrobe = sfree(member.get('wardrobe'))
            if wardrobe:
                bits.append(wardrobe)
        line = 'SUBJECT: a new adult, not any person from an earlier image.'
        if bits:
            line += ' ' + _tidy(', '.join(bits) + '.')
        parts.append(line)

    setting = sfree(first_shot.get('setting'))
    if setting:
        parts.append('SETTING: ' + _tidy(setting + '.'))
    camera = _camera_words(card, first_shot, sfree)
    if camera:
        parts.append('CAMERA: ' + _tidy(camera + '.'))
    light = sfree(first_shot.get('light'))
    if light:
        parts.append('LIGHT: ' + _tidy(light + '.'))
    color = _color_line(card, measured, sfree)
    if color:
        parts.append(color)
    parts.append(_rules_text(presets))

    prompt = '\n'.join(parts)
    if visible_strings(prompt):
        raise CardError('compiled video frame prompt leaks visible text')
    return prompt


def _still_frame_prompt(card, measured, screen_lines, first_shot, *, ratio, presets, sfree, template, budget):
    ratio_word = RATIO_WORDS.get(ratio, ratio)
    subject_text = sfree(first_shot.get('subject'))
    head = '%s flat image' % ratio_word + (': %s.' % subject_text if subject_text else '.')
    parts = [head]
    on_screen = sfree(first_shot.get('on_screen'))
    if on_screen:
        parts.append('LAYOUT: ' + _tidy(on_screen + '.'))
    color = _color_line(card, measured, sfree)
    if color:
        parts.append(color)
    if template:
        parts.append('LETTERING: [screen words]')
    elif screen_lines:
        style = _caption_style(card.get('captions') or {}, sfree)
        parts.append('LETTERING: use only these lines, spelled character for character:')
        for text in screen_lines:
            parts.append('- "%s"%s.' % (text, (' - ' + style) if style else ''))
    parts.append(_rules_text(presets))
    prompt = '\n'.join(parts)
    if not template:
        visible = list(dict.fromkeys(screen_lines))
        try:
            leaked = visible_strings(prompt)
        except ValueError:
            leaked = None
        if leaked != visible:
            raise CardError('compiled video frame prompt does not expose exactly the approved lines')
    return prompt


def frame_prompt(card, measured, clip, screen_lines, *, ratio, presets, sfree, template, budget, first_shot,
                 format_rules=None, brands=(), observed=(), hero=None, product_what=''):
    route = clip.get('route')
    if route == 'skip':
        return ''
    if route == 'still_insert':
        return _still_frame_prompt(card, measured, screen_lines, first_shot, ratio=ratio, presets=presets,
                                   sfree=sfree, template=template, budget=budget)
    return _live_frame_prompt(card, measured, first_shot, ratio=ratio, presets=presets, sfree=sfree,
                              format_rules=format_rules, brands=brands, observed=observed,
                              hero=hero, product_what=product_what)


# ------------------------------------------------------------------ motion prompt

def _action_text(value, sfree, purpose):
    text = str(sfree(value) or '').strip().rstrip('.').strip()
    if not text:
        text = PURPOSE_PHRASE.get(purpose, 'the shot continues')
    if len(text) >= 2 and text[1].isupper():
        return text
    if text:
        return text[0].lower() + text[1:]
    return text


def _sound_line(card, sfree):
    audio = card.get('audio') or {}
    bits = []
    music = sfree(audio.get('music'))
    if music:
        bits.append(music)
    for item in audio.get('sfx') or []:
        value = sfree(item)
        if value:
            bits.append(value)
    if not bits:
        return 'Sound: ' + DEFAULT_SOUND + '.'
    return 'Sound: ' + ', '.join(bits) + '.'


def _camera_key(shot):
    return CAMERA_MAP.get(shot.get('camera_move'), 'locked')


def motion_prompt(card, clip, rows, *, model, ratio, speech_lines, sfree, template=False, budget=0):
    """One sentence per line, following the Kling guideline: never re-describe the first frame."""
    rows = list(rows or [])
    first = rows[0] if rows else {}
    action = _action_text(first.get('action'), sfree, clip.get('purpose'))
    hero = 'Right from the first frame: ' + action + '.'
    shot = '%s seconds, %s, one continuous take, no cuts.' % (clip.get('duration'), ratio)
    role = 'The supplied image is the exact first frame: continue it, never restage or redraw it.'
    then = []
    for row in rows[1:4]:
        text = str(sfree(row.get('action')) or '').strip().rstrip('.').strip()
        if text:
            then.append('Then: ' + _action_text(text, sfree, None) + '.')

    audio = card.get('audio') or {}
    voice = ['The person says exactly: "%s"' % text for text in speech_lines
             if model.startswith(('kling', 'seedance')) and not template]
    feel = []
    if voice and sfree(audio.get('voice_feel')):
        feel = ['Voice: ' + sfree(audio.get('voice_feel')) + '.']
    none = []
    if not speech_lines and not template and (not audio.get('voice') or audio.get('voice') == 'none'):
        none = ['Nobody speaks.']
    camera = 'Camera: ' + CAMERAS.get(_camera_key(first), CAMERAS['locked']) + '.'
    tail = voice + feel + none + [camera, _sound_line(card, sfree),
                                  'Keep unchanged from the first frame: the same person, clothes, room and light.',
                                  'Do not add any words, captions or logos. Do not change the face. Do not add new people.']

    if model.startswith('kling'):
        lines = [hero, shot, role] + then + tail
    elif model.startswith('seedance'):
        lines = ['SHOOTING SCRIPT. ' + role, shot, hero] + then + tail
    elif model.startswith('gemini'):
        lines = ['<FIRST_FRAME> ' + role, 'Single continuous shot, no scene cuts. ' + shot, hero] + then + tail
    else:
        lines = [role, shot, hero] + then + tail
    text = '\n'.join(lines)
    if template:
        text += '\nThe person says exactly: [speech line, up to %d words]' % (budget or 6)
    return text


# ------------------------------------------------------------------ pack

def _lines(copy):
    by_clip = {}
    for pos, line in enumerate((copy or {}).get('lines') or []):
        if not isinstance(line, dict):
            raise CardError('copy line %d must be an object' % pos)
        role = line.get('role')
        if role not in ('speech', 'screen'):
            raise CardError('copy line %d role must be speech or screen' % pos)
        text = line.get('text')
        if not isinstance(text, str) or not text.strip():
            raise CardError('copy line %d needs text' % pos)
        if '"' in text:
            raise CardError('copy line %d contains a double quote' % pos)
        try:
            clip = int(line.get('clip'))
        except (TypeError, ValueError):
            raise CardError('copy line %d needs a clip number' % pos)
        by_clip.setdefault(clip, []).append({'role': role, 'text': text})
    return by_clip


def _pack(record, copy, *, model, ratio, presets, brands, template, format_rules=None, hero=None):
    presets = presets or {}
    card = record['card']
    measured = record.get('measured') or {}
    shot_by_n = {row['n']: row for row in card.get('shots') or []}
    if ratio is None:
        own = measured.get('ratio')
        ratio = own if own in RATIO_WORDS else '9:16'
    brand_list = list(brands) + list(presets.get('extra_brands') or [])
    observed = _observed(record)
    product = card.get('product') or {}
    product_what = str(product.get('what') or '').strip() if product.get('present') else ''
    if product_what:
        observed = list(observed) + [product_what]

    def sc(value):
        return drop_branding(scrub(str(value or ''), brand_list, observed))

    def sfree(value):
        return _safe(sc(value))

    plan = plan_clips(card, measured, model=model)
    by_clip = _lines(copy)
    speech_rows = record.get('speech_by_shot') or []
    captions = card.get('captions') or {}

    def clip_words(clip):
        total = 0
        for n in clip['shots']:
            if 0 <= n - 1 < len(speech_rows):
                total += _words(speech_rows[n - 1].replace('(whole video)', ''))
        return total

    clips = []
    budgets = []
    unfilled = []
    for clip in plan['clips']:
        number = clip['clip']
        given = by_clip.get(number, [])
        rows = [shot_by_n[n] for n in clip['shots'] if n in shot_by_n]
        first_shot = rows[0] if rows else {}
        screen_lines = [line['text'] for line in given if line['role'] == 'screen']
        speech_lines = [line['text'] for line in given if line['role'] == 'speech']
        budget = clip_words(clip)
        route = clip['route']
        problems = []
        frame, motion, overlay_lines, needs_copy = '', '', [], False
        duration = clip['duration']
        if route == 'generate':
            frame = frame_prompt(card, measured, clip, [], ratio=ratio, presets=presets, sfree=sfree,
                                 template=template, budget=budget, first_shot=first_shot,
                                 format_rules=format_rules, brands=brand_list, observed=observed,
                                 hero=hero, product_what=product_what)
            if speech_lines and not template and model.startswith(('kling', 'seedance')):
                try:
                    joined = ' '.join(speech_lines)
                    if model.startswith('kling'):
                        needed = ugc_timing.kling_duration(ugc_timing.words(joined))
                    else:
                        needed = ugc_timing.seedance_duration(joined)['duration']
                    duration = max(duration, needed)
                except ValueError:
                    problems.append('speech too long for one clip; split it')
            active = dict(clip, duration=duration)
            try:
                motion = motion_prompt(card, active, rows, model=model, ratio=ratio,
                                       speech_lines=speech_lines, sfree=sfree, template=template, budget=budget)
            except Exception as exc:  # noqa: BLE001 - one bad clip must not fail the pack
                problems.append(str(exc))
            overlay_lines = (['[caption line, up to %d words]' % (budget or 6)] if template
                             else list(dict.fromkeys(screen_lines)))
        elif route == 'still_insert':
            frame = frame_prompt(card, measured, clip, screen_lines, ratio=ratio, presets=presets, sfree=sfree,
                                 template=template, budget=budget, first_shot=first_shot)
            needs_copy = not screen_lines
        clips.append({'clip': number, 'shots': clip['shots'], 'start': clip['start'], 'end': clip['end'],
                      'duration': duration, 'target_seconds': clip['target_seconds'], 'kind': clip['kind'],
                      'route': route, 'purpose': clip['purpose'], 'multi_shot': clip['multi_shot'],
                      'stretched': clip['stretched'], 'frame_prompt': frame, 'motion_prompt': motion,
                      'negative_prompt': (ugc_prompts.NEGATIVE if model.startswith('kling') else ''),
                      'generate_audio': bool(speech_lines), 'overlay_lines': overlay_lines,
                      'needs_copy': needs_copy,
                      'visible_text': ([] if template else list(dict.fromkeys(screen_lines))
                                       if route == 'still_insert' else []),
                      'spoken_text': ([] if template else list(speech_lines)), 'problems': problems})
        budgets.append({'clip': number, 'words': budget})
        if budget and not given:
            unfilled.append(number)
    return {'model': model, 'ratio': ratio, 'clips': clips, 'dropped_clips': plan['dropped_clips'],
            'unfilled': unfilled, 'recipe': recipe_hint(card), 'word_budget': budgets,
            'captions': {'present': bool(captions.get('present')), 'style': _caption_style(captions, sfree),
                         'per_word_highlight': bool(captions.get('per_word_highlight')),
                         'note_ru': 'Подписи добавляются при монтаже, не генератором.'}}


def compile_video(record, copy, *, model='kling3_0', ratio=None, presets=None, brands=(), format_rules=None,
                  hero=None):
    """Approved lines -> one prompt pack. A failing motion call lands in that clip's problems."""
    return _pack(record, copy, model=model, ratio=ratio, presets=presets, brands=brands, template=False,
                 format_rules=format_rules, hero=hero)


def template_video(record, *, model='kling3_0', ratio=None, presets=None, brands=(), format_rules=None,
                   hero=None):
    """The same pack with no words, only placeholders that name a maximum length."""
    return _pack(record, {}, model=model, ratio=ratio, presets=presets, brands=brands, template=True,
                 format_rules=format_rules, hero=hero)
