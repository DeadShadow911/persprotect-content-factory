"""Versioned Studio integration for static execution formats and zoom sources."""
from copy import deepcopy
from pathlib import Path
import static_formats as SF
import static_format_plan as P
from core import read_json,now_iso


def enabled(ctx):
    return ctx.order.get('execution_version')==41 and ctx.order['media'] in ('static','animated') and ctx.order.get('mode')!='explore'


def groups(order):
    rows=[('Основа',['basis','concept','image_source']),('Формат',['format','ratio']),
          ('Исполнение',['text_layout','render_style','typography','persona','scene','emotion']),
          ('Текст и бренд',['hook','brand']),('Пак',['pack_axis','pack_size'])]
    if order['media']=='animated':rows.append(('Движение и звук',['zoom_profile','duration','music']))
    return rows


def changes(ctx,upto=None):
    result={}
    for key in ('format','text_layout','render_style','typography','persona','scene','emotion','hook','brand'):
        if key==upto:break
        value=ctx.answer(key)
        if value not in (None,'auto','showcase'):result[key]=value
    # The sample uses one design; showcase selection remains open.
    return result


def options(ctx,key):
    import studio as S
    if key=='image_source':return [S.option('chatgpt','Сцена по подписке или полностью локальная карточка','Точный текст накладывается локально',True)],[]
    if key=='format':
        rows=[S.option('showcase','Разные — показ','Один текст, разные исполнения',True)]
        base=P.base_snapshot(ctx.presets,ctx.concept_id(),ratio=ctx.answer('ratio'),state=ctx.state)
        notes=[]
        for r in SF.catalogue(ctx.state).values():
            if r['status'] not in ('active','needs_font') or r.get('required_fact_type'):continue
            missing=SF.missing_slots(dict(base,static_format=r))
            if missing:notes.append(r['id']+': missing_slots — '+', '.join(missing));continue
            rows.append(S.option(r['id'],r['name_ru'],r['preview_ru']))
        return rows,notes
    if key=='ratio':return [S.option(r,r,recommended=r=='9:16') for r in ('9:16','4:5','1:1')],[]
    if key in (*SF.NEW_AXES,'persona','scene','emotion','hook'):
        base=P.base_snapshot(ctx.presets,ctx.concept_id(),changes(ctx,key),ctx.answer('ratio'),ctx.state)
        values=P.options(ctx.presets,base,key,ctx.state)
        if key=='hook':values=[base['hook_id']]
        rows=[] if key=='hook' else [S.option('auto','Подобрать разные исполнения','Завод обеспечивает разнообразие показа',True)]
        import pack
        for value in values:
            label=(next(h['text'] for h in ctx.presets['hooks'] if h['id']==value) if key=='hook' else
                   P.value_label(ctx.presets,key,value) or pack.value_record(ctx.presets,key,value)['label_ru'])
            rows.append(S.option(value,label,recommended=key=='hook'))
        return rows,[]
    if key=='pack_axis':
        rows=[S.option('showcase','Разные исполнения — показ','Не менее трёх отличий между каждой парой',ctx.answer('format')=='showcase')]
        rows += [S.option(k,{'text_layout':'Раскладка','typography':'Шрифт','render_style':'Стиль','persona':'Герой','scene':'Сцена','format':'Формат'}[k],recommended=ctx.answer('format')!='showcase' and k=='render_style') for k in SF.EXECUTION_AXES]
        return rows,[]
    return None


def plan(ctx,size=1,vary=None,write=False):
    import studio as S
    # Freeze the full reviewable execution plan. Memory updates after sample approval
    # cannot silently replace its variants.
    n=max(size,int(ctx.answer('pack_size') or 1))
    change=changes(ctx);mode='showcase' if ctx.answer('pack_axis')=='showcase' or not ctx.answer('pack_axis') and ctx.answer('format')=='showcase' else 'test'
    axis=None if mode=='showcase' else (vary or ctx.answer('pack_axis') or 'render_style')
    key=P.digest(dict(changes=change,size=n,mode=mode,axis=axis,ratio=ctx.answer('ratio'),concept=ctx.concept_id(),
                      presets={k:v for k,v in ctx.presets.items() if not k.startswith('_')}))
    cached=ctx.order.get('format_plan',{})
    if cached.get('key')!=key:
        from static_experiments import sync
        sync(ctx.out,ctx.state)
        result=P.plan_pack(ctx.presets,ctx.concept_id(),change,ctx.answer('ratio'),n,vary=axis,mode=mode,out=ctx.out,state=ctx.state,write=False)
        cached=dict(key=key,batch=result['batch']);ctx.order['format_plan']=deepcopy(cached)
    batch=deepcopy(cached['batch']);base=deepcopy(batch['items'][0]);sample=(ctx.order.get('runs') or {}).get('sample')
    if size==1:batch['items']=[base]
    elif sample:
        batch['items']=batch['items'][1:];batch['pack']['base_ref']=sample['item']
    if write:
        from lessons_static import save_items
        batch=save_items(batch['items'],ctx.out,ctx.state,'static_formats',pack=batch['pack'],requires_visual_review=True)
        from static_experiments import record_plan
        record_plan(batch,ctx.state)
    return dict(batch=batch,base_item=base,existing_base=None,axes=batch['pack']['axes'])


