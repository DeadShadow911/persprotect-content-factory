import unittest, sys, tempfile, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pack as P
import concepts as C
from prompt_builder import load_presets

IDS = ['exposure_woman_75', 'exposure_man_75', 'exposure_woman_40_50', 'exposure_man_40_50']
HOOK = 'Your information may have been exposed without you even knowing.'
CTA = 'Take the free check with PersProtect.'

class ApprovedSample(unittest.TestCase):
    def test_registered_sample_keeps_exact_modal_copy_and_cast(self):
        presets = load_presets()
        self.assertIn('C23', [c['id'] for c in presets['concepts']])
        with tempfile.TemporaryDirectory() as t:
            res = P.plan_pack(presets, 'C23', {}, '9:16', 1, model='chatgpt', out=Path(t)/'out', state=Path(t)/'state', write=False)
        item = res['batch']['items'][0]
        self.assertEqual(item['copy']['hook'], HOOK)
        self.assertEqual(item['copy']['cta'], CTA)
        self.assertFalse(item['copy'].get('sub'))
        self.assertEqual(item['copy']['labels'], [])
        self.assertEqual(item['effective_snapshot']['persona'], IDS[0])
        self.assertEqual(item['effective_snapshot']['scene'], 'S19')
        self.assertIn('smartphone', item['prompt'])
        self.assertEqual(C.conflict_flags(presets, item), [])

from factory.tests.test_studio import StudioBase

class ExactSelection(StudioBase):
    def setUp(self):
        super().setUp()
        # Music evidence is an external prerequisite; this is declared unit-test metadata, not a live track or media.
        from unittest.mock import patch
        import studio as S
        self.music = patch.object(S, 'track', return_value=dict(track_id='test_beautiful_dream', title='Beautiful Dream',
                          sha256='3ccd950625b4278992809e597575cb1fd3ec27629199c4825d9a0e61959e3e0d',
                          status='approved', paid_ads_allowed=True, file='unit-test-not-a-live-source.mp3'))
        self.music.start()
        self.addCleanup(self.music.stop)
    def custom_order(self, values=True):
        oid = self.js('new', '--media', 'animated', '--basis', 'concept:C23')['order']
        pairs = ['image_source=chatgpt', 'format=character_text', 'ratio=9:16', 'hook=H172',
                 'persona=' + IDS[0], 'scene=S19', 'emotion=mild_concern', 'brand=on',
                 'zoom_profile=breathe', 'duration=15', 'music=source_sha256:3ccd950625b4278992809e597575cb1fd3ec27629199c4825d9a0e61959e3e0d', 'pack_axis=persona', 'pack_size=4']
        self.js('set', '--order', oid, *[v for p in pairs for v in ['--set', p]])
        if values:
            self.js('set', '--order', oid, '--set', 'pack_values=' + ','.join(IDS))
        return oid

    def test_card_and_sample_follow_explicit_casting_list(self):
        oid = self.custom_order()
        card = self.js('card', '--order', oid)
        self.assertTrue(card['ok'], card['checks'])
        self.assertEqual([v['persona'] for v in card['casting']], IDS)
        self.assertEqual([v['value'] for v in card['pack']['variations']], IDS[1:])
        self.assertTrue(all('smartphone' in v['prompt'] for v in card['casting']))
        self.assertEqual(card['frozen']['text'], [['hook', HOOK], ['cta', CTA]])
        self.js('approve', '--order', oid, '--card', '--evidence', 'Max: утверждаю')
        self.js('go', '--order', oid, '--sample')
        batch = json.loads(next(self.out.glob('*/batch.json')).read_text(encoding='utf-8'))
        self.assertEqual(batch['items'][0]['prompt'], card['casting'][0]['prompt'])
        self.cli('go', '--order', oid, '--pack', ok=False)

    def test_frozen_controls_cannot_be_changed(self):
        oid = self.custom_order()
        for pair in ['brand=off', 'emotion=worried', 'scene=S04', 'persona=man_48', 'ratio=1:1',
                     'image_source=higgsfield', 'duration=20', 'zoom_profile=push', 'pack_axis=style', 'pack_size=3']:
            with self.subTest(pair=pair):
                self.cli('set', '--order', oid, '--set', pair, ok=False)
        self.assertTrue(self.js('card', '--order', oid)['ok'])

