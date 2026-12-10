"""Failing-first reproductions of REVIEW-38-r1 + Claude's memory finding."""
import argparse
import ast
from copy import deepcopy
import hashlib
import inspect
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import unittest
from unittest.mock import patch

from factory.tests.test_brief38 import Base, ROOT, F, E, S, X, O, J, read_json, write_json, png
from verdict_tx import commit, recover


class Findings(Base):
    def ctx(self):
        return S.Ctx(dict(id='STU-20261007-001',mode='explore',media='static',prompt_rev=3,
                         version=1,answers={'n':dict(value=12,by='max')},runs={},approvals={},history=[]),
                     self.out,self.state,self.orders)

    def sample(self,ctx):
        S.build_card(ctx);S.approve(ctx,'card','TEST Max')
        run=S.go(ctx,'sample')['run'];bdir=self.out/run['batch'];b=read_json(bdir/'batch.json')
        self.delivered(bdir,b)
        return bdir,b

    def pack(self):
        ctx=self.ctx();self.sample(ctx);S.review(ctx,'approve','TEST Max');S.approve(ctx,'pack','TEST Max',0,8)
        run=S.go(ctx,'pack')['run'];S.save_order(self.orders,ctx.order)
        return ctx,self.out/run['batch']

    def batch(self):
        b=E.save_plan(self.plan(8,no_refs=True),self.out,self.state);bdir=self.out/b['batch_id']
        self.delivered(bdir,b);return bdir,b

    def test_f01_resume_rechecks_revoked_and_stale_consents(self):
        ctx,bdir=self.pack()
        original=deepcopy(ctx.order)
        mutations=[lambda ap:ap.update(card=None),lambda ap:ap.update(pack=None),
                   lambda ap:ap['sample_review'].update(v='reject'),
                   lambda ap:ap['pack'].update(plan_sha256='stale'),
                   lambda ap:ap['pack'].update(version=99)]
        for mutate in mutations:
            ctx.order=deepcopy(original);mutate(ctx.order['approvals'])
            with self.assertRaises(S.Refusal):S.go(ctx,'pack')
            self.assertNotIn('--confirm-images',S.build_card(ctx)['next'])
        ctx.order=original
        self.assertIn('--confirm-images 8',S.go(ctx,'pack')['next'])

    def test_f01_executor_rechecks_studio_binding_before_send(self):
        from executors import chatgpt_codex as executor
        import hf_cli as H
        ctx,bdir=self.pack();ctx.order['approvals']['pack']=None;S.save_order(self.orders,ctx.order)
        with patch.object(executor,'binary',return_value=Path('fake.py')),patch.object(executor,'availability',return_value={'available':True}),patch.object(executor,'run_item',return_value=('submission_failed',{'error':'fake boundary'})) as send:
            with self.assertRaisesRegex(H.ArgError,'studio|студи|соглас'):executor.submit_batch(bdir,self.state,8)
            send.assert_not_called()

    def test_f02_drop_requires_completed_samples_and_preserves_four(self):
        ctx=self.ctx();plan=X.frozen(ctx);drop=plan['items'][0]['profile_id']
        before=deepcopy(ctx.order)
        with self.assertRaisesRegex(S.Refusal,'образц'):S.set_answer(ctx,'drop_profiles',drop)
        self.assertEqual(before,ctx.order)
        S.approve(ctx,'card','TEST');S.go(ctx,'sample')
        with self.assertRaisesRegex(S.Refusal,'образц'):S.set_answer(ctx,'drop_profiles',drop)
        run=ctx.order['runs']['sample'];self.delivered(self.out/run['batch'],read_json(self.out/run['batch']/'batch.json'))
        samples=ctx.order['sample_ids'][:];S.set_answer(ctx,'drop_profiles',drop)
        self.assertTrue(set(samples)<=set(i['id'] for i in S.build_card(ctx)['elements']))
        self.assertFalse(any(i['profile_id']==drop for i in X.remaining(ctx)))

    def test_f03_verdict_rejects_neighbor_file_even_with_same_bytes(self):
        bdir,b=self.batch();a,c=[it['id'] for it in b['items'][:2]]
        reg=read_json(self.state/'registry.json');reg['items'][a]['local_path']=reg['items'][c]['local_path'];write_json(self.state/'registry.json',reg)
        before=(self.state/'registry.json').read_bytes()
        with self.assertRaisesRegex(ValueError,'artifact|артефакт'):commit(b,bdir,self.state,[a],'approve','TEST','max')
        self.assertEqual(before,(self.state/'registry.json').read_bytes())

    def test_f03_sample_rejects_alias_and_changed_ingest_hash(self):
        ctx=self.ctx();bdir,b=self.sample(ctx);a,c=[it['id'] for it in b['items'][:2]]
        reg=read_json(self.state/'registry.json');original=deepcopy(reg)
        reg['items'][a]['local_path']=reg['items'][c]['local_path'];write_json(self.state/'registry.json',reg)
        with self.assertRaisesRegex(S.Refusal,'artifact|артефакт'):X.artifact(ctx)
        write_json(self.state/'registry.json',original)
        (bdir/original['items'][a]['local_path']).write_bytes(png(3,3))
        with self.assertRaisesRegex(S.Refusal,'artifact|артефакт'):X.artifact(ctx)

    def test_f04_legacy_import_stays_unbound(self):
        bdir,b=self.batch();iid=b['items'][0]['id'];rec=read_json(self.state/'registry.json')['items'][iid]
        write_json(bdir/'legacy.json',{'batch_id':b['batch_id'],'verdicts':{iid:dict(v='approve',job=rec['job_id'])}})
        self.assertEqual(self.cli('verdicts','--batch',str(bdir),'--file',str(bdir/'legacy.json'))[0],0)
        rec=read_json(self.state/'registry.json')['items'][iid]
        self.assertIsNone(rec['verdict_file_sha256']);self.assertFalse(O.ready(rec,bdir)[0])

    def test_f04_gallery_carries_viewed_sha_and_import_checks_it(self):
        bdir,b=self.batch();iid=b['items'][0]['id'];rec=read_json(self.state/'registry.json')['items'][iid]
        sha=hashlib.sha256((bdir/rec['local_path']).read_bytes()).hexdigest()
        self.assertEqual(self.cli('gallery','--batch',str(bdir))[0],0)
        page=(bdir/'gallery.html').read_text(encoding='utf-8')
        self.assertIn('data-file-sha256="'+sha+'"',page)
        self.assertIn('file_sha256:el.dataset.fileSha256',O.GALLERY_JS)
        self.assertIn('x.file_sha256===el.dataset.fileSha256',O.GALLERY_JS)
        write_json(bdir/'import.json',{'batch_id':b['batch_id'],'verdicts':{iid:dict(v='approve',job=rec['job_id'],file_sha256=sha)}})
        self.assertEqual(self.cli('verdicts','--batch',str(bdir),'--file',str(bdir/'import.json'))[0],0)
        (bdir/rec['local_path']).write_bytes(png(3,3))
        before=(self.state/'registry.json').read_bytes()
        self.assertEqual(self.cli('verdicts','--batch',str(bdir),'--file',str(bdir/'import.json'))[0],4)
        self.assertEqual(before,(self.state/'registry.json').read_bytes())

    def crash(self,bdir,b):
        def stop():raise RuntimeError('TEST crash')
        with self.assertRaises(RuntimeError):commit(b,bdir,self.state,[b['items'][0]['id']],'approve','TEST','max',checkpoint=stop)

    def test_f05_recovery_merges_only_touched_ids(self):
        bdir,b=self.batch();self.crash(bdir,b)
        reg=read_json(self.state/'registry.json');reg['items']['NEW_AFTER_CRASH']={'revision':1};reg['next_concept']=999
        reg['items'][b['items'][1]['id']]['untouched']='keep';write_json(self.state/'registry.json',reg)
        recover(self.state,bdir);after=read_json(self.state/'registry.json')
        self.assertEqual(after['items']['NEW_AFTER_CRASH'],{'revision':1});self.assertEqual(after['next_concept'],999)
        self.assertEqual(after['items'][b['items'][1]['id']]['untouched'],'keep')

    def test_f05_recovery_refuses_changed_source_record_without_writes(self):
        bdir,b=self.batch();self.crash(bdir,b)
        reg=read_json(self.state/'registry.json');reg['items'][b['items'][0]['id']]['job_id']='new-version';write_json(self.state/'registry.json',reg)
        before=(self.state/'registry.json').read_bytes()
        with self.assertRaisesRegex(ValueError,'version|верси'):recover(self.state,bdir)
        self.assertEqual(before,(self.state/'registry.json').read_bytes())

    def test_f05_writer_checks_pending_inside_lock(self):
        from core import state_lock
        bdir,b=self.batch();self.crash(bdir,b)
        with self.assertRaisesRegex(ValueError,'pending|незаверш'):
            with state_lock(self.state):pass

    def test_f06_invalid_more_has_no_transaction(self):
        bdir,b=self.batch();iid=b['items'][0]['id'];before=(self.state/'registry.json').read_bytes()
        code,_,err=self.cli('verdict','--batch',str(bdir),'--id',iid,'--v','rework','--more','nonexistent_axis=1')
        self.assertEqual(code,4,err);self.assertEqual(before,(self.state/'registry.json').read_bytes())
        self.assertFalse((bdir/'verdicts.json').exists());self.assertFalse((self.state/'verdict-transaction.json').exists())

    def test_f07_full_prompts_have_one_text_placement_owner(self):
        from prompt_builder import build_concept_prompt
        p=__import__('prompt_builder').load_presets();it=self.plan(8,no_refs=True)['items'][0]
        s=deepcopy(it['effective_snapshot'])
        for mode in ('controlled','layout_ref'):
            s['composition_mode']=mode
            s['refs']=[] if mode=='controlled' else [dict(id='RTEST',role='layout',path='test.png',sha256='0'*64)]
            prompt=build_concept_prompt(p,s)
            self.assertNotIn('  ',prompt)
            if mode=='controlled':self.assertIn('Place all supplied text in the empty zone of the scene',prompt)
            else:
                self.assertNotIn('empty zone of the scene',prompt)
                self.assertIn('inside that container where Image 1 has its text',prompt)
                self.assertIn('never on faces, hands or busy backgrounds',prompt)

    def test_f08_all_profiles_reject_conflicting_light_and_time(self):
        p=__import__('prompt_builder').load_presets()
        self.assertNotIn('S24',p['visual_profiles'][0]['scenes']);self.assertNotIn('S27',p['visual_profiles'][0]['scenes'])
        self.assertEqual(E.validate_profiles(p),[])
        for profile in p['visual_profiles']:
            bad=deepcopy(p);target=next(x for x in bad['visual_profiles'] if x['id']==profile['id'])
            target['style']='iphone_ugc';target['scenes']=['S24']
            self.assertTrue(any(profile['id'] in e and 'light' in e for e in E.validate_profiles(bad)),profile['id'])

    def test_f09_confirmation_tests_use_specific_errors_and_fake_binary(self):
        from factory.tests.test_brief38 import Studio,VerdictAndOutput
        for method in (Studio.test_resume_button_and_confirmation_use_only_remaining,VerdictAndOutput.test_exact_image_confirmation_and_no_paid_fallback):
            source=inspect.getsource(method)
            self.assertNotIn('assertRaises(Exception)',source)
            self.assertIn('ArgError',source);self.assertIn('binary',source);self.assertIn('run_item',source)

    def test_f10_unmarked_process_is_error_and_bypass_is_denied(self):
        if 'offline38' not in sys.modules:
            self.skipTest('нужен run38: guard и окружение дочерних процессов')
        import offline38 as guard
        commands=[('ffmpeg',['ffmpeg','-version'],None,None),
                  ('powershell',['powershell','-Command','Set-Content ../unsafe x'],None,None),
                  (sys.executable,[sys.executable,'-S','-c','pass'],None,{}),
                  (sys.executable,[sys.executable,'-c','pass'],None,None)]
        with guard.expected_denials('f10 negative subprocess policy tests'):
            for command in commands:
                try:guard.audit('subprocess.Popen',command)
                except PermissionError:pass
                except Exception as exc:self.fail('must be PermissionError, got '+type(exc).__name__)
                else:self.fail('guard accepted '+str(command))

    def test_f10_guard_survives_env_replacement_and_grandchildren(self):
        if 'offline38' not in sys.modules:
            self.skipTest('нужен run38: guard и окружение дочерних процессов')
        import offline38 as guard
        child="import os;from pathlib import Path\ntry: (Path(os.environ['FACTORY_TEST_ROOT']).parent/'forbidden-child.txt').write_text('x')\nexcept PermissionError: print('child guarded')\nelse: raise SystemExit(9)\n"
        grandchild=[sys.executable,'-c',child]
        parent="import subprocess,sys\nr=subprocess.run("+repr(grandchild)+",env={},capture_output=True,text=True)\nprint(r.stdout)\nsys.exit(r.returncode)\n"
        command=[sys.executable,'-c',parent]
        with guard.expected_denials('f10 child inheritance negative test'),guard.allow_command(command),guard.allow_command(grandchild):
            result=subprocess.run(command,env={},capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr);self.assertIn('child guarded',result.stdout)
        records=[__import__('json').loads(line) for path in Path(guard.REQUIRED['FACTORY_TEST_DENIAL_DIR']).glob('*.jsonl') for line in path.read_text(encoding='utf-8').splitlines()]
        self.assertTrue(any(r['pid']!=os.getpid() and r['expected']=='f10 child inheritance negative test' for r in records))

    def test_f11_explore_manual_commands_parse_with_required_bindings(self):
        section=(ROOT/'HERMES.md').read_text(encoding='utf-8').split('## Агент CP')[0]
        commands=re.findall(r'`([^`]+)`',section)
        count=0
        for command in commands:
            if not command.startswith('python '):continue
            argv=shlex.split(command.replace('<id>','STU-20261007-001').replace('<dir>','factory/out/TEST').replace('<sample-dir>','factory/out/SAMPLE').replace('<pack-dir>','factory/out/PACK').replace('<M>','8').replace('<R>','6'))
            self.assertEqual(argv[:5],['python','-B','-X','utf8','factory/factory.py'])
            try:a=F.build_parser().parse_args(argv[5:])
            except SystemExit:self.fail('unparseable command '+command)
            if a.cmd=='studio' and a.action!='new':self.assertTrue(a.order,command)
            count+=1
        self.assertGreaterEqual(count,14)

    def test_f12_explore_rejects_abbreviated_incompatible_flags(self):
        for extra in (['--mod','default'],['--vari','5'],['--model=default'],['--variants','5'],['--no-ref']):
            code,_,err=self.cli('plan','--explore','--n','8','--no-refs',*extra)
            self.assertEqual(code,3,err)
        self.assertFalse(list(self.out.glob('*/batch.json')))

    def test_f13_memory_unavailable_and_top_three_against_plan(self):
        p=__import__('prompt_builder').load_presets();items=self.plan(8,no_refs=True)['items']
        data=E.diversity(p,items,[])
        self.assertEqual(data['memory_records'],0);self.assertIn('память недоступна (0 записей с батчами)',E.summary(data))
        memory=[dict(persona='woman_55',scene='S11') for _ in range(7)]+[dict(persona='man_48',scene='S20') for _ in range(3)]
        data=E.diversity(p,items,memory)
        self.assertEqual(data['memory_records'],10)
        self.assertEqual(data['memory_top3']['persona'][0],dict(value='woman_55',memory=7,plan=sum(i['persona']=='woman_55' for i in items)))
        self.assertIn('Записей памяти: 10',E.summary(data))
