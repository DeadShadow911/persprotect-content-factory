"""Lessons 6 and 7, "why it works": the lesson's claim (an emotion read in the first seconds holds attention; a diagnostic preview
reads as a tool, not an ad, and earns trust) is treated as a hypothesis, never as a fact.

`plan` freezes hook, angle and offer and compares the lesson's format with a control format (lesson_workflows.experiment; the
decision rule is the project's creative criterion from presets/criteria.json, the decision itself is Max's). `report` joins the ad
results the learn snapshot carries to factory files of the lesson format and of the control format — by the factory ID that the
export of each route registers (state/registry.json for statics, state-vif/registry.json for lesson-6 clips). With the saved plan
(`--plan`) only files with the plan's hook and angle count; with a fresh snapshot and the same run window in both groups the report drafts the
decision record for `lesson-workflow advance` without a comparable `slice` — Max confirms offer, setup, event and attribution, then
fills the slice, the winner, the evidence and his approval.
It says plainly when there is not enough data, when the snapshot is stale and which metric the snapshot cannot measure.
Nothing is launched, nothing is spent.
"""
import json
from pathlib import Path
import sys

from core import HERE, read_json, write_json

FORMATS = {'L7': dict(lesson='diagnostic_preview', control='character_text', metric='CTR and quiz starts (attention, trust) → purchases'),
           'L10': dict(lesson='wall_text', control='character_text', metric='retention / read completion → first purchases; CTR does not prove reading'),
           'L8': dict(lesson='ugc_story', control='ugc_talking_presenter', metric='trust survey and 3-second retention → first purchases; CTR is not trust'),
           'L6': dict(lesson='emotion_hook', control='ugc_talking_presenter', metric='3-second hold / hook rate (attention) → purchases')}
NOT_MEASURED = {'L6': '3-second hold / hook rate: the learn snapshot carries no video-view counts, so it is not measured here; clicks and leads are the closest steps',
                'L10': 'not_measured: retention and read completion are absent from learn; no conclusion about reading, organic feel or effectiveness',
                'L8': 'not_measured: trust survey, retention and first-purchase event verification are absent; CTR does not measure trust',
                'L7': 'quiz starts: not in the learn snapshot; leads (the quiz step after the first screen) are the closest step'}


def rule_text(preset_dir=HERE / 'presets'):
    crit = read_json(Path(preset_dir) / 'criteria.json')
    w, lo = crit['winner'], crit['loser']
    return (f"winner: ≥ {w['min_purchases']} purchases at CPA ≤ ${w['max_cpa']}; stop: ${lo['min_spend_no_purchase']} without a purchase; "
            'compare only variants with the same hook, angle and offer, the same period and the same campaign setup')


def plan(lesson, hook, angle, offer, control=None, state=None, experiment_kind='format', batch=None, root=HERE):
    """The lesson_workflows experiment with the lesson tag; the hash is recomputed after tagging, so `advance` accepts the plan.
    With a state folder the plan is also saved (state/hypotheses/) for `report --plan`."""
    from lesson_workflows import experiment
    from lesson_models import digest
    if experiment_kind == 'texts':
        if lesson != 'L10' or not batch:
            raise ValueError('texts experiment needs L10 and an approved wall-text --batch')
        return wall_plan(batch, offer, state, root)
    paragraph = None
    if lesson == 'L10':
        import wall_text as W
        paragraph = W.paragraph(hook, root)
        if paragraph['angle'] != angle:
            raise ValueError('L10 angle must match the approved paragraph')
    f = FORMATS[lesson]
    result = dict(experiment(dict(stage='format', frozen=dict(hook=hook, angle=angle, offer=offer), variants=[f['lesson'], control or f['control']],
                                  question=f"Does the lesson-{lesson[1:]} format beat {control or f['control']} at the same hook, angle and offer? Metric: {f['metric']}",
                                  decision_rule=rule_text())), lesson=lesson, hypothesis_from_lesson=True)
    if paragraph:
        result['text_sha256'] = W.text_sha(paragraph['text'])
        result['not_measured'] = NOT_MEASURED['L10']
    result['plan_sha256'] = digest({k: v for k, v in result.items() if k != 'plan_sha256'})
    if state:
        path = Path(state) / 'hypotheses' / f"{lesson}-{hook}-{angle}-{result['plan_sha256'][:8]}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        write_json(path, result)
        result = dict(result, path=str(path))
    return result


