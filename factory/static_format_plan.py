"""Hybrid static execution planning. Marketing copy and execution have separate contracts."""
from copy import deepcopy
import contextlib
import hashlib
import io
import itertools
import json
from pathlib import Path

import static_formats as S
import static_format_skins as SK
from core import HERE, load_registry, next_batch_id, now_iso, numbering_lock, reserve_numbers, state_lock, write_json


def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf-8')).hexdigest()


def value_label(presets,axis,value):
    if value is None:return None
    table=S.config().get({'text_layout':'text_layouts','typography':'typography'}.get(axis,''),{})
    if value in table:return table[value]['name_ru']
    if axis in ('render_style','style') and value in presets['styles']:
        if presets['styles'][value].get('label_ru'):return presets['styles'][value]['label_ru']
        if axis=='render_style':
            from pack import LABELS
            return LABELS.get('style',{}).get(value,presets['styles'][value].get('label',value))
    if axis=='format' and S.is_format(value):
        return S.get(value,planning=False)['name_ru']
    return None


def as_slot(s,base=None):
    import concepts as C
    return (tuple(s[a] for a in ('angle','format','persona','style','hook')),s['ratio'],
            dict(effective_snapshot=s,concept_ref=s['concept_ref'],formula=s.get('formula'),formula_status='intended',
                 changed=C.snapshot_diff(base or s,s),locked=['hook','copy','angle'],kind='base' if base is None else 'variation',vary=None,parent_id=None))


def slots(presets,c,base,n,vary,ratios,change,parent=None):
    if base.get('static_execution')==41:
        s=deepcopy(base)
        for key,value in change.items():
            if key in ('hook','formula','text_density'):raise ValueError('execution axes preserve approved copy')
            s[key]=value
        if 'format' in change:s['static_format']=S.get(s['format'])
    else:s=base_snapshot(presets,c['id'],change,base.get('ratio'))
    validate(presets,s);result=[as_slot(s)]
    if vary:
        for value in options(presets,s,vary):
            if value==s.get(vary):continue
            other=deepcopy(s);other[vary]=value
            if vary=='format':other['static_format']=S.get(value)
            try:validate(presets,other)
            except ValueError:continue
            slot=as_slot(other,s);slot[2]['vary']=vary;result.append(slot)
            if len(result)==n:break
    return result[:n]


def menu(presets,cid,changes=None,ratios=None):
    import concepts as C
    import pack
    base=base_snapshot(presets,cid,changes,(ratios or [None])[0]);elements=[];candidates={}
    for axis in C.PLANNING_AXES:
        alts=[];pairs=[];refused=[]
        for value in options(presets,base,axis):
            if value==base.get(axis) or axis in ('hook','style'):continue
            target=deepcopy(base);target[axis]=value
            try:
                if axis=='format':target['static_format']=S.get(value)
                validate(presets,target)
                record=dict(id=value,label_ru=value_label(presets,axis,value) or pack.LABELS.get(axis,{}).get(value,str(value)),change={axis:value},companion_changes={})
                alts.append(record);pairs.append((record,as_slot(target,base)))
            except ValueError as exc:refused.append(dict(id=value,reason=str(exc)))
        elements.append(dict(axis=axis,label_ru=pack.AXIS_RU[axis],current=pack.value_record(presets,axis,base.get(axis)),changeable=bool(alts),
                             needs_paid_image=False,alternatives=alts,refused=refused,top=alts[:5],more_count=max(0,len(alts)-5)))
        candidates[axis]=pairs
    return dict(concept=cid,elements=elements,refs=dict(items=[])),next(c for c in presets['concepts'] if c['id']==cid),as_slot(base),candidates


