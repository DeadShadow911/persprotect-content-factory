"""Lesson 8 reference DAG, factual QA and human SHA decisions. No generator calls.

Plans can be handed to the existing gen/executor. Missing capability leaves a
complete image prompt pack in awaiting_references, never an imagined video input.
"""
from copy import deepcopy
import hashlib
import re
from core import read_json, write_json
from lesson_models import digest, sha
from ugc_refs import local_path, CHECKS
from ugc_pixels import crop_bytes, decode

CHAR_VIEWS = ['front_body', 'back_body', 'neutral_face', 'smiling_face', 'three_quarter', 'profile']
PRODUCT_VIEWS = ['front', 'back', 'side', 'alternate_side', 'hero', 'detail']
FACTS = dict(identity=['one', 'drift', 'second'], anatomy=['correct', 'invalid'],
             mirrored=['no', 'yes'], duplicates=['no', 'yes'], wardrobe=['consistent', 'changed'],
             visibility=['clear', 'obstructed'], capture=['studio', 'phone', 'glossy'],
             version=['exact', 'changed'], views=['correct', 'wrong'], framing=['correct', 'wrong'])
PHYSICAL_REASON = 'У продукта нет физической версии; решение Max о decided_out требуется, не принято агентом.'


def layout(width, height, physical=False):
    """Two full-height body panels, four portraits; product uses a 3x2 grid."""
    boxes = ([(i%3*width//3, i//3*height//2, (i%3+1)*width//3, (i//3+1)*height//2) for i in range(6)]
             if physical else [(0,0,width//4,height), (width//4,0,width//2,height),
                               (width//2,0,3*width//4,height//2), (3*width//4,0,width,height//2),
                               (width//2,height//2,3*width//4,height), (3*width//4,height//2,width,height)])
    pad = max(1, min(width,height)//100)
    return dict(zip(PRODUCT_VIEWS if physical else CHAR_VIEWS, [[x+pad,y+pad,r-pad,b-pad] for x,y,r,b in boxes]))


def product_plan(product, usage=None):
    usage = usage or {}
    if product['name'] == 'PersProtect':
        if product.get('type') != 'web_service':
            raise ValueError('PersProtect has no physical SKU')
        return dict(mode='UI', physical_status='partial', reason=PHYSICAL_REASON, anchors=['UI'])
    if product.get('type') not in ('physical', 'smart_device') or not product.get('sku'):
        raise ValueError('physical product requires one exact SKU')
    extended = any(usage.get(k) for k in ('recurring', 'manipulated', 'multi_angle')) or usage.get('parts',1)>=3
    return dict(mode='PHYSICAL BOARD' if extended else 'PRODUCT', sku=product['sku'],
                views=PRODUCT_VIEWS if extended else [], anchors=(['PRODUCT HERO','PRODUCT DETAIL'] if extended else ['PRODUCT'])
                + (['PACKAGING'] if usage.get('packaging') else []) + (['UI'] if product['type']=='smart_device' else []),
                qa=dict(exact_sku=True, invented_sides=False, six_views=extended, approved_text=product.get('exact_text', [])))


def _origin(origin):
    if not isinstance(origin, dict) or not origin.get('source','').startswith('own:') or not origin.get('evidence'):
        raise ValueError('own provenance required')
    if origin.get('real_person') and not origin.get('permission_evidence'):
        raise ValueError('real face requires permission evidence')
    return deepcopy(origin)


def plan(card, spec=None, model='chatgpt_imagegen'):
    from ugc_story import verify_card
    from static_ratios import check
    verify_card(card)
    if model not in ('chatgpt_imagegen','nano_banana_pro'): raise ValueError('reference executor has no captured ratio contract')
    spec = deepcopy(spec or {})
    if set(spec)-{'characters','looks','ui_states','first_frames'}:
        raise ValueError('unknown reference plan field')
    numbers = [p['number'] for p in card['parts']]
    chars = spec.get('characters') or [dict(id='hero', parts=numbers, origin=dict(source='own:synthetic', evidence='fictional demonstrator from factory persona'))]
    nodes, assignments, ids = [], {}, set()
    ratio = '3:2' if model == 'chatgpt_imagegen' else '16:9'
    def node(iid, role, parts, subject, deps=(), **extra):
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,63}', iid) or iid in ids:
            raise ValueError('unique stable image/character IDs required')
        ids.add(iid)
        n = dict(id=iid, role=role, parts=parts, subject=subject, depends_on=list(deps), **extra)
        n['prompt'] = image_prompt(n, card)
        nodes.append(n)
        return n
    extended = card['reference_plan']['character_mode']=='EXTENDED' or len(chars)>1
    for c in chars:
        if set(c)-{'id','parts','origin','unseen_views'}:
            raise ValueError('character uses the card persona; arbitrary descriptions need a new reviewed brief')
        cid = c['id']
        if not c.get('parts') or any(type(p) is not int or p not in numbers or p in assignments for p in c['parts']):
            raise ValueError('each script part must have one unambiguous character')
        origin = _origin(c.get('origin'))
        unseen=c.get('unseen_views', [])
        if not isinstance(unseen,list) or set(unseen)-set(CHAR_VIEWS): raise ValueError('unknown unseen character view')
        if extended and origin.get('real_person'):
            unseen=sorted(set(CHAR_VIEWS)-set(origin.get('visible_views',[])) | set(unseen))
        source = cid+'-board' if extended else cid+'-quick'
        if extended: check(model, ratio)
        node(source, 'CHARACTER BOARD' if extended else 'CHARACTER', c['parts'], cid, ratio=ratio if extended else '2:3',
             origin=origin, unseen_views=unseen, synthetic_approximation=bool(unseen), operation='generate')
        if extended:
            node(cid+'-face', 'CHARACTER FACE', c['parts'], cid, [source], operation='crop', panel='neutral_face', origin=origin)
            if (card['brief']['scale'] if isinstance(card['brief']['scale'],dict) else {}).get('full_body'):
                node(cid+'-body', 'CHARACTER BODY', c['parts'], cid, [source], operation='crop', panel='front_body', origin=origin)
        for p in c['parts']: assignments[p] = dict(character=cid+'-face' if extended else source, subject=cid)
    if set(assignments)!=set(numbers):
        raise ValueError('character assignment does not cover all parts')
    for look in spec.get('looks', []):
        if set(look) != {'id','character','parts','description','approval'} or not look['parts']:
            raise ValueError('separate approved wardrobe description and part assignment required')
        approval = look['approval']
        if look['description'] not in ('plain blue shirt','plain white shirt','plain gray sweater','plain black shirt','plain green shirt'):
            raise ValueError('choose a catalog wardrobe look; arbitrary production instructions are not clothes')
        if approval.get('reviewer')!='max' or approval.get('sha256')!=digest(look['description']) or not approval.get('evidence'):
            raise ValueError('wardrobe description requires exact human approval')
        if any(p not in assignments or assignments[p]['subject']!=look['character'] or 'look' in assignments[p] for p in look['parts']):
            raise ValueError('wardrobe must belong to the character in that part')
        dep = assignments[look['parts'][0]]['character']
        node(look['id'], 'WARDROBE', look['parts'], look['character'], [dep], description=look['description'], ratio='2:3',
             operation='generate', origin=next(n['origin'] for n in nodes if n['id']==dep))
        for p in look['parts']: assignments[p]['look']=look['id']
    first = card['product']['first_screen']
    states = spec.get('ui_states') or [dict(id='ui-first', parts=numbers, exact_text=[first['text'],*first.get('options',[])],
                                           screen_sha256=card['product']['first_screen_sha256'])]
    for s in states:
        if set(s)-{'id','parts','exact_text','screen_sha256','approval'} or not s.get('exact_text'):
            raise ValueError('exact approved UI state required')
        if s['screen_sha256'] != card['product']['first_screen_sha256']:
            a=s.get('approval',{})
            if a.get('reviewer')!='max' or a.get('sha256')!=digest(s['exact_text']) or not a.get('evidence'):
                raise ValueError('new UI state needs Max exact text approval')
        elif s['exact_text'] != [first['text'],*first.get('options',[])]:
            raise ValueError('UI text differs from the first-screen source')
        from lint import lint_item, authority_findings
        from prompt_builder import load_presets
        current=[first['text'],*first.get('options',[])]
        issues=lint_item({'labels':s['exact_text']},{},load_presets()['guardrails'],frozenset(current))+authority_findings({'labels':s['exact_text']})
        if any(i['level']=='block' for i in issues): raise ValueError('UI text blocked by dossier lint')
        if any(p not in assignments or 'ui' in assignments[p] for p in s['parts']):
            raise ValueError('one UI state per part')
        node(s['id'],'UI',s['parts'],s['id'], operation='import', ratio=card['models'][0]['ratio'],
             exact_text=s['exact_text'], screen_sha256=s['screen_sha256'], first_screen_sha256=card['product']['first_screen_sha256'],
             origin=dict(source='own:ui',evidence='approved funnel source; image import required'))
        for p in s['parts']: assignments[p]['ui']=s['id']
    if any('ui' not in a for a in assignments.values()): raise ValueError('missing UI state')
    for part in card['parts']:
        p=part['number']; a=assignments[p]
        reason=spec.get('first_frames',{}).get(str(p))
        if any(m['model']=='kling3_0' for m in card['models']): reason=reason or 'standard Kling I2V requires first frame'
        if reason:
            deps=[a['character'],a['ui']]+([a['look']] if 'look' in a else [])
            node('frame-'+str(p),'START FRAME',[p],a['subject'],deps,operation='generate',ratio=card['models'][0]['ratio'],
                 reason=reason,origin=dict(source='own:derived',evidence='approved anchors'), state=part['state_in'],
                 exact_text=next(n['exact_text'] for n in nodes if n['id']==a['ui']))
            a['frame']='frame-'+str(p)
    result=dict(version=2,card=card,spec=spec,model=model,credits=0 if model=='chatgpt_imagegen' else None,
                product=product_plan(card['product']), nodes=nodes,assignments={str(k):v for k,v in assignments.items()},
                continuity_lock=dict(identity=card['concept']['look'],wardrobe='canonical base outfit; separate approved looks',
                                     location=card['concept']['setting'], light='available room light',camera=card['concept']['camera'],
                                     parts=[dict(number=p['number'],start=p['state_in'],end=p['state_out']) for p in card['parts']]),
                status='awaiting_references',automatic_approval=False)
    result['sha256']=digest(result)
    return result


def shape(n):
    # The built-in image tool has no size field; without these words a frame with references came back 1199×1312 (03.11.2026).
    if not n.get('ratio'): return ''
    w,h=map(int,n['ratio'].split(':'))
    return ('Tall vertical ' if h>w else 'Wide ' if w>h else 'Square ')+n['ratio']+' image, composed for the full height of this shape. '


def image_prompt(n, card):
    role=n['role']
    identity=card['concept']['look']
    if role=='CHARACTER BOARD':
        return (f"Create a high-resolution photorealistic {n['ratio']} landscape Character Identity Board. Stable character ID {n['subject']}. IDENTITY LOCK: {identity}. "
                'Exactly the same fictional demonstrator, face geometry, skin, apparent age, hairline, hair texture, build and proportions in all six panels. '
                'CANONICAL WARDROBE: one plain unbranded shirt, dark trousers and simple shoes, identical colors, fit, seams and accessories throughout. '
                'LAYOUT: two tall full-body panels on the left: front neutral, back neutral. Right 2x2: neutral frontal head-and-shoulders, warm smiling frontal face, waist-up three-quarter, clean side profile. '
                'STUDIO: light-gray seamless background, flat soft neutral light, stable white balance, realistic skin. Thin dividers and balanced padding; complete body, head, hands and shoes inside panels. '
                'Exactly six views of one identity. No text, labels, logo, watermark, product, scene action, mirrored details, duplicate limbs or second person.')
    if role=='CHARACTER':
        return shape(n)+f'Create one photorealistic smartphone-style medium close-up or half-body character anchor. {identity}. Plain unbranded shirt, natural neutral expression, visible face and hair, realistic anatomy and skin, neutral light, uncluttered background. No text, logos, watermark or beauty filter.'
    if n['operation']=='crop':
        return f"Export the {n['panel']} panel from the approved board, preserving its exact pixels. One clean view without grid, borders, duplicate person or text. Deterministic crop only; independent generation is forbidden."
    if role=='UI':
        return ('Import the approved front-facing UI source for this exact screen state. Preserve orientation, hierarchy, layout, colors, controls, numbers, icons and exact readable text: '
                + repr(n['exact_text'])+'. No redesigned UI, invented features, notifications, mirrored screen, added text or watermark. The phone is a prop, not a physical PersProtect product.')
    if role=='WARDROBE':
        return shape(n)+'Create a separate wardrobe anchor using the approved character face only. Outfit: '+n['description']+'. Preserve the character identity; neutral light, one view, no text, logo or watermark. Do not alter the canonical identity board.'
    from ugc_continuity import describe
    screen=''
    if n.get('exact_text'):
        # Measured on the spam-b screen, 02.11.2026: below about 30% of the frame width the words stop being readable.
        screen=('The phone stands in the near foreground, closer to the camera than the demonstrator, its screen facing the camera straight on, '
                'about one third of the frame width and not covered by hands. The screen shows only this exact text, every word sharp and easy to read: '
                +' / '.join(n['exact_text'])+'. No status bar, clock, browser bar, logo or any other text on the phone or in the room. ')
    if any(p['number'] in n.get('parts',[]) and p.get('delivery')=='ON CAMERA' for p in card.get('parts',[])):
        screen='The demonstrator looks straight into the camera, eyes visible, lips closed. '+screen
    return (shape(n)+'Create the exact opening frame using the approved character, UI and wardrobe anchors. '+describe(n['state'])+'. '
            +card['concept']['setting']+'; '+card['concept']['framing']+'; '+card['concept']['camera']+'. '
            +screen+
            'Paused ordinary consumer-phone UGC, wide-camera perspective, automatic exposure and white balance, available room light, modest dynamic range, mild compression texture, slightly imperfect usable crop. '
            'No studio softbox, cinematic grading, glossy retouching, portrait blur, subtitles, watermark or malformed hands. Preserve the exact approved UI text and screen state.')


def verify_plan(p):
    if plan(p['card'],p['spec'],p['model']) != p: raise ValueError('reference plan changed; rebuild')
    return p


def physical_reference_plan(product, usage=None, model='nano_banana_pro'):
    from static_ratios import check
    p=product_plan(product,usage)
    if p['mode']=='UI': return dict(p,nodes=[])
    check(model,'16:9')
    common=('Preserve one exact SKU '+p['sku']+', size, colorway, silhouette, proportions, materials, finish, seams, controls, ports, closures, asymmetry and approved label text. '
            'Neutral seamless studio, soft neutral light, stable white balance. No invented hidden side, label, mechanism, feature, person, props, exploded view, arrows, added text or watermark. Unseen views are synthetic approximations requiring human approval.')
    base=dict(id='product-master',role=p['mode'],depends_on=[],operation='generate',ratio='16:9',
              prompt=('Create exactly six panels: front, back, primary side, important alternate side/top/bottom, three-quarter hero, macro critical detail. Thin dividers and generous padding. ' if p['mode']=='PHYSICAL BOARD' else 'Create one clean three-quarter product view. ')+common,
              qa=p['qa'],exact_text=product.get('exact_text',[]))
    nodes=[base]
    for role in p['anchors']:
        if role in ('PRODUCT HERO','PRODUCT DETAIL'):
            nodes.append(dict(id=role.lower().replace(' ','-'),role=role,operation='crop',depends_on=['product-master'],
                              panel='hero' if role=='PRODUCT HERO' else 'detail',prompt='Export exact approved panel pixels, no grid or duplicate product. '+common,qa=p['qa']))
        elif role=='PACKAGING':
            nodes.append(dict(id='packaging',role=role,operation='import',depends_on=['product-master'],
                              prompt='Separate approved packaging geometry, artwork, labels and finish. '+common,qa=p['qa']))
    return dict(p,nodes=nodes)


def qa_asset(n, file, observation, reader=None, panels=None):
    from imagecheck import verify_image, read_dimensions
    from textcheck import ocr, strict_tokens
    file=local_path(file)
    if file.suffix.lower()=='.png':
        w,h,_=decode(file)
    else:
        if not verify_image(file)['ok']: raise ValueError('real decoded image required')
        w,h=read_dimensions(file)
    before=sha(file)
    if set(observation)!={'sha256','facts'} or observation['sha256']!=before:
        raise ValueError('critic facts must be bound to the actual image SHA')
    facts=observation['facts']
    if set(facts)!=set(FACTS) or any(facts[k] not in FACTS[k] for k in FACTS):
        raise ValueError('only enumerated critic facts; prose cannot enter prompts')
    bad=[]
    if min(w,h)<256: bad.append('resolution')
    if n.get('ratio'):
        rw,rh=map(int,n['ratio'].split(':'))
        if abs(w/h-rw/rh)>0.02: bad.append('ratio')
    board=n['role'] in ('CHARACTER BOARD','PHYSICAL BOARD','PHYSICAL PRODUCT BOARD')
    boxes=None
    if board:
        physical=n['role'] in ('PHYSICAL BOARD','PHYSICAL PRODUCT BOARD')
        boxes=panels or layout(w,h,physical)
        names=PRODUCT_VIEWS if physical else CHAR_VIEWS
        if set(boxes)!=set(names): raise ValueError('exactly six specified panels required')
        pixels=[]; area=0
        for name,box in boxes.items():
            pixels.append(hashlib.sha256(crop_bytes(file,box)).hexdigest())
            x,y,r,b=box; area+=(r-x)*(b-y)
            for other,box2 in boxes.items():
                if other>name and min(r,box2[2])>max(x,box2[0]) and min(b,box2[3])>max(y,box2[1]):
                    raise ValueError('panels overlap')
        if area < w*h*.8: bad.append('panel_coverage')
        if len(set(pixels))!=6: bad.append('duplicate_panels')
    for k,expected in dict(identity='one',anatomy='correct',mirrored='no',duplicates='no',wardrobe='consistent',visibility='clear',version='exact',views='correct',framing='correct').items():
        if facts[k]!=expected: bad.append(k)
    if n['role']=='START FRAME' and facts['capture']!='phone': bad.append('phone_ugc')
    lines=(reader or ocr)(file)
    if not isinstance(lines,list) or any(not isinstance(s,str) for s in lines): raise ValueError('OCR unavailable')
    expected=n.get('exact_text',[])
    if strict_tokens(' '.join(lines))!=strict_tokens(' '.join(expected)): bad.append('exact_text' if expected else 'unwanted_text')
    if sha(file)!=before: raise ValueError('image changed during QA')
    return dict(version=2,node_sha256=digest(n),sha256=before,status='pass' if not bad else 'fail',blocking=bad,facts=facts,
                panels=boxes,ocr_lines=lines,exact_text=expected,checks=dict.fromkeys(CHECKS,not bad),
                production_approved=False)


def fresh_assets(p, assets):
    """Verify files, QA and recursively bound dependencies on every transition."""
    verify_plan(p)
    result={}
    for n in p['nodes']:
        a=assets.get(n['id'])
        if not a: continue
        file=local_path(a['file']); qfile=local_path(a['qa_file'])
        if not file.is_file() or sha(file)!=a['sha256'] or not qfile.is_file() or sha(qfile)!=a['qa_sha256']: continue
        qa=read_json(qfile)
        if qa.get('node_sha256')!=digest(n) or qa.get('sha256')!=a['sha256'] or qa.get('status')!='pass': continue
        # Recompute technical status from saved enumerated observations and OCR;
        # changing a JSON status alone cannot turn a failed image into PASS.
        replay=qa_asset(n,file,dict(sha256=a['sha256'],facts=qa.get('facts',{})),reader=lambda _:qa.get('ocr_lines'),panels=qa.get('panels'))
        if replay!=qa: continue
        deps={d:result[d]['sha256'] for d in n['depends_on'] if d in result}
        if len(deps)!=len(n['depends_on']) or a.get('derived_from',{})!=deps: continue
        approval=a.get('approval',{})
        if approval.get('sha256')!=a['sha256'] or approval.get('verdict')!='approved' or approval.get('reviewer') not in ('max','human') or not approval.get('evidence'): continue
        if n.get('unseen_views') and approval.get('synthetic_approximation') is not True: continue
        if n['operation']=='crop':
            parent=result[n['depends_on'][0]]
            pq=read_json(local_path(parent['qa_file']))
            box=pq['panels'][n['panel']]
            if a.get('lineage')!=dict(board_sha256=parent['sha256'],panel=n['panel'],box=box): continue
            if file.read_bytes()!=crop_bytes(parent['file'],box): continue
        result[n['id']]=a
    return result


def coordinate(p, assets=None):
    assets=assets or {}; fresh=fresh_assets(p,assets)
    pending=[dict(n,status='ready' if all(d in fresh for d in n['depends_on']) else 'waiting_dependencies') for n in p['nodes'] if n['id'] not in fresh]
    return dict(status='references_ready' if not pending else 'awaiting_references',assets=fresh,pending=pending,
                invalidated=sorted(set(assets)-set(fresh)),prompt_pack=[dict(id=n['id'],purpose=n['role'],operation=n['operation'],prompt=n['prompt'],depends_on=n['depends_on']) for n in p['nodes']],
                video_prompts_available=not pending, automatic_approval=False)


def import_asset(p, assets, iid, file, qa_file, decision):
    fresh=fresh_assets(p,assets); n=next(n for n in p['nodes'] if n['id']==iid)
    if not all(d in fresh for d in n['depends_on']): raise ValueError('approve dependencies first')
    file,qa_file=local_path(file),local_path(qa_file)
    a=dict(id=iid,file=str(file),sha256=sha(file),qa_file=str(qa_file),qa_sha256=sha(qa_file),approval=decision,
           derived_from={d:fresh[d]['sha256'] for d in n['depends_on']})
    if n['operation']=='crop':
        parent=fresh[n['depends_on'][0]]; q=read_json(local_path(parent['qa_file']))
        a['lineage']=dict(board_sha256=parent['sha256'],panel=n['panel'],box=q['panels'][n['panel']])
    updated=dict(assets,**{iid:a})
    if iid not in fresh_assets(p,updated): raise ValueError('technical QA and current human SHA decision required; PASS is not approval')
    return updated


def derive(p, assets, iid, dest):
    fresh=fresh_assets(p,assets); n=next(n for n in p['nodes'] if n['id']==iid)
    if n['operation']!='crop' or any(d not in fresh for d in n['depends_on']): raise ValueError('approved parent board required')
    parent=fresh[n['depends_on'][0]]; qa=read_json(local_path(parent['qa_file'])); box=qa['panels'][n['panel']]
    dest=local_path(dest)
    if dest==local_path(parent['file']): raise ValueError('do not overwrite the canonical board')
    dest.parent.mkdir(parents=True,exist_ok=True); dest.write_bytes(crop_bytes(parent['file'],box))
    return dict(file=str(dest),sha256=sha(dest),lineage=dict(board_sha256=parent['sha256'],panel=n['panel'],box=box),status='awaiting_qa_and_approval')


def generation_batch(p, assets, iid, out, state, request_review=None):
    """Only plan the ready node; gen still owns --confirm-images N and its journal."""
    from core import state_lock
    out,state=local_path(out),local_path(state)
    fresh=fresh_assets(p,assets); n=next(n for n in p['nodes'] if n['id']==iid)
    if n['operation']!='generate' or iid in fresh or any(d not in fresh for d in n['depends_on']):
        raise ValueError('only ready generation nodes; approve boards before dependent images')
    inputs=[fresh[d] for d in n['depends_on']]
    contract=dict(plan=p,assets=assets,node=iid)
    cache=out/('UGC-IMAGE-'+digest(dict(plan=p['sha256'],node=iid,deps=[a['sha256'] for a in inputs]))[:20])
    with state_lock(cache):
        prior=read_json(cache/'batch-link.json')
        if prior:
            batch=read_json(local_path(prior['file']))
            if not batch: raise ValueError('image batch missing; retain its journal')
            if p['model']!='chatgpt_imagegen' and request_review:
                from ugc_package_cache import reuse
                return reuse(local_path(prior['file']),dict(request_review=request_review))
            return dict(batch,path=prior['file'])
        if p['model']!='chatgpt_imagegen':
            from lesson_models import plan as paid_plan
            # Raw paid instructions keep the existing request_review/quote/consent gates.
            copy={'labels':n['exact_text']} if n.get('exact_text') else {}
            result=paid_plan(dict(model=p['model'],prompt=n['prompt'],params=dict(aspect_ratio=n['ratio']),
                                 media={'image_references':[a['file'] for a in inputs]} if inputs else {},
                                 copy=copy,textless=not bool(copy),ratio=n['ratio'],request_review=request_review,
                                 ugc_reference_contract=contract),out,state)
        else:
            import explore
            import refs
            from lessons_static import save_items
            bound=[]
            for a in inputs:
                parent=next(x for x in p['nodes'] if x['id']==a['id'])
                role='identity' if parent['role'].startswith('CHARACTER') else 'layout'
                rec=refs.add(a['file'],[role],parent['origin']['source'],note='UGC approved dependency')
                bound.append(dict(id=rec['id'],role=role,path=rec['path'],sha256=rec['sha256']))
            it=deepcopy(explore.plan(4,angle=p['card']['concept']['angle'],no_refs=True,out=out,state=state)['items'][0])
            copy={'labels':n['exact_text']} if n.get('exact_text') else {}
            it.update(prompt=n['prompt'],hook='',hook_id=None,copy=copy,ratio=n['ratio'],model='chatgpt_imagegen',est_credits=0,
                      refs=bound,kind='ugc_reference',textless=not bool(copy))
            it['effective_snapshot'].update(ugc_image=contract,copy=copy,hook='',hook_id=None,ratio=n['ratio'],refs=bound)
            result=save_items([it],out,state,'ugc_reference',recipe='ugc_reference')
            result['path']=str(out/result['batch_id']/'batch.json')
        write_json(cache/'batch-link.json',dict(file=result['path']))
        return result


def generation_flags(item):
    try:
        c=item['effective_snapshot']['ugc_image']; p=verify_plan(c['plan'])
        fresh=fresh_assets(p,c['assets']); n=next(n for n in p['nodes'] if n['id']==c['node'])
        copy={'labels':n['exact_text']} if n.get('exact_text') else {}
        if (n['operation']!='generate' or any(d not in fresh for d in n['depends_on'])
                or item['prompt']!=n['prompt'] or item['ratio']!=n['ratio'] or item['copy']!=copy or item['effective_snapshot']['copy']!=copy
                or item['model']!='chatgpt_imagegen' or item['est_credits']!=0
                or [r['sha256'] for r in item['refs']]!=[fresh[d]['sha256'] for d in n['depends_on']]
                or item['effective_snapshot']['refs']!=item['refs']):
            raise ValueError('image generation contract changed')
    except (ValueError,KeyError,TypeError,StopIteration,OSError): return ['ugc_reference_contract']
    return []


def compiled_copy(item):
    if generation_flags(item): raise ValueError('UGC reference copy contract changed')
    c=item['effective_snapshot']['ugc_image']
    return next(n for n in c['plan']['nodes'] if n['id']==c['node']).get('exact_text',[])


def validate_paid(item, payload=None):
    """Existing paid adapter retains exact request review, quote and money gates."""
    c=item.get('ugc_reference_contract')
    if not c: raise ValueError('UGC paid reference contract missing')
    p=verify_plan(c['plan']); fresh=fresh_assets(p,c['assets'])
    n=next(n for n in p['nodes'] if n['id']==c['node'])
    if n['operation']!='generate' or any(d not in fresh for d in n['depends_on']):
        raise ValueError('paid reference dependencies lack current QA/approval')
    copy={'labels':n['exact_text']} if n.get('exact_text') else {}
    textless=not bool(copy)
    prompt=n['prompt']+(' No text, letters, captions, logos or watermarks anywhere.' if textless else '')
    media={'image_references':[fresh[d]['file'] for d in n['depends_on']]} if n['depends_on'] else {}
    params=dict(aspect_ratio=n['ratio'])
    if (p['model']=='chatgpt_imagegen' or item['model']!=p['model'] or item['ratio']!=n['ratio']
            or item['copy']!=copy or item['textless']!=textless or item['prompt']!=prompt
            or item['media']!=media or item['params']!=params):
        raise ValueError('paid reference differs from compiled image plan')
    if payload is not None and payload!=dict(params,prompt=prompt,**media): raise ValueError('paid reference wire differs from image plan')
    from refs import check_file_identity
    for d in n['depends_on']:
        dep=next(x for x in p['nodes'] if x['id']==d)
        check_file_identity(fresh[d]['file'],declaration=dict(source=dep['origin']['source'],roles_by='human',allowed_roles=['identity']))
    return n


def paid_declaration(item,path):
    validate_paid(item)
    c=item['ugc_reference_contract']; assets=fresh_assets(c['plan'],c['assets'])
    for n in c['plan']['nodes']:
        a=assets.get(n['id'])
        if a and local_path(a['file'])==local_path(path):
            return dict(source=n['origin']['source'],roles_by='human',allowed_roles=['identity'])
    raise ValueError('unbound paid image reference')


def export_manifest(p, assets, dest):
    fresh=fresh_assets(p,assets)
    if len(fresh)!=len(p['nodes']): raise ValueError('awaiting_references: all required real images need QA and approval')
    result=dict(version=1,reference_plan=p,reference_assets=assets,assets=[],clips={})
    for n in p['nodes']:
        a=fresh[n['id']]; role=n['role']; qa=read_json(local_path(a['qa_file']))
        controls=({'face':n['subject'],'hair':n['subject'],'body':n['subject'],'wardrobe':'canonical outfit'} if role.startswith('CHARACTER') else
                  {'wardrobe':n['description']} if role=='WARDROBE' else
                  dict(funnel=p['card']['product']['funnel'],screen_sha256=n['screen_sha256'],first_screen_sha256=n['first_screen_sha256'],state=n['id']) if role=='UI' else
                  {'composition':n['state'],'light':'available room light'})
        preserve=list(controls)
        if role=='START FRAME':
            # Exact approved UI copy is visible in a frame; it is never a new claim.
            pass
        enriched=dict(qa,reviewer=a['approval']['reviewer'],evidence=a['approval']['evidence'],observations=qa['facts'],
                      checks=dict(qa['checks'],phone_ugc=role=='START FRAME',exact_ui=role=='UI',six_consistent_views=role.endswith('BOARD')))
        qpath=local_path(dest).parent/(n['id']+'-manifest-qa.json'); write_json(qpath,enriched)
        result['assets'].append(dict(a,role=role,subject=n['subject'],parts=n['parts'],controls=controls,preserve=preserve,
                                     ignore=['grid','unrelated background'],
                                     origin=n['origin'],qa_file=str(qpath),qa_sha256=sha(qpath)))
    for number,a in p['assignments'].items():
        ids=[a['character'],a['ui']]+([a['look']] if a.get('look') else [])
        frame=a.get('frame')
        result['clips'][number]=dict(character=a['character'],ui=a['ui'],references=ids,
                                    start_frame=dict(status='APPROVED IMAGE',asset=frame,reason='exact approved opening') if frame else
                                    dict(status='OMITTED',reason='clean anchors and opening state suffice'),
                                    extra_reason='separate approved wardrobe or exact first frame' if len(ids)+bool(frame)>2 else None)
    write_json(local_path(dest),result)
    return result
