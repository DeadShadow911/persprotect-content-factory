"""Reference card for videos: probe, shots, frames, speech, validation and the analyze pipeline.

Everything here is stdlib only. Every external call (ffprobe, ffmpeg, scene detection, ASR,
OCR, loudness, vision) is reachable through an injectable parameter or a small module-level
helper, so the whole pipeline runs offline in tests.
"""
from __future__ import annotations

import hashlib
import math
import re
import subprocess
from pathlib import Path

try:
    from . import core, reference_measure, reference_vision
    from .reference_card import (ALIASES, ANGLE, AWARENESS, CASE, CardError, DEVICE, NAME_RE, NATIVE,
                                 SHOT, WEIGHT, _free, _hex_color, _na_free, _number, _product, _tokens)
except ImportError:
    import core
    import reference_measure
    import reference_vision
    from reference_card import (ALIASES, ANGLE, AWARENESS, CASE, CardError, DEVICE, NAME_RE, NATIVE,
                                SHOT, WEIGHT, _free, _hex_color, _na_free, _number, _product, _tokens)

FORMAT = ('talking_head', 'ugc_story', 'voiceover_broll', 'screen_demo', 'text_story', 'skit_dialogue',
          'podcast_clip', 'news_style', 'slideshow', 'animation', 'mixed')
CAST_ROLE = ('presenter', 'victim', 'expert', 'friend', 'stranger', 'narrator_only')
VOICE = ('none', 'voice_over', 'on_camera', 'dialog')
PURPOSE = ('hook', 'problem', 'agitation', 'proof', 'solution', 'demo', 'social_proof', 'offer',
           'cta', 'transition')
MOVE = ('locked', 'handheld', 'dolly', 'pan', 'tilt', 'rack_focus', 'subtle_push', 'zoom_in',
        'zoom_out', 'whip', 'none')
TRANSITION = ('cut', 'jump_cut', 'fade', 'whip', 'none')

SCHEMA = 'persprotect.reference-card/v1'
TOP_KEYS = ('summary_ru', 'what_it_is', 'product', 'cast', 'audio', 'captions', 'shots', 'look', 'strategy')
MAX_VIDEO_BYTES = 500 * 1024 * 1024
FRAME_LIMIT = 28

# Aliases the model may return instead of the exact enum value.
VIDEO_ALIASES = {'talkinghead': 'talking_head', 'ugc': 'ugc_story', 'broll': 'voiceover_broll',
                 'b_roll': 'voiceover_broll', 'screen_recording': 'screen_demo', 'demo': 'screen_demo',
                 'text': 'text_story', 'skit': 'skit_dialogue', 'podcast': 'podcast_clip',
                 'news': 'news_style', 'slide': 'slideshow', 'mixed_media': 'mixed',
                 'voiceover': 'voice_over', 'voice_over_': 'voice_over', 'on_camera_': 'on_camera',
                 'jump': 'jump_cut', 'jumpcut': 'jump_cut', 'whip_pan': 'whip'}
PURPOSE_DEFAULT = 'transition'
MOVE_DEFAULT = 'none'

# Camera names of video_prompts.CAMERAS that each MOVE value maps to.
CAMERA_MAP = {'locked': 'locked', 'handheld': 'handheld', 'dolly': 'dolly', 'pan': 'pan', 'tilt': 'tilt',
              'rack_focus': 'rack_focus', 'subtle_push': 'subtle_push', 'zoom_in': 'dolly',
              'zoom_out': 'dolly', 'whip': 'handheld', 'none': 'locked'}

BLACK_RE = re.compile(r'\b(black (frame|screen)|fade to black|fades to black)\b', re.I)
SCREEN_RE = re.compile(r'\b(screen|monitor|interface|dashboard|end card|title card)\b', re.I)


def shot_kind(shot) -> str:
    """Interview-free classification of one shot: a black frame, a screen insert or live action."""
    shot = shot or {}
    subject = str(shot.get('subject') or '')
    action = str(shot.get('action') or '')
    if BLACK_RE.search(subject) or BLACK_RE.search(action):
        return 'black'
    if shot.get('shot_size') == 'screen' or SCREEN_RE.search(subject):
        return 'screen'
    return 'live'


# ------------------------------------------------------------------ enum / helpers

