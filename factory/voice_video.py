"""Voice video (wave 50): a real-looking person or object video on Seedance 2.5 with a voice Max approved first.

Recipes, as made by hand for the course demo on 21.10.2026:
  presenter — UGC talking head (lesson 2): character still + approved voice -> lip-synced selfie video;
  emotion   — emotional hook (lesson 6): first frame at the emotion peak + approved voice;
  asmr      — satisfying hook (lesson 4): first frame of the object, model-generated cutting sound, no voice.

The voice itself is made outside the factory (ElevenLabs Voice Library / Voice Design, room tone added in post) and enters only through
`voice add` with Max's words; a plan refuses any audio that is not registered, approved and byte-identical. Planning is free; money is
spent only by the usual `vif.py cost` -> `submit --confirm-credits N` path of the lesson adapter (fresh quote, request review, ledger).
"""
from copy import deepcopy
import math
from pathlib import Path
import subprocess

from core import HERE, read_json, write_json, now_iso
from lesson_models import sha

MODEL = 'seedance_2_5'
MAX_SPEECH_S = 30          # Seedance 2.5 accepts 4..30 s (models_explore 21.10.2026)
MIN_S = 4
REGISTRY = 'voices.json'

RECIPES = {
    'presenter': dict(
        lesson='L2', voice=True,
        prompt=("Selfie-style UGC video, vertical 9:16, shot FROM the front camera of the phone itself: the viewer sees exactly what the "
                "phone's front camera sees. The person from the first frame talks straight into the lens, eye contact with the camera. "
                "NO phone, smartphone or device is visible anywhere in the frame; the recording arm is outside the frame. "
                "They speak the exact words of @Audio1 with perfect natural lip-sync, in that exact voice and timing. "
                "Natural expression and small gestures that follow the words: {note} "
                "Subtle natural handheld shake and slight framing drift, natural window light, real skin texture, no beauty filter. "
                "Everything stays as in the first frame (the person, the room, the clothes), one continuous shot, no cuts, no text, no captions, no music, "
                "only the voice and quiet room tone.")),
    'emotion': dict(
        lesson='L6', voice=True,
        prompt=("Real selfie video shot FROM the phone's front camera held at arm's length, vertical 9:16; the viewer sees exactly what "
                "the front camera sees. The person from the first frame is already at the peak of the emotion in the very first second "
                "and speaks the exact words of @Audio1 with perfect natural lip-sync, in that exact voice and timing. {note} "
                "NO phone or device visible anywhere in the frame. Natural small handheld shake; everything stays as in the "
                "first frame, natural window light, real skin. One continuous shot, no cuts, no text, no captions, no music, "
                "only the voice and the quiet room.")),
    'asmr': dict(
        lesson='L4', voice=False,
        prompt=("Oddly satisfying ASMR macro video, vertical 9:16, locked-off camera, the exact first frame continued. {note} "
                "Any printed text on the object stays perfectly intact, sharp and readable the whole time, never cut, never changes. "
                "Real material texture, real light, slow smooth motion. Sound: crisp close-up ASMR sounds of the action itself, "
                "no music, no voice.")),
}
DEFAULT_NOTE = {
    'presenter': "a short sigh at the start, small head nods, a brief open-hand gesture, a calmer matter-of-fact look at the end.",
    'emotion': "Strong, genuine emotion first, then a sigh, the shoulders drop and the last line is said calmly into the lens.",
    'asmr': ("From the very first frame a real human hand holds the knife and the blade is already moving: it slowly slices thin "
             "pieces off the object, one after another, each piece falls softly onto the board."),
}


def _registry_path(state):
    return Path(state) / REGISTRY


def registry(state):
    p = _registry_path(state)
    return read_json(p) if p.exists() else {'voices': {}}


def probe_seconds(path, prober=None):
    """Exact audio length; ffprobe must be on PATH (see docs/development.md)."""
    if prober:
        return prober(path)
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(path)],
                         capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


