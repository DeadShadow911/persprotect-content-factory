"""Offline HF planning. Only hf_cli owns quote/reserve/create/recover; this module never calls services."""
from copy import deepcopy
import hashlib
import json
import math
import re
from pathlib import Path
import sys
import uuid
from core import read_json,write_json,now_iso
HERE=Path(__file__).resolve().parent

VIDEO='kling3_0 kling3_0_turbo kling_o3_image_reference kling_o3_flf kling_video_edit kling3_0_motion_control seedance_2_0 seedance_2_5 seedance1_5 gemini_omni_flash_1_1 gemini_omni veo3_1 veo3_1_lite wan2_7 wan3_0 minimax_h3 sync_so voice_change dubbing cinematic_studio_video_4_0'.split()
IMAGE='nano_banana_pro nano_banana_2 nano_banana_2_lite gpt_image_2 gpt_image_2_5 seedream_v4_5 seedream_v5_pro seedream_v5_lite soul_2 soul_cinematic recraft_v4_1 flux_kontext flux_2 3d_jutsu_angles outpaint image_background_remover kling_omni_image grok_image_2_0 ideogram_4_5'.split()
AUDIO=[model for model,contract in read_json(HERE/'HIGGSFIELD-FACTS-2026-10-08.json')['L2.13_voice'].items()
       if isinstance(contract,dict) and 'params' in contract]


def catalog():
    return {m:dict(provider='higgsfield',kind='audio' if m in AUDIO else 'video' if m in VIDEO else 'image',schema='executor model get required',
                   adapter='kling' if m.startswith('kling') else 'seedance' if m.startswith('seedance') else 'gemini' if m.startswith('gemini') else 'explicit_schema') for m in VIDEO+IMAGE+AUDIO}


def sha(path):
    from media_cache import sha as cached_sha
    return cached_sha(path)


def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


def visible_strings(prompt):
    """Conservative extraction at the final prompt boundary, including raw edit instructions.

    Quoted phrases are treated as potential copy even in staging prose. Bare text
    directives must be explicit; ambiguous directives fail closed, not as textless.
    This is a copy gate, not a general natural-language understanding claim.
    """
    # This exact negative instruction contains the noun "caption", not a copy
    # directive. Strip only the frozen sentence; appended Text:/caption copy
    # still goes through the conservative detector below.
    prompt = prompt.replace('Do not add advertising graphics over the photograph: no divider line, overlay button, panel or caption; those are added separately.', '')
    # A single left-to-right pass keeps nested quotation inside an approved
    # phrase, instead of treating its inner word as separately authored copy.
    quotes=list(re.finditer(r'''"[^"\\]*(?:\\.[^"\\]*)*"|“[^”]*”|«[^»]*»|(?<!\w)'[^']+'(?!\w)''',prompt,re.S))
    result=[m[0][1:-1] for m in quotes]
    masked=list(prompt)
    for q in quotes: masked[q.start():q.end()]=' '*len(q[0])
    if re.search('["“”«»]', ''.join(masked)):
        raise ValueError('ambiguous/unclosed visible text quotation')
    directive=(r'(?:\b(?:print|write|render|display|add|type|show)\s+(?:exactly|(?:the\s+)?words?|(?:visible\s+)?text)'
               r'|\b(?:text|sign|label|caption|headline)\s+(?:says|reads)(?:\s+as\s+follows)?'
               r'|надпись|текст\s+на\s+\w+|\b(?:visible\s+)?(?:text|sign|label|caption|headline)\s*[:=]|\bcaption\b)')
    for m in re.finditer(directive+r'\s*[:=]?\s*([^\n]*)',prompt,re.I):
        if any(q.start()<=m.start()<q.end() for q in quotes):continue
        text=m[1].strip()
        if not text: raise ValueError('ambiguous empty visible text directive')
        if text[:1] in ('"',"'",'“','«'):
            q=next((q for q in quotes if q.start() == m.start(1)),None)
            if q is None: raise ValueError('unclosed text directive')
            tail=prompt[q.end():].split('\n',1)[0].strip()
            if tail and not re.match(r'^(?:[.!?](?:\s|$)|on(?:to)?\s+(?:the|a|an)\s)',tail,re.I):
                raise ValueError('ambiguous additional copy after quotation')
            continue
        # Retain the complete line and punctuation to compare exact authored copy.
        result.append(text)
    for m in re.finditer(r'\b(?:write|print|render|add|type|show)[ \t]+([^\r\n]+?)[ \t]+on(?:to)?[ \t]+(?:the|a|an)\b',prompt,re.I):
        if any(q.start()<=m.start()<q.end() for q in quotes):continue
        text=re.sub(r'^(?:exactly\s*:?|(?:the\s+)?words?\s*:?|text\s*:?)\s*','',m[1],flags=re.I).strip()
        if text[:1] in ('"',"'",'“','«'):
            if not any(q[0]==text for q in quotes):raise ValueError('ambiguous additional copy before surface')
        else:result.append(text)
    return list(dict.fromkeys(result))


