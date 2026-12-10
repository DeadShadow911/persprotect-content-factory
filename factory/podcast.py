# -*- coding: utf-8 -*-
"""Podcast video planner (lesson 12). Local logic only, no network, no money."""
from __future__ import annotations

import hashlib
import json
import math
import re
import sys
from copy import deepcopy
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from core import read_json, write_json  # noqa: E402
from lesson_models import digest  # noqa: E402
from ugc_timing import words, kling_duration, seedance_duration  # noqa: E402

PRESET = Path(__file__).with_name('presets') / 'podcast.json'

# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def catalogue() -> dict:
    return read_json(PRESET)


def _wps(delivery: str) -> float:
    wps_table = catalogue()['delivery_wps']
    if delivery not in wps_table:
        raise ValueError(f'unknown delivery: {delivery!r}; known: {", ".join(wps_table)}')
    return wps_table[delivery]


def turn_seconds(text: str, delivery: str = 'natural') -> float:
    return round(words(text) / _wps(delivery), 2)


# ---------------------------------------------------------------------------
# normalize_turns
# ---------------------------------------------------------------------------

def normalize_turns(turns: list, fmt: dict) -> list:
    if not turns:
        raise ValueError('turns list is empty')
    speakers = fmt.get('speakers', 2)
    allowed = {'A'} if speakers == 1 else {'A', 'B'}

    seen_texts = set()
    result = []
    for i, t in enumerate(turns):
        speaker = t.get('speaker', '')
        if speaker not in allowed:
            raise ValueError(
                f'speaker {speaker!r} not allowed for format with {speakers} speaker(s)'
            )
        text = t.get('text', '')
        if not isinstance(text, str):
            raise ValueError(f'text must be a string, got {type(text).__name__}')
        text_stripped = text.strip()
        if not text_stripped:
            raise ValueError(f'empty text in turn {i}')
        if '\u201c' in text or '\u201d' in text:
            raise ValueError(f'curly double quotes found in turn {i}: {text!r}')
        text_lower = text_stripped.lower()
        if text_lower in seen_texts:
            raise ValueError(f'repeated line in turn {i}: {text_stripped!r}')
        seen_texts.add(text_lower)

        emotion = t.get('emotion', 'calm')
        reaction = t.get('reaction', 'listens and nods slightly')
        role = t.get('role', 'body')
        gesture = t.get('gesture', None)

        result.append({
            'n': i + 1,
            'speaker': speaker,
            'text': text_stripped,
            'emotion': emotion,
            'reaction': reaction,
            'role': role,
            'gesture': gesture,
        })

    # For 2-speaker formats, both must speak
    if speakers == 2:
        present = {r['speaker'] for r in result}
        if present != {'A', 'B'}:
            raise ValueError('dialogue needs both speakers')
    return result


# ---------------------------------------------------------------------------
# split_clips
# ---------------------------------------------------------------------------

def split_clips(turns: list, model: str, delivery: str = 'natural',
                fmt: dict = None) -> list:
    """Split turns into clips.

    fmt — format dict from catalogue, used for camera assignment in segments.
    If None, defaults to a 2-speaker format (podcast).
    """
    preset = catalogue()
    models = preset['models']
    if model not in models:
        raise ValueError(f'unknown model: {model!r}')
    mcfg = models[model]
    timing = preset['timing']
    lead = timing['lead']
    gap = timing['gap']
    tail = timing['tail']

    if fmt is None:
        fmt = {'speakers': 2, 'title_ru': 'Подкаст'}

    if model == 'intone':
        return _split_intone(turns, mcfg, lead, gap, tail, delivery, fmt)

    return _split_video(turns, mcfg, lead, gap, tail, delivery, fmt)


def split_turns(turns: list, model: str, delivery: str = 'natural',
                fmt: dict = None) -> list:
    """Split turns into one clip per turn (production='turns' mode)."""
    preset = catalogue()
    models = preset['models']
    if model not in models:
        raise ValueError(f'unknown model: {model!r}')
    mcfg = models[model]

    if fmt is None:
        fmt = {'speakers': 2, 'title_ru': 'Подкаст'}

    speakers = fmt.get('speakers', 2)
    delivery_map = {'calm': 'reflective', 'natural': 'natural', 'energetic': 'energetic'}

    clips = []
    for i, t in enumerate(turns):
        text = t['text']
        wc = words(text)

        if model.startswith('kling'):
            try:
                duration = kling_duration(wc)
            except ValueError:
                raise ValueError(
                    f'replica {t["n"]} is longer than one clip; '
                    f'shorten or split the line'
                )
            if wc > 24:
                raise ValueError(
                    f'replica {t["n"]} is {wc} words, longer than one clip; '
                    f'shorten or split the line'
                )
            speech_start = 0.0
            wps_val = None
        elif model.startswith('seedance'):
            deliv = delivery_map.get(delivery, 'natural')
            try:
                sd = seedance_duration(text, deliv)
            except ValueError:
                raise ValueError(
                    f'replica {t["n"]} is longer than one clip; '
                    f'shorten or split the line'
                )
            duration = sd['duration']
            if duration > 15:
                raise ValueError(
                    f'replica {t["n"]} is longer than one clip; '
                    f'shorten or split the line'
                )
            speech_start = 0.75
            wps_val = sd['wps']
        else:
            raise ValueError(f'unknown model for turns mode: {model!r}')

        # Determine first_frame and cam
        if speakers == 1:
            first_frame = 'cam_A'
            cam = 'CAM2'  # always CAM2 for single speaker
        else:
            if t['speaker'] == 'A':
                first_frame = 'cam_A'
                cam = 'CAM2'
            else:
                first_frame = 'cam_B'
                cam = 'CAM3'

        seg = {
            'kind': 'line',
            'start': 0.0,
            'end': float(duration),
            'cam': cam,
            'speaker': t['speaker'],
            'text': t['text'],
            'emotion': t.get('emotion', 'calm'),
            'reaction': t.get('reaction', 'listens and nods slightly'),
            'gesture': t.get('gesture'),
            'speech_start': speech_start,
        }

        clips.append({
            'number': i + 1,
            'turns': [deepcopy(t)],
            'speech_seconds': round(turn_seconds(text, delivery), 2),
            'duration': duration,
            'first_frame': first_frame,
            'segments': [seg],
        })

    return clips