def _enum(value, allowed, warnings, field, default):
    text = NAME_RE.sub('_', str(value).strip().lower())
    if text in allowed:
        return text
    text = VIDEO_ALIASES.get(text, text)
    text = ALIASES.get(text, text)
    if text in allowed:
        return text
    warnings.append(f'{field}: unknown value {value!r} -> {default}')
    return default


def _strings(value, warnings, field, limit=6):
    if not isinstance(value, list):
        return []
    out = []
    for pos, item in enumerate(value):
        text = _na_free(item, warnings, f'{field}[{pos}]')
        if text:
            out.append(text)
        if len(out) >= limit:
            break
    return out


def _bool(value, default=False):
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.strip().lower() in ('true', 'false'):
        return value.strip().lower() == 'true'
    return default


def _ffprobe(path):
    try:
        import hf_cli
    except ImportError:  # pragma: no cover - package import path
        from factory import hf_cli
    from anim import ensure_ffmpeg
    ensure_ffmpeg()  # агент без ffmpeg на PATH иначе падает с WinError 2 (найдено 04.11.2026)
    return hf_cli.ffprobe(Path(path)) or {}


def _ffmpeg_bin():
    from anim import ensure_ffmpeg
    ensure_ffmpeg()
    return 'ffmpeg'


def _run_ffmpeg(args):
    result = subprocess.run(args, capture_output=True)
    if result.returncode:
        raise ValueError('ffmpeg failed: ' + result.stderr.decode('utf-8', 'replace')[:300])
    return result.stdout


def _cards_dir(state):
    return Path(state) / 'reference' / 'cards'


def _round(value):
    return round(float(value), 3)


# ------------------------------------------------------------------ probe

def probe(path):
    """Container facts for a video. Raises ValueError when there is no video stream or it is under 1 s."""
    path = Path(path)
    info = _ffprobe(path)
    video = info.get('video')
    duration = info.get('duration')
    if not video or not duration or float(duration) < 1.0:
        raise ValueError('not a decodable video of at least 1 second: ' + str(path))
    width, height = video.get('width'), video.get('height')
    if not width or not height:
        raise ValueError('video stream has no dimensions: ' + str(path))
    return {'duration': _round(duration), 'width': width, 'height': height, 'fps': video.get('fps'),
            'has_audio': bool(info.get('audio')), 'ratio': reference_measure.nearest_ratio(width, height)}


# ------------------------------------------------------------------ shots

def _segments(bounds, forced_by):
    """Boundaries -> contiguous rounded shots numbered from 1."""
    out = []
    for i in range(len(bounds) - 1):
        start, end = _round(bounds[i]), _round(bounds[i + 1])
        out.append({'n': i + 1, 'start': start, 'end': end, 'forced': bool(forced_by.get(i, False))})
    if out:
        out[0]['start'] = 0.0
    return out


def detect_shots(path, duration, *, threshold=0.3, min_len=0.5, max_len=8.0, max_shots=24, scene_fn=None):
    """Cuts -> contiguous shots. Long takes are split (forced); too many shots are merged, shot 1 kept whole."""
    duration = float(duration)
    if scene_fn is None:
        import vif_qa
        scene_fn = vif_qa.scene_changes
    try:
        cuts = sorted(float(c) for c in (scene_fn(path, threshold) or []) if isinstance(c, (int, float)))
    except Exception:
        cuts = []
    kept = []
    for cut in cuts:
        if cut < min_len or cut > duration - min_len:
            continue
        if kept and cut - kept[-1] < min_len:
            continue
        kept.append(cut)
    bounds = [0.0] + kept + [duration]
    shots = []
    for i in range(len(bounds) - 1):
        start, end = bounds[i], bounds[i + 1]
        length = end - start
        if length > max_len:
            parts = int(math.ceil(length / max_len))
            for k in range(parts):
                s = start + length * k / parts
                e = end if k == parts - 1 else start + length * (k + 1) / parts
                shots.append([s, e, True])
        else:
            shots.append([start, end, False])
    while len(shots) > max_shots and len(shots) > 1:
        # never touch shot 1; pick the shortest shot that still has a merge partner.
        options = []
        for idx in range(1, len(shots)):
            left, right = idx - 1, idx + 1
            partners = ([right] if right < len(shots) else []) + ([left] if left >= 1 else [])
            if partners:
                options.append((shots[idx][1] - shots[idx][0], idx, partners))
        if not options:
            break
        _, idx, partners = min(options, key=lambda row: (row[0], row[1]))
        near = min(partners, key=lambda j: (shots[j][1] - shots[j][0], j))
        a, b = sorted((idx, near))
        merged = [min(shots[a][0], shots[b][0]), max(shots[a][1], shots[b][1]), shots[a][2] or shots[b][2]]
        shots = shots[:a] + [merged] + shots[b + 1:]
    bounds = [0.0] + [s[1] for s in shots]
    forced = {i: shots[i][2] for i in range(len(shots))}
    return _segments(bounds, forced)


