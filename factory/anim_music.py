"""Offline music provenance, measurements and production export rights gate."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

from anim_compile import HERE, Refusal, file_hash, read
from core import now_iso, state_lock, write_json

ROOT = HERE / 'assets' / 'music'
REGISTRY = ROOT / 'registry.json'
PATH_KEYS = ('file', 'license_file')
STATUSES = ('prototype_only', 'pending_rights', 'approved', 'expired', 'blocked')


def run(args):
    return subprocess.run(args, check=True, capture_output=True, timeout=180)


def load(registry=REGISTRY):
    data = read(registry)
    if data.get('version') != 1 or not isinstance(data.get('tracks'), list):
        raise Refusal('music_registry')
    tracks = data['tracks']
    if len({t['track_id'] for t in tracks}) != len(tracks):
        raise Refusal('duplicate_track')
    root = Path(registry).parent
    for t in tracks:   # registry stores paths relative to its own folder, so the factory can move machines
        for key in PATH_KEYS:
            if t.get(key) and not Path(t[key]).is_absolute():
                t[key] = str((root / t[key]).resolve())
    return data


def save(registry, data):
    root = Path(registry).parent.resolve()
    out = json.loads(json.dumps(data))
    for t in out['tracks']:
        for key in PATH_KEYS:
            try:
                t[key] = Path(t[key]).resolve().relative_to(root).as_posix()
            except (KeyError, TypeError, ValueError):
                pass   # outside the registry folder: keep as is
    write_json(Path(registry), out)


def track(track_id, registry=REGISTRY):
    item = next((t for t in load(registry)['tracks'] if t['track_id'] == track_id), None)
    if not item:
        raise Refusal('unknown_track', track_id)
    return item


def verify(item, production=False):
    issues = []
    for key, hashkey in (('file', 'sha256'), ('license_file', 'license_sha256')):
        path = Path(item[key])
        if not path.is_file() or file_hash(path) != item[hashkey]:
            issues.append(key + ' missing/changed')
    if production:
        if item['status'] != 'approved' or not item['paid_ads_allowed'] or 'meta' not in item['platforms']:
            issues.append('not approved for paid Meta ads')
        if not item.get('approved_by') or not item.get('approved_at') or not item.get('approved_note'):
            issues.append('approval evidence missing')
        if item.get('license_evidence') != 'full_local_text':
            issues.append('full license text missing')
        if item.get('expires_at') and item['expires_at'] <= now_iso():
            issues.append('expired')
    return {'status': 'FAIL' if issues else 'PASS', 'issues': issues}


def export_gate(item, prototype=False):
    result = verify(item, production=not prototype)
    if result['status'] != 'PASS':
        raise Refusal('music_rights', result['issues'], 6)
    return result


def loudness_json(result):
    raw = result.stderr if hasattr(result, 'stderr') else result
    raw = raw.decode(errors='replace') if isinstance(raw, bytes) else str(raw)
    matches = re.findall(r'\{[^{}]*"input_i"[^{}]*\}', raw, re.S)
    if not matches:
        raise Refusal('audio_measurement', 'loudnorm result missing', 4)
    data = json.loads(matches[-1])
    for key in ('input_i', 'input_tp', 'input_lra', 'input_thresh', 'target_offset'):
        if key not in data or not __import__('math').isfinite(float(data[key])):
            raise Refusal('audio_measurement', key, 4)
    return data


def inspect_file(path, runner=run, probe=None):
    if probe:
        info = probe(path)
    else:
        result = runner(['ffprobe', '-v', 'error', '-show_format', '-of', 'json', str(path)])
        info = json.loads(result.stdout)
    duration = float(info['format']['duration'])
    measure = loudness_json(runner(['ffmpeg', '-hide_banner', '-i', str(path), '-af',
                                   'loudnorm=I=-18:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-']))
    decoded = runner(['ffmpeg', '-v', 'error', '-i', str(path), '-map', '0:a:0', '-ar', '48000',
                      '-ac', '2', '-f', 's16le', '-']).stdout
    if not decoded:
        raise Refusal('audio_measurement', 'empty decoded audio', 4)
    # Loudest 15s block, measured directly from decoded 48k stereo PCM.
    import array
    samples = array.array('h', decoded)
    step = 48000 * 2
    energy = [sum(x*x for x in samples[i:i+step]) for i in range(0, len(samples), step)]
    windows = [sum(energy[i:i+15]) for i in range(max(1, len(energy)-14))]
    offset = max(range(len(windows)), key=windows.__getitem__)
    return dict(duration_s=duration, integrated_lufs=float(measure['input_i']),
                true_peak_dbtp=float(measure['input_tp']), suggested_offset_s=offset,
                decoded_sha256=hashlib.sha256(decoded).hexdigest())


def import_track(file, license_file, track_id, title, artist, source, source_url, license_name,
                 license_version, paid_ads_allowed=False, platforms=(), attribution='', content_id_note='',
                 registry=REGISTRY, runner=run, probe=None):
    if not re.fullmatch(r'[A-Za-z0-9_-]+', track_id):
        raise Refusal('track_id')
    src, lic = Path(file), Path(license_file)
    if not src.is_file() or not lic.is_file() or not lic.read_text(encoding='utf-8').strip():
        raise Refusal('music_import', 'file and local license text required')
    measurements = inspect_file(src, runner, probe)
    root = Path(registry).parent
    with state_lock(root):
        data = load(registry)
        if any(t['track_id'] == track_id for t in data['tracks']):
            raise Refusal('duplicate_track')
        audio = root / (track_id + src.suffix.lower())
        license_dest = root / 'licenses' / (track_id + '.txt')
        license_dest.parent.mkdir(parents=True, exist_ok=True)
        if src.resolve() != audio.resolve():
            shutil.copyfile(src, audio)
        if lic.resolve() != license_dest.resolve():
            shutil.copyfile(lic, license_dest)
        record = dict(track_id=track_id, title=title, artist=artist, file=str(audio.resolve()),
                      sha256=file_hash(audio), source=source, source_url=source_url,
                      license_name=license_name, license_version=license_version,
                      license_file=str(license_dest.resolve()), license_sha256=file_hash(license_dest),
                      license_evidence='full_local_text', obtained_at=now_iso(), paid_ads_allowed=bool(paid_ads_allowed),
                      platforms=list(platforms), attribution=attribution, content_id_note=content_id_note,
                      status='pending_rights', approved_by=None, approved_at=None, approved_note=None,
                      expires_at=None, **measurements)
        data['tracks'].append(record)
        save(registry, data)
    return record


def set_status(track_id, status, by=None, note=None, registry=REGISTRY):
    if status not in ('approved', 'blocked'):
        raise Refusal('music_status')
    if status == 'approved' and (not by or not note or re.search(r'claude|codex|agent|assistant', by, re.I)):
        raise Refusal('human_music_approval', '--by and --note from the human owner required', 6)
    with state_lock(Path(registry).parent):
        data = load(registry)
        item = next((t for t in data['tracks'] if t['track_id'] == track_id), None)
        if item is None:
            raise Refusal('unknown_track')
        if status == 'approved':
            result = verify(item)
            if result['status'] != 'PASS' or item.get('license_evidence') != 'full_local_text':
                raise Refusal('music_rights', 'import a full local license first', 6)
            if not item['paid_ads_allowed'] or 'meta' not in item['platforms']:
                raise Refusal('music_rights', 'paid Meta scope missing', 6)
            item.update(approved_by=by, approved_at=now_iso(), approved_note=note)
        item['status'] = status
        save(registry, data)
    return item


def decoded_identity(item, runner=run):
    if verify(item)['status'] != 'PASS':
        raise Refusal('music_tamper')
    if item.get('decoded_sha256'):
        return item['decoded_sha256']
    try:
        pcm = runner(['ffmpeg', '-v', 'error', '-i', item['file'], '-map', '0:a:0', '-ar', '48000',
                      '-ac', '2', '-f', 's16le', '-']).stdout
    except (OSError, subprocess.SubprocessError) as exc:
        raise Refusal('decoded_audio_unverified', str(exc), 4) from exc
    if not pcm:
        raise Refusal('decoded_audio_unverified')
    return hashlib.sha256(pcm).hexdigest()
