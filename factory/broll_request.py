"""Exact B-roll request and recompilation at the existing final provider gate."""
from copy import deepcopy
from pathlib import Path
import math

from broll import ROOT, local
from broll_plan import verify
from broll_refs import fresh
from broll_prompts import compile_video
from core import read_json
from provider_request import digest, file_sha


def capability(model):
    if model == 'kling3_0':
        path = ROOT/'presets/video/kling-facts-2026-10-19.json'
        fact = read_json(path)['kling3_0']
        if fact['medias'] != ['start_image','end_image'] or fact['multi_prompt'] is not False:
            raise ValueError('Kling fact snapshot changed; review adapter')
        schema = dict(job_type=model, params=[dict(name='prompt',type='string',required=True),
                      dict(name='duration',type='integer',minimum=3,maximum=15),
                      dict(name='aspect_ratio',type='string',enum=fact['aspect_ratios']),
                      dict(name='mode',type='string',enum=fact['params']['mode']),
                      dict(name='sound',type='string',enum=fact['params']['sound']),
                      dict(name='start_image',type='string'),dict(name='end_image',type='string')])
    elif model == 'seedance_2_0':
        path = ROOT/'state-vif/schemas/seedance_2_0.json'
        schema = read_json(path)
    else:
        raise ValueError('preview only: executor model get required; unsupported model/mode is never substituted')
    return dict(file=str(path), sha256=file_sha(path), schema=schema)


def assemble(plan, shot, spec):
    verify(plan)
    if plan['routing']['preview_only']:
        raise ValueError('preview only: local schema does not confirm this route')
    model = plan['routing']['model']
    selected = next(s for s in plan['shots'] if s['id']==shot)
    if plan['brief']['purpose']=='wall_text_background' and (selected['risk']['label']!='LOW' or selected['scores'][1]>1 or
               len(selected.get('sequence',[]))>1 or len(selected['camera_moves'])!=1):
        raise ValueError('wall-text background needs one calm LOW shot; complex ideas stay in the plan')
    cap = capability(model)
    graph_file = spec.get('reference_graph')
    refs = []
    graph = None
    mode = plan['brief']['mode']
    if spec.get('references') or plan['brief']['references']:
        raise ValueError('mixed/extra references require explicit preview review; this send adapter supports only approved boundaries')
    if mode != 'T2V':
        if not graph_file:
            raise ValueError('image-first requires approved reference graph, actual QA and Max SHA decisions')
        graph_file = local(graph_file)
        graph = read_json(graph_file)
        if graph['plan'] != plan:
            raise ValueError('reference graph belongs to another plan')
        assets = fresh(graph, require_all=False)
        names = [('START','start_image')]+([('END','end_image')] if mode=='FL2V' else [])
        for n,(suffix,field) in enumerate(names,1):
            a = assets.get(shot+'-'+suffix)
            if not a:
                raise ValueError('selected frame is not approved')
            refs.append(dict(id=f'REF-IMG-{n:02d}', kind='image', file=a['file'], sha256=a['sha256'], field=field,
                             role='composition/keyframe', preserve=['approved composition and physical state'],
                             ignore=['unassigned traits'], reason='approved boundary frame', shots=[shot]))
    elif graph_file or spec.get('references'):
        raise ValueError('explicit T2V cannot silently receive image/reference inputs')
    row = compile_video(plan, shot, refs)
    if row['preview_only']:
        raise ValueError('compiler preview cannot become a sendable request')
    from provider_request import decode
    import json
    payload = dict(prompt=row['prompt'], **row['params'], **row['media'])
    argv = [v for k,value in payload.items() for v in ('--'+k, json.dumps(value) if isinstance(value,(dict,list,bool)) else str(value))]
    decode(argv, cap['schema'])
    fields = {x['name']:x for x in cap['schema']['params']}
    if mode == 'T2V' and any(fields.get(k,{}).get('required') for k in ('start_image','end_image','image_references')):
        raise ValueError('local schema requires an image; T2V unsupported')
    b = plan['brief']
    copy = dict(labels=b['visible_text'], lines=[d['text'] for d in b['dialogue']])
    contract = dict(version=1, plan=deepcopy(plan), shot=shot, reference_graph=str(graph_file) if graph_file else None,
                    reference_graph_sha256=file_sha(graph_file) if graph_file else None, capability=cap,
                    plan_file=spec.get('plan_file'), plan_file_sha256=file_sha(local(spec['plan_file'])) if spec.get('plan_file') else None)
    if contract['plan_file'] and read_json(local(contract['plan_file'])) != plan:
        raise ValueError('plan file differs from reviewed plan')
    return dict(model=model, prompt=row['prompt'], params=row['params'], media=row['media'], ratio=row['ratio'],
                copy=copy, copy_approval=b.get('copy_approval'), recipe='broll', broll_contract=contract,
                budget_credits=spec.get('budget_credits'), request_review=spec.get('request_review'))