def pick_frames(shots):
    """One midpoint per shot plus hook frames; sorted, at most FRAME_LIMIT, hook kept first."""
    frames = []
    for shot in shots:
        length = shot['end'] - shot['start']
        hook = shot['start'] < 3.0
        frames.append({'n': shot['n'], 't': _round(shot['start'] + length / 2), 'hook': hook})
        if hook:
            frames.append({'n': shot['n'], 't': _round(shot['start'] + 0.05), 'hook': True})
            if length > 1.5:
                frames.append({'n': shot['n'], 't': _round(shot['start'] + 1.0), 'hook': True})
    frames.sort(key=lambda f: (f['t'], f['n']))
    if len(frames) <= FRAME_LIMIT:
        return frames
    keep = [f for f in frames if f['hook']]
    rest = [f for f in frames if not f['hook']]
    if len(keep) > FRAME_LIMIT:
        return sorted(keep[:FRAME_LIMIT], key=lambda f: (f['t'], f['n']))
    budget = FRAME_LIMIT - len(keep)
    total = len(rest)
    if budget >= total:
        chosen = rest
    elif budget <= 0:
        chosen = []
    else:
        # evenly drop the latest non-hook midpoints
        idxs = sorted({round(i * (total - 1) / budget) for i in range(budget)})
        chosen = [rest[i] for i in idxs if 0 <= i < total]
    out = sorted(keep + chosen, key=lambda f: (f['t'], f['n']))
    return out[:FRAME_LIMIT]


def extract_frames(path, frames, folder, *, max_side=720, runner=None):
    """One JPEG per frame, long side max_side, named f_<index>_<t>.jpg."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if runner is None:
        _ffmpeg_bin()
    run = runner or _run_ffmpeg
    out = []
    for i, frame in enumerate(frames, 1):
        dest = folder / ('f_%d_%g.jpg' % (i, frame['t']))
        args = ['ffmpeg', '-v', 'error', '-ss', str(frame['t']), '-i', str(path), '-frames:v', '1',
                '-vf', 'scale=%d:%d:force_original_aspect_ratio=decrease' % (max_side, max_side),
                '-q:v', '3', '-y', str(dest)]
        run(args)
        out.append(dest)
    return out


def screen_text(paths, ocr=None):
    """OCR every frame; any failure gives [] for that frame and never raises."""
    out = []
    for path in paths:
        try:
            if ocr is None:
                import textcheck
                reader = textcheck.ocr
            else:
                reader = ocr
            lines = reader(path)
        except Exception:
            lines = None
        if not lines:
            out.append([])
        else:
            out.append([str(line) for line in lines if str(line).strip()])
    return out


def contact_sheets(paths, folder, *, per_sheet=6, max_sheets=6, runner=None):
    """Up to max_sheets tiled JPEGs, per_sheet frames each, for the codex backend."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if runner is None:
        _ffmpeg_bin()
    run = runner or _run_ffmpeg
    paths = list(paths)
    groups = [paths[i:i + per_sheet] for i in range(0, len(paths), per_sheet)][:max_sheets]
    out = []
    for gi, group in enumerate(groups, 1):
        listfile = folder / ('sheet_%d.txt' % gi)
        listfile.write_text(''.join("file '%s'\n" % str(p).replace("'", "'\\''") for p in group),
                            encoding='utf-8')
        cols = 3 if len(group) > 2 else len(group)
        rows = int(math.ceil(len(group) / cols))
        dest = folder / ('sheet_%d.jpg' % gi)
        run(['ffmpeg', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(listfile),
             '-vf', 'scale=360:640:force_original_aspect_ratio=decrease,tile=%dx%d' % (cols, rows),
             '-frames:v', '1', '-y', str(dest)])
        out.append(dest)
    return out


# ------------------------------------------------------------------ speech

