"""Lesson 9: real local PNGs, fake OCR/executors, no network or live generation."""
import argparse
from copy import deepcopy
import contextlib
import io
import json
import os
import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from core import read_json,write_json,load_registry
from lesson_models import digest,sha
from lessons_static import save_items
import static_edit as E
import static_edit_pixels as P
import static_edit_qa as Q
import refs as R
import jobs as J
from factory import factory as F


class Brief51Edit(unittest.TestCase):
    def setUp(self):
        capture=contextlib.redirect_stdout(io.StringIO());capture.__enter__();self.addCleanup(capture.__exit__,None,None,None)
        self.tmp=tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.out=self.root/'out';self.state=self.root/'state'
        serial=patch('cp_runtime.SERIAL_ROOT',self.root/'codex-serial');serial.start();self.addCleanup(serial.stop)  # never wait for a real generation
        self.env=patch.dict(os.environ,FACTORY_UNATTENDED='0',FACTORY_CODEX_BIN='__disabled__',VIF_HF_CLI='__disabled__')
        self.env.start();self.addCleanup(self.env.stop)
        refroot=patch.object(R,'HERE',self.root);refroot.start();self.addCleanup(refroot.stop)
        self.copy={'hook':'Your data. Your rules.','sub':'Take control of your digital footprint.','cta':'Take the free check'}
        # Use real bank strings, not a copy approval invented by the planner.
        from prompt_builder import load_presets
        bank=load_presets()
        self.hooks=[h['text'] for h in bank['hooks'] if h.get('use',True) and h.get('status')!='draft' and 'free' not in h['text'].lower()]
        self.copy={'hook':self.hooks[0],'cta':'Take the free check'}
        self.boxes={'HEADLINE':[2,2,96,20],'CTA':[2,82,96,16]}
        self.parent,self.path=self.approved(self.copy)

    def approved(self,copy,colour=40,persona='woman_55'):
        it=dict(angle='spam_calls',format='character_text',style='iphone_ugc',persona=persona,hook=copy.get('hook',''),
                copy=copy,params={},risk_flags=[],model='chatgpt_imagegen',ratio='1:1',est_credits=0,prompt='bank test source',
                effective_snapshot={'copy':copy},origin={'source':'own:factory-test','synthetic':True})
        batch=save_items([it],self.out,self.state,'fixture');bdir=self.out/batch['batch_id'];it=batch['items'][0]
        path=bdir/'img'/(it['id']+'.png')
        pixels=bytearray([colour,colour+1,colour+2,255]*100*100)
        # A real patterned UI/face region, so perspective and changed numbers are observable.
        for y in range(35,65):
            for x in range(35,65):pixels[(y*100+x)*4:(y*100+x+1)*4]=bytes((x,y,100,255))
        P.write(path,(100,100,pixels))
        row=dict(index=0,job_id=digest(it)[:32],status='completed',url='external://fixture/'+sha(path),
                 native_path=path.relative_to(bdir).as_posix(),native_sha256=sha(path))
        journal=J.load_jobs(bdir,batch);_,aid=J.register_attempt(journal,[0],J.evidence_map(batch,{},None))
        J.merge_rows(journal,[row],{0},for_attempt=aid);journal['jobs']['0'].update(native_path=row['native_path'],native_sha256=row['native_sha256'])
        J.save_jobs(bdir,journal,{0});write_json(bdir/'results.json',[row])
        registry=load_registry(self.state)
        registry['items'][it['id']]=dict(it,batch_id=batch['batch_id'],local_path=row['native_path'],status='completed',job_id=row['job_id'],
            artifact_binding=dict(job=row['job_id'],path=row['native_path'],sha256=row['native_sha256']),
            verdict='approve',verdict_file_sha256=row['native_sha256'],verdict_job=row['job_id'],image={'verified':True,'check':'png-full'})
        write_json(self.state/'registry.json',registry)
        return it,path

    def spec(self,operation,**kw):
        return dict(operation=operation,boxes=deepcopy(self.boxes),**kw)

    def planned(self,spec,executor='chatgpt',**kw):
        batch=E.plan(self.parent['id'],spec,self.out,self.state,executor,**kw)
        return Path(batch['path']).parent,batch['items'][0]

    def ocr(self,blocks,size):
        rows=[]
        for block in blocks.values():
            x,y,w,h=block['box'];words=block['text'].split();step=(w-2)/max(len(words),1)
            rows.append(dict(text=block['text'],words=[dict(text=word,bbox=[x+1+i*step,y+1,max(.1,step-.1),max(.1,h-2)]) for i,word in enumerate(words)]))
        return dict(schema='windows.ocr-geometry/v1',width=size[0],height=size[1],lines=rows)

    def engine(self,item):
        c=item['static_edit']
        return lambda path:self.ocr(c['blocks'],P.read(path)[:2])

    def changed(self,box,colour=(20,130,70,255)):
        w,h,pixels=P.read(self.path)
        x,y,bw,bh=box
        for py in range(y,y+bh):
            for px in range(x,x+bw):pixels[(py*w+px)*4:(py*w+px+1)*4]=bytes(colour)
        return w,h,pixels

    def result(self,bdir,item,pixels):
        path=bdir/'img'/(item['id']+'.png');P.write(path,pixels)
        E.ingest_local(bdir,self.state,path)
        return E.qa(bdir,self.state,engine=self.engine(item))

    def test_l9_1_lineage_verdict_export_and_no_similar_generation(self):
        bdir,it=self.planned(self.spec('upscale',size=[200,200]),'local')
        result=E.execute(bdir,self.state)
        self.assertEqual(P.read(result['path'])[:2],(200,200))
        self.assertEqual(it['source_sha256'],sha(self.path))
        q=E.qa(bdir,self.state,self.engine(it));self.assertEqual(q['status'],'PASS')
        from export import select
        self.assertEqual(select(read_json(bdir/'batch.json'),load_registry(self.state),bdir,'verified')[0],[])
        E.verdict(bdir,self.state,'approve','max','Max: approve these exact B pixels')
        destination=E.export(bdir,self.state)
        self.assertEqual(sha(Path(destination)/(it['id']+'.png')),sha(result['path']))
        bad=deepcopy(it);bad['source_sha256']='wrong'
        with self.assertRaisesRegex(ValueError,'lineage'):E.validate_item(bad)
        bad['static_edit']['source']['sha256']='wrong'
        with self.assertRaises(ValueError):E.validate_item(bad)
        registry=load_registry(self.state);registry['items'][self.parent['id']]['verdict']='reject';write_json(self.state/'registry.json',registry)
        with self.assertRaises(ValueError):E.gate(it,bdir)

    def test_l9_2_new_copy_snapshot_ocr_and_old_copy_refused(self):
        bdir,it=self.planned(self.spec('replace-text',replacement={'HEADLINE':self.hooks[1]}))
        self.assertEqual(it['copy']['hook'],self.hooks[1])
        self.assertEqual(it['effective_snapshot']['copy'],it['copy'])
        q=self.result(bdir,it,self.changed(self.boxes['HEADLINE']))
        self.assertEqual(q['status'],'PASS')
        bad=deepcopy(it);bad['copy']=self.copy
        with self.assertRaises(ValueError):E.validate_item(bad)
        evidence=self.ocr(it['static_edit']['blocks'],[100,100])
        evidence['lines'][0]['words'][0]['text']='EXTRA'
        self.assertEqual(Q.compare(P.read(self.path),self.changed(self.boxes['HEADLINE']),it['static_edit'],evidence)['status'],'FAIL')
        with self.assertRaises(ValueError):self.planned(self.spec('replace-text',replacement={'HEADLINE':'Guaranteed free removal of all your data'}))

    def test_l9_3_selected_occurrences_preserve_other_words(self):
        old=self.copy['hook'];new=self.hooks[1]
        bdir,it=self.planned(self.spec('replace-phrase',block='HEADLINE',old=old,new=new,occurrence='one'))
        self.assertIn('Replace ['+old+'] to ['+new+']',it['prompt'])
        self.assertEqual(self.result(bdir,it,self.changed(self.boxes['HEADLINE']))['status'],'PASS')
        evidence=self.ocr(it['static_edit']['blocks'],[100,100]);evidence['lines'][1]['words'].pop();evidence['lines'][1]['text']=' '.join(w['text'] for w in evidence['lines'][1]['words'])
        self.assertEqual(Q.compare(P.read(self.path),self.changed(self.boxes['HEADLINE']),it['static_edit'],evidence)['status'],'FAIL')
        with self.assertRaisesRegex(ValueError,'not found'):self.planned(self.spec('replace-phrase',block='HEADLINE',old='absent',new=new,occurrence='all'))
        # Repeated occurrences cannot silently choose the first.
        repeated={'hook':'data data','cta':self.copy['cta']}
        self.parent,self.path=self.approved(repeated)
        with self.assertRaisesRegex(ValueError,'repeated'):self.planned(self.spec('replace-phrase',block='HEADLINE',old='data',new='privacy',occurrence='one'))
        cp=dict(repeated,hook='data privacy');approval=dict(copy=cp,sha256=digest(cp),reviewer='max',evidence='Max exact test copy')
        _,indexed=self.planned(self.spec('replace-phrase',block='HEADLINE',old='data',new='privacy',occurrence=2,copy_approval=approval))
        self.assertEqual(indexed['copy'],cp)

    def test_l9_4_localization_separate_approval_and_overflow(self):
        cp={'hook':'Vos données personnelles','cta':'Vérifier mon email'}
        draft=self.root/'translation.json';write_json(draft,dict(copy=cp,sha256=digest(cp),language='fr'))
        spec=self.spec('localize',replacement={'HEADLINE':cp['hook'],'CTA':cp['cta']},language='fr',copy_approval=read_json(draft))
        with self.assertRaises(ValueError):self.planned(spec)
        approval=E.approve_copy(draft,'max','Max: approve the exact French translation')
        spec['copy_approval']=approval
        bdir,it=self.planned(spec)
        self.assertEqual(it['copy'],cp)
        pixels=self.changed(self.boxes['HEADLINE'])
        self.assertEqual(self.result(bdir,it,pixels)['status'],'PASS')
        evidence=self.ocr(it['static_edit']['blocks'],[100,100]);evidence['lines'][1]['words'][-1]['bbox'][0]=99
        self.assertEqual(Q.compare(P.read(self.path),pixels,it['static_edit'],evidence)['status'],'FAIL')
        spec['language']='es'
        with self.assertRaises(ValueError):self.planned(spec)

    def test_l9_5_generated_annotation_removed_not_style_ref(self):
        spec=self.spec('annotate',annotation_box=[1,1,98,30],change={'operation':'replace-text','replacement':{'HEADLINE':self.hooks[1]}})
        bdir,it=self.planned(spec)
        annotated=R.checked_path(R.record(it['refs'][-1]['id']))
        self.assertNotEqual(sha(annotated),sha(self.path))
        self.assertEqual(it['refs'][-1]['role'],'layout')
        self.assertIn('factory annotation',it['prompt'])
        self.assertEqual(self.result(bdir,it,self.changed(self.boxes['HEADLINE']))['status'],'PASS')
        evidence=self.ocr(it['static_edit']['blocks'],[100,100])
        self.assertEqual(Q.compare(P.read(self.path),P.read(annotated),it['static_edit'],evidence)['status'],'FAIL')
        with self.assertRaisesRegex(ValueError,'mask'):self.planned(spec,'higgsfield',model='nano_banana_2')
        spec['change']={'operation':'print arbitrary claim'}
        with self.assertRaises(ValueError):self.planned(spec)

    def test_l9_6_wardrobe_text_preserves_face_and_scene(self):
        bdir,it=self.planned(self.spec('wardrobe',outfit='navy_sweater',delta=[[30,55,40,25]],protected={'face':[35,30,30,20]}))
        self.assertIn('plain navy crew-neck sweater',it['prompt'])
        self.assertEqual(self.result(bdir,it,self.changed([30,55,40,25]))['status'],'UNVERIFIED')
        evidence=self.ocr(it['static_edit']['blocks'],[100,100])
        bad=self.changed([35,30,30,20])
        self.assertEqual(Q.compare(P.read(self.path),bad,it['static_edit'],evidence)['status'],'FAIL')
        with self.assertRaises(ValueError):self.planned(self.spec('wardrobe',outfit='print guaranteed protection',delta=[[30,55,40,25]],protected={'face':[35,30,30,20]}))

    def test_l9_7_multiple_garments_do_not_transfer_faces(self):
        garment1,_=self.approved(self.copy,colour=50,persona=None);garment2,_=self.approved(self.copy,colour=60,persona=None)
        references=[dict(id=it['id'],role='garment') for it in (garment1,garment2)]
        bdir,it=self.planned(self.spec('wardrobe',references=references,delta=[[30,55,40,25]],protected={'face':[35,30,30,20]}))
        self.assertEqual(len(it['refs']),3)
        self.assertEqual([r['role'] for r in it['static_edit']['refs']],['garment','garment'])
        self.assertEqual(self.result(bdir,it,self.changed([30,55,40,25]))['status'],'UNVERIFIED')
        references[0]['role']='style'
        with self.assertRaises(ValueError):self.planned(self.spec('wardrobe',references=references,delta=[[30,55,40,25]],protected={'face':[35,30,30,20]}))

    def test_l9_8_specific_person_not_vary_person_or_competitor(self):
        person,file=self.approved(self.copy,colour=70)
        bdir,it=self.planned(self.spec('person',references=[dict(id=person['id'],role='person')],delta=[[30,30,40,50]]))
        self.assertEqual(it['refs'][1]['sha256'],sha(file))
        self.assertIn('identity and clothes from Image 2',it['prompt'])
        self.assertEqual(self.result(bdir,it,self.changed([30,30,40,50]))['status'],'UNVERIFIED')
        with self.assertRaises(ValueError):self.planned(self.spec('person',delta=[[30,30,40,50]]))
        R.add(file,['layout'],'competitor:copied-hash')
        with self.assertRaisesRegex(ValueError,'competitor'):self.planned(self.spec('person',references=[dict(id=person['id'],role='person')],delta=[[30,30,40,50]]))

    def ui_spec(self,operation='ui'):
        ui,file=self.approved({'hook':self.hooks[0]},colour=80,persona=None)
        E.approve_asset(ui['id'],self.out,self.state,dict(product='PersProtect',kind='service_screen',screen_state='test dashboard',
            funnel='test funnel',captured_at='2026-10-27',first_screen_sha256=sha(file)),'max','Max approved this fixture UI state')
        return self.spec(operation,references=[dict(id=ui['id'],role='ui')],screen=[[25,30],[76,33],[72,77],[28,75]],
                         ui_box=[24,29,54,50],occlusions=[[25,30,8,8]])

    def ui_engine(self,it):
        c=it['static_edit']
        def engine(path):
            if str(Path(path).resolve())==c['refs'][0]['path']:
                return self.ocr({'UI':dict(text=c['refs'][0]['expected_text'],box=[0,0,100,100])},[100,100])
            return self.engine(it)(path)
        return engine

    def test_l9_9_service_product_no_invented_packaging(self):
        spec=self.ui_spec('product');bdir,it=self.planned(spec,'local')
        result=E.execute(bdir,self.state)
        self.assertNotEqual(sha(result['path']),sha(self.path))
        self.assertEqual(E.qa(bdir,self.state,self.ui_engine(it))['status'],'PASS')
        spec['references'][0]['role']='product_packaging'
        with self.assertRaisesRegex(ValueError,'physical packaging'):self.planned(spec,'local')

    def test_l9_10_exact_perspective_pixels_occlusion_and_ui_numbers(self):
        bdir,it=self.planned(self.ui_spec(),'local');result=E.execute(bdir,self.state)
        before=P.read(self.path);after=P.read(result['path'])
        offset=(32*100+27)*4
        self.assertEqual(after[2][offset:offset+4],before[2][offset:offset+4])
        self.assertNotEqual(after[2][(50*100+50)*4:(50*100+50)*4+4],before[2][(50*100+50)*4:(50*100+50)*4+4])
        self.assertEqual(E.qa(bdir,self.state,self.ui_engine(it))['status'],'PASS')
        evidence=self.ocr(it['static_edit']['blocks'],[100,100]);evidence['lines'][-1]['words'][0]['text']='999';evidence['lines'][-1]['text']=' '.join(w['text'] for w in evidence['lines'][-1]['words'])
        self.assertEqual(Q.compare(before,after,it['static_edit'],evidence,E.local_pixels(it['static_edit']))['status'],'FAIL')
        after[2][(50*100+50)*4]=255
        self.assertEqual(Q.compare(before,after,it['static_edit'],self.ocr(it['static_edit']['blocks'],[100,100]),E.local_pixels(it['static_edit']))['status'],'FAIL')

    def test_l9_11_resize_rerenders_template_never_stretches(self):
        from prompt_builder import load_presets
        import static_format_plan as SP
        from static_format_render import expected
        presets=load_presets()
        # C09 has bank-authored body and CTA that pass the final combined lint.
        # C17's historical removal + free CTA must now be refused.
        snapshot=SP.base_snapshot(presets,'C09',{'format':'F13'},ratio='1:1',state=self.state)
        parent=SP.item(presets,snapshot)
        batch=save_items([parent],self.out,self.state,'static_formats');parent=batch['items'][0];bdir=self.out/batch['batch_id']
        file=bdir/'stills'/(parent['id']+'.png');P.write(file,P.read(self.path))
        binding=dict(status='PASS',media_sha256=sha(file),spec_sha256=digest(parent))
        write_json(bdir/'stills/qa.json',{parent['id']:binding})
        write_json(bdir/'stills/verdicts.json',{parent['id']:dict(binding,v='approve',reviewer='max',reason='exact template fixture')})
        blocks=E.copy_blocks(parent);boxes={key:[1,1+i*22,98,20] for i,key in enumerate(blocks)}
        observed=[]
        def raster(item,dest,doc):
            from static_ratios import dims
            w,h=dims(item['ratio']);P.write(dest,(w,h,bytearray([30,60,90,255]*w*h)))
            observed.append((item['ratio'],item['copy'],doc))
            elements=[]
            for i,(key,text) in enumerate(blocks.items()):
                role={'HEADLINE':'hook','SUB':'body','CTA':'cta','FOOTER':'brand'}[key]
                elements.append(dict(role=role,box=[10,10+i*150,w-20,140],font_px=24,outside=False,overflow=False))
            return dict(overflow=False,elements=elements)
        for ratio in ('1:1','4:5','9:16'):
            plan=E.plan(parent['id'],dict(operation='resize',ratio=ratio,boxes=boxes),self.out,self.state,'local',source_batch=bdir)
            target=Path(plan['path']).parent;item=plan['items'][0]
            result=E.execute(target,self.state,rasterizer=raster)
            self.assertEqual(list(P.read(result['path'])[:2]),item['static_edit']['size'])
            layout=read_json(target/'edit-layout.json')
            q=E.qa(target,self.state,lambda path:self.ocr(layout['blocks'],item['static_edit']['size']))
            self.assertEqual(q['status'],'PASS')
        self.assertEqual([r[0] for r in observed],['1:1','4:5','9:16'])
        self.assertTrue(all(r[1]==parent['copy'] for r in observed))
        with self.assertRaisesRegex(ValueError,'template'):self.planned(self.spec('resize',ratio='9:16'),'local')
        with self.assertRaises(ValueError):self.planned(self.spec('resize',ratio='16:9'),'chatgpt')

    def test_l9_12_upscale_is_resampling_not_recovered_details(self):
        bdir,it=self.planned(self.spec('upscale',size=[200,200]),'local')
        result=E.execute(bdir,self.state)
        self.assertEqual(result['new_details'],False)
        self.assertEqual(P.read(result['path']),P.resample(P.read(self.path),[200,200]))
        self.assertEqual(E.qa(bdir,self.state,self.engine(it))['status'],'PASS')
        with self.assertRaises(ValueError):self.planned(self.spec('upscale',size=[200,190]),'local')
        with self.assertRaises(ValueError):self.planned(self.spec('upscale',size=[200,200],restored_details=True),'local')

    def test_chatgpt_fake_final_boundary_quota_and_unknown_are_existing(self):
        from factory.tests.test_chatgpt_exec import FAKE
        from executors import chatgpt_codex as X
        fake=self.root/'fake_codex.py';fake.write_text(FAKE,encoding='utf-8')
        from factory.tests.offline_support38 import register_script
        register_script(fake)
        bdir,it=self.planned(self.spec('replace-text',replacement={'HEADLINE':self.hooks[1]}))
        env=dict(FACTORY_CODEX_BIN=str(fake),FAKE_BATCH=str(bdir/'batch.json'),FAKE_COUNTER=str(self.root/'counter'),FAKE_HOME=str(self.root/'home'))
        with patch.dict(os.environ,env),patch.object(X.shutil,'which',return_value=None):
            with self.assertRaises(ValueError):E.execute(bdir,self.state,confirm_images=2)
            # This historical double redraws the entire frame. Fix5 must refuse
            # it before ingest, while preserving the existing one-send journal.
            with self.assertRaisesRegex(ValueError,'B смещён/перерисован'):
                E.execute(bdir,self.state,confirm_images=1)
        self.assertEqual((self.root/'counter').read_text(),'1')
        job=J.load_jobs(bdir,read_json(bdir/'batch.json'))['jobs']['0']
        self.assertEqual(job['attempts'][0]['ref_copies'][0]['sha256'],sha(self.path))
        self.assertEqual(read_json(bdir/'batch.json')['items'][0]['copy'],it['copy'])
        self.assertNotIn(it['id'],load_registry(self.state)['items'])
        self.assertFalse((bdir/'edit-composite.json').exists())
        with self.assertRaises(ValueError):E.qa(bdir,self.state,self.engine(it))

    def test_hf_typed_plan_review_and_new_copy_materialization_contract(self):
        from provider_request import check_text,planned_payload,review_document
        import lesson_models as M
        batch=E.plan(self.parent['id'],self.spec('replace-text',replacement={'HEADLINE':self.hooks[1]}),self.out,self.state,'higgsfield','nano_banana_pro')
        it=batch['items'][0];bdir=Path(batch['path']).parent
        payload=planned_payload(it,batch,bdir)
        self.assertEqual(payload['image_references'],[str(self.path.resolve())])
        self.assertEqual(it['copy']['hook'],self.hooks[1])
        with self.assertRaises(ValueError):check_text(it['model'],payload,it)
        review=review_document(it,payload);review.update(reviewed_by='max',evidence='Max reviewed exact request')
        second=E.plan(self.parent['id'],self.spec('replace-text',replacement={'HEADLINE':self.hooks[1]}),self.out,self.state,'higgsfield','nano_banana_pro',request_review=review)
        self.assertEqual(second['items'][0]['request_review'],review)
        changed=deepcopy(second);changed['items'][0]['copy']=self.copy
        with self.assertRaises(ValueError):M.validate(changed)
        # Existing HF fake traverses quote/consent/journal/fetch/materialization.
        import hf_cli as H
        import vif_ledger as L
        fake_dir=self.root/'hf';fake_dir.mkdir()
        target=Path(second['path']).parent
        write_json(fake_dir/'scenario.json',dict(cost_credits={'nano_banana_pro':3},finish_after=1,
                   check={'bdir':str(target),'state':str(self.state)}))
        fake=Path(__file__).with_name('fake_higgsfield.py')
        result_state=self.root/'state-vif'
        write_json(fake_dir/'scenario.json',dict(cost_credits={'nano_banana_pro':3},finish_after=1,
                   check={'bdir':str(target),'state':str(result_state)}))
        with patch.dict(os.environ,FAKE_HF_DIR=str(fake_dir),VIF_HF_CLI=json.dumps([sys.executable,str(fake)])):
            L.init(result_state,10,'fixture cap only')
            with self.assertRaises(L.BudgetError):H.submit_batch(target,result_state,confirm_credits=2,note='fixture go',log=lambda *a:None)
            sent=H.submit_batch(target,result_state,confirm_credits=3,note='fixture Max go 3',log=lambda *a:None)
            self.assertEqual(sent['submitted'],[0],sent)
            H.wait_batch(target,result_state,timeout_s=5,interval_s=0,log=lambda *a:None)
            with patch.object(H,'ffprobe',return_value={'video':{}}),patch.object(H,'decodes',return_value=(True,'')):
                fetched=H.fetch_batch(target,state=result_state,download=lambda url,dest:P.write(dest,self.changed(self.boxes['HEADLINE'])),log=lambda *a:None)
                again=H.fetch_batch(target,state=result_state,download=lambda *a:self.fail('duplicate fetch'),log=lambda *a:None)
        self.assertEqual(again['static_sources'],fetched['static_sources'])
        materialized=Path(fetched['static_sources'][0]['batch']);child=read_json(materialized/'batch.json')['items'][0]
        self.assertEqual(child['copy'],it['copy'])
        self.assertEqual(child['effective_snapshot']['copy'],it['copy'])
        self.assertIsNone(load_registry(result_state)['items'][child['id']]['verdict'])
        self.assertEqual(E.qa(materialized,result_state,self.engine(child))['status'],'PASS')
        E.verdict(materialized,result_state,'approve','max','Max approved exact HF B')
        destination=E.export(materialized,result_state)
        self.assertEqual(sha(Path(destination)/(child['id']+'.png')),fetched['static_sources'][0]['sha256'])
        self.assertEqual(child['static_edit']['source']['state'],str(self.state.resolve()))
        self.assertNotIn(child['id'],load_registry(self.state)['items'])
        with self.assertRaises(ValueError):E.export(materialized,self.state)
        reg=load_registry(self.state);reg['items'][self.parent['id']]['verdict']='reject';write_json(self.state/'registry.json',reg)
        from outputs import ready
        self.assertFalse(ready(load_registry(result_state)['items'][child['id']],materialized)[0])

    def test_seed_is_idempotent_and_all_l9_evidence_is_behavioral(self):
        from factory.tests.seed_lessons51_l9 import mark
        from lesson_evidence import check
        import lessons
        original=lessons.registry();marked=mark(deepcopy(original))
        self.assertEqual(mark(deepcopy(marked)),marked)
        self.assertEqual([r for r in marked['items'] if not r['id'].startswith('L9.')],
                         [r for r in original['items'] if not r['id'].startswith('L9.')])
        self.assertEqual({r['id']:check(r) for r in marked['items'] if r['id'].startswith('L9.')},
                         {f'L9.{n}':[] for n in range(1,13)})

    def test_ui_role_needs_actual_service_state_and_revocation_invalidates_plan(self):
        spec=self.ui_spec();bdir,it=self.planned(spec,'local')
        with patch.dict(os.environ,FACTORY_UNATTENDED='1'):
            # Reading an existing human approval stays autonomous; inventing one does not.
            self.assertEqual(E.validate_item(it),it['static_edit'])
            with self.assertRaisesRegex(ValueError,'human decision'):
                E.approve_asset(spec['references'][0]['id'],self.out,self.state,
                                it['static_edit']['refs'][0]['approval']['facts'],'max','agent cannot grant approval')
        path=self.state/'static-edit-assets.json';approval=read_json(path)
        approval[spec['references'][0]['id']]['facts']['first_screen_sha256']='unknown';write_json(path,approval)
        with self.assertRaises(ValueError):E.execute(bdir,self.state)
        write_json(path,{})
        with self.assertRaisesRegex(ValueError,'asset-review'):self.planned(spec,'local')

    def test_two_edits_max_and_unknown_is_never_resent(self):
        from executors import chatgpt_codex as X
        bdir,it=self.planned(self.spec('upscale',size=[200,200]),'local')
        E.execute(bdir,self.state);E.qa(bdir,self.state,self.engine(it));E.verdict(bdir,self.state,'approve','max','Max approved first B')
        spec=dict(operation='upscale',size=[400,400],boxes={k:b['box'] for k,b in it['static_edit']['blocks'].items()})
        second=E.plan(it['id'],spec,self.out,self.state,'local');child=second['items'][0]
        self.assertEqual(child['edit_depth'],2)
        target=Path(second['path']).parent
        E.execute(target,self.state);E.qa(target,self.state,self.engine(child));E.verdict(target,self.state,'approve','max','Max approved second B')
        spec=dict(operation='upscale',size=[800,800],boxes={k:b['box'] for k,b in child['static_edit']['blocks'].items()})
        with self.assertRaisesRegex(ValueError,'two'):E.plan(child['id'],spec,self.out,self.state,'local')
        fresh,it=self.planned(self.spec('replace-text',replacement={'HEADLINE':self.hooks[1]}))
        journal=J.load_jobs(fresh,read_json(fresh/'batch.json'));J.register_attempt(journal,[0],J.evidence_map(read_json(fresh/'batch.json'),{},None));J.save_jobs(fresh,journal,{0})
        with patch.object(X,'binary',return_value=Path(__file__)),patch.object(X,'run_item',side_effect=AssertionError('must not resend')):
            report=X.submit_batch(fresh,self.state,confirm_images=1,log=lambda *a:None)
        self.assertEqual(report['submitted'],[])
        self.assertEqual(report['unknown'],[0])

    def test_fix1_general_verdict_requires_human_and_binds_spec(self):
        from outputs import ready
        from export import select
        bdir,it=self.planned(self.spec('upscale',size=[200,200]),'local')
        E.execute(bdir,self.state);E.qa(bdir,self.state,self.engine(it))
        argv=['verdict','--batch',str(bdir),'--state',str(self.state),'--out',str(self.out),
              '--id',it['id'],'--v','approve']
        for reviewer,reason in [('codex',''),('max','')]:
            self.assertNotEqual(F.main(argv+['--reviewer',reviewer,'--reason',reason]),0)
            self.assertIsNone(load_registry(self.state)['items'][it['id']]['verdict'])
        self.assertEqual(F.main(argv+['--reviewer','max','--reason','Max viewed and approved B']),0)
        reg=load_registry(self.state);rec=reg['items'][it['id']]
        self.assertEqual(rec['edit_human']['spec_sha256'],digest(it))
        self.assertEqual(rec['edit_human']['file_sha256'],sha(bdir/rec['local_path']))
        self.assertTrue(ready(rec,bdir)[0])
        for field in ('spec_sha256','file_sha256','reviewer','evidence'):
            bad=deepcopy(reg);bad['items'][it['id']]['edit_human'][field]=''
            write_json(self.state/'registry.json',bad)
            self.assertFalse(ready(bad['items'][it['id']],bdir)[0])
            self.assertEqual(select(read_json(bdir/'batch.json'),bad,bdir,'verified')[0],[])
        write_json(self.state/'registry.json',reg)
        reg['items'][self.parent['id']]['verdict']='reject';write_json(self.state/'registry.json',reg)
        self.assertFalse(ready(rec,bdir)[0])

    def test_fix1_import_refuses_unbound_or_agent_static_decision(self):
        from outputs import cmd_verdicts,ready
        bdir,it=self.planned(self.spec('upscale',size=[200,200]),'local')
        result=E.execute(bdir,self.state);E.qa(bdir,self.state,self.engine(it))
        rec=load_registry(self.state)['items'][it['id']]
        value=dict(v='approve',job=rec['job_id'],file_sha256=sha(result['path']))
        file=self.root/'import.json'
        args=argparse.Namespace(batch=str(bdir),state=str(self.state),out=str(self.out),file=str(file))
        for extra in ({},{'reviewer':'codex','reason':'agent','spec_sha256':digest(it)},
                      {'reviewer':'max','reason':'viewed B','spec_sha256':'wrong'}):
            write_json(file,{it['id']:dict(value,**extra)})
            self.assertNotEqual(cmd_verdicts(args),0)
            self.assertIsNone(load_registry(self.state)['items'][it['id']]['verdict'])
        write_json(file,{it['id']:dict(value,reviewer='max',reason='Max viewed B',spec_sha256=digest(it))})
        self.assertEqual(cmd_verdicts(args),0)
        self.assertTrue(ready(load_registry(self.state)['items'][it['id']],bdir)[0])

    def test_fix1_copy_lint_combines_blocks_even_after_approval(self):
        cp={'hook':'Removal requests','cta':'Start for free'}
        approval=dict(copy=cp,sha256=digest(cp),reviewer='max',evidence='approved fixture')
        with self.assertRaisesRegex(ValueError,'lint'):
            E.copy_gate(dict(copy=cp,copy_approval=approval,prompt=''))

    def test_fix4_check_cta_is_linted_alone_like_ordinary_statics(self):
        # Factory statics pair a removal/sites body with a CTA whose free step is the check itself.
        sub='Blocking hides one caller. Unwanted calls can still arrive. People-search sites may list personal details. We file removal requests for you.'
        for cta in ('Check your email free.','Take the free check','Take the free check with PersProtect.'):
            E.final_text_gate([self.hooks[0],sub],[cta])
        self.parent,self.path=self.approved({'hook':self.hooks[0],'sub':sub,'cta':'Check your email free.'})
        self.boxes={'HEADLINE':[2,2,96,20],'SUB':[2,30,96,40],'CTA':[2,82,96,16]}
        bdir,it=self.planned(self.spec('wardrobe',outfit='navy_sweater',delta=[[30,55,40,25]],protected={'face':[40,20,20,20]}))
        self.assertEqual(it['copy']['cta'],'Check your email free.')
        bdir,it=self.planned(self.spec('replace-text',replacement={'CTA':'Take the free check'}))
        self.assertEqual(it['copy']['cta'],'Take the free check')
        # Any other free CTA joins the other blocks; a check CTA is still linted as one string.
        for cta in ('Start for free','Get started free'):
            with self.assertRaisesRegex(ValueError,'free_removal'):E.final_text_gate([sub],[cta])
        with self.assertRaisesRegex(ValueError,'free_removal'):E.final_text_gate([self.hooks[0]],['Take the free check for removal'])
        with self.assertRaisesRegex(ValueError,'free_scope'):E.final_text_gate([self.hooks[0]],['Check your email free for sites that list you'])
        # A check CTA text inside the UI is not exempt: only the CTA block is.
        with self.assertRaisesRegex(ValueError,'free_removal'):E.final_text_gate([sub,'Take the free check'],[])
        # Only the named check loses its 'free'; any other CTA sentence still combines (critic r6).
        for cta in ('Take the free check. Start for free.','Check your email free. Start for free.','Take the free check free'):
            with self.assertRaisesRegex(ValueError,'free_removal'):E.final_text_gate([sub],[cta])
        with self.assertRaisesRegex(ValueError,'phone_address_scan'):E.final_text_gate(['Your phone number'],['Take the free check. Scan now.'])
        with self.assertRaisesRegex(ValueError,'free_removal'):E.final_text_gate(['Removal requests'],['Take the free check. Start for free.'])
        # 'free' must sit right at the check; another action's free still combines (critic r7).
        for cta in ('Check your email and start for free','Check your email; start for free','Check your email and get your first month free'):
            with self.assertRaisesRegex(ValueError,'free_removal'):E.final_text_gate(['Removal requests'],[cta])
        E.final_text_gate(['Removal requests'],['Check your email for free'])
        self.assertEqual(E.CHECK_FREE.sub(lambda m:'#',"Take the free check. Check your email free."),'Take the #. #.')

    def test_fix1_copy_lint_includes_ui(self):
        # The parent CTA's free step is not the check, so it joins the banner and UI text.
        self.parent,self.path=self.approved({'hook':self.hooks[0],'cta':'Start for free'})
        spec=self.ui_spec()
        ui_id=spec['references'][0]['id']
        # Both independently legal sources combine into a prohibited free-removal claim.
        reg=load_registry(self.state);ui=reg['items'][ui_id]
        ui_dir=self.out/ui['batch_id'];batch=read_json(ui_dir/'batch.json')
        cp={'hook':'Removal requests'}
        for entry in (ui,batch['items'][0]):
            entry['copy']=cp
            entry['copy_approval']=dict(copy=cp,sha256=digest(cp),reviewer='max',evidence='fixture copy')
        write_json(ui_dir/'batch.json',batch);write_json(self.state/'registry.json',reg)
        with self.assertRaisesRegex(ValueError,'lint'):self.planned(spec,'local')

    def test_fix1_annotation_colour_edges_and_uncertain_geometry(self):
        a=P.read(self.path)
        c=dict(size=[100,100],blocks={},delta=[[0,0,100,100]],protected={},
               effective_operation='wardrobe',annotation=dict(box=[20,30,50,35],operation='wardrobe'))
        marked=P.annotate(a,c['annotation']['box'],'wardrobe')
        evidence=self.ocr({},[100,100])
        for colour in ((254,0,64,255),(148,20,53,255),(220,220,220,255)):
            pixels=bytearray(marked[2])
            for off in range(0,len(pixels),4):
                if pixels[off:off+4]==P.ANNOTATION_COLOUR:pixels[off:off+4]=bytes(colour)
            result=Q.compare(a,(100,100,pixels),c,evidence)
            self.assertIn(result['checks']['annotation']['status'],('FAIL','UNVERIFIED'))

    def test_fix1_local_expected_does_not_override_protected_face(self):
        spec=self.ui_spec();spec['protected']={'face':[40,40,10,10]}
        with self.assertRaisesRegex(ValueError,'protected'):self.planned(spec,'local')
        spec['occlusions'].append(spec['protected']['face'])
        bdir,it=self.planned(spec,'local');E.execute(bdir,self.state)
        self.assertEqual(E.qa(bdir,self.state,self.ui_engine(it))['status'],'PASS')
        a=P.read(self.path);b=self.changed([40,40,10,10]);c=it['static_edit']
        result=Q.compare(a,b,c,self.ocr(c['blocks'],[100,100]),expected_pixels=b)
        self.assertEqual(result['checks']['protected']['status'],'FAIL')
        enlarged=P.resample(a,[200,200]);enlarged[2][(90*200+90)*4]=255
        c=dict(size=[200,200],blocks={},delta=[],protected={'face':[40,40,10,10]},effective_operation='upscale')
        result=Q.compare(a,enlarged,c,self.ocr({},[200,200]),expected_pixels=enlarged)
        self.assertEqual(result['checks']['protected']['status'],'FAIL')

    def test_fix1_png_transparency_critical_chunks_and_size_limit(self):
        import struct,zlib
        def chunk(kind,data):return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data))
        file=self.root/'special.png'
        prefix=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',1,1,8,2,0,0,0))
        suffix=chunk(b'IDAT',zlib.compress(b'\0\xff\0\0'))+chunk(b'IEND',b'')
        for kind,payload in ((b'tRNS',b'\0\xff\0\0\0\0'),(b'ABCD',b'')):
            file.write_bytes(prefix+chunk(kind,payload)+suffix)
            with self.assertRaises(ValueError):P.read(file)
        file.write_bytes(prefix+suffix)
        with patch.object(P,'MAX_FILE_BYTES',8,create=True),patch.object(Path,'read_bytes',side_effect=AssertionError('unbounded read')):
            with self.assertRaisesRegex(ValueError,'size'):P.read(file)

    def test_fix1_alpha_correct_resampling_and_composition(self):
        a=(2,1,bytearray([255,0,0,0,0,0,255,255]))
        output=P.resample(a,[3,1])[2]
        self.assertEqual(output[4:8],bytes([0,0,255,128]))
        base=(3,3,bytearray([0,0,255,255]*9));quad=[[0,0],[2,0],[2,2],[0,2]]
        self.assertEqual(P.project(base,(1,1,bytearray([255,0,0,0])),quad),base)
        blend=P.project(base,(1,1,bytearray([255,0,0,128])),quad)
        self.assertEqual(blend[2][:4],bytes([128,0,127,255]))

    def test_fix1_noop_replacement_fails_and_identity_needs_view(self):
        bdir,it=self.planned(self.spec('wardrobe',outfit='navy_sweater',delta=[[30,55,40,25]],protected={'face':[35,30,30,20]}))
        c=it['static_edit'];a=P.read(self.path);evidence=self.ocr(c['blocks'],[100,100])
        self.assertEqual(Q.compare(a,a,c,evidence)['status'],'FAIL')
        self.assertEqual(Q.compare(a,self.changed([1,40,2,2]),c,evidence)['status'],'FAIL')
        self.assertEqual(self.result(bdir,it,self.changed([30,55,40,25]))['status'],'UNVERIFIED')
        from outputs import ready
        self.assertEqual(load_registry(self.state)['items'][it['id']]['text_check']['status'],'pass')
        self.assertFalse(ready(load_registry(self.state)['items'][it['id']],bdir)[0])
        E.verdict(bdir,self.state,'approve','max','Max inspected the clothes, face and pose of B')
        self.assertTrue(ready(load_registry(self.state)['items'][it['id']],bdir)[0])

    def test_fix1_user_json_bom_spec_translation_request_review(self):
        file=self.root/'spec.json';spec=self.spec('upscale',size=[200,200])
        file.write_text(json.dumps(spec),encoding='utf-8-sig')
        self.assertEqual(F.main(['edit','plan','--from',self.parent['id'],'--file',str(file),
                                '--executor','local','--out',str(self.out),'--state',str(self.state)]),0)
        cp={'hook':'Vos données','cta':'Vérifier mon email'};draft=self.root/'translation.json'
        draft.write_text(json.dumps(dict(copy=cp,sha256=digest(cp),language='fr')),encoding='utf-8-sig')
        self.assertEqual(E.approve_copy(draft,'max','Max approved translation')['copy'],cp)
        from provider_request import planned_payload,review_document
        spec=self.spec('replace-text',replacement={'HEADLINE':self.hooks[1]})
        b=E.plan(self.parent['id'],spec,self.out,self.state,'higgsfield','nano_banana_pro')
        review=review_document(b['items'][0],planned_payload(b['items'][0],b,Path(b['path']).parent))
        review.update(reviewed_by='max',evidence='Max reviewed request')
        file.write_text(json.dumps(spec),encoding='utf-8-sig');request=self.root/'request.json'
        request.write_text(json.dumps(review),encoding='utf-8-sig')
        self.assertEqual(F.main(['edit','plan','--from',self.parent['id'],'--file',str(file),'--executor','higgsfield',
                                '--model','nano_banana_pro','--request-review',str(request),
                                '--out',str(self.out),'--state',str(self.state)]),0)

    def test_fix1_cache_is_sha_scoped_mutation_safe_and_approval_is_live(self):
        import media_cache as cache
        import imagecheck
        alias=self.root/'alias.png';alias.write_bytes(self.path.read_bytes())
        with patch.object(P,'_decode',wraps=P._decode) as decode,patch.object(imagecheck,'_verify_bytes',wraps=imagecheck._verify_bytes) as verify:
            with cache.scope():
                first=P.read(self.path);first[2][0]=255
                self.assertNotEqual(P.read(alias)[2][0],255)
                self.assertEqual(decode.call_count,1)
                imagecheck.verify_image(self.path);imagecheck.verify_image(alias)
                self.assertEqual(verify.call_count,1)
                P.write(alias,self.changed([2,2,1,1]))
                self.assertNotEqual(sha(alias),sha(self.path))
                P.read(alias);self.assertEqual(decode.call_count,2)
            with cache.scope():
                P.read(self.path);self.assertEqual(decode.call_count,3)
        bdir,it=self.planned(self.spec('upscale',size=[200,200]),'local')
        with cache.scope():
            E.validate_item(it)
            reg=load_registry(self.state);reg['items'][self.parent['id']]['verdict']='reject'
            write_json(self.state/'registry.json',reg)
            with self.assertRaises(ValueError):E.validate_item(it)

    def test_fix1_general_transaction_refuses_missing_qa_and_agent(self):
        from verdict_tx import commit
        bdir,it=self.planned(self.spec('upscale',size=[200,200]),'local');E.execute(bdir,self.state)
        batch=read_json(bdir/'batch.json')
        with self.assertRaises(ValueError):commit(batch,bdir,self.state,[it['id']],'approve','Max saw B','max')
        E.qa(bdir,self.state,self.engine(it))
        with self.assertRaisesRegex(ValueError,'human'):
            commit(batch,bdir,self.state,[it['id']],'approve','Agent reviewed B','codex')
        self.assertIsNone(load_registry(self.state)['items'][it['id']]['verdict'])

    def test_fix1_png_limits_apply_before_generic_source_verification(self):
        import media_cache as cache
        import imagecheck
        with patch.object(cache,'MAX_IMAGE_BYTES',8):
            self.assertFalse(imagecheck.verify_image(self.path)['ok'])
            with self.assertRaises(ValueError):E.source(self.parent['id'],self.out,self.state)

    def test_fix1_cache_detects_same_size_rewrite_with_restored_mtime(self):
        import media_cache as cache
        file=self.root/'same-size.dat';file.write_bytes(b'old');before=file.stat()
        with cache.scope():
            self.assertEqual(cache.read(file),b'old')
            file.write_bytes(b'new');os.utime(file,ns=(before.st_atime_ns,before.st_mtime_ns))
            self.assertEqual(cache.read(file),b'new')
        with cache.scope(),patch.object(cache,'revision',return_value=None):
            self.assertEqual(cache.read(file),b'new')
            file.write_bytes(b'end');os.utime(file,ns=(before.st_atime_ns,before.st_mtime_ns))
            self.assertEqual(cache.read(file),b'end')


if __name__=='__main__':unittest.main()
