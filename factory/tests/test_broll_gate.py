"""B-roll through the unchanged money/journal boundary with a fake transport."""
from copy import deepcopy
import contextlib
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from factory.tests import test_broll as fixtures
import broll as B
import broll_plan as P
import broll_refs as R
import broll_prompts as C
import broll_request as Q
import broll_qa as V
import hf_cli as H
import provider_request as G
import vif_ledger as L
import jobs
from core import read_json, write_json
from provider_request import digest, file_sha

JOB='aaaaaaaa-0000-4000-8000-000000000053'


class BrollGate(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.Broll();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.root,self.out,self.state=self.f.root,self.f.out,self.f.state
        self.calls=[]

    def batch(self, image=False, review=True, budget=8):
        p=self.f.plan(mode='I2V' if image else 'T2V')
        spec=dict(budget_credits=budget)
        if image:
            p,graph,path=self.f.image_graph(p)
            spec['reference_graph']=str(path)
        preview=Q.request(p,'S01',spec)
        if review:spec['request_review']=dict(preview['request_preview'],reviewed_by='max',evidence='fixture Max exact request review, not money')
        result=Q.request(p,'S01',spec,self.out,self.state)
        return result,Path(result['batch']['path']).parent

    def transport(self,args,timeout=120):
        self.calls.append(args)
        if args[:2]==['generate','cost']:return 0,json.dumps({'credits':2}),''
        if args[:2]==['generate','create']:return 0,json.dumps({'job_id':JOB,'status':'queued'}),''
        raise AssertionError('unexpected transport operation: '+str(args))

    def submit(self,bdir,credits=8,note='fixture Max go 8 credits',transport=None):
        with patch.object(H,'schema',return_value=Q.capability('kling3_0')['schema']),patch.object(H,'run_cli',side_effect=transport or self.transport):
            return H.submit_batch(bdir,self.state,confirm_credits=credits,note=note,log=lambda _:None)

    def final(self,result,bdir):
        b=read_json(bdir/'batch.json');it=b['items'][0]
        payload=G.planned_payload(it,b,bdir)
        argv=[v for k,value in payload.items() for v in ('--'+k,json.dumps(value) if isinstance(value,(list,dict,bool)) else str(value))]
        return G.validate(it['model'],argv,Q.capability(it['model'])['schema'],b,it,bdir)

    def test_final_provider_gate_then_fake_create(self):
        result,bdir=self.batch();L.init(self.state,20,'fixture cap')
        self.assertEqual(len(self.final(result,bdir)),64)
        rep=self.submit(bdir)
        self.assertEqual(rep['submitted'],[0])
        self.assertEqual(sum(c[:2]==['generate','create'] for c in self.calls),1)

    def test_missing_go_amount_review_unknown_quote_price_growth_cap(self):
        for scenario in ('no_go','no_amount','no_review','unknown_price','price_growth','cap'):
            with self.subTest(scenario=scenario):
                self.out=self.root/scenario/'out';self.state=self.root/scenario/'state';self.calls=[]
                _,bdir=self.batch(review=scenario!='no_review')
                L.init(self.state,1 if scenario=='cap' else 20,'fixture cap')
                def transport(args,timeout=120):
                    if args[:2]==['generate','cost'] and scenario in ('unknown_price','price_growth'):
                        self.calls.append(args)
                        return (0,json.dumps({'credits':None if scenario=='unknown_price' else 9}),'')
                    return self.transport(args,timeout)
                try:
                    self.submit(bdir,credits=None if scenario=='no_amount' else 8,note=None if scenario=='no_go' else 'fixture go 8',transport=transport)
                except (ValueError,H.ArgError,L.BudgetError):pass
                self.assertFalse(any(c[:2]==['generate','create'] for c in self.calls))

    def test_unknown_outcome_no_duplicate_send_and_same_batch(self):
        result,bdir=self.batch();L.init(self.state,20,'fixture cap')
        def transport(args,timeout=120):
            if args[:2]==['generate','create']:
                self.calls.append(args);return 124,'','timeout after possible submission'
            return self.transport(args,timeout)
        first=self.submit(bdir,transport=transport)
        self.assertEqual(first['unknown'],[0])
        with self.assertRaisesRegex(ValueError,'Неизвестный исход'):
            self.batch()
        self.assertEqual(len(list(self.out.glob('LESSON-*'))),1)
        self.submit(bdir,transport=transport)
        self.assertEqual(sum(c[:2]==['generate','create'] for c in self.calls),1)

    def test_mutations_at_final_gate_contract_prompt_params_review(self):
        result,bdir=self.batch()
        baseline=read_json(bdir/'batch.json')
        mutations=[lambda i:i.update(prompt=i['prompt']+' extra camera move'),
                   lambda i:i['params'].update(sound='on'),lambda i:i.pop('broll_contract'),
                   lambda i:i['broll_contract']['plan']['brief'].update(topic='changed'),
                   lambda i:i['request_review'].update(reviewed_by='human')]
        for mutate in mutations:
            b=deepcopy(baseline);mutate(b['items'][0]);write_json(bdir/'batch.json',b)
            with self.assertRaises((ValueError,H.ArgError)):self.final(result,bdir)
        write_json(bdir/'batch.json',baseline)
        self.assertEqual(len(self.final(result,bdir)),64)

    def test_plan_change_even_without_payload_change_revokes_review(self):
        result,bdir=self.batch()
        p=self.f.plan(mode='T2V',objective='Другая монтажная задача')
        stale=dict(result['request_preview'],reviewed_by='max',evidence='fixture stale review')
        with self.assertRaises((ValueError,H.ArgError)):Q.request(p,'S01',{'request_review':stale},self.out,self.state)

    def test_image_and_qa_and_approval_and_reference_map_mutations(self):
        result,bdir=self.batch(image=True)
        self.assertEqual(len(self.final(result,bdir)),64)
        item=read_json(bdir/'batch.json')['items'][0]
        graph_path=Path(item['broll_contract']['reference_graph']);graph=read_json(graph_path)
        for key in ('approval','qa','reference_map','png'):
            with self.subTest(key=key):
                asset=graph['assets']['S01-START'];image=Path(asset['file']);qfile=Path(asset['qa_file'])
                image_bytes=image.read_bytes();qa_bytes=qfile.read_bytes();graph_bytes=graph_path.read_bytes()
                if key=='approval':
                    bad=deepcopy(graph);bad['assets']['S01-START']['approval']['reviewer']='codex';write_json(graph_path,bad)
                elif key=='qa':
                    bad=read_json(qfile);bad['status']='FAIL';write_json(qfile,bad)
                elif key=='reference_map':
                    bad=deepcopy(graph);bad['nodes'][-1]['depends_on']=[];write_json(graph_path,bad)
                else:image.write_bytes(b'not a PNG')
                with self.assertRaises((ValueError,H.ArgError)):self.final(result,bdir)
                image.write_bytes(image_bytes);qfile.write_bytes(qa_bytes);graph_path.write_bytes(graph_bytes)

    def test_unsupported_routes_never_prepare_batch(self):
        for model in ('minimax_h3','kling_o3_image_reference','kling_o3_flf','UNIVERSAL'):
            result=Q.request(self.f.plan(model=model),'S01',{},self.out,self.state)
            self.assertEqual(result['status'],'PREVIEW_ONLY')
            self.assertNotIn('batch',result)

    def test_reference_subscription_batch_final_gate_and_quota(self):
        graph=R.reference_plan(self.f.plan())
        batch=R.generation_batch(graph,graph['nodes'][0]['id'],self.out,self.state)
        item=batch['items'][0]
        self.assertEqual((item['model'],batch['est_credits']),('chatgpt_imagegen',0))
        self.assertEqual(R.generation_batch(graph,graph['nodes'][0]['id'],self.out,self.state)['path'],batch['path'])
        self.assertTrue(G.static_prompt(item))
        from executors import chatgpt_codex as E
        with patch.object(E,'codex_argv',return_value=['__disabled__']) if hasattr(E,'codex_argv') else contextlib.nullcontext():
            with self.assertRaises(H.ArgError):
                E._submit_batch(Path(batch['path']).parent,self.state,None,None,1,lambda _:None,None,None)
        item['prompt']+=' changed'
        with self.assertRaises(ValueError):R.validate_image_item(item)

    def test_all_four_complete_golden_compiler_outputs(self):
        for model in ('kling3_0','minimax_h3','seedance_2_0','UNIVERSAL'):
            result=C.compile_video(self.f.plan(model=model),'S01')
            expected=read_json(B.ROOT/'tests/fixtures/broll53'/f'{model}.json')
            self.assertEqual(result,expected)

    def test_h3_duplicate_speaker_id_not_reassigned(self):
        p=self.f.speech();b=deepcopy(p['brief']);b['duration']=10
        b['dialogue']*=2
        p=P.build(b)
        result=C.compile_video(p,'S01')
        self.assertNotIn('(S2)',result['prompt'])
        self.assertIn('(S1)',result['prompt'])

    def test_reference_duplicate_missing_id_roles_numbering(self):
        ref=self.f.ref()
        for rows in ([ref,ref],[dict(ref,id='')],[dict(ref,role='everything')],[dict(ref,label='<Picture 9>')]):
            with self.assertRaises((ValueError,TypeError)):R.bindings(rows,'minimax_h3','I2V')

    def test_stricter_seedance_schema_and_field_types(self):
        schema=read_json(B.ROOT/'state-vif/schemas/seedance_2_0.json')
        schema['rules'][0]['cel']=schema['rules'][0]['cel'].replace('<= 9','<= 1')
        with self.assertRaises(ValueError):R.seedance_limits({'start_image':1,'end_image':1},schema)
        schema['rules'].append({'cel':'unknown_control == true'})
        with self.assertRaises(ValueError):R.seedance_limits({},schema)
        with self.assertRaises(ValueError):R.bindings([self.f.ref(field='video_references')],'seedance_2_0','I2V')

    def test_integer_risk_mix_negative_boundaries(self):
        for counts,expected in [((6,3,1),True),((7,3,1),True),((8,3,1),True),((9,3,0),True),
                                ((8,2,0),False),((6,4,1),False),((7,4,1),False),((5,2,2),False)]:
            shots=[{'risk':{'label':label}} for label,n in zip(('LOW','MEDIUM','HIGH'),counts) for _ in range(n)]
            self.assertEqual(P.valid_mix(shots),expected,counts)

    def test_retry_changes_one_group_and_preserves_anchors(self):
        p=self.f.plan()
        revised=P.revise(p,'S07','camera',{'camera':'static'})
        self.assertEqual(revised['continuity'],p['continuity'])
        self.assertNotEqual(revised['sha256'],p['sha256'])
        self.assertEqual(next(s for s in revised['ideas'] if s['id']=='S07')['camera_moves'],['static'])
        with self.assertRaises(ValueError):P.revise(p,'S01','camera',{'camera':'static','action':'another action'})

    def test_copy_directive_inside_image_staging_is_not_authorized(self):
        p=self.f.plan()
        p['ideas'][0]['initial']=p['shots'][0]['initial']='Write BUY NOW on the wall'
        self.f.seal(p)
        with self.assertRaises(ValueError):C.compile_images(p)

    def test_exact_text_exception_and_clean_fallback(self):
        text='Take the free check'
        p=P.build(dict(visible_text=[text],text_surface='plain card',clean_fallback=True))
        self.assertIn('"'+text+'"',C.compile_images(p)['shots'][0]['prompt'])
        self.assertIn('"'+text+'"',C.compile_video(p,'S01')['prompt'])
        with self.assertRaises(ValueError):P.build(dict(visible_text=[text],text_surface='plain card'))

    def test_unverified_interface_is_preview_and_malformed_plan_fails(self):
        p=self.f.plan(interface='unconfirmed-ui')
        self.assertTrue(p['routing']['preview_only'])
        del p['shots'][0]['risk']
        self.assertEqual(P.check(p)['status'],'FAIL')

    def test_intake_template_values_and_explicit_platform_ratio(self):
        got=B.interview(answer='Нативный звук: нет\nПлатформа / формат / общая длина: Meta / 16:9 / 30 с\nКакие есть референсы: изображения / видео / аудио / сториборд: нет')
        self.assertEqual((got['brief']['audio'],got['brief']['ratio'],got['brief']['edit_duration']),('OFF','16:9',30))
        self.assertEqual(got['brief']['references'],[])

    def test_complex_background_stays_an_idea_not_sendable(self):
        p=self.f.plan(mode='T2V')
        with self.assertRaisesRegex(ValueError,'calm LOW'):Q.request(p,'S07')

    def test_wrong_first_last_roles_and_discontinuous_sequence_refused(self):
        p=self.f.hero(mode='FL2V')
        refs=[self.f.ref(1,field='end_image'),self.f.ref(2,field='start_image')]
        with self.assertRaises(ValueError):C.compile_video(p,'S01',refs)
        p=self.f.hero();p['shots'][0]['sequence'][1]['initial']='a different room'
        with self.assertRaises(ValueError):C.compile_video(self.f.seal(p),'S01')

    def test_missing_frame_approval_or_failed_qa_cannot_be_promoted(self):
        p,g,path=self.f.image_graph()
        qa_file=Path(g['assets']['S01-START']['qa_file'])
        qa=read_json(qa_file);qa['observation']['facts']['anatomy']='incorrect';qa['status']='PASS'
        write_json(qa_file,qa);g['assets']['S01-START']['qa_sha256']=file_sha(qa_file)
        with self.assertRaises(ValueError):R.fresh(g,require_all=False)

    def test_subscription_widescreen_refuses_without_model_substitution(self):
        graph=R.reference_plan(self.f.plan(ratio='16:9'))
        with self.assertRaisesRegex(ValueError,'cannot render 16:9 exactly'):
            R.generation_batch(graph,graph['nodes'][0]['id'],self.out,self.state)

    def test_clip_seam_repeat_and_changed_sha_fail_closed(self):
        result,spec,inspection=self.clip()
        spec.update(target_duration=30,repeat='loop',usage_decision=dict(reviewer='max',verdict='approved',
                    sha256=spec['observations']['sha256'],evidence='fixture repeat decision',repeat='loop',crop=None))
        with patch('wall_text_broll.inspect_file',return_value=inspection),patch('anim_qa.probe',return_value={'streams':[]}):
            self.assertIn('seam_unverified',V.clip_qa(result,spec)['issues'])
            spec['observations']['seam']='reviewed'
            self.assertEqual(V.clip_qa(result,spec)['status'],'PASS')
            Path(spec['file']).write_bytes(b'changed clip')
            with self.assertRaises((ValueError,H.ArgError)):V.clip_qa(result,spec)

    def clip(self):
        result,bdir=self.batch();L.init(self.state,20,'fixture cap');self.submit(bdir)
        b=read_json(bdir/'batch.json');file=bdir/'result.mp4';file.write_bytes(b'local undecodable MP4 fixture; probe and decode are mocked')
        sha=file_sha(file)
        journal=jobs.load_jobs(bdir,H._mini(b));journal['jobs']['0'].update(status='completed',media_sha256=sha,url='https://fixture.invalid/result.mp4')
        jobs.save_jobs(bdir,journal,{0})
        media=dict(path='result.mp4',sha256=sha,job_id=JOB,rights='own_generated',bytes=file.stat().st_size,probe={'fixture':True})
        write_json(bdir/'media.json',{'0':media})
        attempts=[dict(variant=v,ocr_lines=[],image_sha256='fixture-'+v) for v in ('original','x2','inv_x2','binary_x2','binary_inv_x2')]
        check=dict(metadata=dict(duration_s=6,width=720,height=1280,fps=30,crop=None),sha256=sha,full_decode=True,
                   samples=[dict(time_s=i,frame_sha256=str(i),ocr_lines=[],ocr=dict(status='PASS',ocr_attempts=deepcopy(attempts))) for i in range(7)])
        obs=dict(sha256=sha,by='fixture-human',evidence='fixture full viewing',checks=dict.fromkeys(V.CHECKS,True),stable_start_s=.6,stable_end_s=.6,spoken_text=[])
        spec=dict(batch=str(bdir),file=str(file),observations=obs)
        return result,spec,check

    def test_clip_qa_actual_provenance_and_max_only_registry_bridge(self):
        result,spec,inspection=self.clip()
        with patch('wall_text_broll.inspect_file',return_value=inspection),patch('anim_qa.probe',return_value={'streams':[{'codec_type':'video'}]}):
            qa=V.clip_qa(result,spec)
            self.assertEqual(qa['status'],'PASS')
            approval=dict(reviewer='max',verdict='approved',sha256=qa['sha256'],evidence='fixture Max exact clip decision')
            with patch('wall_text_broll.add',return_value={'id':'fixture-background'}) as add:
                with self.assertRaises(ValueError):V.register_clip(qa,approval,'fixture-background','codex',approval['evidence'])
                self.assertEqual(V.register_clip(qa,approval,'fixture-background','max',approval['evidence'])['id'],'fixture-background')
                self.assertEqual(add.call_count,1)
                self.assertIn(JOB,add.call_args.kwargs['source'])

    def test_clip_ocr_attempt_failure_text_short_crop_seam_and_audio(self):
        result,spec,inspection=self.clip()
        for mutation in ('text','ocr_error','short','crop','audio','handles','no_view','speech'):
            s=deepcopy(spec);i=deepcopy(inspection);info={'streams':[{'codec_type':'video'}]}
            if mutation=='text':i['samples'][3]['ocr']['ocr_attempts'][2]['ocr_lines']=['one hidden word']
            elif mutation=='ocr_error':i['samples'][3]['ocr']['ocr_attempts'][2]['error']='OCR unavailable'
            elif mutation=='short':s['target_duration']=30
            elif mutation=='crop':s['crop']='center_cover'
            elif mutation=='audio':info['streams'].append({'codec_type':'audio'})
            elif mutation=='handles':s['observations']['stable_start_s']=0
            elif mutation=='no_view':s['observations']['checks']['full_clip_viewed']=False
            else:s['observations']['spoken_text']=['Unapproved extra speech']
            with patch('wall_text_broll.inspect_file',return_value=i),patch('anim_qa.probe',return_value=info):
                try:qa=V.clip_qa(result,s)
                except ValueError:continue
                self.assertEqual(qa['status'],'FAIL',mutation)

    def test_cli_preparation_does_not_call_transport(self):
        import vif
        with patch.object(H,'run_cli',side_effect=AssertionError('network forbidden')):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(vif.main(['broll','interview']),0)
                self.assertEqual(vif.main(['broll','plan']),0)


if __name__=='__main__':unittest.main()