def load_plan(path, lesson):
    from lesson_models import digest
    data = read_json(Path(path), None)
    if not isinstance(data, dict) or data.get('plan_sha256') != digest({k: v for k, v in data.items() if k != 'plan_sha256'}):
        raise ValueError('hypothesis plan missing or changed')
    if data.get('lesson') != lesson or data.get('stage') not in (('format', 'paragraph') if lesson == 'L10' else ('format',)):
        raise ValueError('the plan belongs to another lesson or stage')
    return data


def group(rows):
    spend = round(sum(r['spend'] for r in rows), 2)
    buys = sum(r['purchases'] for r in rows)
    clicks = sum(r.get('clicks') or 0 for r in rows)
    leads = sum(r.get('leads') or 0 for r in rows)
    shows = sum(r.get('impressions') or 0 for r in rows)
    days = [d for r in rows for d in (r.get('first_day'), r.get('last_day')) if d]
    return dict(files=len(rows), spend=spend, purchases=buys, cpa=round(spend / buys, 2) if buys else None, clicks=clicks, leads=leads,
                impressions=shows, ctr=round(clicks / shows, 4) if shows else None,
                cpc=round(spend / clicks, 2) if clicks else None, cpl=round(spend / leads, 2) if leads else None,
                period=[min(days), max(days)] if days else None, ids=[r['id'] for r in rows][:20])


def verdict(g, crit):
    w, lo = crit['winner'], crit['loser']
    if g['files'] == 0:
        return 'no files of this group in the ads yet'
    if g['purchases'] >= w['min_purchases'] and g['cpa'] is not None and g['cpa'] <= w['max_cpa']:
        return 'meets the winner criterion'
    if g['purchases'] == 0 and g['spend'] >= lo['min_spend_no_purchase']:
        return 'meets the stop rule'
    return 'not enough data for a decision'


def registries(*states):
    """Factory files are registered where their route exports them: statics in state/, lesson-6 clips in state-vif/ (vif.py)."""
    items = {}
    for st in states:
        if st:
            items.update((read_json(Path(st) / 'registry.json', {'items': {}}) or {}).get('items') or {})
    return items


