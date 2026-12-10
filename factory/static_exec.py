# -*- coding: utf-8 -*-
"""Static CLI executor, using the standard jobs journal and hf_cli protocol."""
from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path

import hf_cli as H
import jobs as J
from core import (EXIT_ARGS, EXIT_GUARDRAIL, EXIT_RESULTS, load_registry, now_iso,
                  read_json, state_lock, write_json)
from prompt_builder import GuardrailError, load_presets


def evidence(b, bdir, state):
    return J.evidence_map(b, load_registry(Path(state))["items"], read_json(bdir / "results.json"))


def submit_batch(bdir, state, confirm_credits, log=print):
    """No ledger format changes: static authorization is the explicit batch estimate."""
    bdir, state = Path(bdir), Path(state)
    import meaning as MEANING  # Max 06.11.2026: исполнитель Higgsfield для статики тоже не отправляет партию без решения о смысле
    MEANING.require_sent(bdir)
    b, kind = H.load_gen_batch(bdir)
    if kind != "static":
        raise H.ArgError("gen accepts static batches only")
    if any(it.get('refs') or it.get('effective_snapshot', {}).get('refs') for it in b['items']):
        from refs import HIGGSFIELD_REFUSAL
        raise H.ArgError(HIGGSFIELD_REFUSAL)
    estimate = b["est_credits"]
    if not math.isfinite(estimate) or estimate <= 0 or confirm_credits != math.ceil(estimate):
        raise H.ArgError(f"--confirm-credits must equal the rounded batch estimate: {math.ceil(estimate) if math.isfinite(estimate) else 'invalid'}")
    if any(it["model"] not in ("nano_banana_pro", "gpt_image_2_5", "gpt_image_2") for it in b["items"]):
        raise H.ArgError("gen supports nano_banana_pro, gpt_image_2_5 and gpt_image_2 only")
    if any(not math.isfinite(it["est_credits"]) or it["est_credits"] <= 0 for it in b["items"]) or not math.isclose(sum(it["est_credits"] for it in b["items"]), estimate):
        raise H.ArgError("batch estimate differs from item estimates")
    from pack import planner
    import concepts as C
    from lessons_static import validate_sources
    validate_sources(b, bdir.parent, state)
    presets = load_presets()
    from production import check_submission
    check_submission(b['items'], presets['guardrails'])
    _, blocks = planner().lint_items(b["items"], presets, False)
    flags = [f"{it['id']}: {flag}" for it in b["items"] if it.get("effective_snapshot") for flag in C.conflict_flags(presets, it)]
    # The same policy that later blocks album/export (outputs.copy_policy): never pay for an image that can never ship,
    # even if the plan kept it with --allow-risky (REVIEW-32 P1-1).
    from outputs import copy_policy
    flags += [f"{it['id']}: copy_policy {rule}" for it in b["items"] for rule in copy_policy(it)]
    if blocks or flags:
        raise GuardrailError("lint/audit blocked: " + "; ".join(blocks + flags))
    valid = {it["index"] for it in b["items"]}
    # Recovery replays durable raw responses first; unknown candidates require the
    # full recorded request fingerprint. No prompt-only adoption is allowed.
    H.recover_batch(bdir, state, adopt=True, log=log)
    with state_lock(bdir):
        journal = J.load_jobs(bdir, b)
        ev = evidence(b, bdir, state)
        J.freeze_conflicts(journal, ev)
        J.seed_from_evidence(journal, ev)
        J.save_jobs(bdir, journal, valid)
        if any(r.get("blocked") or r.get("status") in ("unknown", "submitting") or r.get("job_id") in journal.get("disputed_jobs", []) for r in journal["jobs"].values()):
            log("unknown/blocked outcome: no new submissions; inspect status/recover")
            return {"submitted": [], "unknown": [int(k) for k, r in journal["jobs"].items() if r.get("status") in ("unknown", "submitting")], "refused": True}
        todo = [it for it in b["items"] if J.attempt_allowed(journal["jobs"].get(str(it["index"])), ev[it["index"]]) is None]
        exhausted = [(it["index"], "exhausted (3 attempts)") for it in b["items"]
                     if (journal["jobs"].get(str(it["index"])) or {}).get("status") in J.RESUBMITTABLE
                     and J.used_attempts(journal["jobs"].get(str(it["index"])) or {}) >= J.MAX_ATTEMPTS]
    prepared = []
    projected = sum(it["est_credits"] for it in b["items"] if it not in todo)
    for it in todo:
        sch = H.schema(state, it["model"])
        args = H.build_args(b, bdir, journal, it, sch)
        binding = H.send_binding(b, bdir, it, args)
        request_hash = H.final_request(b, bdir, it, args, sch)
        quote = H.quote(it["model"], args)
        if quote is None:
            raise H.ArgError(f"{it['id']}: fresh quote unavailable; nothing submitted")
        projected += max(quote, it["est_credits"])
        prepared.append((it, args, binding, sch, request_hash))
    if math.ceil(projected) > confirm_credits:
        raise H.ArgError(f"fresh CLI quote ~{projected} exceeds confirmed {confirm_credits}; re-plan estimate before gen")
    report = {"submitted": [], "unknown": [], "rejected": [], "refused": exhausted}
    for it, args, binding, sch, request_hash in prepared:
        with state_lock(bdir), state_lock(state):
            H.check_send_binding(b, bdir, it, args, binding)
            H.final_request(b, bdir, it, args, sch, expected=request_hash)
            journal = J.load_jobs(bdir, b)
            ev = evidence(b, bdir, state)
            J.freeze_conflicts(journal, ev)
            from copy import deepcopy
            before_intent = deepcopy(journal)
            refused, aid = J.register_attempt(journal, [it["index"]], ev)
            if not aid:
                J.save_jobs(bdir, journal, valid)
                report["refused"].extend(refused)
                continue
            from vif_assets import digest
            attempt = journal["jobs"][str(it["index"])]["attempts"][-1]
            fingerprint = H.request_fingerprint(it["model"], args, bdir=bdir)
            attempt.update(request_sha256=binding, request_fingerprint=fingerprint,
                           request_fingerprint_sha256=digest(fingerprint), model_schema_sha256=digest(sch))
            J.save_jobs(bdir, journal, valid)  # durable intent BEFORE the paid call
            started = now_iso()
            try:
                code, out, err = H.create_checked(bdir, it, args, sch, binding, request_hash)
            except H.ArgError:
                J.save_jobs(bdir, before_intent, valid)
                raise
            write_json(H._raw_path(bdir, aid, it["index"]), dict(index=it["index"], item=it["id"], attempt=aid,
                       model=it["model"], args=args, started=started, finished=now_iso(), exit=code, stdout=out, stderr=err))
            if os.environ.get("VIF_TEST_CRASH_AFTER_RAW"):
                os._exit(9)
            outcome = H.parse_create(code, out, err)
            rec = H._apply_outcome(state, journal, valid, it["index"], aid, None, outcome)
            J.save_jobs(bdir, journal, valid)
        bucket = {"job": "submitted", "rejected": "rejected"}.get(outcome[0], "unknown")
        report[bucket].append(it["index"])
        log(f"[{it['index']}] {it['id']}: {rec['status']}")
        if outcome[0] != "job":
            break
    return report


