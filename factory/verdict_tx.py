"""Recoverable static verdict transaction, shared by single and group decisions."""
from copy import deepcopy
import hashlib
from pathlib import Path
import uuid
from core import load_registry, read_json, write_json, state_lock, now_iso
from media_cache import command

def record_version(value):
    import json
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def validate_job(batch, item, rec, job, jobs, ev):
    import jobs as J
    if (rec.get('id') != item['id'] or rec.get('batch_id') != batch['batch_id'] or not rec.get('job_id') or
        rec.get('status') not in ('completed','failed') or rec.get('status') != job.get('status') or
        rec.get('job_id') != job.get('job_id') or job.get('blocked') or
        job.get('job_id') in jobs.get('disputed_jobs',[]) or (ev['status']=='conflict' and not J._resolved(job,ev)) or
        any(rec.get(k) != item.get(k) for k in ('prompt','model','ratio'))):
        raise ValueError(item['id'] + ': premature, blocked or stale job binding; results/ingest the current job first')


def bind_legacy(batch, bdir, state, *, dry=False):
    """Bind eligible historical PNGs atomically; never create human decisions."""
    import jobs as J
    import outputs as O
    bdir, state = Path(bdir).resolve(), Path(state).resolve()
    with state_lock(bdir), state_lock(state):
        if read_json(bdir/'batch.json') != batch:
            raise ValueError('batch changed before legacy binding locks were acquired')
        registry = deepcopy(load_registry(state))
        jobs = J.load_jobs(bdir,batch)
        rows = read_json(bdir/'results.json')
        evidence = J.evidence_map(batch,registry['items'],rows)
        report = dict(batch_id=batch['batch_id'],dry=dry,bound=0,already_bound=0,refused=0,items=[])
        stamp = now_iso()
        for item in batch['items']:
            iid = item['id']
            rec = registry['items'].get(iid,{})
            job = jobs['jobs'].get(str(item['index']),{})
            try:
                validate_job(batch,item,rec,job,jobs,evidence[item['index']])
                was_legacy = rec.get('artifact_binding') is None
                _,sha = O.bound_artifact(batch,bdir,rec,job,rows,legacy_origin='legacy_bind',registry=registry,stamp=stamp)
                status = 'bound' if was_legacy else 'already_bound'
                report[status] += 1
                report['items'].append(dict(id=iid,status=status,sha256=sha))
            except (ValueError,OSError) as exc:
                report['refused'] += 1
                report['items'].append(dict(id=iid,status='refused',reason=str(exc)))
        if not dry and report['bound']:
            write_json(state/'registry.json',registry)
        return report


def recover(state, bdir, *, _locked=False):
    state, bdir = Path(state).resolve(), Path(bdir).resolve()
    if not _locked:
        with state_lock(bdir), state_lock(state,allow_pending=True):
            return recover(state,bdir,_locked=True)
    journal = state/'verdict-transaction.json'
    tx = read_json(journal)
    if not tx or tx.get('status') == 'committed':
        return False
    if tx.get('batch_dir') != str(bdir) or tx.get('state_dir') != str(state):
        raise ValueError('pending verdict transaction belongs to a different batch; recover that batch first')
    if tx.get('version') != 2:
        raise ValueError('pending legacy transaction has no source versions; manual review required')
    registry = load_registry(state)
    payload = read_json(bdir/'verdicts.json',dict(batch_id=read_json(bdir/'batch.json')['batch_id'],verdicts={}))
    for iid in tx['ids']:
        current = record_version(registry['items'].get(iid))
        if current not in (tx['source_versions'][iid],record_version(tx['records'][iid])):
            raise ValueError(iid + ': registry source version changed; recovery refused')
        current_verdict = record_version(payload['verdicts'].get(iid))
        if current_verdict not in (tx['verdict_source_versions'][iid],record_version(tx['decisions'][iid])):
            raise ValueError(iid + ': verdict source version changed; recovery refused')
    registry['items'].update(tx['records'])
    payload['verdicts'].update(tx['decisions'])
    write_json(bdir/'verdicts.json',payload)
    write_json(state/'registry.json',registry)
    import outputs as O
    O._write_approved(read_json(bdir/'batch.json'),bdir,registry)
    tx['status'] = 'committed'
    write_json(journal,tx)
    return True