def report(lesson, state, preset_dir=HERE / 'presets', plan_path=None, vif_state=HERE / 'state-vif'):
    import learn
    f = FORMATS[lesson]
    hyp = load_plan(plan_path, lesson) if plan_path else None
    if lesson == 'L10' and hyp and hyp['stage'] == 'paragraph':
        return wall_report(hyp, state, preset_dir)
    snap = learn.load_latest(state)
    if not snap:
        return dict(lesson=lesson, status='no_snapshot', not_measured=NOT_MEASURED[lesson], note='run `learn fetch` first; no ad data, no conclusion')
    analysis = learn.analyze(snap, Path(preset_dir), Path(state))
    registry = registries(vif_state, state, Path(state)/'wall-text' if lesson == 'L10' else None)
    concepts = {c['id']: c for c in analysis.get('concepts') or []}
    rows = []
    for it in analysis['factory_items']:
        rec = registry.get(it['id']) or next((v for k, v in registry.items() if k.startswith(it['id'] + '_')), None) or {}
        c = concepts.get(it['id']) or {}
        rows.append(dict(it, format=rec.get('format'), angle=rec.get('angle'), hook_id=rec.get('hook_id') or it.get('hook_id'),
                         clicks=c.get('clicks'), leads=c.get('leads'), impressions=c.get('impressions'), first_day=c.get('first_day'), last_day=c.get('last_day'),
                         **({'text_sha256':rec.get('text_sha256')} if lesson == 'L10' else {})))
    if lesson == 'L10':
        rows.extend(wall_rows(analysis, state))
    test_fmt, control_fmt = hyp['variants'] if hyp else (f['lesson'], f['control'])
    if hyp:
        def same(r):
            return (r['hook_id'] == hyp['frozen']['hook'] and r['angle'] == hyp['frozen']['angle'] and
                    (lesson != 'L10' or r.get('text_sha256') == hyp.get('text_sha256')))
    else:
        def same(r):
            return True
    test = [r for r in rows if r['format'] == test_fmt and same(r)]
    control = [r for r in rows if r['format'] == control_fmt and same(r)]
    skipped = [r['id'] for r in rows if r['format'] in (test_fmt, control_fmt) and not same(r)]
    crit = read_json(Path(preset_dir) / 'criteria.json')
    gt, gc = group(test), group(control)
    # The snapshot sums each file over its whole run; sums over different windows are not comparable and cannot be re-cut here.
    status = ('comparability_not_checked' if not hyp else 'awaiting_results' if not (gt['spend'] and gc['spend'])
              else 'stale_snapshot' if analysis['stale'] else 'periods_differ' if gt['period'] != gc['period'] else 'awaiting_max_conditions')
    out = dict(lesson=lesson, hypothesis=f['metric'], snapshot_date=analysis['date'], stale=analysis['stale'], status=status,
               lesson_format=dict(gt, verdict=verdict(gt, crit)), control_format=dict(gc, verdict=verdict(gc, crit)), rule=rule_text(preset_dir),
               not_measured=NOT_MEASURED[lesson], skipped_other_hook_or_angle=skipped[:20],
               note=('the snapshot is stale: refresh learn before reading anything into it; ' if analysis['stale'] else '')
                    + ('files matched to the plan by registered hook and angle; offer, period and campaign setup are not in the registry, Max confirms them; '
                       if hyp else 'pass --plan to match files by the plan hook and angle; ')
                    + 'a decision needs Max (lesson-workflow advance), not this summary alone')
    if status == 'awaiting_max_conditions':
        # The registry knows hook and angle only. Offer, campaign setup, audience, optimisation event and attribution are not in the data:
        # the results carry no `slice` until Max confirms them, so `lesson-workflow advance` refuses the draft as it stands.
        src = 'learn snapshot ' + str(snap.get('observed_at') or analysis['date'])
        known = dict(hook=hyp['frozen']['hook'], angle=hyp['frozen']['angle'], snapshot_date=analysis['date'], period=gt['period'])
        out['decision_draft'] = dict(plan_sha256=hyp['plan_sha256'], rule=hyp['decision_rule'], winner=None, evidence=None, approved_by=None,
                                     known=known, conditions_to_confirm=['offer ' + hyp['frozen']['offer'] + ' in both groups', 'same campaign setup and audience',
                                                                         'same optimisation event and attribution', 'same currency'],
                                     results=[dict(variant=test_fmt, slice=None, source=src, spend=gt['spend'], events=gt['purchases'], period=gt['period']),
                                              dict(variant=control_fmt, slice=None, source=src, spend=gc['spend'], events=gc['purchases'], period=gc['period'])])
    return out


def wall_plan(batch, offer, state=None, root=HERE):
    """Whole paragraph variants on one frozen background; never label it A vs B."""
    import wall_text as W
    data = W.load_pack(batch, root)
    if len(data['specs']) < 2 or not offer:
        raise ValueError('two or more approved text variants and an offer required')
    result = dict(lesson='L10', stage='paragraph', experiment='texts_on_one_background',
                  variants=[s['id'] for s in data['specs']], pack_sha256=data['pack_sha256'],
                  frozen=dict(shared_sha256=data['shared_sha256'], offer=offer),
                  text_sha256={s['id']:s['text_sha256'] for s in data['specs']},
                  question='Compare whole paragraph variants on one background; patterns and angles may interact.',
                  decision_rule='Max confirms comparable spend, first purchases, period, GEO/audience, funnel, offer, event and attribution.',
                  not_measured=NOT_MEASURED['L10'], winner=None, status='awaiting_results', automatic_launch=False)
    result['plan_sha256'] = W.digest(result)
    if state:
        path = W.local(Path(state)/'hypotheses'/('L10-texts-'+result['plan_sha256'][:8]+'.json'))
        write_json(path, result)
        return dict(result, path=str(path))
    return result


