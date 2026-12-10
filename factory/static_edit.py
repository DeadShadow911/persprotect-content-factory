"""Typed lesson-9 edits of approved factory pixels; no new billing path.

Plans freeze source, reference, copy and geometry hashes. Every send and export
recompiles the plan against current approvals. Generators never author copy.
"""
import argparse
from copy import deepcopy
import json
import math
from pathlib import Path
import re
import sys

from core import HERE, load_registry, now_iso, read_json, state_lock, unattended, write_json
from lesson_models import digest, sha
import static_edit_pixels as P
from media_cache import command,remember

OPERATIONS = ('replace-text','replace-phrase','localize','annotate','wardrobe','person','product','ui','resize','upscale')
FIELDS = {'HEADLINE':'hook','SUB':'sub','CTA':'cta','FOOTER':'labels'}
WARDROBE = {'navy_sweater':'a plain navy crew-neck sweater',
            'white_shirt':'a plain white cotton shirt', 'grey_jacket':'a plain grey jacket'}
LOCAL = ('ui','product','resize','upscale')


def source(iid, out, state, batch=None):
    """Ordinary approved sources, or SHA-approved AIF template renders."""
    from lessons_static import approved_source
    if batch is None:
        item,rec,path,hash_ = approved_source(iid,out,state)
        descriptor = dict(id=iid,out=str(Path(out).resolve()),state=str(Path(state).resolve()),sha256=hash_)
    else:
        bdir = Path(batch).resolve()
        if not bdir.is_relative_to(Path(out).resolve()):raise ValueError('template source outside output root')
        b = read_json(bdir/'batch.json',{})
        if b.get('mode')!='static_formats':raise ValueError('source-batch must be a factory static_formats batch')
        item = next((i for i in b['items'] if i['id']==iid),None)
        if not item or not iid.startswith('AIF_'):raise ValueError('factory AIF source required')
        path = bdir/'stills'/(iid+'.png');hash_ = sha(path)
        q = read_json(bdir/'stills/qa.json',{}).get(iid,{})
        v = read_json(bdir/'stills/verdicts.json',{}).get(iid,{})
        if (q.get('status')!='PASS' or v.get('v')!='approve' or
                any(x.get('media_sha256')!=hash_ or x.get('spec_sha256')!=digest(item) for x in (q,v))):
            raise ValueError('template source needs current QA and human SHA verdict')
        human(v.get('reviewer',''),v.get('reason',''),require_reason=False,existing=True)
        rec = dict(item,verdict='approve')
        descriptor = dict(id=iid,out=str(Path(out).resolve()),state=str(Path(state).resolve()),
                          batch=str(bdir),sha256=hash_)
    if item.get('static_edit'):
        gate(item, Path(out)/rec['batch_id'])
    origin = item.get('origin') or {}
    if item.get('kind')=='external_image' and not str(origin.get('source','')).startswith('own:'):
        raise ValueError('base must be own approved creative; external/competitor brand, face or logo forbidden')
    if origin and not str(origin.get('source','')).startswith('own:'):
        raise ValueError('base provenance is not own')
    if not origin and (not iid.startswith('AIF_') or item.get('model') not in
                      ('chatgpt_imagegen','local_static','local_edit','nano_banana_2','nano_banana_pro','gpt_image_2','gpt_image_2_5','seedream_v5_pro')):
        raise ValueError('no factory/own provenance for base')
    import refs
    refs.check_file_identity(path,declaration=dict(source='own:approved:'+iid,roles_by='human',allowed_roles=['identity']))
    P.read(path)  # reject unsupported/corrupt pixels before a plan can be sent
    return item,rec,path,descriptor


def resolve(desc):
    item,rec,path,current = source(desc['id'],desc['out'],desc['state'],desc.get('batch'))
    if current!=desc:raise ValueError('source approval or SHA changed')
    return item,rec,path


def human(reviewer, evidence, require_reason=True, existing=False):
    from static_formats import AGENT
    if (unattended() and not existing) or not isinstance(reviewer,str) or not reviewer.strip() or AGENT.search(reviewer):
        raise ValueError('human decision required')
    if require_reason and (not isinstance(evidence,str) or not evidence.strip()):
        raise ValueError('verbatim human decision evidence required')


def synthetic(item):
    origin=item.get('origin') or {}
    if 'synthetic' in origin:return origin['synthetic'] is True
    if item.get('static_edit'):
        c=item['static_edit']
        desc=c['refs'][0]['source'] if c['effective_operation']=='person' else c['source']
        parent,_,_=resolve(desc)
        return synthetic(parent)
    return not origin and item.get('kind')!='external_image' and item.get('model') in ('chatgpt_imagegen','nano_banana_2','nano_banana_pro','gpt_image_2','gpt_image_2_5')


def copy_blocks(item, allow_empty=False):
    cp = item.get('copy',{})
    if (item.get('effective_snapshot') or {}).get('static_execution')==41:
        from static_format_render import visible_copy
        parts=visible_copy(item)
        if any(parts['tiles']):raise ValueError('tiled template requires separate tile OCR regions; not supported by L9 yet')
        result={key:'\n'.join(parts[role]) for key,role in (('HEADLINE','hook'),('SUB','body'),('CTA','cta')) if parts[role]}
        if item['effective_snapshot'].get('brand')=='on' and item['effective_snapshot']['static_format']['family']!='native':result['FOOTER']='PersProtect'
        return result
    if any(value and key not in (*FIELDS.values(),'awareness') for key,value in cp.items()):
        raise ValueError('editor currently requires HEADLINE/SUB/CTA/FOOTER copy; unsupported extra visible blocks')
    result = {}
    for block,key in FIELDS.items():
        value = cp.get(key,'')
        if isinstance(value,list):
            if len(value)>1:raise ValueError('split multi-line footer into a single approved string before editing')
            value = value[0] if value else ''
        if not isinstance(value,str):raise ValueError('plain text block required')
        if value:result[block]=value
    if not result and not allow_empty:raise ValueError('visible copy inventory required')
    return result