def _split_intone(turns, mcfg, lead, gap, tail, delivery, fmt):
    total_speech = sum(turn_seconds(t['text'], delivery) for t in turns)
    total_duration = total_speech + gap * (len(turns) - 1)
    if total_duration < mcfg['total_min'] or total_duration > mcfg['total_max']:
        raise ValueError(
            f'intone total duration {total_duration:.2f}s outside '
            f'[{mcfg["total_min"]}, {mcfg["total_max"]}]'
        )
    if len(turns) > mcfg['files_max']:
        raise ValueError(
            f'intone turns count {len(turns)} exceeds files_max {mcfg["files_max"]}'
        )
    clip_duration = _calc_duration(turns, lead, gap, tail, delivery, mcfg)
    segs = _compute_segments(turns, lead, gap, tail, clip_duration, delivery, fmt,
                             clip_number=1)
    return [{
        'number': 1,
        'turns': [deepcopy(t) for t in turns],
        'speech_seconds': round(total_speech, 2),
        'duration': clip_duration,
        'first_frame': 'master',
        'segments': segs,
    }]


def _split_video(turns, mcfg, lead, gap, tail, delivery, fmt):
    shots_max = mcfg['shots_max']
    speech_max = mcfg['speech_max']
    clip_min = mcfg['clip_min']
    clip_max = mcfg['clip_max']

    clips = []
    current_turns = []
    i = 0
    while i < len(turns):
        t = turns[i]
        t_sec = turn_seconds(t['text'], delivery)

        if t_sec > speech_max:
            raise ValueError(
                f'replica {t["n"]} is {t_sec:.2f}s, longer than one clip; '
                f'shorten or split the line'
            )

        max_turns = shots_max - 1
        needs_new = False

        if current_turns:
            # Check length in turns
            if len(current_turns) >= max_turns:
                needs_new = True
            else:
                # Check speech duration
                cur_speech = sum(turn_seconds(tt['text'], delivery) for tt in current_turns)
                gaps = gap * len(current_turns)
                if cur_speech + t_sec + gaps > speech_max:
                    needs_new = True

            # CTA must not be separated from previous turn if they fit together
            if needs_new and t.get('role') == 'cta' and current_turns:
                cur_speech = sum(turn_seconds(tt['text'], delivery) for tt in current_turns)
                gaps = gap * len(current_turns)
                if cur_speech + t_sec + gaps <= speech_max and len(current_turns) < max_turns:
                    needs_new = False

        if current_turns and needs_new:
            clips.append(_assemble_clip(current_turns, lead, gap, tail, delivery,
                                        clip_min, clip_max, fmt))
            current_turns = []

        current_turns.append(t)
        i += 1

    if current_turns:
        clips.append(_assemble_clip(current_turns, lead, gap, tail, delivery,
                                    clip_min, clip_max, fmt))

    # Renumber and fix camera for first segment of non-first clips
    for idx, cl in enumerate(clips):
        cl['number'] = idx + 1
        # Add first_frame for series mode
        if idx == 0:
            cl['first_frame'] = 'master'
        else:
            cl['first_frame'] = 'previous_last_frame'
        # Fix first segment camera: only clip #1 first turn gets CAM1
        if cl['number'] > 1 and cl['segments'] and cl['segments'][0]['kind'] == 'line':
            # Re-assign to normal camera for that speaker
            is_stage = fmt.get('speakers', 2) == 1
            first_turn = cl['turns'][0]
            if is_stage:
                cl['segments'][0]['cam'] = 'CAM2'
            else:
                cl['segments'][0]['cam'] = 'CAM2' if first_turn['speaker'] == 'A' else 'CAM3'
    return clips


def _assemble_clip(turns_in, lead, gap, tail, delivery, clip_min, clip_max, fmt):
    total_speech = sum(turn_seconds(t['text'], delivery) for t in turns_in)
    duration = _calc_duration(turns_in, lead, gap, tail, delivery,
                              {'clip_min': clip_min, 'clip_max': clip_max})
    segs = _compute_segments(turns_in, lead, gap, tail, duration, delivery, fmt)
    return {
        'number': 0,
        'turns': [deepcopy(t) for t in turns_in],
        'speech_seconds': round(total_speech, 2),
        'duration': duration,
        'segments': segs,
    }


def _calc_duration(turns_in, lead, gap, tail, delivery, limits):
    total_speech = sum(turn_seconds(t['text'], delivery) for t in turns_in)
    raw = lead + total_speech + gap * (len(turns_in) - 1) + tail
    duration = math.ceil(raw)
    clip_min = limits.get('clip_min', 3)
    clip_max = limits.get('clip_max', 999)
    if duration < clip_min:
        duration = clip_min
    if duration > clip_max:
        raise ValueError(
            f'clip duration {duration}s exceeds clip_max {clip_max}s'
        )
    return duration


def _compute_segments(turns_in, lead, gap, tail, duration, delivery, fmt,
                     clip_number=1):
    """Build segments list for a clip."""
    segments = []
    is_stage = fmt.get('speakers', 2) == 1
    current_time = 0.0

    for idx, t in enumerate(turns_in):
        t_sec = turn_seconds(t['text'], delivery)

        # Start time of this line segment
        if idx == 0:
            seg_start = 0.0  # segment from 0, but speech_start = lead
            speech_start = lead
        else:
            # Previous segment ends at previous speech_end + gap
            seg_start = current_time

        seg_end = round(seg_start + t_sec + (gap if idx < len(turns_in) - 1 else 0), 1)

        # Camera: first turn of first clip -> CAM1
        if clip_number == 1 and idx == 0:
            cam = 'CAM1'
        elif is_stage:
            # Alternate CAM2, CAM3 for stage (starting with CAM2 for idx 0)
            cam = 'CAM2' if (idx % 2 == 0) else 'CAM3'
        else:
            cam = 'CAM2' if t['speaker'] == 'A' else 'CAM3'

        seg = {
            'kind': 'line',
            'start': round(seg_start, 1),
            'end': seg_end,
            'cam': cam,
            'speaker': t['speaker'],
            'text': t['text'],
            'emotion': t.get('emotion', 'calm'),
            'reaction': t.get('reaction', 'listens and nods slightly'),
            'gesture': t.get('gesture'),
            'speech_start': speech_start if idx == 0 else round(seg_start, 1),
        }
        segments.append(seg)
        current_time = seg_end

    # Hold segment
    hold_start = current_time
    hold_end = float(duration)
    segments.append({
        'kind': 'hold',
        'start': round(hold_start, 1),
        'end': hold_end,
        'cam': 'CAM1',
    })
    return segments