def options(presets, snapshot, axis, state=None):
    if axis=='format':
        return [k for k,r in S.catalogue(state).items() if r['status'] in ('active','needs_font') and not r.get('required_fact_type') and r['family']!='native'
                and not S.missing_slots(dict(snapshot,static_format=r))]
    if axis=='text_layout':return list(S.config()['text_layouts'])
    if axis=='typography':return list(S.config()['typography'])
    if axis in ('style','render_style'):
        row=snapshot['static_format']
        return [k for k in presets['styles'] if k!='screenshot_ui'] if row['plate']['required'] else [k for k in SK.local_styles(row) if k in presets['styles']]
    if axis=='scene':return [k for k,r in presets['scenes'].items() if snapshot['angle'] in r.get('angles',[]) and r.get('cast')=='hero']
    if axis=='persona':
        c=next(c for c in presets['concepts'] if c['id']==snapshot['concept_ref'])
        return c.get('casting_presets') or [k for k,r in presets['personas'].items() if r.get('dossier') in c.get('personas',[])]
    if axis=='ratio':return ['1:1','4:5','9:16']
    if axis=='brand':return ['on','off']
    if axis=='emotion':return list(presets['emotions'])
    if axis=='hook':
        c=next(c for c in presets['concepts'] if c['id']==snapshot['concept_ref'])
        return c['hook_ids']
    return []


_BANK_COPIES={}


def bank_copy(presets,cid,hook_id,revision):
    import pack
    from production import configure
    # Resolve against this supplied bank, including renamed/imported bank IDs.
    # Cache by source content, never by a caller-provided copy/hash or ID alone.
    card=next(c for c in presets['concepts'] if c['id']==cid)
    hook=next(h for h in presets['hooks'] if h['id']==hook_id)
    key=digest([card,hook,presets['angles'][card['angle']],
                {f:presets['formats'][f] for f in card['formats']},presets.get('grids') if card.get('grid') else None,revision])
    if key in _BANK_COPIES:return _BANK_COPIES[key]
    p=configure(presets,revision)
    with contextlib.redirect_stderr(io.StringIO()):
        if card.get('grid') and hook_id!=card['hook_ids'][0]:raise ValueError('grid concept freezes its exact hook')
        _,slot=pack.base_slot(p,cid,{} if card.get('grid') else dict(hook=hook_id))
    if len(_BANK_COPIES)>=512:_BANK_COPIES.clear()
    _BANK_COPIES[key]=deepcopy(slot[2]['effective_snapshot']['copy'])
    return _BANK_COPIES[key]


def copy_check(presets,s):
    from prompt_builder import check_guardrails
    if digest(s.get('approved_copy'))!=s.get('copy_source_sha256') or s.get('copy')!=s.get('approved_copy'):
        raise ValueError('frozen copy changed')
    h=next((h for h in presets['hooks'] if h['id']==s['hook_id'] and h.get('use',True) and h.get('status')!='draft'),None)
    if not h or s['hook']!=h['text'] or s['copy'].get('hook')!=h['text']:raise ValueError('bank hook changed')
    bank=bank_copy(presets,s['source_concept'],s['hook_id'],s.get('prompt_rev',1))
    if s.get('copy_scope')=='hook':
        # Lesson 5 overlay: the chosen hook alone, no unrequested concept lines (still bank text, never more than the bank).
        if s['copy']!={'hook':bank['hook']}:raise ValueError('copy does not match the source concept bank hook')
    elif s['copy']!=bank:raise ValueError('copy does not match the source concept bank')
    from production import forbidden_text
    if forbidden_text(dict(s,disclosure='omit'),presets['guardrails'],s['copy']):raise ValueError('unrequested disclosure')
    check_guardrails(s['copy'],h['text'],presets['guardrails'],presets['angles'][s['angle']].get('proof_points',[]),False)