def _timed_items(speech):
    """Words with a start; falls back to ASR segments when only those carry timing."""
    words = speech.get('words')
    if isinstance(words, list) and words:
        return [{'s': float(w['s']), 'w': str(w.get('w', ''))} for w in words
                if isinstance(w, dict) and isinstance(w.get('s'), (int, float))]
    segs = speech.get('segments')
    if isinstance(segs, list) and segs:
        out = []
        for seg in segs:
            if isinstance(seg, dict) and isinstance(seg.get('start'), (int, float)):
                out.append({'s': float(seg['start']), 'w': str(seg.get('text', ''))})
        return out
    return []


def speech(path, *, transcript=None, asr=None, workdir):
    """Given transcript, local ASR, or an explicit empty result. Never raises."""
    if transcript is not None:
        return {'status': 'given', 'text': str(transcript), 'segments': [], 'words': [], 'source': 'given'}
    try:
        has_audio = bool((_ffprobe(path) or {}).get('audio'))
    except Exception:
        has_audio = False
    if not has_audio:
        return {'status': 'none', 'text': '', 'segments': [], 'words': [], 'source': 'asr'}
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    dest = workdir / 'asr.json'
    try:
        if asr is None:
            import vif_qa
            asr = vif_qa.run_asr
        data = asr(path, dest)
    except Exception:
        return {'status': 'failed', 'text': '', 'segments': [], 'words': [], 'source': 'asr'}
    if not isinstance(data, dict):
        return {'status': 'failed', 'text': '', 'segments': [], 'words': [], 'source': 'asr'}
    segments = data.get('segments') if isinstance(data.get('segments'), list) else []
    words = data.get('words') if isinstance(data.get('words'), list) else []
    text = data.get('text')
    if not isinstance(text, str) or not text.strip():
        text = ' '.join(str(w.get('w', '')) for w in words if isinstance(w, dict)).strip()
    return {'status': 'machine', 'text': text, 'segments': segments, 'words': words, 'source': 'asr'}


def assign_speech(shots, speech):
    """Words whose start falls in a shot; without timing all text goes to shot 1 marked (whole video)."""
    if not shots:
        return []
    ranged = _timed_items(speech)
    if not ranged:
        rows = [''] * len(shots)
        text = (speech.get('text') or '').strip()
        if text:
            rows[0] = text + ' (whole video)'
        return rows
    rows = []
    for shot in shots:
        words = [item['w'] for item in ranged if shot['start'] <= item['s'] < shot['end'] and item['w']]
        rows.append(' '.join(words))
    return rows


def audio_facts(path, speech, duration, *, loudness_fn=None):
    """Loudness and speech density. Unknown values are None, never guessed."""
    try:
        has_audio = bool((_ffprobe(path) or {}).get('audio'))
    except Exception:
        has_audio = None
    mean_db = max_db = None
    if has_audio:
        try:
            fn = loudness_fn or _default_loudness()
            level = fn(path) or {}
            mean_db = level.get('mean_db')
            max_db = level.get('max_db')
        except Exception:
            mean_db = max_db = None
    items = _timed_items(speech)
    first_word_at = items[0]['s'] if items else None
    words_per_second = round(len(items) / duration, 3) if items and duration else None
    segments = speech.get('segments') if isinstance(speech.get('segments'), list) else []
    if segments:
        covered = sum(max(0.0, float(seg.get('end', 0)) - float(seg.get('start', 0)))
                      for seg in segments if isinstance(seg, dict))
        speech_share = round(min(1.0, covered / duration), 3) if duration else None
    else:
        speech_share = None
    return {'has_audio': has_audio, 'mean_db': mean_db, 'max_db': max_db, 'first_word_at': first_word_at,
            'words_per_second': words_per_second, 'speech_share': speech_share}


def _default_loudness():
    import vif_qa
    return vif_qa.loudness


def shot_table(shots, frames, ocr_by_frame, speech_by_shot):
    """Plain text table handed to the vision model, in image order."""
    lines = []
    pairs = []
    for i, frame in enumerate(frames, 1):
        pairs.append('Image %d = shot %d at %.2f s' % (i, frame['n'], frame['t']))
    if pairs:
        lines.append('Images are in time order. ' + ', '.join(pairs) + '.')
    for row in shots:
        n = row['n']
        ocr = []
        for frame, texts in zip(frames, ocr_by_frame):
            if frame['n'] == n:
                ocr.extend(texts)
        screen = ' | '.join(ocr) or 'none'
        speech = speech_by_shot[n - 1] if n - 1 < len(speech_by_shot) else ''
        lines.append('Shot %d: %.2f-%.2f s. Screen words: %s | Speech: %s' % (
            n, row['start'], row['end'], screen, speech or 'none'))
    return '\n'.join(lines)