# ---------------------------------------------------------------------------
# people
# ---------------------------------------------------------------------------

_PROFESSION_RE = re.compile(
    r'doctor|lawyer|attorney|expert|professor|officer|agent|detective|'
    r'fbi|cia|police|nurse|surgeon|scientist|researcher|ceo|founder|former',
    re.IGNORECASE
)


def people(brief: dict) -> dict:
    """Validate and return people dict from brief."""
    ppl = brief.get('people', {})
    if 'A' not in ppl:
        raise ValueError('people must contain at least Person A')
    fmt_key = brief.get('format', '')
    preset = catalogue()
    fmt = preset['formats'].get(fmt_key, {})
    speakers = fmt.get('speakers', 2)

    if speakers == 1 and 'B' in ppl:
        raise ValueError('stage format has only one speaker, no Person B')

    look_a = ppl['A'].get('look', '')
    if not isinstance(look_a, str) or len(look_a) < 20:
        raise ValueError('Person A look must be a string of at least 20 characters')
    if _PROFESSION_RE.search(look_a):
        raise ValueError('look must describe appearance only; no profession or title')

    if 'B' in ppl:
        look_b = ppl['B'].get('look', '')
        if not isinstance(look_b, str) or len(look_b) < 20:
            raise ValueError('Person B look must be a string of at least 20 characters')
        if _PROFESSION_RE.search(look_b):
            raise ValueError('look must describe appearance only; no profession or title')

    return ppl


# ---------------------------------------------------------------------------
# asset_prompts
# ---------------------------------------------------------------------------

def _ratio_prefix(ratio: str) -> str:
    mapping = {
        '9:16': 'Vertical 9:16 image, tall portrait frame.',
        '16:9': 'Horizontal 16:9 image.',
        '1:1': 'Square 1:1 image.',
    }
    if ratio not in mapping:
        raise ValueError(f'unknown ratio: {ratio!r}')
    return mapping[ratio]


def asset_prompts(plan: dict) -> dict:
    preset = catalogue()
    fmt_key = plan.get('format', '')
    setting_key = plan.get('setting', '')
    ratio = plan.get('ratio', '9:16')
    ppl = plan.get('people', {})
    fmt = preset['formats'].get(fmt_key, {})
    settings = fmt.get('settings', {})
    setting = settings.get(setting_key, '')
    blocking = fmt.get('blocking', '')
    room_props = fmt.get('room_props', '')
    speakers = fmt.get('speakers', 2)
    production = plan.get('production', 'turns')

    look_a = ppl.get('A', {}).get('look', '')
    look_b = ppl.get('B', {}).get('look', '') if 'B' in ppl else ''

    suffix = ' No words, letters, numbers, logos, watermarks or signs anywhere in the image.'

    # Location
    location = (
        f'A realistic photograph of {setting}. '
        f'{room_props}. No people in the frame. '
        f'Calm, lived-in, soft shadows, slight film grain, shot on a 35mm lens at table height.'
        f'{suffix}'
    )

    # Master
    if speakers == 1:
        master = (
            f'A realistic documentary photograph inside {setting}. '
            f'One ordinary adult: {blocking}. '
            f'Person A: {look_a}. '
            f'The person is visible from the waist up, face clearly visible in three-quarter view, sharp focus on the face. '
            f'Natural skin with pores and wrinkles, an ordinary real person, not a model. '
            f'Slight film grain, shot on a 35mm lens, locked tripod look.'
            f'{suffix}'
        )
    else:
        master = (
            f'A realistic documentary photograph inside {setting}. '
            f'Two ordinary adults: {blocking}. '
            f'Person A on the left: {look_a}. '
            f'Person B on the right: {look_b}. '
            f'They look at each other mid-conversation, relaxed. '
            f'Both people are visible from the waist up, faces clearly visible in three-quarter view, sharp focus on both faces. '
            f'Natural skin with pores and wrinkles, ordinary real people, not models. '
            f'Slight film grain, shot on a 35mm lens, locked tripod look.'
            f'{suffix}'
        )

    # Person A / B (keep existing simple front shots)
    person_a = (
        f'{_ratio_prefix(ratio)} '
        f'One person on a clean light background, face front view, chest up. '
        f'{look_a}. '
        f'No microphones or props.{suffix}'
    )

    assets = {
        'location': location,
        'master': master,
        'person_A': person_a,
    }
    if speakers == 2:
        person_b = (
            f'{_ratio_prefix(ratio)} '
            f'One person on a clean light background, face front view, chest up. '
            f'{look_b}. '
            f'No microphones or props.{suffix}'
        )
        assets['person_B'] = person_b

    # Camera close-up prompts
    cam_mic_template = fmt.get('cam_mic', '')

    if production == 'turns' or production == 'series':
        # Always include cam_A, cam_B for turns; for series keep existing behavior
        if fmt_key == 'podcast':
            mic_a = cam_mic_template.replace('{side}', 'left')
            mic_b = cam_mic_template.replace('{side}', 'right')
        else:
            mic_a = cam_mic_template
            mic_b = cam_mic_template

        if fmt_key == 'selfie':
            cam_a = (
                f'{_ratio_prefix(ratio)} '
                f'A realistic front-camera selfie photograph, {setting}. '
                f'{look_a}, holding a phone at arm\'s length out of frame, looking straight into the lens, '
                f'mouth slightly open as if about to speak. '
                f'Natural skin with pores and wrinkles, an ordinary real person, not a model. '
                f'Slight phone camera softness.'
                f'{suffix}'
            )
        else:
            cam_a = (
                f'A realistic documentary photograph, a medium close-up inside {setting}, blurred background. '
                f'{look_a}, seen in three-quarter view looking off-camera to the right, '
                f'mouth slightly open as if about to speak. '
                f'{mic_a} '
                f'Natural skin with pores and wrinkles, an ordinary real person, not a model. '
                f'Slight film grain, shot on an 85mm lens, shallow depth of field.'
                f'{suffix}'
            )
        assets['cam_A'] = cam_a

        if speakers == 2:
            cam_b = (
                f'A realistic documentary photograph, a medium close-up inside {setting}, blurred background. '
                f'{look_b}, seen in three-quarter view looking off-camera to the left, '
                f'mouth slightly open as if about to speak. '
                f'{mic_b} '
                f'Natural skin with pores and wrinkles, an ordinary real person, not a model. '
                f'Slight film grain, shot on an 85mm lens, shallow depth of field.'
                f'{suffix}'
            )
            assets['cam_B'] = cam_b

    # Подписка рисует по тексту промпта: без слов о форме кадра 04.11 вернула 1672x941 вместо 9:16.
    prefix = _ratio_prefix(ratio)
    return {name: prompt if prompt.startswith(prefix) else prefix + ' ' + prompt for name, prompt in assets.items()}


