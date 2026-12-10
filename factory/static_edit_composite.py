"""Local, recoverable rebinding of a generative edit; never sends to a provider."""
import argparse
from copy import deepcopy
import os
from pathlib import Path

from core import load_registry, now_iso, read_json, state_lock, write_json
from lesson_models import digest, sha
from media_cache import command
import media_cache as cache
import static_edit_pixels as P

TRANSACTION = 'edit-composite-transaction.json'
REFRESH = 'edit-composite-refresh.json'


def required(contract):
    return contract.get('executor') in ('chatgpt','higgsfield') and contract.get('effective_operation') not in ('ui','product','resize','upscale')


def pending(directory):
    tx=read_json(Path(directory)/TRANSACTION,{})
    return bool(tx and tx.get('status')!='committed')


def _pixels(source, raw, contract):
    """Only immutable pixel calculations are cached; JSON/approvals never are."""
    a_bytes=cache.read(source,P.MAX_FILE_BYTES);b_bytes=cache.read(raw,P.MAX_FILE_BYTES)
    a_sha,b_sha=cache.digest_bytes(a_bytes),cache.digest_bytes(b_bytes)
    if a_sha!=contract['source']['sha256']:raise ValueError('composite source SHA changed')
    key=(P.COMPOSITE_VERSION,a_sha,b_sha,digest(contract))
    def calculate():
        a=cache.remember('edit-png',a_sha,lambda:P._decode(a_bytes))
        b=cache.remember('edit-png',b_sha,lambda:P._decode(b_bytes))
        align=P.alignment(a,b,contract['delta'])
        mask=P.change_mask(a,b,contract['delta'],contract['protected'])
        seam=P.seam(a,b,mask)
        encoded=P.encode(P.composite(a,b,mask))
        return dict(source_sha256=a_sha,raw_sha256=b_sha,media_sha256=cache.digest_bytes(encoded),
                    mask=dict(area=mask['area'],bbox=mask['bbox']),alignment=align,seam=seam,
                    suggested_delta=seam['suggested_delta']),encoded
    computed,encoded=cache.remember('edit-composite-pixels',key,calculate)
    return deepcopy(computed),encoded


def _verify_pixels(e,contract,source,raw,path):
    computed,encoded=_pixels(source,raw,contract)
    if (any(e.get(k)!=v for k,v in computed.items()) or
            cache.read(path,P.MAX_FILE_BYTES)!=encoded):
        raise ValueError('composite evidence/PNG differs from source pixels')
    return computed


def evidence(bdir,item,path):
    """Recompute from A/raw and compare exact canonical PNG bytes, fail closed."""
    bdir=Path(bdir);c=item['static_edit']
    try:
        e=read_json(bdir/'edit-composite.json',{})
        job=read_json(bdir/'jobs.json',{}).get('jobs',{}).get(str(item['index']),{})
        if (not isinstance(e,dict) or pending(bdir) or e.get('method')!=P.COMPOSITE_VERSION or e.get('id')!=item['id'] or
                e.get('job_id')!=job.get('job_id') or job.get('composite_sha256')!=digest(e) or
                e.get('spec_sha256')!=digest(c) or e.get('item_sha256')!=digest(item) or
                e.get('source_sha256')!=c['source']['sha256'] or sha(c['source_file'])!=e['source_sha256'] or
                e.get('path')!='img/'+item['id']+'.png' or Path(path).resolve()!=(bdir/e['path']).resolve() or
                e.get('raw_path')!='img/'+item['id']+'.raw.png' or
                sha(bdir/e['raw_path'])!=e.get('raw_sha256') or sha(path)!=e.get('media_sha256')):
            raise ValueError('stale composite')
        computed=_verify_pixels(e,c,c['source_file'],bdir/e['raw_path'],path)
        align=computed['alignment'];seam=computed['seam']
        ok=(align['status']=='PASS' and align['shift']==[0,0] and align['mean']<=P.ALIGN_MEAN and
            align['fraction']<=P.ALIGN_FRACTION and seam['status']=='PASS' and seam['maximum']<=P.SEAM_LIMIT)
        return dict(status='PASS' if ok else 'FAIL',alignment=align,seam=seam,
                    suggested_delta=computed['suggested_delta'],evidence_sha256=digest(e))
    except (KeyError,TypeError,ValueError,OSError,AttributeError):
        return dict(status='FAIL',reason='вклейка не выполнена: запись отсутствует или устарела')