def voice_add(state, file, name, transcript, reviewer, evidence, source='elevenlabs', prober=None):
    """Register one approved voice take. Only Max's words approve; the bytes are pinned by SHA-256."""
    path = Path(file)
    if not path.is_file():
        raise ValueError('voice file not found')
    if reviewer != 'max' or not isinstance(evidence, str) or not evidence.strip():
        raise ValueError("a voice is approved only by Max's own words (--reviewer max --evidence)")
    if not isinstance(transcript, str) or not transcript.strip():
        raise ValueError('the exact spoken text is required (--transcript)')
    if not name or not name.strip():
        raise ValueError('voice name required')
    seconds = probe_seconds(path, prober)
    if not math.isfinite(seconds) or not 0 < seconds <= MAX_SPEECH_S:
        raise ValueError(f'voice take must be 0..{MAX_SPEECH_S} s for {MODEL}; split, never clamp')
    reg = registry(state)
    reg['voices'][name] = dict(name=name, path=str(path.resolve()), sha256=sha(path), seconds=round(seconds, 3), transcript=transcript.strip(),
                               source=source, approval=dict(reviewer='max', evidence=evidence.strip(), at=now_iso()))
    write_json(_registry_path(state), reg)
    return reg['voices'][name]


def approved_voice(state, name):
    v = registry(state)['voices'].get(name)
    if not v:
        raise ValueError(f'voice {name!r} is not registered; Max approves it first: vif.py voice-video voice add …')
    p = Path(v['path'])
    if not p.is_file() or sha(p) != v['sha256']:
        raise ValueError(f'voice {name!r} changed on disk after approval; register the new take again')
    return v


def _plain(transcript):
    """Spoken words without ElevenLabs audio tags such as [sighs]."""
    import re
    return ' '.join(re.sub(r'\[[^\]]*\]', ' ', transcript).split())


def _speech_copy(transcript):
    """Spoken copy for the dossier lint: the closing sentence with 'free' is the CTA, the rest is the story (free stays in the CTA)."""
    import re
    text = _plain(transcript)
    parts = re.split(r'(?<=[.!?])\s+', text)
    if len(parts) > 1 and re.search(r'\bfree\b', parts[-1], re.I):
        return dict(story=' '.join(parts[:-1]), cta=parts[-1])
    return dict(story=text)


def build_spec(state, recipe, image, voice=None, note=None, duration=None, resolution='720p', hook=None):
    if recipe not in RECIPES:
        raise ValueError(f'recipe must be one of {sorted(RECIPES)}')
    r = RECIPES[recipe]
    img = Path(image)
    if not img.is_file():
        raise ValueError('first frame image not found')
    note = (note or DEFAULT_NOTE[recipe]).strip()
    media = {'start_image': [str(img.resolve())]}
    if r['voice']:
        if not voice:
            raise ValueError(f'recipe {recipe} speaks: pass --voice NAME of an approved take')
        v = approved_voice(state, voice)
        seconds = math.ceil(v['seconds'])
        if duration is not None and duration != seconds:
            raise ValueError('duration follows the approved voice take exactly; never clamp or stretch speech')
        duration = max(MIN_S, seconds)
        media['audio_references'] = [v['path']]
        from lesson_models import digest
        spoken = _speech_copy(v['transcript'])
        text = dict(copy_approval=dict(copy=spoken, sha256=digest(spoken), reviewer='max', evidence=v['approval']['evidence']),
                    voice_reference_approval=dict(voice=v['name'], sha256=v['sha256'], approval=deepcopy(v['approval'])))
    else:
        if voice:
            raise ValueError('asmr has no voice; the model makes the action sound')
        duration = duration or 6
        if not hook:
            raise ValueError('asmr: pass --hook with the exact bank hook printed on the object in the first frame')
        text = dict(copy=dict(hook=hook))
    if not MIN_S <= duration <= MAX_SPEECH_S:
        raise ValueError(f'duration must be {MIN_S}..{MAX_SPEECH_S} s')
    prompt = r['prompt'].format(note=note)
    params = dict(mode='omni_reference', duration=int(duration), resolution=resolution, aspect_ratio='9:16', generate_audio=True)
    return dict(model=MODEL, recipe='voice_video_' + recipe, prompt=prompt, params=params, media=media, ratio='9:16', **text)