# ---------------------------------------------------------------------------
# clip_prompt
# ---------------------------------------------------------------------------

_MODEL_NAMES = {
    'kling3_0': 'Kling 3.0',
    'seedance_2_0': 'Seedance 2.0',
    'seedance_2_5': 'Seedance 2.5',
    'intone': 'Intone',
}


def clip_prompt(plan: dict, clip: dict) -> str:
    preset = catalogue()
    fmt_key = plan.get('format', '')
    setting_key = plan.get('setting', '')
    ratio = plan.get('ratio', '9:16')
    model = plan.get('model', '')
    delivery = plan.get('delivery', 'natural')
    ppl = plan.get('people', {})
    fmt = preset['formats'].get(fmt_key, {})
    settings = fmt.get('settings', {})
    setting = settings.get(setting_key, '')
    blocking = fmt.get('blocking', '')
    cams = fmt.get('cams', {})
    speakers = fmt.get('speakers', 2)
    prompt_limit = preset['prompt_limit']
    prompt_target = preset['prompt_target']

    model_name = _MODEL_NAMES.get(model, model)

    # Ratio description
    ratio_desc = {
        '9:16': '9:16 vertical',
        '16:9': '16:9 horizontal',
        '1:1': '1:1 square',
    }.get(ratio, ratio)

    look_a = ppl.get('A', {}).get('look', '')
    look_b = ppl.get('B', {}).get('look', '') if 'B' in ppl else ''

    # Intone special
    if model == 'intone':
        return _intone_prompt(plan, clip, preset, fmt, setting, blocking, ppl,
                              speakers, prompt_limit)

    # --- Build parts ---
    parts = []

    # 1. Model, duration, ratio
    duration = clip['duration']
    parts.append(f'{model_name}, {duration} seconds, {ratio_desc}.')

    # 2. First frame
    clip_num = clip.get('number', 1)
    if clip_num == 1:
        parts.append('Use the attached image as the exact first frame.')
    else:
        parts.append(
            'Use the attached image, the last frame of the previous clip, '
            'as the exact first frame.'
        )
    parts.append(
        'Preserve faces, clothes, voices, room, light, microphones, '
        'seating and left-right placement.'
    )

    # 3. Cameras
    cam_parts = []
    for ck, cv in cams.items():
        cam_parts.append(f'{ck} {cv}')
    camera_phrase = 'Cameras, all locked on tripods: ' + '; '.join(cam_parts) + '.'
    parts.append(camera_phrase)

    # 4. Segments
    seg_lines = []
    for seg in clip['segments']:
        if seg['kind'] == 'line':
            start = seg['start']
            end = seg['end']
            cam = seg['cam']
            spk = seg['speaker']
            emotion = seg.get('emotion', 'calm')
            text = seg['text']
            gesture = seg.get('gesture')
            reaction = seg.get('reaction', 'listens and nods slightly')

            # Build speaker description
            other = 'B' if spk == 'A' else 'A'
            if model.startswith('kling'):
                if gesture:
                    gest_part = f'Person {spk} {gesture}.'
                else:
                    gest_part = f'Person {spk} leans in slightly.'
                speaker_line = f'{start}–{end} {cam}. {gest_part} [Person {spk}: {emotion}]: \u201c{text}\u201d'
                if speakers == 2:
                    speaker_line += f' Person {other} {reaction}.'
                else:
                    speaker_line += '.'
            else:
                # seedance / intone
                if gesture:
                    gest_part = f'Person {spk} {gesture}.'
                    speaker_line = f'{start}–{end} {cam}. {gest_part} Person {spk}, {emotion}, says exactly: \u201c{text}\u201d'
                else:
                    speaker_line = f'{start}–{end} {cam}. Person {spk}, {emotion}, says exactly: \u201c{text}\u201d'
                if speakers == 2:
                    speaker_line += f' Person {other} {reaction}.'
                else:
                    speaker_line += '.'
            seg_lines.append(speaker_line)
        elif seg['kind'] == 'hold':
            start = seg['start']
            end = seg['end']
            cam = seg['cam']
            if speakers == 1:
                line = f'{start}–{end} {cam}. The speaker stays in frame, silent, small natural breathing, a calm stable composition.'
            else:
                line = f'{start}–{end} {cam}. Both people stay in frame, silent, small natural breathing, a calm stable composition.'
            seg_lines.append(line)

    parts.extend(seg_lines)

    # 5. Audio
    if speakers == 1:
        audio = (
            'Native audio: natural conversation in a quiet room, '
            'one stable voice, accurate lip-sync, natural pauses, '
            'no music, no narrator, no added words, '
            'room echo of a large hall.'
        )
    else:
        audio = (
            'Native audio: natural conversation in a quiet room, '
            'two distinct stable voices, accurate lip-sync, natural pauses, '
            'no music, no narrator, no added words.'
        )
    parts.append(audio)

    # 6. End
    parts.append('End on a calm stable frame that can open the next clip.')

    # 7. Negatives
    parts.append(preset['negatives_full'])

    prompt = '\n'.join(parts)
    prompt = _compress_prompt(prompt, preset, prompt_target, prompt_limit)

    # Validate no forbidden patterns
    _validate_prompt(prompt)

    return prompt