def copy_gate(item, parent=None):
    from copy_bank import allowed_copy, fragments, approved_fragments, copy_strings
    from prompt_builder import load_presets, check_guardrails
    from lint import lint_item
    p = load_presets()
    # A template source uses its own SHA verdict, outside approved_source's registry.
    if parent is not None:
        allowed = set(fragments(p)) | approved_fragments(item.get('copy_approval')) | copy_strings(parent.get('copy'))
        if copy_strings(item['copy'])-allowed:raise ValueError('copy is neither bank-authored nor exactly Max-approved')
    else:
        allowed_copy(item,p)
    cp = item['copy']
    meta = next((h for h in p['hooks'] if h['text']==cp.get('hook')), {})
    if any(f['level']=='block' for f in lint_item(cp,meta,p['guardrails'])):
        raise ValueError('copy blocked by dossier lint')
    final_text_gate(sorted(copy_strings({k:v for k,v in cp.items() if k!='cta'})),copy_strings({'cta':cp.get('cta')}))
    for field,text in cp.items():
        if field!='cta' and re.search(r'\bfree\b',str(text),re.I):raise ValueError('free only in CTA')
    proofs = [t for a in p['angles'].values() for t in a.get('proof_points',[])]
    check_guardrails(cp,cp.get('hook',''),p['guardrails'],proofs,False)
    from production import check_submission
    check_submission([dict(item,id=item.get('id','edit'))],p['guardrails'])


# The free step named as the email check itself: 'Take the free check', 'Check your email free.'
CHECK_FREE = re.compile(r"\bfree\s+(?:e-?mail\s+)?(?:breach\s+)?check\b|\bcheck\s+your\s+e-?mail\s+(?:for\s+)?free\b", re.I)


def final_text_gate(strings, cta=()):
    """Cross-block claims remain forbidden even with exact copy approval.

    `strings` are all non-CTA blocks and UI. Each CTA is linted alone, as in ordinary
    statics, and also joins them with only the 'free' of its named check removed:
    every other CTA word, including another 'free', still combines with other blocks."""
    from lint import lint_item
    from prompt_builder import load_presets
    guardrails=load_presets()['guardrails']
    issues=[];joined=list(strings)
    for text in cta:
        issues+=lint_item({'cta':text},None,guardrails)
        joined.append(CHECK_FREE.sub(lambda m:re.sub(r'\s*\bfree\b','',m.group(0),flags=re.I).strip(),text))
    issues+=lint_item({'sub':' '.join(joined)},None,guardrails)
    if any(issue['level']=='block' for issue in issues):
        raise ValueError('final visible copy blocked by dossier lint: '+', '.join(i['rule'] for i in issues if i['level']=='block'))


