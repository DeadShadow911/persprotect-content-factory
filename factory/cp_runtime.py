"""Sequential Codex text calls and durable CP subscription quota; no paid routes."""
from __future__ import annotations
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import uuid
from pathlib import Path
from core import HERE, now_iso, read_json, state_lock, write_json

LOCKED_MESSAGE = 'песочница Codex заблокирована, повторите через 10+ минут'
SERIAL_ROOT = HERE / 'state/cp/codex'


def codex_lock():
    # One lock for this installed factory even when callers select different
    # --state roots. The Windows sandbox account is shared by those callers.
    return state_lock(SERIAL_ROOT, timeout_s=10)


class SandboxLocked(ValueError):
    pass


def iso_week(value=None):
    d = dt.date.fromisoformat((value or now_iso())[:10])
    y, w, _ = d.isocalendar()
    return f'{y}-W{w:02d}'


def week_id(value=None):
    value = value or iso_week()
    if not re.fullmatch(r'\d{4}-W\d{2}', value):
        raise ValueError('week must be YYYY-Www')
    dt.date.fromisocalendar(int(value[:4]), int(value[-2:]), 1)
    return value


def config(root=HERE):
    data = read_json(Path(root) / 'presets/cp.json')
    if not data or any(type(data.get(k)) is not int or data[k] < 1 for k in ('images_per_week', 'images_per_bet')):
        raise ValueError('invalid presets/cp.json quota')
    return data


def sandbox_locked(log):
    return bool(re.search(r'CreateProcessWithLogonW failed:\s*1909\b(?!\.)', str(log), re.I))


def real_now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def quota_week():
    return iso_week(real_now())


def quota_root():
    # One installed factory, independent of --state and FACTORY_NOW.
    return SERIAL_ROOT.parent


def mark_locked(state):
    record = dict(status='sandbox_locked', at=real_now(), message=LOCKED_MESSAGE)
    write_json(SERIAL_ROOT / 'sandbox.json', record)
    write_json(Path(state) / 'cp/sandbox.json', record)


def check_sandbox(state):
    record = read_json(SERIAL_ROOT / 'sandbox.json', {}) or read_json(Path(state) / 'cp/sandbox.json', {})
    if record.get('at') and (dt.datetime.fromisoformat(real_now()) - dt.datetime.fromisoformat(record['at'])).total_seconds() < 660:
        raise SandboxLocked(LOCKED_MESSAGE)


def codex_json(prompt, attachments, state, model=None, timeout=600, effort=None):
    from executors.chatgpt_codex import binary, argv, NO_NODE_REPL
    if len(attachments) > 6:
        raise ValueError('maximum six preview attachments')
    # Shared with CP image executor, including different caller processes.
    with codex_lock():
        check_sandbox(state)
        exe = binary()
        if not exe:
            raise ValueError('codex binary not found or disabled')
        folder = Path(state) / 'cp/calls' / uuid.uuid4().hex
        folder.mkdir(parents=True)
        (folder / 'prompt.txt').write_text(prompt, encoding='utf-8')
        copies = []
        for i, path in enumerate(attachments, 1):
            path = Path(path)
            dest = folder / f'ref_{i}{path.suffix}'
            dest.write_bytes(path.read_bytes())
            copies.extend(['-i', str(dest.resolve())])
        output = folder / 'answer.json'
        args = argv(exe) + ['exec', *NO_NODE_REPL, '-s', 'read-only', '--skip-git-repo-check', '-C', str(folder.resolve()),
                             '-o', str(output.resolve())]
        if model:
            args += ['-m', model]
        if effort:
            args += ['-c', f'model_reasoning_effort={effort}']
        # The prompt goes through stdin ('-'): a read-only Codex cannot read prompt.txt without running a command (live run 06.10).
        args += copies + ['--', '-']
        stdin_text = ('Attached images are Image 1..N in order. Return only the requested JSON object. '
                      'Do not generate images, run commands, or modify files.' + chr(10) + chr(10) + prompt)
        env = {k: v for k, v in os.environ.items() if k not in ('OPENAI_API_KEY', 'HF_API_KEY', 'HF_API_SECRET')}
        try:
            result = subprocess.run(args, cwd=folder, env=env, input=stdin_text, capture_output=True,
                                    encoding='utf-8', errors='replace', timeout=timeout)
        except OSError as exc:
            if sandbox_locked(exc):
                mark_locked(state)
                raise SandboxLocked(LOCKED_MESSAGE) from exc
            raise
        except subprocess.TimeoutExpired as exc:
            (folder / 'status.json').write_text('{"status":"unknown","retry":false}', encoding='utf-8')
            raise ValueError('codex timeout; outcome unknown; no automatic retry') from exc
        log = result.stdout + '\n' + result.stderr
        (folder / 'codex.log').write_text(log, encoding='utf-8')
        raw = output.read_text(encoding='utf-8') if output.exists() else result.stdout
        try:
            data = json.loads(raw)  # no markdown stripping / JSON repair / second call
            if not isinstance(data, dict):
                raise ValueError('codex must return a JSON object')
            if result.returncode:
                raise ValueError(f'codex exit {result.returncode}; no automatic retry')
        except ValueError as exc:
            if sandbox_locked(log):
                mark_locked(state)
                raise SandboxLocked(LOCKED_MESSAGE) from exc
            raise
        return data


