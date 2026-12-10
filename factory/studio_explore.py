"""Explore consent workflow over a frozen plan, with four immutable sample slots."""
from copy import deepcopy
from pathlib import Path
import json
import math
import explore as E
import core

def set_answer(ctx,key,raw,by='max'):
    import studio as S
    order = ctx.order
    allowed = ('n','angle','profiles','seed','no_refs','brand','drop_profiles','method','model_route','with_grids','lighting','camera')
    if key not in allowed:
        raise S.Refusal('explore: пункты ' + ', '.join(allowed) + '; только ChatGPT, ревизия 3')
    if order.get('runs',{}).get('pack'):
        raise S.Refusal('пак уже запущен — менять карточку нельзя')
    if key == 'drop_profiles':
        artifact(ctx)  # four original profiles must have completed first
        plan = frozen(ctx)
        drops = set(str(raw).split(',')) if raw else set()
        known = {it['profile_id'] for it in plan['items']}
        previous = set(order.get('drop_profiles',[]))
        if not drops or drops - known:
            raise S.Refusal('drop_profiles: нужны существующие профили замороженного плана')
        drops |= previous
        if drops == previous:
            return []
        order['drop_profiles'] = sorted(drops)
    else:
        if order.get('lock_runs'):
            raise S.Refusal('после запуска образцов разрешён только drop_profiles')
        value = int(raw) if key in ('n','seed') else raw
        if key=='n' and not 4<=value<=60:
            raise S.Refusal('n: число PNG 4…60')
        if key=='brand' and value not in ('off','on'):
            raise S.Refusal('brand: off | on')
        if key=='angle' and value not in ctx.presets['angles']:
            raise S.Refusal('неизвестное направление ' + value)
        if key in ('no_refs','with_grids'):
            if str(raw).lower() not in ('true','false','1','0'):
                raise S.Refusal('no_refs: true | false')
            value = str(raw).lower() in ('true','1')
        if key=='method' and value not in ('direct','compose'):raise S.Refusal('method: direct | compose')
        if key=='model_route' and value!='auto':raise S.Refusal('model_route: auto')
        if ctx.answer(key)==value:
            return []
        order.setdefault('answers',{})[key] = dict(value=value,by=by,at=core.now_iso())
        order.pop('frozen_plan',None)
        order.pop('frozen_plan_sha256',None)
    S.bump(order,key+'='+str(raw))
    order.setdefault('approvals',{})['sample_review'] = None
    S.event(order,'explore_set',key=key,value=raw)
    return []

def frozen(ctx):
    import studio as S
    order = ctx.order
    if 'frozen_plan' not in order:
        plan = E.plan(int(ctx.answer('n') or 12),ctx.answer('angle'),ctx.answer('profiles'),int(ctx.answer('seed') or 0),bool(ctx.answer('no_refs')),
                      ctx.out,ctx.state,ctx.presets,brand=ctx.answer('brand') or 'off',method=ctx.answer('method') or 'direct',model_route=ctx.answer('model_route') or 'auto',with_grids=bool(ctx.answer('with_grids')),lighting=ctx.answer('lighting'),camera=ctx.answer('camera'))
        with core.numbering_lock(ctx.out,ctx.state):
            start = core.next_creative_number(ctx.out,core.load_registry(ctx.state),'AIF',ctx.state)
            for i,it in enumerate(plan['items']):
                it.update(id=f'AIF_{start+i:03d}_v1_{it["ratio"].replace(":","x")}',concept=f'AIF_{start+i:03d}',index=i)
            core.reserve_numbers(ctx.out,plan['items'],ctx.state)
        order['frozen_plan'] = plan
        order['frozen_plan_sha256'] = E.digest(plan)
        sample,seen = [],set()
        for it in plan['items']:
            if it['profile_id'] not in seen:
                sample.append(it['id']); seen.add(it['profile_id'])
                if len(sample)==4:
                    break
        order['sample_ids'] = sample
    elif E.digest(order['frozen_plan']) != order['frozen_plan_sha256']:
        raise S.Refusal('замороженный план изменён; согласия недействительны')
    return order['frozen_plan']

def active(ctx):
    return [it for it in frozen(ctx)['items'] if it['id'] in ctx.order['sample_ids'] or it['profile_id'] not in ctx.order.get('drop_profiles',[])]

def remaining(ctx):
    return [it for it in active(ctx) if it['id'] not in ctx.order['sample_ids']]