def _no_verdict(bdir,item,rec):
    payload=read_json(bdir/'verdicts.json',{})
    decisions=payload.get('verdicts',payload)
    if rec.get('verdict') or rec.get('edit_human') or decisions.get(item['id']):
        raise ValueError('B already has a verdict; composite refused')


def _paths(bdir,item):
    return tuple(bdir/'img'/(item['id']+suffix) for suffix in ('.png','.raw.png','.composite.png'))


def _recovery_inputs(bdir,state,batch,item,tx):
    """Read/validate everything before recovery writes; damaged inputs cannot roll forward."""
    import outputs as O
    if (not _own_transaction(bdir,state,tx) or tx['evidence']['id']!=item['id'] or
            tx.get('batch_sha256')!=digest(batch)):
        raise ValueError('composite transaction batch/state changed')
    pointer=read_json(state/TRANSACTION,{})
    if pointer and pointer.get('status')!='committed' and pointer.get('batch_dir')!=str(bdir):
        raise ValueError('pending composite belongs to another batch')
    dest,raw,stage=_paths(bdir,item);reg=load_registry(state);rec=reg['items'].get(item['id'])
    if not all(O._inside(p,bdir) for p in (dest,raw,stage)):raise ValueError('composite recovery path escapes batch')
    _no_verdict(bdir,item,rec or {})
    if (sha(raw)!=tx['evidence']['raw_sha256'] or sha(item['static_edit']['source_file'])!=tx['evidence']['source_sha256'] or
            sha(dest) not in (tx['evidence']['raw_sha256'],tx['evidence']['media_sha256']) or
            digest(rec) not in (tx['record_before'],digest(tx['record']))):
        raise ValueError('composite recovery source SHA/registry changed')
    for name in ('jobs','results'):
        current=read_json(bdir/(name+'.json'))
        if name=='jobs':
            if not isinstance(current,dict):raise ValueError('composite recovery jobs missing')
            current=deepcopy(current);current.pop('updated',None)
        if digest(current) not in (tx[name+'_before'],digest(tx[name])):
            raise ValueError('composite recovery '+name+' changed')
    if sha(dest)!=tx['evidence']['media_sha256'] and (not stage.is_file() or sha(stage)!=tx['evidence']['media_sha256']):
        raise ValueError('composite recovery staged PNG changed')
    _verify_pixels(tx['evidence'],item['static_edit'],item['static_edit']['source_file'],raw,
                   dest if sha(dest)==tx['evidence']['media_sha256'] else stage)
    return dest,stage,reg


def _recovery_plan_item(bdir):
    """None means unreadable/missing; an empty dict means a readable invalid plan."""
    try:batch=read_json(bdir/'batch.json')
    except (OSError,ValueError):return None
    if batch is None:return None
    items=batch.get('items') if isinstance(batch,dict) else None
    return items[0] if isinstance(items,list) and len(items)==1 and isinstance(items[0],dict) else {}


def _own_transaction(bdir,state,tx):
    """A copied journal must never supply another batch's evidence or registry ID."""
    if (not isinstance(tx,dict) or tx.get('batch_dir')!=str(bdir) or tx.get('state_dir')!=str(state)):
        return {}
    evidence=tx.get('evidence')
    if not isinstance(evidence,dict) or not isinstance(evidence.get('id'),str) or not evidence['id']:
        return {}
    planned=_recovery_plan_item(bdir)
    if planned is not None and evidence['id']!=planned.get('id'):return {}
    return tx


def _block_recovery(bdir,state,item,tx,reason):
    """Durably quarantine only this batch, then release its global writer pointer."""
    import outputs as O
    own=_own_transaction(bdir,state,tx)
    blocked=dict(own,status='blocked',reason=str(reason),
                 batch_dir=str(bdir),state_dir=str(state))
    write_json(bdir/TRANSACTION,blocked)
    # The local transaction is the fail-closed guard even if jobs.json is unreadable.
    # Preflight may fail before _item returns, including an unreadable batch.json.
    iid=(_recovery_plan_item(bdir) or {}).get('id') or (own.get('evidence') or {}).get('id')
    reg=load_registry(state);rec=reg['items'].get(iid)
    local=rec.get('local_path') if isinstance(rec,dict) else None
    if (isinstance(rec,dict) and rec.get('batch_id')==bdir.name and
            (not local or isinstance(local,str) and O._inside(bdir/local,bdir))):
        rec.update(blocked=True,composite_error=str(reason));write_json(state/'registry.json',reg)
    pointer=read_json(state/TRANSACTION,{})
    if pointer.get('batch_dir')==str(bdir):(state/TRANSACTION).unlink(missing_ok=True)


