"""Lesson 4 pipeline. Bank copy, one physical mechanism, actual-frame QC, HF plan, local ending."""
from copy import deepcopy
import json
import re
from pathlib import Path
import sys
from core import read_json,write_json,unattended
HERE=Path(__file__).resolve().parent
from lesson_models import digest,sha
from prompt_builder import load_presets,check_guardrails
from physical_catalog import (CATALOG,SYSTEMS,RICH,SHAPES,CORNER_SYSTEMS,TRIGGERS,MEANING,TEXT_GEOMETRY,PHYSICAL_CUES,CUES,KINDS,VIEWS,
                              VIDEO_MODELS,SETTINGS,LEGACY_OBJECTS,LEGACY_TRIGGERS,hero,hook_lines,line_plan)

CONTRACT=['start','actuator','contact','vector','response','end']
SECTIONS=['GOAL AND FORMAT','SCENE','HERO OBJECT','EXACT TEXT','PRE-ACTION MOMENT','ANIMATION GEOMETRY','COMPOSITION AND CAMERA','LIGHTING AND COLOR','MATERIAL REALISM','PRESERVE','DO NOT']
QC_CHECKS=['shape','material','exact_readable_hook','one_text_method','contact_geometry','tool_vector','protected_text','reachable_end','object_continuity','space_for_action','contact_visible','secondary_count','no_extra_text']
# Enumerated facts of the actual frame (BRIEF-46). grade() and the handoff read these, never the critic's prose: on
# 09.10.2026 four live frames of four were graded RED because free wording did not fit the bounded vector grammar.
# Every fact is compared with the authored mechanism. A live answer carries no prose contract at all: what the handoff
# needs to know about the frame is enumerated, so nothing a critic writes can steer or pollute a prompt.
GEOMETRY=dict(vector_direction=('down','up','left','right','in','out','unclear'),vector_tilt=('none','slight','strong'),
              actuator_kind=('blade','scraper','stamp','probe','platen','wedge','hook','other','none'),
              actuator_state=('clear_gap','touching','penetrating','absent'),contact_count=('one','several','none'),
              actuator_position=('above','below','left','right','inside','none'),working_edge=('toward_object','away','sideways','unclear'),contact_zone=('blank','lettering','hidden','off_object'),
              lettering_on_path=(True,False),object_intact=(True,False),support_plane=('horizontal','vertical'),
              reads_in_one_second=(True,False),no_extra_objects=(True,False))
VECTOR_WORDS=dict(down='downward',up='upward',left='to the left',right='to the right',**{'in':'inward','out':'outward'})
VIDEO_CHECKS=['hook_exact_all_frames','early_motion','one_vector','text_zone_untouched','end_state_reached','final_hold','single_shot','no_extra_objects']
CYRILLIC=re.compile('[Ѐ-ӿ]')
# Fields of a card that grade() recomputes or that count things; every other field is prose the compilers read.
COMPUTED={'complexity','grade','reasons','theoretical_reasons','blocking','proven','ad_first','visual_scores'}
STALE='card was locked before catalog 2 (BRIEF-46): lock it again; PROVEN evidence of the earlier object does not carry over'


def system_card(angle,hook,system):
    s=SYSTEMS[system];trigger,family,_=TRIGGERS[angle]
    method,zone=TEXT_GEOMETRY[system]
    obj=hero(system,angle);start='intact, undamaged '+obj
    return dict(system=system,angle=angle,hook=hook,object=obj,material=s['material'],catalog=CATALOG,
                motion_contract=dict(start=start,**{k:s[k] for k in CONTRACT[1:]}),
                pre_action=start,text_method=method,protected_zone=zone,metaphor=family,trigger=trigger,
                camera='locked',complexity=dict(heroes=1,actuators=1,contacts=1,materials=1,secondary=1,cameras=1))


def systems_for(angle,hook=''):
    trigger,family,ids=TRIGGERS[angle]
    preferred=('elastic_pull' if re.search(r'block|again|keep',hook,re.I) else
               'clay_slice' if re.search(r'remov|sell|sites|list',hook,re.I) else
               'soap_cut' if re.search(r'expos|breach|leak',hook,re.I) else ids[0])
    ordered=sorted(ids,key=lambda k:k!=preferred)
    result=[]
    for k in ordered:
        card=system_card(angle,hook,k);s=SYSTEMS[k]
        result.append(dict(id=k,object=card['object'],**{n:deepcopy(s[n]) for n in CONTRACT[1:]+['material']},
                           **{n:card[n] for n in ('trigger','metaphor','pre_action','text_method','protected_zone','motion_contract')},
                           pose=s['pose'],payoff=s['payoff'],sound=s['sound'],mark=s['mark'],mark_reason=s['mark_reason'],
                           **grade(card),reason=f'{trigger} → {MEANING[k]}; hook cue: {hook or family}'))
    return result


def hook_scores(angle,text):
    approved=any(h['text']==text for h in raw_bank(angle))
    relevant=bool(re.search(r'call|phone|number|data|email|scam|site|info|privacy|identity|expos|breach|leak|online',text,re.I))
    tension=bool(re.search(r'\?|!|but|still|stop|block|expos|scam|sell|sold|your|again|know|why|how',text,re.I))
    physical=bool(re.search(PHYSICAL_CUES[TRIGGERS[angle][1]],text,re.I))
    return dict(instant=5<=len(text.split())<=15,relevant=relevant,tension=tension,
                physical=physical,truthful=approved)


def raw_bank(angle):
    p=load_presets()
    return [h for h in p['hooks'] if h['angle']==angle and h.get('use',True) and h.get('status')!='draft' and 5<=len(h['text'].split())<=15]


def bank(angle):
    return [h for h in raw_bank(angle) if all(hook_scores(angle,h['text']).values())]


def start(angle=None):
    import dossier
    p=load_presets()
    if angle and angle not in p['angles']:raise ValueError('unknown product angle')
    hooks=[dict(h,visual_scores=hook_scores(angle,h['text'])) for h in bank(angle)] if angle else []
    hooks=sorted(hooks,key=lambda h:-sum(h['visual_scores'].values()))[:10]
    shortfall=(dict(requested_min=7,available=len(hooks),reason='Only '+str(len(hooks))+' approved bank hooks for this angle have 5–15 words; new copy needs human approval.')
               if angle and len(hooks)<7 else None)
    return dict(product_context=dossier.text(),angles=[dict(id=k,promise=v['promise'],pains=v['pains'],trigger=TRIGGERS[k][0],metaphor=TRIGGERS[k][1]) for k,v in p['angles'].items()],
                hooks=hooks,hook_shortfall=shortfall,systems=systems_for(angle,hooks[0]['text'] if hooks else '') if angle else [],
                new_hook_policy='draft/use:false; approve through hooks gate',
                # STEP 1-5 of the lesson are a dialogue; the factory answers them from the dossier, the hook bank and this catalog.
                dialogue='angles come from the dossier, hooks from the approved bank, systems from the authored catalog; the operator asks the person which to keep',
                defaults=dict(model='seedance_2_0',target_video_model=VIDEO_MODELS['seedance_2_0']['name'],duration=6,min_duration=3,ratio='9:16',voice=False,music=False,settings=SETTINGS))