def artifact(ctx):
    import studio as S
    import jobs as J
    from imagecheck import verify_image
    run = ctx.order.get('runs',{}).get('sample')
    if not run or run.get('items')!=ctx.order.get('sample_ids'):
        raise S.Refusal('образца из четырёх элементов нет: studio go --sample')
    batch = core.read_json(ctx.out/run['batch']/'batch.json')
    journal = J.load_jobs(ctx.out/run['batch'],batch)
    registry = core.load_registry(ctx.state)['items']
    evidence = J.evidence_map(batch,registry,core.read_json(ctx.out/run['batch']/'results.json'))
    files = []
    seen_paths=set()
    for iid in ctx.order['sample_ids']:
        path = S.bound_file(ctx,iid)
        it = next(it for it in batch['items'] if it['id']==iid)
        rec,job = registry.get(iid,{}),journal['jobs'].get(str(it['index']),{})
        if (not path or not verify_image(path)['ok'] or job.get('status')!='completed' or job.get('blocked') or
            job.get('job_id') in journal.get('disputed_jobs',[]) or rec.get('job_id')!=job.get('job_id') or
            (evidence[it['index']]['status']=='conflict' and not J._resolved(job,evidence[it['index']]))):
            raise S.Refusal(iid + ': нет текущего PNG образца с проверенной job-привязкой')
        try:
            from outputs import bound_artifact
            path,sha=bound_artifact(batch,ctx.out/run['batch'],rec,job,core.read_json(ctx.out/run['batch']/'results.json'))
        except ValueError as exc:
            raise S.Refusal(str(exc)) from exc
        if path.resolve() in seen_paths:
            raise S.Refusal(iid+': artifact reused by another sample')
        seen_paths.add(path.resolve())
        files.append(dict(id=iid,path=str(path),sha256=sha))
    return files,E.digest([(r['id'],r['sha256']) for r in files])

def card(ctx):
    import studio as S
    plan = frozen(ctx)
    items = active(ctx)
    rest = remaining(ctx)
    card = dict(mode='explore',order=ctx.order['id'],version=ctx.order['version'],media='static',brand=ctx.answer('brand') or 'off',
                input_fingerprint=plan['input_fingerprint'],eligible_refs=plan['eligible_refs'],drop_profiles=ctx.order.get('drop_profiles',[]),
                elements=[dict(id=it['id'],profile=it['profile_id'],persona=it['persona'],scene=it['scene'],style=it['style'],
                               effective_render=it['effective_render'],archetype=it['archetype'],ratio=it['ratio'],text=S.full_copy(it['copy']),
                               inactive_axes=E.inactive(it),composition_mode=it['composition_mode'],fallback=it.get('composition_fallback')) for it in items],
                sample=dict(items=ctx.order['sample_ids'],images=4,credits=0),
                pack=dict(items=[it['id'] for it in rest],images=len(rest),credits=0,plan_sha256=E.digest(rest)),checks=[],gates=[],ok=True,
                critic=dict(advisory=True,command='critic --batch <dir>',status=plan.get('critic','off'),after='generation'),
                model_advice=[dict(id=it['id'],**it['model_advice']) for it in items if it.get('model_advice')])
    card['plan_sha256'] = E.digest(dict(frozen=ctx.order['frozen_plan_sha256'],active=[it['id'] for it in items],samples=ctx.order['sample_ids']))
    try:
        files,sha = artifact(ctx)
        rev = (ctx.order.get('approvals') or {}).get('sample_review') or {}
        card['sample']['review_valid'] = rev.get('v')=='approve' and rev.get('version')==ctx.order['version'] and rev.get('file_sha256')==sha
        if card['sample']['review_valid']:
            # Include every path as well as SHA: the aggregate artifact hash omits paths.
            card['sample']['reviewed_files'] = [dict(id=r['id'],file=r['path'],sha256=r['sha256']) for r in files]
    except S.Refusal:
        card['sample']['review_valid'] = False
    runs = ctx.order.get('runs',{})
    if runs.get('pack'):
        try:
            authorize(ctx,'pack',card)
            card['next'] = button(ctx,runs['pack'],_authorized=True)
        except S.Refusal as exc:
            card['next']='Продолжение запрещено: '+str(exc)
    elif runs.get('sample'):
        card['next'] = ('заказ завершён после оценки четырёх образцов' if not rest and card['sample']['review_valid'] else
                        f"Оценка образца: studio review --order {ctx.order['id']} --v approve --evidence \"<слова Max>\"; затем отдельное согласие на {len(rest)} PNG")
        if not card['sample']['review_valid']:
            try:
                authorize(ctx,'sample',card)
                card['next'] += '\n' + button(ctx,runs['sample'],_authorized=True)
            except S.Refusal as exc:
                card['next'] += '\nПродолжение запрещено: '+str(exc)
    else:
        card['next'] = f"«Утверждаю» → studio approve --order {ctx.order['id']} --card --evidence \"<слова Max>\" → studio go --sample"
    card['card_sha256'] = E.digest({k:v for k,v in card.items() if k!='next'})
    return card

