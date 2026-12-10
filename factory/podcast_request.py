"""Платная граница урока 12: запросы по клипам через обычные ворота денег. Здесь ничего не отправляется и не тратится."""
from copy import deepcopy
from pathlib import Path

from core import read_json, state_lock, write_json
from lesson_models import digest, sha

PAID_MODELS = ('kling3_0', 'seedance_2_0', 'seedance_2_5')
ROLE_FIELD = {'hook': 'hook', 'body': 'story', 'cta': 'cta'}


def brief_of(plan):
    from podcast import _BRIEF_FIELDS
    return {k: deepcopy(plan[k]) for k in _BRIEF_FIELDS if k in plan}


def verify_plan(plan):
    from podcast import build_plan
    if build_plan(brief_of(plan))['sha256'] != plan.get('sha256'):
        raise ValueError('podcast plan no longer matches its brief; rebuild it')
    if plan.get('status') != 'awaiting_assets':
        raise ValueError('podcast script is not approved by Max; no paid clip can be planned')
    return plan


def lint_script(plan):
    """Линтер досье по ролям: «free» допустим только у реплики-призыва, как у всего завода."""
    from lint import authority_findings, lint_item
    from prompt_builder import load_presets
    p = load_presets()
    found, joined = [], {}
    for clip in plan['clips']:
        for turn in clip['turns']:
            field = ROLE_FIELD.get(turn.get('role', 'body'), 'story')
            joined.setdefault(field, []).append(turn['text'])
            for row in lint_item({field: turn['text']}, {}, p['guardrails']) + authority_findings({field: turn['text']}):
                if row['level'] == 'block':
                    found.append(dict(line=turn['text'], rule=row['rule']))
    # Смысл из соседних реплик проверяется тоже; призыв отделён, правило про «free» работает внутри одной строки.
    whole = {k: ' '.join(v) for k, v in joined.items()}
    for row in lint_item(whole, {}, p['guardrails']) + authority_findings(whole):
        if row['level'] == 'block':
            found.append(dict(line='весь сценарий', rule=row['rule']))
    return found


def load_assets(path):
    """Кадры, которые человек посмотрел: {"assets": {"cam_A": {"file","sha256","origin","decision":{...}}}}."""
    data = read_json(Path(path))
    if not isinstance(data, dict) or not isinstance(data.get('assets'), dict):
        raise ValueError('assets file must hold an assets object')
    for name, row in data['assets'].items():
        file = Path(row.get('file', ''))
        if not file.is_file():
            raise ValueError('asset file is missing: ' + name)
        actual = sha(file)
        decision = row.get('decision') or {}
        if row.get('sha256') != actual or decision.get('sha256') != actual:
            raise ValueError('asset changed after it was looked at: ' + name)
        if decision.get('reviewer') not in ('max', 'human') or decision.get('verdict') != 'approved' or not decision.get('evidence'):
            raise ValueError('asset needs a human look with words as evidence: ' + name)
        if not str(row.get('origin', '')).startswith('own:'):
            raise ValueError('asset origin must be our own generation: ' + name)
    return data


def params_for(plan, clip):
    model, ratio, duration = plan['model'], plan['ratio'], clip['duration']
    if model == 'kling3_0':
        return dict(duration=duration, aspect_ratio=ratio, mode='std', sound='on')
    if model == 'seedance_2_0':
        return dict(duration=duration, aspect_ratio=ratio, mode='std', generate_audio=True, resolution='720p')
    if model == 'seedance_2_5':
        return dict(duration=duration, aspect_ratio=ratio, mode='omni_reference', generate_audio=True, resolution='720p')
    raise ValueError('this model has no paid wire in the factory yet: ' + str(model))


def frame_of(clip, assets):
    key = clip['first_frame']
    if key == 'previous_last_frame':
        key = 'last_frame_%02d' % (clip['number'] - 1)
    row = assets['assets'].get(key)
    if row is None:
        raise ValueError('clip %d needs its first frame: %s' % (clip['number'], key))
    return key, str(Path(row['file']).resolve())