def validate(presets,s):
    row=s.get('static_format') or S.get(s['format'])
    if row['id']!=s['format'] or row['status'] not in ('active','needs_font'):raise ValueError('format unavailable')
    if not row['id'].startswith('FD_') and S.get(row['id'],planning=False)['status'] not in ('active','needs_font'):raise ValueError('format requires Max decision')
    errors=S.validate(row)
    if errors:raise ValueError('; '.join(errors))
    if row.get('required_fact_type'):
        # Facts are not supplied through a caller's arbitrary dict: only preset bank.
        bank=presets.get('static_facts') or S.config().get('verified_facts',{})
        S.get(row['id'],facts=bank)
        if s.get('verified_fact')!=bank[row['required_fact_type']]:raise ValueError('verified fact differs from the bank')
        from prompt_builder import check_guardrails
        fact=s['verified_fact']['text']
        check_guardrails(dict(sub=fact),s['hook'],presets['guardrails'],presets['angles'][s['angle']].get('proof_points',[])+[fact],False)
    for axis,table in [('text_layout',S.config()['text_layouts']),('typography',S.config()['typography']),('render_style',presets['styles']),('scene',presets['scenes']),('persona',presets['personas'])]:
        if s.get(axis) is not None and s[axis] not in table:raise ValueError('Unknown '+axis+' '+str(s[axis]))
    if s['ratio'] not in row['ratios']:raise ValueError('incompatible ratio')
    if s['brand'] not in ('on','off'):raise ValueError('invalid brand')
    scene=presets['scenes'].get(s['scene'])
    if scene is None and not s.get('grid_recipe'):raise ValueError('scene required')
    if scene and s['angle'] not in scene.get('angles',[]):raise ValueError('scene incompatible with angle')
    if s.get('emotion') and s['emotion'] not in presets['emotions']:raise ValueError('unknown emotion')
    if scene and row['plate']['required'] and s.get('emotion'):
        from concepts import temporal_state, expression_role
        emotion=presets['emotions'][s['emotion']]
        state=temporal_state(scene['moment'])
        role=expression_role(emotion['face']+' '+emotion['body'],emotion.get('mixed_state_justification'))
        if state!='either' and role!='either' and state!=role:raise ValueError('scene conflicts with expression')
    meta=presets.get('hook_meta',{}).get(s['hook_id'],{})
    if scene and meta.get('subject','general')!='general' and scene.get('subject')!=meta['subject']:raise ValueError('hook subject conflicts with scene')
    if s.get('persona') and meta.get('cast','neutral')!='neutral':
        from concepts import rendered_gender
        if rendered_gender(presets['personas'][s['persona']]['look_neutral'])!=meta['cast']:raise ValueError('hook cast conflicts with hero')
    copy_check(presets,s)
    missing=S.missing_slots(s)
    if missing:raise ValueError(row['id']+': missing_slots: '+', '.join(missing))
    if s['render_style'] not in options(presets,s,'render_style'):
        raise ValueError(row['id']+': incompatible render_style: '+str(s['render_style']))
    return row


def base_snapshot(presets, cid, changes=None, ratio=None, state=None):
    import pack
    changes=dict(changes or {})
    card=next((c for c in presets['concepts'] if c['id']==cid),None)
    if not card:raise ValueError('Unknown concept '+cid)
    # Resolve the existing bank/concept copy once through the factory's gates.
    text_changes={k:v for k,v in changes.items() if k in ('hook',)}
    if card.get('grid') and text_changes:
        if text_changes['hook']!=card['hook_ids'][0]:raise ValueError('grid concept freezes its exact hook')
        text_changes={}
    if text_changes and (card.get('casting_presets') or card.get('copy_approval')) and text_changes['hook']!=card['hook_ids'][0]:raise ValueError('authored concept freezes its exact hook')
    with contextlib.redirect_stderr(io.StringIO()):
        _,slot=pack.base_slot(presets,cid,text_changes)
    s=deepcopy(slot[2]['effective_snapshot'])
    s.pop('formula_ast',None);s.pop('_static_formula',None);s.pop('visual_profile',None)
    fid=changes.pop('format',None)
    if not S.is_format(fid):fid='F43'
    bank=presets.get('static_facts') or S.config().get('verified_facts',{})
    row=S.get(fid,state,facts=bank)
    s.update(static_execution=41,concept_ref=cid,format=fid,static_format=row,render_style=s['style'],
             text_layout=row['overlay']['layout'],typography=row['overlay']['typography'],brand='on',ratio=ratio or s['ratio'],
             approved_copy=deepcopy(s['copy']),copy_source_sha256=digest(s['copy']),source_concept=cid,refs=[])
    if row.get('required_fact_type'):s['verified_fact']=deepcopy(bank[row['required_fact_type']])
    if 'style' in changes:
        if 'render_style' in changes and changes['render_style']!=changes['style']:raise ValueError('style and render_style disagree')
        changes['render_style']=changes.pop('style')
    if 'render_style' not in changes and s['render_style'] not in options(presets,s,'render_style'):
        s['render_style']=options(presets,s,'render_style')[0]
    allowed=set(S.EXECUTION_AXES)|{'brand','ratio','emotion','hook'}
    if set(changes)-allowed:raise ValueError('unsupported format controls: '+','.join(sorted(set(changes)-allowed)))
    for key,value in changes.items():
        if key=='hook':continue
        if value in ('none','null') and key in S.NEW_AXES:continue
        s[key]=None if value in ('none','null') else value
    # style is the legacy source; render_style is the independent execution axis.
    validate(presets,s)
    return s


