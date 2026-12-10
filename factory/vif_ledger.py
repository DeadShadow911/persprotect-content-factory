# -*- coding: utf-8 -*-
"""One spend ledger for every paid Higgsfield call of the VIF layer (static and video, all requests, all processes).

state/ledger/ledger.json = {"cap", "cap_history": [...], "entries": {key: {amount, quote, hint, status, job_id, ...}}}
state/ledger/ledger_log.jsonl = append-only journal of every mutation.

Rules:
* fail closed: no ledger, unreadable ledger, unknown/invalid cost, cap or request budget exceeded -> BudgetError, nothing reserved;
* reserve BEFORE the service call, amount = max(fresh quote, dated hint) (the upper of the two known prices);
* reserved -> committed (job created) | released (proven: no job was created) | unknown (outcome unknown: stays held);
  a committed amount is never released; `held` = reserved + committed + unknown counts against the cap;
* actual credits are recorded separately (record_actual); estimated, held and actual are reported apart, never mixed;
* the cap can be lowered freely; raising it needs allow_raise + a note (recorded); init never overwrites an existing cap.
All mutations run under an OS lock (core.state_lock on state/ledger) and are written atomically.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

try:
    from .core import now_iso, state_lock, write_json
except ImportError:
    from core import now_iso, state_lock, write_json

HELD = ("reserved", "committed", "unknown")


class BudgetError(RuntimeError):
    pass


def _dir(state) -> Path:
    return Path(state) / "ledger"


def _load(state) -> dict:
    p = _dir(state) / "ledger.json"
    if not p.exists():
        raise BudgetError(f"no ledger at {p}: initialize it with an explicit cap (vif.py ledger init --cap N --note ...)")
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise BudgetError(f"ledger {p} is unreadable ({e}); refusing to spend")
    if not isinstance(d, dict) or not isinstance(d.get("entries"), dict) or not _num(d.get("cap")):
        raise BudgetError(f"ledger {p} is malformed; refusing to spend")
    return d


def _num(x) -> bool:
    return type(x) in (int, float) and math.isfinite(x) and x >= 0


def _save(state, d, event: dict) -> None:
    write_json(_dir(state) / "ledger.json", d)
    with open(_dir(state) / "ledger_log.jsonl", "a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(dict(event, at=now_iso()), ensure_ascii=False) + "\n")


def _held(d, request_id=None) -> float:
    return round(sum(e["amount"] for e in d["entries"].values() if e["status"] in HELD and (request_id is None or e.get("request_id") == request_id)), 4)


def init(state, cap, note: str) -> dict:
    if not _num(cap) or cap <= 0:
        raise BudgetError("cap must be a positive number")
    _dir(state).mkdir(parents=True, exist_ok=True)
    with state_lock(_dir(state)):
        p = _dir(state) / "ledger.json"
        if p.exists():
            d = _load(state)
            if d["cap"] != cap:
                raise BudgetError(f"ledger already exists with cap {d['cap']}; use `ledger set-cap` (lowering is free, raising needs --allow-raise and a note)")
            return d
        d = {"cap": cap, "created": now_iso(), "cap_history": [{"at": now_iso(), "cap": cap, "note": note}], "entries": {}}
        _save(state, d, {"event": "init", "cap": cap, "note": note})
        return d


def set_cap(state, cap, note: str, allow_raise: bool = False) -> dict:
    if not _num(cap) or cap <= 0:
        raise BudgetError("cap must be a positive number")
    with state_lock(_dir(state)):
        d = _load(state)
        if cap > d["cap"] and not (allow_raise and note and note.strip()):
            raise BudgetError(f"raising the cap {d['cap']} -> {cap} needs --allow-raise and a --note with who approved it")
        old = d["cap"]
        d["cap"] = cap
        d["cap_history"].append({"at": now_iso(), "cap": cap, "from": old, "note": note})
        _save(state, d, {"event": "set_cap", "from": old, "cap": cap, "note": note})
        return d


def reserve(state, *, key, request_id, batch_id, index, item_id, model, quote, hint, request_budget, budget_name=None) -> dict:
    if not _num(quote) or quote <= 0:
        raise BudgetError(f"{item_id}: cost unknown or invalid (quote {quote!r}); refusing to submit without a credible upper bound")
    if hint is not None and not _num(hint):
        raise BudgetError(f"{item_id}: invalid cost hint {hint!r}")
    amount = round(max(quote, hint or 0), 4)
    with state_lock(_dir(state)):
        d = _load(state)
        cur = d["entries"].get(key)
        if cur and cur["status"] in HELD:
            raise BudgetError(f"{item_id}: reservation {key} is already {cur['status']}; no second submit for it")
        held = _held(d)
        if held + amount > d["cap"] + 1e-9:
            raise BudgetError(f"{item_id}: {amount} credits would exceed the cap ({held} held of {d['cap']}); not submitted")
        if request_budget is not None and _held(d, request_id) + amount > request_budget + 1e-9:
            raise BudgetError(f"{item_id}: {amount} credits would exceed request {request_id} budget ({_held(d, request_id)} held of {request_budget})")
        if budget_name:
            line = d.get('budgets', {}).get(budget_name)
            if not line or line.get('request_id') != request_id:
                raise BudgetError('named budget is missing or bound to another request')
            line_held = sum(e['amount'] for e in d['entries'].values()
                            if e.get('budget_name') == budget_name and e['status'] in HELD)
            if line_held + amount > line['credits'] + 1e-9:
                raise BudgetError('named budget credits exceeded')
        e = {"budget_name": budget_name, "key": key, "request_id": request_id, "batch_id": batch_id, "index": index, "item_id": item_id, "model": model,
             "quote": quote, "hint": hint, "amount": amount, "status": "reserved", "job_id": None, "reserved_at": now_iso(), "actual": None}
        d["entries"][key] = e
        _save(state, d, {"event": "reserve", **{k: e[k] for k in ("key", "item_id", "model", "quote", "hint", "amount")}, "held_after": held + amount})
        return e


def _transition(state, key, to, allowed_from, **fields) -> dict:
    with state_lock(_dir(state)):
        d = _load(state)
        e = d["entries"].get(key)
        if e is None:
            raise BudgetError(f"no reservation {key}")
        if e['status'] == to:
            if any(e.get(k) != v for k, v in fields.items()):
                raise BudgetError(f'reservation {key}: conflicting replay of {to}')
            return e
        if e["status"] not in allowed_from:
            raise BudgetError(f"reservation {key} is {e['status']}; cannot become {to}")
        if e.get('job_id') and fields.get('job_id') != e['job_id']:
            raise BudgetError(f'reservation {key}: conflicting job identity')
        e.update(fields, status=to, updated_at=now_iso())
        _save(state, d, {"event": to, "key": key, **fields})
        return e


def commit(state, key, job_id) -> dict:
    return _transition(state, key, "committed", ("reserved", "unknown", "committed"), job_id=job_id)


def release(state, key, reason: str) -> dict:
    """Only a reservation whose call provably created no job (validation error, or a human-proven absence) is released."""
    return _transition(state, key, "released", ("reserved", "unknown"), release_reason=reason)


def mark_unknown(state, key, note: str) -> dict:
    return _transition(state, key, "unknown", ("reserved",), unknown_note=note)


def record_actual(state, key, credits, source: str) -> dict:
    if not _num(credits):
        raise BudgetError("actual credits must be a non-negative number")
    with state_lock(_dir(state)):
        d = _load(state)
        e = d["entries"].get(key)
        if e is None:
            raise BudgetError(f"no reservation {key}")
        e["actual"] = {"credits": credits, "source": source, "at": now_iso()}
        _save(state, d, {"event": "actual", "key": key, "credits": credits, "source": source})
        return e


def find_key(state, batch_id, index, status=HELD):
    """Latest held reservation for a batch index (executor bookkeeping)."""
    d = _load(state)
    hits = [e for e in d["entries"].values() if e["batch_id"] == batch_id and e["index"] == index and e["status"] in status]
    return hits[-1]["key"] if hits else None


def summary(state) -> dict:
    d = _load(state)
    by = {s: round(sum(e["amount"] for e in d["entries"].values() if e["status"] == s), 4) for s in ("reserved", "committed", "unknown", "released")}
    spent_like = [e for e in d["entries"].values() if e["status"] in ("committed", "unknown")]
    actual = [e["actual"]["credits"] for e in spent_like if e.get("actual")]
    return {"cap": d["cap"], "held": _held(d), "remaining": round(d["cap"] - _held(d), 4), **by,
            "estimated_committed": by["committed"], "actual_known": round(sum(actual), 4),
            "actual_unknown_count": sum(1 for e in spent_like if not e.get("actual")), "entries": len(d["entries"]),
            "cap_history": d["cap_history"], 'budgets': {
                name: dict(line, held=round(sum(e['amount'] for e in d['entries'].values()
                    if e.get('budget_name') == name and e['status'] in HELD), 4))
                for name, line in d.get('budgets', {}).items()}}


def add_budget(state, name, credits, approval):
    """Append a distinct approval line; never rewrite another task's history/cap."""
    if not isinstance(name, str) or not name.strip() or not _num(credits) or credits <= 0 or not approval or not approval.strip():
        raise BudgetError('budget add needs --name, positive --credits and non-empty --approval')
    with state_lock(_dir(state)):
        d = _load(state)
        if name in d.get('budgets', {}):
            raise BudgetError('budget name already exists; approval lines are immutable')
        line = dict(credits=credits, approval=approval, created=now_iso(), request_id=None)
        d.setdefault('budgets', {})[name] = line
        _save(state, d, dict(event='budget_add', name=name, **line))
        return line


