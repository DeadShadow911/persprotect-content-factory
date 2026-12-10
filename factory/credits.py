# -*- coding: utf-8 -*-
"""Credit reconciliation: estimated credits of a batch vs. the account's real transactions (Higgsfield `transactions` tool output).

The Higgsfield account is shared (other agents and people spend on it), so matching is by model display name inside the batch's
submission window, never by balance difference. The agent saves the raw `transactions` output to a file; `credits` reads it.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

try:
    from .core import EXIT_ARGS, EXIT_RESULTS, _batch, read_json, write_json, state_lock
    from .prompt_builder import load_presets
except ImportError:
    from core import EXIT_ARGS, EXIT_RESULTS, _batch, read_json, write_json, state_lock
    from prompt_builder import load_presets

WINDOW_PAD = dt.timedelta(minutes=2)
EXIT_AMBIGUOUS = 5   # reconciliation could not attribute spend (shared account): information, but distinguishable for automation


def _ts(text: str) -> dt.datetime | None:
    try:
        t = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def batch_window(journal: dict) -> tuple[dt.datetime | None, dt.datetime | None]:
    """[first attempt, last update] over the journal, as aware datetimes."""
    starts, ends = [], []
    for rec in journal.get("jobs", {}).values():
        for at in [a.get("at") for a in rec.get("attempts", [])] + [rec.get("submitted_at")]:
            t = _ts(at or "")
            if t:
                starts.append(t)
        t = _ts(rec.get("updated_at") or "")
        if t:
            ends.append(t)
    return (min(starts) if starts else None, max(ends) if ends else None)


def reconcile(batch: dict, journal: dict, transactions: list, display_names: dict) -> dict:
    """Match spend transactions in the batch window to the batch's items by model display name."""
    start, end = batch_window(journal)
    if not start or not end:
        raise ValueError("journal has no attempts; nothing to reconcile")
    lo, hi = start - WINDOW_PAD, end + WINDOW_PAD
    name_to_model = {n: m for m, names in display_names.items() for n in names}
    in_window = []
    for tx in transactions:
        if not isinstance(tx, dict) or tx.get("action") != "spend":
            continue
        t = _ts(tx.get("created_at") or "")
        if not t or not (lo <= t <= hi):
            continue
        in_window.append({"at": t.isoformat(), "name": tx.get("display_name"), "credits": -float(tx.get("credits") or 0),
                          "model": name_to_model.get(tx.get("display_name"))})
    in_window.sort(key=lambda x: x["at"])
    submitted = [it for it in batch["items"] if journal["jobs"].get(str(it["index"]), {}).get("job_id")]
    unknown = []
    for it in batch['items']:
        rec = journal['jobs'].get(str(it['index']), {})
        attempts = rec.get('attempts', [])
        unresolved_attempts = [a for a in attempts if not a.get('job_id') and a.get('outcome') not in ('submission_failed', 'released')]
        # A known binding resolves its latest pending attempt; an earlier unbound
        # attempt remains uncertain and could have created an additional job.
        if (rec.get('job_id') and unresolved_attempts and attempts and unresolved_attempts[-1] is attempts[-1]
                and attempts[-1].get('outcome') in ('pending', 'in_progress', 'queued', 'completed', 'failed')):
            unresolved_attempts = unresolved_attempts[:-1]
        proven_failed = rec.get('status') == 'submission_failed' and not unresolved_attempts
        if unresolved_attempts or (not rec.get('job_id') and not proven_failed and
                                  (attempts or rec.get('submitted_at') or rec.get('status') in ('unknown', 'submitting', 'blocked'))):
            unknown.append(it)
    unknown_models = {it['model'] for it in unknown}
    need = {}
    for it in submitted:
        need[it["model"]] = need.get(it["model"], 0) + 1
    candidates = {model: [tx for tx in in_window if tx["model"] == model] for model in need}
    ambiguous = {model: rows for model, rows in candidates.items() if len(rows) > need[model] or model in unknown_models}
    matched = [tx for model, rows in candidates.items() if model not in ambiguous for tx in rows]
    possible = [tx for tx in in_window if tx['model'] in unknown_models]
    foreign = [tx for tx in in_window if tx["model"] not in need and tx['model'] not in unknown_models]
    missing = sum(max(0, count - len(candidates[model])) for model, count in need.items())
    est = sum(it["est_credits"] for it in submitted)
    actual = None if ambiguous or unknown else sum(tx["credits"] for tx in matched)
    note = "; ".join(f"ambiguous: {len(rows)} candidates for {need[model]} items of {model} in the window — shared account"
                     for model, rows in ambiguous.items())
    if not ambiguous:
        note = "presumptive attribution: the statement carries no job ids, matching is by model inside the batch window"
    if unknown:
        note += '; unknown submission outcomes for indexes ' + str([it['index'] for it in unknown]) + '; same-model spend is possibly this batch'
    return {"window": [lo.isoformat(), hi.isoformat()], "submitted_items": len(submitted), "estimated": est, "actual": actual,
            "confirmed": not ambiguous and not missing and not unknown, "candidates": [tx for rows in ambiguous.values() for tx in rows],
            'planned_estimate': sum(it['est_credits'] for it in batch['items']), 'known_bound_estimate': est,
            'unknown_items': [it['index'] for it in unknown], 'unresolved_count': len(unknown),
            'possibly_this_batch': possible, 'possibly_this_batch_spend': sum(tx['credits'] for tx in possible),
            "note": note, "matched": len(matched), "unmatched_items": missing,
            "foreign_spend_in_window": sum(tx["credits"] for tx in foreign), "foreign": foreign,
            "delta": round(actual - est, 2) if actual is not None else None}



def cmd_credits(a):
    """credits --batch <dir> --transactions <raw transactions json>  → estimated vs actual, saved into jobs.json → credits."""
    b = _batch(a)
    bdir = Path(a.batch)
    src = Path(a.transactions)
    if not src.exists():
        print(f"Transactions file not found: {src}", file=sys.stderr)
        return EXIT_ARGS
    payload = read_json(src, None)
    items = payload.get("items") if isinstance(payload, dict) else payload
    if not isinstance(items, list):
        print("Transactions file must be the raw `transactions` tool output ({\"items\": [...]}) or a list.", file=sys.stderr)
        return EXIT_ARGS
    try:
        with state_lock(bdir):
            journal = read_json(bdir / "jobs.json", None)
            if not isinstance(journal, dict) or not journal.get("jobs"):
                print("No jobs.json for this batch; reconciliation needs the journal's attempt times.", file=sys.stderr)
                return EXIT_RESULTS
            r = reconcile(b, journal, items, load_presets()["models"].get("display_names", {}))
            journal["credits"] = {k: v for k, v in r.items() if k != "foreign"}
            write_json(bdir / "jobs.json", journal)
    except (ValueError, TimeoutError) as e:
        print(str(e), file=sys.stderr)
        return EXIT_RESULTS
    print(r["note"])
    actual_txt = "ambiguous (see note)" if r["actual"] is None else f"{r['actual']} presumptive ({r['matched']}/{r['submitted_items']} items matched, delta {r['delta']:+})"
    print(f"{b['batch_id']}: estimated {r['estimated']} · actual {actual_txt}"
          + (f" · unmatched items {r['unmatched_items']} (transactions page too short or still pending?)" if r["unmatched_items"] else "")
          + (f" · other spend in the window {r['foreign_spend_in_window']} credits ({len(r['foreign'])} tx, not this batch)" if r["foreign"] else ""))
    if r.get("actual") is None:
        return EXIT_AMBIGUOUS
    return 0 if not r["unmatched_items"] else EXIT_RESULTS