def compile_edit(parent, descriptor, spec, executor, model=None):
    """Pure typed operation compiler, except rechecking approved source/reference files."""
    original_spec = deepcopy(spec)
    spec = deepcopy(spec)
    allowed_keys = {'operation','boxes','protected','delta','replacement','block','old','new','occurrence','language',
                    'copy_approval','change','annotation_box','outfit','references','screen','occlusions','ui_box',
                    'ratio','size','pixel_tolerance','changed_fraction'}
    if not isinstance(spec,dict) or set(spec)-allowed_keys:raise ValueError('unknown edit fields; raw prompts are forbidden')
    op = spec.get('operation')
    if op not in OPERATIONS:raise ValueError('unknown edit operation')
    if executor not in ('local','chatgpt','higgsfield'):raise ValueError('unknown executor')
    original_op = op
    if op=='annotate':
        change = spec.get('change',{})
        if (not isinstance(change,dict) or set(change)-allowed_keys or
                change.get('operation') not in P.LABELS or set(change)&{'boxes','protected','delta','annotation_box'}):
            raise ValueError('annotation requires a typed permitted change, not image instructions/style transfer')
        if executor!='chatgpt':raise ValueError('annotation requires ChatGPT base + generated annotation; HF mask not connected')
        op = change['operation']
        spec = dict(spec,**change)
    if executor=='local' and op not in LOCAL:raise ValueError('operation needs the existing image executor')
    if op in ('ui','product','upscale') and executor!='local':raise ValueError('exact pixels require local execution')
    if executor=='higgsfield' and model not in ('nano_banana_2','nano_banana_pro'):
        raise ValueError('typed edits support captured Nano Banana routes only')
    if descriptor.get('batch') and op!='resize':raise ValueError('template sources currently support resize; other operations need an ordinary approved creative')
    source_item,rec,path = resolve(descriptor)
    if source_item!=parent:raise ValueError('source snapshot changed')
    depth = max(parent.get('edit_depth',0),rec.get('edit_depth',0))+1
    if depth>2:raise ValueError('maximum two consecutive edits; restart from original')
    w,h,_ = P.read(path)
    allow_empty=op in ('upscale','wardrobe','person','ui','product')
    current = copy_blocks(parent,allow_empty=allow_empty)
    boxes = spec.get('boxes',{})
    if set(boxes)!=set(current):raise ValueError('boxes required for every source text block, including CTA/footer')
    for box in boxes.values():P.rect(box,(w,h))
    cp = deepcopy(parent['copy'])
    replacement = spec.get('replacement',{})
    if op=='replace-phrase':
        block,old,new = spec.get('block'),spec.get('old'),spec.get('new')
        policy = spec.get('occurrence')
        if block not in current or not isinstance(old,str) or not old or not isinstance(new,str) or not new:
            raise ValueError('phrase requires block, old and new')
        hits = list(re.finditer(re.escape(old),current[block]))
        if not hits:raise ValueError('phrase not found in selected block')
        if policy=='one' and len(hits)!=1:raise ValueError('repeated phrase requires all or an explicit occurrence index')
        if policy not in ('one','all') and (type(policy) is not int or not 1<=policy<=len(hits)):
            raise ValueError('occurrence must be one, all, or a 1-based index')
        if policy=='all':value=current[block].replace(old,new)
        else:
            hit=hits[(policy-1) if type(policy) is int else 0]
            value=current[block][:hit.start()]+new+current[block][hit.end():]
        replacement = {block:value}
    if op in ('replace-text','replace-phrase','localize'):
        if not isinstance(replacement,dict) or not replacement or set(replacement)-set(current):raise ValueError('replacement must name existing text blocks')
        if any(not isinstance(v,str) or not v.strip() for v in replacement.values()):raise ValueError('nonempty exact replacement strings required')
        if op=='localize':
            language = spec.get('language')
            approval = spec.get('copy_approval') or {}
            if not isinstance(language,str) or not re.fullmatch('[a-z]{2}(?:-[A-Z]{2})?',language):raise ValueError('target language required')
            if set(replacement)!=set(current) or approval.get('language')!=language:
                raise ValueError('all visible target copy needs separate language-bound Max approval')
        for block,text in replacement.items():cp[FIELDS[block]]=text
        if op=='localize':
            from copy_bank import approved_fragments,copy_strings
            if copy_strings(cp)-approved_fragments(spec.get('copy_approval')):raise ValueError('translation is not exactly approved')
    elif replacement:
        raise ValueError('copy_delta forbidden for this operation')
    target = copy_blocks(dict(parent,copy=cp),allow_empty=allow_empty)
    entry = dict(copy=cp,copy_approval=spec.get('copy_approval'),source=descriptor,prompt='')
    copy_gate(entry,parent)
    protected = spec.get('protected',{})
    if not isinstance(protected,dict):raise ValueError('protected must map names to rectangles')
    if set(protected)-{'face','hair','body','pose','lighting','background','props','ui'}:
        raise ValueError('protected region names are finite controls, not instructions')
    for box in protected.values():P.rect(box,(w,h))
    delta = spec.get('delta',[])
    if op in ('replace-text','replace-phrase','localize'):
        expected_delta = [boxes[key] for key in replacement]
        if delta and delta!=expected_delta:raise ValueError('text delta must equal changed block rectangles')
        delta = expected_delta
    if not isinstance(delta,list):raise ValueError('delta rectangles required')
    for box in delta:P.rect(box,(w,h))
    if op not in ('resize','upscale','ui','product') and (not delta or any(box==[0,0,w,h] for box in delta)):
        raise ValueError('bounded delta required; whole-frame generative edit forbidden')
    tolerance,fraction = spec.get('pixel_tolerance',0),spec.get('changed_fraction',0)
    if type(tolerance) is not int or not 0<=tolerance<=8 or type(fraction) not in (int,float) or not 0<=fraction<=.001:
        raise ValueError('protected thresholds exceed 8 levels / 0.1 percent')
    refs = []
    for ref in spec.get('references',[]):
        if not isinstance(ref,dict) or set(ref)-{'id','role','source_batch'}:raise ValueError('typed approved reference required')
        it,rr,file,desc = source(ref['id'],descriptor['out'],descriptor['state'],ref.get('source_batch'))
        refs.append(dict(role=ref['role'],source=desc,path=str(file.resolve())))
        if ref['role']=='person':
            if not it.get('persona') or not synthetic(it):
                raise ValueError('person reference must be own synthetic hero with provenance')
        if ref['role']=='ui':
            approval=read_json(Path(descriptor['state'])/'static-edit-assets.json',{}).get(ref['id'],{})
            if approval.get('source')!=desc or approval.get('role')!='ui':raise ValueError('UI needs current edit asset-review: approved service screen and funnel facts')
            human(approval.get('reviewer',''),approval.get('evidence',''),existing=True)
            validate_ui_facts(approval.get('facts',{}))
            refs[-1]['approval']=approval
    if len(refs)+(original_op=='annotate')>2:raise ValueError('existing executor cap: base plus at most two references')
    if op=='wardrobe':
        if 'face' not in protected:raise ValueError('wardrobe requires a protected face rectangle')
        if any(r['role']!='garment' for r in refs):raise ValueError('wardrobe references must be garments, not identity/style')
        if not refs and spec.get('outfit') not in WARDROBE:raise ValueError('choose an English outfit preset or approved garment references')
        instruction = ('Only change the clothing to '+WARDROBE[spec['outfit']]+'.') if not refs else 'Use every garment reference only for clothing; ignore its face, body and background.'
        instruction += ' Keep the same face, makeup, hairstyle, skin tone, body shape, pose, expression, camera angle, lighting, microphone, props and background.'
    elif op=='person':
        if len(refs)!=1 or refs[0]['role']!='person':raise ValueError('person needs one approved synthetic identity reference, not Vary Person')
        instruction = 'Replace the person with the identity and clothes from Image 2 only. Ignore its background. Match the original pose, position, silhouette, scale, camera, perspective and lighting. Preserve all other objects.'
    elif op in ('ui','product'):
        if len(refs)!=1 or refs[0]['role']!='ui':raise ValueError('PersProtect product is an approved service screen; physical packaging forbidden')
        screen = P.quad(spec.get('screen'),(w,h))
        x,y=math.floor(min(p[0] for p in screen)),math.floor(min(p[1] for p in screen))
        screen_delta=[[x,y,math.ceil(max(p[0] for p in screen))-x+1,math.ceil(max(p[1] for p in screen))-y+1]]
        if delta and delta!=screen_delta:raise ValueError('UI delta must equal screen bounds')
        delta=screen_delta
        for box in spec.get('occlusions',[]):P.rect(box,(w,h))
        P.check_screen_locks(screen,protected,spec.get('occlusions',[]))
        P.rect(spec.get('ui_box'),(w,h))
        ui_item,_,ui_path=resolve(refs[0]['source'])
        ui_text = copy_blocks(ui_item)
        copy_gate(dict(ui_item,prompt=''),ui_item)
        refs[0]['expected_text']=' '.join(ui_text.values())
        # The screen itself, not a product package or phone, is the service.
        instruction = 'Place the approved service screen pixels into the existing screen quadrilateral, preserving all foreground occlusions. No physical packaging or generated interface.'
    else:
        if refs:raise ValueError('references are not permitted for this operation')
        instruction = {'replace-text':'Replace only the specified text blocks.',
                       'replace-phrase':'Replace the selected occurrences only; all other words stay identical.',
                       'localize':'Precise localization only, no redesign. Use only the approved target copy; do not translate or improvise.',
                       'resize':'Recompose the approved creative for the target aspect ratio. Do not stretch or crop the banner. Keep every text block and CTA complete and readable.',
                       'upscale':'Resample the source pixels; no new or recovered details.'}[op]
    size = [w,h];ratio=parent['ratio']
    if op=='resize':
        from static_ratios import dims,check
        ratio = spec.get('ratio');size=list(dims(ratio))
        if ratio not in ('1:1','4:5','9:16','16:9'):raise ValueError('lesson-9 resize uses 1:1,4:5,9:16,16:9')
        if executor=='local' and not descriptor.get('batch'):raise ValueError('local resize requires an approved template source; arbitrary image needs generative recomposition')
        check('chatgpt_imagegen' if executor=='chatgpt' else 'local_chromium',ratio)
        if executor=='higgsfield':
            facts=read_json(HERE/'HIGGSFIELD-FACTS-2026-10-08.json')['L1.25_image_edit_ratio']
            if ratio not in facts.get(model,{}).get('aspect_ratios',[]):raise ValueError('target ratio unsupported by captured model schema')
    if op=='upscale':
        size=spec.get('size')
        if not isinstance(size,list) or len(size)!=2 or any(type(n) is not int for n in size) or not (size[0]>w and size[1]>h) or size[0]*h!=size[1]*w or size[0]*size[1]>20_000_000:
            raise ValueError('upscale requires larger proportional dimensions <=20M pixels; no restoration claim')
    if op in ('upscale','resize'):
        boxes = {key:[round(v*size[i%2]/(w,h)[i%2]) for i,v in enumerate(box)] for key,box in boxes.items()}
    blocks = {key:dict(text=text,box=boxes[key]) for key,text in target.items()}
    if op in ('ui','product'):
        blocks['UI']=dict(text=refs[0]['expected_text'],box=spec['ui_box'])
    final_text_gate([b['text'] for key,b in blocks.items() if key!='CTA'],[blocks['CTA']['text']] if 'CTA' in blocks else [])
    for block in blocks.values():P.rect(block['box'],size)
    annotation = None
    if original_op=='annotate':
        annotation = dict(box=P.rect(spec.get('annotation_box'),(w,h)),operation=op)
        P.annotate(P.read(path),annotation['box'],op)
    prompt = ('Use Image 1 as the exact approved BASE image, not as inspiration. '+instruction+
              ' Keep the same positions, font style, weight, case, alignment, colours, spacing and line structure of unchanged text. '
              'Do not add any text, labels, disclosures or objects. Preserve everything outside the allowed delta.\n')
    if original_op=='annotate':prompt+='The last image is factory annotation of Image 1, not a style reference. Execute only the typed change below. Remove the coloured frame and instruction completely.\n'
    if op=='replace-phrase':prompt+='Replace ['+spec['old']+'] to ['+spec['new']+f'] in {spec["block"]}; occurrence policy: {spec["occurrence"]}.\n'
    if op=='localize':prompt+='Target language: '+spec['language']+'.\n'
    prompt+='EXACT FINAL COPY\n'+'\n'.join(key+': '+json.dumps(value,ensure_ascii=False) for key,value in target.items())
    prompt+='\nALLOWED DELTA '+json.dumps(delta)+'\nPROTECTED REGIONS '+', '.join(k+'='+json.dumps(v) for k,v in protected.items())+'\nTARGET SIZE '+json.dumps(size)
    if refs:prompt+='\nREFERENCE ROLES '+', '.join(r['role'] for r in refs)
    contract = dict(operation=original_op,effective_operation=op,spec=original_spec,
                    executor=executor,model=model,source=descriptor,source_file=str(path.resolve()),source_size=[w,h],
                    refs=refs,copy=cp,copy_approval=entry['copy_approval'],prompt=prompt,ratio=ratio,size=size,blocks=blocks,
                    delta=delta,protected=protected,pixel_tolerance=tolerance,changed_fraction=fraction,
                    annotation=annotation,edit_depth=depth,new_details=False if op=='upscale' else None)
    # Keep the caller's unmerged annotation spec for deterministic recompilation.
    return contract