def bind_budget(state, name, request_id, request_budget, projected):
    with state_lock(_dir(state)):
        d = _load(state)
        budgets = d.get('budgets', {})
        if name is None:
            bound = [n for n, v in budgets.items() if v.get('request_id') == request_id]
            name = bound[0] if len(bound) == 1 else None
        line = budgets.get(name)
        if (not isinstance(line, dict) or not _num(line.get('credits')) or line['credits'] <= 0
                or not isinstance(line.get('approval'), str) or not line['approval'].strip()
                or not _num(request_budget) or request_budget <= 0):
            raise BudgetError('concept submit needs plan --budget-credits and --budget-name of an approved ledger budget line')
        if line.get('request_id') not in (None, request_id):
            raise BudgetError('budget line belongs to another request')
        held = _held(d, request_id)
        if held + projected > min(request_budget, line['credits']) + 1e-9 or _held(d) + projected > d['cap'] + 1e-9:
            raise BudgetError(f'projected holds {held + projected:.4f} exceed request/line/cap; no creates in this wave')
        if line.get('request_id') is None:
            line['request_id'] = request_id
            _save(state, d, dict(event='budget_bind', name=name, request_id=request_id))
        return name


def reservation_guard(state, key):
    """OS lease for a live pre-attempt reservation; process death releases it."""
    import hashlib
    lease = hashlib.sha256(key.encode('utf-8')).hexdigest()
    return state_lock(_dir(state) / 'reservations' / lease, timeout_s=0)


def reconcile_orphans(state, batch_id, registered_keys):
    """Caller holds batch lock; a live reservation lease prevents early release."""
    with state_lock(_dir(state)):
        d = _load(state)
        released = []
        for key, e in d['entries'].items():
            if e['batch_id'] == batch_id and e['status'] == 'reserved' and key not in registered_keys:
                try:
                    with reservation_guard(state, key):
                        e.update(status='released', release_reason='orphan: under batch lock no registered attempt; no call', updated_at=now_iso())
                        released.append(key)
                except TimeoutError:
                    continue  # The submitting process has not registered its attempt yet.
        if released:
            _save(state, d, dict(event='orphan_release', keys=released))
        return released
