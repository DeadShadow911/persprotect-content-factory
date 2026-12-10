"""Offline lesson workflows. Exact bank strings, immutable evidence and separate human decisions."""
from copy import deepcopy
import json
from pathlib import Path
from core import read_json,write_json
from lesson_models import digest,sha
HERE=Path(__file__).resolve().parent
AXES=('hook','angle','format','offer')


def short_bank(p=None):
    from prompt_builder import load_presets
    p=p or load_presets();rows=[]
    for h in p['hooks']:
        if not h.get('use',True) or h.get('status')=='draft' or not 3<=len(h['text'].split())<=10 or not h.get('source') or not h.get('type'):continue
        rows.append(dict(h,awareness=h.get('awareness') or ['PA'],awareness_source='editorial PA classification of a bank pain hook; not customer evidence',approval_basis='existing bank use=true; no new approval'))
    # Interleave angles so a larger category does not crowd out the others.
    groups=[[r for r in rows if r['angle']==a] for a in p['angles']]
    rows=[group[i] for i in range(max(map(len,groups),default=0)) for group in groups if i<len(group)][:80]
    return dict(rows=rows,shortfall=None if len(rows)>=40 else dict(required=40,available=len(rows)),bank_sha256=digest(p['hooks']))


def validate_bank(selection,p):
    if selection.get('bank_sha256')!=digest(p['hooks']):raise ValueError('short bank source changed')
    if not 40<=len(selection.get('rows',[]))<=80:raise ValueError('40..80 eligible bank hooks required')
    if len({r['id'] for r in selection['rows']})!=len(selection['rows']):raise ValueError('duplicate hook')
    originals={h['id']:h for h in p['hooks']}
    for r in selection['rows']:
        h=originals.get(r.get('id'),{})
        if not h.get('use',True) or h.get('status')=='draft' or r.get('text')!=h.get('text') or not 3<=len(r.get('text','').split())<=10 or not r.get('awareness') or not r.get('type') or not r.get('source'):raise ValueError('unapproved, untagged or ungrounded hook')
        if r['source']!=h.get('source') or r['type']!=h.get('type') or r['awareness']!=(h.get('awareness') or ['PA']):raise ValueError('hook grounding/tags differ from bank selection')
    return True


def short_plan(n,out,state,selection=None):
    from prompt_builder import load_presets
    import explore
    p=load_presets();selection=selection or short_bank(p);validate_bank(selection,p)
    ids={r['id'] for r in selection['rows']}
    # Preserve the preset catalog for legacy references; disable selection only.
    for h in p['hooks']:h['use']=h.get('use',True) and h['id'] in ids
    result=explore.plan(n,no_refs=True,out=out,state=state,presets=p)
    result['short_hook_selection']=selection
    return result


def experiment(spec):
    stage=spec.get('stage','hook')
    if stage not in AXES:raise ValueError('unknown experiment stage')
    frozen=deepcopy(spec.get('frozen',{}));values=spec.get('variants',[])
    if set(frozen)!=set(AXES)-{stage} or not all(frozen.values()) or not 2<=len(values)<=10:raise ValueError('freeze every other axis and provide 2..10 variants')
    if any(not isinstance(v,str) or not v.strip() for v in values) or len(set(values))!=len(values):raise ValueError('distinct scalar variants; no hidden axis changes')
    if not spec.get('question') or not spec.get('decision_rule'):raise ValueError('explicit question and user-defined decision rule required')
    rows=[dict(frozen,**{stage:v}) for v in values]
    result=dict(stage=stage,question=spec['question'],decision_rule=spec['decision_rule'],frozen=frozen,variants=values,rows=rows,winner=None,status='awaiting_results',automatic_launch=False)
    result['plan_sha256']=digest(result)
    return result


def advance(plan,decision,next_variants):
    if plan.get('plan_sha256')!=digest({k:v for k,v in plan.items() if k!='plan_sha256'}):raise ValueError('experiment changed')
    if decision.get('plan_sha256')!=plan['plan_sha256'] or decision.get('rule')!=plan['decision_rule'] or not decision.get('evidence') or decision.get('approved_by')!='max':raise ValueError('comparable results and explicit Max decision required')
    results=decision.get('results',[])
    if {r.get('variant') for r in results}!=set(plan['variants']) or any(not r.get('slice') or not r.get('source') or r.get('spend') is None or r.get('events') is None for r in results):raise ValueError('all variants need comparable spend/events evidence')
    if len({digest(r['slice']) for r in results})!=1:raise ValueError('results are not comparable')
    if plan.get('hypothesis_from_lesson'):
        need={'hook','angle','offer','period','setup','event'};fz=plan['frozen']
        if any(not isinstance(r['slice'],dict) or not need<=set(r['slice']) or not all(r['slice'][k] for k in need) or r['slice']['period']!=r.get('period')
               or [r['slice']['hook'],r['slice']['angle'],r['slice']['offer']]!=[fz['hook'],fz['angle'],fz['offer']] for r in results):
            raise ValueError('lesson hypothesis: each slice needs hook, angle and offer of the plan, setup, event and the period its sums cover')
    winner=decision.get('winner')
    if winner not in plan['variants']:raise ValueError('no inferred winner')
    i=AXES.index(plan['stage'])
    if i==len(AXES)-1:return dict(status='complete',winner=winner,decision=decision,automatic_launch=False)
    axis=AXES[i+1];frozen=dict(plan['frozen'],**{plan['stage']:winner});frozen.pop(axis)
    result=experiment(dict(stage=axis,frozen=frozen,variants=next_variants,question='Compare '+axis+' after the approved '+plan['stage']+' decision',decision_rule=plan['decision_rule']))
    result['previous_decision']=deepcopy(decision)
    result['plan_sha256']=digest({k:v for k,v in result.items() if k!='plan_sha256'})
    return result


