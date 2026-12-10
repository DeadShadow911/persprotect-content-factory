"""BRIEF-17a regression contracts; all work in temporary namespaces, fake CLI only."""
import copy
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import hf_cli as H
import vif_plan as P
import vif_recipes as R
import vif_ledger as L
import vif_assets as A
import vif_concepts as C
import vif_script as S
from vif_audit import audit_outputs
from vif_copycheck import require_copy, gate_batch, CopyError
from prompt_builder import load_presets
from core import read_json, write_json

BASE = {'label': 'A', 'concept': 'C01', 'recipe': 'ugc_presenter_sandwich'}
LIVE = [BASE, {'label': 'B', 'base': 'A', 'change': {'hook': 'H004'}},
        {'label': 'C', 'base': 'A', 'change': {'brand': 'on'}}]


class Bridge(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.out, self.state = self.root / 'out', self.root / 'state'
        self.presets = load_presets()
        self.lib = R.load_recipes(research_file=None)

    def tearDown(self): self.tmp.cleanup()

    def plan(self, rows=None, dry=True):
        return P.plan_concepts(rows or LIVE, self.out, self.state, dry, None)

    def bundle(self, rows=None, dry=True):
        p = self.plan(rows, dry)
        d = Path(p['batches'][0]['dir'])
        return p, d, read_json(d / 'batch.json'), read_json(d / 'outputs.json')

    def cli(self, *args):
        env = dict(os.environ, VIF_HF_CLI='__disabled__', PYTHONDONTWRITEBYTECODE='1', PYTHONIOENCODING='utf-8')
        return subprocess.run([sys.executable, str(HERE / 'vif.py'), *args, '--out', str(self.out), '--state', str(self.state)],
                              env=env, capture_output=True, text=True, encoding='utf-8')

    def test_live_exact_incremental_cost_and_hook_identity(self):
        p, d, b, outs = self.bundle()
        self.assertEqual([o['est_credits'] for o in outs], [26.26, 7.75, 0])
        self.assertEqual(outs[1]['new_stages'], ['voice_a', 'lipsync_a'])
        self.assertEqual(outs[1]['changed'], {'hook': ['H002', 'H004']})
        self.assertEqual(outs[1]['base_ref'], outs[0]['id'])
        self.assertTrue(outs[2]['local_only'])
        self.assertEqual(outs[0]['labels'], outs[1]['labels'])
        self.assertEqual(outs[0]['script']['segments']['b'], outs[1]['script']['segments']['b'])
        self.assertEqual(outs[0]['script']['segments']['c'], outs[1]['script']['segments']['c'])
        self.assertEqual(outs[0]['effective_snapshot']['resolved']['identity_ref'], outs[1]['effective_snapshot']['resolved']['identity_ref'])
        self.assertEqual(p['audit']['conflicts'], [])
        result = self.cli('cost', '--batch', str(d))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('34.01', result.stdout)
        self.assertFalse((d / 'jobs.json').exists())
        self.assertFalse((self.state / 'queue.json').exists())

    def test_all_implemented_axes_truthful_one_factor(self):
        values = {'hook': 'H004', 'persona': 'woman_55', 'emotion': 'worried_low_intensity', 'scene': 'S03',
                  'archetype': 'striking', 'vibe': 'european', 'recipe': 'faceless_voiced_montage', 'pacing': 'brisk', 'brand': 'on'}
        for axis, value in values.items():
            with self.subTest(axis=axis):
                base = dict(BASE, duration_s=30)
                p = self.plan([base, {'base': 'A', 'change': {axis: value}}])
                a, b = p['outputs']
                self.assertEqual(set(b['changed']), {axis})
                self.assertEqual(set(b['locked']), set(C.AXES) - {axis})
                for locked in b['locked']:
                    self.assertEqual(a['effective_snapshot']['controls'][locked], b['effective_snapshot']['controls'][locked])
                if axis != 'hook':
                    self.assertEqual(a['script']['spoken'], b['script']['spoken'])
                    self.assertEqual(a['script']['segments'], b['script']['segments'])
                if axis in ('brand', 'pacing'): self.assertEqual(b['new_stages'], [])
                if axis == 'persona': self.assertEqual(b['new_stages'], ['character', 'lipsync_a', 'lipsync_c'])
                if axis == 'emotion':
                    stages = b['effective_snapshot']['stages']
                    character = next(s for s in stages if s['stage'] == 'character')
                    self.assertEqual(character['media'], {'image_references': ['@' + a['id'] + '.character']})
                    self.assertEqual(a['script']['spoken'], b['script']['spoken'])

    def test_ordered_hook_candidates_and_distinct_n_bound(self):
        p = copy.deepcopy(self.presets)
        c = next(c for c in p['concepts'] if c['id'] == 'C01')
        c['hook_ids'] = ['H004', 'H002']
        outs, notes = C.resolve_rows([dict(BASE, vary='hook', n=5)], p, self.lib)
        self.assertEqual([o['hook_id'] for o in outs], ['H004', 'H002'])
        self.assertTrue(notes)
        self.assertEqual(outs[1]['base_ref'], outs[0]['id'])

    def test_skipped_candidate_first_emitted_is_base(self):
        p = copy.deepcopy(self.presets)
        next(c for c in p['concepts'] if c['id'] == 'C01')['hook_ids'] = ['H_NOT_REAL', 'H002', 'H004']
        outs, _ = C.resolve_rows([dict(BASE, vary='hook', n=2)], p, self.lib)
        self.assertEqual(outs[0]['hook_id'], 'H002')
        self.assertEqual(outs[1]['base_ref'], outs[0]['id'])

    def test_refusals_are_atomic_before_ids_queue(self):
        bad = [
            [dict(BASE, nonsense=1)], [BASE, {'label': 'A', 'base': 'A'}],
            [BASE, {'base': 'future', 'change': {'brand': 'on'}}],
            [BASE, {'base': 'A', 'change': {'hook': 'H002'}}],
            [BASE, {'base': 'A', 'change': {'hook': 'H004', 'brand': 'on'}}],
            [dict(BASE, vary='voice')], [dict(BASE, change={'voice': 'fake_voice'})],
            [dict(BASE, change=['brand=on', 'brand=off'])],
            [dict(BASE, vary='brand', change={'brand': 'on'})],
            [dict(BASE, change={'hook': 'H_NOT_REAL'})], [dict(BASE, change={'persona': 'man_48'})],
            [dict(BASE, change={'emotion': 'calm'})], [dict(BASE, change={'archetype': 'object'})],
            [dict(BASE, change={'archetype': 'expert'})], [dict(BASE, change={'vibe': 'fake'})],
            [dict(BASE, change={'scene': 'S02'})], [dict(BASE, n=0)],
            [BASE, {'base': 'A', 'duration_s': 30, 'change': {'brand': 'on'}}],
        ]
        for rows in bad:
            with self.subTest(rows=rows), self.assertRaises(P.PlanError): self.plan(rows, dry=False)
            self.assertFalse(self.out.exists())
            self.assertFalse(self.state.exists())

    def test_hook_disabled_wrong_angle_cast_and_scene_pins(self):
        for mutation in ('disabled', 'angle', 'cast'):
            p = copy.deepcopy(self.presets)
            h = next(h for h in p['hooks'] if h['id'] == 'H002')
            if mutation == 'disabled': h['use'] = False
            if mutation == 'angle': h['angle'] = 'scammers'
            if mutation == 'cast': p['hook_meta']['H002']['cast'] = 'female'
            with self.subTest(mutation=mutation), self.assertRaises(ValueError): C.resolve_rows([BASE], p, self.lib)
        with self.assertRaisesRegex(P.PlanError, 'scene pin'):
            self.plan([{'concept': 'C03', 'recipe': BASE['recipe'], 'change': {'scene': 'S03'}}])

    def test_shipped_concepts_audit_or_reasoned_refusal(self):
        for cid in ('C01', 'C04', 'C11'):
            with self.subTest(concept=cid):
                p = self.plan([{'concept': cid, 'recipe': BASE['recipe'], 'duration_s': 30}])
                self.assertEqual(p['audit']['conflicts'], [])
                self.assertEqual(p['outputs'][0]['effective_snapshot']['concept']['status'], 'approved' if cid == 'C01' else 'draft')
        with self.assertRaisesRegex(P.PlanError, 'authored.*ordered contract'):
            self.plan([{'concept': 'C03', 'recipe': BASE['recipe'], 'duration_s': 30}])

    def test_five_formula_contracts_realised_and_missing_pain_blocked(self):
        c = copy.deepcopy(next(c for c in self.presets['concepts'] if c['id'] == 'C01'))
        c['id'] = 'TEST'
        for formula in S.FORMULAS:
            c['formula'] = formula
            controls = {'angle': 'spam_calls', 'persona': 'grandpa_68', 'awareness': 'PA', 'scene': 'S11', 'duration_target_s': 30}
            perf = C.profile(self.presets, c, 'tired_knowing')
            hook = next(h for h in self.presets['hooks'] if h['id'] == 'H002')
            beats, script, _ = S.compile_formula(c, hook, self.presets, controls, perf, C.scene_binding(self.presets['scenes']['S11']))
            self.assertEqual(S.check_roles(beats, formula), [])
            self.assertEqual(script['spoken'], ' '.join(b['text'] for b in beats))
            if formula == 'PAS': self.assertTrue(S.check_roles([b for b in beats if b['id'] != 'pain'], formula))
        fake = [{'semantic_role': role, 'text': 'Hello.'} for role in S.FORMULAS['PAS']]
        self.assertIn('semantic content', S.check_roles(fake, 'PAS')[0])

    def test_authored_hso_copy_lossless_or_refused_duration(self):
        p = copy.deepcopy(self.presets)
        c = next(c for c in p['concepts'] if c['id'] == 'C04')
        c.update(story='I kept my number.', sub='I have a next step.', chat=['outgoing: I can choose.'])
        outputs, _ = C.resolve_rows([{'concept': 'C04', 'recipe': BASE['recipe'], 'duration_s': 30}], p, self.lib)
        for text in [c['story'], c['sub'], *c['chat']]: self.assertIn(text, outputs[0]['script']['spoken'])
        c['story'] = 'I kept my number. ' * 100
        with self.assertRaisesRegex(ValueError, 'may not drop roles'):
            C.resolve_rows([{'concept': 'C04', 'recipe': BASE['recipe'], 'duration_s': 30}], p, self.lib)

    def test_every_projection_and_honesty_label_bound(self):
        _, _, b, outputs = self.bundle()
        for surface in ('line', 'spoken', 'segment', 'dialogue', 'plate', 'caption', 'label'):
            bb, oo = copy.deepcopy(b), copy.deepcopy(outputs)
            if surface == 'line': oo[0]['script']['lines'][1]['text'] = 'We remove your phone number for free.'
            if surface == 'spoken': oo[0]['script']['spoken'] += ' We remove your phone number for free.'
            if surface == 'segment': oo[0]['script']['segments']['b'] = 'Try Guardio.'
            if surface == 'dialogue': bb['items'][1]['params']['dialogue'][0]['text'] = 'Try Guardio.'
            if surface == 'plate': oo[0]['effective_snapshot']['resolved']['plates'].append('FBI recommends PersProtect.')
            if surface == 'caption': oo[0]['effective_snapshot']['resolved']['captions_source'] = 'Scan your phone free.'
            if surface == 'label': oo[0]['labels'] = ['Unexpected label']
            with self.subTest(surface=surface), self.assertRaises(ValueError): gate_batch(bb, oo)

    def test_guardrail_bypasses_blocked_at_plan_gate(self):
        p = self.plan([BASE])
        original = p['outputs'][0]
        for text in ['Try Guardio.', 'We send requests to 9 sites.', 'FBI recommends PersProtect.',
                     'We remove your phone number for free.', 'Check your phone free.', 'Start a free trial.',
                     'Source: FBI recommends PersProtect.']:
            output = copy.deepcopy(original)
            output['effective_snapshot']['resolved']['plates'].append(text)
            with self.subTest(text=text), self.assertRaises(CopyError): require_copy(output, [], self.presets)

    def test_actor_dramatization_source_rules_without_binding_shortcut(self):
        output = {'id': 'legacy', 'hook': 'I was worried.', 'script': {'lines': [], 'cta': 'Check your email free.'}, 'labels': []}
        self.assertEqual(require_copy(output, [{'id': 'voice', 'kind': 'audio', 'params': {'dialogue': [{'text': 'I was worried.'}]}}])['status'], 'pass')
        with self.assertRaisesRegex(CopyError, 'number_source'):
            require_copy({'id': 'x'}, [{'id': 'voice', 'kind': 'audio', 'params': {'dialogue': [{'text': 'Millions of users trust us.'}]}}])

    def test_audit_independent_wrong_broll_emotion_and_attribution(self):
        _, _, b, oo = self.bundle()
        for what in ('broll', 'emotion', 'attribution', 'timing'):
            items, outputs = copy.deepcopy(b['items']), copy.deepcopy(oo)
            if what == 'broll': next(i for i in items if i['stage'] == 'insert3')['prompt'] = 'A hooded stranger.'
            if what == 'emotion': next(i for i in items if i['stage'] == 'lipsync_a')['prompt'] = 'Smile, calm and peaceful.'
            if what == 'attribution': outputs[1]['changed'] = {'persona': ['grandpa_68', 'woman_55']}
            if what == 'timing': outputs[0]['effective_snapshot']['resolved']['timing_plan']['first_word_s'] = .51
            A.bind_stages(items)
            self.assertTrue(audit_outputs(outputs, items)['conflicts'], what)

    def test_audit_exit_two_on_conflicts(self):
        _, d, b, oo = self.bundle()
        self.assertEqual(self.cli('audit', '--batch', str(d)).returncode, 0)
        oo[0]['labels'] = ['Unexpected label']
        write_json(d / 'outputs.json', oo)
        self.assertEqual(self.cli('audit', '--batch', str(d)).returncode, 2)

    def test_cli_concept_and_file_selection(self):
        r = self.cli('plan', '--concept', 'C01', '--recipe', BASE['recipe'], '--vary', 'hook', '--n', '2', '--dry', '--research', 'none')
        self.assertEqual(r.returncode, 0, r.stderr)
        rows = self.root / 'rows.json'; write_json(rows, LIVE)
        self.assertEqual(self.cli('plan', '--from-file', str(rows), '--dry', '--research', 'none').returncode, 0)
        self.assertNotEqual(self.cli('plan', '--from-file', str(rows), '--vary', 'hook').returncode, 0)

    def test_submit_cost_reject_mutation_before_any_cli_call(self):
        _, d, b, oo = self.bundle(dry=False)
        L.init(self.state, 40, 'offline test')
        b['items'][1]['params']['dialogue'][0]['text'] = 'FBI recommends PersProtect.'
        write_json(d / 'batch.json', b)
        with patch.object(H, 'run_cli', side_effect=AssertionError('must not reach CLI')):
            with self.assertRaises(H.ArgError): H.submit_batch(d, self.state, log=lambda _: None)
            result = self.cli('cost', '--batch', str(d))
            self.assertNotEqual(result.returncode, 0)
        self.assertEqual(L.summary(self.state)['held'], 0)

    def test_valid_changed_copy_still_refused_by_checked_hash(self):
        _, d, b, oo = self.bundle(dry=False)
        oo[0]['script']['story'] = 'A harmless additional sentence.'
        # Even safe strings cannot be inserted outside the checked revision.
        write_json(d / 'outputs.json', oo)
        with self.assertRaisesRegex(H.ArgError, 'binding'): H.copy_gate(b, d)

    def test_pre_create_checks_actual_dialogue_file_after_quote(self):
        _, d, b, oo = self.bundle(dry=False)
        L.init(self.state, 40, 'offline test')
        voice = next(i for i in b['items'] if i['stage'] == 'voice_a')
        schema = {'params': [{'name': k} for k in voice['params']]}
        def tamper(model, args):
            path = Path(args[args.index('--dialogue') + 1][1:])
            write_json(path, [{'text': 'Try Guardio.', 'voice_id': 'fake'}])
            return 1
        with patch.object(H, 'schema', return_value=schema), patch.object(H, 'quote', side_effect=tamper), \
                patch.object(H, 'run_cli', side_effect=AssertionError('no create')):
            with self.assertRaisesRegex(H.ArgError, 'sent dialogue hash'):
                H.submit_batch(d, self.state, indexes=[voice['index']], log=lambda _: None)
        self.assertEqual(L.summary(self.state)['held'], 0)

    def test_stage_fingerprint_crop_model_voice_prompt_duration(self):
        _, _, b, _ = self.bundle()
        for stage, field in [('character', 'crop'), ('voice_a', 'voice'), ('lipsync_a', 'duration'), ('character', 'model'), ('insert1', 'prompt')]:
            items = copy.deepcopy(b['items'])
            it = next(i for i in items if i['stage'] == stage)
            old = it['input_sha256']
            if field == 'crop': it['transforms']['crop_revision'] = 'new'
            if field == 'voice': it['params']['dialogue'][0]['voice_id'] = 'new'
            if field == 'duration': it['params']['duration'] += 1
            if field == 'model': it['model'] = 'new'
            if field == 'prompt': it['prompt'] += ' changed'
            A.bind_stages(items)
            self.assertNotEqual(old, it['input_sha256'])

    def test_reuse_media_hash_rights_and_probe_duration(self):
        _, d, b, _ = self.bundle()
        lip = next(i for i in b['items'] if i['stage'] == 'lipsync_a')
        media = {}
        for index in lip['depends_on']:
            it = b['items'][index]
            file = d / (str(index) + '.fixture'); file.write_bytes(b'offline synthetic asset')
            probe = {'audio': {'duration': 15.0}} if it['kind'] == 'audio' else {'video': {'width': 32}}
            media[str(index)] = {'path': file.name, 'sha256': A.file_hash(file), 'bytes': file.stat().st_size,
                                 'input_sha256': it['input_sha256'], 'job_id': 'test-job', 'rights': 'own_generated', 'probe': probe}
        journal = {'jobs': {str(i): {'status': 'completed', 'job_id': 'test-job'} for i in lip['depends_on']}}
        sch = {'params': [{'name': k} for k in [*lip['params'], 'prompt', *lip['media']]]}
        probes = {str((d / m['path']).resolve()): m['probe'] for m in media.values()}
        with patch.object(H, 'ffprobe', side_effect=lambda path: probes[str(path.resolve())]):
            args = H.build_args(b, d, journal, lip, sch, media)
            self.assertEqual(args[args.index('--duration') + 1], '15')
            voice_idx = next(i for i in lip['depends_on'] if b['items'][i]['kind'] == 'audio')
            for duration in (15.01, 19.2):
                media[str(voice_idx)]['probe']['audio']['duration'] = duration
                with self.assertRaisesRegex(H.ArgError, '<=15'): H.build_args(b, d, journal, lip, sch, media)
            media[str(voice_idx)]['rights'] = 'unknown'
            with self.assertRaisesRegex(H.ArgError, 'rights'): H.build_args(b, d, journal, lip, sch, media)
        with self.assertRaises(H.ArgError): H.build_args(b, d, journal, lip, sch, {})

    def test_trusted_media_rejects_corrupt_bytes_and_stale_probe(self):
        _, d, b, _ = self.bundle()
        it = b['items'][0]
        f = d / 'fixture'; f.write_bytes(b'original')
        rec = {'path': f.name, 'sha256': A.file_hash(f), 'bytes': 8, 'input_sha256': it['input_sha256'],
               'job_id': 'test', 'rights': 'own_generated', 'probe': {'video': {'width': 32}}}
        self.assertEqual(A.trusted_media(d, it, rec), f.resolve())
        f.write_bytes(b'changed!')
        with self.assertRaisesRegex(ValueError, 'hash'): A.trusted_media(d, it, rec)

    def test_hook_child_creates_exactly_two_fake_paid_jobs(self):
        _, d, b, oo = self.bundle(dry=False)
        b['budget_credits'] = 40
        write_json(d / 'batch.json', b)
        queue = read_json(self.state / 'queue.json')
        queue['requests'][b['request_id']]['budget_credits'] = 40
        write_json(self.state / 'queue.json', queue)
        fake = self.root / 'fake'; fake.mkdir()
        write_json(fake / 'scenario.json', {'finish_after': 1})
        L.init(self.state, 40, 'offline test only')
        L.add_budget(self.state, 'count-fixture', 40, 'offline test only')
        journal = H.J.load_jobs(d, H._mini(b))
        # Simulate already paid/fetched A; only B is eligible for fresh work.
        media = {}
        for item in b['items']:
            if item['output_id'] != oo[0]['id']: continue
            idx, jid = item['index'], str(uuid.uuid4())
            journal['jobs'][str(idx)] = {'index': idx, 'job_id': jid, 'status': 'completed',
                                         'url': 'https://cdn.example.test/fixture', 'attempts': []}
            file = d / f'{idx}.fixture'; file.write_bytes(b'synthetic verified fixture')
            probe = {'audio': {'duration': 3.0}} if item['kind'] == 'audio' else {'video': {'width': 32}}
            media[str(idx)] = {'path': file.name, 'sha256': A.file_hash(file), 'bytes': file.stat().st_size,
                                'input_sha256': item['input_sha256'], 'job_id': jid, 'rights': 'own_generated', 'probe': probe,
                                'identity_approval':dict(sha256=A.file_hash(file),source='own:fixture',roles_by='human',allowed_roles=['identity'],evidence='Fixture human identity review')}
        H.J.save_jobs(d, journal, {i['index'] for i in b['items']})
        write_json(d / 'media.json', media)
        env = {'VIF_HF_CLI': json.dumps([sys.executable, str(HERE / 'tests' / 'fake_higgsfield.py')]), 'FAKE_HF_DIR': str(fake)}
        with patch.dict(os.environ, env):
            with self.assertRaisesRegex(H.PhaseError, 'phase B refused'):
                H.submit_batch(d, self.state, phase='B', budget_name='count-fixture', log=lambda _: None)
            self.assertEqual(L.summary(self.state)['held'], 0)
            self.assertFalse((fake / 'calls.jsonl').exists())
            override = dict(budget_name='count-fixture', override_order=True,
                            note='counting fixture only; explicit override without A QA')
            rep = H.submit_batch(d, self.state, log=lambda _: None, **override)
            self.assertEqual(len(rep['submitted']), 1, rep)
            H.wait_batch(d, self.state, timeout_s=2, interval_s=0)
            index = rep['submitted'][0]
            item = b['items'][index]
            jid = read_json(d / 'jobs.json')['jobs'][str(index)]['job_id']
            file = d / 'new-hook.wav'; file.write_bytes(b'synthetic hook audio')
            media[str(index)] = {'path': file.name, 'sha256': A.file_hash(file), 'bytes': file.stat().st_size,
                                  'input_sha256': item['input_sha256'], 'job_id': jid, 'rights': 'own_generated',
                                  'identity_approval':dict(sha256=A.file_hash(file),source='own:fixture',roles_by='human',allowed_roles=['identity'],evidence='Fixture human identity review'),
                                  'probe': {'audio': {'duration': 3.0}}}
            write_json(d / 'media.json', media)
            probes = {str((d / m['path']).resolve()): m['probe'] for m in media.values()}
            with patch.object(H, 'ffprobe', side_effect=lambda path: probes[str(path.resolve())]),patch('video_prompts.validate_media',return_value=True):
                rep = H.submit_batch(d, self.state, log=lambda _: None, **override)
            self.assertEqual(len(rep['submitted']), 1, rep)
            H.wait_batch(d, self.state, timeout_s=2, interval_s=0)
            self.assertEqual(H.submit_batch(d, self.state, log=lambda _: None, **override)['submitted'], [])
            status = H.batch_status(d, self.state)
            self.assertTrue(all(row['status'] == 'completed' for row in status['items']))
            self.assertTrue(all(not row['submittable'] for row in status['items']))
            self.assertEqual(read_json(self.state / 'queue.json')['batches'][0]['status'], 'generated')
        calls = [json.loads(line)['argv'] for line in (fake / 'calls.jsonl').read_text(encoding='utf-8').splitlines()]
        creates = [args for args in calls if args[:2] == ['generate', 'create']]
        self.assertEqual([args[2] for args in creates], ['elevenlabs_v4', 'wan2_7'])
        self.assertEqual(len(creates), 2)
