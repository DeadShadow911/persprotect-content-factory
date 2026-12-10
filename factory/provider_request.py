"""Final provider boundary. Inspect the actual wire request, never a chosen source field.

JSON and @files are recursively expanded before schema/copy/media checks. Unknown
free-form directions need a human review of the exact request; regex extraction
is only an additional diagnostic, never proof that arbitrary prose has no copy.
"""
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import re
from functools import lru_cache

MEDIA = {'start_image':'Image', 'end_image':'Image', 'image_references':'Image',
         'audio_references':'Audio', 'video_references':'Video'}
SCALARS = {'duration','aspect_ratio','resolution','quality','seed','batch_size','mode',
           'sound','generate_audio','multi_shots','voice_type','voice_id','language',
           'format','sample_rate','volume','speech_rate','pitch_rate','loudness_rate',
           'variant','stability','similarity_boost','background_source','cfg_scale','image_size'}
NUMERIC = {'duration','seed','batch_size','sample_rate','volume','speech_rate','pitch_rate',
           'loudness_rate','stability','similarity_boost','cfg_scale'}
BOOLEANS = {'sound','generate_audio','multi_shots'}


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,
                                    separators=(',',':'),allow_nan=False).encode()).hexdigest()


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@lru_cache(maxsize=128)
def decoded_media(path,sha,kind):
    from video_prompts import validate_media
    return validate_media(path,kind) and file_sha(path)==sha


def expand(value, files=None, stack=(), depth=0):
    """A bounded, non-lossy parse, including nested JSON and nested @files."""
    if depth > 16:raise ValueError('provider request nesting limit')
    files = files if files is not None else {}
    if isinstance(value,str):
        if value.startswith('@'):
            path=Path(value[1:]).resolve()
            if path in stack:raise ValueError('cyclic provider @file')
            raw=path.read_bytes()
            files[str(path)]=hashlib.sha256(raw).hexdigest()
            text=raw.decode('utf-8-sig')
            try:value=json.loads(text)
            except ValueError:value=text
            return expand(value,files,(*stack,path),depth+1)
        if value[:1] in ('[','{','"'):
            try:parsed=json.loads(value)
            except ValueError:pass
            else:return expand(parsed,files,stack,depth+1)
        return value
    if isinstance(value,list):return [expand(v,files,stack,depth+1) for v in value]
    if isinstance(value,dict):
        if any(not isinstance(k,str) for k in value):raise ValueError('non-string request key')
        return {k:expand(v,files,stack,depth+1) for k,v in value.items()}
    if value is None or type(value) in (bool,int,float):
        if isinstance(value,float) and not math.isfinite(value):raise ValueError('non-finite request number')
        return value
    raise ValueError('unsupported provider value')


def type_names(contract):
    """The CLI writes a union as `object|null`; a list of types means the same."""
    typ=contract.get('type')
    return [] if not typ else [str(t) for t in typ] if isinstance(typ,list) else str(typ).split('|')


def schema_node(value, contract, field):
    """Validate the same contract at every depth; bool is never a JSON number."""
    valid={'string':isinstance(value,str),'integer':type(value) is int,
           'number':type(value) in (int,float),'boolean':type(value) is bool,
           'array':isinstance(value,list),'object':isinstance(value,dict),'null':value is None}
    typ=type_names(contract)
    if typ and not any(valid.get(t,False) for t in typ):
        raise ValueError('provider type mismatch: '+field)
    if contract.get('enum') and not any(type(value) is type(v) and value==v for v in contract['enum']):
        raise ValueError('provider enum mismatch: '+field)
    if type(value) in (int,float):
        if not math.isfinite(value):raise ValueError('non-finite provider parameter')
        for key,op in [('minimum',lambda x,y:x<y),('maximum',lambda x,y:x>y),
                       ('exclusiveMinimum',lambda x,y:x<=y),('exclusiveMaximum',lambda x,y:x>=y)]:
            if key in contract and op(value,contract[key]):raise ValueError('provider range mismatch: '+field)
    if isinstance(value,(str,list)):
        low,high=('minLength','maxLength') if isinstance(value,str) else ('minItems','maxItems')
        if len(value)<contract.get(low,0) or len(value)>contract.get(high,math.inf):raise ValueError('provider length mismatch: '+field)
    if isinstance(value,list):
        child=contract.get('items',{})
        if field=='dialogue' and not child:
            child={'type':'object','required':['text'],'properties':{k:{'type':'string'} for k in ('text','voice_id','voice_type')}}
        for n,row in enumerate(value):schema_node(row,child,field+'['+str(n)+']')
    elif isinstance(value,dict):
        properties=contract.get('properties',{})
        if set(value)-set(properties):raise ValueError('unknown nested provider key: '+field)
        required=contract.get('required',[])
        if isinstance(required,list) and set(required)-set(value):raise ValueError('missing required provider key: '+field)
        for key,child in properties.items():
            if child.get('required') is True and key not in value:raise ValueError('missing required provider key: '+field+'.'+key)
        for key,row in value.items():schema_node(row,properties[key],field+'.'+key)