def cmd_gen(a):
    try:
        from core import read_json
        if (read_json(Path(a.batch)/'batch.json') or {}).get('mode')=='static_formats':
            raise ValueError('Hybrid format: formats plates prepares textless compose sources; formats render/anim still renders approved sources. Local-only formats need no image generation.')
        if not math.isfinite(a.timeout) or a.timeout < 0 or not math.isfinite(a.interval) or a.interval < 0:
            raise H.ArgError("--timeout and --interval must be finite and nonnegative")
        b, _ = H.load_gen_batch(Path(a.batch))
        import meaning as MEANING  # Max 06.11.2026: без карточки смысла со ссылками на досье креатив не генерируется
        passed = MEANING.send_gate(Path(a.batch), getattr(a, 'meaning', ''), getattr(a, 'no_meaning', ''), geo=getattr(a, 'geo', None))
        print('Разбор смысла: ' + (passed.get('meaning') or ('обход, причина: ' + passed['no_meaning'] if passed.get('no_meaning') else passed.get('exempt', ''))), file=sys.stderr)
        from production import check_submission
        check_submission(b['items'], load_presets()['guardrails'])
        chatgpt = any(it['model'] == 'chatgpt_imagegen' for it in b['items'])
        if chatgpt:
            from executors.chatgpt_codex import submit_batch as subscription_submit
            report = subscription_submit(a.batch, a.state, getattr(a, 'confirm_images', None), a.confirm_credits, a.timeout,
                                         parallel=getattr(a, 'parallel', 1))
            journal = J.load_jobs(Path(a.batch), b)
            waited = J.batch_status(b, journal)
        else:
            if getattr(a, 'confirm_images', None) is not None:
                raise H.ArgError('Higgsfield route refuses --confirm-images; use --confirm-credits N')
            report = submit_batch(a.batch, a.state, a.confirm_credits)
            waited = H.wait_batch(a.batch, a.state, timeout_s=a.timeout, interval_s=a.interval)
        ns = argparse.Namespace(**vars(a))
        ns.results, ns.no_download = None, False
        code = J.cmd_results(ns)
        if code:
            return code
        from outputs import cmd_ingest
        code = cmd_ingest(ns)
        if code:
            return code
        if b.get('mode')=='explore' and b.get('critic','on' if len(b['items'])<=24 else 'off')=='on':
            from lessons_static import critic
            try:critic(a.batch,a.state)
            except (ValueError,OSError,RuntimeError) as exc:
                # Advisory failure is visible, never an approval or a readiness gate.
                print('explore critic pending: '+str(exc),file=sys.stderr)
        from pack import album
        output = album(a.batch, a.state)
        print(f"gen: submitted {len(report['submitted'])}; completed {len(waited['completed'])}; waiting {len(waited['waiting'])}; album {len(output['items'])}; blocked {len(output['blocked'])}")
        # A wait timeout remains a resumable success. Unknown/failed is actionable.
        return EXIT_RESULTS if report.get("rejected") or report.get("refused") or report.get("persistence_errors") or waited["unknown"] or waited["blocked"] or waited["failed"] else 0
    except GuardrailError as exc:
        print(str(exc), file=sys.stderr)
        return EXIT_GUARDRAIL
    except H.ArgError as exc:
        print(str(exc), file=sys.stderr)
        return EXIT_ARGS
    except (H.CliError, OSError, ValueError, TimeoutError) as exc:
        print(str(exc), file=sys.stderr)
        return EXIT_RESULTS