def plan(state, out, recipe, image, voice=None, note=None, duration=None, request_review=None, hook=None):
    from lesson_models import plan as lesson_plan
    spec = build_spec(state, recipe, image, voice, note, duration, hook=hook)
    if request_review:
        spec['request_review'] = read_json(Path(request_review))
    return lesson_plan(spec, out, state)


def contact_sheet(video, dest=None, frames=8):
    """Frames across the whole clip for a human look before anything is shown to anyone."""
    video = Path(video)
    dest = Path(dest) if dest else video.with_suffix('.sheet.jpg')
    seconds = probe_seconds(video)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-vf', f'fps={frames}/{seconds},scale=220:-1,tile={frames}x1',
                    '-frames:v', '1', str(dest)], check=True)
    return dict(video=str(video), sheet=str(dest), seconds=round(seconds, 3))


def cmd(a):
    import json
    import sys
    try:
        state = Path(a.state)
        if a.vv_cmd == 'voice':
            result = voice_add(state, a.file, a.name, a.transcript, a.reviewer, a.evidence, a.source) if a.voice_cmd == 'add' else registry(state)
        elif a.vv_cmd == 'recipes':
            result = {k: dict(lesson=v['lesson'], voice=v['voice'], model=MODEL, default_note=DEFAULT_NOTE[k]) for k, v in RECIPES.items()}
        elif a.vv_cmd == 'plan':
            result = plan(state, Path(a.out), a.recipe, a.image, a.voice, a.note, a.duration, a.request_review, a.hook)
        else:
            result = contact_sheet(a.video, a.dest)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as exc:
        print(str(exc), file=sys.stderr)
        return 3


def register(sp, common):
    p = sp.add_parser('voice-video', help='Seedance 2.5 video with a Max-approved voice (presenter, emotion, asmr)')
    vs = p.add_subparsers(dest='vv_cmd', required=True)
    v = vs.add_parser('voice', help='approved voice takes')
    vv = v.add_subparsers(dest='voice_cmd', required=True)
    add = vv.add_parser('add', help='register a voice take Max approved'); common(add)
    add.add_argument('--file', required=True, help='audio file of the take (mp3/wav)')
    add.add_argument('--name', required=True, help='take name, e.g. "Old Man short"')
    add.add_argument('--transcript', required=True, help='exact spoken text of the take')
    add.add_argument('--reviewer', required=True, choices=['max'], help='only Max approves a voice')
    add.add_argument('--evidence', required=True, help="Max's words approving this voice")
    add.add_argument('--source', default='elevenlabs', help='where the take was made')
    add.set_defaults(fn=cmd)
    ls = vv.add_parser('list', help='registered voices'); common(ls); ls.set_defaults(fn=cmd)
    rc = vs.add_parser('recipes', help='presenter / emotion / asmr'); common(rc); rc.set_defaults(fn=cmd)
    pl = vs.add_parser('plan', help='free plan of one video; spend only via vif.py cost/submit'); common(pl)
    pl.add_argument('--recipe', required=True, choices=sorted(RECIPES), help='presenter, emotion or asmr')
    pl.add_argument('--image', required=True, help='first frame (local PNG/JPG)')
    pl.add_argument('--voice', help='registered voice take name (presenter/emotion)')
    pl.add_argument('--note', help='English acting/action note for this video')
    pl.add_argument('--hook', help='asmr: exact bank hook printed on the object in the first frame')
    pl.add_argument('--duration', type=int, help='seconds; for voiced recipes it must equal the take length')
    pl.add_argument('--request-review', help="Max's exact review of request-preview.json (reviewed_by/evidence)")
    pl.set_defaults(fn=cmd)
    sh = vs.add_parser('sheet', help='contact sheet of a finished video'); common(sh)
    sh.add_argument('--video', required=True, help='finished MP4')
    sh.add_argument('--dest', help='output JPG (default next to the video)')
    sh.set_defaults(fn=cmd)
    return p