def decode(args, schema):
    names={p['name']:p for p in schema.get('params',[])}
    if not names:raise ValueError('verified local model schema required')
    if len(args)%2:raise ValueError('provider argv must contain flag/value pairs')
    payload={};files={}
    for flag,value in zip(args[::2],args[1::2]):
        if not isinstance(flag,str) or not re.fullmatch(r'--[a-z][a-z0-9_-]*',flag):raise ValueError('invalid provider flag')
        name=flag[2:].replace('-','_')
        if name not in names:raise ValueError('unknown provider key: '+name)
        value=expand(value,files)
        if name in MEDIA:
            payload.setdefault(name,[]).extend(value if isinstance(value,list) else [value])
        else:
            if name in payload:raise ValueError('duplicate provider key: '+name)
            # Only scalar parameters have numeric/bool coercion, never copy or ids.
            if name in NUMERIC|BOOLEANS and names[name].get('type') != 'string' and isinstance(value,str):
                try:parsed=json.loads(value)
                except ValueError:pass
                else:
                    if type(parsed) in (bool,int,float):value=parsed
            payload[name]=value
    for name,contract in names.items():
        if contract.get('required') and name not in payload:raise ValueError('missing required provider key: '+name)
        if name not in payload:continue
        value=payload[name]
        if name in NUMERIC and contract.get('type') != 'string' and type(value) not in (int,float):raise ValueError('numeric provider field required: '+name)
        if name in ('start_image','end_image') and len(value)!=1:raise ValueError('one frame required: '+name)
        # A single frame is one local file on the command line; the CLI uploads it and builds the object the schema
        # names (live seedance_2_0 schema: start_image is `object|null`; a free `generate cost` with --start-image <file>
        # answered 27 credits on 10.10.2026). So the argv value is checked as one file reference, not as that object.
        # Whatever else such a contract constrains (an enum, properties) describes the uploaded object and cannot be
        # checked on a path: a frame contract with any constraint beyond its type is refused, not skipped.
        if name in ('start_image','end_image') and 'object' in type_names(contract):
            if set(contract)-{'name','type','default','required','description'}:raise ValueError('unsupported schema constraint on a frame: '+name)
            if not isinstance(value[0],str) or not value[0].strip():raise ValueError('one frame file required: '+name)
            continue
        typed=value[0] if name in MEDIA and contract.get('type')=='string' and len(value)==1 else value
        schema_node(typed,contract,name)
    return payload,files


def normalize_args(args,schema,bdir,item_id):
    """Give the CLI a single expansion layer. Quote and create see identical argv.

The CLI is not assumed to recursively expand @files or JSON string wrappers.
Structured parameters remain documented @JSON files; media lists become repeated flags.
"""
    from core import write_json
    payload,_=decode(args,schema);result=[]
    for key,value in payload.items():
        if key in MEDIA:
            for ref in value:
                if not isinstance(ref,str):raise ValueError('media must be a flat path/id list')
                result+=['--'+key.replace('_','-'),ref]
        else:
            if isinstance(value,(dict,list)):
                path=Path(bdir)/'args'/(item_id+'.'+key+'.'+digest(value)[:16]+'.json')
                write_json(path,value);value='@'+str(path)
            elif isinstance(value,bool):value='true' if value else 'false'
            result+=['--'+key,str(value)]
    return result


def local_media(value,batch,bdir):
    """Resolve only verified local lineage. A remote id alone does not prove origin."""
    if not isinstance(value,str):raise ValueError('media must be a path or a locally bound media id')
    path=Path(value)
    from core import read_json
    import hf_cli as H
    import jobs
    journal=jobs.load_jobs(Path(bdir),H._mini(batch))
    info=read_json(Path(bdir)/'media.json',{}) or {}
    for item in batch.get('items',[]):
        record=info.get(str(item['index'])) or {}
        if record.get('job_id')==value or (record.get('path') and (Path(bdir)/record['path']).resolve()==path.resolve()):
            return H.verify_source(Path(bdir),item,record,journal)
    if path.is_file():return path.resolve()
    raise ValueError('media has no verified local provenance: '+value)


def reference_roles(item,payload=None):
    roles={r['id']:r['role'] for r in (item.get('prompt_spec') or {}).get('references',[])}
    roles.update({'Image'+str(i):r['role'] for i,r in enumerate(item.get('refs',[]),1)})
    from video_prompts import media_bindings
    values=payload if payload is not None else dict(item.get('params') or {},**(item.get('media') or {}))
    aliases=media_bindings({k:v for k,v in values.items() if k in MEDIA})
    explicit=item.get('reference_roles')
    if explicit is not None:
        if (not isinstance(explicit,dict) or set(explicit)!=set(aliases) or
                any(role not in {'identity','style','layout','motion','sound','camera'} for role in explicit.values()) or
                any(alias in roles and roles[alias]!=role for alias,role in explicit.items())):
            raise ValueError('explicit reference roles do not match bound media')
        roles.update(explicit)
    for alias in aliases:roles.setdefault(alias,'identity')
    return roles


