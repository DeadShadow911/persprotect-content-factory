"""REVIEW-40-r4 counterexamples: real local routes, fixture-only external answers."""
from copy import deepcopy
import json
from pathlib import Path
from unittest.mock import patch
from factory.tests.test_brief38 import Base
from factory.tests.test_brief40b import script_answer
from factory.tests import test_lessons_statics as statics_fixture
from factory.tests import test_lessons_video as video_fixture
from factory.tests.test_imagecheck import png
from core import read_json, write_json
from lesson_models import digest, sha
from prompt_builder import load_presets
import lesson_models as M
import lesson_voice as Q
import lesson_avatar as A
import lesson_research as R
import physical_hook as P
import hf_cli


class Fix40(Base):
    approved = statics_fixture.Statics.approved

    def voice_spec(self):
        script = A.approve(A.draft('spam_calls', 'neighbor', self.state, runner=script_answer), 'Fixture Max approval')
        return dict(script=script, params=dict(voice_type='element', voice_id='fixture-voice', instruction='calm, measured delivery'))

    def test_all_tts_prompt_is_spoken_copy_at_plan_and_send(self):
        copy = {'hook': load_presets()['hooks'][0]['text']}
        for model in ('qwen_audio_tts', 'seed_audio', 'elevenlabs', 'text2speech'):
            with self.subTest(model=model):
                with self.assertRaises(ValueError):
                    M.plan(dict(model=model, prompt='Guaranteed to stop every call.', copy=copy), self.out, self.state)
                # Cover non-lesson/legacy batches as well, without relying on a model catalog refusal.
                stage = dict(id='tts', index=0, kind='audio', model=model, prompt='Guaranteed to stop every call.', copy=copy, params={})
                with self.assertRaises(hf_cli.ArgError):
                    hf_cli.copy_gate(dict(kind='vif_gen', items=[stage]), self.root)
        valid = Q.voice_plan(self.voice_spec(), self.out, self.state)
        self.assertIsNone(hf_cli.copy_gate(valid, Path(valid['path']).parent))
        valid['items'][0]['prompt'] = 'Guaranteed to stop every call.'
        with self.assertRaises(hf_cli.ArgError):
            hf_cli.copy_gate(valid, Path(valid['path']).parent)

    def test_tts_script_approval_is_rechecked_and_bank_order_is_exact(self):
        valid = Q.voice_plan(self.voice_spec(), self.out, self.state)
        item = valid['items'][0]
        self.assertEqual(item['speech_script']['status'], 'approved')
        item['speech_script']['lines'][0] = 'Different speech'
        with self.assertRaises(hf_cli.ArgError):
            hf_cli.copy_gate(valid, self.root)
        copy = {'hook': load_presets()['hooks'][0]['text']}
        valid = M.plan(dict(model='qwen_audio_tts', copy=copy, prompt=copy['hook']), self.out, self.state)
        hf_cli.copy_gate(valid, self.root)
        for prompt in (copy['hook'] + ' Extra words.', copy['hook'] + '\n' + copy['hook']):
            valid['items'][0]['prompt'] = prompt
            with self.assertRaises(hf_cli.ArgError): hf_cli.copy_gate(valid, self.root)

    def test_clone_origin_checks_path_hash_and_submit(self):
        import refs
        spec = self.voice_spec()
        spec.update(model='seed_audio', params=dict(voice_type='element', voice_id='fixture-voice'), voice_rights_evidence='Fixture permission')
        source = self.root/'own.mp3'; source.write_bytes(b'fixture voice bytes')
        spec['audio_reference'] = str(source)
        with self.assertRaises(ValueError): Q.voice_plan(spec, self.out, self.state)
        spec['voice_reference_approval'] = dict(sha256=sha(source), source='own:fixture', roles_by='human', allowed_roles=['identity'], evidence='Fixture Max owns voice')
        with patch.object(refs, 'registry', return_value={'items': []}):
            valid = Q.voice_plan(spec, self.out, self.state)
            self.assertIsNone(hf_cli.copy_gate(valid, self.root))
        for origin in ('lesson:audio/example', 'competitor:audio/example'):
            with patch.object(refs, 'registry', return_value={'items': [dict(sha256=sha(source), source=origin)]}):
                with self.assertRaises(ValueError): Q.voice_plan(spec, self.out, self.state)
                with self.assertRaises(hf_cli.ArgError): hf_cli.copy_gate(valid, self.root)
        lesson = self.root/'AI generation/ai-kreativ-challenge/urok-2/files/001.mp4'
        lesson.parent.mkdir(parents=True); lesson.write_bytes(source.read_bytes())
        spec['audio_reference'] = str(lesson)
        with self.assertRaises(ValueError): Q.voice_plan(spec, self.out, self.state)

    def test_enhance_marks_delivery_without_changing_spoken_words(self):
        spec = self.voice_spec(); spec.update(enhance=True, denoise=False)
        result = Q.voice_plan(spec, self.out, self.state)
        workflow = result['voice_workflow']; delivery = workflow['delivery']
        self.assertTrue(delivery['annotations'])
        self.assertIn('[', delivery['annotated_text'])
        self.assertNotIn('afftdn', workflow['local_filter'])
        self.assertIn(delivery['instruction'], result['items'][0]['params']['instruction'])
        self.assertEqual(result['items'][0]['prompt'], '\n'.join(spec['script']['lines'] + [spec['script']['ctas'][spec['script']['selected_cta']]]))
        self.assertIn('afftdn', Q.audio_filter('kitchen', denoise=True))
        hf_cli.copy_gate(result, self.root)

    def test_references_cover_exact_assets_and_i2v_needs_image(self):
        image = self.root/'frame.png'; image.write_bytes(png(9, 16))
        spec = video_fixture.Prompts().spec()
        media = {'image_references': [str(image)]}
        result = M.plan(dict(model='seedance_2_0', prompt_spec=spec, media=media), self.out, self.state)
        self.assertTrue(result['items'][0]['preflight']['ok'])
        for refs, assets in [([dict(id='Image99', role='layout')], media), ([], media), ([], {}), (spec['references'], {})]:
            with self.subTest(refs=refs, assets=assets):
                with self.assertRaises(ValueError):
                    M.plan(dict(model='seedance_2_0', prompt_spec=dict(spec, references=refs), media=assets), self.out, self.state)
        result['items'][0]['prompt_spec']['references'][0]['id'] = 'Image99'
        with self.assertRaises(hf_cli.ArgError): hf_cli.copy_gate(result, self.root)

    def test_empirical_survives_unchanged_qc_and_video_but_revokes_changes(self):
        card = P.lock('spam_calls', P.start('spam_calls')['hooks'][0]['id'], 'paper_press')
        card['complexity']['materials'] = 2
        card['empirical'] = dict(kind='user_report', reported_by='max', statement='Fixture worked', note='same mechanism',
            contract_sha256=digest({k:card[k] for k in ('motion_contract','complexity','object','material','text_method')}),
            invariants_sha256=digest(dict(invariants=card['invariants'], protected_zone=card['protected_zone'], camera=card['camera'])))
        image = self.root/'frame.png'; image.write_bytes(png(9,16))
        answer = dict(checks={k:True for k in P.QC_CHECKS}, contract=deepcopy(card['motion_contract']), keep=['exact headline','object count'], risk=[], blocking=[], cosmetic=[], grade='GREEN')
        result = P.qc(card, image, self.state, runner=lambda *a, **k: deepcopy(answer))
        self.assertEqual(result['status'], 'PASS')
        request = P.video_spec(card, result, image)
        self.assertEqual(request['physical_card']['empirical'], card['empirical'])
        planned = M.plan(request, self.out, self.state)
        hf_cli.copy_gate(planned, self.root)
        # Explicitly repeating unchanged invariants/default support is not a new mechanism.
        explicit=deepcopy(answer)
        explicit['contract'].update(camera=card['camera'],protected_zone=card['protected_zone'],support_plane='horizontal')
        self.assertEqual(P.qc(card,image,self.state,runner=lambda *a,**k:explicit)['status'],'PASS')
        nested=deepcopy(card)
        nested['motion_contract'].update(camera=card['camera'],protected_zone=card['protected_zone'])
        nested['empirical']['contract_sha256']=digest({k:nested[k] for k in ('motion_contract','complexity','object','material','text_method')})
        same=deepcopy(answer);same['contract']=deepcopy(nested['motion_contract'])
        self.assertEqual(P.qc(nested,image,self.state,runner=lambda *a,**k:same)['status'],'PASS')
        for field, value in [('contact','one lower blank edge'), ('camera','dolly'), ('protected_zone','different upper zone')]:
            changed = deepcopy(answer); changed['contract'][field] = value
            result = P.qc(card, image, self.state, runner=lambda *a, **k: changed)
            self.assertEqual(result['status'], 'FIX FIRST')
            self.assertIn('materials', result['blocking'])

    def test_meta_107_char_18_word_opening_keeps_semantic_pass(self):
        primary = next(h['text'] for h in load_presets()['hooks'] if h['id']=='H003')
        self.assertEqual((len(primary), len(primary.split())), (107,18))
        copy = {'hook':load_presets()['hooks'][0]['text'], 'sub':load_presets()['angles']['spam_calls']['short_promise']}
        def runner(*args, **kwargs):
            def checks(text): return {k:dict(ok=True, reason='Fixture semantic PASS', copy_excerpt=text, evidence_excerpt='dossier_reasoning_hypothesis') for k in R.quality({})}
            chain = R.context()['benefit_chains'][0]
            steps = [dict(question='So What?', answer=t, evidence_excerpt=t) for t in chain['so_what']]
            steps[-1]['emotional_result'] = chain['emotional']
            return dict(parts={'creative':checks(copy['hook']), 'primary_text':checks(primary)}, steps=steps)
        result = R.semantic_assess(dict(copy=copy,primary_text=primary), self.state, runner=runner)
        self.assertTrue(result['parts']['primary_text']['concise']['ok'])
        self.assertEqual(result['parts']['primary_text']['concise']['reason'], 'Fixture semantic PASS')
        self.assertFalse(R.quality({'hook':primary})['concise'])

    def test_explore_grid_critic_receives_own_lesson_and_pixel_defect(self):
        import explore, lesson_rubric, lessons_static
        plan = explore.plan(8, no_refs=True, with_grids=True, out=self.out, state=self.state)
        item = next(i for i in plan['items'] if i['format']=='info_grid')
        self.assertIn('L3.9', item['lesson_ids'])
        self.assertIn('L3.9', [r['id'] for r in lesson_rubric.rubric(item)])
        batch = explore.save_plan(plan, self.out, self.state); bdir=self.out/batch['batch_id']
        self.delivered(bdir, batch)
        def runner(prompt, *a, **kw):
            criteria=json.loads(prompt.split('\nLESSON RUBRIC\n')[1]); ids=[c['id'] for c in criteria]
            checks={i:i!='L3.9' for i in ids}
            return dict(warnings=['Fixture pixel defect'] if 'L3.9' in ids else [], fix_ru='Increase the dominant tile', lesson_checks=checks,
                defects=[dict(criterion='L3.9', defect='No dominant tile', observation='all six cells have equal visual weight')] if 'L3.9' in ids else [])
        results=lessons_static.critic(bdir,self.state,runner=runner)
        grid=next(r for r in results if 'L3.9' in r['lesson_checks'])
        self.assertFalse(grid['lesson_checks']['L3.9'])
        self.assertEqual(grid['defects'][0]['criterion'], 'L3.9')
        self.assertTrue(grid['advisory'])

    def test_shipped_prompt_has_complete_visual_contract(self):
        import video_prompts
        spec=read_json(Path(__file__).parents[1]/'presets/video/lesson_prompt.json')
        result=video_prompts.build('seedance_2_0',spec)
        self.assertTrue(all(result['preflight']['results'][k]['ok'] for k in ('subject','scene','style','framing','lighting')))
        self.assertFalse(result['preflight']['ok'])
        frame=self.root/'frame.png';frame.write_bytes(png(9,16))
        result=video_prompts.build('seedance_2_0',spec,{'image_references':[str(frame)]})
        self.assertTrue(result['preflight']['ok'])

    def test_canvas_rejects_approved_png_and_missing_other_schema(self):
        import lesson_presets as S
        _,_,item=self.approved()
        base=dict(route='execute_preset',source_id=item['id'],source_out=str(self.out),source_state=str(self.state))
        for preset in S.catalog()['items'][:2]:
            with self.assertRaises(ValueError): S.plan(dict(base,preset_id=preset['id']),self.out,self.state)

    def canvas_spec(self):
        import lesson_presets as S, jobs
        # Existing fetched-media journal contract; no service, upload or generation.
        bdir=self.out/'source-video';bdir.mkdir(parents=True)
        file=bdir/'clip.mp4';file.write_bytes(b'fixture fetched video')
        job='aaaaaaaa-0000-4000-8000-000000000000'
        item=dict(index=0,id='source-01',model='seedance_2_0',kind='video',prompt='fixture',params={},input_sha256='fixture-input')
        batch=dict(batch_id='source-video',kind='vif_gen',items=[item])
        write_json(bdir/'batch.json',batch)
        journal=jobs.load_jobs(bdir,hf_cli._mini(batch));_,attempt=jobs.register_attempt(journal,[0],jobs.evidence_map(hf_cli._mini(batch),{},None))
        jobs.merge_rows(journal,[dict(index=0,job_id=job,status='completed',url='https://example.test/clip.mp4')],{0},for_attempt=attempt);jobs.save_jobs(bdir,journal,{0})
        write_json(bdir/'media.json',{'0':dict(path='clip.mp4',sha256=sha(file),job_id=job,rights='own_generated',input_sha256='fixture-input',bytes=file.stat().st_size,probe=dict(video={'codec':'h264'},duration=6))})
        return dict(route='execute_preset',preset_id=S.catalog()['items'][0]['id'],config=dict(start_seconds=0,end_seconds=6,target_fps=8,resolution='1k'),
                    source=dict(batch=str(bdir),index=0,review=dict(video_sha256=sha(file),verdict='approve',reviewer='Max',reviewed_at='2026-10-08',full_video=True,evidence='Fixture Max approved video')))

    def test_canvas_schema_config_source_and_verified_price(self):
        import lesson_presets as S
        spec=self.canvas_spec();result=S.plan(spec,self.out,self.state)
        self.assertEqual(result['request']['media']['source_video'],[dict(id=result['source']['media_id'],type='video_job')])
        self.assertEqual(result['schema_snapshot'],read_json(S.CANVAS))
        self.assertEqual(result['request']['config']['outline_instrument'],'spray')
        # Live run 09.10.2026: 1 s x 4 fps x 1k charged exactly 8 credits -> per frame 2, unitScale is not a divisor.
        self.assertEqual(result['planning_status'],'priced')
        self.assertEqual(result['est_credits'],96)
        self.assertEqual(result['price_hint']['credits'],96)
        self.assertTrue(result['price_hint']['verified'])
        self.assertIsNone(result['execution_blocker'])
        for field,value in [('unknown',1),('target_fps',25),('target_fps',True),('resolution','8k'),('start_seconds',float('nan')),('end_seconds',.5),('end_seconds',12),('end_seconds',7),('outline_color','red'),('outline_instrument','ink')]:
            with self.subTest(field=field,value=value):
                with self.assertRaises(ValueError): S.plan(dict(spec,config=dict(spec['config'],**{field:value})),self.out,self.state)
        for field in ('start_seconds','end_seconds','target_fps','resolution'):
            bad=deepcopy(spec);bad['config'].pop(field)
            with self.assertRaises(ValueError):S.plan(bad,self.out,self.state)
        for edit in ('job','hash','review','image'):
            bad=deepcopy(spec)
            if edit=='review':bad['source']['review']['verdict']='rework'
            else:
                media=read_json(Path(spec['source']['batch'])/'media.json')
                changed=deepcopy(media)
                if edit=='job':changed['0']['job_id']='bbbbbbbb-0000-4000-8000-000000000000'
                elif edit=='hash':changed['0']['sha256']='0'*64
                else:changed['0']['probe']={'image':{},'duration':6}
                write_json(Path(spec['source']['batch'])/'media.json',changed)
            with self.assertRaises(ValueError):S.plan(bad,self.out,self.state)
            if edit!='review':write_json(Path(spec['source']['batch'])/'media.json',media)
        for preset in S.catalog()['items'][1:]:
            self.assertEqual(preset['schema_status'],'needs_schema_snapshot')
            with self.assertRaisesRegex(ValueError,'needs_schema_snapshot'):
                S.plan(dict(spec,preset_id=preset['id']),self.out,self.state)

    def test_tts_paid_gates_unknown_quote_and_outcome_never_resend(self):
        import vif_ledger as ledger
        hook=load_presets()['hooks'][0]['text']
        schema={'params':[{'name':'prompt','required':True}], 'rules':[]}
        for model in ('qwen_audio_tts','seed_audio'):
            with self.subTest(model=model):
                state=self.state/model
                planned=M.plan(dict(model=model,prompt=hook,copy={'hook':hook}),self.out,state)
                bdir=Path(planned['path']).parent
                with patch.object(hf_cli,'schema',return_value=schema), patch.object(hf_cli,'quote',return_value=2) as quote, patch.object(hf_cli,'run_cli',return_value=(0,'unparseable fixture response','')) as create:
                    with self.assertRaises(ledger.BudgetError):hf_cli.submit_batch(bdir,state,log=lambda *a:None)
                    with self.assertRaises(ledger.BudgetError):hf_cli.submit_batch(bdir,state,confirm_credits=2,note='Fixture Max go',log=lambda *a:None)
                    create.assert_not_called();quote.assert_not_called()
                    ledger.init(state,10,'Fixture Max cap')
                    quote.return_value=None
                    with self.assertRaises(ledger.BudgetError):hf_cli.submit_batch(bdir,state,confirm_credits=2,note='Fixture Max go',log=lambda *a:None)
                    quote.return_value=3
                    with self.assertRaises(ledger.BudgetError):hf_cli.submit_batch(bdir,state,confirm_credits=2,note='Fixture Max go',log=lambda *a:None)
                    create.assert_not_called();self.assertEqual(ledger.summary(state)['held'],0)
                    quote.return_value=2
                    result=hf_cli.submit_batch(bdir,state,confirm_credits=2,note='Fixture Max go',log=lambda *a:None)
                    self.assertEqual(result['unknown'],[0])
                    self.assertEqual(ledger.summary(state)['unknown'],2)
                    hf_cli.submit_batch(bdir,state,confirm_credits=2,note='Fixture Max go',log=lambda *a:None)
                    self.assertEqual(create.call_count,1)

    def test_tts_mutation_during_quote_stops_before_create(self):
        import vif_ledger as ledger
        ledger.init(self.state,10,'Fixture cap')
        hook=load_presets()['hooks'][0]['text']
        planned=M.plan(dict(model='qwen_audio_tts',prompt=hook,copy={'hook':hook}),self.out,self.state)
        bdir=Path(planned['path']).parent
        def quote(*args):
            changed=read_json(bdir/'batch.json');changed['items'][0]['prompt']='Guaranteed to stop every call.'
            write_json(bdir/'batch.json',changed);return 2
        with patch.object(hf_cli,'schema',return_value={'params':[{'name':'prompt','required':True}],'rules':[]}), patch.object(hf_cli,'quote',side_effect=quote), patch.object(hf_cli,'run_cli') as create:
            with self.assertRaisesRegex(hf_cli.ArgError,'TTS prompt differs'):
                hf_cli.submit_batch(bdir,self.state,confirm_credits=2,note='Fixture Max go',log=lambda *a:None)
            create.assert_not_called()
        self.assertEqual(ledger.summary(self.state)['held'],0)