def validate_references(item):
    """Bind compiler roles to real media; repeat the registry origin gate at submit."""
    if item.get('broll_contract') or item.get('recipe') == 'broll':
        from broll_request import validate_item
        validate_item(item)
        return
    if item.get('static_edit'):
        from static_edit import validate_item
        validate_item(item)
        return
    if item.get('ugc_reference_contract'):
        from ugc_images import validate_paid
        validate_paid(item)
        return
    if item.get('podcast_contract') or item.get('recipe') == 'podcast':
        from podcast_request import validate_item
        validate_item(item)
        return
    if item.get('ugc_contract') or item.get('recipe') == 'ugc_story':
        from ugc_story import validate_item
        validate_item(item)
        return
    from refs import check_file_identity
    approval=item.get('reference_approval');approved_sha=None;external=False
    if approval:
        from lessons_static import approved_source
        parent,_,_,approved_sha=approved_source(approval['id'],approval['out'],approval['state'])
        external=str((parent.get('origin') or {}).get('source','')).startswith('external:')
        if approval.get('sha256')!=approved_sha:raise ValueError('approved reference SHA changed')
    def identity(path):
        declaration=None
        if approved_sha and sha(path)==approved_sha and not external:
            declaration=dict(source='own:approved:'+approval['id'],roles_by='human',allowed_roles=['identity'])
        check_file_identity(path,declaration=declaration)
    from video_prompts import media_aliases
    media=item.get('media',{})
    aliases={k:Path(v).resolve() for k,v in media_aliases(media).items()};files=list(aliases.values())
    spec=item.get('prompt_spec')
    for ref in (spec or {}).get('references',[]):
        path=aliases.get(ref['id'])
        if path is None:raise ValueError('reference role has no bound media: '+ref['id'])
        if ref['role']=='identity':
            if path is None:raise ValueError('identity reference is not bound to a local file')
            identity(path)
    if spec:
        from video_prompts import build
        compiled=build(item['model'],spec,media)
        if not compiled['preflight']['ok']:raise ValueError('video media/role preflight incomplete')
        if compiled['prompt']!=item['prompt']:raise ValueError('prompt differs from its reference contract')
        from video_prompts import validate_api_contract
        validate_api_contract(item)
        prose=json.dumps({k:v for k,v in spec.items() if k!='references'},ensure_ascii=False)
        if re.search(r'\bidentity\b|same (?:face|person)|exact (?:face|person)',re.sub(r'object identity','',prose,flags=re.I),re.I):
            for path in files:identity(path)
    elif re.search(r'\bidentity\b|same (?:face|person)|exact (?:face|person)',item['prompt'],re.I):
        for path in files:identity(path)


def prompt_test(spec,out,state):
    """The cheap prompt trial uses the exact same copy, quote, consent and ledger gates."""
    return plan(dict(deepcopy(spec),model='nano_banana_2_lite',recipe='prompt_test'),out,state)


def plan(spec,out,state):
    if spec.get('broll_contract') or spec.get('recipe') == 'broll':
        from broll_request import plan_once
        return plan_once(spec,out,state,_plan)
    return _plan(spec,out,state)


