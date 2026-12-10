# -*- coding: utf-8 -*-
"""Higgsfield CLI bridge for VIF batches (static factory batches and vif_gen video stage batches).

Uses the installed `higgsfield` CLI (checked: 1.1.26, `generate create <job_type> --param value ... --json`, `generate cost`,
`generate get <id> --json`, `generate list --json`, `model get <job_type> --json`). Override with VIF_HF_CLI (JSON argv list or a path);
VIF_HF_CLI=__disabled__ forbids any call.

Order of one submit (one item at a time, so one paid call is in flight per process):
  1. build the args from batch.json, validate every param against the model schema (`model get`, cached in state/schemas/);
  2. quote the exact args (`generate cost --json`); no numeric quote -> refuse (fail closed);
  3. reserve max(quote, hint) in the shared ledger (cap + request budget) -> BudgetError refuses;
  4. under the batch lock: register the journal attempt (jobs.py rules: never over an existing/unknown/blocked job), save;
  5. call `generate create ... --json` (no --wait), write the raw stdout/stderr/exit to raw-cli/<attempt>-<index>.json at once;
  6. parse: one job id -> merge + ledger commit; pre-creation validation error -> submission_failed + ledger release;
     anything else -> unknown + ledger held as unknown. Unknown is never resubmitted; `recover` resolves it.
`wait` polls `generate get`; reaching its timeout leaves jobs waiting (not a failure). `fetch` downloads results through .part files and
keeps only media that ffprobe reads and ffmpeg decodes completely; signed URLs stay in jobs.json (operational journal) only.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import jobs as J  # noqa: E402
import vif_ledger as L  # noqa: E402
from core import now_iso, read_json, state_lock, validate_batch, write_json  # noqa: E402

UUID_RE = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)
PRE_CREATION = re.compile(r"invalid values|unknown params|missing required|is required|not allowed|does not accept|requires|at most \d+|"
                          r"out of credits|not enough credits|insufficient (?:credits|balance)|unauthori[sz]ed|not authenticated|session expired|"
                          r"no workspace selected", re.I)
STATUS_MAP = {"completed": "completed", "succeeded": "completed", "success": "completed", "failed": "failed", "error": "failed", "nsfw": "failed",
              "canceled": "failed", "cancelled": "failed", "queued": "queued", "pending": "pending", "in_progress": "in_progress",
              "processing": "in_progress", "running": "in_progress", "starting": "in_progress"}
MEDIA_PARAMS = {"start_image", "end_image", "image_references", "audio_references", "video_references"}
CREATE_TIMEOUT_S = 180
MAX_LIPSYNC_S = 15
MAX_SPEECH_S = {'seedance_2_5': 30}  # omni_reference speech up to 30 s (wave 50, models_explore 21.10.2026)


class CliError(RuntimeError):
    pass


class ArgError(ValueError):
    pass


class PhaseError(ArgError):
    pass


# ---------------- cli ----------------

def cli_prefix() -> list:
    v = os.environ.get("VIF_HF_CLI")
    if v == "__disabled__":
        raise CliError("Higgsfield CLI calls are disabled in this environment (VIF_HF_CLI=__disabled__)")
    if v:
        return _unshim(json.loads(v) if v.strip().startswith("[") else [v])
    exe = shutil.which("higgsfield")
    if not exe:
        raise CliError("higgsfield CLI not found on PATH")
    return _unshim([exe])


def _unshim(prefix: list) -> list:
    """Never call the CLI through a Windows npm `.cmd`/`.bat` shim.

    The shim hands `%*` to cmd.exe, and an argument with a newline (every compiled video prompt) loses the rest of the argv:
    `--duration` and `--json` vanish, the quote comes back as plain text for the wrong request and a paid `create` would send a truncated
    prompt with default parameters (live finding 09.10.2026, `generate cost` 22.5 instead of 27 credits). The Node entry point next to the
    shim takes argv verbatim; a shim without it is refused rather than used.
    """
    first = str(prefix[0]) if prefix else ""
    if len(prefix) != 1 or not first.lower().endswith((".cmd", ".bat")):
        return list(prefix)
    js = Path(first).resolve().parent / "node_modules" / "@higgsfield" / "cli" / "bin" / "higgsfield.js"
    node = shutil.which("node")
    if not js.is_file() or not node:
        raise CliError("higgsfield resolves to a cmd.exe shim that corrupts multi-line prompts; set VIF_HF_CLI to "
                       '["node", "<path>/node_modules/@higgsfield/cli/bin/higgsfield.js"]')
    return [node, str(js)]


class _CheckedCreate(list):
    """Only create_checked constructs this transport capability (guarded by AST test)."""


def run_cli(args, timeout=120):
    if list(args[:2]) == ['generate', 'create'] and not isinstance(args, _CheckedCreate):
        raise ArgError('create must pass the final provider request boundary')
    if list(args[:2]) not in (['generate','create'],['generate','cost'],['generate','get'],['generate','list'],['model','get']):
        raise ArgError('unrecognized provider transport command')
    try:
        r = subprocess.run(cli_prefix() + list(args), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired as e:
        return None, (e.stdout or "") if isinstance(e.stdout, str) else "", f"timeout after {timeout}s"
    return r.returncode, r.stdout, r.stderr


def _json(text):
    try:
        return json.loads(text)
    except (ValueError, TypeError):
        return None


# ---------------- batch access ----------------

def load_gen_batch(bdir: Path):
    b = read_json(bdir / "batch.json")
    if not isinstance(b, dict):
        raise ArgError(f"no batch.json in {bdir}")
    if b.get("kind") == "vif_gen":
        if not isinstance(b.get("items"), list):
            raise ArgError("vif_gen batch has no items")
        for pos, it in enumerate(b["items"]):
            if it.get("index") != pos:
                raise ArgError(f"vif_gen item {pos} has index {it.get('index')}")
        return b, "video"
    b = validate_batch(b)
    for it in b["items"]:
        it.setdefault("kind", "image")
        it.setdefault("media", {})
        it.setdefault("depends_on", [])
        it["params"] = dict(it["params"], aspect_ratio=it["ratio"])
    return b, "static"


def _mini(b):
    return {"batch_id": b["batch_id"], "items": [{"index": it["index"], "id": it["id"]} for it in b["items"]]}


def _evidence(b, kind, bdir, state):
    reg = (read_json(Path(state) / "static" / "registry.json", {}) or {}).get("items", {}) if kind == "static" else {}
    res = read_json(bdir / "results.json", None)
    return J.evidence_map(_mini(b), reg, res if isinstance(res, list) else None)


def _queue_entry(state, batch_id):
    q = read_json(Path(state) / "queue.json", {"requests": {}, "batches": []})
    e = next((x for x in q["batches"] if x["batch_id"] == batch_id), None)
    budget = q["requests"].get(e["request_id"], {}).get("budget_credits") if e else None
    return e, budget


def _set_queue_status(state, batch_id, status):
    qp = Path(state) / "queue.json"
    if not qp.exists():
        return
    with state_lock(Path(state)):
        q = read_json(qp)
        for x in q["batches"]:
            if x["batch_id"] == batch_id and x["status"] not in ("over_budget", "cost_unknown"):
                x["status"], x["updated"] = status, now_iso()
        write_json(qp, q)


# ---------------- schema + args ----------------

def schema(state, model) -> dict:
    p = Path(state) / "schemas" / f"{model}.json"
    if p.exists():
        return read_json(p)
    code, out, err = run_cli(["model", "get", model, "--json"])
    s = _json(out) if code == 0 else None
    if not isinstance(s, dict) or not isinstance(s.get("params"), list):
        raise ArgError(f"cannot read the schema of {model}: {(err or out).strip()[:200]}")
    write_json(p, s)
    return s


def source_ready(journal, rec):
    return bool(rec and rec.get('status') == 'completed' and rec.get('job_id')
                and not rec.get('blocked') and rec.get('job_id') not in journal.get('disputed_jobs', []))


def verify_source(bdir, item, media, journal):
    from vif_assets import trusted_media
    rec = journal['jobs'].get(str(item['index'])) or {}
    if not source_ready(journal, rec) or not media or media.get('job_id') != rec.get('job_id'):
        raise ArgError(f"{item['id']}: blocked/disputed/not completed source or differing job identity")
    if rec.get('media_sha256') and rec['media_sha256'] != media.get('sha256'):
        raise ArgError(f"{item['id']}: media SHA differs from current source journal")
    return trusted_media(bdir, item, media)


def _dep_job(b, journal, item, ref):
    for it in b["items"]:
        if (it.get("output_id") == item.get("output_id") and it.get("stage") == ref) or (b.get('concept_bridge') and it['id'] == ref):
            if b.get('concept_bridge'):
                from vif_assets import canonical_index
                it = b['items'][canonical_index(b['items'], it['index'])]
            rec = journal["jobs"].get(str(it["index"])) or {}
            if not source_ready(journal, rec):
                return None
            return rec["job_id"]
    raise ArgError(f"{item['id']}: media @{ref} has no stage in this batch")


def deps_ready(b, journal, item) -> bool:
    if b.get('concept_bridge'):
        from vif_assets import canonical_index
        return all(source_ready(journal, journal['jobs'].get(str(canonical_index(b['items'], d))))
                   for d in item.get('depends_on', []))
    return all(source_ready(journal, journal["jobs"].get(str(d))) for d in item.get("depends_on", []))


def build_args(b, bdir, journal, item, sch, media_info=None) -> list:
    if item.get('refs'):
        from refs import HIGGSFIELD_REFUSAL
        raise ArgError(HIGGSFIELD_REFUSAL)
    names = {p["name"]: p for p in sch["params"]}
    params = dict(item.get("params") or {})
    if lesson_plan(b) and item['model'] in ('sync_so','wan2_7'):
        audio=(item.get('media') or {}).get('audio_references')
        if not audio:raise ArgError('lesson lipsync needs local approved speech audio')
        audio=audio[0] if isinstance(audio,list) else audio
        actual=ffprobe(Path(audio))
        duration=((actual or {}).get('audio') or {}).get('duration')
        if type(duration) not in (int,float) or not math.isfinite(duration) or not 0<duration<=MAX_LIPSYNC_S:
            raise ArgError('lesson lipsync needs verified audio <=15s; split, never clamp')
        if 'duration' in params and params['duration']!=math.ceil(duration):raise ArgError('declared lipsync duration differs from audio')
        if 'duration' in names:params['duration']=math.ceil(duration)
    # Concept lipsync requires immutable, re-probed audio before any quote/video create.
    if b.get('concept_bridge') and item.get('media'):
        from vif_assets import canonical_index, trusted_media, digest
        media_info = media_info or {}
        for d in item.get('depends_on', []):
            source = b['items'][canonical_index(b['items'], d)]
            record = media_info.get(str(source['index']))
            try:
                path = trusted_media(bdir, source, record)
            except ValueError as exc:
                raise ArgError(str(exc)) from exc
            rec = journal['jobs'].get(str(source['index'])) or {}
            if not source_ready(journal, rec) or record.get('job_id') != rec.get('job_id') or (rec.get('media_sha256') and rec['media_sha256'] != record.get('sha256')):
                raise ArgError(f"{item['id']}: media provenance differs from completed source job")
            try:
                actual = ffprobe(path)
            except OSError as exc:
                raise ArgError(f"{item['id']}: ffprobe unavailable; verified audio duration required") from exc
            if not actual or digest(actual) != digest(record.get('probe')):
                raise ArgError(f"{item['id']}: audio/media probe absent or stale")
            if source['kind'] == 'audio':
                duration = (actual.get('audio') or {}).get('duration')
                if not duration or not math.isfinite(duration) or duration <= 0 or duration > MAX_LIPSYNC_S:
                    raise ArgError(f"{item['id']}: lipsync audio must be <=15 s; refuse/split, never clamp")
                params['duration'] = int(math.ceil(duration))
    elif "duration" in params and item.get("media", {}).get("audio_references") and media_info:
        for d in item.get("depends_on", []):
            m = media_info.get(str(d)) or {}
            dur = ((m.get("probe") or {}).get("audio") or {}).get("duration")
            if dur:
                if not math.isfinite(dur) or dur <= 0 or dur > MAX_LIPSYNC_S:
                    raise ArgError(f"{item['id']}: lipsync audio >15 s/invalid; refuse/split, never clamp")
                params["duration"] = int(math.ceil(dur))
    cap = MAX_SPEECH_S.get(item['model'], MAX_LIPSYNC_S)
    if item.get('media', {}).get('audio_references') and params.get('duration', 0) > cap:
        raise ArgError(f"{item['id']}: lipsync duration >{cap} s; refuse/split")
    args = []
    if item.get("prompt"):
        if "prompt" not in names:
            raise ArgError(f"{item['id']}: {item['model']} takes no prompt")
        args += ["--prompt", item["prompt"]]
    for k, v in params.items():
        if k not in names:
            raise ArgError(f"{item['id']}: param {k!r} is not in the {item['model']} schema ({', '.join(sorted(names))})")
        enum = names[k].get("enum")
        if enum and isinstance(v, str) and v not in enum:
            raise ArgError(f"{item['id']}: {k}={v!r} not allowed for {item['model']} (allowed {enum})")
        if isinstance(v, (dict, list)):
            f = bdir / "args" / f"{item['id']}.{k}.json"
            write_json(f, v)
            args += [f"--{k}", f"@{f}"]
        elif isinstance(v, bool):
            args += [f"--{k}", "true" if v else "false"]
        else:
            args += [f"--{k}", str(v)]
    for k, v in (item.get("media") or {}).items():
        if k not in names or k not in MEDIA_PARAMS:
            raise ArgError(f"{item['id']}: media {k!r} is not accepted by {item['model']}")
        for ref in (v if isinstance(v, list) else [v]):
            val = _dep_job(b, journal, item, ref[1:]) if isinstance(ref, str) and ref.startswith("@") else ref
            if b.get('concept_bridge') and isinstance(ref, str) and ref.startswith('@'):
                from vif_assets import canonical_index, trusted_media
                dep = next(i for i in b['items'] if i['id'] == ref[1:] or
                           (i.get('output_id') == item.get('output_id') and i['stage'] == ref[1:]))
                source = b['items'][canonical_index(b['items'], dep['index'])]
                try:
                    val = str(trusted_media(bdir, source, (media_info or {}).get(str(source['index']))))
                except ValueError as exc:
                    raise ArgError(str(exc)) from exc
            if not val:
                raise ArgError(f"{item['id']}: media {ref} is not ready")
            args += ["--" + k.replace("_", "-"), str(val)]
    from provider_request import normalize_args
    try:
        return normalize_args(args, sch, bdir, item['id'])
    except (ValueError, OSError, TypeError) as exc:
        raise ArgError('provider argv normalization: ' + str(exc)) from exc


def final_request(b, bdir, item, args, sch, expected=None, *, attempt_id=None):
    from provider_request import validate
    return validate(item['model'], args, sch, b, item, bdir, expected=expected, attempt_id=attempt_id)


def create_checked(bdir, item, args, sch, binding, request_hash, *, attempt_id=None):
    """Single paid create site. Re-read the plan and recheck the *same* argv last."""
    check_send_binding(None, bdir, item, args, binding)
    current, _ = load_gen_batch(Path(bdir))
    actual = current['items'][item['index']]
    final_request(current, bdir, actual, args, sch, expected=request_hash, attempt_id=attempt_id)
    return run_cli(_CheckedCreate(['generate', 'create', actual['model'], *args, '--json']), timeout=CREATE_TIMEOUT_S)


def quote(model, args) -> float | None:
    code, out, err = run_cli(["generate", "cost", model, *args, "--json"])
    d = _json(out) if code == 0 else None
    c = d.get("credits") if isinstance(d, dict) else None
    return float(c) if type(c) in (int, float) and math.isfinite(c) and c > 0 else None


def parse_create(code, out, err):
    """('job', id, status) | ('rejected', reason) | ('unknown', reason)."""
    d = _json(out)
    ids, status = [], None
    rows = d if isinstance(d, list) else ([d] if isinstance(d, dict) else [])
    if isinstance(d, dict) and isinstance(d.get("jobs"), list):
        rows = d["jobs"]
    for r in rows:
        if isinstance(r, str) and UUID_RE.fullmatch(r):
            ids.append(r)
        elif isinstance(r, dict):
            for k in ("id", "job_id"):
                if isinstance(r.get(k), str) and UUID_RE.fullmatch(r[k]):
                    ids.append(r[k]); status = status or r.get("status"); break
            for x in r.get("job_ids") or r.get("ids") or []:
                if isinstance(x, str) and UUID_RE.fullmatch(x):
                    ids.append(x)
    ids = list(dict.fromkeys(ids))
    if code == 0 and len(ids) == 1:
        return "job", ids[0], STATUS_MAP.get(str(status or "queued").lower(), "queued")
    if code not in (0, None) and not ids and not UUID_RE.search((out or "") + (err or "")) and PRE_CREATION.search(err or out or ""):
        return "rejected", (err or out).strip()[:300]
    if len(ids) > 1:
        return "unknown", f"create returned {len(ids)} job ids {ids}; reconcile manually"
    hint = UUID_RE.findall((out or "") + (err or ""))
    return "unknown", f"exit {code}; unparsed create output{' (ids seen: ' + ', '.join(hint) + ')' if hint else ''}: {((err or '') + (out or '')).strip()[:200]}"


# ---------------- outcome bookkeeping ----------------

def _apply_outcome(state, journal, valid, index, aid, key, outcome):
    if outcome[0] == "job":
        row = {"index": index, "job_id": outcome[1], "status": outcome[2]}
    elif outcome[0] == "rejected":
        row = {"index": index, "status": "submission_failed", "error": outcome[1]}
    else:
        row = {"index": index, "status": "unknown", "error": outcome[1]}
    J.merge_rows(journal, [row], valid, for_attempt=aid)
    rec = journal["jobs"][str(index)]
    if key:
        if outcome[0] == "job" and rec.get("job_id") == outcome[1]:
            L.commit(state, key, outcome[1])
        elif outcome[0] == "rejected" and rec["status"] == "submission_failed":
            L.release(state, key, "pre-creation error: " + outcome[1][:120])
        else:
            L.mark_unknown(state, key, str(outcome[1])[:200])
    return rec


def _raw_path(bdir, aid, index):
    return bdir / "raw-cli" / f"{aid}-{index}.json"


# ---------------- submit ----------------

def copy_gate(batch, bdir):
    from lesson_speech import validate as validate_speech
    try:
        speech_outputs = read_json(Path(bdir) / 'outputs.json', [])
        for item in batch.get('items', []):
            output = next((o for o in speech_outputs if o.get('id') == item.get('output_id')), None)
            validate_speech(item, output)
            if item.get('prompt_spec'):
                from lesson_models import validate_references
                validate_references(item)
    except (ValueError, OSError, KeyError) as exc:
        raise ArgError('speech copy/identity gate: ' + str(exc)) from exc
    if lesson_plan(batch):
        from lesson_models import validate
        try:validate(batch)
        except (ValueError,OSError,KeyError) as exc:raise ArgError(str(exc)) from exc
        return
    if batch.get('kind') != 'vif_gen':
        return
    from vif_copycheck import gate_batch
    try:
        outputs = read_json(Path(bdir) / 'outputs.json', [])
        gate_batch(batch, outputs)
        if batch.get('concept_bridge'):
            from vif_audit import audit_outputs
            audit = audit_outputs(outputs, batch['items'])
            if audit['conflicts']:
                raise ValueError('; '.join(audit['conflicts']))
    except ValueError as exc:
        raise ArgError('copy/audit gate: ' + str(exc)) from exc


def send_binding(batch, bdir, item, args):
    """Bind actual request strings/files, not merely the in-memory planner dialogue."""
    from vif_assets import digest, file_hash
    if item.get('prompt_spec'):
        from video_prompts import validate_api_contract
        validate_api_contract(item)
        actual={}
        for flag,value in zip(args[::2],args[1::2]):
            name=flag.removeprefix('--').replace('-','_')
            if name in MEDIA_PARAMS or name=='prompt':continue
            if name in actual:raise ArgError('duplicate API parameter in sent request')
            actual[name]=read_json(Path(value[1:])) if value.startswith('@') else _scalar(value)
        if actual!=item['params']:raise ArgError('sent API params differ from compiled video contract')
    values = []
    for n in range(0, len(args), 2):
        flag, value = args[n:n + 2]
        if flag == '--dialogue':
            if not value.startswith('@') or read_json(Path(value[1:])) != item.get('params', {}).get('dialogue'):
                raise ArgError('sent dialogue hash differs from checked copy')
        if flag == '--prompt' and value != item.get('prompt'):
            raise ArgError('sent prompt differs from checked stage')
        path = Path(value[1:] if value.startswith('@') else value)
        try:
            is_file = path.is_file()
        except (OSError, ValueError):
            is_file = False
        values.append((flag, value, file_hash(path) if is_file else None))
    from provider_request import expand
    nested_files={}
    for value in args[1::2]:
        expanded=expand(value,nested_files)
        def visit(v):
            if isinstance(v,list):
                for child in v:visit(child)
            elif isinstance(v,dict):
                for child in v.values():visit(child)
            elif isinstance(v,str):
                try:
                    p=Path(v)
                    if p.is_file():nested_files[str(p.resolve())]=file_hash(p)
                except (OSError,ValueError):pass
        visit(expanded)
    # Keep the planner's source @files bound even when transport normalization
    # has inlined their contents or materialized one canonical JSON layer.
    for value in (item.get('prompt'), item.get('params',{})):
        visit(expand(value,nested_files))
    outputs = read_json(Path(bdir) / 'outputs.json', []) if batch.get('kind') == 'vif_gen' else None
    return digest({'batch': batch, 'outputs': outputs, 'request': values, 'nested_files':nested_files})


def _scalar(value):
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            if parsed is None or isinstance(parsed, (bool, int, float)):
                return parsed
        except ValueError:
            pass
    return value


def _media_identity(value, media_info=None, bdir=None):
    if isinstance(value, dict):
        return {k: value[k] for k in ('sha256', 'job_id') if value.get(k)}
    path = Path(str(value))
    try:
        if path.is_file():
            identity = {'sha256': _sha(path)}
            for record in (media_info or {}).values():
                if bdir and (Path(bdir) / record['path']).resolve() == path.resolve():
                    identity['job_id'] = record.get('job_id')
            return identity
    except (OSError, ValueError):
        pass
    return {'job_id': str(value)} if UUID_RE.fullmatch(str(value)) else {}


def request_fingerprint(model, args, media_info=None, bdir=None):
    """Persist canonical actual sent params and media content/source identity before create."""
    params = {}
    for n in range(0, len(args), 2):
        flag, value = args[n:n+2]
        name = flag[2:].replace('-', '_')
        if name in MEDIA_PARAMS:
            params.setdefault(name, []).append(_media_identity(value, media_info, bdir))
        else:
            if value.startswith('@'):
                value = read_json(Path(value[1:]))
            value = ' '.join(value.split()) if name == 'prompt' else _scalar(value)
            params[name] = value
    return {'model': model, 'params': params}


def candidate_matches(candidate, expected):
    from vif_assets import digest
    if not expected or candidate.get('job_type') != expected.get('model') or not isinstance(candidate.get('params'), dict):
        return False
    params = {k.replace('-', '_'): v for k, v in candidate['params'].items()}
    if set(params) != set(expected['params']):
        return False
    for k, value in expected['params'].items():
        actual = params[k]
        if k in MEDIA_PARAMS:
            actual = actual if isinstance(actual, list) else [actual]
            if len(actual) != len(value):
                return False
            for want, got in zip(value, actual):
                got = _media_identity(got)
                common = [f for f in ('sha256', 'job_id') if want.get(f) and got.get(f)]
                if not common or any(want[f] != got[f] for f in common):
                    return False
        elif digest(' '.join(str(actual).split()) if k == 'prompt' else _scalar(actual)) != digest(value):
            return False
    return True


def selected_indexes(b, bdir, indexes=None, phase=None, outputs=None):
    selected = {it['index'] for it in b['items']}
    if indexes is not None:
        if set(indexes) - selected:
            raise ArgError('index outside batch')
        selected &= set(indexes)
    if phase or outputs:
        rows = read_json(Path(bdir) / 'outputs.json', [])
        ids = {o['id'] for o in rows if not phase or o.get('label') == phase}
        if outputs:
            wanted = set(outputs.split(',') if isinstance(outputs, str) else outputs)
            if wanted - {o['id'] for o in rows}:
                raise ArgError('output outside batch')
            ids &= wanted
        if not ids:
            raise ArgError('phase/output selection is empty')
        selected &= {it['index'] for it in b['items'] if it.get('output_id') in ids}
    if not selected:
        raise ArgError('empty index selection')
    return selected


def dependency_review_plan(bdir,items):
    """Visible before the first paid wave; technical phase QA is not human consent."""
    if not any(it.get('depends_on') for it in items):return None
    return dict(required=True,reviewer='max',when='After wait/fetch, before sending dependent lipsync/i2v stages',
                command=f'python vif.py review-media --batch "{bdir}" --index INDEXES --reviewer max --evidence "Max reviewed these files and permits identity reuse"',
                binding='verified own_generated job + SHA; technical phase_gate does not approve identity')


def review_media(bdir,indexes,reviewer,evidence):
    """Explicit human decision, atomic across selected fetched files. Never invoked by fetch."""
    from core import unattended
    import refs
    if unattended() or reviewer!='max' or not isinstance(evidence,str) or not evidence.strip():
        raise ArgError('review-media requires Max decision and evidence; unattended refused')
    bdir=Path(bdir)
    with state_lock(bdir):
        b,_=load_gen_batch(bdir);journal=J.load_jobs(bdir,_mini(b))
        selected=selected_indexes(b,bdir,indexes)
        media=read_json(bdir/'media.json',{}) or {};approved=[]
        for index in sorted(selected):
            item=b['items'][index];record=media.get(str(index)) or {}
            path=verify_source(bdir,item,record,journal)
            if record.get('rights')!='own_generated' or record.get('provenance')!='verified executor job '+record['job_id']:
                raise ArgError('review-media requires a verified own_generated executor result')
            declaration=dict(reviewer=reviewer,evidence=evidence.strip(),reviewed_at=now_iso(),sha256=_sha(path),
                             job_id=record['job_id'],source='own:generated:'+b['batch_id']+':'+record['job_id'],
                             roles_by='human',allowed_roles=['identity'])
            refs.check_file_identity(path,declaration=declaration)
            record['identity_approval']=declaration;approved.append(index)
        write_json(bdir/'media.json',media)
    return dict(approved=approved,reviewer=reviewer)


def phase_gate(b, bdir, journal, media, item, override=False, note=None):
    if not b.get('concept_bridge'):
        return
    rows = read_json(Path(bdir) / 'outputs.json', [])
    current = next(o for o in rows if o['id'] == item['output_id'])
    previous = rows[:rows.index(current)]
    if override:
        if not note or not note.strip():
            raise ArgError('--override-order requires --note')
        return
    from vif_assets import canonical_index, digest
    for output in previous:
        sources = {}
        for source in [i for i in b['items'] if i.get('output_id') == output['id']]:
            source = b['items'][canonical_index(b['items'], source['index'])]
            try:
                record = media.get(str(source['index']))
                verify_source(bdir, source, record, journal)
                sources[str(source['index'])] = dict(job_id=record['job_id'], sha256=record['sha256'])
            except (ArgError, ValueError) as exc:
                raise PhaseError(f"phase {current['label']} refused: finish/fetch {output['label']} first: {exc}") from exc
        rd = Path(bdir) / 'renders' / output['id']
        qa = read_json(rd / 'qa.json', {}) or {}
        tl = read_json(rd / 'timeline.json', {}) or {}
        video = rd / (output['id'] + '.mp4')
        if (any(qa.get('states', {}).get(k) != 'PASS' for k in ('technical', 'copy', 'text'))
                or not video.is_file() or qa.get('video_sha256') != _sha(video)
                or qa.get('timeline_sha256') != digest(tl) or tl.get('preflight')
                or tl.get('concept_output') != output or qa.get('sources_sha256') != digest(sources)):
            raise PhaseError(f"phase {current['label']} refused: {output['label']} requires current fetched render + technical/copy/text PASS")


def reconcile_orphans(bdir, state, b):
    if not (Path(state) / 'ledger' / 'ledger.json').exists():
        return []
    with state_lock(Path(bdir)):
        journal = J.load_jobs(Path(bdir), _mini(b))
        keys = {a.get('ledger_key') for r in journal['jobs'].values() for a in r.get('attempts', [])}
        return L.reconcile_orphans(state, b['batch_id'], keys)


def check_send_binding(batch, bdir, item, args, expected):
    current, _ = load_gen_batch(Path(bdir))
    copy_gate(current, bdir)
    if send_binding(current, bdir, current['items'][item['index']], args) != expected:
        raise ArgError('sent request binding differs from checked/quoted request; re-plan')


def submittable(b, kind, bdir, state):
    journal = J.load_jobs(bdir, _mini(b))
    ev = _evidence(b, kind, bdir, state)
    J.freeze_conflicts(journal, ev)
    out = []
    for it in b["items"]:
        if b.get('concept_bridge') and it.get('reuse_of') is not None:
            continue
        if J.attempt_allowed(journal["jobs"].get(str(it["index"])), ev[it["index"]]) is None and deps_ready(b, journal, it):
            out.append(it)
    return out, journal


def lesson_plan(batch):
    """A lesson-adapter plan, recognised by fields the plan hash binds (`bound_media`, `prompt_spec`) as well as by its flags, so
    deleting `lesson_adapter` from batch.json cannot switch off the amount consent, the fresh-quote cap or the lesson validation."""
    return bool(batch.get('lesson_adapter') or str(batch.get('batch_id', '')).startswith('LESSON-')
                or any(it.get('lesson_adapter') or it.get('bound_media') is not None or it.get('prompt_spec') for it in batch.get('items', [])))


def submit_batch(bdir, state, indexes=None, limit=None, log=print, phase=None, outputs=None, budget_name=None, override_order=False, note=None, confirm_credits=None) -> dict:
    bdir, state = Path(bdir), Path(state)
    if limit is not None and limit <= 0:
        raise ArgError('--limit must be positive')
    import meaning as _meaning  # Max 06.11.2026: исполнитель сам не отправляет партию без карточки смысла со ссылками на досье
    _meaning.require_sent(bdir)
    b, kind = load_gen_batch(bdir)
    copy_gate(b, bdir)
    if lesson_plan(b) and (type(confirm_credits) not in (int,float) or not math.isfinite(confirm_credits) or confirm_credits<=0 or not note or not note.strip()):
        raise L.BudgetError('lesson plan needs explicit Max go: --confirm-credits AMOUNT --note EVIDENCE')
    if override_order and (not note or not note.strip()):
        raise ArgError('--override-order requires --note')
    if b.get('concept_bridge') and b.get('dry'):
        raise ArgError('dry concept plan is preview-only; submit requires a queued plan')
    entry, budget = _queue_entry(state, b["batch_id"])
    if lesson_plan(b):
        budget=min(x for x in (budget,b.get('budget_credits'),confirm_credits) if x is not None)
    if entry and entry["status"] in ("over_budget", "cost_unknown"):
        raise L.BudgetError(f"{b['batch_id']} is {entry['status']} in the queue; re-plan with a larger budget_credits or fewer outputs")
    L.summary(state)   # no ledger -> BudgetError before anything else
    selection = selected_indexes(b, bdir, indexes, phase, outputs)
    try:
        reconcile_orphans(bdir, state, b)
    except TimeoutError:
        # Reconciliation needs the batch lock. Individual submissions still reserve
        # before trying that lock, and release their own unused hold on refusal.
        pass
    request_id = b.get("request_id") or (entry or {}).get("request_id") or "standalone"
    valid = {it["index"] for it in b["items"]}
    media_info = read_json(bdir / "media.json", {}) or {}
    todo, journal = submittable(b, kind, bdir, state)
    todo = [it for it in todo if it["index"] in selection]
    if limit is not None:
        todo = todo[:limit]
    rep = {"submitted": [], "rejected": [], "unknown": [], "arg_errors": [], "refused": []}
    prepared = {}
    if b.get('concept_bridge'):
        for it in todo:
            phase_gate(b, bdir, journal, media_info, it, override_order, note)
    for it in todo:
        try:
            sch = schema(state, it["model"])
            args = build_args(b, bdir, journal, it, sch, media_info)
        except ArgError as e:
            rep["arg_errors"].append(str(e)); log(f"[{it['index']}] {it['id']}: NOT submitted: {e}")
            continue
        binding = send_binding(b, bdir, it, args)
        q = quote(it["model"], args)
        check_send_binding(b, bdir, it, args, binding)
        prepared[it['index']] = (sch, args, binding, q, None)
    if lesson_plan(b):
        if any(q is None for _,_,_,q,_ in prepared.values()):raise L.BudgetError('fresh quote unknown')
        if sum(max(q,b['items'][i].get('est_credits') or 0) for i,(_,_,_,q,_) in prepared.items())>budget:
            raise L.BudgetError('fresh quote exceeds confirmed amount; new go required')
        write_json(bdir/'consent.json',dict(amount=budget,evidence=note,batch_sha256=__import__('lesson_models').digest(b),at=now_iso()))
    if b.get('concept_bridge'):
        remaining = [it for it in b['items'] if it.get('reuse_of') is None and
                     not (journal['jobs'].get(str(it['index'])) or {}).get('job_id') and
                     (journal['jobs'].get(str(it['index'])) or {}).get('status') not in ('unknown', 'submitting')]
        if any(it.get('est_credits') is None for it in remaining):
            raise L.BudgetError('remaining concept cost unknown')
        if any(q is None for _, _, _, q, _ in prepared.values()):
            raise L.BudgetError('fresh quote unknown')
        projected = sum(max(prepared[it['index']][3], it['est_credits']) if it['index'] in prepared else it['est_credits'] for it in remaining)
        budget_name = L.bind_budget(state, budget_name, request_id, budget, projected)
    for it in todo:
        if it['index'] not in prepared:
            continue
        sch, args, binding, q, request_hash = prepared[it['index']]
        request_hash = final_request(b, bdir, it, args, sch)
        hint = it.get('est_credits') if it.get('cost_source', 'hint') == 'hint' else None
        key = f"{b['batch_id']}#{it['index']}#{uuid.uuid4().hex[:8]}"
        with L.reservation_guard(state, key):
            L.reserve(state, key=key, request_id=request_id, batch_id=b['batch_id'], index=it['index'],
                      item_id=it['id'], model=it['model'], quote=q, hint=hint, request_budget=budget, budget_name=budget_name)
            entered = False
            attempted = False
            try:
                with state_lock(bdir):
                    entered = True
                    # The reservation lease protects the pre-attempt hold from orphan
                    # reconciliation; the batch lock serializes registration and create.
                    journal = J.load_jobs(bdir, _mini(b))
                    if b.get('concept_bridge'):
                        media_info = read_json(bdir / 'media.json', {}) or {}
                        phase_gate(b, bdir, journal, media_info, it, override_order, note)
                        if not deps_ready(b, journal, it):
                            raise ArgError('source blocked/disputed/not completed before create')
                        build_args(b, bdir, journal, it, sch, media_info)
                    check_send_binding(b, bdir, it, args, binding)
                    final_request(b, bdir, it, args, sch, expected=request_hash)
                    journal = J.load_jobs(bdir, _mini(b))
                    ev = _evidence(b, kind, bdir, state)
                    J.freeze_conflicts(journal, ev)
                    from copy import deepcopy
                    before_intent = deepcopy(journal)
                    refused, aid = J.register_attempt(journal, [it["index"]], ev)
                    if not aid:
                        L.release(state, key, f"attempt refused before the call: {refused}")
                        rep["refused"].append((it["index"], refused)); log(f"[{it['index']}] refused: {refused}")
                        continue
                    journal["jobs"][str(it["index"])]["attempts"][-1]["ledger_key"] = key
                    journal['jobs'][str(it['index'])]['attempts'][-1]['request_sha256'] = binding
                    journal['jobs'][str(it['index'])]['attempts'][-1]['request_fingerprint'] = request_fingerprint(it['model'], args, media_info, bdir)
                    if override_order:
                        journal['jobs'][str(it['index'])]['attempts'][-1]['order_override'] = {'note': note, 'at': now_iso()}
                    from vif_assets import digest
                    journal['jobs'][str(it['index'])]['attempts'][-1]['model_schema_sha256'] = digest(sch)
                    journal['jobs'][str(it['index'])]['attempts'][-1]['request_fingerprint_sha256'] = digest(journal['jobs'][str(it['index'])]['attempts'][-1]['request_fingerprint'])
                    J.save_jobs(bdir, journal, valid)
                    started = now_iso()
                    attempted = True
                    try:
                        code, out, err = create_checked(bdir, it, args, sch, binding, request_hash, attempt_id=aid)
                    except ArgError:
                        # The final validator refused before transport; no unknown send occurred.
                        attempted = False
                        J.save_jobs(bdir, before_intent, valid)
                        raise
                    write_json(_raw_path(bdir, aid, it["index"]), {"index": it["index"], "item": it["id"], "attempt": aid, "ledger_key": key,
                                                                   "model": it["model"], "args": args, "started": started, "finished": now_iso(),
                                                                   "exit": code, "stdout": out, "stderr": err})
                    if os.environ.get("VIF_TEST_CRASH_AFTER_RAW"):   # fault injection for tests only: die between raw save and merge
                        os._exit(9)
                    outcome = parse_create(code, out, err)
                    rec = _apply_outcome(state, journal, valid, it["index"], aid, key, outcome)
                    J.save_jobs(bdir, journal, valid)
            except TimeoutError as e:
                if entered:   # the lock was held: an attempt may exist or a call may have happened -> never release here
                    raise
                # No batch lock, attempt or call: release only our fresh reservation.
                L.release(state, key, 'batch locked before attempt/create; no call')
                rep["refused"].append((it["index"], "batch locked by another process")); log(f"[{it['index']}] refused: batch locked by another process")
                continue
            except (ArgError, ValueError):
                if not attempted:
                    L.release(state, key, 'request/source/order refused before create; no call')
                raise
        bucket = {"job": "submitted", "rejected": "rejected"}.get(outcome[0], "unknown")
        rep[bucket].append(it["index"])
        log(f"[{it['index']}] {it['id']} {it['model']}: {rec['status']}" + (f" job {rec['job_id']}" if rec.get("job_id") else "")
            + (f" ({outcome[1][:120]})" if outcome[0] != "job" else ""))
        if outcome[0] != 'job':
            break
    rep['pending'] = []
    for i in sorted(selection):
        rec = journal['jobs'].get(str(i)) or {}
        if rec.get('status') == 'unknown' and i not in rep['unknown']:
            rep['unknown'].append(i)
        elif rec.get('blocked') or rec.get('job_id') in journal.get('disputed_jobs', []):
            rep['refused'].append((i, 'blocked/disputed'))
        elif not rec.get('job_id') and b['items'][i].get('reuse_of') is None:
            from vif_assets import canonical_index
            deps = [journal['jobs'].get(str(canonical_index(b['items'], d) if b.get('concept_bridge') else d)) or {}
                    for d in b['items'][i].get('depends_on', [])]
            if any(d.get('blocked') or d.get('status') in ('unknown', 'submitting') or
                   d.get('job_id') in journal.get('disputed_jobs', []) for d in deps):
                rep['refused'].append((i, 'blocked/disputed/unknown dependency'))
            else:
                rep['pending'].append(i)
    if rep["submitted"]:
        _set_queue_status(state, b["batch_id"], "running")
    return rep


# ---------------- wait ----------------

def _waiting(journal):
    return [(int(k), r["job_id"]) for k, r in journal["jobs"].items() if r["status"] in J.WAITING and r.get("job_id") and not r.get("blocked") and r["job_id"] not in journal.get("disputed_jobs", [])]


def wait_batch(bdir, state, timeout_s=600, interval_s=5, log=print, indexes=None, phase=None, outputs=None) -> dict:
    bdir = Path(bdir)
    b, kind = load_gen_batch(bdir)
    valid = {it["index"] for it in b["items"]}
    selection = selected_indexes(b, bdir, indexes, phase, outputs)
    from vif_assets import canonical_index
    selected = {canonical_index(b['items'], i) if b.get('concept_bridge') else i for i in selection}
    if not b.get('concept_bridge') and indexes is None and phase is None and outputs is None:
        # Legacy wait follows the submitted wave, before its next DAG stage exists.
        # Explicit phase/index selection always requires every requested stage.
        existing = {int(k) for k in J.load_jobs(bdir, _mini(b))['jobs']}
        if existing:
            selected &= existing
    deadline = time.monotonic() + timeout_s
    errors = {}
    while True:
        journal = J.load_jobs(bdir, _mini(b))
        waiting = [(i, job) for i, job in _waiting(journal) if i in selected]
        if not waiting:
            break
        rows = []
        for idx, job in waiting:
            code, out, err = run_cli(["generate", "get", job, "--json"])
            d = _json(out) if code == 0 else None
            if not isinstance(d, dict) or d.get("id") != job:
                errors[idx] = (err or out or "").strip()[:200]
                continue
            st = STATUS_MAP.get(str(d.get("status", "")).lower(), "in_progress")
            rows.append({"index": idx, "job_id": job, "status": st, "url": d.get("result_url"), "error": d.get("error")})
        if rows:
            with state_lock(bdir):
                journal = J.load_jobs(bdir, _mini(b))
                J.merge_rows(journal, rows, valid)
                J.save_jobs(bdir, journal, valid)
        if time.monotonic() >= deadline:
            break
        if any(i in selected for i, _ in _waiting(J.load_jobs(bdir, _mini(b)))):
            time.sleep(interval_s)
    journal = J.load_jobs(bdir, _mini(b))
    st = {s: sorted(int(k) for k, r in journal["jobs"].items() if r["status"] == s) for s in ("completed", "failed")}
    st['completed'] = [i for i in st['completed'] if i in selected]
    st['failed'] = [i for i in st['failed'] if i in selected]
    st['unknown'] = sorted(i for i in selected if (journal['jobs'].get(str(i)) or {}).get('status') in ('unknown', 'submitting'))
    st['rejected'] = sorted(i for i in selected if (journal['jobs'].get(str(i)) or {}).get('status') == 'submission_failed')
    st['blocked'] = sorted(i for i in selected if (journal['jobs'].get(str(i)) or {}).get('blocked') or
                           (journal['jobs'].get(str(i)) or {}).get('job_id') in journal.get('disputed_jobs', []))
    st["waiting"] = [i for i, _ in _waiting(journal) if i in selected]
    st['errors'] = errors
    st['incomplete'] = sorted(i for i in selected if not source_ready(journal, journal['jobs'].get(str(i))))
    expected = sum(it.get('reuse_of') is None for it in b['items']) if b.get('concept_bridge') else len(b['items'])
    if b.get('concept_bridge'):
        from vif_assets import canonical_index
        st['reused'] = [it['index'] for it in b['items'] if it.get('reuse_of') is not None and
                        (journal['jobs'].get(str(canonical_index(b['items'], it['index']))) or {}).get('status') == 'completed']
    if not _waiting(journal) and sum(r["status"] in ("completed", "failed") for r in journal["jobs"].values()) == expected:
        _set_queue_status(state, b["batch_id"], "generated")
    return st


# ---------------- recover ----------------

def _ts(text):
    try:
        t = dt.datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def _item_text(it):
    if it.get("prompt"):
        return " ".join(it["prompt"].split())
    dlg = (it.get("params") or {}).get("dialogue") or []
    return " ".join(str(dlg[0].get("text", "")).split()) if dlg else ""


def _job_text(j):
    p = j.get("params") or {}
    if p.get("prompt"):
        return " ".join(str(p["prompt"]).split())
    dlg = p.get("dialogue") or []
    return " ".join(str(dlg[0].get("text", "")).split()) if dlg and isinstance(dlg[0], dict) else ""


def recover_batch(bdir, state, adopt=False, log=print) -> dict:
    bdir, state = Path(bdir), Path(state)
    b, kind = load_gen_batch(bdir)
    valid = {it["index"] for it in b["items"]}
    rep = {"merged_raw": [], "marked_unknown": [], "candidates": {}, "adopted": []}
    with state_lock(bdir):
        journal = J.load_jobs(bdir, _mini(b))
        for k, rec in list(journal["jobs"].items()):
            att = J._open_attempt(rec)
            if rec["status"] != J.SUBMITTING or not att:
                continue
            idx, key = int(k), att.get("ledger_key")
            raw = read_json(_raw_path(bdir, att["id"], idx))
            if raw:
                outcome = parse_create(raw.get("exit"), raw.get("stdout"), raw.get("stderr"))
                _apply_outcome(state, journal, valid, idx, att["id"], key, outcome)
                rep["merged_raw"].append(idx)
            else:
                _apply_outcome(state, journal, valid, idx, att["id"], key, ("unknown", "process ended before the service response was saved"))
                rep["marked_unknown"].append(idx)
        J.save_jobs(bdir, journal, valid)
    owned = {job for r in journal['jobs'].values() for job in
             [r.get('job_id'), *(a.get('job_id') for a in r.get('attempts', []))] if job}
    owned.update(journal.get('disputed_jobs', []))
    unknown = [(int(k), r) for k, r in journal["jobs"].items() if r["status"] == "unknown" and not r.get("job_id") and not r.get("blocked")]
    listing = None
    for idx, rec in unknown:
        it = b["items"][idx]
        if listing is None:
            code, out, err = run_cli(["generate", "list", "--size", "50", "--json"])
            listing = _json(out) if code == 0 else []
            listing = listing if isinstance(listing, list) else []
        at = _ts((rec.get("attempts") or [{}])[-1].get("at") or rec.get("submitted_at"))
        cands = []
        for j in listing:
            if not isinstance(j, dict): continue
            t = _ts(j.get("created_at"))
            if (j.get("job_type") == it["model"] and j.get("id") not in owned and _job_text(j) == _item_text(it) and at and t
                    and at - dt.timedelta(minutes=2) <= t <= at + dt.timedelta(minutes=30)):
                cands.append({"job_id": j["id"], "status": j.get("status"), "created_at": j.get("created_at")})
        rep["candidates"][idx] = cands
        log(f"[{idx}] {it['id']}: unknown outcome, {len(cands)} candidate job(s) with the same model+prompt in the attempt window: "
            + ", ".join(c["job_id"] for c in cands))
        exact = []
        att = (rec.get('attempts') or [{}])[-1]
        from vif_assets import digest
        expected = att.get('request_fingerprint')
        if expected and digest(expected) != att.get('request_fingerprint_sha256'):
            expected = None
        for c in cands:
            if not adopt:
                continue
            code, out, err = run_cli(['generate', 'get', c['job_id'], '--json'])
            detail = _json(out) if code == 0 else None
            c['exact_request'] = bool(isinstance(detail, dict) and detail.get('id') == c['job_id'] and
                                      candidate_matches(detail, expected))
            if c['exact_request']:
                exact.append(detail)
        if adopt and len(exact) == 1:
            c = exact[0]
            status = STATUS_MAP.get(str(c.get('status')).lower())
            if status is None or (status == 'completed' and not J.valid_url(c.get('result_url'))):
                log(f'[{idx}] candidate has no valid terminal result/pollable status; not adopted')
                continue
            with state_lock(bdir):
                journal = J.load_jobs(bdir, _mini(b))
                latest = journal['jobs'].get(str(idx)) or {}
                if latest.get('blocked') or latest.get('job_id') or latest.get('status') != 'unknown' or c['id'] in journal.get('disputed_jobs', []):
                    continue
                merge = J.merge_rows(journal, [{'index': idx, 'job_id': c['id'], 'status': status,
                                                'url': c.get('result_url'), 'error': c.get('error')}], valid)
                restored = journal['jobs'][str(idx)]
                if not merge['merged'] or restored.get('status') != status or restored.get('job_id') != c['id']:
                    continue
                key = att.get('ledger_key')
                if key:
                    L.commit(state, key, c['id'])
                # Persist proof in the same journal save, so replay can verify the same identity.
                restored['attempts'][-1]['adopted_job_id'] = c['id']
                J.save_jobs(bdir, journal, valid)
                owned.add(c['id'])
            rep['adopted'].append(idx)
            log(f"[{idx}] adopted job {c['id']} (full recorded request fingerprint)")
        elif adopt:
            log(f'[{idx}] {len(exact)} proven exact candidates: not adopted automatically')
    return rep


def release_index(bdir, state, index, note) -> list:
    """Human-proven absence of a job: journal release (jobs.py rules) + ledger release of that attempt's reservation."""
    bdir = Path(bdir)
    b, kind = load_gen_batch(bdir)
    valid = {it["index"] for it in b["items"]}
    with state_lock(bdir):
        journal = J.load_jobs(bdir, _mini(b))
        key = ((journal["jobs"].get(str(index)) or {}).get("attempts") or [{}])[-1].get("ledger_key")
        refused = J.release(journal, [index], note, _evidence(b, kind, bdir, state))
        if refused:
            return refused
        J.save_jobs(bdir, journal, valid)
    if key:
        L.release(state, key, "human-proven absence: " + note)
    return []