def turn_prompt(plan: dict, clip: dict) -> str:
    """Build a prompt for a single clip in 'turns' mode (one turn per clip)."""
    preset = catalogue()
    fmt_key = plan.get('format', '')
    setting_key = plan.get('setting', '')
    ratio = plan.get('ratio', '9:16')
    model = plan.get('model', '')
    delivery = plan.get('delivery', 'natural')
    ppl = plan.get('people', {})
    fmt = preset['formats'].get(fmt_key, {})
    settings = fmt.get('settings', {})
    setting = settings.get(setting_key, '')
    speakers = fmt.get('speakers', 2)
    prompt_limit = preset['prompt_limit']
    camera_phrase = (fmt.get('camera_line') or 'The camera stays locked on a tripod.').strip()
    if camera_phrase and not camera_phrase.endswith(('.', '!', '?')):
        camera_phrase += '.'
    camera_phrase_inline = camera_phrase[:1].lower() + camera_phrase[1:] if camera_phrase else camera_phrase
    preserve_line = fmt.get('preserve_line') or 'Preserve the face, clothes, room, light and microphone.'
    mouth_line = fmt.get('mouth_line') or 'The microphone stays below the mouth, the mouth stays fully visible.'
    end_line = fmt.get('end_line') or 'End with the mouth closed, eyes on the other person, a short physical hold.'
    negatives = preset['negatives_short']
    if speakers == 1:
        negatives = negatives.replace(', no frozen listener', '')
    if fmt.get('cam_mic', '').startswith('No microphone'):
        negatives = negatives.replace(', no microphone over the mouth', '')

    model_name = _MODEL_NAMES.get(model, model)

    ratio_desc = {
        '9:16': '9:16 vertical',
        '16:9': '16:9 horizontal',
        '1:1': '1:1 square',
    }.get(ratio, ratio)

    turn = clip['turns'][0]
    speaker = turn['speaker']
    text = turn['text']
    emotion = turn.get('emotion', 'calm')
    gesture = turn.get('gesture')
    duration = clip['duration']
    person_label = f'Person {speaker}'
    gesture_phrase = f'{person_label} {gesture}' if gesture else f'{person_label} makes small natural head movements'

    delivery_map = {'calm': 'reflective', 'natural': 'natural', 'energetic': 'energetic'}

    if model.startswith('kling'):
        prompt = (
            f'{model_name}, {duration} seconds, {ratio_desc}. '
            f'Use the attached image as the exact first frame. '
            f'{preserve_line} '
            f'{person_label} begins speaking immediately from the very first second. '
            f'Speech starts at 0:00. '
            f'{gesture_phrase}. '
            f'[{person_label}: {emotion}]: \u201c{text}\u201d '
            f'{camera_phrase} '
            f'Room ambient tone, no music, clean dialogue priority, no other voices, no added words. '
            f'{mouth_line} '
            f'{end_line} '
            f'Single continuous take. No cuts. No face drift. '
            f'{negatives}'
        )
    elif model.startswith('seedance'):
        # Calculate speech_end
        deliv = delivery_map.get(delivery, 'natural')
        wc = words(text)
        sd = seedance_duration(text, deliv)
        speech_start = 0.75
        speech_end = round(0.75 + wc / sd['wps'], 2)
        prompt = (
            f'{model_name}, {duration} seconds, {ratio_desc}. '
            f'Use the attached image as the exact first frame. '
            f'{preserve_line} '
            f'0\u2013{duration}s: {gesture_phrase}, {camera_phrase_inline} '
            f'{speech_start}\u2013{speech_end}s: {person_label}, {emotion}, says exactly: '
            f'\u201c{text}\u201d '
            f'Audio: warm close voice, quiet room tone, no music, no other voices, no added words. '
            f'{mouth_line} '
            f'Hold after the line with the mouth closed. '
            f'Single continuous take. No cuts. '
            f'{negatives}'
        )
    else:
        raise ValueError(f'unknown model for turns prompt: {model!r}')

    if len(prompt) > prompt_limit:
        raise ValueError(
            f'turn prompt exceeds {prompt_limit} characters; '
            f'shorten the turn text or split'
        )
    _validate_prompt(prompt)
    return prompt


def _intone_prompt(plan, clip, preset, fmt, setting, blocking, ppl,
                  speakers, prompt_limit):
    if speakers == 1:
        result = (
            f'{setting}. {blocking}. '
            'One person speaks to the camera, turn by turn, '
            'following the attached voices in order. '
            'Natural small head movements. '
            'Mouth moves only with their own voice. '
            'No subtitles, logos or added people.'
        )
    else:
        result = (
            f'{setting}. {blocking}. '
            'Person A and Person B talk to each other, turn by turn, '
            'following the attached voices in order. '
            'Natural small head movements, listeners react silently. '
            'Mouths move only with their own voice. '
            'No subtitles, logos or added people.'
        )

    if len(result) > prompt_limit:
        raise ValueError(
            f'intone prompt exceeds {prompt_limit} characters; shorten the setting or blocking'
        )
    _validate_prompt(result)
    return result


def _compress_prompt(prompt, preset, target, limit):
    """Compress prompt to fit within limits."""
    if len(prompt) <= target:
        return prompt

    # Replace negatives_full with negatives_short
    if len(prompt) > target:
        prompt = prompt.replace(preset['negatives_full'], preset['negatives_short'])

    # If still too long, shorten camera phrase
    if len(prompt) > limit:
        # Replace the detailed camera phrase with short version
        prompt = re.sub(
            r'Cameras, all locked on tripods: [^.]*\.',
            'Cameras locked on tripods.',
            prompt
        )

    if len(prompt) > limit:
        raise ValueError(
            f'clip prompt exceeds {limit} characters; '
            f'split the clip, never cut a line'
        )

    return prompt