def lock(angle,hook_id,system,model='seedance_2_0',duration=6):
    if system not in SYSTEMS or model not in VIDEO_MODELS:raise ValueError('unknown physical system/model')
    limits=VIDEO_MODELS[model]
    # Lesson 4: always state the duration, three seconds at least; a captured model schema narrows it further.
    if type(duration) is not int or duration<3:raise ValueError('duration is a whole number of seconds, 3 at least')
    if not limits['min_duration']<=duration<=limits['max_duration']:
        raise ValueError((f'{limits["name"]} accepts {limits["min_duration"]}..{limits["max_duration"]} seconds (captured schema)' if limits['schema']=='captured' else
                          f'the compiler writes {limits["min_duration"]}..{limits["max_duration"]} seconds for {limits["name"]}; its API schema is not captured'))
    hook=next((h for h in bank(angle) if h['id']==hook_id),None)
    if not hook:raise ValueError('choose an approved bank hook, 5..15 words')
    selected=next((s for s in systems_for(angle,hook['text']) if s['id']==system),None)
    if selected is None:raise ValueError('system does not express this angle; choose from start options')
    s=SYSTEMS[system]
    card=dict(system_card(angle,hook['text'],system),recipe='physical_hook',hook_id=hook_id,model=model,
              invariants=['object identity','exact headline',selected['text_method'],'object count','material cues'],
              selection_reason=selected['reason'],trigger=selected['trigger'],
              # STEP 5 concept card: every field the lesson names, from the authored catalog.
              text_lines=hook_lines(hook['text']),deforming_zone=s['deforming'],secondary_motion=s['secondary'],visual_payoff=s['payoff'],
              camera_logic='deliberately static: the single physical action is the only motion and the lettering stays pinned',
              sound_logic=s['sound'],target_video_model=limits['name'],duration=duration,mark=s['mark'],mark_reason=s['mark_reason'])
    card.update(grade(card))
    return card


def verify_card(card):
    """The compilers read prose from the card, so every prose field must be the catalog compiler's own."""
    if card.get('catalog')!=CATALOG:raise ValueError(STALE)
    expected=lock(card['angle'],card['hook_id'],card['system'],card['model'],card.get('duration',6))
    changed=sorted(k for k in expected if k not in COMPUTED and card.get(k)!=expected[k])
    if changed:raise ValueError('card differs from the catalog compiler: '+', '.join(changed))
    return expected


def canonical_vector(value):
    """Shared bounded grammar for physics and empirical equivalence. Unknown is review."""
    value=' '.join(str(value).lower().split()).rstrip('.')
    # A target is a bounded noun phrase, never another action or a negation.
    target=r'(?:(?:the|a|one) )?(?:(?:visible|central|blank|paper|horizontal|vertical|wooden|lower|upper|stable|supporting) ){0,3}(?:table|surface|card|corner|edge|center|centre|block|sheet|plane|contact|point|label|wax|right|margin)'
    match=re.fullmatch(r'(?:(?:vertically|straight) )?(down(?:wards?)?|up(?:wards?)?)( (?:towards?|into|through|against|away from) '+target+r')?',value)
    if match:
        return dict(axis='vertical',direction='down' if match[1].startswith('down') else 'up',
                    target=re.sub(r'\btowards\b','toward',match[2] or '').strip())
    match=re.fullmatch(r'(inwards?|outwards?)( (?:towards?|into|through|against|away from|from) '+target+r')?',value)
    if match:
        return dict(axis='depth',direction='in' if match[1].startswith('in') else 'out',
                    target=re.sub(r'\btowards\b','toward',match[2] or '').strip())
    match=re.fullmatch(r'(?:to|towards?) the (left|right)',value)
    if match:return dict(axis='horizontal',direction=match[1],target='')
    return value


def grade(card):
    c=card['complexity'];theory=['materials'] if c.get('materials')!=1 else [];red=[k for k in ('heroes','actuators','contacts','cameras') if c.get(k)!=1]
    for k in CONTRACT:
        if not isinstance(card.get('motion_contract',{}).get(k),str) or not card['motion_contract'][k].strip():red.append(k)
    if not card.get('protected_zone') or not card.get('text_method'):red.append('text-safe geometry')
    m=card.get('motion_contract',{});contact=m.get('contact','').lower();vector=m.get('vector','').lower()
    if re.search(r'\b(two|three|multiple|several|both|second|and|or|[2-9])\b',m.get('actuator',''),re.I):red.append('one actuator required')
    response=' '.join(m.get(k,'') for k in ('response','end')).lower()
    if re.search(r'hidden|conceal|behind|invisible|unseen|скрыт|невидим',contact):red.append('hidden contact')
    if (re.search(r'\b(two|three|both|multiple|several|another|second|and|or|[2-9])\b|\b(corners|edges|points|patches|contacts)\b',contact)
            or not re.search(r'\b(corner|edge|loop|patch|contact|point)\b',contact)):
        red.append('contact must describe one visible point')
    canonical=canonical_vector(vector)
    directions=[canonical['direction']] if isinstance(canonical,dict) else []
    if len(directions)!=1:red.append('one unambiguous force vector required')
    if re.search(r'self[- ]?assembl|another object|different object|teleport|disappear|pass through|самосбор|самостоятельно',response):red.append('topology or uncaused transformation')
    if not re.search(r'fold|stretch|yield|compress|shaving|crack|indent|crease|tension|slice|shear|crumbl|fracture',response):red.append('material response not explained by contact')
    # This is a bounded physical vocabulary, not a claim to parse arbitrary
    # physics prose. Unrecognized or contradictory contracts require review.
    system=card.get('system');template=SYSTEMS.get(system,{})
    norm=lambda value:' '.join(str(value).lower().split()).rstrip('.')
    if template:
        # Check mechanism invariants, not literal wording or the planned camera.
        actuator,response_cue=CUES[system]
        if actuator not in m.get('actuator','').lower():red.append('incompatible actuator')
        if not re.search(response_cue,m.get('response',''),re.I) or not re.search(response_cue+('|connected portions' if system=='ice_press' else ''),m.get('end',''),re.I):red.append('unreachable material end state')
        support=m.get('support_plane','horizontal')
        allowed=[['down']]
        if support=='vertical' and re.search(r'upright|vertical',m.get('start',''),re.I):allowed=[['left'],['right'],['in']]
        elif support!='horizontal':red.append('support plane not established by actual geometry')
        if system!='foam_compress' and directions not in allowed:red.append('incompatible force vector')
        if system=='foam_compress' and directions!=['in']:red.append('incompatible force vector')
        if not re.search(r'intact|undamaged',m.get('start',''),re.I):red.append('pre-action object is not intact')
    else:red.append('unknown physical system')
    if re.search(r'without|no (?:applied )?force|does not|stays rigid|opposite|against the|наоборот|без силы',m.get('response',''),re.I):
        red.append('response contradicts applied force')
    scores=hook_scores(card['angle'],card.get('hook',''))
    family=TRIGGERS[card['angle']][1]
    # A card locked before BRIEF-46 is graded against the catalog it was locked with, so its status and its PROVEN
    # evidence stay what they were; only the compilers refuse it (image_prompt).
    current=card.get('catalog')==CATALOG
    systems=TRIGGERS[card['angle']][2] if current else LEGACY_TRIGGERS.get(card['angle'],())
    expected=(hero(system,card['angle']) if current else LEGACY_OBJECTS.get(system)) if template else None
    ad_first=(all(scores.values()) and bool(card.get('protected_zone')) and system in systems
              and card.get('metaphor')==family and card.get('trigger')==TRIGGERS[card['angle']][0]
              and expected is not None and card.get('object')==expected and card.get('material')==template.get('material'))
    if re.search(r'headline|text|letter',contact) and not re.search(r'blank|unlettered|outside|below',contact):red.append('contact intersects protected text')
    if not ad_first:red.append('hook lacks bank truth/product/visual relevance')
    yellow=c.get('secondary',99)>3
    result='RED' if red or theory else 'YELLOW' if yellow else 'GREEN';proven=False
    evidence=card.get('empirical')
    if evidence:
        basis=deepcopy(card)
        if card.get('empirical_motion_contract'):
            basis['motion_contract']=card['empirical_motion_contract']
            if mechanism_invariants(basis)!=mechanism_invariants(card):raise ValueError('PROVEN mechanism invariants changed')
        expected=digest({k:basis[k] for k in ('motion_contract','complexity','object','material','text_method')})
        video_ok=evidence.get('video') and sha(evidence['video'])==evidence.get('sha256')
        user_ok=evidence.get('kind')=='user_report' and evidence.get('reported_by')=='max' and bool(evidence.get('statement'))
        if evidence.get('contract_sha256')!=expected or not evidence.get('note') or not (video_ok or user_ok):raise ValueError('PROVEN evidence must match the unchanged mechanism and actual video or user report')
        if evidence.get('invariants_sha256')!=digest(dict(invariants=card.get('invariants',[]),protected_zone=card.get('protected_zone'),camera=card.get('camera'))):raise ValueError('PROVEN invariants changed')
        proven=not red
        if proven:result='GREEN'
    return dict(grade=result,reasons=red+theory+(['secondary elements >3'] if yellow else []),theoretical_reasons=theory,blocking=red,proven=proven,ad_first=ad_first,visual_scores=scores)