def attachment_paths(contract):
    return [contract['source_file']]+[r['path'] for r in contract['refs']]


def validate_item(item):
    c = item['static_edit']
    parent,_,_ = resolve(c['source'])
    expected = compile_edit(parent,c['source'],c['spec'],c['executor'],c['model'])
    if c!=expected:raise ValueError('edit contract changed; re-plan and review')
    expected_model={'local':'local_edit','chatgpt':'chatgpt_imagegen','higgsfield':c['model']}[c['executor']]
    if item.get('model')!=expected_model:raise ValueError('edit executor/model changed')
    # The existing static loader adds this exact ratio in memory before sending.
    allowed_params=({'aspect_ratio':c['ratio']},) if c['executor']=='higgsfield' else ({},{'aspect_ratio':c['ratio']})
    if item.get('params') not in allowed_params:raise ValueError('typed edit params changed')
    if item.get('source')!=c['source']:raise ValueError('edit source descriptor changed')
    if not item.get('lesson_adapter') and (item.get('source_id')!=c['source']['id'] or
            item.get('parent_id')!=c['source']['id'] or item.get('source_sha256')!=c['source']['sha256']):
        raise ValueError('edit lineage changed')
    for key in ('copy','prompt','ratio','copy_approval','edit_depth'):
        if item.get(key)!=c[key]:raise ValueError('edit '+key+' differs from compiled contract')
    if c['executor']=='higgsfield' and item.get('lesson_adapter'):
        if item.get('media')!={'image_references':attachment_paths(c)}:raise ValueError('edit reference order/content changed')
    elif c['executor']=='chatgpt':
        refs=item.get('refs',[])
        expected_shas=[c['source']['sha256']]+[r['source']['sha256'] for r in c['refs']]
        expected_roles=['layout']+['identity' if r['role']=='person' else 'layout' for r in c['refs']]
        if c['annotation']:
            annotated=P.annotate(P.read(c['source_file']),c['annotation']['box'],c['annotation']['operation'])
            import refs as R
            if len(refs)!=len(expected_shas)+1 or P.read(R.checked_path(R.record(refs[-1]['id'])))!=annotated:
                raise ValueError('factory annotation changed or missing')
            expected_shas.append(refs[-1]['sha256'])
            expected_roles.append('layout')
        if [r['sha256'] for r in refs]!=expected_shas:raise ValueError('edit must pass exact A and typed references, in order')
        if [r['role'] for r in refs]!=expected_roles:raise ValueError('edit attachment roles changed')
    if not item.get('lesson_adapter'):
        s=item.get('effective_snapshot') or {}
        if s!=dict(copy=c['copy'],ratio=c['ratio'],refs=item.get('refs',[]),edit_prompt=c['prompt'],static_edit=digest(c)):
            raise ValueError('edit copy/snapshot mismatch')
    return c