@command
def commit(batch, bdir, state, ids, verdict, reason, reviewer, checkpoint=None):
    import jobs as J
    import outputs as O
    state, bdir = Path(state).resolve(), Path(bdir).resolve()
    with state_lock(bdir), state_lock(state,allow_pending=True):
        recover(state,bdir,_locked=True)
        if read_json(bdir/'batch.json') != batch:
            raise ValueError('batch changed before verdict locks were acquired')
        registry = deepcopy(load_registry(state))
        by_id = {it['id']:it for it in batch['items']}
        if not ids or len(set(ids)) != len(ids) or any(iid not in by_id for iid in ids):
            raise ValueError('ids must be unique and all belong to this batch')
        jobs = J.load_jobs(bdir,batch)
        evidence = J.evidence_map(batch,registry['items'],read_json(bdir/'results.json'))
        decisions = {}
        sources = {iid:record_version(registry['items'].get(iid)) for iid in ids}
        stamp = now_iso()
        for iid in ids:
            item = by_id[iid]
            rec = registry['items'].get(iid,{})
            required = O.human_contract(item, rec)
            from comparisons import is_comparison
            if is_comparison(item) and verdict == 'approve':
                from comparison_qa import gate
                gate(item, bdir)
            job = jobs['jobs'].get(str(item['index']),{})
            ev = evidence[item['index']]
            validate_job(batch,item,rec,job,jobs,ev)
            if rec['status']=='failed' and verdict=='approve':
                raise ValueError(iid + ': approve is forbidden for a failed job')
            path = bdir/(rec.get('local_path') or 'img/'+iid+'.png')
            sha, missing = None, None
            if path and path.is_file():
                if not O._inside(path,bdir) or path.suffix.lower() != '.png':
                    raise ValueError(iid + ': unsafe or invalid PNG binding')
                path,sha = O.bound_artifact(batch,bdir,rec,job,read_json(bdir/'results.json'),
                    legacy_origin='failed_at_verdict' if rec['status']=='failed' else 'legacy_at_verdict',
                    allow_failed=verdict in ('reject','rework'),registry=registry,stamp=stamp)
            elif verdict in ('reject','rework') and rec['status'] == job['status'] == 'failed':
                missing = 'failed job has no PNG at the human decision'
            else:
                raise ValueError(iid + ': PNG missing; approve requires an existing bound file')
            if required:
                from static_edit import human
                human(reviewer,reason)
            if item.get('static_edit'):
                from static_edit import decision, human
                human(reviewer,reason)
                if verdict=='approve':rec['edit_human']=decision(item,bdir,sha,reviewer,reason,state=state)
                else:rec.pop('edit_human',None)
            decisions[iid] = dict(v=verdict,job=rec['job_id'],reason=reason,reviewer=reviewer,at=stamp,file_sha256=sha,file_binding_reason=missing)
            if item.get('static_edit'):
                from lesson_models import digest
                decisions[iid]['spec_sha256']=digest(item)
            rec.update(verdict=verdict,verdict_job=rec['job_id'],verdict_at=stamp,verdict_reason=reason,
                       verdict_reviewer=reviewer,verdict_file_sha256=sha,verdict_file_binding_reason=missing)
        payload = read_json(bdir/'verdicts.json',dict(batch_id=batch['batch_id'],verdicts={}))
        if not isinstance(payload,dict) or payload.get('batch_id')!=batch['batch_id'] or not isinstance(payload.get('verdicts'),dict):
            raise ValueError('verdicts.json does not match this batch')
        verdict_sources = {iid:record_version(payload['verdicts'].get(iid)) for iid in ids}
        payload['verdicts'].update(decisions)
        tx = dict(id=uuid.uuid4().hex,status='prepared',batch_dir=str(bdir),state_dir=str(state),
                  version=2,ids=ids,decisions=decisions,records={iid:registry['items'][iid] for iid in ids},
                  source_versions=sources,verdict_source_versions=verdict_sources,at=stamp)
        write_json(state/'verdict-transaction.json',tx)
        write_json(bdir/'verdicts.json',payload)
        if checkpoint:
            checkpoint()
        write_json(state/'registry.json',registry)
        O._write_approved(batch,bdir,registry)
        tx['status'] = 'committed'
        write_json(state/'verdict-transaction.json',tx)
        return decisions