def image_prompt(card):
    """STEP 6: one universal, model-neutral image prompt; eleven sections of authored catalog prose in full sentences."""
    if card.get('catalog')!=CATALOG:raise ValueError(STALE)
    p=load_presets();hook=next((h for h in bank(card['angle']) if h['id']==card['hook_id']),None)
    if not hook or hook['text']!=card['hook']:raise ValueError('physical hook is not bank-bound')
    check_guardrails({'hook':card['hook']},card['hook'],p['guardrails'],p['angles'][card['angle']]['proof_points'],False)
    g=grade(card)
    if g['grade']=='RED' or g['grade']=='YELLOW' and not (card.get('risk_evidence') or g['proven']):raise ValueError('simplify to GREEN or explicitly accept YELLOW risk; RED blocked')
    system=card['system'];s=SYSTEMS[system];contract=system_card(card['angle'],card['hook'],system)
    m=contract['motion_contract'];obj=contract['object'];method,zone=TEXT_GEOMETRY[system]
    shaped='{shape}' in s['object'];shape=SHAPES[card['angle']]
    values=[
        'Create a photorealistic, high-end advertising key visual, vertical 9:16. One-second reading: this is the tense frame one instant before a single physical action, and the headline on the object reads at a glance on a phone.',
        s['scene'],
        obj[0].upper()+obj[1:]+(': '+shape[1] if shaped else '')+'. '+s['build'],
        'The object carries exactly this headline and nothing else: '+json.dumps(card['hook'],ensure_ascii=False)+'. It is set as '+line_plan(card['hook'])+', in a heavy rounded sans serif, with capitalization and punctuation exactly as written, sized so that its widest line spans about three quarters of the width of the lettered face. One lettering method only: '+method+'. The lettering is crisp and high in contrast, and it stays inside the protected zone: '+zone+(', '+shape[2] if shaped else '')+'. Every other surface is blank.',
        'This is the pre-action instant. The object is intact and undamaged. '+s['pose']+' Nothing has touched the object yet: no nick, no dent, no crumb, no crack.',
        'The single actuator is '+m['actuator']+'. Action vector: '+m['vector']+'; single contact: '+m['contact']+'. '+s['path']+' The actuator covers none of the lettering.',
        VIEWS.get(system,VIEWS['flat']),
        s['light'],
        s['body']+' '+s['tool']+' Keep true contact shadows and plausible thickness.',
        'One object with its silhouette and proportions; the exact headline and its line breaks; the single lettering method; the material and palette described above; one actuator; the clear gap before contact. Preserve topology continuity and the protected text zone.',
        'No other text anywhere in the image. No hands, fingers, logos, screens, icons or watermarks. No second tool and no second object. No damage, cuts or crumbs yet. No lettering under or behind the actuator.'
    ]
    return '\n\n'.join(k+'\n'+v for k,v in zip(SECTIONS,values))


def keyframe(card,out,state):
    import explore
    from lessons_static import save_items
    verify_card(card)
    it=deepcopy(explore.plan(4,angle=card['angle'],no_refs=True,out=out,state=state)['items'][0])
    it.update(prompt=image_prompt(card),hook=card['hook'],hook_id=card['hook_id'],copy={'hook':card['hook']},ratio='9:16',model='chatgpt_imagegen',est_credits=0,refs=[],kind='physical_keyframe')
    it['effective_snapshot'].update(physical_hook=deepcopy(card),copy=deepcopy(it['copy']),hook=card['hook'],hook_id=card['hook_id'],ratio='9:16',refs=[])
    # STEP 6: recommended settings travel beside the prompt, never inside it.
    return dict(save_items([it],out,state,'physical_keyframe',recipe='physical_hook'),recommended_settings=SETTINGS)


def paid_keyframe_prompt(item):
    """Only the unchanged catalog compiler grants trust to a paid image prompt."""
    card=item.get('keyframe_card')
    if card is None:return False
    try:expected=verify_card(card)
    except ValueError as exc:raise ValueError('paid physical keyframe differs from catalog compiler: '+str(exc))
    prompt=image_prompt(expected)
    if (item['model'] not in ('nano_banana_2','nano_banana_pro','gpt_image_2') or
            image_prompt(card)!=prompt or item['prompt']!=prompt or
            item.get('copy')!={'hook':expected['hook']} or item.get('media') or
            item.get('params',{}).get('aspect_ratio')!='9:16' or item.get('ratio')!='9:16'):
        raise ValueError('paid physical keyframe differs from catalog compiler')
    return True


def keyframe_flags(item):
    try:
        s=item['effective_snapshot'];card=s['physical_hook'];verify_card(card)
        if item['prompt']!=image_prompt(card) or item['copy']!={'hook':card['hook']} or s['copy']!=item['copy'] or item['model']!='chatgpt_imagegen' or item['est_credits']!=0 or item['refs']:return ['physical_keyframe_contract']
    except (ValueError,KeyError):return ['physical_keyframe_contract']
    return []