def zones(s):
    row=s['static_format'];out=deepcopy(row['zones'])
    for z in out:
        if z['id']=='text':
            use_skin=SK.skin_of(row) and not row['plate']['required'] and s['text_layout']==row['overlay']['layout']
            z['box']=deepcopy(SK.BOX if use_skin else S.config()['text_layouts'][s['text_layout']]['box'])
    return out


def prompt(presets,s):
    row=s['static_format'];scene=presets['scenes'].get(s['scene']) or dict(location='Original unbranded collage',moment='Static objects',props=[])
    person=presets['personas'].get(s.get('persona'),{})
    expression=presets['emotions'].get(s.get('emotion'),{})
    hero=(person.get('look_neutral','Synthetic adult')+' '+expression.get('face','')) if person else 'No people.'
    # The model never receives advertising copy, competitors' text, names, logos or identities.
    return ' '.join([
        'HERO: '+hero+' Synthetic adult face with no celebrity likeness.',
        'ENVIRONMENT: '+scene['location']+'. '+scene['moment']+'. Props: '+', '.join(scene.get('props',[]))+'. Screens remain blank or face away from the viewer.',
        'LIGHTING AND RENDER: '+presets['styles'][s['render_style']]['prompt'],
        'COMPOSITION: '+json.dumps(dict(format=row['id'],scene=row['plate']['scene'],ratio=s['ratio'],zones=zones(s),grid_tiles=row.get('grid_tiles',[])),ensure_ascii=False,sort_keys=True)+'. '+row['plate']['instruction'],
        'TEXT OVERLAY: No text in the model plate. All approved copy is rendered locally after plate approval.',
        'TYPOGRAPHY: Local overlay profile '+s['typography']+'. Brand affects palette, logo and button only.',
        'QUALITY: Keep faces and hands outside every reserved ROI. Empty screens and props.',
        'NEGATIVES: No letters, numerals, readable text, watermarks, system UI, service logos or competitor identity.',
    ])


def item(presets,s,index=0,number=1,prefix='AIF'):
    from prompt_builder import ratio_token
    row=validate(presets,s)
    concept=f'{prefix}_{number:03d}'
    return dict(**{k:deepcopy(v) for k,v in s.items() if k not in ('approved_copy','static_format','model')},
                id=f'{concept}_v{index+1}_{ratio_token(s["ratio"])}',concept=concept,index=index,effective_snapshot=deepcopy(s),
                prompt=prompt(presets,s),method='static_format',model='chatgpt_imagegen' if row['plate']['required'] else 'local_static',
                params={},est_credits=0,plate_required=row['plate']['required'],compose_roi=zones(s),
                format_name_ru=row['name_ru'],preview_ru=row['preview_ru'],font_status=S.font_profile(s['typography'])['status'],
                risk_flags=[],kind='base' if index==0 else 'variation',changed={},locked=['hook','copy','angle'],vary=None,
                same_prompt=False,reroll=False)