def identity_directions(payload):
    from lint import strings
    # Negative identity constraints in fixed compilers do not request copying a face.
    prose=' '.join(v for _,v in strings({k:v for k,v in payload.items() if k not in MEDIA},''))
    # Remove only authored negative identity phrases, never the rest of an
    # arbitrary clause ("no watermark, match the exact face" is positive reuse).
    prose=re.sub(r'\bdo not copy the face or identity\b|\bno identity drift\b','',prose,flags=re.I)
    prose=re.sub(r'object identity','',prose,flags=re.I)
    return bool(re.search(r'\bidentity\b|(?:same|exact) (?:face|person|voice)|(?:match|preserv\w*|copy|replicat\w*) (?:the |this |that |their )?(?:face|person|likeness|voice)\b',prose,re.I))


def media_check(payload,item,batch,bdir):
    """Every media field is hashed; every identity role uses the SHA origin gate."""
    import refs
    from core import read_json
    from video_prompts import media_bindings,validate_media
    media={name:values for name,values in payload.items() if name in MEDIA}
    roles=reference_roles(item,payload)
    identity_requested=identity_directions(payload)
    if item.get('static_edit'):
        from static_edit import validate_item
        validate_item(item)
        identity_requested=False  # typed base/person/garment roles, all checked by SHA
    # A verified static compiler explicitly scopes its identity sentence to the
    # declared CHARACTER image. Its separate STYLE/LAYOUT image is still usable.
    if media and item.get('effective_snapshot') and payload.get('prompt')==item.get('prompt') and static_prompt(item):
        identity_requested=False
    if item.get('podcast_contract') or item.get('recipe') == 'podcast':
        from podcast_request import validate_item
        validate_item(item, payload)
    if item.get('ugc_contract') or item.get('recipe') == 'ugc_story':
        from ugc_story import validate_item
        validate_item(item, payload)
    bindings=media_bindings(media);result={};resolved={}
    for alias,row in bindings.items():
        field=row['field'];path=local_media(row['path'],batch,bdir)
        sha=file_sha(path)
        result.setdefault(field,[]).append(dict(path=str(path),sha256=sha))
        resolved.setdefault(field,[]).append(str(path))
        # Unclassified refs are identity-capable; a role is never inferred from a filename.
        role='identity' if identity_requested else roles.get(alias,'identity')
        from lesson_speech import TTS_MODELS
        if item['model'] in TTS_MODELS and field=='audio_references':role='identity'
        declaration=None
        if item.get('broll_contract') or item.get('effective_snapshot',{}).get('broll_image'):
            from broll_request import declaration_for
            declaration=declaration_for(item,path)
        if item.get('static_edit'):
            from static_edit import resolve
            c=item['static_edit']
            for desc in [c['source']]+[r['source'] for r in c['refs']]:
                resolve(desc)
                if desc['sha256']==sha:
                    declaration=dict(source='own:approved:'+desc['id'],roles_by='human',allowed_roles=['identity'])
        if item.get('ugc_reference_contract'):
            from ugc_images import paid_declaration
            declaration=paid_declaration(item,path)
        if item.get('ugc_contract'):
            from ugc_refs import declaration_for
            declaration=declaration_for(item['ugc_contract'],path)
        if item.get('podcast_contract'):
            from podcast_request import declaration_for as podcast_declaration
            declaration=podcast_declaration(item,path)
        for record in (read_json(Path(bdir)/'media.json',{}) or {}).values():
            if record.get('sha256')==sha and record.get('identity_approval'):
                declaration=record['identity_approval']
                if declaration.get('sha256')!=sha or not declaration.get('evidence'):raise ValueError('stale source identity approval')
                if declaration.get('reviewer') and (declaration['reviewer']!='max' or declaration.get('job_id')!=record.get('job_id') or record.get('rights')!='own_generated'):
                    raise ValueError('source identity decision no longer matches fetched job')
        if item.get('voice_reference_approval'):
            declaration=item['voice_reference_approval']
            if declaration.get('sha256')!=sha or not declaration.get('evidence'):raise ValueError('stale voice identity approval')
        for source in item.get('reference_sources') or []:
            import hf_cli as H, jobs
            source_dir=Path(source['batch'])
            source_batch,_=H.load_gen_batch(source_dir)
            source_item=source_batch['items'][source['index']]
            source_record=(read_json(source_dir/'media.json',{}) or {}).get(str(source['index'])) or {}
            source_path=H.verify_source(source_dir,source_item,source_record,jobs.load_jobs(source_dir,H._mini(source_batch)))
            decision=source_record.get('identity_approval') or {}
            if (decision.get('reviewer')!='max' or not decision.get('evidence') or
                    decision.get('sha256')!=file_sha(source_path) or decision.get('job_id')!=source_record['job_id']):
                raise ValueError('reference source needs current review-media decision')
            if file_sha(source_path)==sha:declaration=decision
        approval=item.get('reference_approval') or item.get('source')
        if approval:
            from lessons_static import approved_source
            parent,_,_,approved_sha=approved_source(approval['id'],approval['out'],approval['state'])
            if approved_sha!=approval.get('sha256'):raise ValueError('stale reference approval')
            external=str((parent.get('origin') or {}).get('source','')).startswith('external:')
            if sha==approved_sha and not external:
                declaration=dict(source='own:approved:'+approval['id'],roles_by='human',allowed_roles=['identity'])
        if role=='identity':refs.check_file_identity(path,declaration=declaration)
        else:
            # Non-identity lesson references keep their declared role and SHA provenance.
            if role not in {'layout','style','motion','sound','camera'}:raise ValueError('unknown media role')
            if (field in ('audio_references',) and role not in ('sound',) or
                field in ('start_image','end_image','image_references') and role not in ('layout','style','camera')):
                raise ValueError('media role incompatible with API field')
        if not decoded_media(str(path),sha,MEDIA[field]):raise ValueError('undecodable or incompatible media: '+field)
    return resolved,result