def validate_item(item, payload=None):
    c = item.get('broll_contract')
    if not c:
        raise ValueError('B-roll contract required')
    if c['reference_graph'] and file_sha(local(c['reference_graph'])) != c['reference_graph_sha256']:
        raise ValueError('reference graph changed since request review')
    if c.get('plan_file') and file_sha(local(c['plan_file'])) != c['plan_file_sha256']:
        raise ValueError('plan file changed since request review')
    expected = assemble(c['plan'], c['shot'], dict(reference_graph=c['reference_graph'], plan_file=c.get('plan_file')))
    if expected['broll_contract'] != c:
        raise ValueError('B-roll source/schema contract changed')
    for key in ('model','prompt','params','media','ratio','copy','copy_approval'):
        if item.get(key) != expected.get(key):
            raise ValueError('B-roll recompiled '+key+' differs from request')
    if payload is not None:
        wire = dict(prompt=expected['prompt'], **expected['params'], **expected['media'])
        if payload != wire:
            raise ValueError('B-roll wire request differs from compiler')
    return dict(speech=' '.join(d['text'] for d in c['plan']['brief']['dialogue']), visible_text=c['plan']['brief']['visible_text'])


def declaration_for(item, path):
    if item.get('broll_contract'):
        c = item['broll_contract']
        validate_item(item)
        graph = read_json(local(c['reference_graph'])) if c['reference_graph'] else None
    else:
        from broll_refs import validate_image_item
        validate_image_item(item)
        graph = item['effective_snapshot']['broll_image']['graph']
    if graph:
        for a in fresh(graph, require_all=False).values():
            if file_sha(path)==a['sha256']:
                return dict(source=a['origin']['source'], roles_by='human', allowed_roles=['identity'])
    return None


def request(plan, shot, spec=None, out=None, state=None):
    spec = spec or {}
    verify(plan, allow_preview=True)
    if plan['routing']['preview_only']:
        return dict(status='PREVIEW_ONLY', reason=plan['routing']['limitation_ru'], compiled=compile_video(plan,shot), submitted=False)
    req = assemble(plan,shot,spec)
    from provider_request import review_document
    preview = review_document(req,dict(prompt=req['prompt'],**req['params'],**req['media']))
    result = dict(status='AWAITING_MAX_REQUEST_REVIEW', request=req, request_preview=preview, submitted=False, quote=None)
    if out is not None:
        from lesson_models import plan as model_plan
        result['batch'] = model_plan(req,out,local(state or ROOT/'state-vif'))
    return result


def request_key(req):
    """Execution identity excludes both money limits and the human review wrapper."""
    return digest({k:req.get(k) for k in ('model','prompt','params','media','ratio','copy','copy_approval','broll_contract')})


def previous_batches(req, out):
    """One lookup for both planners and the send gate, including old cache keys."""
    key = request_key(req)
    cache = out/('BROLL-REQUEST-'+key[:20])
    prior = read_json(cache/'batch-link.json')
    matches = [local(prior['path'])] if prior else []
    for path in sorted(out.glob('LESSON-*/batch.json')):
        items = (read_json(path, {}) or {}).get('items', [])
        if any(it.get('broll_contract') and request_key(it) == key for it in items) and path not in matches:
            matches.append(path)
    return cache, matches


def require_resolved(paths, *, sending=None):
    """A current registered intent is allowed only at the executor's final recheck."""
    for path in paths:
        journal = read_json(path.parent/'jobs.json', {}) or {}
        rows = journal.get('jobs', {})
        for index,row in rows.items() if isinstance(rows,dict) else enumerate(rows):
            status = row.get('status')
            attempt = (row.get('attempts') or [{}])[-1]
            if (status == 'submitting' and sending == (path,str(index),attempt.get('id')) and
                    attempt.get('id') and attempt.get('outcome') is None and not row.get('blocked')):
                continue
            if row.get('blocked') or status not in ('planned','completed','failed','submission_failed'):
                raise ValueError('Неизвестный исход или незавершённая предыдущая попытка. Выполните '
                                 'vif.py status / recover для '+str(path.parent)+'; новый запрос запрещён.')


def plan_once(req, out, state, create):
    """Shared lesson planning entry; the wrapper cannot mint another send journal."""
    from core import state_lock, write_json
    from ugc_package_cache import reuse
    validate_item(req)
    out = local(out)
    budget = req.get('budget_credits')
    if budget is not None and (type(budget) not in (int,float) or not math.isfinite(budget) or budget <= 0):
        raise ValueError('Лимит бюджета должен быть положительным конечным числом.')
    cache = out/('BROLL-REQUEST-'+request_key(req)[:20])
    with state_lock(cache):
        _, matches = previous_batches(req,out)
        require_resolved(matches)
        if matches:
            path = matches[0]
            with state_lock(path.parent):
                old = read_json(path)
                require_resolved(matches)
                if not old:
                    raise ValueError('Сохранённый батч отсутствует; новый запрос запрещён.')
                if old.get('budget_credits') != budget:
                    raise ValueError('Бюджет отличается от сохранённого лимита; прежний батч и журнал сохранены. '
                                     'Используйте прежний лимит и vif.py status / recover.')
            batch = reuse(path,req)
        else:
            batch = create(req,out,state)
        write_json(cache/'batch-link.json',dict(path=batch['path']))
        return batch


def validate_attempt(item, bdir, *, attempt_id=None):
    """Recheck identity at the provider boundary, including manually copied batches."""
    bdir = local(bdir)
    current = bdir/'batch.json'
    _, matches = previous_batches(item,bdir.parent)
    sending = (current,str(item['index']),attempt_id) if attempt_id else None
    require_resolved(list(dict.fromkeys([*matches,current])), sending=sending)
    others = [path for path in matches if path != current]
    if others:
        raise ValueError('Повтор B-roll должен использовать прежний журнал: '+str(others[0].parent)+
                         '. Выполните vif.py status / recover; отправка другого батча запрещена.')
