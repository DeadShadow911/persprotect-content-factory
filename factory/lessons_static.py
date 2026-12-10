"""Lesson static workflows. Plans are free; critique never supplies a human verdict."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import sys

from core import load_registry, now_iso, read_json, state_lock, write_json
from media_cache import command
HERE=Path(__file__).resolve().parent
import refs as R


def import_lessons(root=HERE, lessons=None, dry=False):
    lessons=Path(lessons or HERE.parent/'AI generation/ai-kreativ-challenge')
    rows=[]
    # Screenshots in lesson 2 are UI instructions, not ad layout references.
    for num,folder,fmt in [(1,'images','character_text'),(3,'files','info_grid'),(3,'homework','info_grid')]:
        page=lessons/f'urok-{num}'/('homework/concepts.md' if folder=='homework' else 'lesson.md')
        if not page.is_file(): continue
        text=page.read_text(encoding='utf-8')
        for path in sorted((lessons/f'urok-{num}'/folder).glob('*')):
            if path.suffix.lower() not in ('.png','.jpg','.jpeg','.webp'):continue
            # The page, not a guessed filename, establishes the example's role/format.
            if path.name not in text:continue
            prefix=text[:text.index(path.name)]
            if num==1 and (prefix.rfind('Если хотим отредактировать текст')>prefix.rfind('Способ 2') or 'В чем генерить' in prefix):continue
            source='lesson:'+path.relative_to(lessons).as_posix()
            metadata=dict(format='Картинка',direction=f'Урок {num}',lesson_format=fmt,lesson_source=str(page.relative_to(lessons)))
            if dry:
                rows.append(dict(source=source,allowed_roles=['layout','style'],metadata=metadata))
            else:
                rows.append(R.add(path,['layout','style'],source,root=root,metadata=metadata,
                                  note='Layout/style only; never copy text, logos, faces or identities.'))
    return dict(dry=dry,items=rows)


def advice(item):
    routing=read_json(HERE/'presets/model_routing.json')
    task=item.get('model_task') or ('text_heavy' if item.get('text_density') in ('explainer','story') or item.get('format')=='info_grid'
          else 'illustration' if item.get('style') in ('flat_illustration','illustration','cartoon') or item.get('medium')=='illustration'
          else 'native' if item.get('style') in ('flash_lit','dark_dramatic') else 'prompt_adherence')
    if task not in routing['routes']:raise ValueError('unknown model task: '+str(task))
    route=routing['routes'][task]
    return dict(task=task,**route,auto_spend=False,default_model='chatgpt_imagegen',default_credits=0)


def compose_prompt(presets,snapshot):
    from prompt_builder import build_concept_prompt
    original=deepcopy(snapshot);original.pop('compose_method',None)
    original['copy']=original.get('deferred_copy') or {'hook':snapshot['hook']}
    prompt=build_concept_prompt(presets,original)
    prompt=re.sub(r'TEXT OVERLAY:.*?(?=TYPOGRAPHY:)', '', prompt,flags=re.S)
    prompt=re.sub(r'TYPOGRAPHY:.*?(?=QUALITY:|NEGATIVES:)', '',prompt,flags=re.S)
    prompt=re.sub(r'Use a clear .*?paid social ad, not a poster\.', '',prompt)
    prompt=re.sub(r'Place all supplied text.*?(?=QUALITY:)', '',prompt)
    return prompt+' No text anywhere: no letters, captions, labels, logos or watermarks. Keep the full hero inside the frame and reserve the specified empty text zone within the scene.'


def prepare_compose(plan):
    from prompt_builder import load_presets
    for it in plan['items']:
        s=it['effective_snapshot'];s['compose_method']='compose'
        it['deferred_copy']=deepcopy(s['copy']);s['deferred_copy']=deepcopy(s['copy']);s['copy']={};it['copy']={}
        it['method']='compose';it['compose_roi']=deepcopy(s['exploration_profile']['negative_space_roi'])
        it['composition_mode']=s['composition_mode']='controlled'
        it['prompt']=compose_prompt(load_presets(),s)
    plan['method']='compose'
    return plan


def approved_source(iid,out,state):
    import jobs
    from outputs import bound_artifact
    out,state=Path(out),Path(state)
    rec=load_registry(state)['items'].get(iid)
    if not rec or rec.get('verdict')!='approve' or not rec.get('verdict_file_sha256'):
        raise ValueError('source requires human approve with file_sha256')
    bdir=out/rec['batch_id']
    if not bdir.resolve().is_relative_to(out.resolve()):raise ValueError('source batch escapes out')
    batch=read_json(bdir/'batch.json');item=next(i for i in batch['items'] if i['id']==iid)
    journal=jobs.load_jobs(bdir,batch)
    path,sha=bound_artifact(batch,bdir,rec,journal['jobs'].get(str(item['index']),{}),read_json(bdir/'results.json'))
    if sha!=rec['verdict_file_sha256']:raise ValueError('approved source SHA changed')
    from outputs import human_required,ready
    if human_required(item) and not ready(rec,bdir)[0]:raise ValueError('source requires current human SHA approval and QA')
    if item.get('kind')=='external_image':
        from external_images import check_record
        check_record(rec,bdir)
    if path.suffix.lower()!='.png':raise ValueError('approved PNG required')
    return item,rec,path,sha


def save_items(items,out,state,mode,**extra):
    import core
    out,state=Path(out),Path(state)
    with core.numbering_lock(out,state),state_lock(out):
        start=core.next_creative_number(out,load_registry(state),'AIF',state)
        for i,it in enumerate(items):
            it.update(id=f'AIF_{start+i:03d}_v1_{it["ratio"].replace(":","x")}',concept=f'AIF_{start+i:03d}',index=i)
        bid=core.next_batch_id(out,now_iso()[:10].replace('-',''))
        batch=dict(batch_id=bid,created=now_iso(),mode=mode,prefix='AIF',items=items,est_credits=sum(i.get('est_credits') or 0 for i in items),**extra)
        if any(it.get('static_edit') for it in items):batch['result_state']=str(state.resolve())
        core.reserve_numbers(out,items,state);write_json(out/bid/'batch.json',batch)
    return batch


@command
def materialize_edit(batch,bdir,item,media,state):
    """Bridge verified HF edit pixels to ordinary ingest and human verdicts, idempotently."""
    import argparse
    import jobs as J
    import hf_cli
    from imagecheck import verify_image
    from lesson_models import validate,sha
    from outputs import cmd_ingest, bound_artifact
    bdir,state=Path(bdir),Path(state)
    with state_lock(bdir):
        validate(batch)
        journal=J.load_jobs(bdir,hf_cli._mini(batch))
        rec=journal['jobs'].get(str(item['index']),{})
        path=bdir/media['path']
        from imagecheck import read_dimensions
        width,height=read_dimensions(path) or (None,None)
        rw,rh=map(int,item['ratio'].split(':'))
        if not width or not height or abs(width/height-rw/rh)>0.01:raise ValueError('edit dimensions differ from target aspect ratio')
        if (not path.resolve().is_relative_to(bdir.resolve()) or not hf_cli.source_ready(journal,rec)
                or rec['job_id']!=media['job_id'] or sha(path)!=media['sha256']
                or rec.get('media_sha256')!=media['sha256'] or verify_image(path).get('check')!='png-full'
                or not verify_image(path)['ok']):raise ValueError('edit result requires verified current-job PNG')
        marker=bdir/'static-sources.json';entries=read_json(marker,{})
        key=str(item['index']);target=entries.get(key)
        if target and (target['job_id']!=rec['job_id'] or target.get('raw_sha256',target['sha256'])!=media['sha256'] or target['state']!=str(state.resolve())):
            raise ValueError('materialized source changed; cannot overwrite approved pixels')
        if not target:
            source=item['source'];parent,_,_,_=approved_source(source['id'],source['out'],source['state'])
            output=deepcopy(parent)
            output.update(kind='hf_image_edit',model=item['model'],prompt=item['prompt'],params=item['params'],refs=[],
                          ratio=item['ratio'],
                          source_id=source['id'],source_sha256=source['sha256'],parent_id=source['id'],edit_depth=item['edit_depth'],
                          est_credits=0,materialization_credits=0,generation_batch=batch['batch_id'],generation_index=item['index'],
                          generation_est_credits=item['est_credits'],changed={'image_edit':item['prompt']})
            output.pop('method',None)
            output['effective_snapshot'].update(edit_prompt=item['prompt'],edit_depth=item['edit_depth'],refs=[],ratio=item['ratio'])
            if item.get('static_edit'):
                from static_edit import digest
                contract=deepcopy(item['static_edit'])
                output.update(kind='static_edit',static_edit=contract,copy=deepcopy(item['copy']),textless=not bool(item['copy']),copy_approval=item.get('copy_approval'),
                              hook=item['copy'].get('hook',''),source=deepcopy(item['source']),origin=dict(source='own:edit:'+source['id']))
                output['effective_snapshot']=dict(copy=output['copy'],ratio=item['ratio'],refs=[],edit_prompt=item['prompt'],static_edit=digest(contract))
            static=save_items([output],bdir.parent,state,'hf_image_edit',generation_batch=batch['batch_id'])
            target=dict(id=static['items'][0]['id'],batch=str((bdir.parent/static['batch_id']).resolve()),
                        state=str(state.resolve()),job_id=rec['job_id'],sha256=media['sha256'])
            entries[key]=target;write_json(marker,entries)
        destdir=Path(target['batch']);static=read_json(destdir/'batch.json')
        from static_edit_composite import required, apply, pending, evidence, REFRESH
        paste=required(static['items'][0].get('static_edit',{}))
        def finish():
            if paste:
                canonical=destdir/'img'/(target['id']+'.png')
                check=evidence(destdir,static['items'][0],canonical)
                if check.get('reason'):raise ValueError(check['reason'])
                e=read_json(destdir/'edit-composite.json')
                if e['raw_sha256']!=media['sha256']:raise ValueError('composite raw differs from HF source')
                target.update(raw_sha256=e['raw_sha256'],sha256=e['media_sha256'])
                entries[key]=target;write_json(marker,entries)
            return target
        existing=load_registry(state)['items'].get(target['id'])
        if existing:
            if paste and (pending(destdir) or (destdir/REFRESH).exists() or not read_json(destdir/'edit-composite.json')):apply(destdir,state)
            existing=load_registry(state)['items'][target['id']]
            bound_artifact(static,destdir,existing,J.load_jobs(destdir,static)['jobs']['0'],read_json(destdir/'results.json'))
            return finish()
        dest=destdir/'img'/(target['id']+'.png');dest.parent.mkdir(parents=True,exist_ok=True)
        local=J.load_jobs(destdir,static)
        if not local['jobs'].get('0',{}).get('job_id'):
            if dest.exists() and sha(dest)!=media['sha256']:raise ValueError('materialized pixels changed')
            if not dest.exists():dest.write_bytes(path.read_bytes())
            result=dict(index=0,job_id=rec['job_id'],status='completed',url=rec['url'],
                        native_path=dest.relative_to(destdir).as_posix(),native_sha256=media['sha256'])
            _,attempt=J.register_attempt(local,[0],J.evidence_map(static,{},None))
            J.merge_rows(local,[result],{0},for_attempt=attempt)
            local['jobs']['0'].update(native_path=result['native_path'],native_sha256=result['native_sha256'])
            J.save_jobs(destdir,local,{0});write_json(destdir/'results.json',[result])
        if paste:apply(destdir,state)
        args=argparse.Namespace(batch=str(destdir),results=None,state=str(state),out=str(bdir.parent),no_download=True)
        if cmd_ingest(args):raise ValueError('static edit ingest failed')
        return finish()


def person_prompt(copy):
    return ('Vary Person. Image 1 supplies layout only; Image 2 supplies style only. Both show the same approved source. '
            'Change only the hero to a different synthetic adult of the same persona, age range and expression. '
            'Preserve exact text, typography, placement, wardrobe, pose, framing, palette, objects and background. '
            'Do not copy the face or identity. No celebrity likeness. No additional text.\nEXACT COPY\n'+json.dumps(copy,ensure_ascii=False))


def vary_person(iid,out,state,root=HERE):
    item,rec,path,sha=approved_source(iid,out,state)
    depth=rec.get('edit_depth',item.get('edit_depth',0))
    if type(depth) is not int or not 0<=depth<2:raise ValueError('maximum two consecutive image edits')
    if not item.get('persona'):raise ValueError('Vary Person requires a human hero')
    origin=(item.get('origin') or {}).get('source') or 'own:approved:'+iid
    ref=R.add(path,['layout','style'],origin,root=root)
    it=deepcopy(item)
    it.update(source_id=iid,source_sha256=sha,parent_id=iid,edit_depth=depth+1,model='chatgpt_imagegen',params={},est_credits=0,
              refs=[dict(id=ref['id'],path=ref['path'],sha256=ref['sha256'],role=role) for role in ('layout','style')],
              kind='vary_person',changed={'persona':['source','new synthetic adult']},locked=['copy','scene','layout','style','wardrobe'])
    it['prompt']=person_prompt(it['copy'])
    # Freeze explicit edit prompts, with the ordinary snapshot preserved for lineage.
    it['effective_snapshot'].update(refs=deepcopy(it['refs']),edit_prompt=it['prompt'],edit_depth=depth+1)
    return save_items([it],out,state,'vary_person')


def compose(iid,k,out,state,renderer=None):
    from prompt_builder import load_presets,make_copy,check_guardrails
    item,rec,path,sha=approved_source(iid,out,state)
    if item.get('method')!='compose':raise ValueError('compose needs an approved textless compose source')
    if type(k) is not int or not 1<=k<=20:raise ValueError('hooks must be 1..20')
    p=load_presets();hooks=[h for h in p['hooks'] if h['angle']==item['angle'] and h.get('use',True) and h.get('status')!='draft'][:k]
    if len(hooks)!=k:raise ValueError('not enough approved bank hooks')
    rows=[]
    for h in hooks:
        cp=make_copy(p['angles'][item['angle']],h['text'],p['personas'].get(item['persona']),['hook','sub','cta'])
        check_guardrails(cp,h['text'],p['guardrails'],p['angles'][item['angle']].get('proof_points',[]),False)
        for typography in ('sans','serif'):
            rows.append(dict(ratio=item['ratio'],angle=item['angle'],format='character_text',persona=item['persona'],hook=h['text'],hook_id=h['id'],
                             copy=cp,typography=typography,roi=item['compose_roi'],source_id=iid,source_sha256=sha,
                             source_file=str(path.resolve()),visual_review='pending',est_credits=0))
    batch=save_items(rows,out,state,'compose',requires_visual_review=True)
    bdir=Path(out)/batch['batch_id']
    qa=(renderer or render_composed)(bdir,batch)
    write_json(bdir/'compose-manifest.json',dict(batch,qa=qa))
    return batch


def render_composed(bdir,batch):
    from anim_still import compose_batch
    return compose_batch(bdir,batch)


def static_flags(presets,item):
    from prompt_builder import build_concept_prompt
    s=item.get('effective_snapshot') or {}
    bad=[]
    if item.get('model')!='chatgpt_imagegen' or item.get('est_credits')!=0:bad.append('lesson_static_route')
    if item.get('prompt')!=build_concept_prompt(presets,s):bad.append('effective_snapshot_truth')
    if item.get('copy')!=s.get('copy'):bad.append('effective_snapshot_truth')
    if item.get('method')=='compose':
        if item.get('copy') or s.get('compose_method')!='compose' or item.get('compose_roi')!=s.get('exploration_profile',{}).get('negative_space_roi'):bad.append('compose_contract')
    elif not 1<=item.get('edit_depth',0)<=2 or not item.get('source_sha256'):bad.append('edit_lineage')
    return bad


def validate_sources(batch,out,state):
    """Submission-time check: approval and pixels may have changed since planning."""
    if batch.get('mode') == 'comparison' or any(it.get('comparison') for it in batch.get('items', [])):
        from comparisons import verify_batch
        verify_batch(batch, state)
    if any((it.get('effective_snapshot') or {}).get('surface') for it in batch.get('items',[])):
        from surfaces import verify_batch
        verify_batch(batch,state)
    if any((it.get('effective_snapshot') or {}).get('diagnostic') for it in batch.get('items',[])):
        from diagnostics import verify_batch as verify_diagnostic
        verify_diagnostic(batch,state)
    for it in batch['items']:
        if it.get('static_edit'):
            from static_edit import validate_item
            validate_item(it)
        if it.get('kind')!='vary_person':continue
        source,rec,path,sha=approved_source(it['source_id'],out,state)
        if sha!=it['source_sha256'] or it['copy']!=source['copy']:raise ValueError('edit source/copy changed')
        depth=rec.get('edit_depth',source.get('edit_depth',0))+1
        if depth>2 or it.get('edit_depth')!=depth or it['effective_snapshot'].get('edit_depth')!=depth:raise ValueError('edit depth changed')
        expected=('Vary Person. Image 1 supplies layout only; Image 2 supplies style only. Both show the same approved source. '
                  'Change only the hero to a different synthetic adult of the same persona, age range and expression. '
                  'Preserve exact text, typography, placement, wardrobe, pose, framing, palette, objects and background. '
                  'Do not copy the face or identity. No celebrity likeness. No additional text.\nEXACT COPY\n'+json.dumps(source['copy'],ensure_ascii=False))
        if it['prompt']!=expected or any(r['sha256']!=sha for r in it.get('refs',[])) or {r['role'] for r in it['refs']}!={'layout','style'}:raise ValueError('edit prompt/reference changed')


def critic(bdir,state,runner=None):
    from cp_runtime import codex_json,config,digest
    from imagecheck import verify_image
    runner=runner or codex_json
    bdir,state=Path(bdir),Path(state);batch=read_json(bdir/'batch.json');results=[]
    import jobs
    from outputs import bound_artifact
    journal=jobs.load_jobs(bdir,batch)
    for item in batch['items']:
        rec=load_registry(state)['items'].get(item['id'],{})
        if rec.get('status')!='completed' or rec.get('batch_id')!=batch['batch_id']:continue
        path,bound_sha=bound_artifact(batch,bdir,rec,journal['jobs'].get(str(item['index']),{}),read_json(bdir/'results.json'))
        if not path.resolve().is_relative_to(bdir.resolve()) or not verify_image(path)['ok']:raise ValueError('invalid critic image')
        sha=hashlib.sha256(path.read_bytes()).hexdigest()
        from lesson_rubric import rubric,validate_findings
        criteria=rubric(item)
        prompt=('Review all pixels of this ad against its profile. Look for extra/tiny text, hook not first at thumbnail size, '
                'text on face/hands, hand/face artifacts, AI look and profile mismatch. Return JSON {warnings:[specific defects],fix_ru:string,lesson_checks:{lesson_id:boolean},defects:[{criterion:lesson_id,defect:string,observation:pixel location and observation}]}. '
                'This is advisory, never a human verdict.\nPROFILE\n'+json.dumps(item.get('effective_snapshot',{}),ensure_ascii=False))
        prompt+='\nLESSON RUBRIC\n'+json.dumps(criteria,ensure_ascii=False)
        result=runner(prompt,[path],state,model=config()['critic_model'],effort=config().get('critic_effort'))
        if not isinstance(result,dict) or set(result)!={'warnings','fix_ru','lesson_checks','defects'} or not isinstance(result['warnings'],list) or any(not isinstance(s,str) for s in result['warnings']) or not isinstance(result['fix_ru'],str):raise ValueError('invalid critic response')
        validate_findings(result,criteria)
        with state_lock(state):
            registry=load_registry(state);target=registry['items'][item['id']]
            if hashlib.sha256(path.read_bytes()).hexdigest()!=sha or target.get('job_id')!=rec.get('job_id'):raise ValueError('critic image changed')
            result=dict(result,id=item['id'],image_sha256=sha,request_sha256=digest(item),rubric=criteria,advisory=True,checked_at=now_iso())
            target.setdefault('visual_warnings',{})['critic']=result
            write_json(state/'registry.json',registry)
        results.append(result)
    return results


def cmd(a):
    try:
        if a.cmd=='critic':data=critic(a.batch,a.state)
        elif a.cmd=='compose':data=compose(a.from_id,a.hooks,a.out,a.state)
        else:data=vary_person(a.vary_person,a.out,a.state)
        print(json.dumps(data,ensure_ascii=False,indent=1));return 0
    except (ValueError,OSError,KeyError,StopIteration) as exc:
        print(str(exc),file=sys.stderr);return 3


def register(sp,common):
    s=sp.add_parser('compose',help='compose K bank hooks over one approved textless PNG via anim still');common(s)
    s.add_argument('--from',dest='from_id',required=True,help='approved textless creative ID')
    s.add_argument('--hooks',type=int,required=True,help='number of approved bank hooks (each gets two typography variants)');s.set_defaults(fn=cmd)
    s=sp.add_parser('critic',help='advisory vision critique of exploration images');common(s)
    s.add_argument('--batch',required=True,help='batch directory');s.set_defaults(fn=cmd)