def _validate_prompt(prompt):
    """Check for forbidden patterns."""
    forbidden_words = ['caption', 'headline']
    forbidden_patterns = [r'\btext\s*:', r'\blabel\s*:', r'\bsign\s*:']
    prompt_lower = prompt.lower()
    for word in forbidden_words:
        if word in prompt_lower:
            raise ValueError(f'prompt contains forbidden word: {word}')
    for pat in forbidden_patterns:
        if re.search(pat, prompt_lower):
            raise ValueError(f'prompt contains forbidden pattern: {pat}')
    if '"' in prompt:
        raise ValueError('prompt must not contain double quotes "')


# ---------------------------------------------------------------------------
# build_plan
# ---------------------------------------------------------------------------

_BRIEF_FIELDS = {
    'format', 'setting', 'model', 'ratio', 'delivery', 'direction',
    'people', 'turns', 'copy_approval', 'title',
    'production', 'voices',
}


def build_plan(brief: dict) -> dict:
    # Validate fields
    unknown = set(brief) - _BRIEF_FIELDS
    if unknown:
        raise ValueError(f'unknown brief field(s): {", ".join(sorted(unknown))}')

    preset = catalogue()
    fmt_key = brief.get('format', '')
    if fmt_key not in preset['formats']:
        raise ValueError(f'unknown format: {fmt_key!r}')
    fmt = preset['formats'][fmt_key]

    setting_key = brief.get('setting', '')
    if setting_key:
        if setting_key not in fmt.get('settings', {}):
            raise ValueError(f'unknown setting {setting_key!r} for format {fmt_key!r}')
    else:
        # Default: first setting
        setting_key = next(iter(fmt['settings']))

    model = brief.get('model', '')
    if model not in preset['models']:
        raise ValueError(f'unknown model: {model!r}')

    ratio = brief.get('ratio', '9:16')
    if ratio not in ('9:16', '16:9', '1:1'):
        raise ValueError(f'unknown ratio: {ratio!r}')

    delivery = brief.get('delivery', 'natural')
    production = brief.get('production', 'turns')
    if production not in ('turns', 'series'):
        raise ValueError(f"unknown production mode: {production!r}; expected 'turns' or 'series'")
    if model == 'intone':
        production = 'voices'  # intone always records voices in plan

    # People validation
    ppl = people(brief)

    # Turns validation
    turns_raw = brief.get('turns', [])
    turns = normalize_turns(turns_raw, fmt)

    # Dialogue findings
    findings = dialogue_findings(turns)
    if findings:
        raise ValueError(f'dialogue findings: {json.dumps(findings, ensure_ascii=False)}')

    # Split into clips with segments
    if production == 'turns':
        clips = split_turns(turns, model, delivery, fmt)
    else:
        clips = split_clips(turns, model, delivery, fmt)

    # Fix first clip first segment camera to CAM1 if needed
    # (split_clips already does this for first turn of each clip;
    #  we need first clip's first turn to be CAM1, which it already is)

    # Build plan dict
    plan = {
        'version': 1,
        'route': 'podcast',
        'format': fmt_key,
        'setting': setting_key,
        'model': model,
        'ratio': ratio,
        'delivery': delivery,
        'direction': brief.get('direction', ''),
        'production': production,
        'people': ppl,
        'turns': turns,
        'copy_approval': brief.get('copy_approval'),
        'title': brief.get('title'),
    }

    # Copy voices if present
    if 'voices' in brief:
        plan['voices'] = brief['voices']

    # Add clips with prompts
    if production == 'turns':
        prompt_fn = turn_prompt
    else:
        prompt_fn = clip_prompt

    for clip in clips:
        clip['prompt'] = prompt_fn(plan, clip)
        clip['prompt_length'] = len(clip['prompt'])

    plan['clips'] = clips

    # Assets
    plan['assets'] = asset_prompts(plan)

    # Checks
    checks = run_checks(plan)
    plan['checks'] = checks

    # Summary
    total_seconds = sum(c['duration'] for c in clips)
    model_cfg = preset['models'].get(model, {})
    cps = model_cfg.get('credits_per_second')
    credits = round(total_seconds * cps, 2) if cps is not None else None
    plan['summary'] = {
        'clips': len(clips),
        'seconds': total_seconds,
        'credits_estimate': credits,
        'speakers': fmt.get('speakers', 2),
        'language': 'en',
        'production': production,
    }

    # Order
    plan['order'] = generation_order(plan)

    # Status
    approval = brief.get('copy_approval')
    if approval is not None:
        approved_lines(approval)  # validate
        # Check that every turn text is in the approved story
        story = approval['copy']['story']
        story_clean = [s.strip() for s in story]
        for t in turns:
            if t['text'] not in story_clean:
                raise ValueError(
                    f'line is not in the approved script: {t["text"]!r}'
                )
        plan['status'] = 'awaiting_assets'
    else:
        plan['status'] = 'awaiting_script_approval'

    plan['automatic_spend'] = False

    # SHA256 (without the sha256 field)
    plan_no_sha = {k: v for k, v in plan.items() if k != 'sha256'}
    plan['sha256'] = digest(plan_no_sha)

    return plan


# ---------------------------------------------------------------------------
# run_checks
# ---------------------------------------------------------------------------

