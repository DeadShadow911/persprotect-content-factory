"""r5 counterexamples and adjacent boundaries; no provider calls."""
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from factory.tests.test_brief38 import Base
from factory.tests import test_fix40b as fix_fixture
from factory.tests import test_lessons_video as video_fixture
from factory.tests.test_imagecheck import png
from core import read_json, write_json
from lesson_models import digest, sha
from prompt_builder import load_presets
import hf_cli
import lesson_models as M
import lesson_research as R
import physical_hook as P
import jobs
import vif_ledger as L


class FixR5(Base):
    def standalone(self, model, prompt=None, params=None, **extra):
        item=dict(id='speech-01', index=0, output_id='speech-01', stage='voice',
                  kind='audio', model=model, prompt=prompt, params=params or {},
                  media={}, depends_on=[], **extra)
        batch=dict(batch_id='speech', kind='vif_gen', items=[item])
        bdir=self.out/'speech';write_json(bdir/'batch.json',batch)
        return batch,bdir

    def test_real_text2speech_v2_rejected_through_submit(self):
        facts=read_json(M.HERE/'HIGGSFIELD-FACTS-2026-10-08.json')['L2.13_voice']
        _,bdir=self.standalone('text2speech_v2','Guaranteed to stop every call.',
            dict(voice_type='preset',voice_id=facts['preset_voices_sample'][0]['voice_id']))
        L.init(self.state,10,'fixture cap')
        schema={'params':[dict(name=n) for n in ('prompt','voice_type','voice_id')],'rules':[]}
        with patch.object(hf_cli,'schema',return_value=schema),patch.object(hf_cli,'quote',return_value=2),patch.object(hf_cli,'run_cli',return_value=(0,'unparsed','')) as create:
            with self.assertRaises(hf_cli.ArgError):hf_cli.submit_batch(bdir,self.state,log=lambda *a:None)
            create.assert_not_called()
        self.assertEqual(L.summary(self.state)['held'],0)

    def test_all_snapshot_speech_routes_and_unknown_audio(self):
        facts=read_json(M.HERE/'HIGGSFIELD-FACTS-2026-10-08.json')['L2.13_voice']
        hook=load_presets()['hooks'][0]['text']
        models=[k for k,v in facts.items() if isinstance(v,dict) and 'params' in v]
        for model in models:
            with self.subTest(model=model):
                params={'dialogue':[{'voice_id':'fixture','text':hook}]} if model=='elevenlabs_v4' else {}
                batch,bdir=self.standalone(model,None if params else hook,params,copy={'hook':hook})
                self.assertIsNone(hf_cli.copy_gate(batch,bdir))
                if params:batch['items'][0]['params']['dialogue'][0]['text']+=' Extra promise.'
                else:batch['items'][0]['prompt']+=' Extra promise.'
                with self.assertRaises(hf_cli.ArgError):hf_cli.copy_gate(batch,bdir)
        batch,bdir=self.standalone('future_audio',hook,copy={'hook':hook})
        with self.assertRaises(hf_cli.ArgError):hf_cli.copy_gate(batch,bdir)
        # Renaming a known route's kind or adding an unbound speech field cannot evade the gate.
        batch,bdir=self.standalone('text2speech_v2',hook,copy={'hook':hook})
        batch['items'][0]['kind']='image';batch['items'][0]['params']['text']='Extra promise.'
        with self.assertRaises(hf_cli.ArgError):hf_cli.copy_gate(batch,bdir)

    def test_dialogue_has_no_promptless_escape(self):
        hook=load_presets()['hooks'][0]['text']
        batch,bdir=self.standalone('elevenlabs_v4',params={'dialogue':[{'voice_id':'fixture','text':'New unapproved claim.'}]})
        with self.assertRaises(hf_cli.ArgError):hf_cli.copy_gate(batch,bdir)
        for dialogue in ([{'voice_id':'fixture','text':hook}], [hook], 'not a list'):
            batch,bdir=self.standalone('unknown_video',params={'dialogue':dialogue},copy={'hook':hook})
            batch['items'][0]['kind']='video'
            with self.assertRaises(hf_cli.ArgError):hf_cli.copy_gate(batch,bdir)

    def media_plan(self):
        image=self.root/'frame.png';image.write_bytes(png(9,16))
        return M.plan(dict(model='seedance_2_0',prompt_spec=video_fixture.Prompts().spec(),
                           media={'image_references':[str(image)]}),self.out,self.state)

    def test_json_and_truncated_png_are_not_i2v_images(self):
        import video_prompts as V
        for path in (M.HERE/'presets/hooks.json',self.root/'broken.png'):
            if path.name=='broken.png':path.write_bytes(png(9,16)[:33])
            media={'image_references':[str(path)]}
            result=V.build('seedance_2_0',video_fixture.Prompts().spec(),media)
            self.assertFalse(result['preflight']['ok'])
            with self.assertRaises(ValueError):M.plan(dict(model='seedance_2_0',prompt_spec=video_fixture.Prompts().spec(),media=media),self.out,self.state)

    def test_final_boundary_rechecks_duration_ratio_and_audio_contract(self):
        planned=self.media_plan()
        for field,value in [('duration',8),('aspect_ratio','16:9'),('generate_audio',True)]:
            with self.subTest(field=field):
                changed=deepcopy(planned);changed['items'][0]['params'][field]=value
                with self.assertRaises(hf_cli.ArgError):hf_cli.copy_gate(changed,self.root)
        changed=deepcopy(planned);changed['items'][0]['ratio']='1:1'
        with self.assertRaises(hf_cli.ArgError):hf_cli.copy_gate(changed,self.root)
        changed=deepcopy(planned);changed['items'][0]['params'].pop('duration')
        with self.assertRaises(hf_cli.ArgError):hf_cli.copy_gate(changed,self.root)
        self.assertIsNone(hf_cli.copy_gate(planned,self.root))

    def test_video_mutation_during_quote_cannot_reach_create(self):
        planned=self.media_plan();bdir=Path(planned['path']).parent
        L.init(self.state,20,'fixture cap')
        def quote(*args):
            batch=read_json(bdir/'batch.json');batch['items'][0]['params']['duration']=8
            write_json(bdir/'batch.json',batch);return 2
        schema={'params':[dict(name=n) for n in ('prompt','duration','aspect_ratio','image_references')],'rules':[]}
        with patch.object(hf_cli,'schema',return_value=schema),patch.object(hf_cli,'quote',side_effect=quote),patch.object(hf_cli,'run_cli') as create:
            with self.assertRaises(hf_cli.ArgError):hf_cli.submit_batch(bdir,self.state,confirm_credits=2,note='fixture go',log=lambda *a:None)
            create.assert_not_called()
        self.assertEqual(L.summary(self.state)['held'],0)

    def test_actual_sent_args_cannot_override_compiled_duration(self):
        planned=self.media_plan();bdir=Path(planned['path']).parent;item=planned['items'][0]
        with self.assertRaises(hf_cli.ArgError):
            hf_cli.send_binding(planned,bdir,item,['--prompt',item['prompt'],'--duration','8','--aspect_ratio','9:16'])
        # Dropping the lesson flag must not turn off a supplied prompt contract.
        planned.pop('lesson_adapter');item['params']['duration']=8
        with self.assertRaises(hf_cli.ArgError):hf_cli.copy_gate(planned,bdir)

    def test_elevenlabs_dialogue_model_plan_and_submit(self):
        hook=load_presets()['hooks'][0]['text']
        planned=M.plan(dict(model='elevenlabs_v4',params=dict(dialogue=[dict(text=hook,voice_id='fixture')]),copy={'hook':hook}),self.out,self.state)
        self.assertEqual(planned['items'][0]['params']['dialogue'][0]['text'],hook)
        self.assertIsNone(hf_cli.copy_gate(planned,Path(planned['path']).parent))

    def empirical_card(self):
        card=P.lock('spam_calls',P.start('spam_calls')['hooks'][0]['id'],'paper_press')
        card['complexity']['materials']=2
        card['empirical']=dict(kind='user_report',reported_by='max',statement='Fixture worked',note='same mechanism',
            contract_sha256=digest({k:card[k] for k in ('motion_contract','complexity','object','material','text_method')}),
            invariants_sha256=digest(dict(invariants=card['invariants'],protected_zone=card['protected_zone'],camera=card['camera'])))
        return card

    def test_empirical_equivalent_wording_survives_to_submit(self):
        card=self.empirical_card();image=self.root/'frame.png';image.write_bytes(png(9,16))
        answer=dict(checks={k:True for k in P.QC_CHECKS},contract=deepcopy(card['motion_contract']),
                    keep=['exact headline','object count'],risk=[],blocking=[],cosmetic=[],grade='GREEN')
        answer['contract']['vector']='vertically downward towards the table'
        result=P.qc(card,image,self.state,runner=lambda *a,**k:deepcopy(answer))
        self.assertEqual(result['status'],'PASS')
        request=P.video_spec(card,result,image)
        self.assertEqual(request['physical_card']['empirical'],card['empirical'])
        planned=M.plan(request,self.out,self.state)
        self.assertIsNone(hf_cli.copy_gate(planned,self.root))
        self.assertIn('vertically downward',planned['items'][0]['prompt'])
        for field,value in [('vector','upward towards the table'),('vector','not downward towards the table'),
                            ('vector','diagonally downward towards the table'),('contact','one lower blank edge'),
                            ('protected_zone','lower corner'),('camera','dolly')]:
            changed=deepcopy(answer);changed['contract'][field]=value
            self.assertEqual(P.qc(card,image,self.state,runner=lambda *a,**k:changed)['status'],'FIX FIRST')
        # No mutation of the original evidence or observations.
        self.assertEqual(card,self.empirical_card())

    def assess_primary(self,copy,text):
        def runner(*a,**k):
            def checks(t):return {key:dict(ok=True,reason='Fixture semantic PASS',copy_excerpt=t,evidence_excerpt='dossier_reasoning_hypothesis') for key in R.quality({})}
            chain=R.context()['benefit_chains'][0]
            steps=[dict(question='So What?',answer=t,evidence_excerpt=t) for t in chain['so_what']]
            steps[-1]['emotional_result']=chain['emotional']
            return dict(parts={'creative':checks(copy['hook']),'primary_text':checks(text)},steps=steps)
        return R.semantic_assess(dict(copy=copy,primary_text=text),self.state,runner=runner)

    def test_meta_bank_composition_and_unapproved_suffix(self):
        p=load_presets();hook=next(h['text'] for h in p['hooks'] if h['id']=='H003')
        primary=hook+' '+p['angles']['spam_calls']['short_promise']
        copy={'hook':hook,'sub':p['angles']['spam_calls']['short_promise']}
        result=self.assess_primary(copy,primary)
        self.assertTrue(result['parts']['primary_text']['credible']['ok'])
        self.assertFalse(result['copy_approved'])
        self.assertEqual(result['grounding']['primary_provenance']['status'],'bank_composition')
        self.assertEqual([f['text'] for f in result['grounding']['primary_provenance']['fragments']],[hook,copy['sub']])
        self.assertEqual(result['grounding']['primary_provenance']['composition_approval'],'required')
        for suffix in (' Guaranteed to stop every call.',' You will never receive another call.'):
            bad=self.assess_primary(copy,primary+suffix)
            self.assertFalse(bad['parts']['primary_text']['credible']['ok'])
            self.assertEqual(bad['grounding']['primary_provenance']['status'],'unverified_fragments')

    def test_active_send_cannot_be_released_or_resubmitted(self):
        ev={0:dict(status='unsubmitted',jobs=[])}
        for marker in (True,{},dict(pid=123,started_at='fixture')):
            journal=dict(jobs={'0':dict(status='unknown',job_id=None,attempts=[dict(id='a1',outcome=None,active_send=marker)])})
            before=deepcopy(journal)
            self.assertTrue(jobs.release(journal,[0],'operator saw no job',ev))
            self.assertEqual(journal,before)
            journal['jobs']['0']['status']='submission_failed'
            self.assertIsNotNone(jobs.attempt_allowed(journal['jobs']['0'],ev[0]))

    def test_canvas_states_verified_transport_without_promoting_image_lesson(self):
        import lesson_presets as S
        from lesson_models import sha
        spec=fix_fixture.Fix40.canvas_spec(self);result=S.plan(spec,self.out,self.state)
        self.assertEqual(result['quote_contract']['status'],'priced')
        self.assertTrue(result['quote_contract']['transport_verified'])
        self.assertEqual(result['live_facts_sha256'],sha(S.LIVE))
        self.assertEqual(result['result_contract']['chain'],['job_id','file','sha256','human_verdict'])
        self.assertTrue(result['result_contract']['transport_verified'])
        self.assertIn('image_generator_preset_schema',result['uncaptured'])
        self.assertIsNone(result['execution_blocker'])
        self.assertEqual(result['est_credits'],96)