# ---------------- fetch ----------------

def ffprobe(path) -> dict | None:
    from anim import ensure_ffmpeg
    ensure_ffmpeg()  # агент без ffmpeg на PATH иначе теряет готовый результат с WinError 2 (04.11.2026)
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,format_name:stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt,sample_rate,channels,duration",
                        "-of", "json", str(path)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    d = _json(r.stdout) if r.returncode == 0 else None
    if not isinstance(d, dict) or not d.get("streams"):
        return None
    out = {"format": (d.get("format") or {}).get("format_name"), "duration": float((d.get("format") or {}).get("duration") or 0) or None}
    for s in d["streams"]:
        if s.get("codec_type") == "video" and "video" not in out:
            fr = s.get("r_frame_rate", "0/1").split("/")
            out["video"] = {"codec": s.get("codec_name"), "width": s.get("width"), "height": s.get("height"), "pix_fmt": s.get("pix_fmt"),
                            "fps": round(float(fr[0]) / float(fr[1]), 3) if len(fr) == 2 and float(fr[1]) else None}
        if s.get("codec_type") == "audio" and "audio" not in out:
            out["audio"] = {"codec": s.get("codec_name"), "sample_rate": int(s.get("sample_rate") or 0), "channels": s.get("channels"),
                            "duration": float(s.get("duration") or out["duration"] or 0) or None}
    return out