def mechanism_invariants(card):
    """Bounded equivalence grammar, not a bag-of-words guess about arbitrary prose.

    Unknown wording stays exact. Negation, diagonals, contact locations and force
    targets are never discarded. Evidence remains tied to its original bytes.
    """
    norm=lambda value:' '.join(str(value).lower().split()).rstrip('.')
    motion={k:norm(v) for k,v in card['motion_contract'].items() if k not in ('camera','protected_zone')}
    motion.setdefault('support_plane','horizontal')
    motion['vector']=canonical_vector(motion.get('vector',''))
    contact=re.fullmatch(r'(?:one|a single|single) (lower|upper) (blank|unlettered) (corner|edge|patch)',motion.get('contact',''))
    if contact:motion['contact']=dict(count=1,location=contact[1],surface='blank',geometry=contact[3])
    return dict(motion=motion,**{k:card.get(k) for k in ('complexity','object','material','text_method','invariants','protected_zone','camera')})


def observed_card(card,contract):
    observed=deepcopy(card)
    # Camera and protected_zone are invariants, not extra mechanism fields.
    motion={k:v for k,v in contract.items() if k not in ('camera','protected_zone') or k in card['motion_contract']}
    if motion.get('support_plane')=='horizontal' and 'support_plane' not in card['motion_contract']:
        motion.pop('support_plane')  # Explicit default is the same geometry.
    observed['motion_contract']=motion
    observed.update({k:contract.get(k,card[k]) for k in ('camera','protected_zone')})
    if mechanism_invariants(observed)!=mechanism_invariants(card):
        observed.pop('empirical',None)
        observed.pop('empirical_motion_contract',None)
    elif observed.get('empirical') and motion!=card['motion_contract']:
        observed['empirical_motion_contract']=deepcopy(card.get('empirical_motion_contract',card['motion_contract']))
    return observed


def english(value,where):
    """Prompts are English (LANGUAGE RULES); a critic answer in another script cannot feed a prompt."""
    stack=[value]
    while stack:
        v=stack.pop()
        if isinstance(v,dict):stack.extend(v.values())
        elif isinstance(v,list):stack.extend(v)
        elif isinstance(v,str) and CYRILLIC.search(v):raise ValueError(where+' must answer in English')


def planned_direction(card):
    return canonical_vector(SYSTEMS[card['system']]['vector'])['direction']


def frame_defects(card,geometry):
    """STEP 7 on enumerated facts: every disagreement between the actual frame and the authored mechanism, in English."""
    s=SYSTEMS[card['system']];kind=CUES[card['system']][0];planned=planned_direction(card);out=[]
    if geometry['vector_direction']!=planned:out.append('the actuator can only travel '+geometry['vector_direction']+'; the mechanism needs '+planned)
    if geometry['vector_tilt']=='strong':out.append('the actuator leans strongly off the action vector')
    if geometry['actuator_kind']!=kind:out.append('the visible actuator is not the planned '+kind)
    if geometry['actuator_state']=='penetrating':out.append('the actuator already penetrates the object')
    if geometry['actuator_state']=='absent':out.append('no actuator is visible in the frame')
    if geometry['actuator_position']!=s['position']:out.append('the actuator is '+geometry['actuator_position']+' the zone it acts on; the mechanism needs it '+s['position'])
    if geometry['working_edge']!='toward_object':out.append('the working edge or tip of the actuator points '+geometry['working_edge']+', not toward the object')
    if geometry['lettering_on_path']:out.append('lettering lies on the path of the cut, press or pull')
    if geometry['contact_count']!='one':out.append('the frame offers '+geometry['contact_count']+' contact points; exactly one is needed')
    if geometry['contact_zone']!='blank':
        out.append('the contact is '+dict(lettering='on the lettering',hidden='hidden',off_object='off the object')[geometry['contact_zone']]+'; it must sit on the visible blank zone')
    if not geometry['object_intact']:out.append('the object is already damaged before the action')
    if geometry['support_plane']!=s['support']:out.append('the object rests on a '+geometry['support_plane']+' support; the mechanism needs a '+s['support']+' one')
    if not geometry['reads_in_one_second']:out.append('the object, the headline and the coming action do not read in one second')
    if not geometry['no_extra_objects']:out.append('extra hands, tools or objects are in the frame')
    return out


def contradictions(card,answer):
    """An answer whose checks and enumerated facts disagree is not evidence of anything: ask again."""
    g=answer['geometry'];c=answer['checks'];planned=planned_direction(card);found=[]
    if c['tool_vector'] and (g['vector_direction']!=planned or g['vector_tilt']=='strong' or g['actuator_position']!=SYSTEMS[card['system']]['position']):found.append('tool_vector is true, the enumerated vector or tool position disagrees')
    if c['protected_text'] and g['lettering_on_path']:found.append('protected_text is true, lettering is enumerated on the path of the action')
    if c['contact_visible'] and g['contact_zone']=='hidden':found.append('contact_visible is true, the enumerated contact is hidden')
    if c['protected_text'] and g['contact_zone']=='lettering':found.append('protected_text is true, the enumerated contact is on the lettering')
    if c['contact_geometry'] and (g['contact_count']!='one' or g['actuator_state'] in ('penetrating','absent') or g['actuator_kind'] in ('other','none') or g['working_edge']!='toward_object'):
        found.append('contact_geometry is true, the enumerated contact disagrees')
    if c['object_continuity'] and not g['object_intact']:found.append('object_continuity is true, the object is enumerated as damaged')
    clean=all(c.values()) and not frame_defects(card,g)
    if answer['grade']=='RED' and clean and not answer['blocking']:found.append('grade RED with no blocking defect')
    if answer['grade']=='GREEN' and answer['blocking']:found.append('grade GREEN with blocking defects')
    return found


def enumerated_contract(card,geometry):
    """Actual-frame contract for grade(): the authored mechanism with the observed direction and state."""
    m=deepcopy(card['motion_contract'])
    if geometry['vector_direction']!=planned_direction(card):m['vector']=VECTOR_WORDS.get(geometry['vector_direction'],'unclear direction')
    if not geometry['object_intact']:m['start']='already damaged '+card['object']
    return m


# Selective lock (STEP 8): authored anchors only - what the checks confirmed and what never moves. No critic prose
# enters a prompt, so an observation can neither add text nor freeze the tool or the part that deforms.
LOCK=['the exact headline and its line breaks','the silhouette and colour of the lettered part of the object','the support surface and the background','the direction and colour of the light']
STATE_WORDS=dict(clear_gap='waits with a clear gap',touching='already rests lightly')
POSITION_WORDS=dict(above='above',below='below',left='at the left of',right='at the right of',inside='inside')


def first_frame(card,geometry):
    """Where the tool actually is, said with catalog nouns and enumerated facts only."""
    return 'In the first frame the '+CUES[card['system']][0]+' '+STATE_WORDS[geometry['actuator_state']]+' '+POSITION_WORDS[geometry['actuator_position']]+' '+SYSTEMS[card['system']]['deforming']+'.'