def effective_axes(s,presets=None):
    if presets is None:
        from prompt_builder import load_presets
        presets=load_presets()
    def effective(s,axis):
        row=s['static_format'];plate=row['plate']['required']
        if axis=='format':
            # Selected layout/typography replace defaults; IDs and seed comments
            # are not visible changes in either the local card or model plate.
            row=deepcopy(row);row['zones']=zones(s)
            row['overlay']['layout']=s['text_layout'];row['overlay']['typography']=s['typography']
            return S.execution_fingerprint(row)
        if axis=='scene':
            scene=presets['scenes'].get(s.get(axis),{})
            return (scene.get('location'),scene.get('moment'),tuple(scene.get('props',[]))) if plate else None
        if axis=='persona':return presets['personas'].get(s.get(axis),{}).get('look_neutral') if plate else None
        if axis in ('typography','text_layout') and row['family']=='native':return None
        if axis=='typography':
            font=S.font_profile(s[axis]);return (font['effective_file'],font['css'])
        if axis=='render_style':return presets['styles'].get(s[axis],{}).get('prompt') if plate else SK.style_css(row,s[axis])
        return s.get(axis)
    return {k:effective(s,k) for k in S.EXECUTION_AXES}


def distance(a,b,presets=None):
    aa,bb=effective_axes(a,presets),effective_axes(b,presets)
    # Count an axis only when its value changed AND the execution changed.
    return sum(a.get(k)!=b.get(k) and aa[k]!=bb[k] for k in S.EXECUTION_AXES)