# ------------------------------------------------------------------ validation

def _empty_shot(measured):
    return {'n': measured['n'], 'start': measured['start'], 'end': measured['end'],
            'forced': bool(measured.get('forced')), 'purpose': PURPOSE_DEFAULT, 'shot_size': 'none',
            'angle': 'none', 'camera_move': MOVE_DEFAULT, 'subject': '', 'action': '', 'setting': '',
            'light': '', 'on_screen': '', 'effect': '', 'transition_in': 'none'}


def _shot(item, measured, warnings):
    field = lambda name: f'shots[{measured["n"]}].{name}'
    return {'n': measured['n'], 'start': measured['start'], 'end': measured['end'],
            'forced': bool(measured.get('forced')),
            'purpose': _enum(item.get('purpose'), PURPOSE, warnings, field('purpose'), PURPOSE_DEFAULT),
            'shot_size': _enum(item.get('shot_size'), SHOT, warnings, field('shot_size'), 'none'),
            'angle': _enum(item.get('angle'), ANGLE, warnings, field('angle'), 'none'),
            'camera_move': _enum(item.get('camera_move'), MOVE, warnings, field('camera_move'), MOVE_DEFAULT),
            'subject': _na_free(item.get('subject'), warnings, field('subject')),
            'action': _na_free(item.get('action'), warnings, field('action')),
            'setting': _na_free(item.get('setting'), warnings, field('setting')),
            'light': _na_free(item.get('light'), warnings, field('light')),
            'on_screen': _na_free(item.get('on_screen'), warnings, field('on_screen')),
            'effect': _na_free(item.get('effect'), warnings, field('effect')),
            'transition_in': _enum(item.get('transition_in'), TRANSITION, warnings, field('transition_in'), 'none')}