def read_hook(path,hook,reader=None):
    """Windows OCR of the actual pixels against the bank hook; `reader` replaces the engine in tests.

    Stricter than the static line's fuzzy comparison: the words OCR reads must be the words of the hook, in order,
    with the same capitals and nothing besides (a swapped word, a stray letter of any script or an extra line fails).
    Line breaks, spacing and punctuation marks are not compared - OCR is not reliable on them; straight and
    typographic apostrophes are one character. No engine is no evidence, never a pass.
    """
    import textcheck
    lines=(reader or textcheck.ocr)(path)
    if lines is None:return dict(status='unavailable',ocr_lines=None,issues=[])
    lines=[line.strip() for line in lines if line.strip()]
    words=lambda text:re.findall(r"[^\W_]+(?:'[^\W_]+)*",re.sub('[\u2018\u2019\u02bc`]',"'",text))
    read=[w for line in lines for w in words(line)];wanted=words(hook)
    issues=[] if read==wanted else [dict(type='words_differ',expected=wanted,read=read)]
    return dict(status='fail' if issues else 'pass',ocr_lines=lines,issues=issues)


def qc(card,image,state,runner=None,reader=None):
    """STEP 7: the actual image is the source of truth. A real critic must return the enumerated geometry."""
    from cp_runtime import codex_json,config
    from imagecheck import verify_image
    image=Path(image)
    if not verify_image(image)['ok']:raise ValueError('actual decoded image required')
    before=sha(image);image_prompt(card)
    prompt=('Inspect the ACTUAL image; actual geometry overrides the planned motion contract. Answer in English only. '
            'Exact hook, character for character and with no punctuation after it: '+json.dumps(card['hook'],ensure_ascii=False)+'. '
            'Return JSON {checks:{each listed check:boolean}, geometry:{'+', '.join(k+':'+('boolean' if v[0] is True else '|'.join(v)) for k,v in GEOMETRY.items())+'}, '
            'keep:[2..4 observable anchors], risk:[0..2], '
            'blocking:[], cosmetic:[], grade:GREEN|YELLOW|RED}. '
            'geometry states facts of this frame. vector_direction: the dominant direction in which the visible actuator can travel to act on the object, in scene terms - down means toward the surface the object rests on, in means horizontally into a side of the object. '
            'vector_tilt: how far the actuator leans off that direction. actuator_kind: what the visible tool is - '+'; '.join(k+' = '+v for k,v in KINDS.items())+'; other = any other tool. actuator_state: clear_gap when a gap separates tool and object. '
            'actuator_position: where the tool is relative to the part of the object it will act on. working_edge: where the cutting edge, pressing face or tip of the tool points. contact_count: how many places the tool will first meet the object. contact_zone: where that place is - blank means a visible unlettered part of the object. lettering_on_path: any lettering lies where the tool will travel or where the object will cut, fold, crack or stretch. '
            'object_intact is false only for a cut, crack, dent or missing piece caused by an action; natural material texture is not damage. support_plane: the plane the object rests or hangs on. '
            'reads_in_one_second: the object, the headline and the coming action are all understood at a glance. no_extra_objects: no hand, finger, second tool or second object. '
            'checks.contact_visible: the spot where the edge or tip of the tool will first meet the object can be pointed at in the frame; the tool body covering what lies behind it does not hide that spot. '
            'checks.tool_vector: the tool is already aligned with its single direction of travel. checks.protected_text: no lettering lies where the object will deform. '
            'State every fact about the frame through geometry and checks; write no description of the motion. keep, risk, blocking and cosmetic are short notes for a human reader. '
            'blocking is only: a wrong or unreadable hook, extra text, impossible contact geometry, unclear object continuity, no space for the action, an end state that cannot follow from this frame, lettering on the main path of deformation. Everything else is cosmetic. '
            'Only blocking defects stop the handoff. '+json.dumps(dict(checks=QC_CHECKS,plan=card),ensure_ascii=False))
    def ask(note=''):
        answer=(runner or codex_json)(prompt+note,[image],state,model=config()['critic_model'])
        lists={'checks','keep','risk','blocking','cosmetic','grade'}
        # Either the earlier form (a prose contract, injected runners only) or the enumerated form - never both:
        # a prose contract beside the enums would be a second, unchecked account of the same frame.
        if not isinstance(answer,dict) or set(answer) not in (lists|{'contract'},lists|{'geometry'}):raise ValueError('QC schema mismatch')
        geometry=answer.get('geometry')
        if runner is None and geometry is None:raise ValueError('QC schema mismatch: enumerated geometry required')
        if geometry is not None and (not isinstance(geometry,dict) or set(geometry)!=set(GEOMETRY) or any(type(geometry[k]) is not type(GEOMETRY[k][0]) or geometry[k] not in GEOMETRY[k] for k in GEOMETRY)):
            raise ValueError('QC geometry must use the listed values')
        if set(answer['checks'])!=set(QC_CHECKS) or any(type(v) is not bool for v in answer['checks'].values()):raise ValueError('QC must explicitly inspect each geometry/text check')
        if geometry is None and (not set(CONTRACT)<=set(answer['contract']) or set(answer['contract'])-set(CONTRACT+['camera','protected_zone','support_plane']) or any(not isinstance(v,str) or not v for v in answer['contract'].values())):raise ValueError('actual motion contract missing')
        if not 2<=len(answer['keep'])<=4 or len(answer['risk'])>2 or answer['grade'] not in ('GREEN','YELLOW','RED'):raise ValueError('QC anchors/grade/risk invalid')
        if any(not isinstance(answer[k],list) or any(not isinstance(x,str) for x in answer[k]) for k in ('keep','risk','blocking','cosmetic')):raise ValueError('QC lists invalid')
        if sha(image)!=before:raise ValueError('image changed during QC')
        if geometry is not None:english(answer,'QC')
        return deepcopy(answer)
    answer=ask();geometry=answer.get('geometry')
    if geometry is not None:
        verify_card(card)
        disagree=contradictions(card,answer)
        if disagree and runner is None:
            # One honest second look: a live critic sometimes writes prose against its own enums. Never a third.
            answer=ask(' Your previous answer contradicted itself: '+'; '.join(disagree)+'. Look at the image again and make prose, checks and geometry agree.')
            geometry=answer['geometry'];disagree=contradictions(card,answer)
        if disagree:raise ValueError('QC answer contradicts itself ('+'; '.join(disagree)+'); repeat QC')
    if geometry is None:
        # Earlier answers (injected runners of waves 39/40b): the prose contract is graded, a YELLOW frame waits for a recorded risk.
        observed=observed_card(card,answer['contract'])
        causal=grade(observed)
        if causal['grade']=='RED':
            answer['grade']='RED'
            answer['blocking']=list(dict.fromkeys(answer['blocking']+causal['reasons']))
        risk_review=answer['grade']=='YELLOW' and not card.get('risk_evidence')
        blocked=bool(answer['blocking'] or answer['grade']=='RED' or not all(answer['checks'].values()) or risk_review)
        result=dict(answer,status='FIX FIRST' if blocked else 'PASS',image_sha256=before,card_sha256=digest(card),advisory=True,
                    correction=('Preserve '+', '.join(answer['keep'])+'. Fix only '+ '; '.join(answer['blocking'])+'.') if answer['blocking'] else None)
    else:
        failed=['failed check: '+k.replace('_',' ') for k,v in answer['checks'].items() if not v]
        causal=grade(observed_card(card,enumerated_contract(card,geometry)))
        # Independent of the vision critic: OCR must read the bank hook word for word (the gate of the static line).
        read=read_hook(image,card['hook'],reader) if (runner is None or reader is not None) else None
        if read and read['status']=='unavailable':raise ValueError('OCR engine unavailable: the hook is not confirmed on pixels; run QC where Windows OCR works')
        unread=['OCR does not read the exact hook; it reads: '+' / '.join(read['ocr_lines'])] if read and read['status']=='fail' else []
        if read and read['status']=='pass' and len(read['ocr_lines'])!=len(card['text_lines']):
            answer['cosmetic']=answer['cosmetic']+['the headline wraps as '+str(len(read['ocr_lines']))+' lines; the plan states '+str(len(card['text_lines']))]
        # Every one of the thirteen checks and every enumerated fact is a stop; cosmetic is what the critic names beyond them.
        answer['blocking']=list(dict.fromkeys(answer['blocking']+failed+frame_defects(card,geometry)+unread+(causal['reasons'] if causal['grade']=='RED' else [])))
        answer['ocr']=read
        if answer['blocking']:answer['grade']='RED'
        risk_review=False;blocked=bool(answer['blocking'])
        # A YELLOW frame with no blocking defect goes on: STEP 7 stops only blocking defects; its risks travel as WATCH FOR.
        fixes=answer['blocking'] or answer['cosmetic']
        result=dict(answer,status='FIX FIRST' if blocked else 'PASS',image_sha256=before,card_sha256=digest(card),advisory=True,
                    correction=correction(answer['keep'],fixes) if fixes else None)
        result['report_ru']=('QC: '+result['status']+' · I2V-грейд: '+answer['grade']+' · сохранить: '+'; '.join(answer['keep'])
                             +' · риски: '+('; '.join(answer['risk']) or 'нет')+(' · блокирует: '+'; '.join(answer['blocking']) if answer['blocking'] else '')
                             +(' · косметика: '+'; '.join(answer['cosmetic']) if answer['cosmetic'] else ''))
    result['qc_sha256']=digest(result)
    if not blocked:
        from video_prompts import build
        from lesson_models import visible_strings
        request=video_spec(card,result,image)
        compiled=build(request['model'],request['prompt_spec'],request['media'])
        if geometry is not None and visible_strings(compiled['prompt'])!=[card['hook']]:raise ValueError('QC prose would put extra visible text into the video prompt; repeat QC')
        result['video_handoff']=dict(model=request['model'],prompt=compiled['prompt'],preflight=compiled['preflight'],
                                     duration=request['prompt_spec']['duration'],ratio='9:16',automatic_spend=False)
        if geometry is not None:
            limits=VIDEO_MODELS[card['model']];captured=limits['schema']=='captured'
            # VIDEO STAGE OUTPUT FORMAT: the header fields and one line of the main risk, in Russian.
            result['video_handoff'].update(
                header=dict(MODEL=limits['name'],MODE='image-to-video',DURATION=str(request['prompt_spec']['duration'])+' seconds',ASPECT='9:16',
                            AUDIO='native synchronized sound' if limits['params'].get('generate_audio') else 'not confirmed: the model schema is not captured',VOICEOVER='OFF'),
                watch_for=SYSTEMS[card['system']]['watch'],risks=list(answer['risk']),
                api_schema='captured: the keyframe is bound as '+limits['start_frame'] if captured else
                           'not captured: bind the keyframe as the first frame by hand and confirm duration and sound in the interface before sending',
                ready_to_send=captured)
        result['qc_sha256']=digest({k:v for k,v in result.items() if k!='qc_sha256'})
    elif risk_review:
        result['correction']='Simplify the observed YELLOW frame, or record explicit risk acceptance and repeat QC.'
        result['qc_sha256']=digest({k:v for k,v in result.items() if k!='qc_sha256'})
    return result


