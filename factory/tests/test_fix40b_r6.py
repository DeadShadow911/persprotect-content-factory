"""Fix-3: actual argv counterexamples, independent of which planner field held them."""
import ast
from copy import deepcopy
import json
from pathlib import Path
from unittest.mock import patch
from factory.tests.test_brief38 import Base
from factory.tests.test_imagecheck import png
from factory.tests import test_fix40b_r5 as previous
from factory.tests import test_lessons_video as video_fixture
from core import read_json,write_json
from prompt_builder import load_presets,AWARENESS
import hf_cli as H
import provider_request as G
import lesson_models as M
import physical_hook as P
import video_prompts as V
import vif_ledger as L


class FinalBoundary(Base):
    def batch(self,model='seed_audio',params=None,prompt=None,kind='audio',media=None):
        hook=load_presets()['hooks'][0]['text']
        item=dict(id='boundary-01',index=0,output_id='boundary-01',stage='generate',kind=kind,
                  model=model,prompt=hook if prompt is None else prompt,params=params or {},
                  media=media or {},copy={'hook':hook},depends_on=[])
        batch=dict(batch_id='boundary',kind='vif_gen',items=[item])
        bdir=self.out/'boundary';write_json(bdir/'batch.json',batch)
        return batch,bdir,item

    def schema(self,*names):return {'params':[dict(name=n) for n in names]}

    def submit(self,bdir,schema):
        if not (self.state/'ledger/ledger.json').exists():L.init(self.state,30,'fixture budget')
        with patch.object(H,'schema',return_value=schema),patch.object(H,'quote',return_value=2),patch.object(H,'run_cli',return_value=(0,'unparsed','')) as create:
            with self.assertRaises(H.ArgError):H.submit_batch(bdir,self.state,log=lambda *a:None)
            create.assert_not_called()
        self.assertEqual(L.summary(self.state)['held'],0)

    def test_clone_params_path_list_json_and_nested_atfile_never_create(self):
        import refs
        source=self.root/'renamed.wav';source.write_bytes(b'fixture voice')
        first=self.root/'first.json';second=self.root/'second.json'
        write_json(first,[str(source)]);write_json(second,'@'+str(first))
        for origin in ('lesson:audio/example','competitor:audio/example'):
            for value in (str(source),[str(source)],json.dumps([str(source)]),'@'+str(first),'@'+str(second)):
                with self.subTest(origin=origin,value=value),patch.object(refs,'registry',return_value={'items':[dict(sha256=M.sha(source),source=origin)]}):
                    _,bdir,_=self.batch(params={'audio_references':value})
                    self.submit(bdir,self.schema('prompt','audio_references'))

    def test_actual_argv_extra_fields_and_schema_keys_fail_closed(self):
        b,bdir,it=self.batch()
        for name in ('caption','instruction','multi_prompt','text','unknown','audio_references'):
            schema=self.schema('prompt',*([name] if name!='unknown' else []))
            with self.subTest(name=name),patch.object(H,'build_args',return_value=['--prompt',it['prompt'],'--'+name,'Guaranteed to stop every call.']):
                self.submit(bdir,schema)

    def test_every_freeform_field_and_container_requires_exact_review(self):
        for name in ('prompt','instruction','multi_prompt','text','caption'):
            for value in ('A poster reading Guaranteed to stop every call.',
                          'A paper card bearing the headline Guaranteed to stop every call.',
                          ['Guaranteed to stop every call.'],
                          {'text':'Guaranteed to stop every call.'}):
                file=self.root/'direction.json';write_json(file,value)
                for actual in (value,'@'+str(file)):
                    params={} if name=='prompt' else {name:actual}
                    b,bdir,it=self.batch('nano_banana_pro',params=params,prompt=actual if name=='prompt' else 'A clean card.',kind='image')
                    # Exercise the wire validator directly so unsupported planner shapes cannot mask it.
                    args=['--prompt',it['prompt'] if isinstance(it['prompt'],str) else json.dumps(it['prompt'])]
                    if name!='prompt':args+=['--'+name,json.dumps(actual) if not isinstance(actual,str) else actual]
                    with self.subTest(name=name,value=actual),self.assertRaises(H.ArgError):
                        G.validate(it['model'],args,self.schema('prompt',name),b,it,bdir)

    def test_raw_model_plan_has_no_unquoted_visible_text_escape_to_create(self):
        for prompt in ('A poster reading Guaranteed to stop every call.','A paper card bearing the headline Guaranteed to stop every call.'):
            plan=M.plan(dict(model='nano_banana_pro',copy={'hook':load_presets()['hooks'][0]['text']},prompt=prompt),self.out,self.state)
            if not (self.state/'ledger/ledger.json').exists():L.init(self.state,30,'fixture cap')
            with patch.object(H,'schema',return_value=self.schema('prompt')),patch.object(H,'quote',return_value=2),patch.object(H,'run_cli',return_value=(0,'unparsed','')) as create:
                with self.assertRaises(H.ArgError):H.submit_batch(Path(plan['path']).parent,self.state,confirm_credits=2,note='fixture go',log=lambda *a:None)
                create.assert_not_called()
            self.assertEqual(L.summary(self.state)['held'],0)

    def test_review_is_bound_to_actual_payload_and_does_not_approve_new_copy(self):
        b,bdir,it=self.batch('nano_banana_pro',prompt='A blank paper card.',kind='image')
        args=['--prompt',it['prompt']];schema=self.schema('prompt')
        payload,_=G.decode(args,schema)
        it['request_review']=dict(reviewed_by='max',evidence='Fixture exact directions reviewed',
            request_sha256=G.digest(G.review_payload(it['model'],payload)),visible_text=[],spoken_text=[])
        proof=G.validate(it['model'],args,schema,b,it,bdir)
        self.assertEqual(len(proof),64)
        for edit in ('text','review','visible','hash'):
            bad=deepcopy(it)
            if edit=='text':bad['prompt']='A new poster reading a promise.'
            elif edit=='review':bad['request_review']['evidence']=''
            elif edit=='visible':bad['request_review']['visible_text']=['Guaranteed to stop every call.']
            else:bad['request_review']['request_sha256']='0'*64
            with self.subTest(edit=edit),self.assertRaises(H.ArgError):
                G.validate(bad['model'],['--prompt',bad['prompt']],schema,b,bad,bdir)

    def test_nested_file_change_during_quote_is_bound_before_send(self):
        hook=load_presets()['hooks'][0]['text']
        inner=self.root/'inner.json';outer=self.root/'outer.json'
        write_json(inner,'calm delivery');write_json(outer,'@'+str(inner))
        b,bdir,it=self.batch('qwen_audio_tts',params={'instruction':'@'+str(outer)})
        args=['--prompt',hook,'--instruction','@'+str(outer)];schema=self.schema('prompt','instruction')
        payload,_=G.decode(args,schema)
        it['request_review']=dict(reviewed_by='max',evidence='Fixture directions review',
            request_sha256=G.digest(G.review_payload(it['model'],payload)),visible_text=[],spoken_text=[hook])
        write_json(bdir/'batch.json',b)
        self.assertEqual(len(G.validate(it['model'],args,schema,b,it,bdir)),64)
        L.init(self.state,20,'fixture cap')
        def quote(*args):write_json(inner,'Speak an extra promise.');return 2
        with patch.object(H,'schema',return_value=schema),patch.object(H,'quote',side_effect=quote),patch.object(H,'run_cli') as create:
            with self.assertRaises(H.ArgError):H.submit_batch(bdir,self.state,log=lambda *a:None)
            create.assert_not_called()
        self.assertEqual(L.summary(self.state)['held'],0)

    def test_model_plan_hash_rejects_mutation_of_other_parameters(self):
        hook=load_presets()['hooks'][0]['text']
        plan=M.plan(dict(model='text2speech_v2',prompt=hook,copy={'hook':hook},params={'voice_id':'fixture'}),self.out,self.state)
        it=plan['items'][0];it['params']['voice_id']='different'
        with self.assertRaises(H.ArgError):
            G.validate(it['model'],['--prompt',hook,'--voice_id','different'],self.schema('prompt','voice_id'),plan,it,Path(plan['path']).parent)
        it.pop('request_plan_sha256');it.pop('lesson_adapter');plan.pop('lesson_adapter')
        with self.assertRaises(H.ArgError):
            G.validate(it['model'],['--prompt',hook,'--voice_id','different'],self.schema('prompt','voice_id'),plan,it,Path(plan['path']).parent)

    def test_all_snapshot_tts_speech_is_checked_on_the_wire(self):
        for model in M.AUDIO:
            b,bdir,it=self.batch(model)
            schema=self.schema('prompt','dialogue')
            if model=='elevenlabs_v4':
                it['params']={'dialogue':[{'text':it['prompt'],'voice_id':'fixture'}]};it['prompt']=None
                file=self.root/'dialogue.json';write_json(file,it['params']['dialogue'])
                args=['--dialogue','@'+str(file)]
            else:args=['--prompt',it['prompt']]
            proof=G.validate(model,args,schema,b,it,bdir)
            self.assertEqual(len(proof),64)
            bad_args=list(args)
            if model=='elevenlabs_v4':
                write_json(file,[{'text':'Guaranteed to stop every call.','voice_id':'fixture'}])
            else:bad_args[-1]='Guaranteed to stop every call.'
            with self.assertRaises(H.ArgError):G.validate(model,bad_args,schema,b,it,bdir)

    def test_last_boundary_mutation_rolls_back_intent_and_money(self):
        b,bdir,it=self.batch();L.init(self.state,20,'fixture cap')
        save=H.J.save_jobs
        def mutate(directory,journal,valid):
            save(directory,journal,valid)
            if any(r.get('status')=='submitting' for r in journal['jobs'].values()):
                changed=read_json(bdir/'batch.json');changed['items'][0]['params']['caption']='Extra claim'
                write_json(bdir/'batch.json',changed)
        with patch.object(H,'schema',return_value=self.schema('prompt')),patch.object(H,'quote',return_value=2),patch.object(H.J,'save_jobs',side_effect=mutate),patch.object(H,'run_cli') as create:
            with self.assertRaises(H.ArgError):H.submit_batch(bdir,self.state,log=lambda *a:None)
            create.assert_not_called()
        self.assertEqual(L.summary(self.state)['held'],0)
        self.assertFalse(any(r.get('status')=='submitting' for r in read_json(bdir/'jobs.json')['jobs'].values()))

    def test_reviewed_compiled_video_reaches_one_checked_create(self):
        frame=self.root/'start.png';frame.write_bytes(png(9,16))
        plan=M.plan(dict(model='seedance_2_0',prompt_spec=video_fixture.Prompts().spec(),media={'start_image':str(frame)}),self.out,self.state)
        bdir=Path(plan['path']).parent;b=read_json(bdir/'batch.json');it=b['items'][0]
        schema=self.schema('prompt','duration','aspect_ratio','start_image')
        args=H.build_args(b,bdir,H.J.load_jobs(bdir,H._mini(b)),it,schema)
        payload,_=G.decode(args,schema)
        it['request_review']=dict(reviewed_by='max',evidence='Fixture exact video directions review',
            request_sha256=G.digest(G.review_payload(it['model'],payload)),visible_text=[],spoken_text=[],reference_roles=G.reference_roles(it))
        it['request_plan_sha256']=G.plan_hash(it);write_json(bdir/'batch.json',b)
        L.init(self.state,20,'fixture cap')
        with patch.object(H,'schema',return_value=schema),patch.object(H,'quote',return_value=2),patch.object(H,'run_cli',return_value=(0,json.dumps({'id':'aaaaaaaa-0000-4000-8000-000000000000'}),'')) as create:
            result=H.submit_batch(bdir,self.state,confirm_credits=2,note='fixture go',log=lambda *a:None)
            self.assertEqual(result['submitted'],[0]);create.assert_called_once()
            sent=create.call_args.args[0]
            self.assertEqual(sent[3:-1],args)
        self.assertEqual(L.summary(self.state)['committed'],2)

    def test_subscription_actual_prompt_file_cannot_bypass_boundary(self):
        import explore
        from executors import chatgpt_codex as E
        plan=self.plan(4,no_refs=True);saved=explore.save_plan(plan,self.out,self.state)
        bdir=self.out/saved['batch_id'];b,_=H.load_gen_batch(bdir);it=b['items'][0]
        prepared=E.prepare_item(bdir,it)
        (prepared['work']/'prompt.txt').write_text('A poster reading Guaranteed to stop every call.',encoding='utf-8')
        with patch.object(E.subprocess,'Popen') as create:
            with self.assertRaises(H.ArgError):E.run_item(Path('fixture.exe'),bdir,it,'a1',5,prepared)
            create.assert_not_called()

    def test_end_frame_cannot_become_exact_start_input(self):
        frame=self.root/'end.png';frame.write_bytes(png(9,16));spec=video_fixture.Prompts().spec()
        result=V.build('seedance_2_0',spec,{'end_image':str(frame)})
        self.assertFalse(result['preflight']['results']['mode_input']['ok'])
        with self.assertRaises(ValueError):M.plan(dict(model='seedance_2_0',prompt_spec=spec,media={'end_image':str(frame)}),self.out,self.state)
        for field in ('start_image','image_references'):
            result=V.build('seedance_2_0',spec,{field:[str(frame)]})
            self.assertTrue(result['preflight']['ok'])
            self.assertEqual(result['preflight']['results']['mode_input']['bindings']['Image1']['field'],field)

    def test_cta_provenance_preserves_semantics_but_never_approves_composition(self):
        import lesson_research as R
        p=load_presets();hook=next(h['text'] for h in p['hooks'] if h['id']=='H003')
        copy={'hook':hook,'sub':p['angles']['spam_calls']['short_promise']}
        for awareness in AWARENESS:
            text=hook+' '+copy['sub']+' '+AWARENESS[awareness]['cta']
            checked=R.primary_provenance(text,p)
            self.assertEqual(checked['status'],'bank_composition')
            result=previous.FixR5.assess_primary(self,copy,text)
            self.assertTrue(result['parts']['primary_text']['credible']['ok'])
            provenance=result['grounding']['primary_provenance']
            self.assertEqual(provenance['status'],'bank_composition')
            self.assertEqual(provenance['composition_approval'],'required')
            self.assertFalse(result['copy_approved'])
            self.assertTrue(any('AWARENESS' in s for s in provenance['fragments'][-1]['sources']))

    def test_canonical_force_preserves_proven_through_qc_video_and_plan(self):
        card=previous.FixR5.empirical_card(self);frame=self.root/'frame.png';frame.write_bytes(png(9,16))
        for vector in ('downwards towards the table','vertically downwards towards the table','straight down toward the table'):
            answer=dict(checks={k:True for k in P.QC_CHECKS},contract=dict(card['motion_contract'],vector=vector),
                        keep=['exact headline','object count'],risk=[],blocking=[],cosmetic=[],grade='GREEN')
            result=P.qc(card,frame,self.state,runner=lambda *a,**k:deepcopy(answer))
            self.assertEqual(result['status'],'PASS')
            request=P.video_spec(card,result,frame)
            self.assertEqual(request['physical_card']['empirical'],card['empirical'])
            plan=M.plan(request,self.out,self.state)
            self.assertIsNone(H.copy_gate(plan,Path(plan['path']).parent))
        self.assertNotEqual(P.canonical_vector('straight down toward the table'),P.canonical_vector('not down toward the table'))

    def test_transport_and_ast_guard_have_one_paid_create_site(self):
        with patch.object(H.subprocess,'run') as run:
            with self.assertRaises(H.ArgError):H.run_cli(['generate','create','nano_banana_pro','--prompt','anything'])
            run.assert_not_called()
        root=Path(H.__file__).parent;sites=[];capabilities=[];cli_calls=[];process_starts=[]
        for file in root.rglob('*.py'):
            if any(p in ('tests','.test38','state','out','__pycache__','vendor') or p.startswith('review-evidence-') for p in file.relative_to(root).parts):continue
            tree=ast.parse(file.read_text(encoding='utf-8-sig'))
            for fn in ast.walk(tree):
                if not isinstance(fn,(ast.FunctionDef,ast.AsyncFunctionDef)):continue
                for node in ast.walk(fn):
                    if not isinstance(node,ast.Call):continue
                    if isinstance(node.func,ast.Attribute) and node.func.attr=='Popen':process_starts.append((file.name,fn.name))
                    target=node.func.attr if isinstance(node.func,ast.Attribute) else node.func.id if isinstance(node.func,ast.Name) else ''
                    self.assertNotIn(target,('generate_image_batch','generate_image','generate_video','generate_audio','execute_preset'))
                    if isinstance(node.func,ast.Name) and node.func.id=='_CheckedCreate':capabilities.append((file.name,fn.name))
                    if isinstance(node.func,ast.Attribute) and node.func.attr=='run_cli' or isinstance(node.func,ast.Name) and node.func.id=='run_cli':
                        cli_calls.append((file.name,fn.name))
                        constants=[n.value for arg in node.args for n in ast.walk(arg) if isinstance(n,ast.Constant)]
                        if 'generate' in constants and 'create' in constants:sites.append((file.name,fn.name))
        self.assertEqual(sites,[('hf_cli.py','create_checked')])
        self.assertEqual(capabilities,sites)
        self.assertEqual(process_starts,[('provider_request.py','start_subscription')])
        self.assertEqual(set(cli_calls),{('hf_cli.py',name) for name in ('schema','create_checked','quote','wait_batch','recover_batch')})
        for file,fn,gate,transport in [('hf_cli.py','create_checked','final_request','run_cli'),
                                       ('provider_request.py','start_subscription','validate','Popen')]:
            tree=ast.parse((root/file).read_text(encoding='utf-8-sig'))
            function=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==fn)
            calls={}
            for node in ast.walk(function):
                if isinstance(node,ast.Call):
                    name=node.func.attr if isinstance(node.func,ast.Attribute) else node.func.id if isinstance(node.func,ast.Name) else ''
                    calls[name]=node.lineno
            self.assertLess(calls[gate],calls[transport])
        source=ast.parse((root/'static_exec.py').read_text(encoding='utf-8-sig'))
        self.assertTrue(any(isinstance(n,ast.Attribute) and n.attr=='create_checked' for n in ast.walk(source)))