def request(plan, clip, assets, assets_path, review=None):
    _, frame = frame_of(clip, assets)
    contract = dict(version=1, plan=plan, clip=clip['number'], assets_path=str(Path(assets_path).resolve()), assets_sha256=digest(assets))
    spec = dict(model=plan['model'], prompt=clip['prompt'], params=params_for(plan, clip), media={'start_image': [frame]},
                ratio=plan['ratio'], copy=dict(story=[t['text'] for t in clip['turns']]), copy_approval=plan['copy_approval'],
                recipe='podcast', reference_roles={'Image1': 'identity'}, podcast_contract=contract)
    if review:
        spec['request_review'] = review
    return spec


def validate_item(item, payload=None):
    """Отправляется ровно то, что собрал планировщик: тот же текст, кадр, параметры и одобренные реплики."""
    contract = item.get('podcast_contract')
    if not contract:
        raise ValueError('podcast request requires its plan contract')
    plan = verify_plan(contract['plan'])
    found = lint_script(plan)
    if found:
        raise ValueError('podcast script blocked by dossier lint: ' + ', '.join(sorted({f['rule'] for f in found})))
    assets = load_assets(contract['assets_path'])
    if digest(assets) != contract['assets_sha256']:
        raise ValueError('podcast frames changed; repackage and review')
    clip = next((c for c in plan['clips'] if c['number'] == contract['clip']), None)
    if clip is None:
        raise ValueError('unknown podcast clip')
    expected = request(plan, clip, assets, contract['assets_path'])
    for key in ('model', 'prompt', 'params', 'media', 'ratio', 'copy', 'copy_approval', 'recipe', 'reference_roles'):
        if item.get(key) != expected.get(key):
            raise ValueError('podcast request differs from its plan: ' + key)
    if payload is not None:
        wire = dict(expected['params'], prompt=expected['prompt'], **expected['media'])
        if payload != wire:
            raise ValueError('podcast wire differs from its plan')
    return dict(clip=clip, speech=' '.join(t['text'] for t in clip['turns']))


def declaration_for(item, path):
    """Лицо в кадре: наш сгенерированный кадр, который посмотрел человек."""
    contract = item['podcast_contract']
    assets = load_assets(contract['assets_path'])
    target = str(Path(path).resolve())
    for row in assets['assets'].values():
        if str(Path(row['file']).resolve()) == target:
            return dict(source=row['origin'], roles_by='human', allowed_roles=['identity'])
    raise ValueError('unbound podcast frame')


def package(plan, assets_path, out, state, reviews=None):
    """Пишет обычные денежные планы по клипам. Без котировки и без отправки."""
    from lesson_models import plan as paid_plan
    verify_plan(plan)
    if plan['model'] not in PAID_MODELS:
        raise ValueError('only Kling 3.0 and Seedance have a paid wire; Intone stays a quote until Max picks it')
    found = lint_script(plan)
    if found:
        raise ValueError('podcast script blocked by dossier lint: ' + ', '.join(sorted({f['rule'] for f in found})))
    assets = load_assets(assets_path)
    destination = Path(out) / ('POD-' + plan['sha256'][:12])
    rows = []
    with state_lock(destination):
        index_path = destination / 'package-index.json'
        index = read_json(index_path, {}) or {}
        for clip in plan['clips']:
            if clip['first_frame'] == 'previous_last_frame' and ('last_frame_%02d' % (clip['number'] - 1)) not in assets['assets']:
                rows.append(dict(number=clip['number'], status='waiting_previous_clip', prompt_length=clip['prompt_length'], duration=clip['duration']))
                continue
            cid = 'P%02d-%s' % (clip['number'], plan['model'])
            review = (reviews or {}).get(cid)
            spec = request(plan, clip, assets, assets_path, review)
            key = digest({k: v for k, v in spec.items() if k != 'request_review'})
            prior = index.get(key)
            if prior and not review:
                result = dict(read_json(Path(prior['batch'])), path=prior['batch'])
            else:
                result = paid_plan(spec, Path(out), Path(state))
                index[key] = dict(id=cid, batch=result['path'])
                write_json(index_path, index)
            rows.append(dict(id=cid, number=clip['number'], duration=clip['duration'], speech=' '.join(t['text'] for t in clip['turns']),
                             first_frame=clip['first_frame'], prompt=clip['prompt'], prompt_length=clip['prompt_length'], batch=result['path'],
                             request_preview=result.get('request_review_preview'), status=result.get('planning_status')))
        production = dict(version=1, plan_sha256=plan['sha256'], model=plan['model'], clips=rows, automatic_spend=False,
                          seconds=sum(r.get('duration', 0) for r in rows))
        write_json(destination / 'production.json', production)
    return dict(production, path=str(destination / 'production.json'))