def correction(keep,fixes):
    """STEP 7: one short surgical prompt for the same image model - change the defect, keep the rest."""
    return ('Edit this same image. Change only this: '+'; '.join(fixes)+'. Keep everything else exactly as it is: '+', '.join(keep)
            +'. Keep the exact lettering and its single lettering method; no new text.')


def video_spec(card,qc,image,request_review=None):
    image_prompt(card)
    if qc.get('qc_sha256')!=digest({k:v for k,v in qc.items() if k!='qc_sha256'}) or qc['status']!='PASS' or qc['blocking'] or qc['grade']=='RED' or not all(qc['checks'].values()):raise ValueError('actual-frame QC PASS required')
    if qc['card_sha256']!=digest(card) or sha(image)!=qc['image_sha256']:raise ValueError('QC/card/frame changed')
    geometry=qc.get('geometry')
    if geometry is None and qc['grade']=='YELLOW' and not card.get('risk_evidence'):raise ValueError('YELLOW frame needs explicit risk acceptance')
    if geometry is None:
        m=qc['contract'];observed=observed_card(card,m)
        if grade(observed)['grade']=='RED':raise ValueError('observed motion contract violates causality')
        action=m['actuator']+' at '+m['contact']+' moves '+m['vector']+'; '+m['response']
        return dict(model=card['model'],recipe='physical_hook',prompt_spec=dict(mode='i2v',duration=card.get('duration',6),ratio='9:16',action=action,camera=observed['camera'],
                    subject=card['object'],scene='the actual QC inspected tabletop',style='photorealistic material realism',framing='entire object and '+m['contact']+'; preserve '+observed['protected_zone'],lighting='preserve actual keyframe light and color',
                    beats=['micro-tension begins by 0.3 seconds; '+m['start'],'contact accelerates; '+m['response'],m['end']],
                    invariants=qc['keep']+[v for v in card['invariants'] if v not in qc['keep']][:max(0,3-len(qc['keep']))],
                    references=[dict(id='Image1',role='layout')],sound='synchronized contact and material sounds; no voice, no music',
                    constraints=['no text morphing','no duplicate tools','no topology breaks','no background changes']),
                    media={'image_references':[str(Path(image).resolve())]},params={},physical_qc=deepcopy(qc),physical_card=deepcopy(card),request_review=request_review)
    # STEP 8: an I2V prompt, not a second image prompt. The mechanism is the authored catalog, already confirmed against
    # the enumerated facts of this frame; where the tool actually is comes from those facts. The factory does not adapt the
    # mechanism to a frame that deviates - it rejects the frame. The keyframe is bound as the first frame where the model
    # schema is captured.
    verify_card(card)
    if contradictions(card,qc) or frame_defects(card,geometry) or grade(observed_card(card,enumerated_contract(card,geometry)))['grade']=='RED':
        raise ValueError('observed motion contract violates causality')
    s=SYSTEMS[card['system']];limits=VIDEO_MODELS[card['model']]
    spec=dict(script='physical_v2',mode='i2v',duration=card['duration'],ratio='9:16',camera=card['camera'],hook=card['hook'],
              action=s['action'],beats=list(s['beats']),rest=s['rest'],force=s['force'],physics=s['physics'],deforming=s['deforming'],protected=card['protected_zone'],
              first_frame=first_frame(card,geometry),
              subject=card['object'],scene='the inspected first frame',style='photorealistic material realism, close tactile detail',
              framing='the inspected first frame, unchanged',lighting='the inspected first frame, unchanged',
              invariants=list(LOCK),references=[dict(id='Image1',role='layout')],sound=s['sound']+'; no voice, no music',
              constraints=['Do not morph, redraw or blur the lettering.','Do not bring in hands, a second tool or a second object.',
                           'Do not crack, bend or move the lettered part of the object.','Do not cut away, change the background or change the framing.'])
    return dict(model=card['model'],recipe='physical_hook',prompt_spec=spec,media={limits['start_frame']:[str(Path(image).resolve())]},params=dict(limits['params']),
                copy={'hook':card['hook']},physical_qc=deepcopy(qc),physical_card=deepcopy(card),request_review=request_review)