def _plan(spec,out,state):
    spec=deepcopy(spec);model=spec.get('model')
    if model not in catalog():raise ValueError('model unavailable through Higgsfield')
    params=spec.get('params',{})
    if not isinstance(params,dict) or any(k in params for k in ('prompt','image_references','start_image','end_image','audio_references','video_references')):raise ValueError('prompt/media must have their own fields')
    media=spec.get('media',{});bound=[]
    from hf_cli import MEDIA_PARAMS
    for name,paths in media.items():
        if name not in MEDIA_PARAMS:raise ValueError('unknown media parameter; inspect actual model schema')
        for path in paths if isinstance(paths,list) else [paths]:
            if not isinstance(path,str) or path.startswith(('@','http:','https:')) or not Path(path).is_file():raise ValueError('lesson adapters accept existing local files only')
            bound.append(dict(path=str(Path(path).resolve()),sha256=sha(path)))
    compiled=None
    if spec.get('prompt_spec'):
        from video_prompts import build
        compiled=build(model,spec['prompt_spec'],media);prompt=compiled['prompt']
        if not compiled['preflight']['ok']:raise ValueError('video preflight incomplete: '+str(compiled['preflight']['results']))
        if any(v.get('source')=='verified_frame' for v in compiled['preflight']['results'].values()):
            frame_hash=spec['prompt_spec']['verified_frame']['sha256']
            if frame_hash not in {b['sha256'] for b in bound} or spec.get('reference_approval',{}).get('sha256')!=frame_hash:raise ValueError('inherited appearance requires a bound approved actual frame')
        required=dict(duration=spec['prompt_spec'].get('duration',6),aspect_ratio=spec['prompt_spec'].get('ratio','9:16'))
        if any(k in params and params[k]!=v for k,v in required.items()):raise ValueError('API params contradict compiled video contract')
        params=dict(params,**required)
    else:prompt=spec.get('prompt','')
    dialogue_only=model=='elevenlabs_v4' and params.get('dialogue') and not prompt
    if not dialogue_only and (not isinstance(prompt,str) or not prompt.strip()):raise ValueError('explicit prompt required')
    if not compiled and not any(spec.get(k) for k in ('copy','copy_approval','source','textless')):raise ValueError('raw model prompts need bank copy, approved draft/source, or explicit textless mode')
    if spec.get('textless'):prompt+=' No text, letters, captions, logos or watermarks anywhere.'
    if model in ('sync_so','wan2_7') and params.get('duration',0)>15:raise ValueError('lipsync audio must be <=15 seconds; never clamp')
    price=spec.get('quote')
    if price is not None:
        if set(price)!={'credits','model','request_sha256','evidence'} or price['model']!=model or not isinstance(price['evidence'],str) or not price['evidence'].strip():raise ValueError('quote evidence required')
        n=price['credits']
        if type(n) not in (int,float) or not math.isfinite(n) or n<=0:raise ValueError('positive finite price required')
        if price['request_sha256']!=digest(dict(model=model,prompt=prompt,params=params,media=bound)):raise ValueError('quote is for another request')
    estimate=price['credits'] if price else (2 if model=='nano_banana_pro' else None)
    bid='LESSON-'+uuid.uuid4().hex[:12];bdir=Path(out)/bid
    item=dict(index=0,id=bid+'-01',output_id=bid+'-01',stage='generate',kind=catalog()[model]['kind'],model=model,prompt=prompt,params=params,
              media=media,depends_on=[],ratio=spec.get('ratio',spec.get('prompt_spec',{}).get('ratio','9:16')),est_credits=estimate,cost_source='quote' if price else 'hint',
              bound_media=bound,lesson_adapter=True,preflight=(compiled or {}).get('preflight'),copy_approval=spec.get('copy_approval'),
              source=spec.get('source'),edit_depth=spec.get('edit_depth',0))
    item.update(copy=spec.get('copy'),textless=bool(spec.get('textless')),physical_qc=spec.get('physical_qc'),physical_card=spec.get('physical_card'),emotion_qc=spec.get('emotion_qc'),emotion_card=spec.get('emotion_card'),prompt_spec=spec.get('prompt_spec'),reference_approval=spec.get('reference_approval'),
                speech_script=spec.get('speech_script'),voice_reference_approval=spec.get('voice_reference_approval'),reference_sources=spec.get('reference_sources'),recipe=spec.get('recipe'),request_review=spec.get('request_review'))
    for key in ('reference_roles','keyframe_card','static_edit','ugc_contract','ugc_reference_contract','broll_contract','podcast_contract'):
        if key in spec:item[key]=spec[key]
    if compiled:
        # Freeze all API parameters alongside the prose contract. Check both on every send.
        item['prompt_api_contract']=deepcopy(params)
    from provider_request import plan_hash
    item['request_plan_sha256']=plan_hash(item)
    b=dict(batch_id=bid,request_id=bid,kind='vif_gen',lesson_adapter=True,created=now_iso(),items=[item],est_credits=estimate,
           planning_status='priced' if price is not None else 'quote_required',requires_amount_consent=True,recipe=spec.get('recipe'),
           budget_credits=spec.get('budget_credits'),price_evidence=price,request_sha256=digest(dict(model=model,prompt=prompt,params=params,media=bound)))
    # Unknown price is never 0 and a plan does not enqueue or spend. A fresh exact quote is mandatory at submit.
    validate(b)
    from provider_request import planned_payload,expand,review_document,check_text
    payload=expand(planned_payload(item,b,bdir))
    for key in media:payload[key]=[str(Path(v).resolve()) for v in payload[key]]
    if item.get('request_review'):check_text(model,payload,item)
    preview=review_document(item,payload)
    write_json(bdir/'request-preview.json',preview)
    b['request_review_required']=item.get('keyframe_card') is None  # checked by validate above
    b['request_review_preview']=str(bdir/'request-preview.json')
    write_json(bdir/'batch.json',b);write_json(bdir/'lesson-request.json',spec)
    return dict(b,path=str(bdir/'batch.json'))