def flags(item):
    try:
        validate_item(item)
        return []
    except (ValueError,OSError,KeyError,TypeError):
        return ['static_edit_contract']


@command
def plan(iid,spec,out,state,executor='chatgpt',model=None,source_batch=None,request_review=None):
    from lessons_static import save_items
    parent,_,path,descriptor=source(iid,out,state,source_batch)
    from comparisons import is_comparison
    if is_comparison(parent):
        raise ValueError('L11.39 partial: edit пока не сохраняет парный контракт сцен и две подписи; для текста используйте comparison plan --plate')
    c=compile_edit(parent,descriptor,spec,executor,model)
    if executor=='higgsfield':
        if descriptor.get('batch'):raise ValueError('HF template materialization is not connected; use local resize')
        from lesson_models import image_edit
        return image_edit(iid,model,c['prompt'],out,state,out,state,request_review=request_review,edit_contract=c)
    refs=[]
    if executor=='chatgpt':
        import refs as R
        paths=attachment_paths(c)
        if c['annotation']:
            annotation=P.annotate(P.read(path),c['annotation']['box'],c['annotation']['operation'])
            dest=Path(out)/'edit-annotations'/(digest(c)+'.png')
            P.write(dest,annotation);paths.append(str(dest.resolve()))
        for i,file in enumerate(paths):
            role='identity' if i and i<=len(c['refs']) and c['refs'][i-1]['role']=='person' else 'layout'
            rec=R.add(file,[role],'own:approved-edit:'+iid)
            if role not in rec['allowed_roles']:raise ValueError('existing reference role differs; human set-roles required')
            refs.append(dict(id=rec['id'],path=rec['path'],sha256=rec['sha256'],role=role))
    # Do not inherit stale result, approval, snapshot, or renderer-specific defaults.
    it={key:deepcopy(parent.get(key)) for key in ('angle','format','persona','style','hook_id')}
    it.update(kind='static_edit',model='chatgpt_imagegen' if executor=='chatgpt' else 'local_edit',
              copy=c['copy'],textless=not bool(c['copy']),copy_approval=c['copy_approval'],prompt=c['prompt'],ratio=c['ratio'],
              hook=c['copy'].get('hook',''),params={},est_credits=0,risk_flags=[],refs=refs,
              source_id=iid,source_sha256=descriptor['sha256'],parent_id=iid,edit_depth=c['edit_depth'],
              static_edit=c,source=descriptor,origin=dict(source='own:edit:'+iid),
              effective_snapshot=dict(copy=c['copy'],ratio=c['ratio'],refs=refs,edit_prompt=c['prompt'],static_edit=digest(c)))
    batch=save_items([it],out,state,'static_edit')
    return dict(batch,path=str(Path(out)/batch['batch_id']/'batch.json'))


def _item(bdir):
    batch=read_json(Path(bdir)/'batch.json')
    if not batch or len(batch.get('items',[]))!=1 or not batch['items'][0].get('static_edit'):
        raise ValueError('one typed edit batch required')
    item=batch['items'][0]
    validate_item(item)
    return batch,item


def template_render(contract,dest,rasterizer=None):
    """Rerender the approved template at new dimensions, using its approved plate."""
    from static_format_render import html_document
    parent,_,_=resolve(contract['source'])
    item=deepcopy(parent);item['ratio']=contract['ratio'];item['effective_snapshot']['ratio']=contract['ratio']
    bdir=Path(contract['source']['batch'])
    old_qa=read_json(bdir/'stills/qa.json')[parent['id']]
    plate=old_qa.get('source') or {}
    if plate and sha(plate['path'])!=plate['sha256']:raise ValueError('template plate changed')
    doc=html_document(item,plate.get('path'))
    dest.with_suffix('.html').write_text(doc,encoding='utf-8')
    if rasterizer:layout=rasterizer(item,dest,doc)
    else:
        from anim_render import ChromiumStates
        with ChromiumStates(dest.parent,check_music=False) as browser:
            page=browser.browser.new_page()
            try:
                page.set_viewport_size(dict(zip(('width','height'),contract['size'])))
                page.set_content(doc)
                layout=page.evaluate('()=>window.formatMeasure()')
                page.screenshot(path=str(dest))
            finally:page.close()
    if layout.get('overflow',True):raise ValueError('resized template overflows/overlaps; result blocked')
    blocks={}
    names={'hook':'HEADLINE','body':'SUB','cta':'CTA','brand':'FOOTER'}
    for el in layout.get('elements',[]):
        key=names.get(el.get('role'))
        if key in contract['blocks']:
            if el.get('outside') or el.get('overflow') or el.get('font_px',0)<12:raise ValueError('resized text is clipped or unreadable')
            x,y,w,h=el['box']
            box=[math.floor(x),math.floor(y),math.ceil(x+w)-math.floor(x),math.ceil(y+h)-math.floor(y)]
            P.rect(box,contract['size'])
            blocks[key]=dict(text=contract['blocks'][key]['text'],box=box)
    if set(blocks)!=set(contract['blocks']):raise ValueError('template renderer did not measure all text blocks')
    return dict(layout=layout,blocks=blocks,spec_sha256=digest(contract),media_sha256=sha(dest))