class PlannerSelection(unittest.TestCase):
    def test_custom_pack_cannot_invent_delta_defaults(self):
        presets = load_presets()
        with tempfile.TemporaryDirectory() as t:
            for axis in ['persona', 'style', 'brand']:
                with self.subTest(axis=axis), self.assertRaises(SystemExit):
                    P.plan_pack(presets, 'C23', {}, '9:16', 4, vary=axis, model='chatgpt',
                                out=Path(t)/'out', state=Path(t)/'state', write=False)

class MusicBinding(StudioBase):
    def test_music_source_is_exact_and_unregistered_card_is_blocked(self):
        import studio as S
        oid = self.js('new', '--media', 'animated', '--basis', 'concept:C23')['order']
        opts = self.js('options', '--order', oid, '--key', 'music')['options']
        token = 'source_sha256:3ccd950625b4278992809e597575cb1fd3ec27629199c4825d9a0e61959e3e0d'
        self.assertEqual([o['value'] for o in opts], [token])
        self.cli('set', '--order', oid, '--set', 'music=none', ok=False)

class SceneAudit(unittest.TestCase):
    def test_registered_scene_has_honest_nonphoto_library_rendering(self):
        from prompt_builder import build_concept_prompt
        presets = load_presets()
        snap = dict(angle='identity_theft', format='character_text', persona='grandpa_68', emotion='determined',
                    scene='S19', style='flat_illustration', ratio='1:1', hook='Illustrative staging',
                    copy=dict(hook='Illustrative staging', labels=[]))
        probe = dict(snap, prompt=build_concept_prompt(presets, snap), effective_snapshot=snap)
        self.assertEqual(C.conflict_flags(presets, probe), [])

class ExactDimensions(ExactSelection):
    def test_custom_zoom_refuses_near_ratio_instead_of_silent_resize(self):
        import studio as S
        oid = self.custom_order()
        ctx = S.Ctx(self.order(oid), self.out, self.state, self.orders)
        ctx.order['approvals']['card'] = dict(evidence='unit-test approval')
        img = dict(width=941, height=1672, path='unit-test-only.png', sha256='test',
                   text=dict(ocr='pass', expected=[], max_zoom='+5%', cropped_at_max_zoom=[]))
        with self.assertRaises(S.Refusal):
            S.zoom_spec(ctx, 'base', img, 'unit-test approval')
        img.update(width=1080, height=1920)
        spec, _ = S.zoom_spec(ctx, 'base', img, 'unit-test approval')
        self.assertEqual((spec['zoom']['width'], spec['zoom']['height']), (1080, 1920))

class ContractSchema(unittest.TestCase):
    def test_malformed_authored_contracts_fail_library_validation(self):
        import copy
        presets = load_presets()
        for key, value in [('casting_presets', [IDS[0], IDS[0]]), ('text_slots', ['hook', 'unknown']),
                           ('fixed_controls', {'not_an_axis': 'blue'}), ('studio_fixed', {'pack_axis': 'style'})]:
            with self.subTest(key=key):
                p = copy.deepcopy(presets)
                next(c for c in p['concepts'] if c['id'] == 'C23')[key] = value
                self.assertTrue(C.validate_concepts(p))