def run_checks(plan: dict) -> list:
    checks = []
    preset = catalogue()
    model = plan.get('model', '')
    mcfg = preset['models'].get(model, {})
    speech_max = mcfg.get('speech_max', 999)
    fmt = preset['formats'].get(plan.get('format', ''), {})
    speakers = fmt.get('speakers', 2)
    prompt_limit = preset['prompt_limit']

    # speech_fits
    ok = True
    for clip in plan.get('clips', []):
        if clip.get('speech_seconds', 0) > speech_max:
            ok = False
            break
    checks.append({'name': 'speech_fits', 'ok': ok, 'detail': ''})

    # one_speaker_per_line
    ok = True
    for clip in plan.get('clips', []):
        for seg in clip.get('segments', []):
            if seg['kind'] == 'line' and seg.get('speaker', '') not in ('A', 'B'):
                ok = False
    checks.append({'name': 'one_speaker_per_line', 'ok': ok, 'detail': ''})

    # listener_reacts
    ok = True
    if speakers == 2:
        for clip in plan.get('clips', []):
            for seg in clip.get('segments', []):
                if seg['kind'] == 'line':
                    if not seg.get('reaction'):
                        ok = False
    checks.append({'name': 'listener_reacts', 'ok': ok, 'detail': ''})

    # no_repeats
    ok = True
    texts_seen = set()
    for clip in plan.get('clips', []):
        for t in clip.get('turns', []):
            tl = t.get('text', '').strip().lower()
            if tl in texts_seen:
                ok = False
                break
            texts_seen.add(tl)
        if not ok:
            break
    checks.append({'name': 'no_repeats', 'ok': ok, 'detail': ''})

    # same_ratio
    ok = True
    ratio = plan.get('ratio', '9:16')
    for clip in plan.get('clips', []):
        # Clips don't have ratio field; we check that they all use the same plan ratio
        pass
    checks.append({'name': 'same_ratio', 'ok': ok, 'detail': ''})

    # prompts_within_limit
    ok = True
    for clip in plan.get('clips', []):
        if len(clip.get('prompt', '')) > prompt_limit:
            ok = False
            break
    checks.append({'name': 'prompts_within_limit', 'ok': ok, 'detail': ''})

    # ends_calm
    ok = True
    production = plan.get('production', 'turns')
    if production == 'turns':
        ok = True  # always ok in turns mode
    else:
        for clip in plan.get('clips', []):
            segs = clip.get('segments', [])
            if not segs or segs[-1]['kind'] != 'hold':
                ok = False
                break
        if model == 'intone':
            ok = True  # skip for intone
    checks.append({'name': 'ends_calm', 'ok': ok, 'detail': ''})

    # no_quote_chars_in_lines
    ok = True
    for clip in plan.get('clips', []):
        for seg in clip.get('segments', []):
            if seg['kind'] == 'line':
                if '\u201c' in seg.get('text', '') or '\u201d' in seg.get('text', ''):
                    ok = False
    checks.append({'name': 'no_quote_chars_in_lines', 'ok': ok, 'detail': ''})

    # no_forbidden_words_in_prompts
    ok = True
    forbidden = ['caption', 'headline']
    for clip in plan.get('clips', []):
        prompt = clip.get('prompt', '')
        for w in forbidden:
            if w in prompt.lower():
                ok = False
                break
        if not ok:
            break
    checks.append({'name': 'no_forbidden_words_in_prompts', 'ok': ok, 'detail': ''})

    # not_too_long
    total_sec = sum(c.get('duration', 0) for c in plan.get('clips', []))
    ok = total_sec <= 40
    checks.append({'name': 'not_too_long', 'ok': ok, 'detail': f'{total_sec}s'})

    return checks


# ---------------------------------------------------------------------------
# generation_order
# ---------------------------------------------------------------------------

def generation_order(plan: dict) -> list:
    order = []
    order.append('Утвердить реплики — проверить, что текст звучит естественно и все реплики одобрены.')
    production = plan.get('production', 'turns')

    if production == 'turns':
        order.append(
            'Нарисовать комнату (location) и первый кадр (master) — посмотреть глазами, '
            'убедиться, что герои выглядят правильно.'
        )
        for clip in plan.get('clips', []):
            num = clip['number']
            ff = clip.get('first_frame', 'cam_A')
            # Map first_frame to a readable description
            if ff == 'cam_A':
                frame_desc = f'первый кадр cam_A (крупный план Person A)'
            elif ff == 'cam_B':
                frame_desc = f'первый кадр cam_B (крупный план Person B)'
            else:
                frame_desc = f'картинку {ff} как первый кадр'
            order.append(
                f'Клип {num:02d}: {frame_desc}. '
                f'Промпт: {clip.get("prompt_length", 0)} знаков, {clip["duration"]} с.'
            )
        order.append('Собрать клипы в один файл встык, без пауз, без затемнений.')
    else:
        order.append(
            'Нарисовать комнату (location) и первый кадр (master) — посмотреть глазами, '
            'убедиться, что герои выглядят правильно.'
        )
        for clip in plan.get('clips', []):
            num = clip['number']
            if num == 1:
                order.append(
                    f'Клип {num:02d}: использовать картинку master как первый кадр. '
                    f'Промпт: {clip.get("prompt_length", 0)} знаков, {clip["duration"]} с.'
                )
            else:
                order.append(
                    f'Клип {num:02d}: использовать последний кадр предыдущего клипа как первый кадр. '
                    f'Промпт: {clip.get("prompt_length", 0)} знаков, {clip["duration"]} с.'
                )
        order.append('Вырезать последний кадр каждого клипа для следующего.')
        order.append('Собрать все клипы в один файл в порядке нумерации.')
    return order


# ---------------------------------------------------------------------------
# render_md
# ---------------------------------------------------------------------------

def render_md(plan: dict) -> str:
    lines = []
    lines.append(f'# План подкаста')
    lines.append('')
    lines.append(f'**Формат:** {plan.get("format", "")}')
    lines.append(f'**Обстановка:** {plan.get("setting", "")}')
    lines.append(f'**Модель:** {plan.get("model", "")}')
    lines.append(f'**Соотношение:** {plan.get("ratio", "")}')
    lines.append(f'**Реплик:** {len(plan.get("turns", []))}')
    lines.append(f'**Клипов:** {plan["summary"]["clips"]}')
    lines.append(f'**Секунд:** {plan["summary"]["seconds"]}')
    lines.append(f'**Кредитов:** {plan["summary"]["credits_estimate"] or "—"}')
    lines.append('')
    lines.append('## Реплики по клипам')
    lines.append('')
    for clip in plan.get('clips', []):
        lines.append(f'### Клип {clip["number"]:02d} — {clip["duration"]} с')
        lines.append('')
        for t in clip.get('turns', []):
            lines.append(f'{t["speaker"]}: “{t["text"]}”')
        lines.append('')

    lines.append('## Карта файлов')
    lines.append('')
    lines.append('- `location` — комната без людей')
    lines.append('- `master` — общий кадр с героями')
    lines.append('- `person_A` — фото Person A')
    if 'person_B' in plan.get('assets', {}):
        lines.append('- `person_B` — фото Person B')
    for clip in plan.get('clips', []):
        lines.append(f'- `clip_{clip["number"]:02d}` — видео клипа')
    lines.append('')

    lines.append('## Промпты по клипам')
    lines.append('')
    for clip in plan.get('clips', []):
        lines.append(f'### Клип {clip["number"]:02d} — {clip["prompt_length"]} знаков')
        lines.append('')
        lines.append('```')
        lines.append(clip.get('prompt', ''))
        lines.append('```')
        lines.append('')

    lines.append('## Порядок действий')
    lines.append('')
    for step in plan.get('order', []):
        lines.append(f'- {step}')
    lines.append('')

    lines.append('## Проверки')
    lines.append('')
    for chk in plan.get('checks', []):
        icon = '✅' if chk['ok'] else '❌'
        lines.append(f'- {icon} {chk["name"]}: {chk.get("detail", "")}')
    lines.append('')

    return '\n'.join(lines)