def _pending_recovery(bdir,state):
    """Identify this batch's unfinished transaction under both locks, before preflight."""
    pointer=read_json(state/TRANSACTION,{})
    try:tx=read_json(bdir/TRANSACTION,{})
    except (OSError,ValueError):tx={}
    tx=_own_transaction(bdir,state,tx)
    local=tx and tx.get('status')!='committed'
    shared=(pointer and pointer.get('status')!='committed' and pointer.get('batch_dir')==str(bdir))
    return tx,bool(local or shared),pointer


def _recover(bdir,state,batch,item):
    """Roll forward under BOTH locks, or quarantine corrupt inputs without a global deadlock."""
    import jobs as J
    tx=None
    try:
        tx=read_json(bdir/TRANSACTION,{})
        if tx.get('status')=='committed':return False
        if not tx:
            pointer=read_json(state/TRANSACTION,{})
            if pointer.get('batch_dir')!=str(bdir) or pointer.get('status')=='committed':return False
            raise ValueError('composite recovery transaction missing')
        if tx.get('status')=='blocked':raise ValueError(tx.get('reason','composite recovery blocked'))
        dest,stage,reg=_recovery_inputs(bdir,state,batch,item,tx)
    except (OSError,ValueError,KeyError,TypeError,AttributeError) as exc:
        _block_recovery(bdir,state,item,tx,exc)
        raise ValueError('composite recovery blocked: '+str(exc)) from exc
    # I/O failures during writes remain recoverable; do not confuse them with bad inputs.
    write_json(state/TRANSACTION,dict(status='prepared',batch_dir=str(bdir),state_dir=str(state)))
    if sha(dest)!=tx['evidence']['media_sha256']:os.replace(stage,dest)
    J.save_jobs(bdir,deepcopy(tx['jobs']),{item['index']})
    write_json(bdir/'results.json',tx['results'])
    if tx['record'] is not None:
        reg['items'][item['id']]=tx['record'];write_json(state/'registry.json',reg)
    write_json(bdir/'edit-composite.json',tx['evidence'])
    (bdir/'edit-qa.json').unlink(missing_ok=True)
    if tx['record'] is not None:
        write_json(bdir/REFRESH,dict(batch_dir=str(bdir),state_dir=str(state),evidence_sha256=digest(tx['evidence'])))
    tx['status']='committed'
    write_json(state/TRANSACTION,dict(status='committed',batch_dir=str(bdir),state_dir=str(state)))
    write_json(bdir/TRANSACTION,tx)
    stage.unlink(missing_ok=True)
    return True


