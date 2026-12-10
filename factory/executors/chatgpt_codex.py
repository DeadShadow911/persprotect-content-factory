"""Subscription image executor. No API or Higgsfield fallback; stdlib only."""
from __future__ import annotations
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Event
from pathlib import Path
import hf_cli as H
import jobs as J
from core import load_registry, read_json, state_lock, write_json, now_iso, unattended
from prompt_builder import load_presets, GuardrailError
from imagecheck import verify_image, read_dimensions, ratio_of

RESULT_FIELDS = ('executor', 'billing', 'native_size', 'session_id', 'low_res', 'native_path', 'native_sha256', 'upscaled_path', 'upscaled_sha256', 'refs')


# 08.10.2026: every running Codex session spawns the `node_repl` MCP server, which locks node_repl.exe; the Windows
# sandbox setup of the NEXT Codex then fails ("setup refresh had errors", os error 32). The factory never needs it.
NO_NODE_REPL = ['-c', 'mcp_servers.node_repl.enabled=false']


GENERATED_PNG = re.compile(r'generated_images[\\/][^\r\n"<>]*?\.png')


def sandbox_setup_failed(log):
    """True when Codex reports its Windows sandbox setup failed and the log holds no generated image path."""
    return (('setup refresh had errors' in log or 'helper_unknown_error' in log)
            and not GENERATED_PNG.search(log))


def tool_call_rejected(log):
    """True when Codex refused the tool call itself (bad argument type) and the log holds no generated image path.

    02.11.2026: the agent read prompt.txt through ConvertTo-Json and passed the resulting object; the router answered
    "invalid type: map, expected a string", so the image tool never ran."""
    return bool(re.search(r'codex_core::tools::router: error=invalid type', log)) and not GENERATED_PNG.search(log)


def binary():
    override = os.environ.get('FACTORY_CODEX_BIN')
    if override:
        if override == '__disabled__': return None
        p = Path(override)
        return p.resolve() if p.is_file() else None
    base = Path(os.environ.get('LOCALAPPDATA', '')) / 'OpenAI/Codex/bin'
    candidates = list(base.glob('*/codex.exe')) if base.is_dir() else []
    if candidates: return max(candidates, key=lambda p:p.stat().st_mtime)
    found = shutil.which('codex')
    return Path(found) if found else None


def argv(exe):
    # A .py fake is deliberately supported by the offline tests.
    return [sys.executable, str(exe)] if exe.suffix.lower() == '.py' else [str(exe)]


def availability(_locked=False):
    from cp_runtime import check_sandbox, codex_lock, SandboxLocked, LOCKED_MESSAGE
    if not _locked:
        try:
            with codex_lock():
                from core import HERE
                check_sandbox(HERE / 'state')
                return availability(_locked=True)
        except SandboxLocked:
            return dict(binary_found=bool(binary()), available=False, status='sandbox_locked', reason=LOCKED_MESSAGE)
        except TimeoutError:
            return dict(binary_found=bool(binary()), available=False, reason='another Codex call holds the factory lock')
    exe = binary()
    if not exe: return dict(binary_found=False, available=False, reason='binary not found or disabled')
    try:
        r = subprocess.run(argv(exe) + ['login', 'status'], stdin=subprocess.DEVNULL, capture_output=True, encoding='utf-8', errors='replace', timeout=5)
        from cp_runtime import sandbox_locked, LOCKED_MESSAGE
        if r.returncode and sandbox_locked(r.stdout + r.stderr):
            return dict(binary_found=True, available=False, status='sandbox_locked', reason=LOCKED_MESSAGE)
        ok = r.returncode == 0 and 'ChatGPT' in r.stdout + r.stderr
        return dict(binary_found=True, available=ok, billing='chatgpt_subscription', reason='ChatGPT login' if ok else 'ChatGPT login not confirmed')
    except (OSError, subprocess.TimeoutExpired):
        return dict(binary_found=True, available=False, reason='login probe failed')


# Что умеет подписка. Другой формат отказывается ДО записи попытки, иначе исход становится «неизвестным» (нашлось 04.11.2026 на 16:9).
RATIO_WORDS = {'9:16':'vertical 9:16', '4:5':'portrait 4:5', '1:1':'square 1:1', '2:3':'portrait 2:3', '3:2':'landscape 3:2'}