def frames_batch(plan, batch_id, reviewer, evidence, out, names=None):
    """Партия кадров плана по подписке (0 кредитов): промпты из plan['assets'], текста на кадрах нет."""
    import re
    import zlib
    from datetime import datetime
    import pain_matrix as M
    if not re.fullmatch(r'BS-\d{8}-\d{2,}', str(batch_id)):
        raise ValueError('batch id like BS-20261104-50')
    ratio = plan['ratio']
    names = names or [n for n in ('location', 'master', 'cam_A', 'cam_B') if n in plan['assets']]
    items = []
    for i, name in enumerate(names):
        if name not in plan['assets']:
            raise ValueError('no such frame in the plan: ' + name)
        prompt = plan['assets'][name]
        number = 2000 + zlib.crc32((plan['sha256'] + name).encode('utf-8')) % 7000
        copy_ = dict(hook='', sub='', cta='', labels=[], story=None, awareness='PA')
        approved = dict(strings=[], **copy_)
        items.append(dict(index=i, id='BS_%d_v1_%s' % (number, ratio.replace(':', 'x')), concept='BASES', angle='spam_calls', format='base', hook='no text',
                          style='pain_matrix', persona=None, model='chatgpt_imagegen', ratio=ratio, prompt=prompt, params={}, est_credits=0, risk_flags=[], refs=[],
                          hook_id=None, copy=copy_, scene_source='base:' + name,
                          copy_approval=dict(reviewer=reviewer, evidence=evidence, copy=approved, sha256=M.digest(approved)),
                          request_review=dict(reviewed_by=reviewer, evidence=evidence, request_sha256=M.digest(dict(model='chatgpt_imagegen', payload=dict(prompt=prompt, aspect_ratio=ratio))), visible_text=[], spoken_text=[])))
    batch = dict(batch_id=batch_id, created=datetime.now().astimezone().isoformat(timespec='seconds'), prefix='BS', est_credits=0, items=items, mode='pain_matrix', note='podcast ' + plan['sha256'][:12])
    bdir = Path(out) / batch_id
    if bdir.exists():
        raise ValueError('batch already exists: ' + str(bdir))
    bad = M.preflight(batch, bdir)
    if bad:
        raise ValueError('preflight: ' + '; '.join(bad))
    bdir.mkdir(parents=True)
    write_json(bdir / 'batch.json', batch)
    return dict(path=str(bdir), frames=[dict(name=n, id=it['id']) for n, it in zip(names, items)], next='python factory.py gen --batch %s --confirm-images %d' % (bdir, len(items)))


def _print(value):
    import json
    print(json.dumps(value, ensure_ascii=False, indent=1))
    return 0


def _guarded(fn):
    def run(args):
        import sys
        try:
            return fn(args)
        except (ValueError, OSError, KeyError, TypeError) as exc:
            print(str(exc), file=sys.stderr)
            return 3
    return run


def cmd_script_approve(args):
    """Только со слов Max: фиксирует точные реплики брифа как утверждённые."""
    path = Path(args.brief)
    brief = read_json(path)
    copy_ = dict(story=[t['text'].strip() for t in brief['turns']])
    brief['copy_approval'] = dict(reviewer=args.reviewer, evidence=args.evidence, copy=copy_, sha256=digest(copy_))
    write_json(path, brief)
    return _print(dict(path=str(path), lines=len(copy_['story']), sha256=brief['copy_approval']['sha256']))


