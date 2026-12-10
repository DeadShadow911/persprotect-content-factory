"""Fix-4: r7 counterexamples, including complete official user routes."""
from copy import deepcopy
import json
import io
import unittest
import shutil
import os
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch
from factory.tests.test_brief38 import Base
from factory.tests import test_lessons_statics as statics
from factory.tests import test_vif_preflight_safety as safety
from factory.tests.test_imagecheck import png
from core import read_json, write_json
from prompt_builder import load_presets, build_concept_prompt
import provider_request as G
import hf_cli as H
import lesson_models as M
import physical_hook as P
import vif_ledger as L


class FixR7(Base):
    approved=statics.Statics.approved

    def vcli(self,*args):
        import vif
        out,err=io.StringIO(),io.StringIO()
        with redirect_stdout(out),redirect_stderr(err):
            code=vif.main([*args,'--out',str(self.out),'--state',str(self.state)])
        return code,out.getvalue(),err.getvalue()

    def test_snapshot_free_directions_cannot_reach_subscription(self):
        import explore
        from executors import chatgpt_codex as E
        for field in ('metaphor','emotional_arc','persona_reasoning'):
            plan=self.plan(4,no_refs=True)
            it=plan['items'][0]
            it['effective_snapshot'].setdefault('research_direction',{})[field]='A poster reading Guaranteed to stop every call.'
            it['prompt']=build_concept_prompt(load_presets(),it['effective_snapshot'])
            saved=explore.save_plan(plan,self.out,self.state);bd=self.out/saved['batch_id']
            b,_=H.load_gen_batch(bd);item=b['items'][0]
            self.assertFalse(G.static_prompt(item))
            with self.subTest(field=field),patch.object(E.subprocess,'Popen') as create:
                with self.assertRaises((H.ArgError,ValueError)):
                    prepared=E.prepare_item(bd,item)
                    E.run_item(Path('fixture.exe'),bd,item,'a1',5,prepared)
                self.assertEqual(create.call_count,0)

    def test_style_role_cannot_hide_identity_instruction_even_with_review(self):
        import refs
        frame=self.root/'renamed.png';frame.write_bytes(png(9,16))
        with patch.object(refs,'registry',return_value={'items':[dict(sha256=M.sha(frame),source='lesson:urok-1/face.png')]}):
            for prompt in ('Match the exact face from Image 1, preserving this person.',
                           'No watermark, match the exact face from Image 1.'):
                item=dict(model='nano_banana_pro',refs=[dict(role='style')],prompt=prompt)
                with self.subTest(prompt=prompt),self.assertRaises(ValueError):
                    G.media_check({'prompt':prompt,'image_references':[str(frame)]},item,{'batch_id':'fixture','items':[]},self.root)

    def test_other_snapshot_prose_does_not_inherit_compiler_trust(self):
        from executors import chatgpt_codex as E
        import explore
        for field in ('wardrobe_prompt','lighting','typography','edit_prompt'):
            plan=self.plan(4,no_refs=True);item=plan['items'][0];s=item['effective_snapshot']
            if field=='edit_prompt':s[field]='A poster reading Guaranteed to stop every call.'
            else:s['exploration_profile'][field]='A poster reading Guaranteed to stop every call.'
            item['prompt']=build_concept_prompt(load_presets(),s)
            saved=explore.save_plan(plan,self.out,self.state);bd=self.out/saved['batch_id']
            b,_=H.load_gen_batch(bd);item=b['items'][0]
            with self.subTest(field=field),patch.object(E.subprocess,'Popen') as create:
                with self.assertRaises((H.ArgError,ValueError)):
                    prepared=E.prepare_item(bd,item);E.run_item(Path('fixture.exe'),bd,item,'a1',5,prepared)
                self.assertEqual(create.call_count,0)

    def test_trusted_static_keeps_identity_and_style_sources_separate(self):
        import refs
        with patch.object(refs,'HERE',self.root):
            face=self.root/'own.png';style=self.root/'lesson.png'
            face.write_bytes(png(4,5));style.write_bytes(png(5,6))
            own=refs.add(face,['identity'],'own:fixture Max declaration')
            lesson=refs.add(style,['style'],'lesson:urok-1/style.png')
            item=deepcopy(next(it for it in self.plan(4,no_refs=True)['items'] if it.get('persona')))
            item.update(index=0,refs=refs.resolve([own['id']+':identity',lesson['id']+':style']))
            item['effective_snapshot']['refs']=deepcopy(item['refs'])
            item['prompt']=build_concept_prompt(load_presets(),item['effective_snapshot'])
            item['params']={'aspect_ratio':item['ratio']}
            b=dict(batch_id='mixed-refs',items=[item]);bd=self.out/'mixed-refs';write_json(bd/'batch.json',b)
            schema=dict(params=[dict(name=n) for n in ('prompt','aspect_ratio','image_references')])
            def argv():
                payload=G.planned_payload(item,b,bd)
                return [part for k,v in payload.items() for part in ('--'+k,json.dumps(v) if isinstance(v,list) else v)]
            self.assertEqual(len(G.validate(item['model'],argv(),schema,b,item,bd)),64)
            item['effective_snapshot']['research_direction']['metaphor']='Match the exact face from Image 2, preserving this person.'
            item['prompt']=build_concept_prompt(load_presets(),item['effective_snapshot'])
            with self.assertRaises(H.ArgError):G.validate(item['model'],argv(),schema,b,item,bd)

    def test_direction_target_cannot_hide_second_action_or_negation(self):
        card=P.lock('spam_calls',P.start('spam_calls')['hooks'][0]['id'],'paper_press')
        frame=self.root/'frame.png';frame.write_bytes(png(9,16))
        for vector in ('downward towards the table then upward','downward towards the table and then diagonally left',
                       'downward towards the table without applying any downward force'):
            bad=deepcopy(card);bad['motion_contract']['vector']=vector
            with self.subTest(vector=vector):
                self.assertNotEqual(P.grade(bad)['grade'],'GREEN')
                answer=dict(checks={k:True for k in P.QC_CHECKS},contract=deepcopy(bad['motion_contract']),
                            keep=['exact headline','object count'],risk=[],blocking=[],cosmetic=[],grade='GREEN')
                qc=P.qc(card,frame,self.state,runner=lambda *a,**k:deepcopy(answer))
                self.assertNotEqual(qc['status'],'PASS')
                with self.assertRaises(ValueError):P.video_spec(card,qc,frame)

    def test_nested_schema_type_enum_required_and_bounds_before_create(self):
        hook=load_presets()['hooks'][0]['text'];L.init(self.state,30,'fixture cap')
        contract=dict(type='array',items=dict(type='object',required=['text','voice_id'],properties={
            'text':{'type':'string'},'voice_id':{'type':'string','enum':['fixture']},
            'controls':dict(type='object',required=['rate'],properties={'rate':dict(type='number',minimum=.5,maximum=2)})}))
        schema=dict(params=[dict(name='dialogue',**contract)])
        for row in ({'text':hook,'voice_id':123},{'text':hook,'voice_id':'unknown'},
                    {'text':hook,'voice_id':'fixture','controls':{}},
                    {'text':hook,'voice_id':'fixture','controls':{'rate':3}},
                    {'text':hook,'voice_id':'fixture','controls':{'rate':True}}):
            # Speech accepts only voice/text; nested contract cases are exercised directly too.
            with self.subTest(row=row),self.assertRaises(ValueError):G.decode(['--dialogue',json.dumps([row])],schema)
        item=dict(index=0,id='nested-01',output_id='nested-01',stage='voice',kind='audio',model='elevenlabs_v4',prompt=None,
                  params={'dialogue':[{'text':hook,'voice_id':123}]},media={},copy={'hook':hook},depends_on=[])
        bd=self.out/'nested';write_json(bd/'batch.json',dict(batch_id='nested',kind='vif_gen',items=[item]))
        with patch.object(H,'schema',return_value=schema),patch.object(H,'quote',return_value=2),patch.object(H,'run_cli') as create:
            rep=H.submit_batch(bd,self.state,log=lambda *a:None)
            self.assertEqual(rep['submitted'],[]);self.assertTrue(rep['arg_errors'])
            self.assertEqual(create.call_count,0)
        self.assertEqual(L.summary(self.state)['held'],0)

    def reviewed(self,plan):
        doc=read_json(Path(plan['path']).parent/'request-preview.json')
        doc.update(reviewed_by='max',evidence='Explicit fixture Max review of this payload and references')
        return doc

    def submit(self,plan):
        item=plan['items'][0]
        schema=dict(params=[dict(name=n) for n in ['prompt',*item['params'],*item['media']]])
        if not (self.state/'ledger/ledger.json').exists():L.init(self.state,100,'fixture cap')
        with patch.object(H,'schema',return_value=schema),patch.object(H,'quote',return_value=2),patch.object(H,'run_cli',return_value=(0,json.dumps({'id':'aaaaaaaa-0000-4000-8000-'+plan['batch_id'][-12:]}),'')) as create:
            rep=H.submit_batch(Path(plan['path']).parent,self.state,confirm_credits=2,note='fixture Max go',log=lambda *a:None)
            self.assertEqual(rep['submitted'],[0]);create.assert_called_once()
        return rep

    def test_image_edit_cli_review_reaches_create(self):
        _,_,source=self.approved();iid=source['id']
        args=['image-edit','--from',iid,'--model','nano_banana_2','--instruction','Adjust the lighting',
              '--source-out',str(self.out),'--source-state',str(self.state)]
        code,out,err=(self.cli if args[0]=='zoom' else self.vcli)(*args);self.assertEqual(code,0,err)
        review=self.reviewed(json.loads(out));file=self.root/'review.json';write_json(file,review)
        code,out,err=(self.cli if args[0]=='zoom' else self.vcli)(*args,'--request-review',str(file));self.assertEqual(code,0,err)
        result=self.submit(json.loads(out));self.assertEqual(result['submitted'],[0])

    def test_zoom_subtle_cli_review_reaches_create(self):
        _,_,source=self.approved();iid=source['id']
        args=['zoom','subtle','--from',iid,'--source-out',str(self.out),'--source-state',str(self.state)]
        code,out,err=(self.cli if args[0]=='zoom' else self.vcli)(*args);self.assertEqual(code,0,err)
        file=self.root/'review.json';write_json(file,self.reviewed(json.loads(out)))
        code,out,err=(self.cli if args[0]=='zoom' else self.vcli)(*args,'--request-review',str(file));self.assertEqual(code,0,err)
        result=self.submit(json.loads(out));self.assertEqual(result['submitted'],[0])

    def test_physical_video_cli_review_reaches_create(self):
        card=P.lock('spam_calls',P.start('spam_calls')['hooks'][0]['id'],'paper_press')
        frame=self.root/'frame.png';frame.write_bytes(png(9,16))
        answer=dict(checks={k:True for k in P.QC_CHECKS},contract=deepcopy(card['motion_contract']),keep=['exact headline','object count'],risk=[],blocking=[],cosmetic=[],grade='GREEN')
        qc=P.qc(card,frame,self.state,runner=lambda *a,**k:deepcopy(answer))
        cf=self.root/'card.json';qf=self.root/'qc.json';write_json(cf,card);write_json(qf,qc)
        args=['physical-hook','video','--file',str(cf),'--qc',str(qf),'--image',str(frame)]
        code,out,err=(self.cli if args[0]=='zoom' else self.vcli)(*args);self.assertEqual(code,0,err)
        rf=self.root/'review.json';write_json(rf,self.reviewed(json.loads(out)))
        code,out,err=self.vcli(*args,'--request-review',str(rf));self.assertEqual(code,0,err)
        result=self.submit(json.loads(out));self.assertEqual(result['submitted'],[0])

    def test_revision_set_original_request_reviews_reach_three_creates(self):
        _,_,source=self.approved();iid=source['id'];fixtures=safety.FACTORY/'tests/fixtures/review18/fixtures'
        # Executor-completed fixture jobs; fetch and human review use production commands.
        bd=self.out/'generated-sources'
        batch=dict(batch_id='generated-sources',kind='vif_gen',items=[dict(index=i,id='source-'+str(i),kind=k,model=m,stage='generate',depends_on=[]) for i,k,m in [(0,'video','wan2_7'),(1,'audio','elevenlabs_v4')]])
        write_json(bd/'batch.json',batch);journal=H.J.load_jobs(bd,H._mini(batch))
        for i,ext in [(0,'mp4'),(1,'mp3')]:
            journal['jobs'][str(i)]=dict(status='completed',job_id=f'aaaaaaaa-0000-4000-8000-{i:012d}',url='https://fixture.test/source.'+ext,attempts=[])
        H.J.save_jobs(bd,journal,{0,1})
        def download(url,dest):shutil.copyfile(next(fixtures.glob('*.'+url.rsplit('.',1)[1])),dest)
        with patch.object(H,'ffprobe',return_value={'video':{'duration':1},'audio':{'duration':1}}), patch.object(H,'decodes',return_value=(True,'fixture decode double')):
            self.assertEqual(H.fetch_batch(bd,download=download)['fetched'],2)
            code,out,err=self.vcli('review-media','--batch',str(bd),'--index','0,1','--reviewer','max','--evidence','Fixture Max approves these own files for identity reuse')
            self.assertEqual(code,0,err)
            media=read_json(bd/'media.json')
            spec=dict(source_id=iid,source_out=str(self.out),source_state=str(self.state),video=str(bd/media['0']['path']),voice=str(bd/media['1']['path']),
                      image_instruction='Adjust the lighting',video_instruction='Adjust the lighting',voice_instruction='Adjust the volume',
                      reference_sources={model:[dict(batch=str(bd),index=i)] for model,i in [('kling_video_edit',0),('voice_change',1)]})
            sf=self.root/'set.json';write_json(sf,spec)
            code,out,err=self.vcli('revision-set','--file',str(sf));self.assertEqual(code,0,err)
            plans=json.loads(out)['plans'];spec['request_reviews']={p['items'][0]['model']:self.reviewed(p) for p in plans};write_json(sf,spec)
            code,out,err=self.vcli('revision-set','--file',str(sf));self.assertEqual(code,0,err)
            results=[self.submit(plan) for plan in json.loads(out)['plans']]
            self.assertEqual([r['submitted'] for r in results],[[0],[0],[0]])

    def test_review_rejects_changed_instruction_media_and_roles(self):
        _,_,source=self.approved();iid=source['id']
        plan=M.image_edit(iid,'nano_banana_2','Adjust the lighting',self.out,self.state,self.out,self.state)
        review=self.reviewed(plan)
        with self.assertRaises((ValueError,H.ArgError)):
            M.image_edit(iid,'nano_banana_2','Change the entire scene',self.out,self.state,self.out,self.state,request_review=review)
        bad=deepcopy(review);bad['reference_roles']={'Image1':'style'}
        with self.assertRaises((ValueError,H.ArgError)):
            M.image_edit(iid,'nano_banana_2','Adjust the lighting',self.out,self.state,self.out,self.state,request_review=bad)
        path=Path(plan['items'][0]['media']['image_references'][0]);path.write_bytes(png(3,4))
        with self.assertRaises(ValueError):
            M.image_edit(iid,'nano_banana_2','Adjust the lighting',self.out,self.state,self.out,self.state,request_review=review)