def _apply(bdir,state):
    import jobs as J
    import outputs as O
    import static_edit as E
    bdir,state=Path(bdir).resolve(),Path(state).resolve()
    with state_lock(bdir,allow_composite=True),state_lock(state,allow_composite=True):
        tx,unfinished,pointer=_pending_recovery(bdir,state)
        # Another batch owns the writer slot. This is a scheduling conflict,
        # not corrupt recovery input: do not quarantine or write either batch.
        if pointer and pointer.get('status')!='committed' and pointer.get('batch_dir')!=str(bdir):
            raise ValueError('сначала доведите вклейку пачки '+str(pointer.get('batch_dir')))
        item=None
        try:
            E.result_state(bdir,state)
            batch,item=E._item(bdir);c=item['static_edit']
            if not required(c):raise ValueError('composite requires a bounded generative edit')
        except (OSError,ValueError,KeyError,TypeError,AttributeError) as exc:
            if unfinished:
                _block_recovery(bdir,state,item,tx,exc)
                raise ValueError('composite recovery blocked: '+str(exc)) from exc
            raise
        _recover(bdir,state,batch,item)
        reg=load_registry(state);rec=reg['items'].get(item['id'])
        _no_verdict(bdir,item,rec or {})
        journal=J.load_jobs(bdir,batch);job=journal['jobs'].get(str(item['index']),{})
        rows=read_json(bdir/'results.json');row=O._validated_results(rows,batch).get(item['index'],{})
        ev=J.evidence_map(batch,reg['items'],rows)[item['index']]
        if (job.get('status')!='completed' or row.get('status')!='completed' or not job.get('job_id') or
                row.get('job_id')!=job['job_id'] or job.get('blocked') or job['job_id'] in journal['disputed_jobs'] or
                ev['status']=='conflict' or job.get('url')!=row.get('url')):
            raise ValueError('composite requires matching completed journal/results')
        dest,raw,stage=_paths(bdir,item)
        native=dest.relative_to(bdir).as_posix()
        if not all(O._inside(p,bdir) for p in (dest,raw,stage)):raise ValueError('composite path escapes batch')
        current=sha(dest)
        if any(s.get('native_path')!=native or s.get('native_sha256')!=current for s in (job,row)):
            raise ValueError('raw B SHA/path differs from journal/results')
        if rec is not None:
            O.bound_artifact(batch,bdir,rec,job,rows,registry=reg)
            if rec.get('native_sha256') and rec['native_sha256']!=current:raise ValueError('raw B registry SHA changed')
        old=read_json(bdir/'edit-composite.json')
        if old is not None:
            check=evidence(bdir,item,dest)
            if check.get('reason'):raise ValueError(check['reason'])
            return old,(bdir/REFRESH).exists()
        computed,encoded=_pixels(c['source_file'],dest,c);align=computed['alignment']
        if align['status']!='PASS':raise ValueError('B смещён/перерисован: '+str(align))
        stage.write_bytes(encoded);new_sha=computed['media_sha256']
        # Only create the immutable raw backup after every refusal check succeeded.
        if raw.exists() and sha(raw)!=current:raise ValueError('raw B backup SHA changed')
        if not raw.exists():
            part=raw.with_suffix('.part')
            if not O._inside(part,bdir):raise ValueError('raw backup escapes batch')
            part.write_bytes(dest.read_bytes());os.replace(part,raw)
        stamp=now_iso()
        e=dict(method=P.COMPOSITE_VERSION,id=item['id'],job_id=job['job_id'],at=stamp,
               raw_path=raw.relative_to(bdir).as_posix(),raw_sha256=current,path=native,media_sha256=new_sha,
               spec_sha256=digest(c),item_sha256=digest(item))
        e.update(computed)
        before_jobs=deepcopy(journal);before_jobs.pop('updated',None)
        updated=deepcopy(journal);updated.pop('updated',None)
        updated['jobs'][str(item['index'])].update(native_path=native,native_sha256=new_sha,composite_sha256=digest(e))
        updated_rows=deepcopy(rows)
        for r in updated_rows:
            if r['index']==item['index']:r.update(native_path=native,native_sha256=new_sha,composite_sha256=digest(e))
        new_rec=deepcopy(rec)
        if new_rec is not None:
            new_rec.update(native_path=native,native_sha256=new_sha,local_path=native,
                           artifact_binding=dict(job=job['job_id'],path=native,sha256=new_sha))
            new_rec.pop('text_check',None)
        tx=dict(status='prepared',batch_dir=str(bdir),state_dir=str(state),batch_sha256=digest(batch),
                jobs_before=digest(before_jobs),jobs=updated,results_before=digest(rows),results=updated_rows,
                record_before=digest(rec),record=new_rec,evidence=e)
        write_json(bdir/TRANSACTION,tx)
        _recover(bdir,state,batch,item)
    return e,rec is not None


@command
def apply(bdir,state):
    import outputs as O
    bdir,state=Path(bdir).resolve(),Path(state).resolve()
    e,refresh=_apply(bdir,state)
    # Ingest rebuilds image metadata, gallery, CSV and approval lists from canonical B'.
    args=argparse.Namespace(batch=str(bdir),state=str(state),out=str(bdir.parent),results=None,no_download=True)
    if refresh:
        if O.cmd_ingest(args):raise ValueError('composite refresh failed; repeat edit composite')
        with state_lock(bdir),state_lock(state):
            marker=read_json(bdir/REFRESH,{})
            if marker.get('evidence_sha256')!=digest(e):raise ValueError('composite refresh binding changed')
            (bdir/REFRESH).unlink(missing_ok=True)
    return e