def render(card):
    lines = [f"Заказ {card['order']} · разведка · версия {card['version']} · brand={card['brand']}",
             'Отпечаток входов: '+card['input_fingerprint'],f"Подходящих layout-референсов: {card['eligible_refs']}"]
    for it in card['elements']:
        lines.append(f"{it['id']} · {it['profile']} · {it['persona'] or 'без людей'} · {it['scene']} · {it['style']} → {it['effective_render']} · {it['ratio']}")
        lines.extend(f'  {key}: «{value}»' for key,value in it['text'])
        if it['inactive_axes']:
            lines.append('  Неактивны: '+', '.join(it['inactive_axes']))
        if it['fallback']:
            lines.append('  controlled: '+it['fallback'])
    lines.extend([f"Образец: 4 разных профиля · {', '.join(card['sample']['items'])} · 0 кр.",
                  f"Пак: ровно {card['pack']['images']} оставшихся PNG · 0 кр.",card['next']])
    return '\n'.join(lines)

def write_subset(ctx,items,stage):
    plan = frozen(ctx)
    with core.state_lock(ctx.out):
        bid = core.next_batch_id(ctx.out,core.now_iso()[:10].replace('-',''))
        batch = dict(mode='explore',batch_id=bid,created=core.now_iso(),prefix='AIF',est_credits=0,
                     items=[dict(deepcopy(it),index=i) for i,it in enumerate(items)],input_fingerprint=plan['input_fingerprint'],inputs=plan['inputs'],
                     studio_order=ctx.order['id'],studio_version=ctx.order['version'],stage=stage,critic=plan.get('critic','off'))
        batch.update(studio_orders=str(ctx.orders_root.resolve()),studio_frozen_sha256=ctx.order['frozen_plan_sha256'])
        batch['diversity'] = E.diversity(ctx.presets,batch['items'],plan['memory'])
        core.write_json(ctx.out/bid/'batch.json',batch)
    return dict(route='factory',model='chatgpt',batch=bid,credits=0,items=[it['id'] for it in items],at=core.now_iso())

def button(ctx,run,*,_authorized=False):
    import jobs as J
    batch = core.read_json(ctx.out/run['batch']/'batch.json')
    if not _authorized:
        authorize(ctx,batch['stage'])
    status = J.batch_status(batch,J.load_jobs(ctx.out/run['batch'],batch),core.load_registry(ctx.state)['items'],core.read_json(ctx.out/run['batch']/'results.json'))
    n = len(status['todo'])
    if status['unknown']:
        return f"status --batch {ctx.out/run['batch']}: неизвестный исход, повторная отправка запрещена"
    if not n:
        return f"status --batch {ctx.out/run['batch']} → album → review/verdict"
    return f"Сгенерить {n} картинки по подписке · 0 кр. → python -B -X utf8 factory/factory.py gen --batch {ctx.out/run['batch']} --state {ctx.state} --confirm-images {n}"

def approve(ctx,what,evidence,credits=None,images=None,*,expect_version=None,expect_card_sha256=None):
    import studio as S
    if not evidence or not evidence.strip():
        raise S.Refusal('нужны слова Max (--evidence)')
    current = card(ctx)
    S.check_card_expectations(current,expect_version,expect_card_sha256)
    ap = ctx.order.setdefault('approvals',{})
    if what=='card':
        ap['card'] = dict(version=ctx.order['version'],card_sha256=current['card_sha256'],plan_sha256=current['plan_sha256'],evidence=evidence,at=core.now_iso())
        ctx.order['status']='approved'
        return ap['card']
    if what=='pack':
        S.require_card(ctx)
        review = S.check_review(ctx)
        n = len(remaining(ctx))
        if not n:
            raise S.Refusal('остаток M=0: заказ завершается после оценки образцов; пак не создаётся')
        if credits!=0 or type(images) is not int or images!=n:
            raise S.Refusal(f'нужно точное согласие --credits 0 --images {n}')
        ap['pack']=dict(version=ctx.order['version'],card_sha256=current['card_sha256'],plan_sha256=current['pack']['plan_sha256'],sample_sha256=review['file_sha256'],
                        credits=0,images=n,evidence=evidence,at=core.now_iso())
        return ap['pack']
    raise S.Refusal('approve: --card или --pack')

