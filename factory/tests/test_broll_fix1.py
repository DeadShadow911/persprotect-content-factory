"""BRIEF-54: behavioral regressions; synthetic bytes, fake OCR/transport, no generation."""
from copy import deepcopy
import contextlib
import io
import json
from pathlib import Path
import socket
import unittest
from unittest.mock import patch

import broll as B
import broll_plan as P
import broll_prompts as C
import broll_refs as R
import broll_request as Q
import broll_qa as V
import hf_cli as H
import jobs
import lesson_models as M
import vif_ledger as L
from core import read_json, write_json
from provider_request import file_sha
from factory.tests import test_broll_gate as gate
from factory.tests.test_imagecheck import png


class Fix1(unittest.TestCase):
    def setUp(self):
        self.g = gate.BrollGate()
        self.g.setUp()
        self.addCleanup(self.g.doCleanups)
        self.f = self.g.f
        self.root, self.out, self.state = self.g.root, self.g.out, self.g.state
        for target in ('socket.socket.connect','socket.create_connection','hf_cli.run_cli'):
            mocked = patch(target, side_effect=AssertionError('network/generator forbidden in fix1'))
            mocked.start()
            self.addCleanup(mocked.stop)

    @staticmethod
    def decision(sha, words='fixture Max exact decision'):
        return dict(reviewer='max', verdict='approved', sha256=sha, evidence=words)

    def test_01_register_replays_real_inspection_ignoring_only_ocr_scratch_paths(self):
        result, spec, _ = self.g.clip()
        write_json(self.root/'presets/wall_text.json',read_json(B.ROOT/'presets/wall_text.json'))
        write_json(self.root/'assets/broll/registry.json',dict(schema='persprotect.broll/v1',items=[]))
        seen = []

        def fake_frames(args):
            # Deterministic fake decoder output: different frames, identical across inspections.
            for i, value in enumerate(args):
                if str(value).endswith('.png') and args[i-1] != '-i':
                    path = Path(value)
                    self.assertTrue(path.resolve().is_relative_to(self.root))
                    path.write_bytes(b'decoded-fixture:'+path.name.encode())

        def fake_ocr(path):
            seen.append(str(path))
            return []

        info = dict(streams=[dict(codec_type='video',width=720,height=1280,avg_frame_rate='30/1',duration='6')])
        with patch.object(V,'ROOT',self.root), patch('anim_qa.probe',return_value=info), \
             patch('anim_render.run_ffmpeg',side_effect=fake_frames), patch('textcheck.ocr',side_effect=fake_ocr):
            qa = V.clip_qa(result,spec)
            self.assertEqual(qa['status'],'PASS')
            approval = self.decision(qa['sha256'])
            registered = V.register_clip(qa,approval,'fixture-fix1','max',approval['evidence'])
            self.assertEqual(registered['sha256'],qa['sha256'])
            self.assertEqual(file_sha(self.root/registered['file']),qa['sha256'])
            self.assertEqual(len({str(Path(path).parent) for path in seen}),3)
            self.assertEqual(len(read_json(self.root/'assets/broll/registry.json')['items']),1)
            # Even changing a secondary OCR text/result must not be hidden by normalization.
            tampered = deepcopy(qa)
            tampered['inspection']['samples'][0]['ocr']['ocr_attempts'][0]['raw_ocr'] = ['forged']
            with self.assertRaisesRegex(ValueError,'provenance changed'):
                V.register_clip(tampered,approval,'forged-text','max',approval['evidence'])
            with patch('textcheck.ocr',return_value=['new text']):
                with self.assertRaises(ValueError):
                    V.register_clip(qa,approval,'new-text','max',approval['evidence'])
            Path(spec['file']).write_bytes(b'replaced clip')
            with self.assertRaises(ValueError):
                V.register_clip(qa,approval,'replaced','max',approval['evidence'])
            self.assertEqual(len(read_json(self.root/'assets/broll/registry.json')['items']),1)

    def test_01_evidence_keeps_frame_hashes_text_status_and_observations(self):
        result,spec,inspection = self.g.clip()
        with patch('wall_text_broll.inspect_file',return_value=inspection), patch('anim_qa.probe',return_value={'streams':[]}):
            qa = V.clip_qa(result,spec)
        for change in (
            lambda q:q['inspection']['samples'][0].update(frame_sha256='changed'),
            lambda q:q['inspection']['samples'][0]['ocr'].update(status='FAIL'),
            lambda q:q['inspection']['samples'][0]['ocr']['ocr_attempts'][0].update(ocr_lines=['word']),
            lambda q:q['human'].update(evidence='different viewing'),
        ):
            other=deepcopy(qa);change(other)
            self.assertNotEqual(V.stable_evidence(qa),V.stable_evidence(other))

    def test_02_budget_change_cannot_open_batch_after_unknown(self):
        result,bdir = self.g.batch(budget=8)
        L.init(self.state,20,'fixture cap')
        def timeout(args,timeout=120):
            if args[:2]==['generate','create']:
                self.g.calls.append(args)
                return 124,'','unknown submission'
            return self.g.transport(args,timeout)
        self.assertEqual(self.g.submit(bdir,transport=timeout)['unknown'],[0])
        original = (bdir/'jobs.json').read_bytes()
        for amount in (8,9):
            with self.assertRaisesRegex(ValueError,'Неизвестный исход.*vif.py status / recover'):
                Q.request(result['request']['broll_contract']['plan'],'S01',
                          dict(budget_credits=amount,request_review=result['request']['request_review']),self.out,self.state)
        self.assertEqual((bdir/'jobs.json').read_bytes(),original)
        self.assertEqual(len(list(self.out.glob('LESSON-*'))),1)
        self.assertEqual(sum(c[:2]==['generate','create'] for c in self.g.calls),1)
        # Old budget-keyed caches are not a way around the same attempt identity.
        for link in self.out.glob('BROLL-REQUEST-*/batch-link.json'):
            link.unlink()
        with self.assertRaisesRegex(ValueError,'Неизвестный исход'):
            Q.request(result['request']['broll_contract']['plan'],'S01',dict(budget_credits=9),self.out,self.state)
        journal=read_json(bdir/'jobs.json');journal['jobs']['0']['status']='failed'
        write_json(bdir/'jobs.json',journal)  # fixture simulates an explicitly recovered failure
        reused=Q.request(result['request']['broll_contract']['plan'],'S01',dict(budget_credits=8),self.out,self.state)
        self.assertEqual(Path(reused['batch']['path']).parent,bdir)
        with self.assertRaisesRegex(ValueError,'Бюджет отличается'):
            Q.request(result['request']['broll_contract']['plan'],'S01',dict(budget_credits=9),self.out,self.state)

    def test_03_constraints_change_scenes_prompts_negatives_or_hold(self):
        for value in ('No phones, hands or people anywhere.',['phones','hands','people']):
            with self.assertRaisesRegex(ValueError,'must_avoid.*S01'):
                self.f.plan(mode='T2V',must_avoid=value)
        plan = self.f.plan(mode='T2V',must_show='A sealed blue folder.',must_avoid=['logos','text'])
        got = C.compile_images(plan)
        s04=next(s for s in got['shots'] if s['id']=='S04')
        self.assertIn('sealed blue folder',s04['prompt'])
        self.assertIn('sealed blue folder',s04['end_prompt'])
        self.assertIn('No logos anywhere.',s04['negative_additions'])
        self.assertIn('No text or lettering anywhere.',s04['prompt'])
        video=C.compile_video(plan,'S04')
        self.assertIn('sealed blue folder',video['prompt'])
        self.assertIn('No logos anywhere.',video['hard_constraints'])
        self.assertEqual(P.check(plan)['status'],'PASS')
        tampered=deepcopy(plan)
        for shot in tampered['shots']:
            for field in ('initial','end','framing'):
                shot[field]=shot[field].replace('sealed blue folder','opaque folder')
        self.assertIn('must_show:sealed_blue_folder',P.check(self.f.seal(tampered))['issues'])
        for field in ('must_show','must_avoid'):
            plan=self.f.plan(mode='T2V',**{field:'A mysterious indescribable promise.'})
            self.assertEqual(P.check(plan)['status'],'HOLD')
            self.assertTrue(plan['routing']['preview_only'])
            self.assertIn('Нерешённое '+field,P.report(plan))
            self.assertNotIn('самопроверка PASS',P.report(plan))
            self.assertNotIn('batch',Q.request(plan,'S01',{},self.out,self.state))
            with self.assertRaises(ValueError):Q.assemble(plan,'S01',{})
            graph=R.reference_plan(plan)
            with self.assertRaises(ValueError):R.generation_batch(graph,graph['nodes'][0]['id'],self.out,self.state)

    def test_03_check_rejects_reintroduced_ban_even_with_resealed_hash(self):
        plan=self.f.plan(mode='T2V')
        plan['brief']['must_avoid']=['phones']
        from broll_constraints import normalize
        plan['brief']['constraints']=normalize(plan['brief'])
        self.assertTrue(any(x.startswith('must_avoid:phones') for x in P.check(self.f.seal(plan))['issues']))

    def test_04_seedance_framing_and_each_segment_camera(self):
        plan=self.f.plan(model='seedance_2_0',mode='T2V')
        got=C.compile_video(plan,'S01')
        self.assertIn(plan['shots'][0]['framing'],got['prompt'])
        self.assertIn('upper two thirds',got['fields']['TIMELINE_SHOTS'])
        self.assertEqual(Q.request(plan,'S01')['request']['prompt'],got['prompt'])
        hero=self.f.hero('seedance_2_0')
        hero['shots'][0]['sequence'][1]['framing']='wide view; clear upper two thirds'
        self.f.seal(hero)
        got=C.compile_video(hero,'S01')
        self.assertIn('camera: locked-off static camera',got['fields']['TIMELINE_SHOTS'])
        self.assertIn('camera: one slow push forward',got['fields']['TIMELINE_SHOTS'])
        self.assertNotIn('locked-off static camera',got['fields']['CAMERA'])
        self.assertIn('wide view; clear upper two thirds',got['fields']['TIMELINE_SHOTS'])
        hero['shots'][0]['sequence'][1]['camera']=''
        with self.assertRaises(ValueError):C.compile_video(self.f.seal(hero),'S01')

    def approve_anchor(self,graph,node_id):
        file=self.root/(node_id+'.png');file.write_bytes(png(288,512))
        qa=R.reference_qa(graph,node_id,file,dict(sha256=file_sha(file),facts=R.FACTS),reader=lambda _:[])
        qfile=self.root/(node_id+'-qa.json');write_json(qfile,qa)
        return R.approve(graph,node_id,dict(file=str(file),qa_file=str(qfile),
            origin=dict(source='own:synthetic-fixture',evidence='fixture'),approval=self.decision(file_sha(file))))

    def test_05_only_shot_entities_required_and_attached(self):
        graph=R.reference_plan(self.f.plan(mode='I2V'))
        node=next(n for n in graph['nodes'] if n['id']=='S01-START')
        self.assertEqual(node['depends_on'],['PROP-01-ANCHOR','LOCATION-01-ANCHOR'])
        self.assertNotIn('CHAR-01',node['prompt'])
        for ident in node['depends_on']:
            graph=self.approve_anchor(graph,ident)
        graph=R.confirm_bible(graph,self.decision(R.bible_sha(graph)))
        batch=R.generation_batch(graph,'S01-START',self.out,self.state)
        self.assertEqual([r['id'] for r in batch['items'][0]['refs']],node['depends_on'])
        self.assertEqual([r['role'] for r in batch['items'][0]['refs']],['identity','layout'])
        self.assertIn('supplies product geometry only',batch['items'][0]['prompt'])
        R.validate_image_item(batch['items'][0])
        # A real keyframe approval and request can use this partial library.
        graph=self.approve_anchor(graph,'S01-START')
        path=self.root/'graph.json';write_json(path,graph)
        got=Q.request(graph['plan'],'S01',dict(reference_graph=str(path)))
        self.assertEqual(got['request']['media']['start_image'],[graph['assets']['S01-START']['file']])
        with self.assertRaises(ValueError):R.generation_batch(graph,'S03-START',self.out,self.state)
        bad=deepcopy(batch['items'][0]);bad['refs'].append(dict(id='CHAR-01-ANCHOR',role='identity'))
        with self.assertRaises(ValueError):R.validate_image_item(bad)

    def test_06_kling_i2v_first_frame_motion_and_preservation(self):
        plan=self.f.plan(mode='I2V')
        got=C.compile_video(plan,'S01',[self.f.ref(field='start_image')])
        self.assertFalse(got['preview_only'])
        self.assertTrue(got['prompt'].startswith('Use Start Frame as the first frame.'))
        self.assertIn(plan['shots'][0]['action'],got['prompt'])
        self.assertIn('Preserve the approved frame composition',got['prompt'])
        self.assertIn('Silent picture only',got['prompt'])
        for text in (plan['shots'][0]['initial'],plan['shots'][0]['end'],plan['shots'][0]['framing'],plan['continuity']['visual']['light']):
            self.assertNotIn(text,got['prompt'])
        self.assertLess(got['prompt'].index(plan['shots'][0]['action']),got['prompt'].index('No lettering'))
        self.assertTrue(C.compile_video(plan,'S01')['preview_only'])
        plan=self.f.plan(mode='FL2V')
        self.assertTrue(C.compile_video(plan,'S01',[self.f.ref(field='start_image')])['preview_only'])
        both=C.compile_video(plan,'S01',[self.f.ref(1,field='start_image'),self.f.ref(2,field='end_image')])
        self.assertFalse(both['preview_only'])
        self.assertIn('End at End Frame',both['prompt'])
        t2v=C.compile_video(self.f.plan(mode='T2V'),'S01')
        self.assertIn('Opening: one face-down phone rests flat on the desk',t2v['prompt'])
        self.assertNotIn('Use Start Frame',t2v['prompt'])
        example=P.build(read_json(B.ROOT/'examples/broll53/brief.json'))
        saved=read_json(B.ROOT/'examples/broll53/prompts.json')
        self.assertEqual(C.compile_video(example,'S01'),saved['videos'][0])

    def test_07_exact_per_shot_script_ranges_or_explicit_hold(self):
        script='First an incoming call. Then set the phone aside. Finally resume writing.'
        held=self.f.plan(script=script,mode='T2V')
        self.assertEqual(P.check(held)['status'],'HOLD')
        self.assertNotIn('batch',Q.request(held,'S01',{},self.out,self.state))
        spans=P.script_ranges(script)
        mapping={s['id']:spans[i%len(spans)] for i,s in enumerate(held['ideas'])}
        got=self.f.plan(script=script,script_spans=mapping,mode='T2V')
        self.assertEqual(P.check(got)['status'],'PASS')
        self.assertEqual(got['shots'][0]['script_phrase'],script[slice(*mapping['S01'])])
        self.assertGreater(len({tuple(s['script_span']) for s in got['shots']}),1)
        with self.assertRaises(ValueError):self.f.plan(script=script,script_spans={'S01':[0,len(script)]})
        for bad_span in ([-1,4],[0,len(script)+1],[False,5],[2,2]):
            with self.assertRaises(ValueError):self.f.plan(script=script,script_spans={'S01':bad_span})
        for shot in got['shots']:
            shot.update(script_span=[0,len(script)],script_phrase=script)
        self.assertEqual(P.check(self.f.seal(got))['status'],'FAIL')
        self.assertEqual(P.check(self.f.plan(script='Incoming call\nResume work'))['status'],'HOLD')

    def test_08_every_retry_group_executes_and_revokes_dependent_approval(self):
        plan=self.f.plan(mode='I2V')
        entities=deepcopy(plan['continuity']['entities'])
        prop=next(e for e in entities if e['id']=='PROP-01')
        prop.update(descriptor='one unbranded matte blue phone with an unreadable screen',source='own:corrected prop anchor')
        changes={
            'identity/reference mapping':dict(entities=entities),
            'action path':dict(action='the phone makes a tiny vibration and settles immediately'),
            'camera':dict(camera='pull'),
        }
        for step in plan['retry']:
            group=step['group']
            got=P.revise(plan,'S01',group,changes[group])
            self.assertEqual(P.check(got)['status'],'PASS')
            self.assertNotEqual(got['sha256'],plan['sha256'])
            self.assertFalse(got['production_approved'])
            self.assertNotIn('request_review',got['brief'])
            for field in ('audio','duration','ratio','handles','free_zone'):
                self.assertEqual(got['shots'][0][field],plan['shots'][0][field])
            if group=='identity/reference mapping':
                self.assertEqual(got['shots'],plan['shots'])
                graph=R.reference_plan(got)
                self.assertEqual(graph['assets'],{})
                self.assertIsNone(graph['bible_approval'])
                self.assertIn('matte blue phone',next(n for n in graph['nodes'] if n['id']=='PROP-01-ANCHOR')['prompt'])
            else:
                self.assertEqual(got['continuity'],plan['continuity'])
            with self.assertRaisesRegex(ValueError,'one parameter group'):
                P.revise(plan,'S01',group,dict(changes[group],duration=7))
        old,graph,path=self.f.image_graph(plan)
        revised=P.revise(old,'S01','identity/reference mapping',changes['identity/reference mapping'])
        with self.assertRaisesRegex(ValueError,'another plan'):
            Q.assemble(revised,'S01',dict(reference_graph=str(path)))
        plan=self.f.plan(mode='T2V')
        old=Q.request(plan,'S01')
        stale=dict(old['request_preview'],reviewed_by='max',evidence='old fixture review')
        revised=P.revise(plan,'S01','identity/reference mapping',changes['identity/reference mapping'])
        with self.assertRaises(ValueError):
            Q.request(revised,'S01',dict(budget_credits=8,request_review=stale),self.out,self.state)

    def test_08_revision_cli_is_executable(self):
        import vif
        plan=self.f.plan(mode='T2V')
        path=self.root/'plan.json';write_json(path,plan)
        spec=self.root/'change.json';write_json(spec,dict(group='camera',changes=dict(camera='pull')))
        output=self.root/'revised.json'
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(vif.main(['broll','revise','--file',str(path),'--shot','S01','--spec',str(spec),'--save',str(output)]),0)
        self.assertEqual(read_json(output)['shots'][0]['camera_moves'],['pull'])

    def test_fix2_model_plan_reuses_journal_and_refuses_unknown(self):
        import vif
        result,bdir = self.g.batch()
        req = read_json(bdir/'lesson-request.json')
        self.assertEqual(M.plan(req,self.out,self.state)['path'],str(bdir/'batch.json'))
        L.init(self.state,20,'fixture cap')
        def timeout(args,timeout=120):
            if args[:2] == ['generate','create']:
                self.g.calls.append(args)
                return 124,'','fixture unknown outcome'
            return self.g.transport(args,timeout)
        self.assertEqual(self.g.submit(bdir,transport=timeout)['unknown'],[0])
        original = (bdir/'jobs.json').read_bytes()
        for amount in (8,9):
            changed = dict(req,budget_credits=amount)
            path = self.root/'replan.json';write_json(path,changed)
            error = io.StringIO()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(error):
                self.assertEqual(vif.main(['model-plan','--file',str(path),'--out',str(self.out),
                                           '--state',str(self.state)]),3)
            self.assertIn('Неизвестный исход',error.getvalue())
            self.assertIn('vif.py status / recover',error.getvalue())
        # Direct library use also finds pre-fix batches without the cache link.
        for link in self.out.glob('BROLL-REQUEST-*/batch-link.json'):
            link.unlink()
        with self.assertRaisesRegex(ValueError,'Неизвестный исход'):
            M.plan(req,self.out,self.state)
        self.assertEqual((bdir/'jobs.json').read_bytes(),original)
        self.assertEqual(len(list(self.out.glob('LESSON-*'))),1)
        self.assertEqual(sum(c[:2]==['generate','create'] for c in self.g.calls),1)
        journal = read_json(bdir/'jobs.json');journal['jobs']['0']['status']='failed'
        write_json(bdir/'jobs.json',journal)  # fixture recovery; no real permission
        recovered = (bdir/'jobs.json').read_bytes()
        self.assertEqual(M.plan(req,self.out,self.state)['path'],str(bdir/'batch.json'))
        self.assertEqual((bdir/'jobs.json').read_bytes(),recovered)
        with self.assertRaisesRegex(ValueError,'Бюджет отличается'):
            M.plan(dict(req,budget_credits=9),self.out,self.state)

    def test_fix2_unfinished_attempt_blocks_both_planners_and_final_gate(self):
        result,bdir = self.g.batch()
        req = read_json(bdir/'lesson-request.json')
        for status in ('unknown','submitting','pending','queued','in_progress'):
            with self.subTest(status=status):
                write_json(bdir/'jobs.json',dict(jobs={'0':dict(status=status)}))
                original = (bdir/'jobs.json').read_bytes()
                with self.assertRaisesRegex(ValueError,'vif.py status / recover'):
                    M.plan(req,self.out,self.state)
                with self.assertRaisesRegex(ValueError,'vif.py status / recover'):
                    Q.request(req['broll_contract']['plan'],'S01',dict(budget_credits=8),self.out,self.state)
                with self.assertRaisesRegex(H.ArgError,'vif.py status / recover'):
                    self.g.final(result,bdir)
                self.assertEqual((bdir/'jobs.json').read_bytes(),original)
        self.assertEqual(len(list(self.out.glob('LESSON-*'))),1)

    def test_fix2_direct_executor_rechecks_other_unknown_before_transport(self):
        result,bdir = self.g.batch()
        batch = read_json(bdir/'batch.json');item = batch['items'][0]
        schema = Q.capability(item['model'])['schema']
        args = H.build_args(batch,bdir,{'jobs':{}},item,schema)
        binding = H.send_binding(batch,bdir,item,args)
        approved = self.g.final(result,bdir)
        # A legacy duplicate appears after the first validation, before create.
        duplicate = self.out/'LESSON-legacy';old = deepcopy(batch)
        old.update(batch_id=duplicate.name,request_id=duplicate.name,budget_credits=9)
        old['items'][0].update(id=duplicate.name+'-01',output_id=duplicate.name+'-01')
        write_json(duplicate/'batch.json',old)
        write_json(duplicate/'lesson-request.json',dict(result['request'],budget_credits=9))
        write_json(duplicate/'jobs.json',dict(jobs={'0':dict(status='unknown')}))
        original = (duplicate/'jobs.json').read_bytes()
        with patch.object(H,'run_cli',side_effect=AssertionError('no transport on refusal')) as transport:
            with self.assertRaisesRegex(H.ArgError,'Неизвестный исход.*vif.py status / recover'):
                H.create_checked(bdir,item,args,schema,binding,approved)
            transport.assert_not_called()
        self.assertEqual((duplicate/'jobs.json').read_bytes(),original)
        # Even a terminal legacy copy cannot become a fresh send opportunity.
        write_json(duplicate/'jobs.json',dict(jobs={'0':dict(status='completed')}))
        with self.assertRaisesRegex(H.ArgError,'прежний журнал'):
            self.g.final(result,bdir)

    def test_fix2_non_broll_planning_keeps_existing_behavior(self):
        self.g.batch()
        req = dict(model='nano_banana_pro',prompt='A plain empty wall.',textless=True)
        first = M.plan(req,self.out,self.state)
        write_json(Path(first['path']).parent/'jobs.json',dict(jobs={'0':dict(status='unknown')}))
        second = M.plan(req,self.out,self.state)
        self.assertNotEqual(first['path'],second['path'])

    def test_fix2_direct_executor_cannot_replay_its_unfinished_attempt(self):
        result,bdir = self.g.batch()
        batch = read_json(bdir/'batch.json');item = batch['items'][0]
        schema = Q.capability(item['model'])['schema']
        args = H.build_args(batch,bdir,{'jobs':{}},item,schema)
        binding = H.send_binding(batch,bdir,item,args)
        approved = self.g.final(result,bdir)
        for status in ('unknown','submitting','pending','queued','in_progress'):
            with self.subTest(status=status):
                write_json(bdir/'jobs.json',dict(jobs={'0':dict(status=status,attempts=[dict(id='a1',outcome=None)])}))
                original = (bdir/'jobs.json').read_bytes()
                with patch.object(H,'run_cli',side_effect=AssertionError('no transport on refusal')) as transport:
                    with self.assertRaisesRegex(H.ArgError,'vif.py status / recover'):
                        H.create_checked(bdir,item,args,schema,binding,approved)
                    transport.assert_not_called()
                self.assertEqual((bdir/'jobs.json').read_bytes(),original)

    def test_fix2_plain_text_and_every_visual_setting_block_request(self):
        for field in ('initial','action','end','framing','contact'):
            with self.subTest(field=field):
                ideas = deepcopy(B.preset()['ideas'][:10])
                ideas[0][field] += '; large printed text covers the wall'
                with self.assertRaisesRegex(ValueError,'must_avoid.*S01'):
                    self.f.plan(mode='T2V',must_avoid=['text'],ideas=ideas)
        for field,value in B.preset()['visual'].items():
            with self.subTest(visual=field):
                bad = ['a wall covered with logos'] if isinstance(value,list) else 'a wall covered with logos'
                with self.assertRaisesRegex(ValueError,'must_avoid:visual:logos'):
                    self.f.plan(mode='T2V',must_avoid=['logos'],visual={field:bad})
        plan = self.f.plan(mode='T2V',must_avoid=['text','logos'])
        plan['brief']['visual'] = dict(light='a wall covered with logos')
        plan['continuity']['visual']['light'] = plan['brief']['visual']['light']
        self.f.seal(plan)
        self.assertEqual(P.check(plan)['status'],'FAIL')
        with self.assertRaisesRegex(ValueError,'must_avoid:visual:logos'):
            Q.request(plan,'S01',dict(budget_credits=8),self.out,self.state)
        self.assertFalse(self.out.exists())

    def test_fix2_negatives_and_unreadable_are_allowed_but_not_positive_tail(self):
        ideas = deepcopy(B.preset()['ideas'][:10])
        ideas[0]['initial'] += '; No lettering, logos, watermarks, extra people or extra objects. Keep the screen unreadable.'
        plan = self.f.plan(mode='T2V',must_avoid=['text','logos','readable_screen'],ideas=ideas,
                           visual=dict(light='soft light on an unreadable screen'))
        self.assertEqual(P.check(plan)['status'],'PASS')
        self.assertIn('No text or lettering anywhere.',C.compile_images(plan)['shots'][0]['prompt'])
        result = Q.request(plan,'S01',dict(budget_credits=8),self.out,self.state)
        self.assertIn('batch',result)
        self.assertIn('No lettering',result['request']['prompt'])
        ideas[0]['initial'] += ' But large printed text covers the wall.'
        with self.assertRaisesRegex(ValueError,'must_avoid.*S01'):
            self.f.plan(mode='T2V',must_avoid=['text'],ideas=ideas)

    def test_fix2_sequence_entities_and_reference_prose_are_checked(self):
        plan = self.f.hero('seedance_2_0')
        plan['brief']['must_avoid']=['text']
        from broll_constraints import normalize
        plan['brief']['constraints']=normalize(plan['brief'])
        plan['shots'][0]['sequence'][1]['framing']='large printed text covers the wall'
        self.assertIn('must_avoid:text:S01',P.check(self.f.seal(plan))['issues'])
        entities = deepcopy(self.f.plan()['continuity']['entities'])
        entities[0]['descriptor'] += ' with logos on the sleeve'
        with self.assertRaisesRegex(ValueError,'must_avoid:entity:logos'):
            self.f.plan(mode='T2V',must_avoid=['logos'],entities=entities)
        entities = deepcopy(self.f.plan()['continuity']['entities'])
        next(e for e in entities if e['id']=='PRODUCT-01')['descriptor']='a box covered with logos'
        with self.assertRaisesRegex(ValueError,'must_avoid:entity:logos'):
            self.f.plan(mode='T2V',must_avoid=['logos'],entities=entities,product=dict(name='Fixture box',type='physical'))
        plan = self.f.plan(model='seedance_2_0',mode='I2V',must_avoid=['text','logos'])
        ref = self.f.ref(field='start_image');ref['ignore']=['text','logos']
        self.assertFalse(C.compile_video(plan,'S01',[ref])['preview_only'])
        ref['preserve']=['large printed text covers the wall']
        with self.assertRaisesRegex(ValueError,'must_avoid'):
            C.compile_video(plan,'S01',[ref])


if __name__=='__main__':
    unittest.main()