def validate(batch):
    for it in batch['items']:
        if it['model'] not in catalog():raise ValueError('unavailable lesson model')
        from lesson_speech import validate as validate_speech
        validate_speech(it)
        validate_references(it)
        for row in it.get('bound_media',[]):
            if not Path(row['path']).is_file() or sha(row['path'])!=row['sha256']:raise ValueError('lesson media SHA changed')
        sent=[str(Path(x).resolve()) for v in it.get('media',{}).values() for x in (v if isinstance(v,list) else [v])]
        if sorted(sent)!=sorted(r['path'] for r in it.get('bound_media',[])):raise ValueError('unbound lesson media')
        source=it.get('source')
        if source:
            from lessons_static import approved_source
            parent,rec,path,hash_=approved_source(source['id'],source['out'],source['state'])
            if hash_!=source['sha256'] or it.get('edit_depth')!=max(parent.get('edit_depth',0),rec.get('edit_depth',0))+1 or it['edit_depth']>2:raise ValueError('approved image edit lineage changed')
            if it.get('kind')=='image' and it.get('params',{}).get('aspect_ratio')!=it['ratio']:raise ValueError('image edit ratio differs from actual request')
        approval=it.get('copy_approval')
        copy=it.get('copy') or (dict(story=' '.join(approval['copy'])) if approval and isinstance(approval['copy'],list) else (approval or {}).get('copy'))
        from prompt_builder import load_presets,check_guardrails
        from lint import strings,lint_item
        p=load_presets()
        from copy_bank import allowed_copy
        allowed_copy(it,p)
        from physical_hook import paid_keyframe_prompt
        paid_keyframe_prompt(it)
        # Source approval permits preserving that source's copy, never arbitrary new
        # text in an edit prompt. Bank copy does not license a second prompt string.
        allowed={t for _,t in strings(copy or {},'')}
        if approval:
            allowed.update(t for _,t in strings(approval['copy'],''))
        if source:
            allowed.update(t for _,t in strings(parent.get('copy',{}),''))
        # TTS prompt is entirely spoken copy; quoted words inside it are not a second surface.
        if it.get('ugc_contract'):
            from ugc_story import validate_item
            ugc = validate_item(it)
            if ugc['speech']:
                allowed.add(ugc['speech'])
        for text in ([] if it['model'] in AUDIO else visible_strings(it['prompt'])):
            if text not in allowed:raise ValueError('prompt contains unapproved visible text: '+text)
        if copy and not it.get('ugc_contract') and not it.get('podcast_contract'):  # UGC and podcast validate every role separately and recompiles the whole script above.
            hooks={h['text']:h for h in p['hooks']};meta=hooks.get(copy.get('hook'),{})
            proofs=[s for a in p['angles'].values() for s in a.get('proof_points',[])]
            check_guardrails(copy,copy.get('hook',''),p['guardrails'],proofs,False)
            from lint import quiz_strings
            if any(r['level']=='block' for r in lint_item(copy,meta,p['guardrails'],quiz_strings(it))):raise ValueError('copy blocked by dossier lint')
        if it.get('physical_qc'):
            from physical_hook import video_spec
            spec=video_spec(it['physical_card'],it['physical_qc'],it['bound_media'][0]['path'])
            from video_prompts import build
            if build(it['model'],spec['prompt_spec'],it['media'])['prompt']!=it['prompt']:raise ValueError('physical prompt differs from actual-frame QC')
        script=(it.get('prompt_spec') or {}).get('script')
        if it.get('emotion_qc') or it.get('recipe')=='emotion_hook' or script in ('emotion_v1','kling_v3'):
            from emotion_hook import video_spec as emotion_spec
            if not it.get('emotion_qc') or not it.get('emotion_card'):raise ValueError('lesson-6 video needs its card and actual-frame QC')
            elements=[b['path'] for b in it['bound_media'][1:]] if script=='kling_v3' else ()
            spec=emotion_spec(it['emotion_card'],it['emotion_qc'],it['bound_media'][0]['path'],elements=elements)
            from video_prompts import build
            sent={k:v for k,v in (it.get('params') or {}).items() if k not in ('duration','aspect_ratio')}
            ordered=lambda m:{k:[str(Path(x).resolve()) for x in (v if isinstance(v,list) else [v])] for k,v in (m or {}).items()}
            card=it['emotion_card']
            if (build(it['model'],spec['prompt_spec'],it['media'])['prompt']!=it['prompt'] or (it.get('copy') or None)!=spec['copy']
                    or sent!=spec['params'] or ordered(it['media'])!=ordered(spec['media'])
                    or (it.get('params') or {}).get('duration')!=card['duration'] or (it.get('params') or {}).get('aspect_ratio')!=card['ratio']
                    or (it.get('prompt_spec') or {}).get('duration',card['duration'])!=card['duration']
                    or (it.get('prompt_spec') or {}).get('ratio',card['ratio'])!=card['ratio']
                    or (it.get('prompt_spec') or {}).get('kling_card',it['emotion_card'])!=it['emotion_card']):
                raise ValueError('lesson-6 video prompt, params, media or spoken copy differ from the card and its actual-frame QC')
    if not batch.get('requires_amount_consent'):raise ValueError('lesson adapters require amount consent')


