"""Explainer videos for landing pages (Max 30.10.2026: «встрой этот способ в контент-завод»).

The method of the Google landing video, 0 credits: scenes drawn in code (presets/explainer/templates/<id>/template.html, every frame
a pure function of time), a free Microsoft neural voice with word timings (explainer_tts.py through uv; the script text is the only
thing sent outside), a timeline built from the voice durations, frame-by-frame capture in Chromium and ffmpeg (explainer_render.py).

A batch is one video in the template's formats. `new` freezes out-explainer/EXP-<date>-NN/explainer.json (template hash, script,
voice, pacing); `make` voices only changed lines, rebuilds the timeline, renders what changed and runs QA; a human verdict binds to
the MP4 hashes; `export` copies approved, QA-passed files under the landing's file names.
Text policy: a template declares its purpose. `landing` follows the landing rules (Max 29.10.2026: no bans on landing copy beyond
the approved site and quiz wording), so the dossier linter only annotates; `ad` turns its blocks into refusals before anything runs.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from anim_compile import Refusal, digest, file_hash
from core import EXIT_GUARDRAIL, EXIT_RESULTS, now_iso, read_json, write_json

HERE = Path(__file__).resolve().parent
TEMPLATES = HERE / 'presets' / 'explainer' / 'templates'
FONTS = [HERE / 'assets' / 'fonts' / name for name in ('Geist-Variable.woff2', 'GeistMono-Variable.woff2')]
OUT = HERE / 'out-explainer'
TTS_SCRIPT = HERE / 'explainer_tts.py'
TTS_PACKAGE = 'edge-tts==7.3.1'
VOICE_RE = re.compile(r'^[a-z]{2,3}-[A-Z]{2}-[A-Za-z]+Neural$')
CHECKS = ('technical', 'sync', 'audio', 'captions', 'text', 'poster')
EXPORT_NAMES = {'wide': ('explainer.mp4', 'explainer-poster.jpg'), 'square': ('explainer-sq.mp4', 'explainer-poster-sq.jpg')}
LOUDNESS = {'target_i': -16.0, 'tolerance': 1.5, 'max_tp': -1.0}
# How the lines are mixed; part of the timeline inputs, so a change here re-mixes and re-renders every batch.
MIX = {'rate': 48000, 'channels': 2, 'loudnorm': f"I={LOUDNESS['target_i']:g}:TP=-1.5:LRA=11", 'version': 1}
QA_VERSION = 2               # bump when a check changes: export then needs a fresh qa
AGENT_RE = re.compile(r'claude|codex|agent|assistant|hermes', re.I)
MAX_LINE, MAX_WORD = 300, 28  # a longer unbroken word could not wrap inside the caption band


# ── templates and the frozen batch ──────────────────────────────────────────────────────────────────────────────────────
def templates():
    return sorted(p.name for p in TEMPLATES.iterdir() if (p / 'template.json').is_file()) if TEMPLATES.is_dir() else []


def template(tid):
    if not isinstance(tid, str) or tid not in templates():
        raise Refusal('unknown_template', f'{tid}; templates: {", ".join(templates())}')
    return json.loads((TEMPLATES / tid / 'template.json').read_text(encoding='utf-8'))


def template_sha(tid):
    """Scenes, manifest, pictures and the shared fonts: any change makes old batches refuse to re-render."""
    files = {p.name: file_hash(p) for p in sorted((TEMPLATES / tid).iterdir()) if p.is_file()}
    return digest({'files': files, 'fonts': {p.name: file_hash(p) for p in FONTS}})


def inside(path):
    path = Path(path).resolve()
    if not path.is_relative_to(HERE):
        raise Refusal('write_scope', f'{path} is outside factory/')
    return path


def freeze(spec):
    return dict(spec, frozen=digest({k: v for k, v in spec.items() if k != 'frozen'}))


def load(batch):
    spec = read_json(Path(batch) / 'explainer.json')
    if not isinstance(spec, dict) or not str(spec.get('id', '')).startswith('EXP-'):
        raise Refusal('not_a_batch', f'{batch} has no explainer.json')
    if freeze(spec)['frozen'] != spec.get('frozen'):
        raise Refusal('batch_edited', f'{batch}/explainer.json was changed after `new`; make a new batch instead of editing it')
    return spec


def check_script(script, tpl):
    if not isinstance(script, list) or [x.get('scene') if isinstance(x, dict) else None for x in script] != tpl['scenes']:
        raise Refusal('script_scenes', 'one line per template scene, in order: ' + ', '.join(tpl['scenes']))
    lines = []
    for i, line in enumerate(script):
        if set(line) != {'scene', 'say', 'cap'}:
            raise Refusal('script_fields', f'line {i}: exactly scene, say (spoken) and cap (caption)')
        for key in ('say', 'cap'):
            value = line[key]
            if not isinstance(value, str) or not value.strip() or len(value) > MAX_LINE or '\n' in value:
                raise Refusal('script_text', f'line {i} {key}: one non-empty line up to {MAX_LINE} characters')
            if any(len(w) > MAX_WORD for w in value.split()):
                raise Refusal('script_text', f'line {i} {key}: a word longer than {MAX_WORD} characters cannot wrap in the caption')
        lines.append({'scene': line['scene'], 'say': line['say'].strip(), 'cap': line['cap'].strip()})
    return lines


def lint_text(script, tpl):
    """Dossier linter over spoken lines, captions and the template's drawn text (the rules of factory ads); also over the whole
    speech, all captions and all drawn text joined, because a viewer hears and sees them together («free» in one line, removal in the next)."""
    from lint import lint_item
    guards = read_json(HERE / 'presets' / 'guardrails.json')
    found = []
    places = [(f'script[{i}].{key}', line[key]) for i, line in enumerate(script) for key in ('say', 'cap')]
    places += [('visual_text', text) for text in tpl.get('visual_text', [])]
    places += [('script.say (joined)', ' '.join(line['say'] for line in script)), ('script.cap (joined)', ' '.join(line['cap'] for line in script)),
               ('visual_text (joined)', '. '.join(tpl.get('visual_text', [])))]
    for where, text in places:
        found += [{'where': where, 'level': x['level'], 'rule': x['rule'], 'text': text, 'fix': x['fix']}
                  for x in lint_item({'story': text}, {}, guards)]
    return found


def claim_id(out, date=None):
    date = date or now_iso()[:10].replace('-', '')
    out.mkdir(parents=True, exist_ok=True)
    for n in range(1, 1000):
        try:
            (out / f'EXP-{date}-{n:02d}').mkdir()
            return f'EXP-{date}-{n:02d}'
        except FileExistsError:
            continue
    raise Refusal('batch_id', f'no free id for {date}')


def new(tid, out=OUT, script_file=None, evidence=None, voice=None, rate=None, formats=None):
    tpl = template(tid)
    out = inside(out)
    if script_file:
        if not (evidence or '').strip():
            raise Refusal('evidence_required', 'a custom script needs --evidence: whose words approved this text')
        script = check_script(json.loads(Path(script_file).read_text(encoding='utf-8')), tpl)
        source = {'kind': 'file', 'file': str(Path(script_file).resolve()), 'sha256': file_hash(script_file), 'evidence': evidence.strip()}
    else:
        script = check_script(tpl['script'], tpl)
        source = {'kind': 'template', 'text_source': tpl['text_source']}
    voice = {'name': voice or tpl['voice']['name'], 'rate': tpl['voice']['rate'] if rate is None else f'{rate:+d}%', 'package': TTS_PACKAGE}
    if not VOICE_RE.fullmatch(voice['name']):
        raise Refusal('voice', f"{voice['name']}: a neural voice name like en-US-AndrewNeural")
    if rate is not None and not -30 <= rate <= 30:
        raise Refusal('rate', f'{rate}: percent from -30 to 30')
    formats = list(dict.fromkeys(formats or tpl['formats']))
    if set(formats) - set(tpl['formats']):
        raise Refusal('format', f'{tid} has formats: {", ".join(tpl["formats"])}')
    findings = lint_text(script, tpl)
    blocks = [f for f in findings if f['level'] == 'block']
    if tpl['purpose'] == 'ad' and blocks:
        raise Refusal('text_gate', '; '.join(f"{f['where']} {f['rule']}: {f['text']}" for f in blocks[:6]), EXIT_GUARDRAIL)
    bid = claim_id(out)
    spec = {'id': bid, 'created': now_iso(), 'credits': 0, 'template': tid, 'template_sha': template_sha(tid), 'purpose': tpl['purpose'],
            'formats': formats, 'sizes': {f: tpl['formats'][f] for f in formats}, 'fps': tpl['fps'], 'voice': voice,
            'pacing': tpl['pacing'], 'script': script, 'script_source': source,
            'text_policy': ('landing: dossier findings are notes (Max 29.10.2026, landing copy has no bans beyond approved wording)'
                            if tpl['purpose'] == 'landing' else 'ad: dossier blocks refuse'),
            'lint': findings}
    write_json(out / bid / 'explainer.json', freeze(spec))
    return out / bid


# ── voice ────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def run_tts(request, vdir, timeout=900):
    req = Path(vdir) / 'request.json'
    write_json(req, request)
    try:
        r = subprocess.run(['uv', 'run', '--no-project', '--with', TTS_PACKAGE, 'python', str(TTS_SCRIPT), str(req), str(vdir)],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)
    except FileNotFoundError as exc:
        raise Refusal('voice_tool', 'uv is not on PATH (it runs edge-tts outside the stdlib factory)', EXIT_RESULTS) from exc
    if r.returncode:
        raise Refusal('voice_failed', (r.stderr or r.stdout).strip()[-600:], EXIT_RESULTS)


def words_of(text):
    return re.findall(r'[a-z0-9]+', text.lower())


def line_key(spec, line):
    return digest({'say': line['say'], 'voice': spec['voice']})


def voice_ready(spec, batch):
    """Indexes of lines whose audio is missing, changed or voiced for other words/voice."""
    vdir = Path(batch) / 'voice'
    rec = (read_json(vdir / 'voice.json', {}) or {}).get('lines', {})
    stale = []
    for i, line in enumerate(spec['script']):
        r, mp3 = rec.get(str(i)), vdir / f'{i:02d}.mp3'
        if not (r and r['key'] == line_key(spec, line) and mp3.is_file() and (vdir / f'{i:02d}.json').is_file()
                and file_hash(mp3) == r['mp3_sha256']):
            stale.append(i)
    return stale, rec


def take_problem(spec, vdir, i):
    """None if line i's take says exactly the script words in order (the service's word timings), else why not."""
    mp3, words = vdir / f'{i:02d}.mp3', vdir / f'{i:02d}.json'
    if not mp3.is_file() or mp3.stat().st_size < 1000 or not words.is_file():
        return 'voice_failed', f'line {i}: no audio or no word timings'
    got = [w for item in json.loads(words.read_text(encoding='utf-8')) for w in words_of(item['w'])]
    want = words_of(spec['script'][i]['say'])
    if got != want:
        k = next((k for k, (a, b) in enumerate(zip(got, want)) if a != b), min(len(got), len(want)))
        return 'voice_mismatch', f'line {i}: from word {k + 1} the voice says {got[k:k + 4]}, the script {want[k:k + 4]}'
    return None


def voice(batch, runner=run_tts):
    """Voice the stale lines; every take that came back right is kept even when another line failed, so a retry asks only for the rest."""
    spec = load(batch)
    vdir = inside(Path(batch) / 'voice')
    vdir.mkdir(exist_ok=True)
    stale, rec = voice_ready(spec, batch)
    for i in stale:      # an old take must never pass for the new words
        (vdir / f'{i:02d}.mp3').unlink(missing_ok=True)
        (vdir / f'{i:02d}.json').unlink(missing_ok=True)
        rec.pop(str(i), None)
    failure = None
    if stale:
        try:
            runner({'voice': spec['voice']['name'], 'rate': spec['voice']['rate'],
                    'lines': [{'i': i, 'text': spec['script'][i]['say']} for i in stale]}, vdir)
        except Refusal as exc:
            failure = exc
    problems = []
    for i in stale:
        problem = take_problem(spec, vdir, i)
        if problem:
            problems.append(problem)
        else:
            rec[str(i)] = {'key': line_key(spec, spec['script'][i]), 'mp3_sha256': file_hash(vdir / f'{i:02d}.mp3')}
    rec = {k: v for k, v in rec.items() if int(k) < len(spec['script'])}
    write_json(vdir / 'voice.json', {'voice': spec['voice'], 'lines': rec})
    if failure:
        raise failure
    if problems:
        raise Refusal(problems[0][0], '; '.join(p[1] for p in problems), EXIT_RESULTS)
    return {'voiced': stale, 'cached': len(spec['script']) - len(stale)}


# ── timeline ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
def split2(text):
    """Split a caption chunk in two near the middle, preferring punctuation."""
    words, best = text.split(), None
    for k in range(1, len(words)):
        a, b = ' '.join(words[:k]), ' '.join(words[k:])
        score = max(len(a), len(b)) - (12 if words[k - 1][-1] in ',.?—' or words[k] == '—' else 0)
        if best is None or score < best[0]:
            best = (score, a, b)
    return [best[1], best[2]] if best else [text]


def chunks(text, cap_max):
    """Caption -> chunks of at most cap_max characters (by sentence, a long one halved at a comma or dash) with start shares."""
    sentences, cur = [], []
    for w in text.split():
        cur.append(w)
        if w[-1] in '.?!' and '.' not in w[:-1] and len(' '.join(cur)) > 20:   # «U.S.» does not end a sentence
            sentences.append(' '.join(cur))
            cur = []
    if cur:
        sentences.append(' '.join(cur))
    parts = []
    for s in sentences:
        stack = [s]
        while stack:
            p = stack.pop(0)
            halves = split2(p) if len(p) > cap_max else [p]
            if len(halves) == 1:
                parts.append(p)
            else:
                stack[:0] = halves
    total, out, acc = sum(len(p) for p in parts) or 1, [], 0
    for p in parts:
        out.append((p, acc / total))
        acc += len(p) + 1
    return out


def build_timeline(script, durations, pacing, fps):
    """Pure: spoken line i starts after the lead and previous lines with their gaps; captions share the line by length;
    a scene holds from its line until the next one starts; the last scene holds `tail` seconds."""
    if len(durations) != len(script) or any(not d > 0 for d in durations):
        raise Refusal('voice_duration', 'every line needs a positive audio duration', EXIT_RESULTS)
    t, items = pacing['lead'], []
    for i, (line, d) in enumerate(zip(script, durations)):
        caps = [{'text': c, 'start': round(t + share * d, 3)} for c, share in chunks(line['cap'], pacing['cap_max'])]
        items.append({'i': i, 'scene': line['scene'], 'start': round(t, 3), 'dur': round(d, 3), 'caps': caps})
        t += d + pacing['gap_after'].get(str(i), pacing['gap'])
    total = round(items[-1]['start'] + items[-1]['dur'] + pacing['tail'], 3)
    for k, it in enumerate(items):
        it['scene_start'] = 0.0 if k == 0 else round(it['start'] - pacing['scene_lead'], 3)
        it['scene_end'] = total if k == len(items) - 1 else round(items[k + 1]['start'] - pacing['scene_lead'], 3)
        for j, cap in enumerate(it['caps']):
            cap['end'] = it['caps'][j + 1]['start'] if j + 1 < len(it['caps']) else round(it['start'] + it['dur'] + pacing['cap_tail'], 3)
    return {'fps': fps, 'total': total, 'items': items}


def duration(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(path)],
                       capture_output=True, text=True, check=True, timeout=120)
    return float(r.stdout.strip())


def mix_voice(batch, tl, runner):
    """Each line at its start, summed, padded to the video length, loudness-normalised (-16 LUFS, the web norm) -> voice.wav."""
    vdir = Path(batch) / 'voice'
    args = ['ffmpeg', '-v', 'error', '-y']
    for it in tl['items']:
        args += ['-i', str(vdir / f"{it['i']:02d}.mp3")]
    parts = [f"[{k}:a]aresample={MIX['rate']},adelay={int(round(it['start'] * 1000))}|{int(round(it['start'] * 1000))}[a{k}]"
             for k, it in enumerate(tl['items'])]
    mix = ''.join(f'[a{k}]' for k in range(len(tl['items'])))
    flt = ';'.join(parts) + f";{mix}amix=inputs={len(tl['items'])}:normalize=0,apad,atrim=0:{tl['total']},loudnorm={MIX['loudnorm']}[out]"
    runner(args + ['-filter_complex', flt, '-map', '[out]', '-ac', str(MIX['channels']), '-ar', str(MIX['rate']), str(Path(batch) / 'voice.wav')])


def timeline_inputs(spec, rec):
    """Everything the timeline and the mix depend on: the takes, captions, scenes, pacing, fps and the mix itself."""
    return digest({'voice': rec, 'script': [[line['scene'], line['cap']] for line in spec['script']], 'pacing': spec['pacing'],
                   'fps': spec['fps'], 'mix': MIX})


def timeline(batch, probe=duration, runner=None):
    from explainer_render import run_ffmpeg
    spec = load(batch)
    stale, rec = voice_ready(spec, batch)
    if stale:
        raise Refusal('voice_stale', f'lines {stale} are not voiced for the current script; run explainer make')
    vdir = Path(batch) / 'voice'
    tl = build_timeline(spec['script'], [probe(vdir / f'{i:02d}.mp3') for i in range(len(spec['script']))], spec['pacing'], spec['fps'])
    tl['inputs'] = timeline_inputs(spec, rec)
    old, wav = read_json(Path(batch) / 'timeline.json'), inside(Path(batch) / 'voice.wav')
    if old and {k: v for k, v in old.items() if k != 'voice_wav_sha256'} == tl and wav.is_file() and file_hash(wav) == old.get('voice_wav_sha256'):
        return old          # same voice, same layout: keep the mix, so the renders stay current
    mix_voice(batch, tl, runner or run_ffmpeg)
    tl['voice_wav_sha256'] = file_hash(wav)
    write_json(inside(Path(batch) / 'timeline.json'), tl)
    return tl


def current_timeline(spec, batch):
    tl = read_json(Path(batch) / 'timeline.json')
    stale, rec = voice_ready(spec, batch)
    wav = Path(batch) / 'voice.wav'
    if (not tl or stale or tl.get('inputs') != timeline_inputs(spec, rec) or not wav.is_file()
            or file_hash(wav) != tl.get('voice_wav_sha256')):
        raise Refusal('timeline_stale', 'voice, captions, pacing or the mix changed; run explainer make')
    return tl


# ── render, preview ──────────────────────────────────────────────────────────────────────────────────────────────────────
def check_template(spec):
    if spec['template'] not in templates() or template_sha(spec['template']) != spec['template_sha']:
        raise Refusal('template_changed', f"template {spec['template']} or the fonts changed after {spec['id']} was made; make a new batch")


def render_key(spec, tl, fmt):
    from explainer_render import ENCODING, RENDER_VERSION
    return digest({'timeline': tl, 'template_sha': spec['template_sha'], 'format': fmt, 'size': spec['sizes'][fmt],
                   'encoding': ENCODING, 'version': RENDER_VERSION})


def rendered(spec, batch, tl, fmt):
    report = read_json(Path(batch) / 'render' / f'{fmt}.json')
    mp4, poster = Path(batch) / f'explainer-{fmt}.mp4', Path(batch) / f'poster-{fmt}.jpg'
    return bool(report and report.get('key') == render_key(spec, tl, fmt) and mp4.is_file() and poster.is_file()
                and file_hash(mp4) == report['mp4_sha256'] and file_hash(poster) == report['poster_sha256']), report


def render(batch, formats=None, force=False, **inject):
    from explainer_render import render_format
    spec = load(batch)
    check_template(spec)
    tl = current_timeline(spec, batch)
    done = {}
    for fmt in pick_formats(spec, formats):
        ok, report = rendered(spec, batch, tl, fmt)
        if ok and not force:
            done[fmt] = 'cached'
            continue
        for path in ('render', f'render/{fmt}-silent.mp4', f'render/poster-{fmt}.png', f'render/{fmt}.json', f'explainer-{fmt}.mp4', f'poster-{fmt}.jpg'):
            inside(Path(batch) / path)        # also through a junction or link inside the batch
        render_format(batch, TEMPLATES / spec['template'], spec['sizes'][fmt], tl, fmt, render_key(spec, tl, fmt), **inject)
        done[fmt] = 'rendered'
    return done


def pick_formats(spec, formats):
    formats = list(dict.fromkeys(formats or spec['formats']))
    if set(formats) - set(spec['formats']):
        raise Refusal('format', f"{spec['id']} has formats: {', '.join(spec['formats'])}")
    return formats


def preview(batch, fmt, times, states=None):
    from explainer_render import preview as frames
    spec = load(batch)
    check_template(spec)
    fmt = pick_formats(spec, [fmt])[0]
    inside(Path(batch) / 'preview')
    return frames(batch, TEMPLATES / spec['template'], spec['sizes'][fmt], current_timeline(spec, batch), fmt, times, states=states)


# ── QA, verdict, export ──────────────────────────────────────────────────────────────────────────────────────────────────
def ffprobe(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(path)],
                       capture_output=True, text=True, check=True, timeout=120)
    return json.loads(r.stdout)


def loudness(path):
    from anim_music import loudness_json
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(path), '-vn', '-af', f"loudnorm={MIX['loudnorm']}:print_format=json",
                        '-f', 'null', '-'], capture_output=True, timeout=300)
    return loudness_json(r)


def check(status, detail=''):
    return {'status': 'PASS' if status else 'FAIL', 'detail': detail}


def evaluate(spec, tl, fmt, info, report, loud, poster):
    """Six checks for one rendered format; pure, so tests feed it probe results directly."""
    size, fps = spec['sizes'][fmt], spec['fps']
    v = next((s for s in info.get('streams', []) if s.get('codec_type') == 'video'), {})
    a = next((s for s in info.get('streams', []) if s.get('codec_type') == 'audio'), {})
    tech = {'video': f"{v.get('codec_name')} {v.get('pix_fmt')} {v.get('color_range', '?')} range {v.get('width')}x{v.get('height')} {v.get('avg_frame_rate')}",
            'audio': f"{a.get('codec_name')} {a.get('sample_rate')} Hz {a.get('channels')} ch"}
    technical = (v.get('codec_name') == 'h264' and v.get('pix_fmt') == 'yuv420p' and v.get('color_range') == 'tv'   # full range plays pale on some phones
                 and (v.get('width'), v.get('height')) == (size['width'], size['height'])
                 and v.get('avg_frame_rate') == f'{fps}/1' and a.get('codec_name') == 'aac' and str(a.get('sample_rate')) == '48000' and a.get('channels') == 2)
    vd, ad = float(v.get('duration') or 0), float(a.get('duration') or 0)
    sync = abs(vd - tl['total']) <= 2 / fps and abs(ad - tl['total']) <= .15
    li, tp = float(loud['input_i']), float(loud['input_tp'])   # loudnorm prints numbers as strings
    audio = abs(li - LOUDNESS['target_i']) <= LOUDNESS['tolerance'] and tp <= LOUDNESS['max_tp']
    caps = report.get('captions') or []
    want = sum(len(it['caps']) for it in tl['items'])
    bad = [c for c in caps if not c['ok']]
    blocks = [f for f in spec['lint'] if f['level'] == 'block']
    notes = [f"{f['where']} {f['rule']}" for f in spec['lint']]
    if spec['purpose'] == 'landing':
        text = check(True, ('landing rules; for a Meta ad the dossier linter would flag: ' + '; '.join(notes)) if notes else 'no dossier findings')
    else:
        text = check(not blocks, '; '.join(notes) or 'no dossier findings')
    return {'technical': check(technical, tech),
            'sync': check(sync, f'video {vd:.3f} s, audio {ad:.3f} s, timeline {tl["total"]:.3f} s'),
            'audio': check(audio, f"{li:g} LUFS, true peak {tp:g} dB (target {LOUDNESS['target_i']:g}±{LOUDNESS['tolerance']:g}, peak ≤ {LOUDNESS['max_tp']:g})"),
            'captions': check(len(caps) == want and not bad, f'{len(caps) - len(bad)}/{want} chunks exact and visible'
                              + (f"; first bad at {bad[0]['t']} s: {bad[0]['got']!r}" if bad else '')),
            'text': text,
            'poster': check(poster.get('ok') and poster.get('size') == [size['width'], size['height']], poster)}


def poster_info(path):
    """A real JPEG that ffmpeg decodes to the end without a single error, and its size."""
    if not Path(path).is_file() or Path(path).read_bytes()[:3] != b'\xff\xd8\xff':
        return {'ok': False, 'size': None, 'why': 'not a JPEG file'}
    info = ffprobe(path)
    s = next((x for x in info.get('streams', []) if x.get('codec_type') == 'video'), {})
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-f', 'null', '-'], capture_output=True, text=True, timeout=60)
    ok = s.get('codec_name') == 'mjpeg' and r.returncode == 0 and not r.stderr.strip()
    return {'ok': ok, 'size': [s.get('width'), s.get('height')], 'why': r.stderr.strip()[:200] or None}


def qa(batch, probe=ffprobe, loud=loudness, poster=None):
    poster = poster or poster_info
    spec = load(batch)
    inside(Path(batch) / 'qa.json')
    check_template(spec)
    tl = current_timeline(spec, batch)
    formats, files = {}, {}
    for fmt in spec['formats']:
        ok, report = rendered(spec, batch, tl, fmt)
        if not ok:
            formats[fmt] = {name: check(False, 'not rendered for the current timeline and template; run explainer make') for name in CHECKS}
            continue
        mp4 = Path(batch) / f'explainer-{fmt}.mp4'
        formats[fmt] = evaluate(spec, tl, fmt, probe(mp4), report, loud(mp4), poster(Path(batch) / f'poster-{fmt}.jpg'))
        files[fmt] = {'mp4_sha256': report['mp4_sha256'], 'poster_sha256': report['poster_sha256']}
    status = 'PASS' if all(c['status'] == 'PASS' for f in formats.values() for c in f.values()) else 'FAIL'
    result = {'status': status, 'at': now_iso(), 'version': QA_VERSION, 'timeline': tl['inputs'], 'formats': formats, 'files': files}
    write_json(Path(batch) / 'qa.json', result)
    return result


def make(batch, formats=None, force=False, tts=run_tts, probe=duration, runner=None, states=None, encoder=None, ff=ffprobe, loud=loudness,
         poster=None):
    spec = load(batch)
    inside(batch)
    check_template(spec)
    spoken = voice(batch, runner=tts)
    tl = timeline(batch, probe=probe, runner=runner)
    inject = {k: v for k, v in (('states', states), ('runner', runner), ('encoder', encoder)) if v}
    made = render(batch, formats, force, **inject)
    result = qa(batch, probe=ff, loud=loud, poster=poster)
    return {'id': spec['id'], 'voice': spoken, 'total_s': tl['total'], 'render': made, 'qa': result['status'],
            'failed': {f: [n for n, c in r.items() if c['status'] != 'PASS'] for f, r in result['formats'].items()
                       if any(c['status'] != 'PASS' for c in r.values())}}


def current_files(spec, batch):
    return {fmt: {'mp4_sha256': file_hash(Path(batch) / f'explainer-{fmt}.mp4'), 'poster_sha256': file_hash(Path(batch) / f'poster-{fmt}.jpg')}
            for fmt in spec['formats'] if (Path(batch) / f'explainer-{fmt}.mp4').is_file() and (Path(batch) / f'poster-{fmt}.jpg').is_file()}


def verdict(batch, v, reviewer, evidence):
    spec = load(batch)
    inside(batch)
    if AGENT_RE.search(reviewer or '') or not (reviewer or '').strip():
        raise Refusal('reviewer', 'a verdict is a human decision (max, cp); agents never approve')
    if not (evidence or '').strip():
        raise Refusal('evidence_required', "--evidence: the reviewer's actual words")
    files = current_files(spec, batch)
    if set(files) != set(spec['formats']):
        raise Refusal('not_rendered', 'render every format first: explainer make')
    path = inside(Path(batch) / 'verdict.json')
    record = {'v': v, 'reviewer': reviewer.strip(), 'evidence': evidence.strip(), 'at': now_iso(), 'files': files}
    data = read_json(path, {}) or {}
    write_json(path, {'current': record, 'history': (data.get('history') or []) + [record]})
    return record


def export(batch):
    """The whole chain must hold for the files on disk now: template, voice → timeline → render → QA of this version → human approve."""
    spec = load(batch)
    check_template(spec)
    tl = current_timeline(spec, batch)
    result, vd = read_json(Path(batch) / 'qa.json'), (read_json(Path(batch) / 'verdict.json', {}) or {}).get('current')
    files = current_files(spec, batch)
    if (not all(rendered(spec, batch, tl, fmt)[0] for fmt in spec['formats']) or not result or result['status'] != 'PASS'
            or result.get('version') != QA_VERSION or result.get('timeline') != tl['inputs'] or result['files'] != files):
        raise Refusal('qa_required', 'QA of this factory version must PASS for the current files: explainer make / explainer qa', EXIT_RESULTS)
    if not vd or vd['v'] != 'approve' or vd['files'] != files:
        raise Refusal('approval_required', "export takes only files a human approved (explainer verdict … --v approve); a re-render voids it", EXIT_RESULTS)
    dest = inside(Path(batch) / 'export')
    dest.mkdir(exist_ok=True)
    out = {}
    for fmt in spec['formats']:
        mp4, jpg = EXPORT_NAMES[fmt]
        shutil.copyfile(Path(batch) / f'explainer-{fmt}.mp4', inside(dest / mp4))
        shutil.copyfile(Path(batch) / f'poster-{fmt}.jpg', inside(dest / jpg))
        out[fmt] = {'video': mp4, 'poster': jpg, **files[fmt]}
    write_json(inside(dest / 'manifest.json'), {'id': spec['id'], 'at': now_iso(), 'files': out, 'verdict': vd, 'qa': result['at'],
                                        'note': 'landing names: put these into the landing assets/ folder'})
    return dest


def status(batch):
    spec = load(batch)
    stale, _ = voice_ready(spec, batch)
    try:
        tl = current_timeline(spec, batch)
    except Refusal:
        tl = None
    try:
        check_template(spec)
        template_state = 'same'
    except Refusal:
        template_state = 'changed: make a new batch'
    result = read_json(Path(batch) / 'qa.json')
    vd = (read_json(Path(batch) / 'verdict.json', {}) or {}).get('current')
    files = current_files(spec, batch)
    return {'id': spec['id'], 'template': spec['template'], 'template_state': template_state, 'purpose': spec['purpose'],
            'voice': f"{len(spec['script']) - len(stale)}/{len(spec['script'])} lines voiced", 'total_s': tl and tl['total'],
            'render': {f: ('current' if tl and rendered(spec, batch, tl, f)[0] else 'missing or stale') for f in spec['formats']},
            'qa': (result['status'] + ('' if result['files'] == files else ' (stale: files changed)')) if result else 'not run',
            'verdict': (vd['v'] + ' by ' + vd['reviewer'] + ('' if vd['files'] == files else ' (stale: files changed)')) if vd else 'none',
            'export': (Path(batch) / 'export' / 'manifest.json').is_file()}


def capabilities():
    tpls = []
    for tid in templates():
        tpl = template(tid)
        tpls.append({'id': tid, 'title': tpl['title'], 'purpose': tpl['purpose'], 'made_for': tpl['made_for'], 'scenes': tpl['scenes'],
                     'formats': tpl['formats'], 'voice': tpl['voice'], 'fps': tpl['fps']})
    return {'credits': 0, 'templates': tpls, 'checks': list(CHECKS), 'export_names': EXPORT_NAMES,
            'voice': {'engine': 'edge-tts (Microsoft neural voices)', 'package': TTS_PACKAGE, 'runs_through': 'uv',
                      'outside_call': 'the spoken script text goes to the Microsoft speech service'},
            'steps': ['new --template <id>', 'make --batch <dir>', 'preview --batch <dir> --at <s> …', 'qa --batch <dir>',
                      'verdict --batch <dir> --v approve --reviewer max --evidence "…"', 'export --batch <dir>']}


# ── CLI ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def register(sp, common=None):
    p = sp.add_parser('explainer', help='voiced explainer videos for landing pages: scenes drawn in code, free voice, local render (0 credits)')
    sub = p.add_subparsers(dest='explainer_action', required=True)
    a = sub.add_parser('capabilities', help='templates, formats, voice and checks')
    a.add_argument('--json', action='store_true', help='print structured JSON')
    a = sub.add_parser('new', help='freeze a new explainer batch from a template (text, voice, pacing, template hash)')
    a.add_argument('--template', required=True, choices=templates(), help='scene template ID')
    a.add_argument('--script', help='custom lines JSON [{scene, say, cap}] keeping the template scenes in order; needs --evidence')
    a.add_argument('--evidence', help="whose words approved the custom script (stored in the batch)")
    a.add_argument('--voice', help='Microsoft neural voice name, e.g. en-US-AndrewNeural (default: the template voice)')
    a.add_argument('--rate', type=int, help='speech rate in percent, -30..30, e.g. -6 (default: the template rate)')
    a.add_argument('--formats', nargs='+', choices=['wide', 'square'], help='subset of the template formats')
    a.add_argument('--out', default=str(OUT), help='output root inside factory/')
    for name, text in (('make', 'voice changed lines, timeline, render changed formats, QA'), ('qa', 'six checks per format, writes qa.json'),
                       ('status', 'what is done and what is stale'), ('export', 'copy approved, QA-passed files under the landing names into <batch>/export'),
                       ('preview', 'PNG frames at given seconds, no video'), ('verdict', 'human verdict bound to the current MP4 and poster hashes')):
        a = sub.add_parser(name, help=text)
        a.add_argument('--batch', required=True, help='explainer batch directory (out-explainer/EXP-…)')
        if name == 'make':
            a.add_argument('--formats', nargs='+', choices=['wide', 'square'], help='render only these formats')
            a.add_argument('--force', action='store_true', help='render again even when nothing changed')
        if name == 'preview':
            a.add_argument('--at', nargs='+', type=float, required=True, help='seconds from the start')
            a.add_argument('--format', default='wide', choices=['wide', 'square'], help='frame format')
        if name == 'verdict':
            a.add_argument('--v', required=True, choices=['approve', 'reject', 'rework'], help='human verdict')
            a.add_argument('--reviewer', required=True, help='human reviewer (max, cp)')
            a.add_argument('--evidence', required=True, help="the reviewer's actual words")
    p.set_defaults(fn=cmd)


def show(data):
    print(json.dumps(data, ensure_ascii=False, indent=1))


def cmd(a):
    try:
        act = a.explainer_action
        if act in ('make', 'qa', 'preview'):
            from anim import ensure_ffmpeg
            ensure_ffmpeg()
        if act not in ('make', 'qa', 'preview', 'verdict', 'export'):
            return run(a, act)
        from core import state_lock
        load(a.batch)
        inside(a.batch)
        with state_lock(Path(a.batch), timeout_s=2):     # one writer per batch: a second `make` fails fast instead of interleaving
            return run(a, act)
    except Refusal as exc:
        print(str(exc), file=sys.stderr)
        return exc.code
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        print(f'{type(exc).__name__}: {exc}', file=sys.stderr)
        return EXIT_RESULTS


def run(a, act):
    if act == 'capabilities':
        caps = capabilities()
        if a.json:
            show(caps)
        else:
            for t in caps['templates']:
                print(f"{t['id']} ({t['purpose']}): {t['title']} · {', '.join(t['formats'])} · voice {t['voice']['name']} {t['voice']['rate']}")
            print('steps: ' + ' → '.join(caps['steps']))
        return 0
    if act == 'new':
        print(new(a.template, a.out, a.script, a.evidence, a.voice, a.rate, a.formats))
        return 0
    if act == 'status':
        show(status(Path(a.batch)))
        return 0
    if act == 'make':
        result = make(Path(a.batch), a.formats, a.force)
        show(result)
        return 0 if result['qa'] == 'PASS' else EXIT_RESULTS
    if act == 'qa':
        result = qa(Path(a.batch))
        show(result)
        return 0 if result['status'] == 'PASS' else EXIT_RESULTS
    if act == 'preview':
        for f in preview(Path(a.batch), a.format, a.at):
            print('MEDIA:' + f)
        return 0
    if act == 'verdict':
        show(verdict(Path(a.batch), a.v, a.reviewer, a.evidence))
        return 0
    print(export(Path(a.batch)))
    return 0