def decodes(path) -> tuple[bool, str]:
    from anim import ensure_ffmpeg
    ensure_ffmpeg()
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0", "-f", "null", "-"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.returncode == 0 and not r.stderr.strip(), r.stderr.strip()[:300]


def _https_download(url, dest):
    import urllib.request
    if not url.startswith("https://"):
        raise ValueError("only https result urls are downloaded")
    with urllib.request.urlopen(url, timeout=180) as resp, open(dest, "wb") as fh:
        shutil.copyfileobj(resp, fh)


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_batch(bdir, download=None, log=print, state=None, indexes=None, phase=None, outputs=None) -> dict:
    bdir = Path(bdir)
    b, kind = load_gen_batch(bdir)
    if kind != "video":
        raise ArgError("static batches are fetched by the static pipeline: factory.py results + ingest (vif.py fetch does this)")
    download = download or _https_download
    journal = J.load_jobs(bdir, _mini(b))
    media = read_json(bdir / "media.json", {}) or {}
    selection = selected_indexes(b, bdir, indexes, phase, outputs)
    rep = {"fetched": 0, "kept": 0, "rejected": [], 'missing': []}
    if lesson_plan(b):rep['static_sources']=[]
    def register_edit(it,have):
        if lesson_plan(b) and it['kind']=='image' and it.get('source'):
            if state is None:raise ArgError('state required to register edited static')
            from lessons_static import materialize_edit
            rep['static_sources'].append(materialize_edit(b,bdir,it,have,state))
    (bdir / "media").mkdir(exist_ok=True)
    for it in b['items']:
        if it['index'] not in selection:
            continue
        if b.get('concept_bridge') and it.get('reuse_of') is not None:
            from vif_assets import canonical_index, trusted_media
            source = b['items'][canonical_index(b['items'], it['index'])]
            have = media.get(str(source['index']))
            if have:
                try:
                    verify_source(bdir, source, have, journal)
                    media[str(it['index'])] = dict(have, index=it['index'], id=it['id'], output_id=it['output_id'], stage=it['stage'], reused_from=source['id'])
                    write_json(bdir / 'media.json', media)
                    rep['kept'] += 1
                except (ValueError, ArgError) as exc:
                    rep['rejected'].append({'index': it['index'], 'why': str(exc)})
            else:
                rep['missing'].append(it['index'])
            continue
        rec = journal["jobs"].get(str(it["index"])) or {}
        if not source_ready(journal, rec) or not rec.get('url'):
            rep['missing'].append(it['index'])
            continue
        have = media.get(str(it['index']))
        if b.get('concept_bridge') and rec.get('media_sha256') and (not have or have.get('sha256') != rec['media_sha256']):
            rep['rejected'].append({'index': it['index'], 'why': 'media SHA differs from current source journal'})
            continue
        if have and have.get("job_id") == rec["job_id"] and (bdir / have["path"]).exists():
            if lesson_plan(b):
                if _sha(bdir/have['path'])!=have['sha256']:raise ArgError('lesson result SHA changed')
                record_media_hash(bdir,b,it,have)
                register_edit(it,have)
            if b.get('concept_bridge'):
                from vif_assets import trusted_media
                try:
                    verify_source(bdir, it, have, journal)
                except (ValueError, ArgError) as exc:
                    rep['rejected'].append({'index': it['index'], 'why': str(exc)})
                    continue
            if b.get('concept_bridge'):
                record_media_hash(bdir, b, it, have)
            rep["kept"] += 1
            continue
        m = re.search(r"\.([A-Za-z0-9]{2,4})(?:\?|$)", rec["url"].rsplit("/", 1)[-1])
        ext = m.group(1).lower() if m else {"image": "png", "audio": "mp3", "video": "mp4"}[it["kind"]]
        dest = bdir / "media" / f"{it['id']}.{rec['job_id'][:8]}.{ext}"
        part = dest.with_name(dest.name + ".part")
        try:
            download(rec["url"], part)
            probe = ffprobe(part)
            ok, why = decodes(part) if probe else (False, "ffprobe cannot read it")
            want = {"image": "video", "video": "video", "audio": "audio"}[it["kind"]]
            if not ok or not probe or want not in probe:
                raise ValueError(why or f"no {want} stream")
            os.replace(part, dest)
        except Exception as e:  # noqa: BLE001 - any download/verify problem rejects the file, never records it
            if part.exists():
                part.unlink()
            rep["rejected"].append({"index": it["index"], "id": it["id"], "why": str(e)[:200]})
            log(f"[{it['index']}] {it['id']}: rejected ({str(e)[:120]})")
            continue
        media[str(it["index"])] = {"index": it["index"], "id": it["id"], "output_id": it.get("output_id"), "stage": it.get("stage"), "kind": it["kind"],
                                   "job_id": rec["job_id"], "path": str(dest.relative_to(bdir)).replace("\\", "/"), "bytes": dest.stat().st_size,
                                   "sha256": _sha(dest), "probe": probe, "fetched_at": now_iso()}
        media[str(it['index'])].update(input_sha256=it.get('input_sha256'), rights='own_generated',
                                      provenance='verified executor job ' + rec['job_id'])
        if b.get('concept_bridge'):
            record_media_hash(bdir, b, it, media[str(it['index'])])
        rep["fetched"] += 1
        write_json(bdir / "media.json", media)
        if lesson_plan(b):
            record_media_hash(bdir,b,it,media[str(it['index'])])
            register_edit(it,media[str(it['index'])])
        if state is not None and b.get('concept_bridge'):
            from vif_assets import cache_verified
            cache_verified(state, bdir, it, media[str(it['index'])])
        log(f"[{it['index']}] {it['id']}: {dest.name} verified")
    return rep