def planned_payload(item,batch,bdir,copied_refs=None):
    """Flatten both historical locations; duplicate fields are ambiguous, never last-wins."""
    values=deepcopy(item.get('params') or {})
    if item.get('prompt'):
        if 'prompt' in values:raise ValueError('duplicate planned prompt')
        values['prompt']=item['prompt']
    for name,value in (item.get('media') or {}).items():
        if name in values:raise ValueError('duplicate planned media')
        # @stage is a planner symbol, distinct from a wire @file.
        vals=value if isinstance(value,list) else [value]
        resolved=[]
        for val in vals:
            if isinstance(val,str) and val.startswith('@') and not Path(val[1:]).is_file():
                import hf_cli as H, jobs
                journal=jobs.load_jobs(Path(bdir),H._mini(batch))
                dep=next((i for i in batch['items'] if i['id']==val[1:] or
                          (i.get('output_id')==item.get('output_id') and i.get('stage')==val[1:])),None)
                if dep is None:raise ValueError('unbound media dependency')
                if batch.get('concept_bridge'):
                    from vif_assets import canonical_index
                    dep=batch['items'][canonical_index(batch['items'],dep['index'])]
                val=(journal['jobs'].get(str(dep['index'])) or {}).get('job_id')
            resolved.append(val)
        values[name]=resolved
    if item.get('refs'):
        if copied_refs is None:
            from refs import verify_refs
            paths=verify_refs(item['refs'])
        else:
            # Subscription preparation already copied the exact registered bytes.
            # Recheck registry metadata and the sent copies, never reopen originals
            # after the durable attempt (an original may legitimately be removed).
            from refs import record,check_identity
            if item['model']!='chatgpt_imagegen' or len(copied_refs)!=len(item['refs']):
                raise ValueError('copied reference contract mismatch')
            paths=[]
            for ref,copy in zip(item['refs'],copied_refs):
                rec=record(ref['id'])
                if any(ref.get(k)!=rec[k] for k in ('path','sha256')) or ref['role'] not in rec['allowed_roles']:
                    raise ValueError('copied reference registry mismatch')
                check_identity(rec,ref['role'])
                if file_sha(copy['path'])!=ref['sha256']:raise ValueError('copied reference SHA mismatch')
                paths.append(copy['path'])
        values['image_references']=[str(p) for p in paths]
    return values


def snapshot_binding(item):
    """Bind compiler inputs to the checked copy and ordered reference declarations."""
    s=item.get('effective_snapshot')
    if not s:return
    if s.get('copy')!=item.get('copy'):
        raise ValueError('snapshot copy mismatch')
    inputs=s.get('ordinary_prompt_inputs')
    if inputs and inputs.get('copy')!=item.get('copy'):
        raise ValueError('ordinary snapshot copy mismatch')
    if s.get('refs',[])!=item.get('refs',[]):
        raise ValueError('snapshot refs mismatch (order, SHA or role)')