def instruction(item):
    direction = RATIO_WORDS[item['ratio']]
    refs = item.get('refs', [])
    attached = (f"{len(refs)} reference images are attached in order (" + ', '.join(f'ref_{i} = Image {i}' for i in range(1, len(refs) + 1)) + '). Give them to the image generation tool as input/reference images exactly as prompt.txt describes; never copy their text. ') if refs else ''
    if item.get('static_edit'):
        attached=attached.replace('never copy their text','preserve or replace their text only as the exact final copy in prompt.txt requires')
    if item.get('effective_snapshot',{}).get('ugc_image') and item.get('copy'):
        attached=attached.replace('never copy their text','preserve only the exact approved UI text specified in the plan; add no other text')
    if item.get('effective_snapshot',{}).get('broll_image') and item.get('copy'):
        attached=attached.replace('never copy their text','preserve only the exact approved text on the single surface specified in the plan; add no other text')
    return (attached + 'Use your built-in image generation tool exactly once. The image prompt is the full content of the file prompt.txt in the current folder: '
            'pass it to the tool verbatim, unchanged, as plain text (a string, never a JSON object or any wrapper), as a ' + direction + ' image at the highest size and quality the tool allows. '
            'Copy the result into the current folder as result.png. Print the output pixel size. Do nothing else. '
            'If the built-in tool is unavailable, fail. Do not use external generation, downloads, or an alternative route.')


def fresh_png(path, start, end, ratio):
    if not path.is_file(): raise ValueError('missing_png')
    if not start-0.01 <= path.stat().st_mtime <= end+1: raise ValueError('stale_png')
    if path.read_bytes()[:8] != b'\x89PNG\r\n\x1a\n' or not verify_image(path)['ok']: raise ValueError('invalid_png')
    size = read_dimensions(path)
    if not size or ratio_of(*size) != ratio: raise ValueError('wrong_aspect_ratio')
    return size


def executed_fallback(log):
    """Distinguish executed CLI fallback from skill text echoed by read commands."""
    commands = re.split(r'(?m)^\s*exec\s*$', log)
    # Prose or a tool result explicitly reporting a written fallback artifact.
    evidence = [commands[0]]
    for block in commands[1:]:
        status = re.search(r'(?m)^\s*(?:succeeded|failed|exited|timed out)[^\n]*$', block)
        command = block[:status.start()] if status else block.strip().split('\n', 1)[0]
        output = block[status.end():] if status else ''
        # python, python3, python.exe, quoted executable paths and uv run python.
        command = re.sub(r'\\\r?\n|`\r?\n', ' ', command)
        python_cli = r"(?i)(?:^|[\s/\\\"'])python(?:[\d.]*|\.exe)[\"']?\s+(?:(?:-(?![cm]\b)[\w-]+)\s+)*(?:\"[^\"\n]*image_gen\.py\"|'[^'\n]*image_gen\.py'|[^\s\"']*image_gen\.py)(?:\s|$)"
        if re.search(python_cli, command):
            return True
        artifact = r'output[\\/]+imagegen[\\/]+[^\s"\']+\.(?:png|jpe?g|webp)'
        if re.search(artifact, command, re.I) and re.search(r'(?i)\b(?:copy-item|move-item|set-content|out-file|write(?:_bytes|_text)?|cp|mv|generate)\b|--out(?:-dir)?\b|>', command):
            return True
        # Get-Content/cat/type prints docs including CLI examples and artifact paths.
        if not re.search(r'(?i)\b(?:get-content|readalltext|cat|type|read_text)\b', command):
            evidence.append(output)
    return any(re.search(r'(?im)^\s*(?:saved|wrote|written|created|generated|output(?: file)?)\s*[:=]?\s*[`"\']?(?:[^\n]*[/\\])?output[/\\]+imagegen[/\\]+[^\n]+\.(?:png|jpe?g|webp)', part) for part in evidence)


def prepare_item(bdir, item):
    """Freeze and hash attachments before recording any submission intent."""
    if item.get('ratio') not in RATIO_WORDS:
        raise H.ArgError('subscription cannot draw ratio %s; use one of %s' % (item.get('ratio'), ', '.join(RATIO_WORDS)))
    from refs import verify_refs
    paths = verify_refs(item.get('refs', []))
    root = bdir / 'chatgpt' / item['id']
    root.mkdir(parents=True, exist_ok=True)
    # Each retry gets its own cwd; no old PNG can masquerade as this attempt.
    work = root / ('prepared-' + uuid.uuid4().hex)
    work.mkdir(exist_ok=False)
    prompt = item['prompt'].encode('utf-8')
    (root/'prompt.txt').write_bytes(prompt)
    (work/'prompt.txt').write_bytes(prompt)
    copies = []
    for i, (path, ref) in enumerate(zip(paths, item.get('refs', [])), 1):
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != ref['sha256']:
            raise H.ArgError('refs: sha256 mismatch before send: ' + ref['id'])
        dest = work / f'ref_{i}{path.suffix.lower()}'
        dest.write_bytes(data)
        sha = hashlib.sha256(dest.read_bytes()).hexdigest()
        if sha != ref['sha256']:
            raise H.ArgError('refs: copied sha256 mismatch: ' + ref['id'])
        copies.append(dict(path=str(dest.resolve()), sha256=sha))
    from copy import deepcopy
    return dict(root=root, work=work, copies=copies, planned_item=deepcopy(item))


