# -*- coding: utf-8 -*-
"""VIF executor CLI: spend ledger commands (+ the Higgsfield CLI bridge, see hf_cli.py)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from core import EXIT_ARGS  # noqa: E402
import vif_ledger as L  # noqa: E402

EXIT_BUDGET = 6
EXIT_UNKNOWN = 7
EXIT_REJECTED = 8
EXIT_REFUSED = 9
EXIT_PARTIAL = 10
EXIT_NOT_READY = 11
EXIT_NO_CREATE = 12


def _selection(a):
    return dict(indexes=_indexes(getattr(a, 'index', None)), phase=getattr(a, 'phase', None), outputs=getattr(a, 'outputs', None))


def cmd_ledger(a):
    try:
        if a.action == "init":
            if a.cap is None or not a.note:
                print("ledger init needs --cap N and --note <who approved it>", file=sys.stderr)
                return EXIT_ARGS
            d = L.init(a.state, a.cap, a.note)
            print(f"ledger cap {d['cap']} credits ({Path(a.state) / 'ledger' / 'ledger.json'})")
        elif a.action == "set-cap":
            if a.cap is None:
                print("ledger set-cap needs --cap N", file=sys.stderr)
                return EXIT_ARGS
            d = L.set_cap(a.state, a.cap, a.note or "", allow_raise=a.allow_raise)
            print(f"ledger cap now {d['cap']}")
        elif a.action == 'budget':
            if a.budget_action != 'add':
                raise L.BudgetError('ledger budget requires add')
            line = L.add_budget(a.state, a.name, a.credits, a.approval)
            print(json.dumps(dict(name=a.name, **line), ensure_ascii=False))
        else:
            s = L.summary(a.state)
            if a.json:
                print(json.dumps(s, ensure_ascii=False, indent=1))
            else:
                print(f"cap {s['cap']} · held {s['held']} (reserved {s['reserved']}, committed {s['committed']}, unknown {s['unknown']}) · "
                      f"released {s['released']} · remaining {s['remaining']} · actual known {s['actual_known']} "
                      f"({s['actual_unknown_count']} committed/unknown entries without actual)")
    except L.BudgetError as e:
        print(str(e), file=sys.stderr)
        return EXIT_BUDGET
    return 0


def _indexes(text):
    if not text:
        return None
    try:
        return sorted({int(x) for x in text.split(",") if x.strip()})
    except ValueError:
        raise ValueError("indexes must be comma-separated integers")


def _guard(fn):
    def run(a):
        import hf_cli
        try:
            return fn(a, hf_cli)
        except L.BudgetError as e:
            print(f"refused (budget): {e}", file=sys.stderr)
            return EXIT_BUDGET
        except hf_cli.CliError as e:
            print(f"higgsfield CLI unavailable: {e}", file=sys.stderr)
            return EXIT_ARGS
        except (hf_cli.ArgError, ValueError) as e:
            print(str(e), file=sys.stderr)
            return EXIT_REFUSED if isinstance(e, hf_cli.PhaseError) else EXIT_ARGS
        except TimeoutError as e:
            print(str(e), file=sys.stderr)
            return 4
    return run


@_guard
def cmd_submit(a, H):
    import meaning as MEANING  # Max 06.11.2026: видео тоже не генерируется без карточки смысла со ссылками на досье
    passed = MEANING.send_gate(Path(a.batch), getattr(a, 'meaning', ''), getattr(a, 'no_meaning', ''), geo=getattr(a, 'geo', None))
    print('meaning: ' + (passed.get('meaning') or ('bypass, reason: ' + passed['no_meaning'] if passed.get('no_meaning') else passed.get('exempt', ''))), file=sys.stderr)
    rep = H.submit_batch(a.batch, a.state, limit=a.limit, **_selection(a),
                         budget_name=getattr(a, 'budget_name', None), override_order=getattr(a, 'override_order', False), note=getattr(a, 'note', None),confirm_credits=getattr(a,'confirm_credits',None))
    print(f"submitted {len(rep['submitted'])} · rejected before creation {len(rep['rejected'])} · unknown {len(rep['unknown'])} · "
          f"arg errors {len(rep['arg_errors'])} · refused {len(rep['refused'])}")
    if rep["unknown"]:
        print(f"unknown outcome for {rep['unknown']}: NOT resubmitted; run `vif.py recover --batch {a.batch}`")
    for e in rep["arg_errors"]:
        print(e, file=sys.stderr)
    if rep['unknown']: return EXIT_UNKNOWN
    if rep['submitted'] and any(rep[k] for k in ('rejected', 'arg_errors', 'refused')): return EXIT_PARTIAL
    if rep['rejected']: return EXIT_REJECTED
    if rep['arg_errors']: return EXIT_ARGS
    if rep['refused']: return EXIT_REFUSED
    if not rep['submitted']: return EXIT_NO_CREATE
    b, _ = H.load_gen_batch(Path(a.batch))
    if b.get('concept_bridge') and rep['pending']: return EXIT_PARTIAL
    return 0


@_guard
def cmd_wait(a, H):
    st = H.wait_batch(a.batch, a.state, timeout_s=a.timeout, interval_s=a.interval, **_selection(a))
    print(f"completed {st['completed']} · failed {st['failed']} · waiting {st['waiting']}")
    if st["waiting"]:
        print("still waiting (a wait timeout is not a failure): rerun `vif.py wait` later; nothing is resubmitted")
    for i, e in st["errors"].items():
        print(f"[{i}] get error: {e}", file=sys.stderr)
    if st['unknown']: return EXIT_UNKNOWN
    if st['blocked']: return EXIT_REFUSED
    if st['rejected']: return EXIT_REJECTED
    if st['errors'] or st['failed']: return 4
    return EXIT_NOT_READY if st['incomplete'] else 0


@_guard
def cmd_recover(a, H):
    rep = H.recover_batch(a.batch, a.state, adopt=a.adopt)
    print(f"recovered from saved raw responses {rep['merged_raw']} · marked unknown {rep['marked_unknown']} · adopted {rep['adopted']}")
    return 0


@_guard
def cmd_release(a, H):
    if not a.note:
        print("release needs --note with what was checked in Higgsfield (proof that no job exists)", file=sys.stderr)
        return EXIT_ARGS
    refused = H.release_index(a.batch, a.state, int(a.index), a.note)
    if refused:
        print(f"not released: {refused}", file=sys.stderr)
        return EXIT_ARGS
    print(f"index {a.index} released; a new submit is allowed")
    return 0


@_guard
def cmd_fetch(a, H):
    import subprocess
    b, kind = H.load_gen_batch(Path(a.batch))
    if kind == "static":
        static_state = str(Path(a.state) / "static")
        for step in (["results"], ["ingest"]):
            r = subprocess.run([sys.executable, str(HERE / "factory.py"), *step, "--batch", a.batch, "--state", static_state,
                                "--out", str(Path(a.batch).parent)], text=True, encoding="utf-8")
            if r.returncode != 0:
                return r.returncode
        return 0
    rep = H.fetch_batch(a.batch, state=a.state, **_selection(a))
    print(f"fetched {rep['fetched']} · already present {rep['kept']} · rejected {len(rep['rejected'])}")
    for source in rep.get('static_sources',[]):
        print(f"static source {source['id']} · batch {source['batch']} · state {source['state']} · own human verdict required")
    if rep['rejected']: return EXIT_PARTIAL if rep['fetched'] or rep['kept'] else 4
    if rep['missing']:
        journal = H.J.load_jobs(Path(a.batch), H._mini(b))
        from vif_assets import canonical_index
        records = [journal['jobs'].get(str(canonical_index(b['items'], i) if b.get('concept_bridge') else i)) or {}
                   for i in rep['missing']]
        if any(r.get('status') in ('unknown', 'submitting') for r in records): return EXIT_UNKNOWN
        if any(r.get('blocked') or r.get('job_id') in journal.get('disputed_jobs', []) for r in records): return EXIT_REFUSED
        if any(r.get('status') == 'submission_failed' for r in records): return EXIT_REJECTED
        if any(r.get('status') == 'failed' for r in records): return 4
        return EXIT_PARTIAL if rep['fetched'] or rep['kept'] else EXIT_NOT_READY
    return 0 if rep['fetched'] or rep['kept'] else EXIT_NOT_READY


@_guard
def cmd_review_media(a,H):
    print(json.dumps(H.review_media(a.batch,[int(x) for x in a.index.split(',')],a.reviewer,a.evidence),ensure_ascii=False))
    return 0


@_guard
def cmd_status(a, H):
    s = H.batch_status(a.batch, a.state)
    if a.json:
        print(json.dumps(s, ensure_ascii=False, indent=1))
        return 0
    for r in s["items"]:
        print(f"[{r['index']:2}] {r['id']:<28} {r['model']:<16} {r['status']:<18} {'ready' if r['submittable'] else ('deps' if not r['deps_ready'] else '-'):<6} "
              f"{'fetched' if r['fetched'] else ''}{' BLOCKED ' + r['blocked'] if r['blocked'] else ''}")
    return 0


@_guard
def cmd_cost(a, H):
    """Quote every currently submittable item with the exact args (free `generate cost`); reserves nothing."""
    b, kind = H.load_gen_batch(Path(a.batch))
    H.copy_gate(b, Path(a.batch))
    if b.get('concept_bridge'):
        from vif_assets import forecast
        for row in forecast(H.read_json(Path(a.batch) / 'outputs.json'), b['items']):
            print(f"{row['id']} {row['label']}: new {','.join(row['new_stages']) or '-'}; reused {','.join(row['reused_stages']) or '-'}; hint {row['credits']:.2f} credits")
        print(f"full incremental DAG hint: {b['est_credits']:.2f} credits (dated hints, not fresh quotes)")
        if b.get('dry'):
            return 0
    todo, journal = H.submittable(b, kind, Path(a.batch), Path(a.state))
    total, unknown = 0.0, []
    media_info = H.read_json(Path(a.batch) / "media.json", {}) or {}
    for it in todo:
        args = H.build_args(b, Path(a.batch), journal, it, H.schema(a.state, it["model"]), media_info)
        binding = H.send_binding(b, Path(a.batch), it, args)
        q = H.quote(it["model"], args)
        H.check_send_binding(b, Path(a.batch), it, args, binding)
        print(f"[{it['index']}] {it['id']:<28} {it['model']:<16} quote {q} · hint {it.get('est_credits')}")
        if q is None:
            unknown.append(it["index"])
        else:
            total += max(q, it.get("est_credits") or 0)
    print(f"reserve needed for {len(todo)} submittable items: {round(total, 2)} credits" + (f"; unknown cost for {unknown} (would be refused)" if unknown else ""))
    return 0


def register(sp, common):
    review=sp.add_parser('review-media',help='Max approves identity reuse of exact fetched own results before the next wave')
    common(review);review.set_defaults(fn=cmd_review_media)
    review.add_argument('--batch',required=True,help='batch directory')
    review.add_argument('--index',required=True,help='comma-separated fetched indexes inspected by Max')
    review.add_argument('--reviewer',required=True,choices=['max'],help='explicit human reviewer')
    review.add_argument('--evidence',required=True,help='Max decision to reuse these exact files as identity references')
    for name, fn in (("submit", cmd_submit), ("wait", cmd_wait), ("recover", cmd_recover), ("release", cmd_release), ("fetch", cmd_fetch),
                     ("status", cmd_status), ("cost", cmd_cost)):
        s = sp.add_parser(name, help="spends credits only after explicit user consent" if name == "submit" else None,
                          description="Submit spends credits only after explicit user consent." if name == "submit" else None)
        common(s); s.add_argument("--batch", required=True, help='batch directory'); s.set_defaults(fn=fn)
        if name in ('submit', 'wait', 'fetch'):
            s.add_argument('--phase', help='output experiment label, e.g. A')
            s.add_argument('--outputs', help='comma-separated output ids')
            if name != 'submit': s.add_argument('--index', help='comma-separated indexes')
        if name == "submit":
            s.add_argument('--confirm-credits',type=float,help='explicit Max go amount for lesson model plans; cap is not consent')
            s.add_argument('--budget-name', help='approved ledger budget name')
            s.add_argument('--override-order', action='store_true', help='override phase order only with explicit user consent and a note'); s.add_argument('--note', help='evidence or explanation for this operation')
            s.add_argument("--index", help="comma-separated indexes (default: every submittable one)")
            s.add_argument("--limit", type=int, help="submit at most N items this run")
            s.add_argument('--meaning', default='', help='meaning card with dossier refs (factory.py meaning check); a new batch is refused without it')
            s.add_argument('--no-meaning', default='', help='deliberate bypass of the meaning check: the reason goes to meaning.json of the batch')
            s.add_argument('--geo', default='', help='audience country, e.g. US or AU,CA,GB: a removal promise is US-only')
        if name == "wait":
            s.add_argument("--timeout", type=float, default=600, help='maximum wait in seconds'); s.add_argument("--interval", type=float, default=5, help='seconds between status polls')
        if name == "recover":
            s.add_argument("--adopt", action="store_true", help="adopt the single exact candidate job (full recorded request fingerprint; get/result URL verified)")
        if name == "release":
            s.add_argument("--index", required=True, help='item indexes for this operation'); s.add_argument("--note", help='evidence or explanation for this operation')
        if name == "status":
            s.add_argument("--json", action="store_true", help='print structured JSON')
    s = sp.add_parser("ledger"); common(s)
    s.add_argument("action", choices=["init", "show", "set-cap", "budget"], help='operation to perform')
    s.add_argument('budget_action', nargs='?', choices=['add'], help='named budget operation')
    s.add_argument('--name', help='named ledger budget'); s.add_argument('--credits', type=float, help='credit amount for the named budget'); s.add_argument('--approval', help='explicit user approval evidence')
    s.add_argument("--cap", type=float, help='ledger credit ceiling'); s.add_argument("--note", help='evidence or explanation for this operation'); s.add_argument("--allow-raise", action="store_true", help='raise the ledger cap only after explicit user consent'); s.add_argument("--json", action="store_true", help='print structured JSON')
    s.set_defaults(fn=cmd_ledger)