def static_prompt(item):
    """Bank compiler is the visual-text contract for the existing static routes."""
    if not item.get('effective_snapshot'):return False
    snapshot_binding(item)
    from prompt_builder import load_presets
    import concepts
    from production import check_submission
    from outputs import copy_policy
    p=load_presets()
    from copy_bank import allowed_copy
    allowed_copy(item,p)
    check_submission([item],p['guardrails'])
    flags=concepts.conflict_flags(p,item)+copy_policy(item)
    if flags:raise ValueError('compiled static request changed: '+', '.join(flags))
    from pack import planner
    _,blocks=planner().lint_items([deepcopy(item)],p,False)
    if blocks:raise ValueError('static copy blocked: '+'; '.join(blocks))
    return snapshot_provenance(item,p)


def snapshot_provenance(item,p):
    """Recompilation proves integrity, not authorship. Check each prose-bearing input.

    IDs select local presets; dictionaries copied into snapshots must still equal
    their authored source. Free directions remain on the exact human review path.
    """
    s=item['effective_snapshot']
    if s.get('comparison'):
        from comparisons import provenance
        return provenance(item,p)
    if s.get('broll_image'):
        from broll_refs import validate_image_item
        validate_image_item(item)
        return True
    if item.get('static_edit'):
        from static_edit import validate_item
        validate_item(item)
        return item['static_edit']['executor']=='chatgpt'
    if s.get('surface'):
        from surfaces import provenance
        return provenance(item,p)
    if s.get('diagnostic'):
        from diagnostics import provenance
        return provenance(item,p)
    if s.get('ugc_image'):
        from ugc_images import generation_flags
        return not generation_flags(item)
    if s.get('emotion_hook'):
        from emotion_hook import verify_card as verify_emotion,image_prompt as emotion_prompt
        try:return item.get('prompt')==emotion_prompt(verify_emotion(s['emotion_hook']))
        except (ValueError,KeyError):return False
    if s.get('physical_hook'):
        from physical_hook import verify_card,image_prompt
        c=s['physical_hook']
        try:return image_prompt(c)==image_prompt(verify_card(c))
        except (ValueError,KeyError):return False
    if s.get('edit_prompt'):
        if item.get('kind')!='vary_person':return False
        from lessons_static import person_prompt
        return s['edit_prompt']==person_prompt(item['copy'])
    if s.get('research_direction'):
        from lesson_research import apply
        expected=deepcopy(item);expected['effective_snapshot'].pop('research_direction',None)
        apply({'items':[expected]},p)
        if s['research_direction']!=expected['effective_snapshot'].get('research_direction'):return False
    if s.get('exploration_profile') and s['exploration_profile'] not in p.get('visual_profiles',[]):return False
    if s.get('visual_profile') and s['visual_profile'] not in p.get('brand',{}).get('authored_visual_profiles',{}).values():return False
    for key,allowed in [('ratio',('1:1','4:5','9:16')),('framing',('headshot','half_body','full_body')),
                        ('text_side',('left','right','top','bottom'))]:
        if s.get(key) is not None and s[key] not in allowed:return False
    inputs=s.get('ordinary_prompt_inputs')
    if inputs:
        # Ordinary route freezes preset objects, not a licence to rewrite their prose.
        def nodes(v):
            yield v
            if isinstance(v,dict):
                for x in v.values():yield from nodes(x)
            elif isinstance(v,list):
                for x in v:yield from nodes(x)
        authored=list(nodes(p))
        for key,value in inputs.items():
            if key in ('copy','hook','ratio'):continue  # copy gate + finite ratio above
            if value is not None and value not in authored:return False
    return True


def recipe_prompt(item,output,batch,outputs):
    """Recompile known VIF templates from their bank/script inputs, including legacy plans."""
    if not output:return False
    from vif_recipes import load_recipes
    from vif_plan import stage_jobs,concept_jobs,build_script
    from prompt_builder import load_presets
    from vif_copycheck import require_copy
    lib=load_recipes();p=load_presets()
    stages=[i for i in batch['items'] if i.get('output_id')==output['id']]
    require_copy(output,stages,checked=bool(batch.get('concept_bridge')))
    start=min(i['index'] for i in stages)
    if output.get('effective_snapshot'):
        from vif_audit import audit_outputs
        if audit_outputs(outputs,batch['items'])['conflicts']:raise ValueError('video output compiler binding changed')
        parents=[i for i in batch['items'] if i.get('output_id')==output.get('base_ref')]
        compiled=concept_jobs(lib,output,start,parents)
    else:
        recipe=lib['recipes'][output['recipe']]
        hook=next((h for h in p['hooks'] if h['text']==output['hook'] and h.get('use',True) and h.get('status')!='draft'),None)
        if not hook:raise ValueError('legacy video hook is not bank-authored')
        script=build_script(p,recipe,output['angle'],hook,output.get('persona'),output['awareness'],output['duration_s'])
        if script!=output['script']:raise ValueError('legacy video script differs from bank compiler')
        compiled=stage_jobs(lib,p,recipe,output,start)
    source=next((i for i in compiled if i['id']==item['id']),None)
    if not source or any(source.get(k)!=item.get(k) for k in ('prompt','model','params','media')):
        raise ValueError('video stage differs from bank compiler')
    return True


