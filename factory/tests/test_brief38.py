"""BRIEF-38 offline acceptance: no executable generation, every write private."""
import argparse
from collections import Counter
from contextlib import redirect_stdout,redirect_stderr
from copy import deepcopy
import hashlib
import io
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from factory import factory as F
import concepts as C
import explore as E
import studio as S
import studio_explore as X
import dupes as D
import jobs as J
import outputs as O
import pack as P
from core import read_json,write_json
from production import configure
from prompt_builder import load_presets,build_concept_prompt,QUALITY,TEXT_NEGATIVE
from factory.tests.test_imagecheck import png
from verdict_tx import commit,recover

ROOT=Path(__file__).resolve().parents[1]

class Base(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.out=self.root/'out';self.state=self.root/'state';self.orders=self.root/'orders'
        self.env=patch.dict(os.environ,FACTORY_UNATTENDED='0',FACTORY_NOW='2026-10-07T12:00:00+03:00',FACTORY_CODEX_BIN='__disabled__',VIF_HF_CLI='__disabled__')
        self.env.start();self.addCleanup(self.env.stop)
    def cli(self,*args):
        out,err=io.StringIO(),io.StringIO()
        with redirect_stdout(out),redirect_stderr(err):
            code=F.main([*args,'--out',str(self.out),'--state',str(self.state)])
        return code,out.getvalue(),err.getvalue()
    def plan(self,n=24,**kw):
        return E.plan(n,out=self.out,state=self.state,**kw)
    def delivered(self,bdir,batch):
        journal=J.load_jobs(bdir,batch);indexes=list(range(len(batch['items'])))
        _,aid=J.register_attempt(journal,indexes,J.evidence_map(batch,{},None))
        rows=[dict(index=i,job_id=f'{i:08x}-0000-4000-8000-000000000000',status='completed',url=f'https://example.test/{i}.png') for i in indexes]
        J.merge_rows(journal,rows,set(indexes),for_attempt=aid);J.save_jobs(bdir,journal,set(indexes));write_json(bdir/'results.json',rows)
        registry=read_json(self.state/'registry.json',{'items':{}})
        for it,row in zip(batch['items'],rows):
            path=bdir/'img'/f"{it['id']}.png";path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(png(2,2))
            sha=hashlib.sha256(path.read_bytes()).hexdigest()
            row.update(native_path=path.relative_to(bdir).as_posix(),native_sha256=sha)
            journal['jobs'][str(it['index'])].update(native_path=row['native_path'],native_sha256=sha)
            from textcheck import expected_strings,compare
            from production import visible_policy_version
            text=dict(compare(expected_strings(it),expected_strings(it)),engine='fake38',visible_policy_version=visible_policy_version())
            registry['items'][it['id']]=dict(deepcopy(it),batch_id=batch['batch_id'],status='completed',job_id=row['job_id'],local_path=path.relative_to(bdir).as_posix(),artifact_binding={'job':row['job_id'],'path':row['native_path'],'sha256':sha},text_check=text,image={'verified':True,'check':'png-full'},risk_flags=[])
        J.save_jobs(bdir,journal,set(indexes));write_json(bdir/'results.json',rows)
        write_json(self.state/'registry.json',registry)

class Planning(Base):
    def test_hot_memory_24_and_seed_determinism(self):
        'L1.2 L1.27'
        write_json(self.out/'OLD/batch.json',{'created':'2026-10-06T12:00:00+03:00'})
        write_json(self.state/'registry.json',{'items':{str(i):dict(batch_id='OLD',index=i,persona='woman_55',scene='S11',style='iphone_ugc') for i in range(60)}})
        a=self.plan(seed=123,no_refs=True);b=self.plan(seed=123,no_refs=True);c=self.plan(seed=456,no_refs=True)
        self.assertEqual(a,b);self.assertNotEqual([i['profile_id'] for i in a['items']],[i['profile_id'] for i in c['items']])
        items=a['items'];self.assertEqual(len(items),24)
        self.assertGreaterEqual(len({i['effective_render'] for i in items}),7)
        self.assertGreaterEqual(len({i['archetype'] for i in items}),4)
        self.assertGreaterEqual(len({i['scene'] for i in items}),8)
        self.assertLessEqual(sum(i['persona']=='woman_55' for i in items),2)
        self.assertLessEqual(sum(i['scene']=='S11' for i in items),1)
        self.assertLessEqual(max(Counter(i['profile_id'] for i in items).values()),a['profile_quota'])
        self.assertLessEqual(max(Counter(i['hook_id'] for i in items).values()),math.ceil(24/6))
        hooks={h['id']:h for h in load_presets()['hooks']}
        for item in items[2::3]:
            self.assertGreater(F.hook_tier(hooks[item['hook_id']],a['inputs']['ranking_date']),2)
    def test_memory_uses_batch_created_not_ingest_unknowns(self):
        write_json(self.out/'OLD/batch.json',{'created':'2020-01-01T00:00:00+03:00'})
        write_json(self.out/'NEW/batch.json',{'created':'2026-10-01T00:00:00+03:00'})
        rows={str(i):dict(batch_id='OLD',index=i,scene='S11',ingested_at='2099-01-01') for i in range(60)}
        rows.update({f'b{i}':dict(batch_id='NEW',index=i,persona='man_48') for i in range(60)})
        rows['unknown']=dict(batch_id='MISSING',ingested_at='2099-01-01',persona='woman_55')
        write_json(self.state/'registry.json',{'items':rows})
        memory=E.recent_memory(self.out,self.state)
        self.assertEqual(len(memory),60);self.assertTrue(all(r.get('persona')=='man_48' for r in memory))
        self.assertTrue(all('scene' not in r for r in memory))
    def test_fingerprint_refs_date_presets(self):
        a=self.plan(8,no_refs=True,ref_registry={'items':[]})
        b=self.plan(8,no_refs=True,ref_registry={'items':[{'metadata':{'format':'Видео'}}]})
        self.assertNotEqual(a['input_fingerprint'],b['input_fingerprint'])
        with patch.dict(os.environ,FACTORY_NOW='2026-10-08T12:00:00+03:00'):
            c=self.plan(8,no_refs=True,ref_registry={'items':[]})
        self.assertNotEqual(a['input_fingerprint'],c['input_fingerprint'])
        p=load_presets();p['styles']['flash_lit']['label']='changed'
        d=self.plan(8,no_refs=True,ref_registry={'items':[]},presets=p)
        self.assertNotEqual(a['input_fingerprint'],d['input_fingerprint'])
    def test_ref_shortage_controlled_and_count(self):
        a=self.plan(no_refs=False,ref_registry={'items':[]})
        self.assertTrue(all(i['composition_mode']=='controlled' for i in a['items']))
        self.assertTrue(a['diversity']['fallbacks']);self.assertEqual(a['eligible_refs'],0)
        p=load_presets();raw={'items':[dict(id='R999',allowed_roles=['layout'],metadata={'format':'Видео','direction':'Спам-звонки'}),dict(id='R998',allowed_roles=['layout'],metadata={'format':'Картинка · мем','direction':'Спам-звонки'}),dict(id='R997',allowed_roles=['layout'],metadata={'format':'Картинка','direction':'???'})]}
        self.assertEqual([r['id'] for r in E.suitable_refs(p,'spam_calls',raw)],['R998'])
    def test_refs_unique_and_layout_inactive(self):
        'L1.4'
        a=self.plan()
        refs=[r['id'] for it in a['items'] for r in it['refs']]
        self.assertEqual(len(set(refs)),len(refs));self.assertGreater(len(refs),0)
        for it in a['items']:
            self.assertEqual(C.conflict_flags(load_presets(),it),[])
            if it['composition_mode']=='layout_ref':
                self.assertTrue({'framing','text_side'}<=set(E.inactive(it)))
                self.assertNotIn('text_side_vs_composition',C.semantic_flags(load_presets(),it))
    def test_flags_even_explicit_defaults_are_args3(self):
        for flag,args in [('--variants',['1']),('--ratios',['1:1']),('--format',['character_text']),('--hook',['hi']),('--hook-id',['H002']),('--concept',['C01']),('--concepts',['C01,C02']),('--from-file',['missing']),('--spread',[]),('--vary',['scene']),('--model',['chatgpt']),('--allow-risky',[]),('--include-losers',[])]:
            with self.subTest(flag=flag):
                self.assertEqual(self.cli('plan','--explore','--n','24',flag,*args)[0],3)
        self.assertFalse(self.out.exists())
    def test_filter_quota_refusal_code2(self):
        code,_,err=self.cli('plan','--explore','--n','24','--profiles','home_ugc')
        self.assertEqual(code,2);self.assertIn('Не хватает',err)
        self.assertEqual(self.cli('plan','--explore','--n','3')[0],3)
    def test_plan_free_unattended_refusal_show(self):
        with patch('subprocess.Popen',side_effect=AssertionError('no process in planning')):
            code,out,err=self.cli('plan','--explore','--n','24','--no-refs')
            self.assertEqual(code,0,err)
            batch=read_json(next(self.out.glob('*/batch.json')))
            self.assertTrue(all(i['model']=='chatgpt_imagegen' for i in batch['items']))
            self.assertEqual(batch['est_credits'],0)
            self.assertFalse(list(self.out.glob('*/jobs.json')))
            self.assertIn('Неактивные оси',self.cli('show','--batch',str(self.out/batch['batch_id']))[1])
        with patch.dict(os.environ,FACTORY_UNATTENDED='1'):
            self.assertEqual(self.cli('plan','--explore','--n','24')[0],3)
    def test_four_and_sixty_exact(self):
        for n in (4,60):
            a=self.plan(n,no_refs=True)
            self.assertEqual(len(a['items']),n)
            self.assertLessEqual(max(Counter(i['profile_id'] for i in a['items']).values()),a['profile_quota'])
    def test_full_golden_rev1_rev2_and_parent(self):
        'CALL.1 CALL.9'
        for row in json.loads((ROOT/'tests/fixtures/prompts38_golden.json').read_text('utf-8')):
            p=configure(load_presets(),row['rev'])
            if row['concept']:
                c=next(c for c in p['concepts'] if c['id']==row['concept'])
                item=F.plan_items(p,C.concept_slots(p,c,1,None,['9:16'],{}),1,'AIF',False,'chatgpt')[0]
            else:
                item=F.plan_items(p,[(('spam_calls','character_text','woman_55','iphone_ugc',F.pick_hook(p,'spam_calls','character_text',0,False)),'1:1')],1,'AIF',False,'chatgpt')[0]
            self.assertEqual(item['prompt'].encode(),row['prompt'].encode())
            self.assertEqual(hashlib.sha256(item['prompt'].encode()).hexdigest(),row['sha256'])
            self.assertEqual(configure(load_presets(),parent=item)['_production']['prompt_rev'],row['rev'])
    def test_rev3_protection_typography_and_brand(self):
        'L1.6 L1.8'
        p=load_presets()
        for it in self.plan(no_refs=True)['items']:
            self.assertIn(QUALITY,it['prompt']);self.assertIn(TEXT_NEGATIVE,it['prompt'])
            self.assertIn(it['typography'].rstrip('.'),it['prompt'])
            self.assertIn('empty zone of the scene',it['prompt'])
            self.assertNotIn('generic system fonts',it['prompt'])
            s=deepcopy(it['effective_snapshot']);s['brand']='on'
            # Wave 41 (BRIEF-41 C4): a new order keeps its profile font under brand=on (palette/CTA only);
            # a saved pre-41 snapshot keeps the exact old prompt, where brand=on means Geist.
            legacy=deepcopy(s);legacy.pop('execution_controls_version',None)
            prompt=build_concept_prompt(p,legacy)
            self.assertIn('Geist',prompt);self.assertNotIn(it['typography'].rstrip('.'),prompt)
            if s.get('execution_controls_version')==41:
                current=build_concept_prompt(p,s)
                self.assertIn(s['exploration_profile']['typography'].rstrip('.'),current);self.assertNotIn('Geist',current)
            self.assertNotIn('generic system fonts',prompt)
            self.assertIn('typography',E.inactive(dict(it,brand='on')))
    def test_profile_scene_and_schema_integrity(self):
        p=load_presets();self.assertEqual(C.validate_concepts(p),[])
        before=read_json(ROOT/'tests/fixtures/before38_hashes.json')
        base=ROOT/'tests/fixtures/scenes_before38.json'  # frozen pre-wave-38 scenes (was a staging-only path)
        original=read_json(base)
        self.assertEqual({k:v for k,v in p['scenes'].items() if k in original},original)
        self.assertLessEqual(len(p['scenes'])-len(original),8)
        self.assertTrue(any(s.get('headshot_compatible') for s in p['scenes'].values()))

class Studio(Base):
    def ctx(self,n=12):
        order=dict(id='STU-20261007-001',mode='explore',media='static',prompt_rev=3,version=1,answers={'n':dict(value=n,by='max')},runs={},approvals={},history=[])
        return S.Ctx(order,self.out,self.state,self.orders)
    def sample(self,ctx):
        card=S.build_card(ctx);self.assertEqual(len(card['elements']),int(ctx.answer('n')))
        S.approve(ctx,'card','TEST Max approves card')
        run=S.go(ctx,'sample')['run'];batch=read_json(self.out/run['batch']/'batch.json')
        self.assertEqual(len(batch['items']),4);self.assertEqual(len({i['profile_id'] for i in batch['items']}),4)
        self.delivered(self.out/run['batch'],batch)
        return run,batch
    def test_full_card_sample_review_exact_remainder(self):
        'L1.3'
        ctx=self.ctx(12);run,batch=self.sample(ctx)
        frozen=deepcopy(ctx.order['frozen_plan'])
        review=S.review(ctx,'approve','TEST Max samples okay')
        self.assertEqual(len(review['files']),4)
        with self.assertRaises(S.Refusal):S.approve(ctx,'pack','TEST',0,7)
        S.approve(ctx,'pack','TEST Max remaining eight',0,8)
        pack=S.go(ctx,'pack')['run'];made=read_json(self.out/pack['batch']/'batch.json')
        expected=[it for it in frozen['items'] if it['id'] not in ctx.order['sample_ids']]
        self.assertEqual([i['prompt'] for i in made['items']],[i['prompt'] for i in expected])
        self.assertEqual([i['id'] for i in made['items']],[i['id'] for i in expected])
        self.assertEqual(ctx.order['frozen_plan'],frozen)
        self.assertIn('--confirm-images 8',pack['button'])
    def test_sample_swap_invalidates_approval(self):
        ctx=self.ctx();run,batch=self.sample(ctx);S.review(ctx,'approve','TEST Max');S.approve(ctx,'pack','TEST Max',0,8)
        rec=read_json(self.state/'registry.json')['items'][batch['items'][2]['id']]
        (self.out/run['batch']/rec['local_path']).write_bytes(png(3,3))
        self.assertFalse(S.build_card(ctx)['sample']['review_valid'])
        with self.assertRaises(S.Refusal):S.go(ctx,'pack')
    def test_drop_only_delete_reapprove_re_review_no_regeneration(self):
        ctx=self.ctx(12);run,batch=self.sample(ctx);S.review(ctx,'approve','TEST Max')
        original=deepcopy(ctx.order['frozen_plan']);sample=ctx.order['sample_ids'][:]
        drop=original['items'][-1]['profile_id'];S.set_answer(ctx,'drop_profiles',drop)
        self.assertEqual(ctx.order['frozen_plan'],original);self.assertEqual(ctx.order['sample_ids'],sample)
        with self.assertRaises(S.Refusal):S.go(ctx,'sample')
        with self.assertRaises(S.Refusal):S.approve(ctx,'pack','TEST',0,len(X.remaining(ctx)))
        S.approve(ctx,'card','TEST Max new card');S.review(ctx,'approve','TEST Max same four new version')
        rest=X.remaining(ctx);S.approve(ctx,'pack','TEST Max remaining',0,len(rest));pack=S.go(ctx,'pack')['run']
        self.assertEqual(pack['items'],[i['id'] for i in rest])
        with self.assertRaises(S.Refusal):S.set_answer(ctx,'drop_profiles',drop)
    def test_zero_remaining_closes_and_never_empty_batch(self):
        for n in (4,8):
            ctx=self.ctx(n);run,batch=self.sample(ctx)
            if n==8:
                S.set_answer(ctx,'drop_profiles',','.join({i['profile_id'] for i in X.remaining(ctx)}));S.approve(ctx,'card','TEST Max')
            S.review(ctx,'approve','TEST Max')
            self.assertEqual(ctx.order['status'],'closed')
            before=set(self.out.glob('*/batch.json'))
            with self.assertRaises(S.Refusal):S.approve(ctx,'pack','TEST',0,0)
            with self.assertRaises(S.Refusal):S.go(ctx,'pack')
            self.assertEqual(before,set(self.out.glob('*/batch.json')))
    def test_frozen_not_recomputed_on_date_or_presets_change(self):
        ctx=self.ctx();a=S.build_card(ctx)
        with patch.dict(os.environ,FACTORY_NOW='2026-11-07T00:00:00+03:00'),patch.object(E,'plan',side_effect=AssertionError('replan forbidden')):
            b=S.build_card(ctx)
        self.assertEqual(a['plan_sha256'],b['plan_sha256'])
    def test_resume_button_and_confirmation_use_only_remaining(self):
        ctx=self.ctx(12);self.sample(ctx);S.review(ctx,'approve','TEST Max');S.approve(ctx,'pack','TEST Max',0,8)
        run=S.go(ctx,'pack')['run'];bdir=self.out/run['batch'];batch=read_json(bdir/'batch.json')
        self.delivered(bdir,dict(batch,items=batch['items'][:2]))
        self.assertIn('--confirm-images 6',X.button(ctx,run))
        from executors import chatgpt_codex as executor
        from hf_cli import ArgError
        fake=self.root/'confirm_fake.py';fake.write_text('# TEST ONLY; run_item mocked\n',encoding='utf-8')
        S.save_order(self.orders,ctx.order)
        with patch.dict(os.environ,FACTORY_CODEX_BIN=str(fake)):
            with self.assertRaisesRegex(ArgError,'images to send: 6'):executor.submit_batch(bdir,self.state,8)
        code,out,err=self.cli('status','--batch',str(bdir))
        self.assertEqual(code,0,err);self.assertIn('готово 2 из 8',out);self.assertIn('--confirm-images 6',out)
        with patch.dict(os.environ,FACTORY_CODEX_BIN=str(fake)),patch.object(executor,'availability',return_value={'available':True}),patch.object(executor,'run_item',return_value=('completed',{})) as send:
            self.assertIsNotNone(executor.binary());executor.submit_batch(bdir,self.state,6,log=lambda _:None)
            self.assertEqual(send.call_count,6)
            self.assertEqual([call.args[2]['id'] for call in send.call_args_list],[it['id'] for it in batch['items'][2:]])
    def test_legacy_revision_fieldless_and_like(self):
        self.assertEqual(S.prompt_rev_of(argparse.Namespace(order={})),1)
        self.assertEqual(S.prompt_rev_of(argparse.Namespace(order={'prompt_rev':3})),3)
        self.orders.mkdir();old=dict(id='STU-20261007-001',media='static',answers={},history=[])
        S.save_order(self.orders,old)
        code,_,err=self.cli('studio','new','--like',old['id'],'--orders',str(self.orders),'--json')
        self.assertEqual(code,0,err)
        made=S.load_order(self.orders,'STU-20261007-002');self.assertEqual(made['prompt_rev'],1)

class VerdictAndOutput(Base):
    def setup_batch(self,n=12):
        batch=E.save_plan(self.plan(n,no_refs=True),self.out,self.state);bdir=self.out/batch['batch_id'];self.delivered(bdir,batch)
        return bdir,batch
    def test_group_bad_middle_and_stale_binding_no_partial(self):
        bdir,b=self.setup_batch();ids=[it['id'] for it in b['items'][:3]]
        before=(self.state/'registry.json').read_bytes()
        code,_,_=self.cli('verdict','--batch',str(bdir),'--ids',','.join([ids[0],'AIF_999_v1_1x1',ids[2]]),'--v','approve')
        self.assertEqual(code,4);self.assertEqual(before,(self.state/'registry.json').read_bytes());self.assertFalse((bdir/'verdicts.json').exists())
        registry=read_json(self.state/'registry.json');registry['items'][ids[1]]['job_id']='stale';write_json(self.state/'registry.json',registry)
        before=(self.state/'registry.json').read_bytes()
        self.assertEqual(self.cli('verdict','--batch',str(bdir),'--ids',','.join(ids),'--v','approve')[0],4)
        self.assertEqual(before,(self.state/'registry.json').read_bytes())
    def test_hash_single_group_and_changed_file(self):
        bdir,b=self.setup_batch();ids=[it['id'] for it in b['items'][:3]]
        for args in (['--id',ids[0]],['--ids',','.join(ids[1:])]):
            self.assertEqual(self.cli('verdict','--batch',str(bdir),*args,'--v','approve','--reviewer','max','--reason','TEST okay')[0],0)
        payload=read_json(bdir/'verdicts.json');registry=read_json(self.state/'registry.json')
        for iid in ids:
            rec=registry['items'][iid];sha=hashlib.sha256((bdir/rec['local_path']).read_bytes()).hexdigest()
            self.assertEqual(payload['verdicts'][iid]['file_sha256'],sha);self.assertEqual(rec['verdict_file_sha256'],sha)
        rec=registry['items'][ids[0]];(bdir/rec['local_path']).write_bytes(png(3,3));self.assertFalse(O.ready(rec,bdir)[0])
    def test_crash_recovery_rolls_forward_all(self):
        bdir,b=self.setup_batch();ids=[it['id'] for it in b['items'][:3]]
        def crash():raise RuntimeError('TEST crash after verdicts before registry')
        with self.assertRaises(RuntimeError):commit(b,bdir,self.state,ids,'approve','TEST','max',checkpoint=crash)
        self.assertFalse(read_json(self.state/'registry.json')['items'][ids[0]].get('verdict'))
        self.assertEqual(self.cli('status','--batch',str(bdir))[0],0)
        self.assertTrue(all(read_json(self.state/'registry.json')['items'][iid]['verdict']=='approve' for iid in ids))
        self.assertFalse(recover(self.state,bdir))
    def test_import_binds_png_and_refuses_stale_export(self):
        bdir,b=self.setup_batch();iid=b['items'][0]['id']
        rec=read_json(self.state/'registry.json')['items'][iid]
        viewed=hashlib.sha256((bdir/rec['local_path']).read_bytes()).hexdigest()
        write_json(bdir/'verdicts.json',{'batch_id':b['batch_id'],'verdicts':{iid:dict(v='approve',job=rec['job_id'],file_sha256=viewed)}})
        self.assertEqual(self.cli('verdicts','--batch',str(bdir))[0],0)
        rec=read_json(self.state/'registry.json')['items'][iid]
        sha=hashlib.sha256((bdir/rec['local_path']).read_bytes()).hexdigest()
        self.assertEqual(rec['verdict_file_sha256'],sha)
        write_json(bdir/'verdicts.json',{'batch_id':b['batch_id'],'verdicts':{
            iid:dict(v='reject',job=rec['job_id'],file_sha256='0'*64)}})
        before=(self.state/'registry.json').read_bytes()
        self.assertEqual(self.cli('verdicts','--batch',str(bdir))[0],4)
        self.assertEqual((self.state/'registry.json').read_bytes(),before)
    def test_failed_no_png_null_hash_reject_rework(self):
        bdir,b=self.setup_batch();iid=b['items'][0]['id'];registry=read_json(self.state/'registry.json');rec=registry['items'][iid]
        (bdir/rec['local_path']).unlink();rec.update(status='failed',local_path=None);write_json(self.state/'registry.json',registry)
        jobs=read_json(bdir/'jobs.json');jobs['jobs']['0']['status']='failed';write_json(bdir/'jobs.json',jobs)
        rows=read_json(bdir/'results.json');rows[0]['status']='failed';write_json(bdir/'results.json',rows)
        for v in ('reject','rework'):
            self.assertEqual(self.cli('verdict','--batch',str(bdir),'--id',iid,'--v',v)[0],0)
            decision=read_json(bdir/'verdicts.json')['verdicts'][iid];self.assertIsNone(decision['file_sha256']);self.assertTrue(decision['file_binding_reason'])
    def test_album_stable_pages_flags_status_remaining(self):
        bdir,b=self.setup_batch(24)
        for page,need in ((1,10),(2,10),(3,4)):
            code,out,err=self.cli('album','--batch',str(bdir),'--page',str(page),'--json')
            self.assertEqual(code,0,err);data=json.loads(out);self.assertEqual(len(data['items']),need)
            self.assertEqual([r['id'] for r in data['items']],[it['id'] for it in b['items'][(page-1)*10:page*10]])
            self.assertTrue(all(' · ' in r['caption_ru'] for r in data['items']))
        status=self.cli('status','--batch',str(bdir))[1];self.assertIn('готово 24 из 24',status)
    def test_album_refuses_before_gen_finishes(self):
        b=E.save_plan(self.plan(8,no_refs=True),self.out,self.state);bdir=self.out/b['batch_id']
        for extra in ([],['--page','1']):
            code,_,err=self.cli('album','--batch',str(bdir),*extra,'--json')
            self.assertEqual(code,4);self.assertIn('завершения',err)
    def test_exact_image_confirmation_and_no_paid_fallback(self):
        from executors import chatgpt_codex as executor
        from hf_cli import ArgError
        b=E.save_plan(self.plan(8,no_refs=True),self.out,self.state);bdir=self.out/b['batch_id']
        fake=self.root/'confirm_fake.py';fake.write_text('# TEST ONLY; run_item mocked\n',encoding='utf-8')
        with patch.dict(os.environ,FACTORY_CODEX_BIN=str(fake)):
            self.assertIsNotNone(executor.binary())
            for n in (None,0,4,9):
                with self.assertRaisesRegex(ArgError,'images to send: 8'):executor.submit_batch(bdir,self.state,n)
        self.assertFalse((bdir/'jobs.json').exists())
        with patch.dict(os.environ,FACTORY_UNATTENDED='1'):
            with self.assertRaisesRegex(ArgError,'FACTORY_UNATTENDED=1'):executor.submit_batch(bdir,self.state,8)
        with patch.dict(os.environ,FACTORY_CODEX_BIN=str(fake)),patch.object(executor,'availability',return_value={'available':True}),patch.object(executor,'run_item',return_value=('completed',{})) as send:
            executor.submit_batch(bdir,self.state,8,log=lambda _:None)
            self.assertEqual(send.call_count,8)
            self.assertEqual([call.args[2]['id'] for call in send.call_args_list],[it['id'] for it in b['items']])
    def test_dupes_no_ffmpeg_advisory_does_not_change_ready_album(self):
        bdir,b=self.setup_batch();before=P.album(bdir,self.state)
        with patch.object(D.shutil,'which',return_value=None):data=D.inspect(bdir,self.state,0)
        self.assertTrue(all(w['status']=='unchecked' for w in data['visual_warnings'].values()))
        self.assertEqual(P.album(bdir,self.state),before)
        self.assertNotIn('_qa',read_json(bdir/'batch.json'))
    def test_dhash_same_shifted_different_synthetic_pixels_cache(self):
        a=bytes(x*20 for y in range(8) for x in range(9));shifted=bytes(min(255,x*20+10) for y in range(8) for x in range(9));different=bytes(255-x for x in a)
        self.assertEqual(D.dhash(a),D.dhash(shifted));self.assertEqual((int(D.dhash(a),16)^int(D.dhash(different),16)).bit_count(),64)
        path=self.root/'test.png';path.write_bytes(png(2,2));cache={}
        with patch.object(D.subprocess,'run',return_value=argparse.Namespace(stdout=a)) as run:
            self.assertEqual(D.image_hash(path,cache,'fake-ffmpeg'),D.image_hash(path,cache,'fake-ffmpeg'));self.assertEqual(run.call_count,1)
        self.assertTrue(all(key.startswith(D.ALGORITHM) for key in cache))
    def test_dupes_synthetic_pngs_fake_ffmpeg_and_sha_cache(self):
        import struct,zlib
        bdir,b=self.setup_batch()
        gray=[bytes(x*20 for y in range(8) for x in range(9)),bytes(min(255,x*20+10) for y in range(8) for x in range(9)),bytes(255-x*20 for y in range(8) for x in range(9))]
        def chunk(kind,data):return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
        paths=[]
        registry=read_json(self.state/'registry.json')['items']
        for it,pixels in zip(b['items'],gray):
            path=bdir/registry[it['id']]['local_path']
            raw=b''.join(b'\0'+pixels[y*9:(y+1)*9] for y in range(8))
            path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',9,8,8,0,0,0,0))+chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b''));paths.append(path)
        def decode(args,**kw):
            path=Path(args[args.index('-i')+1])
            return argparse.Namespace(stdout=gray[paths.index(path)] if path in paths else gray[2])
        with patch.object(D.shutil,'which',return_value='ffmpeg'),patch.object(D.subprocess,'run',side_effect=decode):
            result=D.inspect(bdir,self.state,0)
        ids=[it['id'] for it in b['items'][:3]];warnings=result['visual_warnings']
        self.assertIn(ids[1],{r['id'] for r in warnings[ids[0]]['matches']})
        self.assertNotIn(ids[2],{r['id'] for r in warnings[ids[0]]['matches']})
        self.assertTrue(read_json(self.state/'visual_hashes.json'))
    def test_marked_ffmpeg_synthetic_png_dupes(self):
        if os.environ.get('FACTORY_TEST_FFMPEG')!='1':
            self.skipTest('marked ffmpeg-dependent synthetic PNG dHash integration')
        bdir,b=self.setup_batch();data=D.inspect(bdir,self.state,0)
        self.assertTrue(any(w.get('matches') for w in data['visual_warnings'].values()))