def local_pixels(c):
    # Recheck current bytes before reusing deterministic work, including UI input.
    key=(digest(c),sha(c['source_file']),tuple(sha(r['path']) for r in c['refs']))
    def calculate():
        w,h,pixels=_local_pixels(c)
        return w,h,bytes(pixels)
    w,h,pixels=remember('edit-render',key,calculate)
    return w,h,bytearray(pixels)


def _local_pixels(c):
    base=P.read(c['source_file'])
    op=c['effective_operation']
    if op=='upscale':return P.resample(base,c['size'])
    if op in ('ui','product'):
        return P.project(base,P.read(c['refs'][0]['path']),c['spec']['screen'],c['spec'].get('occlusions',[]))
    raise ValueError('operation does not have a pixel-only local renderer')


def ingest_local(bdir,state,path):
    """Use the ordinary journal/ingest path, without a send or inherited verdict."""
    import jobs as J
    from outputs import cmd_ingest
    bdir,state=Path(bdir),Path(state)
    result_state(bdir,state)
    batch,it=_item(bdir)
    path=Path(path)
    if not path.resolve().is_relative_to(bdir.resolve()):raise ValueError('result outside batch')
    with state_lock(bdir):
        journal=J.load_jobs(bdir,batch)
        previous=journal['jobs'].get('0',{})
        native=path.relative_to(bdir).as_posix();hash_=sha(path)
        if previous.get('job_id'):
            if previous.get('native_sha256')!=hash_ or previous.get('native_path')!=native:raise ValueError('local result changed; create a new edit')
        else:
            _,aid=J.register_attempt(journal,[0],J.evidence_map(batch,{},None))
            if not aid:raise ValueError('local journal is not retryable')
            row=dict(index=0,job_id=digest(it)[:32],status='completed',url='external://local-edit/'+hash_,
                     native_path=native,native_sha256=hash_)
            J.merge_rows(journal,[row],{0},for_attempt=aid)
            journal['jobs']['0'].update(native_path=native,native_sha256=hash_)
            J.save_jobs(bdir,journal,{0});write_json(bdir/'results.json',[row])
    a=argparse.Namespace(batch=str(bdir),state=str(state),out=str(bdir.parent),results=None,no_download=True)
    from static_edit_composite import required, apply
    if required(it['static_edit']):apply(bdir,state)
    if cmd_ingest(a):raise ValueError('edit ingest failed')
    return path


@command
def execute(bdir,state,confirm_images=None,rasterizer=None):
    bdir=Path(bdir);batch,it=_item(bdir);c=it['static_edit']
    if c['executor']=='higgsfield':raise ValueError('use vif.py submit with request-review, fresh quote and --confirm-credits; then wait/fetch')
    result_state(bdir,state)
    if c['executor']=='chatgpt':
        from executors.chatgpt_codex import submit_batch
        import jobs as J
        report=submit_batch(bdir,state,confirm_images=confirm_images)
        args=argparse.Namespace(batch=str(bdir),state=str(state),out=str(bdir.parent),results=None,no_download=True)
        if J.cmd_results(args):raise ValueError('executor results unavailable; inspect status, do not resend')
        from static_edit_composite import required, apply
        if required(c):apply(bdir,state)
        from outputs import cmd_ingest
        if cmd_ingest(args):raise ValueError('executor ingest failed')
        return report
    if confirm_images is not None:raise ValueError('local edits consume no image quota')
    dest=bdir/'img'/(it['id']+'.png');dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.exists():
        if c['effective_operation']=='resize':
            layout=template_render(c,dest,rasterizer)
            write_json(bdir/'edit-layout.json',layout)
        else:P.write(dest,local_pixels(c))
    ingest_local(bdir,state,dest)
    return dict(path=str(dest),credits=0,new_details=c['new_details'])


def artifact(bdir,state,it):
    import jobs
    from outputs import bound_artifact
    batch=read_json(Path(bdir)/'batch.json')
    result_state(bdir,state)
    rec=load_registry(Path(state))['items'].get(it['id'],{})
    return bound_artifact(batch,Path(bdir),rec,jobs.load_jobs(Path(bdir),batch)['jobs'].get('0',{}),read_json(Path(bdir)/'results.json'))


