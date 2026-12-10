"""Local MP4 registry. This is ingest/verification, NOT the unavailable U10 director."""
from fractions import Fraction
import shutil
from pathlib import Path
import re
import tempfile

from core import read_json, write_json, state_lock, now_iso
from anim_compile import Refusal, digest, file_hash
from wall_text import ROOT, local, named_reviewer, preset


def registry(root=ROOT):
    p = local(Path(root) / 'assets/broll/registry.json')
    data = read_json(p)
    if data.get('schema') != 'persprotect.broll/v1' or not isinstance(data.get('items'), list):
        raise Refusal('broll_registry')
    if len({r['id'] for r in data['items']}) != len(data['items']):
        raise Refusal('broll_duplicate_id')
    return data


def metadata(info, crop=None):
    videos = [s for s in info.get('streams', []) if s.get('codec_type') == 'video']
    if len(videos) != 1:
        raise Refusal('broll_video_stream')
    v = videos[0]
    w, h = v['width'], v['height']
    if v.get('tags', {}).get('rotate') or any(x.get('rotation', 0) for x in v.get('side_data_list', [])):
        raise Refusal('broll_rotation', 'normalize rotation explicitly before ingest')
    fps = float(Fraction(v['avg_frame_rate']))
    duration = float(v.get('duration') or info['format']['duration'])
    if not (0 < duration <= 600 and 0 < fps <= 120):
        raise Refusal('broll_timing')
    if crop not in (None, 'center_cover'):
        raise Refusal('broll_crop_policy')
    if crop is None and (w < 720 or h < 1280 or abs(w/h - 9/16) > .002):
        raise Refusal('broll_crop_required')
    if crop and min(w, h * 9/16) < 720:
        raise Refusal('broll_resolution_after_crop')
    return dict(width=w, height=h, duration_s=duration, fps=fps, crop=crop)


def inspect_file(path, crop=None, root=ROOT):
    from anim_qa import probe
    from anim_render import run_ffmpeg
    from textcheck import ocr
    from wall_text_qa import read_crop
    path = local(path)
    if path.suffix.lower() != '.mp4':
        raise Refusal('broll_mp4_required')
    meta = metadata(probe(path), crop)
    run_ffmpeg(['ffmpeg', '-v', 'error', '-xerror', '-i', str(path), '-map', '0:v:0', '-an', '-f', 'null', '-'])
    scratch = local(Path(root) / '.tmp')
    scratch.mkdir(exist_ok=True)
    samples = []
    with tempfile.TemporaryDirectory(prefix='broll-', dir=scratch) as tmp:
        for n, f in enumerate(preset(root)['sample_fractions']):
            t = f * max(0, meta['duration_s'] - 1/meta['fps'])
            file = Path(tmp) / f'{n}.png'
            run_ffmpeg(['ffmpeg', '-v', 'error', '-ss', str(t), '-i', str(path), '-frames:v', '1', '-y', str(file)])
            checked = read_crop(file, '', ocr, run_ffmpeg, root)
            if 'ocr_conflict' in checked['issues']:
                raise Refusal('broll_contains_text', dict(time_s=t, ocr=checked))
            if checked['status'] != 'PASS':
                raise Refusal('broll_ocr_unavailable')
            samples.append(dict(time_s=t, frame_sha256=file_hash(file), ocr_lines=[], ocr=checked))
    if len({s['frame_sha256'] for s in samples}) < 2:
        raise Refusal('broll_not_moving', 'sampled frames are identical; a still is an image adaptation')
    return dict(metadata=meta, samples=samples, full_decode=True, sha256=file_hash(path))


def add(ident, file, source, generated_by, by, evidence, crop=None, root=ROOT):
    named_reviewer(by, evidence)
    if by.casefold() in ('claude', 'codex', 'hermes') or not re.fullmatch('[A-Za-z0-9_-]+', ident):
        raise Refusal('broll_human_approval_required')
    if not (source or generated_by):
        raise Refusal('broll_provenance_required')
    file = local(file)
    checked = inspect_file(file, crop, root)
    row = dict(id=ident, source=source, generated_by=generated_by, sha256=checked['sha256'],
               file=f'assets/broll/{ident}.mp4', inspection=checked,
               approval=dict(by=by, evidence=evidence, sha256=checked['sha256'], at=now_iso()))
    folder = local(Path(root) / 'assets/broll')
    with state_lock(folder):
        data = registry(root)
        if any(r['id'] == ident for r in data['items']):
            raise Refusal('broll_id_exists', 'use a new ID for a new exact file')
        if file_hash(file) != checked['sha256']:
            raise Refusal('broll_changed_during_inspection')
        dest = local(Path(root) / row['file'])
        if dest.exists():
            raise Refusal('broll_file_exists')
        shutil.copyfile(file, dest)
        if file_hash(dest) != row['sha256']:
            raise Refusal('broll_copy_changed')
        data['items'].append(row)
        write_json(folder / 'registry.json', data)
    return row