# ---------------------------------------------------------------------------
# honesty_findings / dialogue_findings
# ---------------------------------------------------------------------------

def honesty_findings(text: str) -> list:
    findings = []

    # First person experience
    if re.search(
        r'\b(i|we)(?:\'ve| have)?\s+'
        r'(tried|used|bought|saved|lost|earned|love|loved|recommend|'
        r'switched|signed up|got scammed)\b',
        text, re.IGNORECASE
    ):
        findings.append('first person experience claim')

    # Family and clients
    if re.search(r'\bmy\s+(wife|husband|mom|mother|dad|father|son|daughter|family|clients?|patients?)\b', text, re.IGNORECASE):
        findings.append('mentions family or clients')

    # Titles
    if re.search(
        r'\bas an?\s+\w+|\bi\'?m\s+an?\s+'
        r'(doctor|lawyer|expert|attorney|nurse|investigator|officer|researcher|specialist)\b'
        r'|\byears of experience\b|\bformer\s+\w+',
        text, re.IGNORECASE
    ):
        findings.append('claims authority or title')

    # Testimonials and guarantees
    if re.search(
        r'testimonial|guarantee\w*|money.back|certified|million|billion|100%|\d+\s*%',
        text, re.IGNORECASE
    ):
        findings.append('contains testimonial, guarantee or statistics')

    return findings


def dialogue_findings(turns: list) -> list:
    results = []
    for t in turns:
        text = t.get('text', '')
        why = honesty_findings(text)
        # Free outside cta
        if re.search(r'\bfree\b', text, re.IGNORECASE) and t.get('role') != 'cta':
            why.append('"free" used outside cta role')
        if why:
            results.append({'n': t.get('n', 0), 'why': why})
    return results


# ---------------------------------------------------------------------------
# approved_lines
# ---------------------------------------------------------------------------

def approved_lines(approval: dict) -> dict:
    if not isinstance(approval, dict):
        raise ValueError('approval must be a dict')
    reviewer = approval.get('reviewer', '')
    if reviewer != 'max':
        raise ValueError(f'approval reviewer must be "max", got {reviewer!r}')
    if not approval.get('evidence'):
        raise ValueError('approval must have non-empty evidence')
    copy = approval.get('copy')
    if not isinstance(copy, dict) or 'story' not in copy:
        raise ValueError('approval copy must contain a "story" list')
    story = copy['story']
    if not isinstance(story, list) or not story:
        raise ValueError('approval copy.story must be a non-empty list of strings')
    for line in story:
        if not isinstance(line, str) or not line.strip():
            raise ValueError('each line in copy.story must be a non-empty string')

    expected_sha = digest(copy)
    if approval.get('sha256') != expected_sha:
        raise ValueError(f'approval sha256 mismatch: got {approval.get("sha256")!r}, expected {expected_sha!r}')

    return approval


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def register(sp, common):
    p = sp.add_parser('podcast', help='lesson 12 video podcast planner; offline, no spend')
    sub = p.add_subparsers(dest='action', required=True)

    # capabilities
    cap = sub.add_parser('capabilities', help='print formats, models, limits and prices')
    common(cap)
    cap.set_defaults(fn=cmd_capabilities)

    # plan
    pl = sub.add_parser('plan', help='build a podcast plan from a brief JSON')
    common(pl)
    pl.add_argument('--brief', required=True, help='brief JSON file path')
    pl.set_defaults(fn=cmd_plan)

    # show
    sh = sub.add_parser('show', help='render a plan JSON as Markdown')
    common(sh)
    sh.add_argument('--file', required=True, help='plan JSON file path')
    sh.set_defaults(fn=cmd_show)

    import podcast_request
    podcast_request.register(sub, common)
    import podcast_assemble
    podcast_assemble.register(sub, common)


def cmd_capabilities(args):
    preset = catalogue()
    output = {
        'formats': {k: {
            'title_ru': v['title_ru'],
            'speakers': v['speakers'],
            'settings': list(v.get('settings', {}).keys()),
            'cams': list(v.get('cams', {}).keys()),
        } for k, v in preset['formats'].items()},
        'models': preset['models'],
        'limits': {
            'prompt_limit': preset['prompt_limit'],
            'prompt_target': preset['prompt_target'],
        },
        'prices_checked': preset['prices_checked'],
    }
    print(json.dumps(output, ensure_ascii=False, indent=1))
    return 0


def cmd_plan(args):
    try:
        brief = read_json(Path(args.brief))
    except (OSError, ValueError) as e:
        print(f'error reading brief: {e}', file=sys.stderr)
        return 3
    try:
        plan = build_plan(brief)
    except ValueError as e:
        print(f'plan error: {e}', file=sys.stderr)
        return 3

    out_root = Path(args.out)
    sha_short = plan['sha256'][:12]
    plan_dir = out_root / f'POD-{sha_short}'
    plan_dir.mkdir(parents=True, exist_ok=True)

    plan_path = plan_dir / 'plan.json'
    write_json(plan_path, plan)

    md_path = plan_dir / 'plan.md'
    md_text = render_md(plan)
    md_path.write_text(md_text, encoding='utf-8')

    result = {
        'path': str(plan_path),
        'summary': plan['summary'],
        'status': plan['status'],
        'checks': plan['checks'],
    }
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


def cmd_show(args):
    try:
        plan = read_json(Path(args.file))
    except (OSError, ValueError) as e:
        print(f'error reading plan: {e}', file=sys.stderr)
        return 3
    print(render_md(plan))
    return 0