def review_payload(model,payload):
    """Stable public digest input for a human directions review, not money consent."""
    bound={k:[dict(path=str(Path(v).resolve()),sha256=file_sha(v)) for v in (values if isinstance(values,list) else [values])]
           for k,values in payload.items() if k in MEDIA}
    return dict(model=model,payload=payload,**({'media':bound} if bound else {}))


def review_document(item,payload):
    from textcheck import expected_strings
    contract=review_payload(item['model'],payload)
    if item.get('broll_contract'):
        from broll_request import validate_item
        row=validate_item(item,payload)
        contract['broll_contract_sha256']=digest(item['broll_contract'])
        return dict(contract,request_sha256=digest(contract),reference_roles=reference_roles(item,payload),
                    visible_text=row['visible_text'],spoken_text=[row['speech']] if row['speech'] else [],reviewed_by=None,evidence='')
    if item.get('podcast_contract'):
        from podcast_request import validate_item
        row=validate_item(item,payload)
        return dict(contract,request_sha256=digest(contract),reference_roles=reference_roles(item,payload),
                    visible_text=[],spoken_text=[row['speech']],reviewed_by=None,evidence='')
    if item.get('ugc_contract'):
        from ugc_story import validate_item
        row=validate_item(item,payload)
        return dict(contract,request_sha256=digest(contract),reference_roles=reference_roles(item,payload),
                    visible_text=[],spoken_text=[row['speech']] if row['speech'] else [],reviewed_by=None,evidence='')
    card=item.get('emotion_card')
    if card:
        from emotion_hook import spoken
        return dict(contract,request_sha256=digest(contract),reference_roles=reference_roles(item,payload),
                    visible_text=[],spoken_text=spoken(card),reviewed_by=None,evidence='')
    return dict(contract,request_sha256=digest(contract),reference_roles=reference_roles(item,payload),
                visible_text=list(dict.fromkeys(expected_strings(dict(item,copy=item.get('copy') or {})))),
                spoken_text=[],reviewed_by=None,evidence='')


def plan_hash(item):
    return digest({k:item.get(k) for k in ('model','prompt','params','media','ratio','copy','copy_approval',
                  'speech_script','request_review','prompt_spec','bound_media','reference_approval','voice_reference_approval','reference_sources')}
                  | {k:item[k] for k in ('reference_roles','keyframe_card','emotion_card','emotion_qc','static_edit','ugc_contract','ugc_reference_contract','broll_contract','podcast_contract') if item.get(k) is not None})