def cmd_assets(args):
    """Кадры, которые человек посмотрел глазами. Имя кадра: cam_A, cam_B, master, last_frame_01…"""
    path = Path(args.dest)
    data = read_json(path, None) or dict(version=1, assets={})
    for pair in args.frame:
        name, _, file = pair.partition('=')
        if not name or not file or not Path(file).is_file():
            raise ValueError('use --frame name=path to an existing file: ' + pair)
        value = sha(file)
        data['assets'][name] = dict(file=str(Path(file).resolve()), sha256=value, origin=args.origin,
                                    decision=dict(reviewer=args.reviewer, verdict='approved', sha256=value, evidence=args.evidence))
    write_json(path, data)
    load_assets(path)
    return _print(dict(path=str(path), frames=sorted(data['assets'])))


def cmd_package(args):
    plan = read_json(Path(args.file))
    reviews = read_json(Path(args.reviews)) if args.reviews else None
    result = package(plan, args.assets, args.out, args.state, reviews)
    return _print(dict(path=result['path'], seconds=result['seconds'], clips=[{k: c.get(k) for k in ('id', 'number', 'duration', 'status', 'batch', 'request_preview')} for c in result['clips']]))


def cmd_frames(args):
    plan = read_json(Path(args.file))
    names = args.names.split(',') if args.names else None
    return _print(frames_batch(plan, args.batch_id, args.reviewer, args.evidence, args.batches, names))


def cmd_lint(args):
    plan = read_json(Path(args.file))
    found = lint_script(plan)
    return _print(dict(ok=not found, findings=found))


def cmd_last_frame(args):
    """Настоящий последний кадр клипа: первый кадр следующего клипа в серии."""
    import subprocess
    from anim import ensure_ffmpeg
    ensure_ffmpeg()
    dest = Path(args.dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-sseof', '-0.25', '-i', str(args.clip), '-update', '1', '-q:v', '1', str(dest)], capture_output=True, text=True)
    if result.returncode or not dest.is_file():
        raise ValueError('last frame not extracted: ' + result.stderr[-300:])
    return _print(dict(path=str(dest), sha256=sha(dest)))


def register(sub, common):
    p = sub.add_parser('script-approve', help='only on Max words: freeze the exact lines of the brief as approved')
    p.add_argument('--brief', required=True, help='brief JSON file')
    p.add_argument('--reviewer', required=True, choices=['max'], help='who approved the lines')
    p.add_argument('--evidence', required=True, help="Max's actual words")
    p.set_defaults(fn=_guarded(cmd_script_approve))
    p = sub.add_parser('assets', help='record frames a human looked at: --frame cam_A=file.png')
    p.add_argument('--dest', required=True, help='assets JSON file to write')
    p.add_argument('--frame', action='append', required=True, help='name=path, repeat for each frame')
    p.add_argument('--origin', required=True, help='own:… where the frame came from')
    p.add_argument('--reviewer', required=True, choices=['max', 'human'], help='who looked at the frames')
    p.add_argument('--evidence', required=True, help='words of the person who looked')
    p.set_defaults(fn=_guarded(cmd_assets))
    p = sub.add_parser('package', help='write ordinary money plans per clip; no quote, no send')
    common(p)
    p.add_argument('--file', required=True, help='plan.json')
    p.add_argument('--assets', required=True, help='assets JSON file')
    p.add_argument('--reviews', help='clip id to the exact request-preview review from Max')
    p.set_defaults(fn=_guarded(cmd_package))
    p = sub.add_parser('frames', help='subscription batch of the plan frames, 0 credits; gen draws them')
    p.add_argument('--file', required=True, help='plan.json')
    p.add_argument('--batch-id', required=True, help='like BS-20261104-50')
    p.add_argument('--reviewer', required=True, choices=['max', 'human'], help='who asked for the frames')
    p.add_argument('--evidence', required=True, help='words of that person')
    p.add_argument('--names', default='', help='comma list: location,master,cam_A,cam_B')
    p.add_argument('--batches', default='out', help='folder for the batch')
    p.set_defaults(fn=_guarded(cmd_frames))
    p = sub.add_parser('lint', help='dossier lint of the script by roles')
    p.add_argument('--file', required=True, help='plan.json')
    p.set_defaults(fn=_guarded(cmd_lint))
    p = sub.add_parser('last-frame', help='extract the real last frame of a clip for the next clip of a series')
    p.add_argument('--clip', required=True, help='clip mp4')
    p.add_argument('--dest', required=True, help='png file to write')
    p.set_defaults(fn=_guarded(cmd_last_frame))