def validate_video_card(raw, shots):
    """Untrusted model answer -> strict video card, one entry per measured shot. Raises CardError."""
    if not isinstance(raw, dict) or not isinstance(raw.get('what_it_is'), dict) or not isinstance(raw.get('shots'), list):
        raise CardError('model answer must be an object with what_it_is and shots')
    what_raw = raw['what_it_is']
    fmt_raw = what_raw.get('format')
    if not (isinstance(fmt_raw, str) and fmt_raw.strip()):
        raise CardError('what_it_is.format is required')

    warnings = []
    known = set(TOP_KEYS)
    unknown = [key for key in raw if key not in known]
    if unknown:
        warnings.append('unknown keys dropped: ' + ', '.join(sorted(map(str, unknown))))

    measured = [s for s in (shots or []) if isinstance(s, dict) and isinstance(s.get('n'), int)]
    valid_ns = {s['n'] for s in measured}
    by_n = {}
    for pos, item in enumerate(raw['shots']):
        if not isinstance(item, dict):
            warnings.append(f'shots[{pos}] is not an object; dropped')
            continue
        value = _number(item.get('n'))
        if value is None or int(value) != value or int(value) not in valid_ns:
            warnings.append(f'shots[{pos}] unknown shot number {item.get("n")!r}; dropped')
            continue
        by_n.setdefault(int(value), item)
    if measured and len(by_n) * 2 < len(measured):
        raise CardError('fewer than half of the measured shots are present in the answer')

    out_shots = []
    for row in measured:
        item = by_n.get(row['n'])
        if item is None:
            warnings.append(f'shot {row["n"]} missing -> empty')
            out_shots.append(_empty_shot(row))
        else:
            out_shots.append(_shot(item, row, warnings))

    cast = []
    cast_raw = raw.get('cast')
    if isinstance(cast_raw, list):
        for pos, member in enumerate(cast_raw):
            if len(cast) >= 6:
                break
            if not isinstance(member, dict):
                warnings.append(f'cast[{pos}] is not an object; dropped')
                continue
            cast.append({'id': chr(ord('A') + len(cast)),
                         'who': _na_free(member.get('who'), warnings, f'cast[{pos}].who'),
                         'age_range': _na_free(member.get('age_range'), warnings, f'cast[{pos}].age_range'),
                         'wardrobe': _na_free(member.get('wardrobe'), warnings, f'cast[{pos}].wardrobe'),
                         'role': _enum(member.get('role'), CAST_ROLE, warnings, f'cast[{pos}].role', 'stranger')})

    audio_raw = raw.get('audio') if isinstance(raw.get('audio'), dict) else {}
    if not isinstance(raw.get('audio'), dict):
        warnings.append('missing block audio')
    captions_raw = raw.get('captions') if isinstance(raw.get('captions'), dict) else {}
    if not isinstance(raw.get('captions'), dict):
        warnings.append('missing block captions')
    look_raw = raw.get('look') if isinstance(raw.get('look'), dict) else {}
    if not isinstance(raw.get('look'), dict):
        warnings.append('missing block look')
    strategy_raw = raw.get('strategy') if isinstance(raw.get('strategy'), dict) else {}
    if not isinstance(raw.get('strategy'), dict):
        warnings.append('missing block strategy')

    card = {
        'summary_ru': _free(raw.get('summary_ru'), warnings, 'summary_ru', 400),
        'what_it_is': {'format': _enum(fmt_raw, FORMAT, warnings, 'what_it_is.format', 'mixed'),
                       'looks_like': _na_free(what_raw.get('looks_like'), warnings, 'what_it_is.looks_like'),
                       'native_feel': _enum(what_raw.get('native_feel'), NATIVE, warnings,
                                            'what_it_is.native_feel', 'designed_ad'),
                       'visual_formats': _tokens(what_raw.get('visual_formats'), warnings,
                                                 'what_it_is.visual_formats')},
        'product': _product(raw, warnings),
        'cast': cast,
        'audio': {'voice': _enum(audio_raw.get('voice'), VOICE, warnings, 'audio.voice', 'none'),
                  'voice_feel': _na_free(audio_raw.get('voice_feel'), warnings, 'audio.voice_feel'),
                  'music': _na_free(audio_raw.get('music'), warnings, 'audio.music'),
                  'sfx': _strings(audio_raw.get('sfx'), warnings, 'audio.sfx')},
        'captions': {'present': _bool(captions_raw.get('present')),
                     'font_look': _na_free(captions_raw.get('font_look'), warnings, 'captions.font_look'),
                     'weight': _enum(captions_raw.get('weight'), WEIGHT, warnings, 'captions.weight', 'regular'),
                     'case': _enum(captions_raw.get('case'), CASE, warnings, 'captions.case', 'mixed'),
                     'color': _hex_color(captions_raw.get('color')) or '',
                     'on_background': _na_free(captions_raw.get('on_background'), warnings, 'captions.on_background'),
                     'position': _na_free(captions_raw.get('position'), warnings, 'captions.position'),
                     'per_word_highlight': _bool(captions_raw.get('per_word_highlight'))},
        'shots': out_shots,
        'look': {'device_look': _enum(look_raw.get('device_look'), DEVICE, warnings, 'look.device_look', 'none'),
                 'grade': _na_free(look_raw.get('grade'), warnings, 'look.grade'),
                 'texture': _na_free(look_raw.get('texture'), warnings, 'look.texture')},
        'strategy': {'awareness': _enum(strategy_raw.get('awareness'), AWARENESS, warnings,
                                        'strategy.awareness', 'problem_aware'),
                     'pain': _na_free(strategy_raw.get('pain'), warnings, 'strategy.pain'),
                     'mechanic': _na_free(strategy_raw.get('mechanic'), warnings, 'strategy.mechanic'),
                     'why_it_stops': _na_free(strategy_raw.get('why_it_stops'), warnings, 'strategy.why_it_stops'),
                     'retention': _na_free(strategy_raw.get('retention'), warnings, 'strategy.retention')},
    }
    return card, warnings


# ------------------------------------------------------------------ analyze

def _sha256_file(path):
    digest = hashlib.sha256()
    total = 0
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            total += len(chunk)
            if total > MAX_VIDEO_BYTES:
                raise ValueError('video is larger than 500 MB: ' + str(path))
            digest.update(chunk)
    return digest.hexdigest()


def _preset(root, name):
    folder = (Path(root) / 'presets') if root is not None else (reference_vision.HERE / 'presets')
    path = folder / name
    if not path.exists():
        path = reference_vision.HERE / 'presets' / name
    return path