class VifR7(unittest.TestCase):
    setUp=safety.Safety.setUp
    tearDown=safety.Safety.tearDown
    cli=safety.Safety.cli
    submit=safety.Safety.submit
    calls=safety.Safety.calls
    probe=safety.Safety.probe
    download=safety.Safety.download

    def test_fetch_human_decision_next_wave_without_manual_media_writes(self):
        self.assertIn('review-media',json.dumps(self.b.get('dependency_review')))
        with patch.object(H,'ffprobe',side_effect=self.probe),patch.object(H,'decodes',return_value=(True,'fixture decode')):
            first=[0,1,2,3,6,7,8]
            rep=self.submit(first);self.assertEqual(rep['submitted'],first,rep)
            H.wait_batch(self.bd,self.state,indexes=first,timeout_s=2,interval_s=0)
            self.assertEqual(H.fetch_batch(self.bd,download=self.download,state=self.state,indexes=first)['fetched'],7)
            self.assertFalse(any(r.get('identity_approval') for r in read_json(self.bd/'media.json').values()))
            original=(self.bd/'media.json').read_bytes()
            with self.assertRaises(H.ArgError):H.review_media(self.bd,first,'max','')
            with patch.dict(os.environ,FACTORY_UNATTENDED='1'),self.assertRaises(H.ArgError):
                H.review_media(self.bd,first,'max','Not a human call')
            self.assertEqual((self.bd/'media.json').read_bytes(),original)
            before=len(self.calls())
            with self.assertRaises(H.ArgError):self.submit([4,5])
            self.assertEqual(len(self.calls()),before)
            review=self.cli('review-media','--batch',str(self.bd),'--index',','.join(map(str,first)),'--reviewer','max','--evidence','Fixture Max saw these files and permits identity reuse')
            self.assertEqual(review.returncode,0,review.stdout+review.stderr)
            media=read_json(self.bd/'media.json')
            for r in media.values():
                self.assertEqual(r['identity_approval']['reviewer'],'max')
                self.assertEqual(r['identity_approval']['sha256'],r['sha256'])
            image=self.bd/media['0']['path'];saved=image.read_bytes();image.write_bytes(png(5,7))
            rejected=self.submit([4,5]);self.assertEqual(rejected['submitted'],[])
            self.assertTrue(rejected['arg_errors'])
            self.assertEqual(len(self.calls()),before)
            image.write_bytes(saved)
            result=H.submit_batch(self.bd,self.state,indexes=[4,5],budget_name=self.name,log=lambda *a:None)
            self.assertEqual(result['submitted'],[4,5])