def wall_rows(analysis, state):
    """Exact exported filename mapping; do not change legacy learn ID parsing."""
    registry = registries(Path(state)/'wall-text')
    rows = []
    for it in analysis.get('files', []):
        iid = Path(it['name']).stem
        rec = registry.get(iid)
        if not rec or Path(rec.get('file','')).stem != iid:
            continue
        rows.append(dict(it, id=iid, format=rec['format'], angle=rec['angle'], hook_id=rec['hook_id'],
                         text_sha256=rec['text_sha256'], pack_sha256=rec['pack_sha256']))
    return rows


def wall_report(hyp, state, preset_dir=HERE/'presets'):
    import learn
    snap = learn.load_latest(state)
    result = dict(lesson='L10', experiment='texts_on_one_background', not_measured=NOT_MEASURED['L10'],
                  winner=None, conclusion=None, status='no_snapshot', groups={},
                  comparability='requires verified mapping, period, currency, attribution and first-purchase event')
    if not snap:
        return result
    analysis = learn.analyze(snap, Path(preset_dir), Path(state))
    groups = {v: [] for v in hyp['variants']}
    for item in wall_rows(analysis, state):
        if (item['pack_sha256'] == hyp['pack_sha256'] and item['hook_id'] in groups and
                item['text_sha256'] == hyp['text_sha256'][item['hook_id']]):
            groups[item['hook_id']].append(item)
    result.update(status='stale_snapshot' if analysis['stale'] else 'awaiting_comparable_results',
                  groups={v:group(rows) for v, rows in groups.items()}, snapshot_date=analysis['date'])
    return result


def cmd(a):
    try:
        if a.action == 'plan':
            result = plan(a.lesson, a.hook, a.angle, a.offer, a.control, a.state, a.experiment, a.batch)
        else:
            result = report(a.lesson, a.state, plan_path=a.plan, vif_state=a.vif_state)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, KeyError) as exc:
        print(str(exc), file=sys.stderr)
        return 3


def register(sp, common):
    p = sp.add_parser('lesson-hypothesis', help="lessons 6–7 'why it works' as a testable hypothesis: experiment plan and results report, no launch")
    sub = p.add_subparsers(dest='action', required=True)
    for name, text in (('plan', 'freeze hook, angle and offer; compare the lesson format with a control format; saves the plan'),
                       ('report', 'ad results of the lesson format vs the control format from the learn snapshot')):
        s = sub.add_parser(name, help=text)
        common(s)
        s.set_defaults(fn=cmd)
        s.add_argument('--lesson', required=True, choices=sorted(FORMATS), help='L6 or L7')
        if name == 'plan':
            s.add_argument('--hook', required=True, help='bank hook ID kept the same in every variant')
            s.add_argument('--angle', required=True, help='product angle kept the same')
            s.add_argument('--offer', required=True, help='offer/landing kept the same')
            s.add_argument('--control', help='control format (default: character_text for L7, ugc_talking_presenter for L6)')
            s.add_argument('--experiment', choices=['format', 'texts'], default='format', help='L10: format against control or whole texts on one background')
            s.add_argument('--batch', help='L10 texts: approved wall-text pack folder')
        else:
            s.add_argument('--plan', help='saved plan (state/hypotheses/…json): match files by its hook and angle, draft the decision record')
            s.add_argument('--vif-state', default=str(HERE / 'state-vif'), help='video state root whose registry holds exported lesson-6 clips')