def video_experiment(spec,out,state):
    from lesson_models import plan
    base=deepcopy(spec['request']);axis=spec['axis'];values=spec['values']
    if base.get('model')!='seedance_2_0' or axis not in ('camera','sound','action') or len(values)!=3 or len(set(values))!=3:raise ValueError('three distinct values on one supported prompt axis; seed unavailable')
    if 'seed' in base.get('params',{}):raise ValueError('Seedance 2.0 has no seed')
    requests=[]
    for value in values:
        req=deepcopy(base);req['prompt_spec'][axis]=value;requests.append(req)
    plans=[plan(req,out,state) for req in requests]
    bound=[p['items'][0]['bound_media'] for p in plans]
    if any(b!=bound[0] for b in bound):raise ValueError('experiment source assets changed')
    result=dict(axis=axis,values=values,requests=requests,plans=plans,assets=bound[0],status='awaiting_generation',qc_rubric=['continuity','readable_text','causal_motion','final_hold'],automatic_spend=False)
    result['experiment_sha256']=digest(result)
    write_json(Path(plans[0]['path']).parent/'experiment.json',result)
    return result


def collect_experiment(experiment,state,runner=None,extractor=None):
    import hf_cli
    from physical_hook import extract_video_frames
    from cp_runtime import codex_json,config
    if experiment.get('experiment_sha256')!=digest({k:v for k,v in experiment.items() if k!='experiment_sha256'}):raise ValueError('experiment changed')
    reviews=[]
    for p in experiment['plans']:
        bdir=Path(p['path']).parent
        actual=read_json(bdir/'batch.json')
        if actual!={k:v for k,v in p.items() if k!='path'}:raise ValueError('experiment generation plan changed')
        fetched=hf_cli.fetch_batch(bdir,state=state,log=lambda *a:None)
        if fetched.get('missing') or fetched.get('rejected'):raise ValueError('all three videos must be fetched and verified before QC')
        media=read_json(bdir/'media.json',{})
        record=media.get('0',{});file=bdir/record.get('path','')
        if not file.is_file() or sha(file)!=record.get('sha256'):raise ValueError('completed, verified experiment video required')
        folder=bdir/'experiment-qc';folder.mkdir(exist_ok=True)
        frames=(extractor or extract_video_frames)(file,folder)
        from imagecheck import verify_image
        if len(frames)<4 or any(not verify_image(f)['ok'] for f in frames):raise ValueError('decoded chronological video frames required')
        video_sha=sha(file);frame_hashes=[sha(f) for f in frames]
        prompt='Inspect chronological frames. Return JSON {checks:{'+','.join(experiment['qc_rubric'])+':boolean},defects:[{criterion,observation,fix}],keep:[anchors]}. Same rubric for all three variants.'
        answer=(runner or codex_json)(prompt,frames,state,model=config()['critic_model'])
        if set(answer.get('checks',{}))!=set(experiment['qc_rubric']) or any(type(v) is not bool for v in answer['checks'].values()):raise ValueError('complete common QC required')
        for defect in answer.get('defects',[]):
            if defect.get('criterion') not in experiment['qc_rubric'] or not defect.get('observation') or not defect.get('fix'):raise ValueError('defect must bind observation and revision')
        if any(not v for v in answer['checks'].values()) and not answer.get('defects'):raise ValueError('failed QC without cause')
        if not answer.get('keep') or sha(file)!=video_sha or [sha(f) for f in frames]!=frame_hashes:raise ValueError('QC assets changed or preservation anchors absent')
        reviews.append(dict(answer,video_sha256=sha(file),request_sha256=p['request_sha256'],frames=[dict(path=str(f),sha256=sha(f)) for f in frames]))
    best=min(range(3),key=lambda i:len(reviews[i].get('defects',[])))
    review=reviews[best];revision=None
    if review.get('defects'):
        from physical_hook import revise
        revision=revise({'model':'seedance_2_0'},[d['fix'] for d in review['defects'][:3]],review['keep'])
    result=dict(reviews=reviews,suggested=best,revision=revision,human_verdict='pending',automatic_spend=False)
    write_json(Path(experiment['plans'][0]['path']).parent/'experiment-qc.json',result)
    return result


def cmd(a):
    try:
        spec=read_json(a.file) if a.file else {}
        if a.action=='short-bank':result=short_bank()
        elif a.action=='short-plan':result=short_plan(spec.get('n',8),a.out,a.state,spec.get('selection'))
        elif a.action=='experiment':result=experiment(spec)
        elif a.action=='advance':result=advance(spec['plan'],spec['decision'],spec['next_variants'])
        elif a.action=='video-experiment':result=video_experiment(spec,a.out,a.state)
        else:result=collect_experiment(spec,a.state)
        if a.save:write_json(a.save,result)
        print(json.dumps(result,ensure_ascii=False,indent=2));return 0
    except (ValueError,KeyError,OSError) as exc:print(str(exc));return 3


def register(sp,common):
    p=sp.add_parser('lesson-workflow',help='offline bank and experiment coordinators');sub=p.add_subparsers(dest='action',required=True)
    for action in ('short-bank','short-plan','experiment','advance','video-experiment','video-collect'):
        s=sub.add_parser(action,help=action);common(s);s.set_defaults(fn=cmd)
        s.add_argument('--file',required=action!='short-bank',help='local workflow JSON');s.add_argument('--save',help='local result JSON')