def image_edit(iid,model,instruction,out,state,source_out,source_state,style_file=None,target_ratio=None,request_review=None,edit_contract=None):
    from lessons_static import approved_source
    if model not in ('3d_jutsu_angles','flux_kontext','nano_banana_2','seedream_v5_pro','nano_banana_pro'):raise ValueError('unsupported lesson edit model')
    parent,rec,path,hash_=approved_source(iid,source_out,source_state)
    if edit_contract is not None:
        from static_edit import compile_edit,attachment_paths
        c=edit_contract
        if c!=compile_edit(parent,c['source'],c['spec'],'higgsfield',model) or c['source']['sha256']!=hash_:
            raise ValueError('typed image-edit contract mismatch')
        if style_file or target_ratio or instruction!=c['prompt']:raise ValueError('typed edits cannot override compiled request')
        roles={'Image1':'identity'}
        roles.update({'Image'+str(i+2):'identity' if r['role']=='person' else 'layout' for i,r in enumerate(c['refs'])})
        return plan(dict(model=model,prompt=c['prompt'],ratio=c['ratio'],params={'aspect_ratio':c['ratio']},
                         media={'image_references':attachment_paths(c)},edit_depth=c['edit_depth'],copy=c['copy'],copy_approval=c['copy_approval'],
                         request_review=request_review,reference_roles=roles,source=c['source'],static_edit=c),out,state)
    depth=max(parent.get('edit_depth',0),rec.get('edit_depth',0))+1
    if depth>2:raise ValueError('maximum two consecutive edits; restart from original')
    if not instruction.strip():raise ValueError('one targeted edit instruction required')
    ratio=target_ratio or parent['ratio']
    if target_ratio:
        allowed=read_json(HERE/'HIGGSFIELD-FACTS-2026-10-08.json')['L1.25_image_edit_ratio'].get(model,{}).get('aspect_ratios',[])
        if ratio not in allowed or ratio=='auto':raise ValueError('target ratio unsupported by captured model schema')
    media=[str(path.resolve())]
    roles={'Image1':'identity'}
    prompt=instruction+' Preserve exact advertising text, object count and all unspecified details; no new text.'
    if style_file:
        if model not in ('nano_banana_2','nano_banana_pro'):raise ValueError('style transfer requires Nano Banana')
        media.append(str(Path(style_file).resolve()));prompt='change style of image1 to style from image2. '+prompt
        roles['Image2']='style'
    return plan(dict(model=model,prompt=prompt,ratio=ratio,params={'aspect_ratio':ratio},media={'image_references':media},edit_depth=depth,copy=parent.get('copy'),request_review=request_review,
                     reference_roles=roles,
                     source=dict(id=iid,out=str(Path(source_out).resolve()),state=str(Path(source_state).resolve()),sha256=hash_)),out,state)