class SelectionGuards(ExactSelection):
    def test_missing_duplicate_mismatched_list_blocks_card_and_approval(self):
        oid = self.custom_order(values=False)
        self.cli('card', '--order', oid, ok=False)
        self.cli('approve', '--order', oid, '--card', '--evidence', 'unit test', ok=False)
        for values in [IDS[:-1], [IDS[0]] * 4, list(reversed(IDS)), [IDS[0], 'man_48', *IDS[2:]]]:
            self.cli('set', '--order', oid, '--set', 'pack_values=' + ','.join(values), ok=False)
        self.assertFalse(list(self.out.glob('*/batch.json')))

    def test_same_plan_routes_exact_remaining_casts_to_pack(self):
        import studio as S
        oid = self.custom_order()
        ctx = S.Ctx(self.order(oid), self.out, self.state, self.orders)
        sample = S.static_plan(ctx, 1, write=True)['batch']
        sample_item = sample['items'][0]
        ctx.order['runs']['sample'] = dict(batch=sample['batch_id'], item=sample_item['id'])
        # This is planning only: no image is generated or fabricated for this custom pack.
        result = S.static_plan(ctx, 4, vary='persona', write=False)
        batch = result['batch']
        self.assertEqual(batch['pack']['base_ref'], sample_item['id'])
        self.assertEqual([i['persona'] for i in batch['items']], IDS[1:])
        for item in batch['items']:
            self.assertEqual(set(item['changed']), {'persona'})
            self.assertEqual(item['copy'], sample_item['copy'])
            a, b = C.prompt_sections(sample_item['prompt']), C.prompt_sections(item['prompt'])
            self.assertEqual({k for k in a if a[k] != b[k]}, {'HERO'})
            self.assertEqual(C.conflict_flags(ctx.presets, item), [])

class ExplicitReadiness(StudioBase):
    def test_axis_and_size_do_not_report_done_without_selected_values(self):
        import studio as S
        from factory.tests.test_studio_custom_pack import ExactSelection
        helper = ExactSelection('test_card_and_sample_follow_explicit_casting_list')
        helper.setUp()
        self.addCleanup(helper.doCleanups)
        oid = helper.custom_order(values=False)
        r = helper.js('next', '--order', oid)
        self.assertFalse(r['done'])
        self.assertEqual(r['questions'][0]['key'], 'pack_values')
        self.assertIsNone(r['questions'][0]['recommended'])

class ApprovedBrandText(unittest.TestCase):
    def test_supplied_persprotect_cta_does_not_conflict_with_negative_prompt(self):
        presets = load_presets()
        with tempfile.TemporaryDirectory() as t:
            item = P.plan_pack(presets, 'C23', {}, '9:16', 1, model='chatgpt', out=Path(t)/'out', state=Path(t)/'state', write=False)['base_item']
        negatives = C.prompt_sections(item['prompt'])['NEGATIVES'].lower()
        self.assertNotIn('no brand names.', negatives)
        self.assertIn('no unrequested brand names', negatives)
        self.assertIn('persprotect', negatives)

class MusicEvidenceGate(StudioBase):
    def test_no_registry_source_blocks_actual_card_approval(self):
        helper = ExactSelection('test_card_and_sample_follow_explicit_casting_list')
        helper.setUp()
        self.addCleanup(helper.doCleanups)
        oid = helper.custom_order()
        helper.music.stop()
        code, output, _ = helper.cli('card', '--order', oid, '--json', ok=False)
        card = json.loads(output)
        self.assertFalse(card['ok'])
        self.assertTrue(any('Beautiful Dream' in c and c.startswith('✗') for c in card['checks']))
        helper.cli('approve', '--order', oid, '--card', '--evidence', 'test', ok=False)

class HonestApprovalStatus(ExactSelection):
    def test_card_distinguishes_approved_copy_from_untested_hypothesis(self):
        oid = self.custom_order()
        card = self.js('card', '--order', oid)
        self.assertEqual(card['concept_status'], 'draft')
        self.assertTrue(card.get('copy_approval'))
        self.assertFalse(any('не одобрен Max' in g for g in card['gates']))
        self.assertFalse(self.order(oid)['approvals'].get('card'))

class NoRatioSubstitution(unittest.TestCase):
    def test_direct_planner_refuses_nonmatching_requested_ratio(self):
        presets = load_presets()
        with tempfile.TemporaryDirectory() as t, self.assertRaises(SystemExit):
            P.plan_pack(presets, 'C23', {}, '1:1', 1, model='chatgpt', out=Path(t)/'out', state=Path(t)/'state', write=False)