def revise(card,defects,keep):
    """STEP 9: one targeted revision for the same model - name the causes, keep what worked, change nothing else."""
    if not 1<=len(defects)<=3 or not keep:raise ValueError('one to three causes and successful elements required')
    return dict(model=card['model'],prompt='Preserve '+', '.join(keep)+'. Keep the same shot, mechanism, exact hook and duration. Fix only '+ '; '.join(defects)+'. Do not invent a new concept.',status='revision_draft')


def frame_times(video):
    """Presentation time of every video frame, read by ffprobe; None when it cannot be read."""
    import subprocess
    from creative_control.tixu_zoom import tool
    try:
        out=subprocess.run([tool('ffprobe'),'-v','error','-select_streams','v:0','-show_entries','frame=pts_time','-of','csv=p=0',str(video)],
                           capture_output=True,text=True,timeout=120)
        times=[float(x.split(',')[0]) for x in out.stdout.split() if x.strip()]
        return sorted(times) if out.returncode==0 and times else None
    except (OSError,ValueError,subprocess.SubprocessError):return None


def extract_video_frames(video,dest,times=frame_times):
    from creative_control.tixu_zoom import run,tool,probe
    info=probe(video);duration=float(info['format']['duration'])
    if not 0<duration<=60:raise ValueError('QC accepts a completed clip of at most 60 seconds')
    # A container can outlast its picture (Seedance 2.0: 6.08 s container, 6.0 s of video): sample the video stream.
    pictures=[s for s in info.get('streams',[]) if s.get('codec_type')=='video']
    streams=[float(s['duration']) for s in pictures if s.get('duration')]
    if streams:duration=min(duration,*streams)
    # A seek lands on the first frame at or after the asked second. Its real presentation time is read from the file,
    # so two samples that land on one frame are one observation; a time that cannot be read is recorded as unknown.
    known=times(video)
    def landed(second):
        if not known:return None
        return next((round(t,3) for t in known if t>=second-1e-6),None)
    frames=[];taken=[]
    # The last two samples sit inside the final half second, where a compiled clip of any length holds its end state
    # (a 15 s clip starts its 0.6 s hold at 14.4 s; 90 percent of it would still be moving).
    for i,second in enumerate((0,duration*.05,duration*.25,duration*.5,duration*.75,max(duration*.9,duration-.5),max(duration*.99,duration-.1))):
        frame=Path(dest)/f'frame-{i}.png'
        run([tool('ffmpeg'),'-v','error','-y','-ss',str(second),'-i',str(video),'-frames:v','1',str(frame)])
        # The container duration can outlast the last decodable frame (Seedance 2.0: 6.08 s container, stream ends earlier):
        # ffmpeg then exits 0 without writing the file. A missing late frame is not evidence; the caller still needs four decoded ones.
        if frame.is_file():frames.append(frame);taken.append(dict(file=frame.name,asked=round(second,3),second=landed(second)))
    # Timecodes of the decoded frames, for the critic and for the hold check; `timing` says whether they were measured.
    write_json(Path(dest)/'frames.json',dict(duration=round(duration,3),timing='presentation times read by ffprobe' if known else 'unknown',frames=taken))
    return frames


def video_qc(card,video,state,runner=None,extractor=None,reader=None):
    """Inspect decoded frames of the finished clip, then offer a bounded revision."""
    from cp_runtime import codex_json,config
    from imagecheck import verify_image
    video=Path(video);before=sha(video)
    folder=Path(state)/'lessons/video-qc'/before[:16];folder.mkdir(parents=True,exist_ok=True)
    frames=(extractor or extract_video_frames)(video,folder)
    if len(frames)<4 or any(not verify_image(Path(f))['ok'] for f in frames):raise ValueError('at least four decoded video frames required')
    # The built-in extractor records when each decoded frame was taken; the hold is confirmed only by two frames inside
    # the last 0.6 s of the picture. An injected extractor (tests) brings no timecodes and no such claim.
    timing=read_json(folder/'frames.json') if extractor is None and (folder/'frames.json').is_file() else None
    # The critic takes six attachments. With all seven samples decoded, the quarter-way frame stays out: the start, the
    # early-motion frame, the middle, the three-quarter frame and both hold frames carry every check.
    if len(frames)>6:
        spare=Path(frames[2]).name;frames=[f for f in frames if Path(f).name!=spare]
        if timing:timing=dict(timing,frames=[f for f in timing['frames'] if f['file']!=spare])
    evidence=[dict(path=str(f),sha256=sha(f)) for f in frames]
    seconds=[f['second'] for f in timing['frames']] if timing else None
    measured=bool(timing) and all(s is not None for s in seconds)
    # Two different measured moments, not two reads of one frame; a time that was not measured proves no hold.
    held=None if timing is None else measured and len({s for s in seconds if s>=timing['duration']-.6})>=2
    when=('taken at '+', '.join(f'{s:g}' for s in seconds)+' seconds of a '+f'{timing["duration"]:g}'+' second clip') if measured else 'in chronological order'
    prompt=('Inspect these frames of the ACTUAL finished video ('+when+'): visible contact, one force vector, continuity, exact readable hook, end state and final hold. Answer in English only. '
            'Return JSON {checks:{'+', '.join(k+':boolean' for k in VIDEO_CHECKS)+'}, blocking:[causes, max 3],cosmetic:[],keep:[successful anchors],grade:GREEN|YELLOW|RED}. '
            'hook_exact_all_frames: the exact hook is readable and correctly spelled in every frame. early_motion: something already differs between the first two frames. one_vector: the tool moves along one direction only. '
            'text_zone_untouched: no crack, cut, bend or occlusion ever crosses the lettering. end_state_reached: the last frames show the end state of the contract. final_hold: the last two frames show the same settled end state. '
            'single_shot: no cut, no change of framing or background. no_extra_objects: no hand, second tool or duplicate object ever appears. A false check is a blocking cause. '
            'Contract: '+json.dumps(card,ensure_ascii=False))
    result=(runner or codex_json)(prompt,frames,state,model=config()['critic_model'])
    base={'blocking','cosmetic','keep','grade'}
    if not isinstance(result,dict) or not base<=set(result)<=base|{'checks'}:raise ValueError('invalid video QC schema')
    checks=result.get('checks')
    if runner is None and checks is None:raise ValueError('invalid video QC schema: enumerated checks required')
    if checks is not None and (not isinstance(checks,dict) or set(checks)!=set(VIDEO_CHECKS) or any(type(v) is not bool for v in checks.values())):raise ValueError('invalid video QC checks')
    if any(not isinstance(result[k],list) or any(not isinstance(v,str) or not v.strip() for v in result[k]) for k in ('blocking','cosmetic','keep')):raise ValueError('invalid video QC lists')
    if not result['keep'] or len(result['blocking'])>3 or result['grade'] not in ('GREEN','YELLOW','RED'):raise ValueError('invalid video QC findings')
    if result['grade']=='RED' and not result['blocking']:raise ValueError('RED requires an observable cause')
    if checks is not None:
        english(result,'video QC');result=deepcopy(result)
        # A negative check stops the clip whatever the critic wrote in its lists or its grade.
        failed=['failed check: '+k.replace('_',' ') for k in VIDEO_CHECKS if not checks[k]]
        if held is False:failed.append('final hold not confirmed: fewer than two different measured moments inside the last 0.6 seconds')
        result['timecodes']=timing
        # Independent of the vision critic: OCR reads the hook on the first and on the last decoded frame.
        read=None
        if runner is None or reader is not None:
            read=dict(first=read_hook(frames[0],card['hook'],reader),last=read_hook(frames[-1],card['hook'],reader))
            if any(r['status']=='unavailable' for r in read.values()):raise ValueError('OCR engine unavailable: the hook is not confirmed on pixels; run video QC where Windows OCR works')
            failed+=['OCR does not read the exact hook in the '+name+' frame; it reads: '+' / '.join(r['ocr_lines']) for name,r in read.items() if r['status']=='fail']
        result['ocr']=read
        result['blocking']=list(dict.fromkeys(result['blocking']+failed))
        if result['blocking']:result['grade']='RED'
    if sha(video)!=before or any(sha(e['path'])!=e['sha256'] for e in evidence):raise ValueError('video/frames changed during QC')
    result.update(status='FIX FIRST' if result['blocking'] else 'PASS',video_sha256=before,card_sha256=digest(card),frames=evidence,advisory=True)
    if result['blocking']:result['revision']=revise(card,result['blocking'][:3],result['keep'])
    write_json(folder/'qc.json',result)
    return result