def revision_set(iid,video,voice,image_instruction,video_instruction,voice_instruction,out,state,source_out,source_state,request_reviews=None,reference_sources=None):
    """One reviewable operation set; each paid request still needs its own exact go."""
    from lessons_static import approved_source
    parent,_,_,_=approved_source(iid,source_out,source_state)
    if not all(isinstance(s,str) and s.strip() for s in (image_instruction,video_instruction,voice_instruction)):raise ValueError('three targeted revision instructions required')
    for path in (video,voice):
        if not Path(path).is_file():raise ValueError('local video and voice required')
    reviews=request_reviews or {}
    plans=[image_edit(iid,'nano_banana_2',image_instruction,out,state,source_out,source_state,request_review=reviews.get('nano_banana_2'))]
    for model,path,param,instruction in [('kling_video_edit',video,'video_references',video_instruction),('voice_change',voice,'audio_references',voice_instruction)]:
        plans.append(plan(dict(model=model,prompt=instruction+'. Preserve all exact existing text and speech; no new words.',
                               media={param:[str(Path(path).resolve())]},copy=parent['copy'],recipe='revision_set',request_review=reviews.get(model),reference_sources=(reference_sources or {}).get(model),
                               source=plans[0]['items'][0]['source'],edit_depth=plans[0]['items'][0]['edit_depth']),out,state))
    result=dict(operation='revision_set',source_id=iid,plans=plans,automatic_spend=False)
    write_json(Path(plans[0]['path']).parent/'revision-set.json',result)
    return result


def cmd(a):
    try:
        if a.cmd=='models':result=catalog()
        elif a.cmd=='video-prompt':
            from video_prompts import build
            result=build(a.model,read_json(Path(a.file)),read_json(Path(a.media_file)) if a.media_file else None)
        elif a.cmd=='image-edit':result=image_edit(a.from_id,a.model,a.instruction,a.out,a.state,a.source_out,a.source_state,a.style_file,a.target_ratio,read_json(Path(a.request_review)) if a.request_review else None)
        elif a.cmd=='prompt-test':result=prompt_test(read_json(Path(a.file)),a.out,a.state)
        elif a.cmd=='revision-set':
            spec=read_json(Path(a.file))
            result=revision_set(spec['source_id'],spec['video'],spec['voice'],spec['image_instruction'],spec['video_instruction'],spec['voice_instruction'],a.out,a.state,spec['source_out'],spec['source_state'],spec.get('request_reviews'),spec.get('reference_sources'))
        else:result=plan(read_json(Path(a.file)),a.out,a.state)
        print(json.dumps(result,ensure_ascii=False,indent=2));return 0
    except (ValueError,OSError,KeyError) as exc:print(str(exc),file=sys.stderr);return 3


def register(sp,common):
    for name in ('models','model-plan','video-prompt','image-edit','prompt-test','revision-set'):
        s=sp.add_parser(name,help='offline lesson Higgsfield '+name);common(s);s.set_defaults(fn=cmd)
        if name in ('model-plan','video-prompt','prompt-test','revision-set'):s.add_argument('--file',required=True,help='local JSON request')
        if name in ('video-prompt','image-edit'):s.add_argument('--model',required=True,choices=VIDEO+IMAGE,help='explicit Higgsfield model')
        if name=='video-prompt':s.add_argument('--media-file',help='JSON mapping of actual local media; required for a complete preflight')
        if name=='image-edit':
            s.add_argument('--request-review',help='human review JSON copied from request-preview.json; exact payload, SHA and roles')
            s.add_argument('--target-ratio',help='explicit output ratio from captured model schema')
            s.add_argument('--from',dest='from_id',required=True,help='approved static ID')
            s.add_argument('--source-out',default=str(HERE/'out'),help='approved static output root');s.add_argument('--source-state',default=str(HERE/'state'),help='approved static state root')
            s.add_argument('--instruction',required=True,help='one local change; copy stays frozen');s.add_argument('--style-file',help='second local image, style only')