def go(ctx,stage):
    import studio as S
    if stage not in ('sample','pack'):
        raise S.Refusal('explore: только --sample или --pack')
    runs=ctx.order.setdefault('runs',{})
    current=authorize(ctx,stage)
    if runs.get(stage):
        return dict(step='already',run=runs[stage],next=button(ctx,runs[stage],_authorized=True))
    if stage=='sample':
        items=[it for iid in ctx.order['sample_ids'] for it in frozen(ctx)['items'] if it['id']==iid]
    else:
        items=remaining(ctx)
    runs[stage]=write_subset(ctx,items,stage)
    runs[stage]['button']=button(ctx,runs[stage])
    ctx.order.update(lock_runs=True,status=stage)
    S.event(ctx.order,'go_explore_'+stage,batch=runs[stage]['batch'])
    return dict(step='explore_'+stage,run=runs[stage],next=runs[stage]['button'])


def authorize(ctx,stage,current=None):
    import studio as S
    current=S.require_card(ctx,current)
    if stage=='pack':
        review=S.check_review(ctx)
        ap=ctx.order.get('approvals',{}).get('pack') or {}
        items=remaining(ctx)
        if not items:
            raise S.Refusal('M=0: пустой пак не создаётся')
        if (ap.get('version')!=ctx.order['version'] or ap.get('plan_sha256')!=current['pack']['plan_sha256'] or
            ap.get('sample_sha256')!=review['file_sha256'] or ap.get('images')!=len(items) or ap.get('credits')!=0):
            raise S.Refusal('нет согласия на точный оставшийся план и нынешний образец')
    return current


def authorize_batch(batch,bdir,state):
    """Called under executor locks immediately before any submission."""
    import studio as S
    if batch.get('mode')!='explore' or not batch.get('studio_order'):
        return
    try:
        root=Path(batch['studio_orders'])
        order=S.load_order(root,batch['studio_order'])
        if not order or order.get('mode')!='explore':raise S.Refusal('studio order missing')
        ctx=S.Ctx(order,Path(bdir).parent,state,root)
        if (batch.get('studio_version')!=order['version'] or batch.get('studio_frozen_sha256')!=order.get('frozen_plan_sha256') or
            batch.get('input_fingerprint')!=frozen(ctx)['input_fingerprint']):
            raise S.Refusal('studio version/fingerprint changed')
        stage=batch['stage'];authorize(ctx,stage)
        run=order.get('runs',{}).get(stage) or {}
        expected=([it for iid in order['sample_ids'] for it in frozen(ctx)['items'] if it['id']==iid] if stage=='sample' else remaining(ctx))
        expected=[dict(deepcopy(it),index=i) for i,it in enumerate(expected)]
        raw=core.read_json(Path(bdir)/'batch.json')
        if run.get('batch')!=Path(bdir).name or E.digest(raw['items'])!=E.digest(expected):
            raise S.Refusal('studio batch/plan does not match order')
    except (S.Refusal,KeyError,TypeError,ValueError,OSError) as exc:
        import hf_cli as H
        raise H.ArgError('studio consent refused: '+str(exc)) from exc

def review(ctx,verdict,evidence,*,expect_version=None,expect_file=None,expect_sha=None):
    import studio as S
    S.require_card(ctx)
    if not evidence or not evidence.strip() or verdict not in ('approve','reject','rework'):
        raise S.Refusal('нужен вердикт и слова Max')
    files,sha=artifact(ctx)
    S.check_review_expectations(ctx,[r['path'] for r in files],sha,expect_version,expect_file,expect_sha)
    ap=ctx.order.setdefault('approvals',{})
    ap['sample_review']=dict(v=verdict,files=files,file_sha256=sha,version=ctx.order['version'],evidence=evidence,at=core.now_iso())
    ap['pack']=None
    ctx.order['status']='closed' if verdict=='approve' and not remaining(ctx) else 'pack_ready' if verdict=='approve' else 'review'
    S.event(ctx.order,'review_explore_sample',v=verdict,sha256=sha)
    return ap['sample_review']
