# -*- coding: utf-8 -*-
"""VIF — video + mixed request layer of the PersProtect content factory (additive; the static CLI factory.py is unchanged).

plan | order | recipes | queue | ledger | cost | submit | wait | recover | release | fetch | status | assemble | timeline | asr | render | qa | package   (see VIDEO.md)
Default namespace: factory/out-vif + factory/state-vif (never factory/out or factory/state).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from core import EXIT_ARGS, EXIT_GUARDRAIL, EXIT_RESULTS, read_json  # noqa: E402,F401
import vif_plan  # noqa: E402
import vif_recipes  # noqa: E402

OUT_DEFAULT = HERE / "out-vif"
STATE_DEFAULT = HERE / "state-vif"
EXIT_BUDGET = 6          # cap / budget / unknown cost: refused before any service call


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        print(f"{self.prog}: {message}", file=sys.stderr)
        sys.exit(EXIT_ARGS)


def _research(a):
    return vif_recipes._UNSET if getattr(a, "research", None) is None else (None if a.research == "none" else a.research)


def _do_plan(a, req):
    try:
        plan = vif_plan.plan_request(req, Path(a.out), Path(a.state), dry=a.dry, research_file=_research(a))
    except vif_plan.PlanError as e:
        print(str(e), file=sys.stderr)
        return EXIT_ARGS
    except TimeoutError as e:
        print(str(e), file=sys.stderr)
        return EXIT_RESULTS
    print(vif_plan.summary(plan))
    if plan["recipe_issues"]:
        print("recipe issues: " + "; ".join(plan["recipe_issues"][:5]), file=sys.stderr)
    return 0


def cmd_plan(a):
    try:
        if a.concept or a.from_file:
            if a.from_file and (a.vary or a.change or a.recipe or a.n != 1):
                raise vif_plan.PlanError('from-file cannot combine with CLI recipe/vary/change/n')
            rows = (json.loads(Path(a.from_file).read_text(encoding='utf-8-sig')) if a.from_file else
                    [{'concept': a.concept, 'recipe': a.recipe, 'vary': a.vary, 'n': a.n, 'change': a.change}])
            from vif_concepts import validate_rows
            validate_rows(rows)
            budgets = {r.get('budget_credits') for r in rows if r.get('budget_credits') is not None}
            if a.budget_credits is not None:
                budgets.add(a.budget_credits)
            if len(budgets) > 1:
                raise vif_plan.PlanError('concept rows/CLI must share a single request budget')
            budget = next(iter(budgets), None)
            import vif_ledger
            if budget is not None and (not vif_ledger._num(budget) or budget <= 0):
                raise vif_plan.PlanError('budget credits must be positive and finite')
            plan = vif_plan.plan_concepts(rows, Path(a.out), Path(a.state), dry=a.dry, research_file=_research(a), disclosure=a.disclosure or "omit")
            from core import write_json, state_lock
            plan['request']['budget_credits'] = budget
            write_json(Path(plan['path']), {k:v for k,v in plan.items() if k != 'path'})
            for meta in plan['batches']:
                bp = Path(meta['dir']) / 'batch.json'
                batch = read_json(bp)
                batch['budget_credits'] = budget
                write_json(bp, batch)
            if not a.dry:
                with state_lock(Path(a.state)):
                    qp = Path(a.state) / 'queue.json'
                    queue = read_json(qp)
                    queue['requests'][plan['request_id']]['budget_credits'] = budget
                    write_json(qp, queue)
            print(vif_plan.summary(plan))
            for note in plan['notes']: print(note, file=sys.stderr)
            return 0
        if a.recipe or a.vary or a.change or a.n != 1 or a.budget_credits is not None:
            raise vif_plan.PlanError('legacy request cannot combine with concept controls')
        req = json.loads(Path(a.request).read_text(encoding="utf-8-sig"))
        if a.disclosure:
            req["disclosure"] = a.disclosure
    except (OSError, ValueError) as e:
        print(f"plan refused: {e}", file=sys.stderr)
        return EXIT_ARGS
    return _do_plan(a, req)


def cmd_order(a):
    try:
        req = vif_plan.parse_order(a.text)
    except (vif_plan.PlanError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return EXIT_ARGS
    return _do_plan(a, req)


def cmd_recipes(a):
    if a.action == "import":
        if not a.file:
            print("recipes import needs --file research/recipes.json", file=sys.stderr)
            return EXIT_ARGS
        try:
            rep = vif_recipes.import_research(a.file, a.dest or vif_recipes.RESEARCH_IMPORT)
        except (OSError, ValueError) as e:
            print(f"research recipes rejected: {e}", file=sys.stderr)
            return EXIT_ARGS
        print(f"imported {len(rep['imported'])} research recipes -> {rep['dest']}: {', '.join(rep['imported'])}")
        for i in rep["issues"]:
            print(f"issue: {i}", file=sys.stderr)
        return 0
    lib = vif_recipes.load_recipes(research_file=_research(a) if a.file is None else a.file)
    if a.json:
        print(json.dumps(lib, ensure_ascii=False, indent=1))
        return 0
    for r in lib["recipes"].values():
        print(f"{r['id']:<28} {r['status']:<27} {r['template']:<18} durations {r.get('durations')}  evidence {len(r.get('evidence', []))}  [{r.get('source')}]")
        print(f"    {r['label']}")
    for i in lib["issues"]:
        print(f"issue: {i}", file=sys.stderr)
    return 0


def cmd_queue(a):
    q = read_json(Path(a.state) / "queue.json", {"requests": {}, "batches": []})
    if a.json:
        print(json.dumps(q, ensure_ascii=False, indent=1))
        return 0
    for b in q["batches"]:
        print(f"{b['request_id']:<16} {b['batch_id']:<18} {b['kind']:<6} ~{b['est_credits']:>6} cr  {b['status']:<12} {b['dir']}")
    print(f"{len(q['requests'])} requests, {len(q['batches'])} batches")
    return 0


def cmd_brand(a):
    """Read-only brand/font preflight for concept renders."""
    from vif_brand import snapshot
    from vif_concepts import brand_snapshot
    from prompt_builder import load_presets
    try:
        print(json.dumps(snapshot(brand_snapshot(load_presets(),True)),ensure_ascii=False,indent=2))
    except ValueError as exc:
        print(str(exc),file=sys.stderr)
        return EXIT_RESULTS
    return 0


def build_parser():
    p = Parser(prog="vif", description="PersProtect video + mixed factory layer")
    sp = p.add_subparsers(dest="cmd", required=True, parser_class=Parser)

    def common(x):
        x.add_argument("--out", default=str(OUT_DEFAULT), help='output root for planned batches and local artifacts')
        x.add_argument("--state", default=str(STATE_DEFAULT), help='registry and journal state root')

    s = sp.add_parser("plan"); common(s)
    from production import add_arguments
    add_arguments(s, refs=False)
    choose = s.add_mutually_exclusive_group(required=True)
    choose.add_argument("--request", help="legacy request JSON (see VIDEO.md)")
    choose.add_argument("--concept", help="concept ID, e.g. C01")
    choose.add_argument("--from-file", help="concept experiment rows JSON array")
    s.add_argument('--budget-credits', type=float, help='planning budget in credits; does not authorize spending'); s.add_argument('--recipe', help='video recipe ID'); s.add_argument('--vary', help='axis to vary independently'); s.add_argument('--n', type=int, default=1, help='number of planned variants or items')
    s.add_argument('--change', action='append', help='axis=value; repeat for independent base controls')
    s.add_argument("--dry", action="store_true", help="plan only, never enqueue (out/dry/<REQ>)")
    s.add_argument("--research", help="research recipes file; 'none' = built-ins only (default: presets/video/recipes_research.json if imported)")
    s.set_defaults(fn=cmd_plan)
    s = sp.add_parser("order"); common(s)
    s.add_argument("text", help="chat shorthand, e.g. \"static 6 angle=spam_calls; video 2 recipe=faceless_voiced_montage duration=15; budget=40\"")
    s.add_argument("--dry", action="store_true", help='check and plan without committing a batch'); s.add_argument("--research", help='local research recipes file')
    s.set_defaults(fn=cmd_order)
    s = sp.add_parser("recipes"); common(s)
    s.add_argument("action", nargs="?", default="list", choices=["list", "import"], help='operation to perform')
    s.add_argument("--file", help='local input file'); s.add_argument("--dest", help='local destination directory or file'); s.add_argument("--research", help='local research recipes file'); s.add_argument("--json", action="store_true", help='print structured JSON')
    s.set_defaults(fn=cmd_recipes)
    s = sp.add_parser("queue"); common(s); s.add_argument("--json", action="store_true", help='print structured JSON'); s.set_defaults(fn=cmd_queue)
    s = sp.add_parser('brand',help='concept numeric brand + packaged Geist hash preflight'); common(s); s.set_defaults(fn=cmd_brand)
    from vif_audit import cmd_audit
    s = sp.add_parser('audit'); common(s); s.add_argument('--batch', required=True, help='batch directory'); s.set_defaults(fn=cmd_audit)
    return p, sp, common


def full_parser():
    """The complete vif CLI: build_parser() plus the commands registered by vif_exec, vif_edit and vif_assemble
    (docs_ref.py generates docs/reference/cli.md from this, so main() and the docs share one tree)."""
    p, sp, common = build_parser()
    import vif_exec
    vif_exec.register(sp, common)
    import vif_edit
    vif_edit.register(sp, common)
    import vif_assemble
    vif_assemble.register(sp, common)
    import lesson_models
    lesson_models.register(sp, common)
    import physical_hook,lesson_avatar,emotion_hook
    physical_hook.register(sp,common);lesson_avatar.register(sp,common);emotion_hook.register(sp,common)
    import voice_video
    voice_video.register(sp,common)
    import ugc_story
    ugc_story.register(sp,common)
    import broll
    broll.register(sp,common)
    import podcast
    podcast.register(sp,common)
    import video_copy
    video_copy.register(sp,common)
    import rescue
    rescue.register(sp,common)
    import mascot_story
    mascot_story.register(sp,common)
    return p


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    p = full_parser()
    a = p.parse_args(argv)
    # Local preflight artifacts cannot be promoted by qa or exported through package.
    if a.cmd == 'package':
        for directory in a.renders.split(','):
            if read_json(Path(directory) / 'timeline.json', {}).get('preflight'):
                print('PREVIEW preflight artifacts cannot be packaged', file=sys.stderr)
                return EXIT_RESULTS
    if a.cmd == 'qa' and read_json(Path(a.render) / 'timeline.json', {}).get('preflight'):
        print('PREVIEW preflight is raster-only, never production QA', file=sys.stderr)
        return EXIT_RESULTS
    result = a.fn(a)
    if a.cmd == 'qa':
        from vif_assemble import bind_qa
        bind_qa(Path(a.render))
    return result


if __name__ == "__main__":
    sys.exit(main())