def quota_snapshot(state):
    data = read_json(quota_root() / 'quota.json', dict(weeks={}))
    week = quota_week()
    row = data.get('weeks', {}).get(week, {})
    return dict(data, week=week, used=row.get('used', 0), bets=row.get('bets', {}))


def check_capacity(state, count, root=HERE):
    data = quota_snapshot(state)
    used = data['used']
    if used + count > config(root)['images_per_week']:
        raise ValueError(f'CP weekly image quota exhausted: {used} used, {count} requested')


def reserve(state, bet, key, root=HERE):
    folder = quota_root()
    with state_lock(folder):
        data = quota_snapshot(state)
        week = quota_week()
        row = data.setdefault('weeks', {}).setdefault(week, dict(used=0, bets={}, reservations={}))
        # A reservation is durable spend even if the process crashes before journal save.
        request = key.rsplit(':', 1)[0]
        if any(k.rsplit(':', 1)[0] == request and not r.get('refunded')
               for w in data['weeks'].values() for k, r in w.get('reservations', {}).items()):
            raise ValueError('quota reservation already exists; unknown outcome must not be resent')
        if row['used'] >= config(root)['images_per_week']:
            raise ValueError('CP weekly image quota exhausted')
        row['used'] += 1
        row['bets'][bet] = row['bets'].get(bet, 0) + 1
        row['reservations'][key] = dict(bet=bet, status='reserved', at=real_now())
        data.update(week=week, used=row['used'], bets=row['bets'])
        write_json(folder / 'quota.json', data)
    return week


def settle(state, week, key, status, refund=False):
    folder = quota_root()
    with state_lock(folder):
        data = quota_snapshot(state)
        row = data['weeks'][week]
        reservation = row['reservations'][key]
        if refund and not reservation.get('refunded'):
            row['used'] -= 1
            row['bets'][reservation['bet']] -= 1
            reservation['refunded'] = True
        reservation['status'] = status
        if data['week'] == week:
            data.update(used=row['used'], bets=row['bets'])
        write_json(folder / 'quota.json', data)


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()


def authorize_batch(batch, bdir, state):
    cp = batch.get('cp') or {}
    week = week_id(cp.get('week'))
    doc = read_json(Path(state) / 'cp/weeks' / week / 'bets.json', {})
    bet = next((b for b in doc.get('bets', []) if b['id'] == cp.get('bet_id')), None)
    if not doc.get('production_ready') or not bet or bet.get('status') != 'ready' or bet.get('media') != 'static':
        raise ValueError('CP quota requires a validated ready static bet')
    run = next((r for r in bet.get('runs', []) if Path(r['batch']).resolve() == Path(bdir).resolve()), None)
    # H.load_gen_batch adds derived media/depends_on/aspect_ratio in memory.
    # Bind the immutable on-disk plan, not those executor defaults.
    stored = read_json(Path(bdir) / 'batch.json', {})
    if not run or run['items_sha256'] != digest(stored.get('items')):
        raise ValueError('CP batch is not bound to its saved bet')
    return week + '/' + bet['id']