def run_item(exe, bdir, item, aid, timeout, prepared):
    root, work = prepared['root'], prepared['work']
    attachments = [arg for ref in prepared['copies'] for arg in ('-i', ref['path'])]
    started = time.time()
    timed_out = False
    from provider_request import start_subscription
    command=argv(exe) + ['exec', *NO_NODE_REPL, '-s', 'workspace-write', '--skip-git-repo-check', '-C', str(work.resolve()), *attachments, '--', instruction(item)]
    prepared.setdefault('command',list(command))
    try:
        process = start_subscription(command,bdir=bdir,item=item,prepared=prepared,
                           cwd=work, env={k:v for k,v in os.environ.items() if k not in ("OPENAI_API_KEY", "HF_API_KEY", "HF_API_SECRET")}, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding='utf-8', errors='replace')
    except OSError as exc:
        prepared['generator_finished'] = True  # Popen failed: no child to wait for.
        from cp_runtime import sandbox_locked, LOCKED_MESSAGE
        if sandbox_locked(exc):
            return 'submission_failed', dict(error=LOCKED_MESSAGE, cp_status='sandbox_locked', generation_started=False)
        return 'submission_failed', dict(error='codex_start_failed: ' + str(exc))
    try:
        if prepared.get('record_generator'):
            # Durable child identity before waiting. Until this succeeds the
            # pre-spawn marker refuses release even if the controller dies.
            prepared['record_generator'](process)
        try:
            stdout, stderr = process.communicate(timeout=timeout)
            code, log = process.returncode, stdout + '\n' + stderr
        except subprocess.TimeoutExpired as exc:
            def decode(v): return v.decode('utf-8', 'replace') if isinstance(v, bytes) else v or ''
            code, log = -1, decode(exc.stdout) + '\n' + decode(exc.stderr) + '\ntimeout: outcome unknown'
            timed_out = True
            try:
                process.kill()
                process.communicate(timeout=5)
            except (OSError, subprocess.SubprocessError):
                pass  # It may still be running; never classify this as safe to resend.
        except (OSError, subprocess.SubprocessError) as exc:
            return 'unknown', dict(error='codex_after_start: outcome unknown; do not resend: ' + str(exc))
    finally:
        if prepared.get('record_generator'):
            try:
                prepared['generator_finished'] = process.poll() is not None
            except (OSError, subprocess.SubprocessError):
                prepared['generator_finished'] = False
    ended = time.time()
    (work/'codex.log').write_text(log, encoding='utf-8')
    (root/'codex.log').write_text(log, encoding='utf-8')
    from cp_runtime import sandbox_locked, LOCKED_MESSAGE
    if timed_out and prepared.get('record_generator'):
        # Partial output cannot turn an unconfirmed parallel send into a
        # terminal failure. Keep the historical sequential classification.
        return 'unknown', dict(error='codex_timeout: outcome unknown; do not resend')
    if executed_fallback(log): return 'failed', dict(error='api_fallback_refused')
    if timed_out: return 'unknown', dict(error='codex_timeout: outcome unknown; do not resend')
    path = work/'result.png'
    if not path.exists():
        # Only explicitly logged generated_images PNGs, never an arbitrary file.
        candidates = re.findall(r'(?:[A-Za-z]:[\\/]|/)[^\r\n"<>]*?generated_images[\\/][^\r\n"<>]*?\.png', log)
        for name in candidates:
            candidate = Path(name.strip().strip("'`"))
            try:
                fresh_png(candidate, started, ended, item['ratio'])
                shutil.copyfile(candidate, path)
                break
            except (OSError, ValueError): continue
    try:
        size = fresh_png(path, started, time.time(), item['ratio'])
    except (OSError, ValueError) as exc:
        if code and sandbox_locked(log):
            # Popen succeeded. A subprocess log cannot prove there was no send.
            return 'unknown', dict(error=LOCKED_MESSAGE, cp_status='sandbox_locked', generation_started=True)
        if sandbox_setup_failed(log):
            # 08.10.2026: the Codex Windows sandbox never started, so no tool (image generation included) could run.
            # Retryable by the ordinary journal; ChatGPT subscription only, 0 credits.
            return 'submission_failed', dict(error='codex_sandbox_setup_failed: no image was generated; safe to resend', generation_started=False)
        if tool_call_rejected(log):
            # Same reasoning: the tool never ran. ChatGPT subscription only, 0 credits, MAX_ATTEMPTS still applies.
            return 'submission_failed', dict(error='codex_tool_call_rejected: no image was generated; safe to resend', generation_started=False)
        if code:
            return 'unknown', dict(error=f'codex_exit_{code}: outcome unknown; do not resend')
        return 'failed', dict(error=str(exc))
    native = bdir/'img'/f"{item['id']}.png"
    native.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path, native)
    from static_ratios import dims
    width,height=dims(item['ratio'])
    info = dict(executor='chatgpt_codex', billing='chatgpt_subscription', native_size=list(size),
                native_path=native.relative_to(bdir).as_posix(), low_res=size[0]<width or size[1]<height, refs=item.get('refs', []))
    info['native_sha256']=hashlib.sha256(native.read_bytes()).hexdigest()
    session = re.search(r'(?:session(?:\s+id)?|session_id)\s*[:=]\s*([0-9a-f-]{8,64})', log, re.I)
    if session: info['session_id'] = session[1]
    ffmpeg = shutil.which('ffmpeg')
    if info['low_res'] and ffmpeg:
        upscale = root/'upscaled.png'
        try:
            r = subprocess.run([ffmpeg,'-v','error','-nostdin','-y','-i',str(native),'-vf',f'scale={width}:{height}:flags=lanczos','-frames:v','1',str(upscale)], stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
            if r.returncode == 0 and verify_image(upscale)['ok'] and read_dimensions(upscale)==(width,height):
                info.update(upscaled_path=upscale.relative_to(bdir).as_posix(), upscaled_sha256=hashlib.sha256(upscale.read_bytes()).hexdigest())
        except (OSError, subprocess.TimeoutExpired): pass
    return 'completed', info


def submit_batch(bdir, state, confirm_images=None, confirm_credits=None, timeout=600, log=print, quota=None, max_images=None, parallel=1):
    if type(parallel) is not int or not 1 <= parallel <= 4:
        raise H.ArgError('parallel должен быть целым от 1 до 4')
    if quota not in (None, 'cp'):
        raise H.ArgError('unknown image quota')
    if quota != 'cp' and max_images is not None:
        raise H.ArgError('max_images is a CP quota control only')
    import meaning as _meaning  # Max 06.11.2026: исполнитель сам не отправляет партию без карточки смысла со ссылками на досье
    _meaning.require_sent(bdir)
    from cp_runtime import check_sandbox, codex_lock
    with codex_lock():
        check_sandbox(state)
        return _submit_batch(bdir, state, confirm_images, confirm_credits, timeout, log, quota, max_images, parallel)


def _submit_batch(bdir, state, confirm_images, confirm_credits, timeout, log, quota, max_images, parallel=1):
    bdir, state = Path(bdir).resolve(), Path(state).resolve()
    b, kind = H.load_gen_batch(bdir)
    if kind != 'static' or not b['items'] or any(it['model'] != 'chatgpt_imagegen' for it in b['items']): raise H.ArgError('ChatGPT gen requires an all-chatgpt batch; mixed-model batch refused')
    if confirm_credits is not None: raise H.ArgError('ChatGPT route refuses --confirm-credits; use --confirm-images N')
    if unattended() and quota != 'cp': raise H.ArgError('ChatGPT route refused with FACTORY_UNATTENDED=1; human quota decision required')
    if b['est_credits'] != 0 or any(it['est_credits'] != 0 for it in b['items']): raise H.ArgError('ChatGPT subscription batch must have zero Higgsfield credits')
    from pack import planner
    import concepts as C
    from outputs import copy_policy
    from refs import verify_refs
    for it in b['items']:
        verify_refs(it.get('refs', []))
        if it.get('effective_snapshot', {}).get('refs', []) != it.get('refs', []):
            raise H.ArgError('refs: snapshot mismatch')
    from lessons_grids import hydrate
    from lessons_static import validate_sources
    p = hydrate(load_presets(),state)
    validate_sources(b,bdir.parent,state)
    bet_key = None
    if quota == 'cp':
        from cp_runtime import authorize_batch
        bet_key = authorize_batch(b, bdir, state)
        hooks = {h['id']: h for h in p['hooks']}
        if any(not hooks.get(it.get('hook_id'), {}).get('use') for it in b['items']):
            raise H.ArgError('CP quota requires approved bank hooks')
    from production import check_submission
    check_submission(b['items'], p['guardrails'])
    _, blocks = planner().lint_items(b['items'], p, False)
    flags = [flag for it in b['items'] for flag in copy_policy(it)]
    flags += [flag for it in b['items'] if it.get('effective_snapshot') for flag in C.conflict_flags(p,it)]
    if blocks or flags: raise GuardrailError('lint/audit blocked: ' + '; '.join(blocks+flags))
    exe = binary()
    if not exe: raise H.ArgError('codex binary not found (FACTORY_CODEX_BIN overrides discovery)')
    valid = {it['index'] for it in b['items']}
    report = dict(submitted=[], unknown=[], rejected=[], refused=[])
    from studio_lock import order_image_lock
    # Shared lock order with studio commands: order -> batch -> registry.
    with order_image_lock(b, 1), state_lock(bdir), state_lock(state):
        from studio_explore import authorize_batch
        authorize_batch(b,bdir,state)
        journal = J.load_jobs(bdir,b)
        ev = J.evidence_map(b,load_registry(state)['items'],read_json(bdir/'results.json'))
        J.freeze_conflicts(journal,ev); J.seed_from_evidence(journal,ev)
        if any(r.get('blocked') or r['status'] in ('unknown','submitting') for r in journal['jobs'].values()):
            report.update(refused=['unknown outcome: do not resend'],unknown=[int(k) for k,r in journal['jobs'].items() if r['status'] in ('unknown','submitting')])
            return report
        if parallel > 1 and any(r['status'] == 'failed' for r in journal['jobs'].values()):
            report.update(refused=['failed outcome: inspect batch before new sends'],
                          rejected=[int(k) for k,r in journal['jobs'].items() if r['status'] == 'failed'], status='partial')
            return report
        todo = [it for it in b['items'] if J.attempt_allowed(journal['jobs'].get(str(it['index'])),ev[it['index']]) is None]
        if max_images is not None:
            if type(max_images) is not int or max_images < 1:
                raise H.ArgError('max_images must be a positive integer')
            todo = todo[:max_images]
        if quota != 'cp' and confirm_images != len(todo): raise H.ArgError(f'--confirm-images must equal images to send: {len(todo)}')
        if todo:
            available = availability(_locked=True)
            if available.get('status') == 'sandbox_locked':
                from cp_runtime import mark_locked, SandboxLocked, LOCKED_MESSAGE
                mark_locked(state)
                raise SandboxLocked(LOCKED_MESSAGE)
            if not available['available']:
                raise H.ArgError('ChatGPT subscription login not confirmed; no image submitted')
            if quota == 'cp':
                from cp_runtime import check_capacity
                check_capacity(state, len(todo))
        for it in b['items']:
            rec=journal['jobs'].get(str(it['index']),{})
            if rec.get('status')=='submission_failed' and J.used_attempts(rec)>=J.MAX_ATTEMPTS: report['refused'].append('exhausted (3 attempts)')
    if parallel > 1:
        return _parallel_submit(b, bdir, state, todo, valid, exe, timeout, log, quota, bet_key, report, parallel)
    for it in todo:
        # Release between images so a pending consent change precedes the next.
        with order_image_lock(b, it['index']+1), state_lock(bdir), state_lock(state):
            # Refuse a changed request before quota is consumed.
            current,_ = H.load_gen_batch(bdir)
            if current != b: raise H.ArgError('batch changed; re-plan before gen')
            authorize_batch(b,bdir,state)
            journal = J.load_jobs(bdir,b)
            ev = J.evidence_map(b,load_registry(state)['items'],read_json(bdir/'results.json'))
            J.freeze_conflicts(journal,ev); J.seed_from_evidence(journal,ev)
            if J.attempt_allowed(journal['jobs'].get(str(it['index'])),ev[it['index']]) is not None:
                report['refused'].append(f"{it['index']}: job changed before submission")
                continue
            prepared = prepare_item(bdir, it)
            authorize_batch(b,bdir,state)
            from copy import deepcopy
            before_intent = deepcopy(journal)
            refused, aid = J.register_attempt(journal,[it['index']],ev)
            if not aid: report['refused'] += refused; continue
            rec = journal['jobs'][str(it['index'])]
            attempt = rec['attempts'][-1]
            attempt.update(executor='chatgpt_codex', billing='chatgpt_subscription', request_sha256=request_sha256(it),
                           ref_copies=prepared['copies'])
            rec.update(executor='chatgpt_codex', billing='chatgpt_subscription')
            quota_week = quota_key = None
            if quota == 'cp':
                from cp_runtime import reserve
                quota_key = str(bdir) + ':' + it['id'] + ':' + aid
                quota_week = reserve(state, bet_key, quota_key)
                attempt.update(quota='cp', quota_week=quota_week, quota_key=quota_key)
            J.save_jobs(bdir,journal,valid)  # durable intent BEFORE codex
            try:
                authorize_batch(b,bdir,state)  # under the SAME order lock, right before send
            except H.ArgError:
                J.save_jobs(bdir,before_intent,valid)  # no send: do not leave a phantom unknown
                if quota == 'cp':
                    from cp_runtime import settle
                    settle(state, quota_week, quota_key, 'submission_failed', refund=True)
                raise
            try:
                status, info = run_item(exe,bdir,it,aid,timeout,prepared)
            except H.ArgError:
                J.save_jobs(bdir,before_intent,valid)
                if quota == 'cp':
                    from cp_runtime import settle
                    settle(state,quota_week,quota_key,'submission_failed',refund=True)
                raise
            except (OSError, subprocess.SubprocessError) as exc:
                # Includes failures saving logs/results after a successful spawn.
                status, info = 'unknown', dict(error='codex_after_start: outcome unknown; do not resend: ' + str(exc))
            job = str(uuid.uuid4())
            rec.update(info,status=status,job_id=job if status in J.TERMINAL else None,url='chatgpt://generated/'+job if status=='completed' else None,error=info.get('error'),updated_at=now_iso())
            attempt.update(outcome=status,job_id=rec['job_id'])
            J.save_jobs(bdir,journal,valid)
            if quota == 'cp':
                from cp_runtime import settle
                settle(state, quota_week, quota_key, info.get('cp_status', status), refund=status == 'submission_failed')
            if info.get('cp_status') == 'sandbox_locked':
                from cp_runtime import mark_locked
                mark_locked(state)
                report['status'] = 'sandbox_locked'
            if status == 'submission_failed':
                report['refused'].append(f"{it['index']}: {info['error']}")
            else:
                report['submitted'].append(it['index'])
            log(f"[{it['index']}] {it['id']}: {status}")
            if status=='unknown': report['unknown'].append(it['index']); break
            if status=='failed': report['rejected'].append(it['index']); break
            if status=='submission_failed': break
    return report


def _parallel_submit(b, bdir, state, todo, valid, exe, timeout, log, quota, bet_key, report, parallel):
    """Three phases; no registry/batch lock survives a run_item call.

    codex_lock still excludes other batch submitters. Prepared but unsent intents
    are explicitly submission_failed on a normal stop; a process crash leaves
    submitting (= unknown in batch_status), never permission to send twice.
    """
    from studio_lock import order_image_lock
    from studio_explore import authorize_batch
    from cp_runtime import reserve, settle, mark_locked
    prepared_items = []
    stopped = Event()
    outcomes = {}

    def persistence_error(entry, phase, exc):
        stopped.set()
        error = dict(index=entry[0]['index'], attempt=entry[1], phase=phase, error=str(exc), recovered=False)
        report.setdefault('persistence_errors', []).append(error)
        return error

    def persist(entry, phase, action):
        # These writes are idempotent and run under the same locks. A one-off
        # failure stops new sends even when the single retry repairs the write.
        try:
            action()
            return True
        except Exception as exc:
            error = persistence_error(entry, phase, exc)
        try:
            action()
            error['recovered'] = True
            return True
        except Exception as exc:
            error['retry_error'] = str(exc)
            return False

    def finish(entry, status, info):
        it, aid, prepared, quota_week, quota_key = entry
        with state_lock(bdir), state_lock(state):
            # Reload, never overwrite another target's freshly committed result.
            journal = J.load_jobs(bdir, b)
            rec = journal['jobs'][str(it['index'])]
            attempt = rec['attempts'][-1]
            released_unsent = rec['status'] == 'submission_failed' and info.get('attempt_used') is False
            if attempt['id'] != aid or (rec['status'] != 'submitting' and not released_unsent):
                raise H.ArgError(f"{it['index']}: intent changed; outcome requires review")
            job = str(uuid.uuid4())
            rec.update(info, status=status, job_id=job if status in J.TERMINAL else None,
                       url='chatgpt://generated/'+job if status == 'completed' else None,
                       error=info.get('error'), updated_at=now_iso())
            attempt.update(outcome=status, job_id=rec['job_id'])
            attempt.update(attempt_used=info.get('attempt_used', True))
            if prepared.get('generator_finished') is True or info.get('attempt_used') is False:
                attempt.pop('active_send', None)
            saved = persist(entry, 'save_jobs', lambda: J.save_jobs(bdir, journal, valid))
            if not saved and info.get('attempt_used', True):
                # Disk still has a durable unknown. Never turn it into retryable.
                report['unknown'].append(it['index'])
            if quota == 'cp':
                persist(entry, 'settle', lambda: settle(state, quota_week, quota_key, info.get('cp_status', status),
                                                       refund=status == 'submission_failed'))
            if info.get('cp_status') == 'sandbox_locked':
                persist(entry, 'mark_locked', lambda: mark_locked(state))

    def collect(entry, status, info):
        # Retain every returned result, even if its own journal/quota write fails.
        outcomes[entry[0]['index']] = (status, info)
        try:
            finish(entry, status, info)
        except Exception as exc:
            persistence_error(entry, 'finish', exc)
            if info.get('attempt_used', True):
                report['unknown'].append(entry[0]['index'])
            elif quota == 'cp':
                # A read/lock/intent conflict cannot consume quota for a process
                # that this invocation demonstrably never called.
                persist(entry, 'settle_unsent', lambda: settle(state, entry[3], entry[4], 'submission_failed', refund=True))

    def cancel(entry, reason):
        collect(entry, 'submission_failed', dict(error=reason, generation_started=False, attempt_used=False))

    # Phase 1: persist EVERY intent and CP reservation before starting any process.
    try:
        for it in todo:
            with order_image_lock(b, it['index']+1), state_lock(bdir), state_lock(state):
                current, _ = H.load_gen_batch(bdir)
                if current != b:
                    raise H.ArgError('batch changed; re-plan before gen')
                authorize_batch(b, bdir, state)
                journal = J.load_jobs(bdir, b)
                ev = J.evidence_map(b, load_registry(state)['items'], read_json(bdir/'results.json'))
                J.freeze_conflicts(journal, ev); J.seed_from_evidence(journal, ev)
                if J.attempt_allowed(journal['jobs'].get(str(it['index'])), ev[it['index']]) is not None:
                    report['refused'].append(f"{it['index']}: job changed before submission")
                    continue
                prepared = prepare_item(bdir, it)
                authorize_batch(b, bdir, state)
                refused, aid = J.register_attempt(journal, [it['index']], ev)
                if not aid:
                    report['refused'] += refused
                    continue
                rec = journal['jobs'][str(it['index'])]
                attempt = rec['attempts'][-1]
                attempt.update(executor='chatgpt_codex', billing='chatgpt_subscription',
                               request_sha256=request_sha256(it), ref_copies=prepared['copies'])
                rec.update(executor='chatgpt_codex', billing='chatgpt_subscription')
                quota_week = quota_key = None
                if quota == 'cp':
                    quota_key = str(bdir) + ':' + it['id'] + ':' + aid
                    quota_week = reserve(state, bet_key, quota_key)
                    attempt.update(quota='cp', quota_week=quota_week, quota_key=quota_key)
                prepared_items.append((it, aid, prepared, quota_week, quota_key))
                J.save_jobs(bdir, journal, valid)
    except Exception as exc:
        # These processes provably never started. BaseException/process death
        # deliberately leaves durable intents unknown instead of refunding.
        if isinstance(exc, OSError) and prepared_items:
            persistence_error(prepared_items[-1], 'prepare', exc)
        for entry in prepared_items:
            cancel(entry, 'parallel preparation stopped before send')
        if not report.get('persistence_errors'):
            raise
        report['refused'].append('parallel preparation failed: ' + str(exc))
        stopped.set()

    def execute(entry):
        it, aid, prepared, _, _ = entry
        called = False

        def record_generator(process):
            identity = J.process_identity(process.pid)
            with state_lock(bdir), state_lock(state):
                journal = J.load_jobs(bdir, b)
                rec = journal['jobs'][str(it['index'])]
                attempt = rec['attempts'][-1]
                if rec['status'] != 'submitting' or attempt['id'] != aid or not attempt.get('active_send'):
                    raise H.ArgError('intent changed after generator start; outcome requires review')
                attempt['active_send']['generator'] = identity
                J.save_jobs(bdir, journal, valid)

        try:
            # Explore is scheduled one image at a time below; preserve the order
            # lock and consent recheck, including priority for waiting commands.
            with order_image_lock(b, it['index']+1, timeout_s=max(10, timeout+10)):
                if stopped.is_set():
                    return 'submission_failed', dict(error='parallel batch stopped before send', generation_started=False, attempt_used=False)
                with state_lock(bdir), state_lock(state):
                    current, _ = H.load_gen_batch(bdir)
                    if current != b:
                        raise H.ArgError('batch changed; re-plan before gen')
                    authorize_batch(b, bdir, state)
                    journal = J.load_jobs(bdir, b)
                    rec = journal['jobs'][str(it['index'])]
                    if rec['status'] != 'submitting' or rec['attempts'][-1]['id'] != aid:
                        raise H.ArgError('intent changed before submission')
                    # Release and this transition use the same batch lock:
                    # either release wins and no call occurs, or it must wait
                    # for confirmed generator exit (a dead owner is insufficient).
                    owner = J.process_identity(os.getpid())
                    rec['attempts'][-1].update(active_send=dict(pid=owner['pid'], owner_start_time=owner['start_time'],
                                                               started_at=now_iso()), attempt_used=True)
                    J.save_jobs(bdir, journal, valid)
                if stopped.is_set():
                    return 'submission_failed', dict(error='parallel batch stopped before send', generation_started=False, attempt_used=False)
                called = True
                prepared['record_generator'] = record_generator
                status, info = run_item(exe, bdir, it, aid, timeout, prepared)
                if status != 'completed' or info.get('cp_status') == 'sandbox_locked':
                    stopped.set()
                return status, dict(info, attempt_used=True)
        except Exception as exc:
            stopped.set()
            return ('unknown' if called else 'submission_failed',
                    dict(error=('codex_after_start: outcome unknown; do not resend: ' if called else 'no send: ')+str(exc),
                         generation_started=called, attempt_used=called))

    # Phase 2/3 in bounded waves: no executor backlog can start after a failure.
    wave_size = 1 if b.get('mode') == 'explore' and b.get('studio_order') else parallel
    with ThreadPoolExecutor(max_workers=wave_size) as pool:
        for offset in range(0, len(prepared_items), wave_size):
            wave = [entry for entry in prepared_items[offset:offset+wave_size] if entry[0]['index'] not in outcomes]
            if stopped.is_set():
                for entry in wave:
                    cancel(entry, 'parallel batch stopped before send')
                continue
            pending = {pool.submit(execute, entry): entry for entry in wave}
            for future in as_completed(pending):
                status, info = future.result()
                if status != 'completed':
                    stopped.set()
                collect(pending[future], status, info)

    # Stable human report independent of completion order, truthful partial status.
    for entry in prepared_items:
        it = entry[0]
        status, info = outcomes[it['index']]
        if status == 'submission_failed':
            report['refused'].append(f"{it['index']}: {info['error']}")
        else:
            report['submitted'].append(it['index'])
        if status == 'unknown' and it['index'] not in report['unknown']: report['unknown'].append(it['index'])
        if status == 'failed': report['rejected'].append(it['index'])
        if info.get('cp_status') == 'sandbox_locked':
            report['status'] = 'sandbox_locked'
        elif info.get('error', '').startswith('codex_sandbox_setup_failed') and report.get('status') != 'sandbox_locked':
            report['status'] = 'sandbox_setup_failed'
        log(f"[{it['index']}] {it['id']}: {status}")
    report['unknown'] = sorted(set(report['unknown']))
    for error in report.get('persistence_errors', []):
        log(f"[{error['index']}] persistence error ({error['phase']}): {error['error']}; "
            + ('saved on retry' if error['recovered'] else 'requires review; ' + error.get('retry_error', 'not saved')))
    report.setdefault('status', 'partial' if report['refused'] or report['unknown'] or report['rejected'] or report.get('persistence_errors') else 'completed')
    return report


def request_sha256(item):
    import json
    payload = item['prompt'].encode('utf-8')
    if item.get('refs'):
        payload += b'\0' + json.dumps([(r['sha256'], r['role']) for r in item['refs']], separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(payload).hexdigest()