def card(ctx):
    import studio as S
    title,keys=S.pending(ctx)
    if title:raise S.Refusal('ещё не всё согласовано: '+title+' — '+', '.join(keys))
    c=ctx.concepts[ctx.concept_id()];candidates,basis_note=S.basis_candidates(ctx,ctx.answer('basis'))
    if c['id'] not in candidates:raise S.Refusal('концепт не соответствует основе')
    base=plan(ctx)['base_item'];s=base['effective_snapshot'];size=int(ctx.answer('pack_size') or 1)
    card=dict(order=ctx.order['id'],version=ctx.order['version'],media=ctx.order['media'],execution_version=41,
              concept=c['id'],concept_name=c['name'],dossier_angle=c.get('dossier_angle'),basis=ctx.answer('basis'),basis_note=basis_note,
              answers={k:r['value'] for k,r in ctx.order['answers'].items()},checks=[],gates=[],notes=list(ctx.notes),
              proposals=[k for k,r in ctx.order['answers'].items() if r.get('by')=='proposal'])
    card['sample']=dict(item=base['id'],prompt=base['prompt'],copy=base['copy'],text=S.full_copy(base['copy']),model=base['model'],credits=0,
                        images=int(base['plate_required']),snapshot=s,format_name_ru=base['format_name_ru'],preview_ru=base['preview_ru'],
                        route='Сцена без текста → локальный текст' if base['plate_required'] else 'Локальная карточка',existing=None,font=SF.font_profile(s['typography']))
    if size>1:
        items=plan(ctx,size)['batch']['items'];var=[i for i in items if i['kind']!='base']
        card['pack']=dict(size=size,axis=ctx.answer('pack_axis'),credits=0,images=sum(i['plate_required'] for i in var),
            variations=[dict(item=i['id'],label=i['format_name_ru'],preview_ru=i['preview_ru'],text=S.full_copy(i['copy'])) for i in var],
            plan_sha256=S.digest([i['prompt'] for i in var]))
    card['checks']=['✓ точный текст взят из банка; исполнение проверено планировщиком']
    card['gates']=['Карточка, образец и пак согласуются отдельно; OCR и проверка человеком обязательны.']
    for k,v in ctx.order.get('blocked_requests',{}).items():card['checks'].append('✗ '+S.KEY_RU.get(k,k)+': '+str(v.get('reason') or v.get('value')))
    if ctx.order['media']=='animated':card['motion']=dict(profile=ctx.answer('zoom_profile'),amount_percent=5,duration_s=ctx.answer('duration'),music=ctx.answer('music'))
    card['ok']=not any(x.startswith('✗') for x in card['checks']);card['plan_sha256']=S.plan_fingerprint(card)
    card['progress']=S.sample_progress(ctx);card['next']=S.stage_next(ctx,card)
    card['card_sha256']=S.digest(card)
    return card


def render(card):
    s=card['sample'];lines=[f"Заказ {card['order']} · {card['concept_name']}",
        'Формат: '+s['format_name_ru'],'Превью: '+s['preview_ru']]
    for axis in SF.NEW_AXES:
        from prompt_builder import load_presets
        lines.append({'text_layout':'Раскладка','render_style':'Стиль','typography':'Шрифт'}[axis]+': '+P.value_label(load_presets(),axis,s['snapshot'][axis]))
    if s['font']['status']=='needs_font':lines.append('Выбранная гарнитура пока отсутствует: временно используется локальный Geist с лицензией OFL.')
    lines += ['Текст:']+[text for _,text in s['text']]
    lines.append(s['route']+' · 0 кр.')
    if card.get('pack'):lines+=['Исполнения пака:']+[v['label']+' — '+v['preview_ru'] for v in card['pack']['variations']]
    if card.get('motion'):lines.append('Анимация: готовая карточка → зум; проверка текста и обрезки перед рендером.')
    lines+=card['checks']+card['gates']
    if card.get('next'):lines.append(card['next'])
    return '\n'.join(lines)


def bound_file(ctx,iid):
    import studio as S
    from anim_compile import file_hash
    batch,it=S.planned_item(ctx,iid);root=ctx.out/batch;media=root/'stills'/(iid+'.png');q=read_json(root/'stills/qa.json',{}).get(iid,{})
    if not media.is_file():return None
    if q.get('status')!='PASS' or q.get('spec_sha256')!=P.digest(it) or q.get('media_sha256')!=file_hash(media):raise S.Refusal('нужна актуальная проверка карточки: DOM, OCR и плата')
    return media


def button(ctx,batch):
    bdir=ctx.out/batch;data=read_json(bdir/'batch.json');n=sum(i['plate_required'] for i in data['items'])
    local=f'formats render --batch "{bdir}"'
    if not n:return 'Локальный рендер · 0 кр. → '+local
    return f'Подготовить {n} сцен без текста: formats plates --batch "{bdir}" → кнопка gen батча сцен → проверка и одобрение сцен человеком → '+local