def record(ident, root=ROOT):
    row = next((r for r in registry(root)['items'] if r['id'] == ident), None)
    if row is None:
        raise Refusal('broll_not_found')
    path = local(Path(root) / row['file'])
    if not path.is_relative_to(local(Path(root) / 'assets/broll')) or path.suffix.lower() != '.mp4':
        raise Refusal('broll_path')
    a, check = row.get('approval', {}), row.get('inspection', {})
    if (not row.get('source') and not row.get('generated_by')) or not a.get('by') or not a.get('evidence'):
        raise Refusal('broll_unapproved')
    if not path.is_file() or file_hash(path) != row['sha256'] or a.get('sha256') != row['sha256'] or check.get('sha256') != row['sha256']:
        raise Refusal('broll_sha_changed')
    samples = check.get('samples', [])
    if (not check.get('full_decode') or len(samples) != len(preset(root)['sample_fractions']) or
            any(r.get('ocr_lines') != [] or not r.get('frame_sha256') or not absence_evidence(r.get('ocr', {})) for r in samples)):
        raise Refusal('broll_text_check_required')
    if len({s['frame_sha256'] for s in samples}) < 2:
        raise Refusal('broll_not_moving')
    return row


def absence_evidence(check):
    attempts = check.get('ocr_attempts', [])
    return (check.get('status') == 'PASS' and len(attempts) == 5 and
            {a.get('variant') for a in attempts} == {'original','x2','inv_x2','binary_x2','binary_inv_x2'} and
            all(a.get('ocr_lines') == [] and not a.get('error') and a.get('image_sha256') for a in attempts))


def resolve(ident, duration, repeat=None, crop=None, root=ROOT):
    row = record(ident, root)
    meta = row['inspection']['metadata']
    if repeat not in (None, 'loop', 'pingpong'):
        raise Refusal('broll_repeat_policy')
    if meta['duration_s'] < duration and repeat is None:
        raise Refusal('clip_too_short')
    if crop != meta.get('crop'):
        raise Refusal('broll_crop_not_reviewed')
    return dict(kind='video', id=ident, file=str(local(Path(root) / row['file'])), sha256=row['sha256'],
                record_sha256=digest(row), metadata=meta, repeat=repeat, crop=crop,
                adaptation='registered_video_clip; lifestyle suitability requires human viewing')


def command(a):
    if a.broll_action == 'list':
        return registry()['items']
    if a.broll_action == 'add':
        return add(a.id, a.file, a.source, a.generated_by, a.by, a.evidence, a.crop)
    row = record(a.id)
    if a.broll_action == 'inspect':
        return row
    checked = inspect_file(ROOT / row['file'], row['inspection']['metadata'].get('crop'))
    if checked['metadata'] != row['inspection']['metadata']:
        raise Refusal('broll_metadata_changed')
    return dict(status='PASS', id=row['id'], inspection=checked)


def register(parser):
    sub = parser.add_subparsers(dest='broll_action', required=True)
    for name in ('add', 'list', 'inspect', 'verify'):
        p = sub.add_parser(name, help='local B-roll ' + name + '; no generator')
        if name != 'list':
            p.add_argument('--id', required=True, help='unique local clip ID')
        if name == 'add':
            p.add_argument('--file', required=True, help='local MP4 inside workspace')
            p.add_argument('--source', help='origin and usage basis')
            p.add_argument('--generated-by', help='generator provenance if applicable; no generation is called')
            p.add_argument('--by', required=True, help='human reviewer name')
            p.add_argument('--evidence', required=True, help='human approval after viewing the clip')
            p.add_argument('--crop', choices=['center_cover'], help='explicit approved crop to 9:16')