def check_text(model,payload,item,output=None,batch=None,outputs=()):
    from lesson_speech import TTS_MODELS,validate
    from lint import strings
    from copy_bank import allowed_copy
    from lesson_models import visible_strings
    from hf_cli import ArgError
    actual=deepcopy(item)
    actual['prompt']=payload.get('prompt')
    actual['params']={k:v for k,v in payload.items() if k!='prompt' and k not in MEDIA}
    actual['media']={}  # identity was checked against the resolved wire media, once
    validate(actual,output)
    bank=allowed_copy(item)
    from physical_hook import paid_keyframe_prompt
    compiled_keyframe=paid_keyframe_prompt(item)
    speech=model in TTS_MODELS
    compiled_video=recipe_prompt(item,output,batch,outputs) if output and batch else False
    # Known scalar fields cannot smuggle lists/JSON/free-form text behind an enum/id.
    for key,value in payload.items():
        if key not in SCALARS:continue
        if isinstance(value,(dict,list)) or value is None:raise ValueError('scalar provider field required: '+key)
        if isinstance(value,str) and not re.fullmatch(r'[A-Za-z0-9_.:+/-]{1,160}',value):
            raise ValueError('non-scalar text in provider metadata: '+key)
    surfaces={k:v for k,v in payload.items() if k not in MEDIA and k not in SCALARS}
    for _,text in strings(surfaces,''):
        try:is_file=Path(text).is_file()
        except (ValueError,OSError):is_file=False
        if is_file:raise ValueError('file in a non-media provider field; specify a schema media role')
    if speech:
        surfaces.pop('prompt',None);surfaces.pop('dialogue',None)
    elif static_prompt(item) or compiled_video or compiled_keyframe:
        if surfaces.get('prompt')!=item['prompt']:raise ValueError('sent static prompt differs from compiler')
        surfaces.pop('prompt',None)
    if not surfaces:return
    review=item.get('request_review') or {}
    if model.startswith('fal:') or item.get('recipe') == 'lesson_avatar':
        from hero_staging import require_clean
        require_clean([item.get('copy'), review.get('visible_text'), review.get('spoken_text'), surfaces])
    reviewed_contract=review_payload(model,payload)
    if item.get('broll_contract'):
        reviewed_contract['broll_contract_sha256']=digest(item['broll_contract'])
    if (review.get('reviewed_by') not in ('max','human') or not review.get('evidence') or
            review.get('request_sha256')!=digest(reviewed_contract) or
            not isinstance(review.get('visible_text'),list) or not isinstance(review.get('spoken_text'),list)):
        raise ArgError('exact request directions need human request_review; bank copy alone does not approve raw prompt/instruction')
    if any(k in payload for k in MEDIA) and review.get('reference_roles')!=reference_roles(item,payload):
        raise ValueError('request review reference roles changed or missing')
    if any(not isinstance(t,str) or t not in bank for t in review['visible_text']):
        raise ValueError('reviewed visual text is neither bank-authored nor exactly Max-approved')
    # A directions review never authorizes extra speech, nor replaces script approval.
    from lesson_speech import spoken_payload
    expected_speech=spoken_payload(actual) if speech else (output or {}).get('script',{}).get('spoken','')
    if item.get('broll_contract') or item.get('recipe') == 'broll':
        from broll_request import validate_item
        row=validate_item(item,payload)
        expected_speech=row['speech']
        if review['reviewed_by']!='max' or review['visible_text']!=row['visible_text']:
            raise ValueError('B-roll needs Max exact request review and exact visible text')
    if item.get('podcast_contract') or item.get('recipe') == 'podcast':
        from podcast_request import validate_item
        expected_speech=validate_item(item,payload)['speech']
        if review['visible_text']:
            raise ValueError('a podcast clip carries no visible text; subtitles are burned in locally')
    if item.get('ugc_contract') or item.get('recipe') == 'ugc_story':
        from ugc_story import validate_item
        expected_speech=validate_item(item,payload)['speech']
        if review['visible_text']:
            raise ValueError('UGC permits no added visible copy/disclosure; approved UI pixels are reference-bound')
    if item.get('emotion_card') or (item.get('prompt_spec') or {}).get('script')=='emotion_v1':
        from emotion_hook import spoken as emotion_spoken,verify_card as verify_emotion
        if not item.get('emotion_card'):raise ValueError('lesson-6 video without its card')
        verify_emotion(item['emotion_card'])
        expected_speech=' '.join(emotion_spoken(item['emotion_card']))
        if review['visible_text']:raise ValueError('a lesson-6 video carries no visible text; captions are burned in locally')
    if ' '.join(' '.join(review['spoken_text']).split())!=' '.join((expected_speech or '').split()):
        raise ValueError('reviewed directions speech differs from approved script')
    for _,text in strings(surfaces,''):
        for candidate in visible_strings(text):
            if candidate not in review['visible_text'] and candidate not in review['spoken_text']:
                raise ValueError('undeclared text in reviewed directions')


