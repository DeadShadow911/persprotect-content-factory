"""BRIEF-44: real local routes, fake OCR/paid transport, no network or generation."""
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch, Mock
import json

from factory.tests.test_brief38 import Base
from factory.tests.test_imagecheck import png
from factory.tests.test_fix39_workflows import avatar_answer
from core import read_json, write_json


class Brief44(Base):
    def source(self):
        batch = self.plan(4, no_refs=True)
        return next(i for i in batch['items'] if i.get('persona'))

    def exported_prompt(self, target='midjourney'):
        import external_images as E
        item = self.source()
        doc = E.export_prompt(item, target)
        file = self.root / 'prompt.json'
        write_json(file, doc)
        frame = self.root / 'human.png'
        w, h = map(int, item['ratio'].split(':'))
        frame.write_bytes(png(w * 8, h * 8))
        return item, doc, file, frame

    def import_one(self, target='midjourney'):
        import external_images as E
        from textcheck import expected_strings
        item, doc, file, frame = self.exported_prompt(target)
        with patch('textcheck.ocr', return_value=expected_strings(item)):
            batch = E.import_external(frame, target, file, self.out, self.state)
        return batch, frame

    def test_staging_static_and_avatar(self):
        import hero_staging as H
        import lesson_avatar as A
        from provider_request import static_prompt
        item = self.source()
        for setting in H.SETTINGS:
            staged = H.static_item(item, setting)
            self.assertIn(H.SETTINGS[setting], staged['prompt'])
            self.assertTrue(static_prompt(staged))
            draft = A.draft('spam_calls', 'neighbor', self.state,
                            runner=lambda *a, **kw: avatar_answer(), setting=setting)
            approved = A.approve(draft, 'Max fixture', cta=1)
            request = A.stage(approved, 'angles', {'image': 'local.png'})
            self.assertIn(H.SETTINGS[setting], request['prompt'])

    def test_staging_claims_blocked_even_with_human_approval(self):
        import hero_staging as H
        import lesson_avatar as A
        from lint import authority_findings
        claims = ['I am a doctor', 'Certified security expert', 'As seen on CNN',
                  'Award-winning specialist', 'Customer testimonial: this saved me',
                  'Я врач', 'Дипломированный эксперт', 'Отзывы клиентов: рекомендую']
        for claim in claims:
            self.assertTrue(authority_findings({'story': claim}), claim)
            item = self.source(); item['copy']['hook'] = claim
            with self.assertRaises(ValueError): H.static_item(item, 'podcast')
            draft = A.draft('spam_calls', 'neighbor', self.state,
                            runner=lambda *a, **kw: avatar_answer(), setting='podcast')
            draft['ctas'][1] = claim
            with self.assertRaises(ValueError): A.approve(draft, 'Max fixture', cta=1)

    def test_cadence_missed_window(self):
        import cadence
        result = cadence.status(self.out, self.state, since='2026-10-05', at='2026-10-10T00:00:00+03:00')
        self.assertEqual([r['status'] for r in result['windows']], ['пропущено', 'пропущено'])
        self.assertIn('Hermes', result['reminder'])
        self.assertFalse(self.state.exists())

    def test_learn_next_carries_production_schedule(self):
        import learn
        from prompt_builder import load_presets
        from factory.tests.test_learn import snapshot
        analysis = learn.analyze(snapshot([]), state_dir=self.state)
        plan = learn.plan_next(analysis, load_presets())
        self.assertEqual(plan['cadence']['weekdays'], [1, 4])
        self.assertIn('вторник и пятница', learn.render_next(plan))

    def test_external_full_route_all_generators(self):
        import external_images as E
        from textcheck import expected_strings
        from export import select
        from core import load_registry
        for generator in ('midjourney', 'krea', 'reve', 'another-generator'):
            item, doc, file, frame = self.exported_prompt(generator)
            if generator == 'midjourney': self.assertIn('--ar '+item['ratio']+' --style raw', doc['prompt'])
            with patch('textcheck.ocr', return_value=expected_strings(item)):
                batch = E.import_external(frame, generator, file, self.out, self.state)
            self.assertEqual(batch['items'][0]['origin']['source'], 'external:'+generator)
            bdir = self.out / batch['batch_id']; iid = batch['items'][0]['id']
            self.assertTrue((bdir/'gallery.html').is_file())
            with patch('textcheck.ocr', return_value=expected_strings(item)):
                self.assertEqual(self.cli('textcheck', '--batch', str(bdir), '--force')[0], 0)
            self.assertEqual(select(batch, load_registry(self.state), bdir, 'ready')[0], [])
            self.assertEqual(self.cli('verdict', '--batch', str(bdir), '--id', iid, '--v', 'approve')[0], 0)
            self.assertEqual(self.cli('export', '--batch', str(bdir))[0], 0)
            manifest = read_json(bdir/'export/manifest.json')
            self.assertEqual(len(manifest['files']), 1)
            self.assertEqual(manifest['files'][0]['origin']['sha256'], E.sha(frame))
            with patch('textcheck.ocr', return_value=expected_strings(item)+['Unauthorized']):
                self.assertEqual(self.cli('textcheck', '--batch', str(bdir), '--force')[0], 0)
            self.assertEqual(load_registry(self.state)['items'][iid]['text_check']['status'], 'fail')
            self.assertNotEqual(self.cli('export', '--batch', str(bdir))[0], 0)

    def test_external_rejects_extra_ocr_corrupt_prompt_and_pixels(self):
        import external_images as E
        from textcheck import expected_strings
        item, doc, file, frame = self.exported_prompt()
        with patch('textcheck.ocr', return_value=None):
            with self.assertRaisesRegex(ValueError, 'OCR unavailable'): E.import_external(frame, 'midjourney', file, self.out, self.state)
        with patch('textcheck.ocr', return_value=expected_strings(item)+['As seen on CNN']):
            with self.assertRaisesRegex(ValueError, 'OCR|text|authority_claim'): E.import_external(frame, 'midjourney', file, self.out, self.state)
        doc['prompt'] += ' Write BONUS on the image.'; write_json(file, doc)
        with self.assertRaises(ValueError): E.import_external(frame, 'midjourney', file, self.out, self.state)
        frame.write_bytes(b'not an image')
        with self.assertRaises(ValueError): E.import_external(frame, 'midjourney', file, self.out, self.state)

    def test_external_identity_and_export_sha(self):
        import refs
        from lesson_models import sha
        batch, frame = self.import_one()
        with patch.object(refs, 'HERE', self.root):
            refs.add(frame, ['layout'], 'external:midjourney')
            with self.assertRaises(ValueError): refs.check_file_identity(frame)
            refs.check_file_identity(frame, declaration=dict(source='own:Max synthetic character', roles_by='human', allowed_roles=['identity']))
        bdir = self.out/batch['batch_id']; item = batch['items'][0]
        self.assertEqual(self.cli('verdict', '--batch', str(bdir), '--id', item['id'], '--v', 'approve')[0], 0)
        image = bdir/'img'/(item['id']+'.png'); image.write_bytes(png(2, 2))
        self.assertNotEqual(sha(image), item['origin']['sha256'])
        self.assertNotEqual(self.cli('export', '--batch', str(bdir))[0], 0)

    def test_cadence_counts_export_only_in_its_window(self):
        import cadence
        with patch.dict('os.environ', FACTORY_NOW='2026-10-06T12:00:00+03:00'):
            batch, _ = self.import_one(); bdir = self.out/batch['batch_id']
            self.assertEqual(self.cli('verdict', '--batch', str(bdir), '--id', batch['items'][0]['id'], '--v', 'approve')[0], 0)
            self.assertEqual(self.cli('export', '--batch', str(bdir))[0], 0)
        result = cadence.status(self.out, self.state, since='2026-10-05', at='2026-10-10T00:00:00+03:00')
        self.assertEqual([r['status'] for r in result['windows']], ['сделано', 'пропущено'])
        self.assertEqual(result['windows'][0]['batches'], [batch['batch_id']])

    def fal_spec(self):
        return dict(model='kling', prompt='A synthetic adult standing still. No text.',
                    params={'aspect_ratio':'9:16', 'duration':5, 'cfg_scale':0.5}, textless=True)

    def reviewed_fal(self, sweep=False):
        import fal_provider as P
        from provider_request import review_document, planned_payload
        spec = self.fal_spec()
        plan = P.plan(spec, self.out, sweep=sweep)
        for item in plan['items']:
            review = review_document(item, planned_payload(item, plan, Path(plan['path']).parent))
            review.update(reviewed_by='max', evidence='Max fixture exact directions')
            item['request_review'] = review
        # Review is supplied on a new plan, never an edit to a frozen request.
        spec['request_reviews'] = [i['request_review'] for i in plan['items']]
        return P.plan(spec, self.out, sweep=sweep)

    def price(self):
        import fal_provider as P
        cfg = P.config()
        for model in cfg['models'].values(): model['price_usd'] = 0.2
        return patch.object(P, 'config', return_value=cfg)

    def test_fal_plan_prices_and_cfg_sweep(self):
        import fal_provider as P
        result = P.plan(self.fal_spec(), self.out, sweep=True)
        self.assertEqual(result['planning_status'], 'quote_required')
        self.assertIsNone(result['total_usd'])
        self.assertEqual([i['params']['cfg_scale'] for i in result['items']], [0.25, 0.5, 0.75])
        self.assertEqual(len({i['prompt'] for i in result['items']}), 1)
        self.assertEqual(result['execution_blocker'], 'provider_key_required')
        for model in ('reve', 'krea'):
            image = P.plan(dict(model=model, prompt='Plain empty room.', textless=True), self.out)
            self.assertEqual(image['items'][0]['kind'], 'image')

    def test_fal_gate_amount_journal_and_unknown_no_retry(self):
        import fal_provider as P
        with self.price(), patch.object(P, 'load_key', return_value='fixture-key'):
            plan = self.reviewed_fal(); bdir = Path(plan['path']).parent
            fake = Mock(return_value={'request_id':'fixture-job'})
            with self.assertRaises(ValueError): P.submit(bdir, self.state, 0.1, 'Max fixture', transport=fake)
            self.assertEqual(fake.call_count, 0)
            result = P.submit(bdir, self.state, 0.2, 'Max fixture', transport=fake)
            self.assertEqual(result['submitted'], [0])
            self.assertEqual(fake.call_count, 1)
            self.assertEqual(P.submit(bdir, self.state, 0.2, 'Max fixture', transport=fake)['submitted'], [])
            self.assertEqual(fake.call_count, 1)
            plan = self.reviewed_fal(); bdir = Path(plan['path']).parent
            failure = Mock(side_effect=TimeoutError('unknown'))
            result = P.submit(bdir, self.state, 0.2, 'Max fixture', transport=failure)
            self.assertEqual(result['unknown'], [0])
            P.submit(bdir, self.state, 0.2, 'Max fixture', transport=failure)
            self.assertEqual(failure.call_count, 1)
            self.assertEqual(P.status(bdir)['attempts'][0]['status'], 'unknown')

    def test_fal_final_gate_blocks_prompt_and_schema_tampering(self):
        import fal_provider as P
        from provider_request import plan_hash
        from hf_cli import ArgError
        with self.price(), patch.object(P, 'load_key', return_value='fixture-key'):
            plan = self.reviewed_fal(); bdir = Path(plan['path']).parent
            plan['items'][0]['prompt'] += ' Write "Certified doctor".'
            plan['items'][0]['request_plan_sha256'] = plan_hash(plan['items'][0])
            write_json(bdir/'batch.json', plan)
            fake = Mock()
            with self.assertRaises((ValueError, ArgError)): P.submit(bdir, self.state, 0.2, 'Max fixture', transport=fake)
            self.assertEqual(fake.call_count, 0)
            self.assertFalse((bdir/'fal-attempts.json').exists())
        spec = self.fal_spec(); spec['params']['cfg_scale'] = 2
        with self.assertRaises(ValueError): P.plan(spec, self.out)
        spec = self.fal_spec(); spec['media'] = {'image_references':['competitor.png']}
        with self.assertRaises(ValueError): P.plan(spec, self.out)

    def test_fal_missing_price_key_transport_and_review_are_closed(self):
        import fal_provider as P
        fake = Mock()
        plan = self.reviewed_fal(); bdir = Path(plan['path']).parent
        with self.assertRaisesRegex(ValueError, 'quote_required'):
            P.submit(bdir, self.state, 0.2, 'Max fixture', transport=fake)
        with self.price():
            plan = self.reviewed_fal(); bdir = Path(plan['path']).parent
            with self.assertRaisesRegex(ValueError, 'transport'):
                P.submit(bdir, self.state, 0.2, 'Max fixture')
            with patch.object(P, 'load_key', side_effect=ValueError('provider_key_required')):
                with self.assertRaisesRegex(ValueError, 'provider_key_required'):
                    P.submit(bdir, self.state, 0.2, 'Max fixture', transport=fake)
        self.assertEqual(fake.call_count, 0)

    def test_cli_routes_export_import_stage_cadence_fal_and_cfg(self):
        import external_images as E
        from textcheck import expected_strings
        from lessons_static import save_items
        item = self.source()
        source = save_items([item], self.out, self.state, 'fixture')
        bdir = self.out/source['batch_id']; file = self.root/'handoff.json'
        self.assertEqual(self.cli('hero-stage', '--batch', str(bdir), '--setting', 'podcast')[0], 0)
        result = self.cli('prompt', 'export', '--batch', str(bdir), '--target', 'midjourney', '--save', str(file))
        self.assertEqual(result[0], 0, result[2])
        doc = read_json(file)
        self.assertEqual(file.with_suffix('.txt').read_text(encoding='utf-8'), doc['prompt'])
        frame = self.root/'cli.png'; w, h = map(int, item['ratio'].split(':')); frame.write_bytes(png(w*8, h*8))
        with patch('textcheck.ocr', return_value=expected_strings(item)):
            result = self.cli('import-external', '--file', str(frame), '--generator', 'midjourney', '--prompt-file', str(file))
        self.assertEqual(result[0], 0, result[2])
        self.assertEqual(self.cli('cadence', 'status', '--since', '2026-10-05')[0], 0)
        spec = self.root/'fal.json'; write_json(spec, self.fal_spec())
        for command in [('fal', 'plan'), ('cfg', 'sweep')]:
            result = self.cli(*command, '--file', str(spec))
            self.assertEqual(result[0], 0, result[2])
            plan = json.loads(result[1])
            self.assertEqual(self.cli('fal', 'status', '--batch', str(Path(plan['path']).parent))[0], 0)
        self.assertEqual(self.cli('fal', 'models')[0], 0)

    def test_malformed_local_inputs_fail_closed(self):
        import cadence
        import fal_provider as P
        import external_images as E
        with self.assertRaises(ValueError): P.status(self.root/'missing')
        with self.assertRaises(ValueError): E.validate_document(None, 'midjourney')
        write_json(self.out/'broken/export/manifest.json', None)
        write_json(self.out/'broken/batch.json', [])
        result = cadence.status(self.out, self.state, since='2026-10-05', at='2026-10-10T00:00:00+03:00')
        self.assertEqual(result['invalid_exports'], ['broken'])

    def test_fal_request_review_and_all_three_gates(self):
        import fal_provider as P
        from hf_cli import ArgError
        with self.price(), patch.object(P, 'load_key', return_value='fixture-key'):
            plan = P.plan(self.fal_spec(), self.out)
            fake = Mock(return_value={'request_id':'fixture-job'})
            with self.assertRaisesRegex(ArgError, 'request_review'):
                P.submit(Path(plan['path']).parent, self.state, 0.2, 'Max', transport=fake)
            self.assertEqual(fake.call_count, 0)
            plan = self.reviewed_fal(sweep=True)
            result = P.submit(Path(plan['path']).parent, self.state, 0.6, 'Max three tests', transport=fake)
            self.assertEqual(result['submitted'], [0, 1, 2])
            self.assertEqual(result['held_usd'], 0.6)
            self.assertEqual([c.kwargs['payload']['cfg_scale'] for c in fake.call_args_list], [0.25, 0.5, 0.75])
            self.assertEqual({c.kwargs['payload']['duration'] for c in fake.call_args_list}, {'5'})
            self.assertNotIn('fixture-key', (Path(plan['path']).parent/'fal-attempts.json').read_text('utf-8'))

    def test_cadence_window_boundaries_and_no_future_completion(self):
        import cadence
        result = cadence.status(self.out, self.state, since='2026-10-05', at='2026-10-06T23:59:59+03:00')
        self.assertEqual(result['windows'][0]['status'], 'открыто')
        result = cadence.status(self.out, self.state, since='2026-10-05', at='2026-10-06T21:00:00+00:00')
        self.assertEqual(result['windows'][0]['status'], 'пропущено')
        with self.assertRaises(ValueError): cadence.status(self.out, self.state, at='2026-10-06T23:59:59')

    def test_cadence_reexport_does_not_move_completed_window(self):
        import cadence
        with patch.dict('os.environ', FACTORY_NOW='2026-10-06T12:00:00+03:00'):
            batch, _ = self.import_one(); bdir = self.out/batch['batch_id']
            self.assertEqual(self.cli('verdict', '--batch', str(bdir), '--id', batch['items'][0]['id'], '--v', 'approve')[0], 0)
            self.assertEqual(self.cli('export', '--batch', str(bdir))[0], 0)
        with patch.dict('os.environ', FACTORY_NOW='2026-10-09T12:00:00+03:00'):
            self.assertEqual(self.cli('export', '--batch', str(bdir))[0], 0)
        result = cadence.status(self.out, self.state, since='2026-10-05', at='2026-10-10T00:00:00+03:00')
        self.assertEqual([r['status'] for r in result['windows']], ['сделано', 'пропущено'])

    def test_fal_key_only_fixed_profile_file(self):
        import fal_provider as P
        profile = self.root/'profile'
        with patch.dict('os.environ', USERPROFILE=str(profile), FAL_KEY='must-not-be-used'):
            with self.assertRaisesRegex(ValueError, 'provider_key_required'): P.load_key()
            write_json(profile/'.nexpanse/fal.json', {'api_key':'fixture-local-only'})
            self.assertEqual(P.load_key(), 'fixture-local-only')

    def test_fal_image_adapters_reach_shared_gate_with_bank_copy(self):
        import fal_provider as P
        import provider_request as G
        hook = self.source()['copy']['hook']
        with self.price(), patch.object(P, 'load_key', return_value='fixture-key'):
            for model in ('reve', 'krea'):
                spec = dict(model=model, prompt='An empty wall. Display text "'+hook+'".', copy={'hook':hook})
                preview = P.plan(spec, self.out); item = preview['items'][0]
                review = G.review_document(item, G.planned_payload(item, preview, Path(preview['path']).parent))
                review.update(reviewed_by='max', evidence='Max fixture exact image request')
                spec['request_reviews'] = [review]
                plan = P.plan(spec, self.out)
                fake = Mock(return_value={'request_id':'fixture-'+model})
                with patch.object(G, 'validate', wraps=G.validate) as gate:
                    result = P.submit(Path(plan['path']).parent, self.state, 0.2, 'Max fixture USD', transport=fake)
                self.assertEqual(result['submitted'], [0])
                self.assertGreaterEqual(gate.call_count, 2)
                self.assertEqual(fake.call_args.kwargs['endpoint'], P.config()['models'][model]['endpoint'])
                self.assertEqual(fake.call_args.kwargs['payload']['prompt'], spec['prompt'])

    def test_external_approve_does_not_grant_own_identity(self):
        import provider_request as G
        import lesson_models as M
        import refs
        batch, frame = self.import_one()
        bdir = self.out/batch['batch_id']; item = batch['items'][0]
        self.assertEqual(self.cli('verdict', '--batch', str(bdir), '--id', item['id'], '--v', 'approve')[0], 0)
        path = bdir/'img'/(item['id']+'.png')
        approval = dict(id=item['id'], out=str(self.out), state=str(self.state), sha256=M.sha(path))
        request = dict(model='nano_banana_pro', prompt='Preserve the same identity.',
                       media={'image_references':[str(path)]}, reference_approval=approval)
        with patch.object(refs, 'HERE', self.root):
            with self.assertRaisesRegex(ValueError, 'own'): M.validate_references(request)
            with self.assertRaisesRegex(ValueError, 'own'):
                G.media_check(request['media'], request, batch, bdir)
            refs.add(path, ['identity'], 'own:Max explicitly approves reuse of this synthetic identity')
            M.validate_references(request)
            with patch.object(G, 'decoded_media', return_value=True):
                resolved, hashes = G.media_check(request['media'], request, batch, bdir)
            self.assertEqual(hashes['image_references'][0]['sha256'], M.sha(path))