@command
def qa(bdir,state,engine=None):
    from textcheck import ocr_structured
    from static_edit_qa import compare, text_blocks
    bdir=Path(bdir);_,it=_item(bdir);c=it['static_edit']
    path,hash_=artifact(bdir,state,it)
    engine=engine or (lambda file:ocr_structured(file,language=c['spec'].get('language','en-US')))
    expected=None;checked=deepcopy(c)
    if c['executor']=='local':
        if c['effective_operation']=='resize':
            layout=read_json(bdir/'edit-layout.json',{})
            if layout.get('media_sha256')!=hash_ or layout.get('spec_sha256')!=digest(c) or layout.get('layout',{}).get('overflow',True):raise ValueError('template layout missing/stale')
            checked['blocks']=layout['blocks']
            expected=P.read(path)  # pixels bound to measured deterministic render
        else:expected=local_pixels(c)
    from static_edit_composite import required, evidence
    composite_check=evidence(bdir,it,path) if required(c) else None
    result=compare(P.read(c['source_file']),P.read(path),checked,engine(path),expected,composite_check)
    parent,_,_=resolve(c['source'])
    if not copy_blocks(parent,allow_empty=True):
        result['checks']['source_text']=text_blocks({},engine(Path(c['source_file'])),c['source_size'])
    if c['effective_operation'] in ('ui','product'):
        ui=Path(c['refs'][0]['path']);uw,uh,_=P.read(ui)
        ui_check=text_blocks({'UI':dict(text=c['refs'][0]['expected_text'],box=[0,0,uw,uh])},engine(ui),(uw,uh))
        result['checks']['ui_source']=ui_check
    statuses=[v['status'] for v in result['checks'].values()]
    result['status']='FAIL' if 'FAIL' in statuses else 'UNVERIFIED' if 'UNVERIFIED' in statuses else 'PASS'
    result.update(spec_sha256=digest(it),media_sha256=hash_,source_sha256=c['source']['sha256'],
                  result_state=str(result_state(bdir,state)),checked_at=now_iso())
    write_json(bdir/'edit-qa.json',result)
    # Generic tools see fresh text evidence; edit gate below still owns strict QA.
    with state_lock(Path(state)):
        reg=load_registry(Path(state));rec=reg['items'][it['id']]
        rec['text_check']=dict(status=result['checks']['text']['status'].lower(),
                               ocr_lines=result['checks']['text'].get('ocr_lines',[]),engine='edit-spatial')
        write_json(Path(state)/'registry.json',reg)
    return result


def result_state(bdir,state=None):
    bound=read_json(Path(bdir)/'batch.json',{}).get('result_state')
    if not bound:raise ValueError('edit result registry binding missing; re-plan/materialize B')
    bound=Path(bound).resolve()
    if state is not None and Path(state).resolve()!=bound:raise ValueError('wrong result registry for B')
    return bound


def qa_gate(item,bdir,state=None):
    """All mechanical checks must pass; clothing/identity still need human review."""
    bdir=Path(bdir);_,planned=_item(bdir)
    if item.get('static_edit')!=planned['static_edit'] or item.get('copy')!=planned['copy']:raise ValueError('registry edit differs from plan')
    state=result_state(bdir,state)
    path,hash_=artifact(bdir,state,planned)
    q=read_json(bdir/'edit-qa.json',{})
    from static_edit_composite import required, evidence
    if required(planned['static_edit']):
        current=evidence(bdir,planned,path)
        if current.get('status')!='PASS' or q.get('checks',{}).get('composite')!=current:
            raise ValueError('вклейка не выполнена: composite missing, failed or stale')
    if (q.get('status') not in ('PASS','UNVERIFIED') or q.get('spec_sha256')!=digest(planned) or
            q.get('media_sha256')!=hash_ or q.get('result_state')!=str(state) or not q.get('checks') or
            any(v.get('status')!='PASS' and not (k=='visual' and v.get('status')=='UNVERIFIED') for k,v in q['checks'].items())):
        raise ValueError('edit QA is missing, failed or stale')
    return path,hash_,planned


def decision(item,bdir,file_sha256,reviewer,evidence,state=None):
    human(reviewer,evidence)
    path,hash_,planned=qa_gate(item,bdir,state)
    if file_sha256!=hash_:raise ValueError('human decision SHA differs from B')
    return dict(reviewer=reviewer,evidence=evidence,at=now_iso(),
                spec_sha256=digest(planned),file_sha256=hash_)


class PendingHumanReview(ValueError):
    """Mechanical QA passed, but this B has no human decision yet."""


def gate(item,bdir,state=None):
    """Used by ordinary ready/export too: no --all-verified or legacy bypass."""
    path,hash_,planned=qa_gate(item,bdir,state)
    rec=load_registry(result_state(bdir,state))['items'].get(planned['id'],{})
    review=rec.get('edit_human') or {}
    if 'verdict' in item and any(item.get(k)!=rec.get(k) for k in
            ('edit_human','verdict','verdict_job','verdict_reviewer','verdict_reason','verdict_file_sha256')):
        raise ValueError('edit decision differs from current registry')
    if not any(rec.get(k) for k in
               ('edit_human','verdict','verdict_job','verdict_reviewer','verdict_reason','verdict_file_sha256')):
        raise PendingHumanReview('human decision required')
    human(review.get('reviewer'),review.get('evidence'),existing=True)
    if (rec.get('verdict')!='approve' or rec.get('verdict_job')!=rec.get('job_id') or
            rec.get('verdict_file_sha256')!=hash_ or review.get('file_sha256')!=hash_ or
            review.get('spec_sha256')!=digest(planned) or
            rec.get('verdict_reviewer')!=review['reviewer'] or rec.get('verdict_reason')!=review['evidence']):
        raise ValueError('current human approval bound to B and edit specification required')
    return path


@command
def verdict(bdir,state,value,reviewer,evidence):
    human(reviewer,evidence)
    if value not in ('approve','reject','rework'):raise ValueError('invalid verdict')
    _,it=_item(bdir)
    result_state(bdir,state)
    if value=='approve':qa_gate(it,bdir,state)
    from outputs import cmd_verdict
    args=argparse.Namespace(batch=str(bdir),out=str(Path(bdir).parent),state=str(state),id=it['id'],v=value,
                            reason=evidence,reviewer=reviewer)
    code=cmd_verdict(args)
    if code:raise ValueError('ordinary human verdict failed')
    return load_registry(Path(state))['items'][it['id']].get('edit_human')


@command
def export(bdir,state):
    _,it=_item(bdir);gate(it,bdir,state)
    from export import cmd_export
    args=argparse.Namespace(batch=str(bdir),out=str(Path(bdir).parent),state=str(state),all_verified=False,zip=False)
    if cmd_export(args):raise ValueError('no approved edit ready for export')
    return str(Path(bdir)/'export')