def record_media_hash(bdir, batch, item, media):
    with state_lock(Path(bdir)):
        journal = J.load_jobs(Path(bdir), _mini(batch))
        rec = journal['jobs'].get(str(item['index'])) or {}
        if not source_ready(journal, rec) or rec.get('job_id') != media['job_id']:
            raise ArgError('source journal changed during fetch; refuse materialization')
        if rec.get('media_sha256') and rec['media_sha256'] != media['sha256']:
            raise ArgError('cannot replace immutable fetched source SHA')
        rec['media_sha256'] = media['sha256']
        J.save_jobs(Path(bdir), journal, {it['index'] for it in batch['items']})


def batch_status(bdir, state) -> dict:
    bdir = Path(bdir)
    b, kind = load_gen_batch(bdir)
    journal = J.load_jobs(bdir, _mini(b))
    reconcile_orphans(bdir, state, b)
    ev = _evidence(b, kind, bdir, state)
    media = read_json(bdir / "media.json", {}) or {}
    rows = []
    for it in b["items"]:
        idx = it['index']
        reused = b.get('concept_bridge') and it.get('reuse_of') is not None
        if reused:
            from vif_assets import canonical_index
            idx = canonical_index(b['items'], idx)
        rec = journal["jobs"].get(str(idx)) or {}
        allowed = J.attempt_allowed(rec or None, ev[it["index"]]) is None
        rows.append({"index": it["index"], "id": it["id"], "model": it["model"], "status": rec.get("status", "unsubmitted"),
                     "job_id": rec.get("job_id"), "blocked": rec.get("blocked"), "deps_ready": deps_ready(b, journal, it),
                     "submittable": not reused and allowed and deps_ready(b, journal, it), "fetched": str(idx) in media,
                     "est_credits": it.get("est_credits")})
    return {"batch_id": b["batch_id"], "kind": kind, "items": rows}