def showcase(presets,base,n,state,changes=None):
    from static_experiments import tried_formats, rank_formats
    if not 1<=n<=30:raise ValueError('showcase size must be 1..30')
    fixed=set((changes or {}))&set(S.EXECUTION_AXES)
    if 'style' in (changes or {}):fixed.add('render_style')
    tried=tried_formats(state)
    ordered=[r['id'] for r in rank_formats(state) if r['id'] in options(presets,base,'format',state)]
    pools={k:([base[k]] if k in fixed else options(presets,base,k,state)) for k in S.EXECUTION_AXES}
    if 'format' not in fixed:pools['format']=[base['format']]+[f for f in ordered if f!=base['format']]
    candidates=[deepcopy(base)]
    concept=next(c for c in presets['concepts'] if c['id']==base['concept_ref'])
    designs=[]
    for design in concept.get('visual_variants',[]):
        s=deepcopy(base)
        for key,value in design.items():
            if key in S.EXECUTION_AXES and key not in fixed:s[key]=value
        s['static_format']=S.get(s['format'],state)
        try:validate(presets,s)
        except ValueError:continue
        designs.append(s);candidates.append(s)
    # Different strides cover combinations without enumerating a huge Cartesian product.
    for j in range(max(256,n*100)):
        s=deepcopy(base)
        s['format']=pools['format'][j%len(pools['format'])]
        s['static_format']=S.get(s['format'],state)
        for k in S.EXECUTION_AXES:
            if k=='format':continue
            pool=pools[k] if k in fixed else options(presets,s,k,state)
            stride=7 if k=='text_layout' else 3 if k=='render_style' else 5
            if pool:s[k]=pool[(j//len(pools['format'])+(j%len(pools['format']))*stride)%len(pool)]
        try:validate(presets,s)
        except ValueError:continue
        candidates.append(s)
    # Keep the chosen sample stable. Full-pack novelty is mandatory, including fixed-format packs.
    chosen=[base]
    need=S.config()['min_pairwise_distance']
    signatures={id(s):effective_axes(s,presets) for s in candidates+[base]}
    fingerprints={id(s):S.execution_fingerprint(s['static_format']) for s in candidates+[base]}
    def apart(a,b):
        return sum(a.get(k)!=b.get(k) and signatures[id(a)][k]!=signatures[id(b)][k] for k in S.EXECUTION_AXES)
    while len(chosen)<n:
        valid=[s for s in candidates if all(apart(s,c)>=need for c in chosen)]
        if not valid:raise ValueError('Cannot satisfy showcase pairwise diversity; release execution controls or reduce size')
        valid.sort(key=lambda s:(s['format'] in tried or any(fingerprints[id(c)]==fingerprints[id(s)] for c in chosen),
                                not any(all(s[k]==d[k] for k in S.EXECUTION_AXES) for d in designs),
                                -min(apart(s,c) for c in chosen),s['format'],s['text_layout'],s['render_style'],s['typography'],str(s['scene']),str(s['persona'])))
        chosen.append(valid[0])
    if len({S.execution_fingerprint(s['static_format']) for s in chosen if s['format'] not in tried})<S.config()['novelty_min']:
        raise ValueError('Showcase novelty quota: no untried format; import/approve a new design or use mode test')
    return chosen


def plan_pack(presets,concept,changes,ratios_arg,size,vary=None,mix=None,model=None,rebase=False,max_credits=None,
              out=None,state=None,write=True,mode='test',values=None,**kwargs):
    import concepts as C
    if model not in (None,'chatgpt'):raise ValueError('hybrid formats require compose/ChatGPT or a local plate-free renderer')
    if mode not in ('showcase','test'):raise ValueError('unknown pack mode')
    if mode=='showcase' and (vary or mix or values):raise ValueError('showcase cannot combine one-axis vary/mix/values')
    out,state=Path(out or HERE/'out'),Path(state or HERE/'state')
    if write:
        from static_experiments import sync
        sync(out,state)
    ratios=(ratios_arg or '9:16').split(',')
    if len(ratios)!=1:raise ValueError('one ratio per static execution pack')
    base=base_snapshot(presets,concept,changes,ratios[0],state)
    if mode=='showcase':snaps=showcase(presets,base,size,state,changes)
    else:
        if not 1<=size<=30:raise ValueError('size must be 1..30')
        if size>1 and (not vary or mix):raise ValueError('test mode requires exactly one --vary axis')
        targets=values or [base.get(vary)]+[x for x in options(presets,base,vary,state) if x!=base.get(vary)]
        snaps=[base]
        for v in targets[1:]:
            s=deepcopy(base);s[vary]=v
            if vary=='format':s['static_format']=S.get(v,state)
            if vary in ('hook','formula'):raise ValueError('execution test freezes copy; use the legacy hook test route')
            try:validate(presets,s)
            except ValueError:continue
            if any(distance(s,other,presets)==0 for other in snaps):continue
            snaps.append(s)
            if len(snaps)==size:break
        if size==1:snaps=[base]
        if len(snaps)!=size:raise ValueError('not enough compatible one-axis variants')
    with numbering_lock(out,state) if write else contextlib.nullcontext(), state_lock(out) if write else contextlib.nullcontext():
        number=C._planner().next_concept_number(out,load_registry(state),'AIF',state)
        items=[item(presets,s,i,number) for i,s in enumerate(snaps)]
        for it in items:
            it['changed']=C.snapshot_diff(base,it['effective_snapshot'])
            it['interaction']=mode=='showcase';it['vary']=vary if mode=='test' else 'showcase'
        created=now_iso();bid=next_batch_id(out,created[:10].replace('-',''))
        batch=dict(batch_id=bid,created=created,mode='static_formats',prefix='AIF',est_credits=0,items=items,
                   pack=dict(concept=concept,size=size,mode=mode,axes=list(S.EXECUTION_AXES) if mode=='showcase' else [vary] if vary else [],
                             interaction=mode=='showcase',sample=size==1,copy_frozen=True),
                   render_command='anim still --batch '+str(out/bid),requires_visual_review=True)
        if write:
            reserve_numbers(out,items,state);write_json(out/bid/'batch.json',batch)
    return dict(batch=batch,axes=batch['pack']['axes'],existing_base=None,base_item=items[0])


def flags(presets,it):
    s=it.get('effective_snapshot',{});bad=[]
    checked=deepcopy(s)
    if s.get('format_plate'):
        if s.get('copy') or it.get('copy') or s.get('deferred_copy')!=it.get('deferred_copy'):bad.append('plate_copy_contract')
        checked['copy']=checked.get('deferred_copy')
    try:validate(presets,checked)
    except (ValueError,KeyError) as exc:bad.append('static_format_contract: '+str(exc))
    if it.get('prompt')!=prompt(presets,s) or it.get('copy')!=s.get('copy'):bad.append('effective_snapshot_truth')
    if any(it.get(k)!=s.get(k) for k in S.EXECUTION_AXES):bad.append('execution_axis_truth')
    return bad