def _format_list_block(state):
    """The format list appended to a vision prompt only when the library is synced."""
    try:
        import reference_library
        table = reference_library.format_table(state)
    except Exception:  # noqa: BLE001 - an unsynced library simply adds nothing
        return ''
    return ('\n\nFORMAT LIST\n' + table) if table else ''


def analyze_video(file, *, state, source='', transcript=None, backend=None, model=None, force=False,
                  max_cost=None, http=None, runner=None, scene_fn=None, asr=None, ocr=None,
                  loudness_fn=None, frame_runner=None, root=None):
    """Split one video into shots, read it, ask vision for a card, validate and store it."""
    path = Path(file)
    if not path.is_file():
        raise ValueError('no such file: ' + str(path))
    digest = _sha256_file(path)
    card_id = digest[:16]
    stored = core.read_json(_cards_dir(state) / (card_id + '.json'))
    if stored and stored.get('sha256') == digest and stored.get('schema') == SCHEMA and not force:
        return stored

    measured_probe = probe(path)
    duration = measured_probe['duration']
    shots = detect_shots(path, duration, scene_fn=scene_fn)
    folder = Path(state) / 'reference' / 'frames' / card_id
    heard = speech(path, transcript=transcript, asr=asr, workdir=folder)
    facts = audio_facts(path, heard, duration, loudness_fn=loudness_fn)
    frames = pick_frames(shots)
    paths = extract_frames(path, frames, folder, runner=frame_runner)
    ocr_by_frame = screen_text(paths, ocr=ocr)
    try:
        first_palette = reference_measure.palette(paths[0]) if paths else []
        first_dhash = reference_measure.dhash(paths[0]) if paths else None
    except Exception:
        first_palette, first_dhash = [], None
    measured = dict(measured_probe, shots=shots, audio=facts,
                    first_frame_palette=first_palette, first_frame_dhash=first_dhash)
    speech_by_shot = assign_speech(shots, heard)
    table = shot_table(shots, frames, ocr_by_frame, speech_by_shot)
    frame_records = [{'n': frame['n'], 't': frame['t'], 'path': str(p), 'ocr': lines}
                     for frame, p, lines in zip(frames, paths, ocr_by_frame)]

    config = reference_vision.load_config(root)
    prompt_text = _preset(root, 'reference_video.md').read_text(encoding='utf-8')
    prompt_text += _format_list_block(state)
    if backend == 'codex':
        images = contact_sheets(paths, folder, runner=frame_runner)
        prompt_text += ('\n\nThe images are contact sheets: up to six frames each, left to right then top to bottom. '
                        'The table below lists every frame in time order as Image 1, Image 2, ...')
    else:
        images = paths
    prompt = prompt_text + '\n\n' + table
    limit = max_cost if max_cost is not None else (config.get('vision', {}).get('max_cost_per_run_usd') or 0) * 3

    def vision_call(spent=0.0):
        return reference_vision.run(prompt, images, backend=backend, model=model, state=state,
                                    config=config, http=http, runner=runner, kind='video', ref_id=card_id,
                                    spent_so_far=spent, max_cost=limit)

    result = vision_call()
    try:
        card, warnings = validate_video_card(result['json'], shots)
    except CardError:
        first_cost = result.get('cost') or 0.0
        if limit is not None and first_cost >= limit:
            raise
        result = vision_call(first_cost)
        card, warnings = validate_video_card(result['json'], shots)
        result['cost'] = first_cost + (result.get('cost') or 0.0)

    record = {'schema': SCHEMA, 'id': card_id, 'media': 'video', 'sha256': digest, 'file': str(path.resolve()),
              'source': source, 'measured': measured, 'frames': frame_records,
              'speech': {'status': heard['status'], 'text': heard['text'], 'source': heard['source']},
              'speech_by_shot': speech_by_shot, 'card': card, 'warnings': warnings,
              'vision': {'backend': result.get('backend'), 'model': result.get('model'),
                         'provider': result.get('provider'), 'cost': result.get('cost'),
                         'seconds': result.get('seconds'), 'tokens': result.get('tokens')},
              'raw_answer': result['json'], 'created_at': core.now_iso()}
    root_folder = Path(state) / 'reference'
    with core.state_lock(root_folder):
        core.write_json(_cards_dir(state) / (card_id + '.json'), record)
    return record