def cmd(a):
    try:
        if a.action=='start':result=start(a.angle)
        elif a.action=='lock':result=lock(a.angle,a.hook,a.system,a.model,a.duration)
        elif a.action=='keyframe':
            card=read_json(Path(a.file))
            if a.model=='chatgpt_imagegen':result=keyframe(card,a.out,a.state)
            else:
                from lesson_models import plan
                result=dict(plan(dict(model=a.model,prompt=image_prompt(card),recipe='physical_hook',copy={'hook':card['hook']},
                                      keyframe_card=card,ratio='9:16',params={'aspect_ratio':'9:16'}),a.out,a.state),recommended_settings=SETTINGS)
        elif a.action=='qc':result=qc(read_json(Path(a.file)),Path(a.image),a.state)
        elif a.action=='video-qc':result=video_qc(read_json(Path(a.file)),Path(a.video),a.state)
        elif a.action=='video':
            from lesson_models import plan
            result=plan(video_spec(read_json(Path(a.file)),read_json(Path(a.qc)),a.image,read_json(Path(a.request_review)) if a.request_review else None),a.out,a.state)
        elif a.action=='revise':result=revise(read_json(Path(a.file)),a.defect,a.keep)
        elif a.action=='audit':
            from physical_audit import audit
            result=audit(read_json(Path(a.file)),prompt=Path(a.prompt_file).read_text(encoding='utf-8') if a.prompt_file else None,image=a.image,
                         qc=read_json(Path(a.qc)) if a.qc else None,request=read_json(Path(a.request)) if a.request else None,
                         video_qc=read_json(Path(a.video_qc)) if a.video_qc else None,video=a.video,batch_dir=Path(a.request).parent if a.request else None)
        elif a.action=='reveal':
            from lesson_local import reveal_ending
            result=reveal_ending(a.ending,read_json(Path(a.regions)),a.out,a.state,a.source_out,a.source_state,a.duration)
        else:
            from lesson_local import concat_parts
            result=concat_parts(a.video,a.ending,a.out,a.state,a.source_out,a.source_state)
        if a.save:write_json(Path(a.save),result)
        print(json.dumps(result,ensure_ascii=False,indent=2));return 0
    except (ValueError,OSError,KeyError) as exc:print(str(exc),file=sys.stderr);return 3


def register(sp,common):
    s=sp.add_parser('physical-hook',help='lesson 4 causal pipeline, subscription image then paid HF video');sub=s.add_subparsers(dest='action',required=True)
    for name in ('start','lock','keyframe','qc','video','video-qc','revise','audit','concat','reveal'):
        p=sub.add_parser(name,help='physical hook '+name);common(p);p.set_defaults(fn=cmd)
        p.add_argument('--save',help='save local JSON result')
        if name in ('start','lock'):p.add_argument('--angle',required=name=='lock',help='bank angle')
        if name=='lock':
            p.add_argument('--hook',required=True,help='approved bank hook ID');p.add_argument('--system',required=True,choices=list(SYSTEMS),help='physical system')
            p.add_argument('--model',default='seedance_2_0',choices=list(VIDEO_MODELS),help='target video model')
            p.add_argument('--duration',type=int,default=6,help='clip length in whole seconds, 3 at least; Seedance 2.0 schema is 4..15')
        if name in ('keyframe','qc','video','video-qc','revise','audit'):p.add_argument('--file',required=True,help='locked concept JSON')
        if name=='video-qc':p.add_argument('--video',required=True,help='completed local video for frame-based critique')
        if name=='keyframe':p.add_argument('--model',default='chatgpt_imagegen',choices=['chatgpt_imagegen','nano_banana_2','nano_banana_pro','gpt_image_2'],help='explicit image route; ChatGPT is 0 credits')
        if name in ('qc','video'):p.add_argument('--image',required=True,help='actual generated keyframe')
        if name=='video':
            p.add_argument('--qc',required=True,help='hash-bound QC JSON')
            p.add_argument('--request-review',help='human review JSON for exact request-preview.json payload, media SHA and roles')
        if name=='audit':
            p.add_argument('--prompt-file',help='image prompt that was actually sent; without it the image-prompt rules have no evidence')
            p.add_argument('--image',help='actual keyframe; binds the QC to its pixels by SHA-256')
            p.add_argument('--qc',help='actual-frame QC JSON');p.add_argument('--request',help='video batch.json or request-preview.json actually planned or sent')
            p.add_argument('--video-qc',help='finished-video QC JSON');p.add_argument('--video',help='finished local video; binds the video QC by SHA-256, probed for sound and length')
        if name=='revise':
            p.add_argument('--defect',action='append',required=True,help='observed defect, max three');p.add_argument('--keep',action='append',required=True,help='successful element to preserve')
        if name in ('concat','reveal'):
            if name=='concat':p.add_argument('--video',required=True,action='append',help='local clip in playback order; repeat for multiple parts')
            else:
                p.add_argument('--regions',required=True,help='JSON with normalized text/logo boxes');p.add_argument('--duration',type=float,default=3,help='reveal plus final hold, seconds')
            p.add_argument('--ending',required=True,help='approved ending static ID')
            p.add_argument('--source-out',default=str(HERE/'out'),help='static output root');p.add_argument('--source-state',default=str(HERE/'state'),help='static state root')
