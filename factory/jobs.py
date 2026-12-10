# -*- coding: utf-8 -*-
"""Job journal for a batch: what the MCP executor submitted to Higgsfield and what came back.

out/<batch>/jobs.json = {"batch_id", "updated", "attempt_seq", "jobs": {"<index>": {job_id, status, url, error, attempts, ...}},
                         "conflicts": [...], "disputed_jobs": [...], "merged_payloads": [sha256...]}

Money-safety rules (REVIEW-3 … REVIEW-8):
* `attempt` is registered BEFORE the executor calls the service and gets an id (a1, a2, …). The response for that call is merged with
  `--for-attempt <id>`; a response for a closed attempt is `stale` (except a completion of the job recorded on that attempt).
  A crash between the call and the merge leaves the index as `submitting` → unknown outcome, never resubmitted automatically.
* An attempt is allowed only when NOTHING suggests a job exists: no journal entry and no evidence in results.json / the registry
  (a registry record written by ingest for a missing result row counts as "never submitted"; any other unknown is an unknown outcome),
  or a `submission_failed` outcome recorded for the open attempt. Blocked, unknown, waiting, terminal, conflicting sources → refused.
* An unbound `submission_failed` (no --for-attempt) is `stale` in any envelope; one carrying a job id keeps the id on the index (recoverable).
* A terminal status is never changed by a later row. One job id belongs to exactly one index; disputed ids never move.
* When results.json and the registry disagree about an index, the index is frozen (`blocked`) whatever the journal says: no attempt,
  no release, no replacement of the materialized row. `--resolve <idx> --job <id> --note` is the recorded human decision that unfreezes it.
* Every journal write is validated as a whole (entries + unique job owners) before it hits the disk.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

try:
    from .core import EXIT_ARGS, EXIT_RESULTS, _batch, load_registry, now_iso, read_json, state_lock, write_json
except ImportError:  # CLI: factory/ is on sys.path
    from core import EXIT_ARGS, EXIT_RESULTS, _batch, load_registry, now_iso, read_json, state_lock, write_json

TERMINAL = {"completed", "failed"}
RESUBMITTABLE = {"submission_failed"}          # no job was created, safe to send again
WAITING = {"pending", "in_progress", "queued"}
SUBMITTING = "submitting"                      # attempt registered, service outcome not yet recorded
KNOWN = TERMINAL | RESUBMITTABLE | WAITING | {SUBMITTING, "unknown"}
JOB_RE = re.compile(r"^[0-9a-fA-F-]{8,64}$")
ATTEMPT_RE = re.compile(r"^a\d+$")
MAX_ATTEMPTS = 3
NO_RESULT_MARK = "no result"                   # ingest's error text for an index that had no result row


class JournalError(ValueError):
    pass


def valid_url(u) -> bool:
    if not isinstance(u, str) or not u or any(c.isspace() for c in u):
        return False
    p = urlsplit(u)
    return ((p.scheme == "https" and bool(p.hostname))
            or (p.scheme == "chatgpt" and p.netloc == "generated" and bool(re.fullmatch(r"/[0-9a-f-]{36}", p.path)))
            or (p.scheme == "external" and bool(re.fullmatch(r'[a-z][a-z0-9_-]{0,47}', p.netloc))
                and bool(re.fullmatch(r'/[0-9a-f]{64}', p.path)) and not p.query and not p.fragment))


# ---------------- journal io ----------------

def _validate_entry(key: str, rec, valid_indexes: set) -> None:
    if not key.isdigit() or str(int(key)) != key or int(key) not in valid_indexes:
        raise JournalError(f"jobs.json entry {key!r} is not a canonical index of this batch")
    if not isinstance(rec, dict):
        raise JournalError(f"jobs.json entry {key} is not an object")
    if rec.get("status") not in KNOWN:
        raise JournalError(f"jobs.json entry {key} has an unknown status {rec.get('status')!r}")
    job = rec.get("job_id")
    if job is not None and (not isinstance(job, str) or not JOB_RE.match(job)):
        raise JournalError(f"jobs.json entry {key} has an invalid job_id")
    if rec.get("status") == "completed" and not valid_url(rec.get("url")):
        raise JournalError(f"jobs.json entry {key} is completed without a valid https url")
    attempts = rec.get("attempts", [])
    if not isinstance(attempts, list) or any(not isinstance(x, dict) or not isinstance(x.get("at"), str)
                                             or not (x.get("outcome") is None or isinstance(x.get("outcome"), str))
                                             or not (x.get("id") is None or (isinstance(x.get("id"), str) and ATTEMPT_RE.match(x["id"])))
                                             for x in attempts):
        raise JournalError(f"jobs.json entry {key} has invalid attempts")


def validate_journal(journal: dict, valid_indexes: set) -> None:
    """Whole-journal check: every entry valid and every job id owned by exactly one index."""
    owners = {}
    for key, rec in journal["jobs"].items():
        _validate_entry(key, rec, valid_indexes)
        for job in {rec.get("job_id")} | {a.get("job_id") for a in rec.get("attempts", [])}:
            if not job:
                continue
            if owners.get(job, key) != key:
                raise JournalError(f"jobs.json: job {job} is recorded for indexes {owners[job]} and {key}; fix manually")
            owners[job] = key
    for field in ("conflicts", "disputed_jobs", "merged_payloads"):
        journal.setdefault(field, [])
        if not isinstance(journal[field], list):
            raise JournalError(f"jobs.json {field} is not a list")
    if type(journal.setdefault("attempt_seq", 0)) is not int:
        raise JournalError("jobs.json attempt_seq is not an integer")


def load_jobs(bdir: Path, batch: dict) -> dict:
    """Existing journal, validated, or a fresh one. An unreadable/foreign/corrupt journal is an error, never silently replaced."""
    path = bdir / "jobs.json"
    if not path.exists():
        return {"batch_id": batch["batch_id"], "updated": None, "attempt_seq": 0, "jobs": {}, "conflicts": [], "disputed_jobs": [], "merged_payloads": []}
    try:
        j = read_json(path)
    except (OSError, ValueError) as e:
        raise JournalError(f"jobs.json is unreadable ({e}); fix or move it, it is not replaced automatically")
    if not isinstance(j, dict) or not isinstance(j.get("jobs"), dict):
        raise JournalError("jobs.json has no 'jobs' object; fix or move it, it is not replaced automatically")
    if j.get("batch_id") != batch["batch_id"]:
        raise JournalError(f"jobs.json belongs to batch {j.get('batch_id')!r}, not {batch['batch_id']}")
    validate_journal(j, {it["index"] for it in batch["items"]})
    return j


def save_jobs(bdir: Path, journal: dict, valid_indexes: set) -> None:
    validate_journal(journal, valid_indexes)
    journal["updated"] = now_iso()
    write_json(bdir / "jobs.json", journal)


# ---------------- validation of incoming rows ----------------

def normalize_row(row, valid_indexes: set) -> tuple[dict | None, str | None]:
    """Row from generate_image_batch / jobs_wait output (or an already normalized one) → (row, None) or (None, reason)."""
    if not isinstance(row, dict):
        return None, "row is not an object"
    index = row.get("index")
    if type(index) is not int:
        return None, "index is not an integer"
    if index not in valid_indexes:
        return None, f"index {index} is not in this batch"
    status = row.get("status")
    if not isinstance(status, str) or not status:
        return None, f"index {index}: status missing"
    status = status if status in KNOWN else "unknown"
    job_id = row.get("job_id")
    if job_id is not None and (not isinstance(job_id, str) or not JOB_RE.match(job_id)):
        return None, f"index {index}: job_id is not an id"
    url = row.get("url") if row.get("url") is not None else row.get("result_url")
    if url is not None and not isinstance(url, str):
        return None, f"index {index}: url is not a string"
    error = row.get("error")
    if error is not None and not isinstance(error, str):
        error = json.dumps(error, ensure_ascii=False)
    if status == "completed" and not valid_url(url):
        status, error = "unknown", (error or "") + " completed without a valid https result_url"
    if status in WAITING and not job_id:
        status = "unknown"
    if status == SUBMITTING:
        status = "unknown"
    return {"index": index, "job_id": job_id, "status": status, "url": url if status == "completed" else None, "error": error}, None


def extract_rows(payload) -> tuple[list, bool]:
    """Raw MCP tool output ({"jobs":[...]}) or a plain list of rows → (rows, is_submission_response)."""
    if isinstance(payload, dict) and isinstance(payload.get("jobs"), list):
        rows = payload["jobs"]
    elif isinstance(payload, list):
        rows = payload
    else:
        raise JournalError("merge file must be the raw tool output ({\"jobs\": [...]}) or a list of rows")
    is_submission = (isinstance(payload, dict) and ("submitted_count" in payload or "failed_count" in payload)) or \
        any(isinstance(r, dict) and r.get("status") == "submission_failed" for r in rows)
    return rows, is_submission


def canonical_digest(payload) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()


# ---------------- legacy evidence ----------------

def legacy_state(item: dict, registry_rec: dict | None, results_row: dict | None) -> dict:
    """{status, job, url, jobs} from results.json + registry. Disagreeing job ids → conflict."""
    reg = registry_rec or {}
    res = results_row or {}
    r_status, r_job, r_url = reg.get("status"), reg.get("job_id"), reg.get("url")
    s_status, s_job, s_url = res.get("status"), res.get("job_id"), res.get("url")
    if not r_status and not s_status:
        return {"status": "unsubmitted", "job": None, "url": None, "jobs": []}
    if r_job and s_job and r_job != s_job:
        return {"status": "conflict", "job": None, "url": None, "jobs": [r_job, s_job]}
    job = r_job or s_job
    jobs = [job] if job else []
    for status, url in ((r_status, r_url), (s_status, s_url)):
        if status == "completed" and valid_url(url):
            return {"status": "completed", "job": job, "url": url, "jobs": jobs}
    if "failed" in (r_status, s_status):
        return {"status": "failed", "job": job, "url": None, "jobs": jobs}
    if any(s in WAITING for s in (r_status, s_status)) and job:
        return {"status": "waiting", "job": job, "url": None, "jobs": jobs}
    if not job and not s_status and r_status == "unknown" and reg.get("never_submitted") is True:
        # ingest's own provenance flag for "this index had no result row": nothing was ever submitted (a text marker can be spoofed)
        return {"status": "unsubmitted", "job": None, "url": None, "jobs": []}
    # any other unknown (imported outcome, timed-out submission, crash) is an unknown outcome: blocked until reconciled
    return {"status": "unknown", "job": job, "url": None, "jobs": jobs}


def evidence_map(batch: dict, registry_items: dict | None, results_rows: list | None) -> dict:
    res = {r["index"]: r for r in (results_rows or []) if isinstance(r, dict) and type(r.get("index")) is int}
    return {it["index"]: legacy_state(it, (registry_items or {}).get(it["id"]), res.get(it["index"])) for it in batch["items"]}


def _resolved(cur, ev) -> bool:
    """A human already chose one side of this conflict (`--resolve`) and no job outside that decision has appeared since."""
    if not (cur and cur.get("resolved_job")):
        return False
    decided = set(cur.get("resolved_against", [])) | {cur["resolved_job"]}
    return set(ev.get("jobs", [])) <= decided


def freeze_conflicts(journal: dict, evidence: dict) -> int:
    """Every index whose materialized sources disagree is blocked, whether or not the journal already has an entry."""
    stamp = now_iso()
    frozen = 0
    disputed = set(journal["disputed_jobs"])
    for index, ev in evidence.items():
        key = str(index)
        cur = journal["jobs"].get(key)
        if cur and cur.get("blocked"):
            continue
        jobs, why = [], None
        if ev["status"] == "conflict" and not _resolved(cur, ev):
            jobs, why = list(ev["jobs"]), "results.json and the registry name different jobs: " + ", ".join(ev["jobs"])
        elif cur and cur.get("job_id") and ev.get("job") and cur["job_id"] != ev["job"] and not _resolved(cur, ev):
            # the journal itself disagrees with the materialized sources about which job this index has
            jobs, why = [cur["job_id"], ev["job"]], f"journal says job {cur['job_id']} but results.json/registry say {ev['job']}"
        if not jobs:
            continue
        _block(journal, disputed, key, cur, "conflicting sources: " + " vs ".join(jobs), stamp, jobs)
        journal["conflicts"].append({"index": index, "at": stamp, "kept": {k: (cur or {}).get(k) for k in ("job_id", "status", "url")}, "dropped": {}, "why": why})
        frozen += 1
    journal["disputed_jobs"] = sorted(disputed)
    return frozen


def seed_from_evidence(journal: dict, evidence: dict) -> int:
    """Create journal entries for indexes with legacy evidence but no entry yet (conflicts are handled by freeze_conflicts)."""
    stamp = now_iso()
    seeded = 0
    for index, ev in evidence.items():
        key = str(index)
        if key in journal["jobs"] or ev["status"] in ("unsubmitted", "conflict"):
            continue
        if not (ev["job"] or ev["status"] in TERMINAL):
            # an imported unknown outcome without a job id: recorded as unknown so the operator can release it after checking
            journal["jobs"][key] = {"job_id": None, "status": "unknown", "url": None, "error": "imported unknown outcome (no job id)",
                                    "attempts": [], "submitted_at": stamp, "updated_at": stamp, "seeded_from": "results/registry"}
            seeded += 1
            continue
        st = {"waiting": "pending"}.get(ev["status"], ev["status"])
        journal["jobs"][key] = {"job_id": ev["job"], "status": st, "url": ev["url"] if st == "completed" else None, "error": None,
                                "attempts": [], "submitted_at": stamp, "updated_at": stamp, "seeded_from": "results/registry"}
        seeded += 1
    return seeded


# ---------------- merge ----------------

def _conflict(journal, disputed: set, index, cur, row, why, stamp, dispute=True):
    journal["conflicts"].append({"index": index, "at": stamp, "kept": {k: (cur or {}).get(k) for k in ("job_id", "status", "url")},
                                 "dropped": {k: row.get(k) for k in ("job_id", "status", "url", "error")}, "why": why})
    if dispute and row.get("job_id") and (not cur or row["job_id"] != cur.get("job_id")):
        disputed.add(row["job_id"])


def _block(journal, disputed: set, key, cur, why, stamp, jobs=()):
    """Freeze an index: no attempt, no release, no replacement until a human resolves it."""
    rec = dict(cur or {"job_id": None, "status": "unknown", "url": None, "error": None, "attempts": [], "submitted_at": stamp})
    rec.update({"blocked": why, "updated_at": stamp})
    if rec.get("status") not in TERMINAL and not rec.get("job_id"):
        rec["status"] = "unknown"
    journal["jobs"][key] = rec
    disputed.update(j for j in jobs if j)


def _open_attempt(rec) -> dict | None:
    if rec and rec.get("attempts") and rec["attempts"][-1].get("outcome") is None:
        return rec["attempts"][-1]
    return None


def merge_rows(journal: dict, rows: list, valid_indexes: set, for_attempt: str | None = None) -> dict:
    """Merge rows under the safety rules (conflicts between sources are frozen beforehand by freeze_conflicts)."""
    stamp = now_iso()
    merged, rejected, conflicts, stale = 0, [], 0, 0
    owners = {rec["job_id"]: idx for idx, rec in journal["jobs"].items() if rec.get("job_id")}
    disputed = set(journal["disputed_jobs"])
    for raw in rows:
        row, why = normalize_row(raw, valid_indexes)
        if row is None:
            rejected.append((raw, why))
            continue
        key = str(row["index"])
        cur = journal["jobs"].get(key)
        job = row["job_id"]
        open_att = _open_attempt(cur)
        if for_attempt:
            bound = bool(open_att and open_att.get("id") == for_attempt)
            if not bound:
                known_job = bool(job) and (any(a.get("id") == for_attempt and a.get("job_id") == job for a in (cur or {}).get("attempts", []))
                                           or (cur or {}).get("job_id") == job)
                if not (row["status"] in TERMINAL and known_job):
                    _conflict(journal, disputed, row["index"], cur, row, f"response for attempt {for_attempt} arrived after that attempt was closed", stamp, dispute=False)
                    stale += 1
                    continue
        elif row["status"] in RESUBMITTABLE:
            _conflict(journal, disputed, row["index"], cur, row, "submission_failed without --for-attempt binding", stamp, dispute=False)
            stale += 1
            continue
        if cur and cur.get("blocked"):
            _conflict(journal, disputed, row["index"], cur, row, "index is blocked by a source conflict; resolve it with --resolve", stamp); conflicts += 1
            continue
        if job and job in disputed and owners.get(job) != key:
            _conflict(journal, disputed, row["index"], cur, row, f"job {job} is disputed by an earlier conflict", stamp); conflicts += 1
            continue
        if job and owners.get(job, key) != key:
            _conflict(journal, disputed, row["index"], cur, row, f"job {job} already belongs to index {owners[job]}", stamp); conflicts += 1
            continue
        if row["status"] in RESUBMITTABLE:
            inside_attempt = bool(cur and cur["status"] == SUBMITTING and open_att and open_att.get("id") == for_attempt)
            if job or not inside_attempt:
                why = "submission_failed with a job id" if job else "submission_failed outside an open attempt"
                _conflict(journal, disputed, row["index"], cur, row, why, stamp, dispute=False); conflicts += 1
                if cur is None or (cur["status"] not in TERMINAL and not cur.get("job_id")):
                    rec = dict(cur or {"submitted_at": stamp, "attempts": []})
                    rec.update({"job_id": job or rec.get("job_id"), "status": "unknown", "url": None, "error": f"blocked: {why}", "updated_at": stamp})
                    if _open_attempt(rec):
                        rec["attempts"][-1]["outcome"] = "unknown"
                        if job:
                            rec["attempts"][-1]["job_id"] = job
                    journal["jobs"][key] = rec
                    if job:
                        owners[job] = key
                continue
        if cur:
            if cur["status"] in TERMINAL:
                if row["status"] != cur["status"] or (job and cur.get("job_id") and job != cur["job_id"]):
                    _conflict(journal, disputed, row["index"], cur, row, "row contradicts a recorded terminal outcome", stamp); conflicts += 1
                continue
            if cur.get("job_id") and job and job != cur["job_id"]:
                _conflict(journal, disputed, row["index"], cur, row, "different job id for an index that already has one", stamp); conflicts += 1
                continue
        rec = dict(cur or {"submitted_at": stamp, "attempts": []})
        rec.update({"job_id": job or rec.get("job_id"), "status": row["status"],
                    "url": row["url"] if row["status"] == "completed" else None, "error": row["error"], "updated_at": stamp})
        if row["status"] in RESUBMITTABLE:
            rec["job_id"] = None
        att = _open_attempt(rec)
        if att:
            att["outcome"] = row["status"]
            if rec["job_id"]:
                att["job_id"] = rec["job_id"]
        journal["jobs"][key] = rec
        if rec.get("job_id"):
            owners[rec["job_id"]] = key
        merged += 1
    journal["disputed_jobs"] = sorted(disputed | set(journal["disputed_jobs"]))
    return {"merged": merged, "rejected": rejected, "conflicts": conflicts, "stale": stale}


def used_attempts(rec: dict) -> int:
    """Legacy attempts count; only proven pre-send cancellations are free."""
    return sum(a.get('attempt_used') is not False for a in rec.get('attempts', []))


def _process_snapshot(pid: int) -> tuple[bool, str | None]:
    """Read liveness and creation identity together; uncertainty fails closed."""
    if type(pid) is not int or pid <= 0:
        return True, None
    if os.name == 'nt':
        # Never use os.kill(pid, 0) on Windows: it can terminate the process.
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        kernel.GetExitCodeProcess.restype = wintypes.BOOL
        kernel.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
        kernel.GetProcessTimes.restype = wintypes.BOOL
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel.CloseHandle.restype = wintypes.BOOL
        kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel.WaitForSingleObject.restype = wintypes.DWORD
        # PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE; fall back to query-only if SYNCHRONIZE is denied.
        handle = kernel.OpenProcess(0x1000 | 0x00100000, False, pid) or kernel.OpenProcess(0x1000, False, pid)
        if not handle:
            return ctypes.get_last_error() != 87, None  # ERROR_INVALID_PARAMETER: PID no longer exists
        try:
            # The signalled state is authoritative: exit code 259 (STILL_ACTIVE) is also a legal real exit code
            # (critic r3, 08.10.2026), so it only decides liveness when the wait itself is unavailable.
            wait = kernel.WaitForSingleObject(handle, 0)
            if wait == 0:          # WAIT_OBJECT_0: the process has exited
                alive = False
            elif wait == 0x102:    # WAIT_TIMEOUT: still running
                alive = True
            else:
                code = wintypes.DWORD()
                alive = not kernel.GetExitCodeProcess(handle, ctypes.byref(code)) or code.value == 259
            created, exited, kernel_time, user_time = (wintypes.FILETIME() for _ in range(4))
            start_time = None
            if kernel.GetProcessTimes(handle, *(ctypes.byref(t) for t in (created, exited, kernel_time, user_time))):
                start_time = 'win:' + str((created.dwHighDateTime << 32) | created.dwLowDateTime)
            return alive, start_time
        finally:
            kernel.CloseHandle(handle)
    # Linux process identity also includes boot ID, so saved journals survive a
    # reboot without mistaking a reused PID/start tick for the original child.
    try:
        stat = Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()
        boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        return stat[0] not in ('Z', 'X'), 'linux:' + boot + ':' + stat[19]
    except (OSError, IndexError):
        pass
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False, None
    except OSError:
        return True, None
    return True, None


def process_identity(pid: int) -> dict:
    """JSON-safe identity of the actual generator, not its controller."""
    _, start_time = _process_snapshot(pid)
    return dict(pid=pid, start_time=start_time)


def process_alive(pid: int, start_time: str | None = None) -> bool:
    alive, actual_start = _process_snapshot(pid)
    if start_time is not None and actual_start is not None and start_time != actual_start:
        return False  # PID reused: the original process has ended.
    return alive


def attempt_allowed(cur: dict | None, ev: dict) -> str | None:
    """None when a new attempt is allowed, otherwise the reason it is not."""
    if cur and cur.get("blocked"):
        return f"blocked: {cur['blocked']}"
    if ev["status"] == "conflict" and not _resolved(cur, ev):
        return f"registry/results say conflict ({', '.join(ev['jobs'])})"
    if ev.get("jobs") and not _resolved(cur, ev):
        return f"registry/results say {ev['status']} ({', '.join(ev['jobs'])})"
    if cur is None:
        return None if ev["status"] == "unsubmitted" else f"registry/results say {ev['status']}"
    if not (cur["status"] in RESUBMITTABLE and not cur.get("job_id")):
        return cur["status"]
    if active_send_unresolved(cur):
        return 'active_send completion identity is unverified'
    if ev["status"] not in ("unsubmitted", "unknown"):
        return f"registry/results say {ev['status']}"
    if used_attempts(cur) >= MAX_ATTEMPTS:
        return f"exhausted ({MAX_ATTEMPTS} attempts)"
    return None


def register_attempt(journal: dict, indexes: list, evidence: dict) -> tuple[list, str | None]:
    """Mark indexes as `submitting` before the service call under one attempt id. Returns (refused, attempt_id)."""
    stamp = now_iso()
    refused, accepted = [], []
    for i in indexes:
        why = attempt_allowed(journal["jobs"].get(str(i)), evidence.get(i, {"status": "unsubmitted", "jobs": []}))
        if why:
            refused.append((i, why))
        else:
            accepted.append(i)
    if not accepted:
        return refused, None
    journal["attempt_seq"] = journal.get("attempt_seq", 0) + 1
    attempt_id = f"a{journal['attempt_seq']}"
    for i in accepted:
        key = str(i)
        rec = dict(journal["jobs"].get(key) or {"submitted_at": stamp, "attempts": []})
        rec.setdefault("attempts", []).append({"id": attempt_id, "at": stamp, "outcome": None})
        rec.update({"status": SUBMITTING, "job_id": None, "url": None, "error": None, "updated_at": stamp})
        journal["jobs"][key] = rec
    return refused, attempt_id


def active_send_unresolved(record):
    # An operator note or an unknown outcome cannot prove the sender stopped. The marker is cleared only by a
    # confirmed child exit: the sender itself (executors) or release() via process_alive (wave 40a, merged 09.10.2026).
    return bool(record and any('active_send' in attempt for attempt in record.get('attempts',[])))


def release(journal: dict, indexes: list, note: str, evidence: dict) -> list:
    """Human decision after checking Higgsfield: no job exists for these indexes → allow a new attempt."""
    stamp = now_iso()
    refused = []
    for i in indexes:
        key = str(i)
        cur = journal["jobs"].get(key)
        ev = evidence.get(i, {"status": "unsubmitted", "jobs": []})
        if not cur or cur["status"] in TERMINAL or cur.get("job_id"):
            refused.append((i, (cur or {}).get("status", "no entry")))
            continue
        last = (cur.get('attempts') or [{}])[-1]
        if 'active_send' in last:
            active = last['active_send'] if isinstance(last['active_send'], dict) else {}
            generator = active.get('generator')
            if not generator:
                # Covers a crash between spawn and recording the child, as well
                # as old owner-only markers. A dead parent proves no child exit.
                refused.append((i, f"active send: PID {active.get('pid')}, started {active.get('started_at')}; "
                                   "generator identity unavailable; completion unconfirmed, release refused"))
                continue
            if process_alive(generator.get('pid'), generator.get('start_time')):
                refused.append((i, f"active send: PID {generator.get('pid')}, start time {generator.get('start_time')}; "
                                   "release refused while generator is alive or its exit is unconfirmed"))
                continue
            if cur['status'] == SUBMITTING and process_alive(active.get('pid'), active.get('owner_start_time')):
                # The child can exit before run_item saves logs/images and the
                # controller commits its result. Preserve the Fix-1 exclusion.
                refused.append((i, f"active send: PID {active.get('pid')}; generator exited but controller is still processing the outcome"))
                continue
            cur['attempts'][-1].pop('active_send', None)  # Confirmed child exit; ordinary release gates still apply.
        if cur.get("blocked"):
            refused.append((i, f"blocked: {cur['blocked']}"))
            continue
        if ev["status"] in ("conflict", "completed", "failed", "waiting") or ev.get("jobs"):
            refused.append((i, f"registry/results say {ev['status']}"))
            continue
        if used_attempts(cur) >= MAX_ATTEMPTS:
            refused.append((i, f"exhausted ({MAX_ATTEMPTS} attempts)"))
            continue
        rec = dict(cur)
        att = _open_attempt(rec)
        if att:
            att["outcome"] = "released"
        rec.setdefault("releases", []).append({"at": stamp, "note": note})
        rec.update({"status": "submission_failed", "error": f"released by operator: {note}", "updated_at": stamp})
        journal["jobs"][key] = rec
    return refused


def resolve(journal: dict, index: int, job: str, note: str, evidence: dict) -> str | None:
    """Human decision for a blocked index: which of the disputed jobs is the real one. Keeps attempts/conflicts history. Returns an error or None."""
    key = str(index)
    cur = journal["jobs"].get(key)
    ev = evidence.get(index, {"status": "unsubmitted", "jobs": []})
    candidates = set(ev.get("jobs", [])) | ({cur.get("job_id")} if cur and cur.get("job_id") else set()) | set(
        j for j in journal["disputed_jobs"] if any(c.get("index") == index and (c.get("dropped") or {}).get("job_id") == j for c in journal["conflicts"]))
    if not cur or not cur.get("blocked"):
        return f"index {index} is not blocked"
    if job not in candidates:
        return f"job {job} is not one of the disputed jobs for index {index}: {sorted(candidates)}"
    owner = next((k for k, r in journal["jobs"].items() if k != key and (r.get("job_id") == job or any(a.get("job_id") == job for a in r.get("attempts", [])))), None)
    if owner:
        return f"job {job} already belongs to index {owner} (current job or attempt history)"
    stamp = now_iso()
    rec = dict(cur)
    rec.pop("blocked", None)
    if rec.get("job_id") != job:
        # the chosen job is not the one this entry described: keep the old result in history and start the chosen job from "pending";
        # its real outcome (status/url) must come from a merge of the service response for that job, never be carried over
        rec.setdefault("history", []).append({"job_id": rec.get("job_id"), "status": rec.get("status"), "url": rec.get("url"), "replaced_at": stamp, "by": "resolve"})
        rec.update({"status": "pending", "url": None})
    rec.update({"job_id": job, "error": None, "updated_at": stamp, "resolved_job": job, "resolved_against": sorted(set(ev.get("jobs", [])))})
    rec.setdefault("resolutions", []).append({"at": stamp, "job": job, "note": note})
    journal["jobs"][key] = rec
    journal["disputed_jobs"] = sorted(j for j in journal["disputed_jobs"] if j != job)
    return None


# ---------------- status ----------------

def batch_status(batch: dict, journal: dict, registry_items: dict | None = None, results_rows: list | None = None) -> dict:
    buckets = {"unsubmitted": [], "resubmit": [], "waiting": [], "completed": [], "failed": [], "unknown": [], "legacy": [], "evidence": {},
               "todo": [], "blocked": {}, "reasons": {}}
    evidence = evidence_map(batch, registry_items, results_rows)
    waiting_jobs = []
    for it in batch["items"]:
        i = it["index"]
        j = journal["jobs"].get(str(i))
        ev = evidence[i]
        buckets["evidence"][i] = ev["status"]
        why = attempt_allowed(j, ev)
        if why is None:
            buckets["todo"].append(i)
        if (j and j.get("blocked")) or (ev["status"] == "conflict" and not _resolved(j, ev)):
            buckets["blocked"][i] = (j or {}).get("blocked") or "conflicting sources: " + " vs ".join(ev["jobs"]); buckets["unknown"].append(i)
            continue
        if j and j["status"] in RESUBMITTABLE and why:
            buckets["reasons"][i] = why; buckets["unknown"].append(i)
            continue
        use_legacy = not j or (j["status"] == "unknown" and not j.get("job_id") and ev["job"])
        if use_legacy:
            if ev["status"] == "unsubmitted":
                (buckets["unknown"] if j else buckets["unsubmitted"]).append(i)
                continue
            buckets["legacy"].append(i)
            if ev["status"] == "waiting":
                buckets["waiting"].append(i); waiting_jobs.append({"index": i, "job_id": ev["job"]})
            else:
                buckets[ev["status"]].append(i)
        elif j["status"] == "completed":
            buckets["completed"].append(i)
        elif j["status"] == "failed":
            buckets["failed"].append(i)
        elif j["status"] in RESUBMITTABLE:
            buckets["resubmit"].append(i)
        elif j["status"] in WAITING and j.get("job_id"):
            buckets["waiting"].append(i); waiting_jobs.append({"index": i, "job_id": j["job_id"]})
        else:
            buckets["unknown"].append(i)
    buckets["all_terminal"] = not (buckets["unsubmitted"] or buckets["resubmit"] or buckets["waiting"] or buckets["unknown"])
    buckets["waiting_jobs"] = waiting_jobs
    return buckets


# ---------------- CLI ----------------

def _sources(a, bdir):
    registry = load_registry(Path(a.state)).get("items", {})
    results = read_json(bdir / "results.json", None) if (bdir / "results.json").exists() else None
    return registry, results if isinstance(results, list) else None


def _parse_indexes(text, valid):
    try:
        indexes = sorted({int(x) for x in text.split(",") if x.strip()})
    except ValueError:
        raise SystemExit("indexes must be comma-separated integers")
    bad = [i for i in indexes if i not in valid]
    if bad or not indexes:
        raise SystemExit(f"indexes not in this batch: {bad or '(none given)'}")
    return indexes


def cmd_jobs(a):
    """jobs --batch <dir> --attempt <idx> | --merge-file <raw> [--for-attempt aN] | --release <idx> --note | --resolve <idx> --job <id> --note"""
    modes = [m for m in ("merge_file", "attempt", "release", "resolve") if getattr(a, m, None)]
    if len(modes) != 1:
        print("Pass exactly one of --attempt <indexes>, --merge-file <raw tool output json>, --release <indexes> --note <why>, --resolve <index> --job <id> --note <why>.", file=sys.stderr)
        return EXIT_ARGS
    b = _batch(a)
    bdir = Path(a.batch)
    valid = {it["index"] for it in b["items"]}
    try:
        with state_lock(bdir):
            journal = load_jobs(bdir, b)
            registry, results = _sources(a, bdir)          # read inside the lock: evidence must be current
            evidence = evidence_map(b, registry, results)
            freeze_conflicts(journal, evidence)
            if a.attempt:
                indexes = _parse_indexes(a.attempt, valid)
                refused, attempt_id = register_attempt(journal, indexes, evidence)
                if refused:
                    print(f"refused (may already have a job or an outcome): {refused}", file=sys.stderr)
                if attempt_id:
                    accepted = [i for i in indexes if i not in {r[0] for r in refused}]
                    save_jobs(bdir, journal, valid)
                    print(f"attempt {attempt_id} registered for indexes {accepted}; call generate_image_batch for exactly these, "
                          f"then merge its output with --for-attempt {attempt_id}")
                else:
                    return EXIT_ARGS
            elif getattr(a, "resolve", None):
                if not getattr(a, "note", None) or not getattr(a, "job", None):
                    print("--resolve needs --job <one of the disputed ids> and --note <what you checked>.", file=sys.stderr)
                    return EXIT_ARGS
                index = _parse_indexes(a.resolve, valid)[0]
                err = resolve(journal, index, a.job, a.note, evidence)
                if err:
                    print(err, file=sys.stderr)
                    return EXIT_ARGS
                save_jobs(bdir, journal, valid)
                print(f"index {index} resolved to job {a.job}; run `results` then `ingest` (or jobs_wait if it is still pending)")
            elif a.release:
                if not getattr(a, "note", None):
                    print("--release needs --note with what you checked in Higgsfield.", file=sys.stderr)
                    return EXIT_ARGS
                indexes = _parse_indexes(a.release, valid)
                seed_from_evidence(journal, evidence)          # a legacy unknown outcome gets its journal entry here, so release works directly
                refused = release(journal, indexes, a.note, evidence)
                if refused:
                    print(f"not released (active send, job, final outcome, exhausted attempts or legacy evidence): {refused}", file=sys.stderr)
                if len(refused) == len(indexes):
                    return EXIT_ARGS
                save_jobs(bdir, journal, valid)
                print(f"released indexes {[i for i in indexes if i not in {r[0] for r in refused}]}: a new --attempt is now allowed")
            else:
                src = Path(a.merge_file)
                if not src.exists():
                    print(f"Merge file not found: {src}", file=sys.stderr)
                    return EXIT_ARGS
                try:
                    payload = json.loads(src.read_text(encoding="utf-8"))
                    rows, is_submission = extract_rows(payload)
                except (OSError, ValueError, JournalError) as e:
                    print(f"Merge file rejected: {e}", file=sys.stderr)
                    return EXIT_ARGS
                for_attempt = getattr(a, "for_attempt", None)
                if for_attempt and not ATTEMPT_RE.match(for_attempt):
                    print("--for-attempt expects an attempt id like a3 (printed by --attempt).", file=sys.stderr)
                    return EXIT_ARGS
                if is_submission and not for_attempt:
                    print("This is a submission response: merge it with --for-attempt <id> (the id printed by --attempt).", file=sys.stderr)
                    return EXIT_ARGS
                digest = canonical_digest(payload)
                if not for_attempt and digest in journal["merged_payloads"]:
                    print("This payload was already merged; nothing changed.")
                    return cmd_status(a)
                seed_from_evidence(journal, evidence)
                r = merge_rows(journal, rows, valid, for_attempt)
                if r["merged"] == 0 and r["conflicts"] == 0 and r["stale"] == 0:
                    print("Nothing merged: " + ("; ".join(f"{why}" for _, why in r["rejected"][:3]) or "no rows in payload"), file=sys.stderr)
                    return EXIT_ARGS
                journal["merged_payloads"] = (journal["merged_payloads"] + [digest])[-200:]
                save_jobs(bdir, journal, valid)
                msg = f"jobs.json: merged {r['merged']} rows"
                if r["rejected"]:
                    msg += f", rejected {len(r['rejected'])} ({r['rejected'][0][1]})"
                if r["stale"]:
                    msg += f", stale {r['stale']} (response for an attempt that is no longer open — ignored)"
                if r["conflicts"]:
                    msg += f", conflicts {r['conflicts']} (kept the recorded job/outcome, see jobs.json conflicts)"
                print(msg)
    except (JournalError, TimeoutError) as e:
        print(str(e), file=sys.stderr)
        return EXIT_RESULTS
    except SystemExit as e:
        if isinstance(e.code, str):
            print(e.code, file=sys.stderr)
            return EXIT_ARGS
        raise
    return cmd_status(a)


def cmd_status(a):
    b = _batch(a)
    bdir = Path(a.batch)
    try:
        journal = load_jobs(bdir, b)
    except JournalError as e:
        print(str(e), file=sys.stderr)
        return EXIT_RESULTS
    registry, results = _sources(a, bdir)
    s = batch_status(b, journal, registry, results)
    if getattr(a, "json", False):
        print(json.dumps(s, ensure_ascii=False))
        return 0
    n = len(b["items"])
    print(f"готово {len(s['completed'])} из {n}, осталось ≈ {__import__('math').ceil((len(s['todo'])+len(s['waiting']))*80/60)} мин")
    print(f"{b['batch_id']}: {len(s['completed'])}/{n} completed · {len(s['failed'])} failed · {len(s['waiting'])} waiting · "
          f"{len(s['resubmit'])} to resubmit · {len(s['unsubmitted'])} unsubmitted · {len(s['unknown'])} unknown"
          + (f" · {len(s['legacy'])} from registry/results (no journal)" if s["legacy"] else ""))
    if s["todo"]:
        print(f"next: register the attempt, then submit indexes {s['todo']}: factory.py jobs --batch <dir> --attempt {','.join(map(str, s['todo']))}")
    if s["waiting_jobs"]:
        print("next: jobs_wait " + json.dumps(s["waiting_jobs"]))
    subscription = bool(b["items"]) and all(it["model"] == "chatgpt_imagegen" for it in b["items"])
    if subscription and s['todo'] and not s['unknown']:
        remaining = len(s['todo'])
        print(f'Сгенерить {remaining} картинки по подписке · 0 кр. → python factory.py gen --batch "{bdir}" --state "{a.state}" --confirm-images {remaining}')
    plain_unknown = [i for i in s["unknown"] if i not in s["blocked"] and i not in s["reasons"]]
    if plain_unknown and subscription:
        print(f"unknown outcome for indexes {plain_unknown}: do NOT resubmit; inspect chatgpt/<id>/aN/codex.log and generated images, then record a proven decision with jobs")
    if plain_unknown and not subscription:
        print(f"unknown outcome for indexes {plain_unknown}: do NOT resubmit; check these items in Higgsfield (show_generations). "
              f"Found a job → merge a row {{index, job_id, status, result_url}}; proven absent → factory.py jobs --release <idx> --note \"<what you checked>\"")
    for i, why in s["reasons"].items():
        hint = ("this slot stays empty: plan a new image for it (results/ingest still work for the other indexes)" if why.startswith("exhausted")
                else "reconcile results.json/registry with the journal manually")
        print(f"index {i}: journal says submission_failed but {why} — do NOT resubmit; {hint}")
    for i, why in s["blocked"].items():
        print(f"index {i}: BLOCKED ({why}) — no attempt, no release; decide which job is real in Higgsfield, then "
              f"factory.py jobs --batch <dir> --resolve {i} --job <id> --note \"<what you checked>\"")
    if journal.get("conflicts"):
        print(f"conflicts recorded: {len(journal['conflicts'])} (see jobs.json)")
    if s["all_terminal"]:
        print("all terminal: run `results` then `ingest`")
    return 0


def cmd_results(a):
    """results --batch <dir> → results.json. Validates every source, freezes conflicts, seeds and saves the journal BEFORE writing results.json,
    overlays journal rows (never downgrading a completed row of the same job, never touching a blocked/conflicting index)."""
    b = _batch(a)
    bdir = Path(a.batch)
    valid = {it["index"] for it in b["items"]}
    try:
        with state_lock(bdir):
            journal = load_jobs(bdir, b)
            registry, results = _sources(a, bdir)
            rows = {}
            if (bdir / "results.json").exists():
                if results is None:
                    print("results.json is not a list; fix or move it before materializing.", file=sys.stderr)
                    return EXIT_RESULTS
                for r in results:
                    if not isinstance(r, dict) or type(r.get("index")) is not int or r["index"] not in valid:
                        print(f"results.json has a row that is not in this batch ({r!r:.80}); fix or move the file.", file=sys.stderr)
                        return EXIT_RESULTS
                    if r["index"] in rows:
                        print(f"results.json has duplicate rows for index {r['index']}; fix or move the file.", file=sys.stderr)
                        return EXIT_RESULTS
                    if r.get("job_id") is not None and (not isinstance(r["job_id"], str) or not JOB_RE.match(r["job_id"])):
                        print(f"results.json row {r['index']} has an invalid job_id; fix or move the file.", file=sys.stderr)
                        return EXIT_RESULTS
                    if r.get("status") == "completed" and not valid_url(r.get("url")):
                        print(f"results.json row {r['index']} is completed without a valid https url; fix or move the file.", file=sys.stderr)
                        return EXIT_RESULTS
                    if r.get("status") in TERMINAL | WAITING | {"unknown"}:
                        rows[r["index"]] = dict(r, status=r["status"] if r["status"] in TERMINAL else "unknown",
                                                url=r.get("url") if r.get("status") == "completed" else None)
            for it in b["items"]:  # registry-only terminal results (legacy batches) are materialized too
                reg = registry.get(it["id"], {})
                if it["index"] not in rows and reg.get("status") in TERMINAL and (valid_url(reg.get("url")) or reg["status"] == "failed"):
                    if reg.get("job_id") is not None and (not isinstance(reg["job_id"], str) or not JOB_RE.match(reg["job_id"])):
                        print(f"registry record {it['id']} has an invalid job_id; fix the registry before materializing.", file=sys.stderr)
                        return EXIT_RESULTS
                    rows[it["index"]] = {"index": it["index"], "job_id": reg.get("job_id"), "status": reg["status"],
                                         "url": reg.get("url") if reg["status"] == "completed" else None, "error": reg.get("error")}
            evidence = evidence_map(b, registry, results)
            bad_jobs = [j for ev in evidence.values() for j in ev["jobs"] if not JOB_RE.match(str(j))]
            if bad_jobs:
                print(f"results.json/registry carry invalid job ids {bad_jobs[:3]}; fix them before materializing.", file=sys.stderr)
                return EXIT_RESULTS
            frozen = freeze_conflicts(journal, evidence)
            seeded = seed_from_evidence(journal, evidence)
            if not journal["jobs"] and not rows:
                print("No journal, no results.json and no registry results yet; merge the executor's tool outputs first (factory.py jobs --merge-file …).", file=sys.stderr)
                return EXIT_RESULTS
            if seeded or frozen:
                save_jobs(bdir, journal, valid)   # journal first: a crash after this point keeps the waiting state recoverable
            changed, frozen_late = 0, 0
            disputed = set(journal["disputed_jobs"])
            for it in b["items"]:
                j = journal["jobs"].get(str(it["index"]))
                ev = evidence[it["index"]]
                if not j or j["status"] in RESUBMITTABLE or j.get("blocked") or (ev["status"] == "conflict" and not _resolved(j, ev)):
                    continue                      # a blocked/conflicting index never rewrites a materialized row
                status = j["status"] if j["status"] in TERMINAL else "unknown"
                new = {"index": it["index"], "job_id": j.get("job_id"), "status": status,
                       "url": j.get("url") if status == "completed" else None, "error": j.get("error")}
                old = rows.get(it["index"])
                sig = lambda r: (r.get("job_id"), r.get("status"), r.get("url"))   # compare the result identity, not optional fields
                decided = bool(j.get("resolved_job")) and j.get("resolved_job") == j.get("job_id")
                if old and old.get("status") == "completed" and sig(old) != sig(new) and not decided:
                    # a materialized completed row is immutable unless a human resolved the index
                    if new["job_id"] and old.get("job_id") == new["job_id"] and new["status"] != "completed":
                        continue              # same job, the journal simply has not seen the completion yet
                    _block(journal, disputed, str(it["index"]), j, f"materialized result {old.get('job_id') or 'without job id'} vs journal {new['job_id'] or 'without job id'}",
                           now_iso(), [x for x in (old.get("job_id"), new["job_id"]) if x])
                    journal["conflicts"].append({"index": it["index"], "at": now_iso(), "kept": {k: old.get(k) for k in ("job_id", "status", "url")},
                                                 "dropped": {k: new.get(k) for k in ("job_id", "status", "url")}, "why": "journal would overwrite a materialized completed result"})
                    frozen_late += 1
                    continue
                if old and sig(old) != sig(new) and decided:
                    j.setdefault("history", []).append({"job_id": old.get("job_id"), "status": old.get("status"), "url": old.get("url"), "replaced_at": now_iso(), "by": "resolve/results"})
                if old is None or sig(old) != sig(new):
                    rows[it["index"]] = new; changed += 1
            journal["disputed_jobs"] = sorted(disputed)
            if frozen_late or any(j.get("history") for j in journal["jobs"].values()):
                save_jobs(bdir, journal, valid)
            for i, row in rows.items():
                rec = journal["jobs"].get(str(i), {})
                if rec.get("executor") == "chatgpt_codex":
                    from executors.chatgpt_codex import RESULT_FIELDS
                    row.update({k: rec[k] for k in RESULT_FIELDS if k in rec})
            out = [rows[i] for i in sorted(rows)]
            write_json(bdir / "results.json", out)
    except (JournalError, TimeoutError) as e:
        print(str(e), file=sys.stderr)
        return EXIT_RESULTS
    print(f"-> {bdir / 'results.json'} ({sum(1 for r in out if r['status'] == 'completed')} completed, {len(b['items']) - len(out)} without a result, {changed} rows changed)")
    return 0