def approve_copy(file,reviewer,evidence):
    human(reviewer,evidence)
    if reviewer!='max':raise ValueError('copy approval requires max')
    draft=read_json(Path(file))
    if draft.get('sha256')!=digest(draft.get('copy')):raise ValueError('draft copy SHA changed')
    result=dict(draft,status='approved',reviewer=reviewer,evidence=evidence)
    from copy_bank import approved_fragments
    approved_fragments(result)
    copy_gate(dict(copy=result['copy'],copy_approval=result,prompt=''))
    write_json(Path(file),result)
    return result


def validate_ui_facts(facts):
    required={'product','kind','screen_state','funnel','captured_at','first_screen_sha256'}
    if not isinstance(facts,dict) or set(facts)!=required or facts.get('product')!='PersProtect' or facts.get('kind')!='service_screen':
        raise ValueError('UI must be a PersProtect service screen, never a physical SKU/mock packaging')
    if any(not isinstance(facts[k],str) or not facts[k].strip() for k in required):raise ValueError('UI state, funnel and capture date must be known')
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}(?:T[^\s]+)?',facts['captured_at']) or not re.fullmatch('[0-9a-f]{64}',facts['first_screen_sha256']):
        raise ValueError('dated UI capture and actual first-screen SHA required; unknown first screen blocks use')


def approve_asset(iid,out,state,facts,reviewer,evidence):
    human(reviewer,evidence)
    if reviewer!='max':raise ValueError('UI state approval requires max')
    _,_,_,desc=source(iid,out,state)
    validate_ui_facts(facts)
    result=dict(role='ui',source=desc,facts=facts,reviewer=reviewer,evidence=evidence,at=now_iso())
    with state_lock(Path(state)):
        path=Path(state)/'static-edit-assets.json';data=read_json(path,{})
        data[iid]=result;write_json(path,data)
    return result


def cmd(a):
    try:
        action=a.edit_action
        if action=='plan':
            result=plan(a.from_id,read_json(Path(a.file)),a.out,a.state,a.executor,a.model,a.source_batch,
                        read_json(Path(a.request_review)) if a.request_review else None)
        elif action=='run':
            import meaning as MEANING  # Max 06.11.2026: правка креатива тоже только по карточке смысла со ссылками на досье
            MEANING.send_gate(a.batch,getattr(a,'meaning',''),getattr(a,'no_meaning',''),geo=getattr(a,'geo',None))
            result=execute(a.batch,a.state,a.confirm_images)
        elif action=='composite':
            from static_edit_composite import apply
            result=apply(a.batch,a.state)
        elif action=='qa':
            result=qa(a.batch,a.state)
            print(json.dumps(result,ensure_ascii=False,indent=1));return 0 if result['status']=='PASS' else 3
        elif action=='verdict':result=verdict(a.batch,a.state,a.v,a.reviewer,a.evidence)
        elif action=='export':result=export(a.batch,a.state)
        elif action=='copy-draft':
            cp=read_json(Path(a.file))
            result=dict(copy=cp,language=a.language,sha256=digest(cp),status='draft')
            write_json(Path(a.dest),result)
        elif action=='asset-review':result=approve_asset(a.from_id,a.out,a.state,read_json(Path(a.file)),a.reviewer,a.evidence)
        else:result=approve_copy(a.file,a.reviewer,a.evidence)
        print(json.dumps(result,ensure_ascii=False,indent=1));return 0
    except (ValueError,OSError,KeyError,TypeError,StopIteration,TimeoutError) as exc:
        print(str(exc),file=sys.stderr);return 3


def register(sp,common):
    p=sp.add_parser('edit',help='typed edits of own approved static A to separately reviewed B')
    sub=p.add_subparsers(dest='edit_action',required=True)
    for name in ('plan','run','composite','qa','verdict','export','copy-draft','copy-approve','asset-review'):
        a=sub.add_parser(name,help='static edit '+name);common(a);a.set_defaults(fn=cmd)
        if name=='plan':
            a.add_argument('--from',dest='from_id',required=True,help='current approved factory creative ID')
            a.add_argument('--file',required=True,help='typed edit JSON, including exact text-block rectangles')
            a.add_argument('--executor',choices=('local','chatgpt','higgsfield'),default='chatgpt',help='existing image executor or deterministic local operations')
            a.add_argument('--model',choices=('nano_banana_2','nano_banana_pro'),help='captured HF image-edit model')
            a.add_argument('--source-batch',help='approved factory template batch for local recomposition')
            a.add_argument('--request-review',help='Max-reviewed exact HF request-preview JSON; never copy approval')
        if name in ('run','composite','qa','verdict','export'):a.add_argument('--batch',required=True,help='typed edit batch directory')
        if name=='run':a.add_argument('--confirm-images',type=int,help='exact image count, only after explicit user consent; ChatGPT subscription')
        if name=='run':
            a.add_argument('--meaning',default='',help='карточка смысла со ссылками на досье (factory.py meaning check); без неё новая правка не отправляется')
            a.add_argument('--no-meaning',default='',help='осознанный обход проверки смысла: причина пишется в meaning.json партии')
            a.add_argument('--geo',default='',help='страна аудитории, например US или AU,CA,GB: обещание удаления только для US')
        if name=='verdict':a.add_argument('--v',choices=('approve','reject','rework'),required=True,help='human verdict on B, independent of A')
        if name in ('verdict','copy-approve','asset-review'):
            a.add_argument('--reviewer',required=True,help='human reviewer (max for copy)')
            a.add_argument('--evidence',required=True,help='actual words authorizing this decision')
        if name in ('copy-draft','copy-approve'):a.add_argument('--file',required=True,help='copy JSON or SHA-bound draft')
        if name=='asset-review':
            a.add_argument('--from',dest='from_id',required=True,help='approved own UI creative ID')
            a.add_argument('--file',required=True,help='actual UI state, funnel, capture date and first-screen SHA facts JSON')
        if name=='copy-draft':
            a.add_argument('--language',required=True,help='target language code')
            a.add_argument('--dest',required=True,help='draft JSON path; draft does not permit generation')
