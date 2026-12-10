"""Offline experiment memory: studio reservations and hash-bound completed QA."""
from pathlib import Path
import math

from core import HERE, load_registry, now_iso, read_json, state_lock, write_json
import static_formats as S


def registry(state):
    return read_json(Path(state)/'experiments.json',{'schema_version':1,'experiments':[]})


def tried_formats(state):
    records=registry(state)['experiments'];rows=S.catalogue(state)
    # Unknown historical IDs remain visible; known IDs are matched by execution.
    tried={r['format'] for r in records if r['format'] not in rows}
    fingerprints={r.get('execution_sha256') or S.execution_fingerprint(rows[r['format']]) for r in records
                  if r.get('execution_sha256') or r.get('format') in rows}
    return tried|{fid for fid,row in rows.items() if S.execution_fingerprint(row) in fingerprints}


def record_plan(batch,state):
    """Reserve studio combinations for novelty, without claiming a rendered PASS."""
    from static_format_plan import digest
    with state_lock(state):
        data=registry(state);existing={r['creative_id']:r for r in data['experiments']}
        for item in batch['items']:
            s=item['effective_snapshot'];iid=item['id']
            if iid in existing:continue
            existing[iid]=dict(creative_id=iid,date=now_iso(),batch=batch['batch_id'],status='planned',
                format=s['format'],execution_sha256=S.execution_fingerprint(s['static_format']),
                text_layout=s['text_layout'],render_style=s['render_style'],typography=s['typography'],
                scene=s.get('scene'),persona=s.get('persona'),emotion=s.get('emotion'),ratio=s['ratio'],brand=s['brand'],
                hook=s['hook_id'],concept=s['concept_ref'],spec_sha256=digest(item),cp_verdict=None,learn_result=None)
        data['experiments']=sorted(existing.values(),key=lambda r:(r['date'],r['batch'],r['creative_id']))
        write_json(Path(state)/'experiments.json',data)
    return data


def own_results(state, presets):
    import learn
    state=Path(state)
    snapshot=learn.load_latest(state)
    if not snapshot:return [],None
    analysis=learn.analyze(snapshot,state_dir=state)
    return learn.own_bases(analysis,presets),analysis


def sync(out,state):
    """Refresh from hash-bound completed overlay QA and CP/learn evidence only."""
    from static_format_plan import digest
    from anim_compile import file_hash
    from prompt_builder import load_presets
    out,state=Path(out),Path(state)
    cp=load_registry(state)['items'];own,analysis=own_results(state,load_presets())
    own_map={cid:r for r in own for cid in r.get('factory_concepts',[])}
    with state_lock(state):
        data=registry(state);existing={r['creative_id']:r for r in data['experiments']}
        for path in sorted(Path(out).glob('*/batch.json')):
            batch=read_json(path);qa=read_json(path.parent/'stills/qa.json',{})
            if batch.get('mode')!='static_formats':continue
            verdicts=read_json(path.parent/'stills/verdicts.json',{})
            for item in batch['items']:
                iid=item['id'];q=qa.get(iid,{});media=path.parent/'stills'/(iid+'.png')
                if q.get('status')!='PASS' or not media.is_file() or q.get('spec_sha256')!=digest(item) or q.get('media_sha256')!=file_hash(media):continue
                verdict=verdicts.get(iid,{})
                if verdict.get('media_sha256')!=q['media_sha256']:verdict={}
                cp_rec=cp.get(iid,{})
                if cp_rec.get('verdict_file_sha256')==q['media_sha256']:verdict=dict(verdict,cp_verdict=cp_rec.get('verdict'))
                s=item['effective_snapshot'];prior=existing.get(iid,{})
                existing[iid]=dict(creative_id=iid,date=prior.get('date',now_iso()),batch=batch['batch_id'],
                    format=s['format'],text_layout=s['text_layout'],render_style=s['render_style'],typography=s['typography'],
                    status='qa_pass',execution_sha256=S.execution_fingerprint(s['static_format']),
                    scene=s.get('scene'),persona=s.get('persona'),emotion=s.get('emotion'),ratio=s['ratio'],brand=s['brand'],
                    hook=s['hook_id'],concept=s['concept_ref'],cp_verdict=verdict or None,
                    learn_result=own_map.get(s['concept_ref']),learn_snapshot=(analysis or {}).get('snapshot_sha256'),
                    media_sha256=q['media_sha256'],spec_sha256=q['spec_sha256'])
        data['experiments']=sorted(existing.values(),key=lambda r:(r['date'],r['batch'],r['creative_id']))
        write_json(Path(state)/'experiments.json',data)
    return data


def rank_formats(state):
    tried=tried_formats(state)
    rows=[r for r in S.catalogue(state).values() if r['status'] in ('active','needs_font') and not r.get('required_fact_type')]
    outcomes=registry(state)['experiments']
    def rank(row):
        own=sum(1 for r in outcomes if r['format']==row['id'] and r.get('learn_result',{} ) and r['learn_result'].get('cp_score') in ('4','5'))
        signal=row['signal'];relevant=any(r.get('market_note')=='US' and not r.get('maybe_video_frame') for r in signal.get('records',[]))
        return (row['id'] in tried,-own,-int(relevant),-(signal.get('days_running') or 0),signal.get('best_rank') or 999,not bool(row.get('lesson')),row['id'])
    return sorted(rows,key=rank)


def next_formats(state,n=10,presets=None):
    from prompt_builder import load_presets
    if type(n) is not int or not 1<=n<=100:raise ValueError('--n must be 1..100')
    presets=presets or load_presets();own,analysis=own_results(state,presets)
    working=[(c,r) for r in own for c in r.get('factory_concepts',[]) if r.get('cp_score') in ('4','5','3','2')]
    tried=tried_formats(state);formats=[];seen=set()
    for row in rank_formats(state):
        fingerprint=S.execution_fingerprint(row)
        if row['id'] in tried or row['family']=='native' or fingerprint in seen:continue
        seen.add(fingerprint);formats.append(row)
    count=min(n,len(formats));own_n=math.floor(count*S.config()['own_share']+.5)
    result=[]
    for i,row in enumerate(formats[:count]):
        source='own' if i<own_n else 'competitor'
        concept,evidence=working[i%len(working)] if source=='own' and working else (None,None)
        result.append(dict(format=row['id'],name_ru=row['name_ru'],source=source,concept=concept,
                           status='ready_to_plan' if concept or source=='competitor' else 'needs_own_evidence',
                           own_evidence=evidence,signal=row['signal'],lesson=row.get('lesson'),
                           reason_ru='Новое исполнение своего концепта' if source=='own' else 'Механика конкурента; только композиция и стиль'))
    return dict(quota=dict(own=.7,competitor=.3,own_slots=own_n,competitor_slots=count-own_n),items=result,
                requested=n,available_untried=len(formats),snapshot_sha256=(analysis or {}).get('snapshot_sha256'),
                warnings=[] if working else ['Нет проверенной связи своего рабочего концепта: собственные слоты оставлены для решения, успех не выдуман.'])