def validate(model,args,schema,batch,item,bdir,*,expected=None,copied_refs=None,attempt_id=None):
    """The only final validator, shared by paid CLI and subscription payloads."""
    from hf_cli import ArgError
    from core import read_json
    try:
        if schema.get('job_type',model)!=model:raise ValueError('model/schema mismatch')
        from comparisons import is_comparison, verify_batch
        original_batch = read_json(Path(bdir)/'batch.json', {})
        if batch.get('mode') == 'comparison' or original_batch.get('mode') == 'comparison' or is_comparison(item):
            if original_batch != batch or item not in batch.get('items', []):
                raise ValueError('comparison request differs from saved batch')
            if not all(is_comparison(i) for i in batch.get('items', [])):
                raise ValueError('comparison marker removed')
            verify_batch(batch, batch.get('result_state'))
        snapshot_binding(item)
        if (batch.get('lesson_adapter') or item.get('lesson_adapter') or item.get('prompt_spec') or
                (Path(bdir)/'lesson-request.json').is_file()) and not item.get('request_plan_sha256'):
            raise ValueError('frozen lesson plan hash is required; removing adapter flags does not approve a new plan')
        if item.get('request_plan_sha256') and item['request_plan_sha256']!=plan_hash(item):
            raise ValueError('frozen plan hash changed; re-plan and review')
        payload,files=decode(args,schema)
        original=read_json(Path(bdir)/'lesson-request.json',{}) or {}
        if item.get('broll_contract') or item.get('recipe')=='broll' or original.get('broll_contract'):
            from broll_request import validate_item, validate_attempt
            validate_item(item,payload)
            validate_attempt(item,bdir,attempt_id=attempt_id if expected is not None else None)
        if item.get('ugc_reference_contract') or original.get('ugc_reference_contract'):
            from ugc_images import validate_paid
            validate_paid(item,payload)
        if item.get('podcast_contract') or item.get('recipe')=='podcast' or original.get('podcast_contract'):
            from podcast_request import validate_item as validate_podcast
            validate_podcast(item,payload)
        if (item.get('ugc_contract') or item.get('recipe')=='ugc_story' or original.get('ugc_contract')):
            from ugc_refs import images_only
            from ugc_story import validate_item
            images_only(payload)  # after recursive @file / JSON expansion, before resolving media
            validate_item(item,payload)
        planned=planned_payload(item,batch,bdir,copied_refs)
        flat=[part for k,v in planned.items() for part in ('--'+k,json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list,bool)) else str(v))]
        intended,intended_files=decode(flat,schema)
        # All fields, including media hidden in params, reach exactly the same resolver.
        resolved,media=media_check(payload,item,batch,bdir)
        _,planned_media=media_check(intended,item,batch,bdir)
        if (not item.get('prompt_spec') and not item.get('lesson_adapter') and
                'duration' in intended and 'audio_references' in resolved):
            # Legacy recipes explicitly defer this parameter to fetched voice duration.
            import hf_cli as H
            audio=H.ffprobe(Path(resolved['audio_references'][0]))
            duration=((audio or {}).get('audio') or {}).get('duration')
            if type(duration) not in (int,float) or not math.isfinite(duration) or not 0<duration<=H.MAX_LIPSYNC_S:
                raise ValueError('verified source audio duration required; never clamp')
            intended['duration']=math.ceil(duration)
        for name in MEDIA:
            if name in payload:payload[name]=resolved[name]
        comparable=lambda p:{k:v for k,v in p.items() if k not in MEDIA}
        media_hashes=lambda rows:{k:[v['sha256'] for v in values] for k,values in rows.items()}
        if digest(comparable(payload))!=digest(comparable(intended)) or media_hashes(media)!=media_hashes(planned_media):
            raise ValueError('wire payload differs from planned request')
        if item.get('prompt_spec'):
            from lesson_models import validate_references
            normalized=deepcopy(item);normalized['media']=resolved
            normalized['params']=comparable(payload);normalized['params'].pop('prompt',None)
            normalized['prompt']=payload.get('prompt')
            validate_references(normalized)
        outputs=read_json(Path(bdir)/'outputs.json',[]) or []
        output=next((o for o in outputs if o.get('id')==item.get('output_id')),None)
        check_text(model,payload,item,output,batch,outputs)
        result=digest(dict(model=model,payload=payload,media=media,files=files,planned_files=intended_files,
                           batch=batch,outputs=outputs,schema=schema))
        if expected is not None and result!=expected:raise ValueError('approved request hash changed before send')
        return result
    except (ValueError,OSError,KeyError,TypeError) as exc:
        raise ArgError('final provider gate: '+str(exc)) from exc


def start_fal(transport, *, endpoint, payload, key, schema, batch, item, bdir, expected):
    """The exact sent fal payload is validated at the transport boundary."""
    from fal_provider import argv, checked_batch
    if checked_batch(bdir) != batch or endpoint != batch['endpoint']:
        raise ValueError('fal request changed at transport boundary')
    validate(item['model'], argv(payload), schema, batch, item, bdir, expected=expected)
    return transport(endpoint=endpoint, payload=deepcopy(payload), api_key=key)


def start_subscription(command, *, bdir, item, prepared, **kwargs):
    """One subscription transport site, also used by CP and physical keyframes."""
    import subprocess
    from executors.chatgpt_codex import instruction
    from hf_cli import ArgError,load_gen_batch
    work=prepared['work']
    batch,_=load_gen_batch(Path(bdir))
    current=batch['items'][item['index']]
    # Bind complete actual subprocess argv, including instructions and attachments.
    if current!=prepared['planned_item'] or item!=current:raise ArgError('subscription plan changed before send')
    expected=prepared['command']
    if command!=expected or command[-1]!=instruction(item):raise ArgError('subscription argv changed before send')
    actual=deepcopy(item)
    actual['params']={'aspect_ratio':item['ratio']}
    actual['prompt']=(work/'prompt.txt').read_text(encoding='utf-8')
    if actual['prompt']!=item['prompt']:raise ArgError('subscription prompt file changed before send')
    # Original refs retain role/origin declarations; sent copies must match every SHA.
    for ref,copy in zip(item.get('refs',[]),prepared['copies']):
        if file_sha(copy['path'])!=ref['sha256']:raise ArgError('subscription attachment changed before send')
    args=['--prompt',actual['prompt'],'--aspect_ratio',item['ratio']]
    args += [part for row in prepared['copies'] for part in ('--image-references',row['path'])]
    schema=dict(job_type='chatgpt_imagegen',params=[dict(name=n) for n in ('prompt','aspect_ratio','image_references')])
    # File paths can differ for copied attachments; compare by SHA after replacing planned paths.
    if prepared['copies']:
        actual['media']={'image_references':[r['path'] for r in prepared['copies']]}
    validate('chatgpt_imagegen',args,schema,batch,actual,bdir,copied_refs=prepared['copies'])
    return subprocess.Popen(command,**kwargs)
