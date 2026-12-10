"""BRIEF-34 task semantics, cumulative timings, source gates and A15 goldens."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import anim
import anim_art as A
import anim_compile as C
import anim_layout as L
import anim_render as R
import concepts
import prompt_builder as pb
from lint import lint_item


class Brief34Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.presets = pb.load_presets()

    def spec(self, concept='C16', tid='A17', ratio='9:16', layout=None,
             timing='slow20', duration=20, motion='breathe', disclosure='omit'):
        from production import configure
        snap, src, c = anim.resolve(concept, presets=configure(self.presets, disclosure=disclosure))
        return C.compile_spec(snap, src, tid, ratio, concept=c, layout_variant=layout,
                              timing_profile=timing, duration_s=duration, motion=C.camera(motion))

    def test_registration_and_legacy_rotations(self):
        self.assertIn('A17', C.TEMPLATES)
        self.assertNotIn('A17', C.AUTO_TEMPLATES)
        self.assertEqual(C.template('A17')['layout_variants'], ['board'])
        with patch.object(R, 'preflight', lambda specs: None):
            for seed in range(len(C.AUTO_TEMPLATES)):
                specs = anim.plan('C02', tid='auto', size=3, mode='test', seed=seed, vary='template')
                self.assertTrue(all(s['template']['id'] in C.AUTO_TEMPLATES for s in specs))

    def test_c16_exact_bank_tags_and_draft_only(self):
        c = next(c for c in self.presets['concepts'] if c['id']=='C16')
        hook = next(h for h in self.presets['hooks'] if h['id']=='H082')
        self.assertEqual(c['status'], 'draft')
        self.assertEqual(c['hook_ids'], ['H082'])
        self.assertEqual(hook['text'], 'Blocking hides one caller. Not your number.')
        self.assertEqual(c['angle'], hook['angle'])
        self.assertEqual(c['awareness'], 'SA')
        self.assertIn(c['awareness'], hook['awareness'])
        self.assertEqual(c['personas'], hook['personas'])
        self.assertEqual(c['cta'], 'Check your email free')
        self.assertEqual(c['copy_labels'], [])
        self.assertEqual(c['disclosure_copy_labels'], ['Illustrative example'])
        self.assertEqual(concepts.validate_concepts(self.presets), [])

    def test_all_copy_passes_three_existing_gates(self):
        s = self.spec()
        C.validate_spec(s, self.presets)
        self.assertTrue(C.lint_copy(s['copy'], s['copy_sources'], self.presets))
        hook = next(h for h in self.presets['hooks'] if h['id']=='H082')
        for ref, value in s['copy'].items():
            item = {ref if ref in ('hook','cta','story') else 'sub': value,
                    'labels': ['Illustrative example']}
            self.assertEqual(lint_item(item, hook if ref=='hook' else {}, self.presets['guardrails']), [])
            pb.check_guardrails(item, '', self.presets['guardrails'],
                                self.presets['angles']['spam_calls']['proof_points'], False)

    def test_task_roles_and_cta_are_separate(self):
        expected = {'left_item':'Blocking hides one caller.',
                    'mechanism':'People-search sites may list personal details.',
                    'right_item_0':'We file removal requests for you.',
                    'right_item_1':'We re-check every 30 days.'}
        for ratio in ('9:16','4:5'):
            s = self.spec(ratio=ratio)
            byid = {l['id']:l for l in s['layers']}
            for ref, value in expected.items():
                self.assertEqual(s['copy'][byid[ref]['copy_ref']], value)
            self.assertEqual(s['copy']['ui_blocking'], 'Blocking')
            self.assertEqual(s['copy']['ui_requests'], 'Removal requests')
            self.assertEqual(byid['left_item']['bbox'][0], byid['area_left']['bbox'][0])
            self.assertEqual(byid['right_item_0']['bbox'][0], byid['area_right']['bbox'][0])
            self.assertGreater(byid['cta_rule']['bbox'][1],
                               byid['right_item_1']['bbox'][1]+byid['right_item_1']['bbox'][3])
            self.assertGreater(byid['cta']['bbox'][1], byid['cta_rule']['bbox'][1])
            self.assertEqual(byid['cta']['bbox'][0], byid['left_item']['bbox'][0])
            self.assertEqual(byid['cta']['bbox'][2], 860)
            self.assertFalse(any('free' in s['copy'][r].lower() for r in expected))

    def test_reveals_are_ordered_scaled_and_retained(self):
        order = ['left_item','mechanism','right_item_0','right_item_1','cta']
        for duration in (15,20):
            for profile in C.profiles()['timing_profile']:
                if profile=='slow20' and duration!=20:
                    continue
                s = self.spec(timing=profile, duration=duration)
                C.validate_spec(s, self.presets)
                ls = {l['id']:l for l in s['layers']}
                self.assertEqual([ls[i]['motion']['at_s'] for i in order],
                                 [t*duration/20 for t in (1.5,4.5,7.5,10.5,13.5)])
                for iid in order:
                    frames = s['layer_keyframes'][iid]
                    self.assertEqual(frames[0]['opacity'], 0)
                    self.assertEqual(frames[-1]['opacity'], 1)
                    self.assertEqual(sorted(f['opacity'] for f in frames), [f['opacity'] for f in frames])
                for iid in ('hook','wordmark','kicker','area_left','area_right'):
                    self.assertEqual(ls[iid]['motion'], {'preset':'none'})
                self.assertTrue(all(e['settled_hold_s']>=4 for e in s['visible_role_manifest']['entries']))
        pop = self.spec(motion='pop')
        self.assertEqual(next(l for l in pop['layers'] if l['id']=='cta')['motion'],
                         {'preset':'text_pop','at_s':13.5})

    def test_no_rank_strings_or_completed_glyphs(self):
        s = self.spec()
        visible = ' '.join(s['copy'][l['copy_ref']] for l in s['layers'] if l['copy_ref'])
        self.assertNotRegex(visible.lower(), r'\b(?:f|s|rank|tier|score|failed|deleted|found|removed)\b|[✓✔]')
        self.assertFalse(any(l.get('icon') for l in s['layers']))
        self.assertEqual([l['id'] for l in s['layers'] if l.get('board_card')],
                         ['left_item','right_item_0','right_item_1'])

    def test_missing_roles_and_labels_refuse(self):
        s = self.spec()
        tmpl = C.template('A17')
        for ref in ('left_item','mechanism','right_item_0','right_item_1'):
            cp = dict(s['copy']); cp.pop(ref)
            with self.assertRaisesRegex(C.Refusal, 'missing_role'):
                L.layers(tmpl,'9:16',cp,'PAS',None,'board','slow20',20,C.camera())
        with self.assertRaisesRegex(C.Refusal, 'missing_role'):
            self.spec(concept='C02')

    def test_semantics_ratio_art_and_capacity_refuse(self):
        s = self.spec(); tmpl = C.template('A17'); cp = dict(s['copy'])
        cp['left_item'] = 'Blocking is useless.'
        with self.assertRaisesRegex(C.Refusal, 'panel_semantics'):
            L.layers(tmpl,'9:16',cp,'PAS',None,'board','slow20',20,C.camera())
        cp = dict(s['copy']); cp['label_0']='Illustrative example'; cp['label_1']='Dramatization'
        with self.assertRaisesRegex(C.Refusal, 'capacity'):
            L.layers(tmpl,'9:16',cp,'PAS',None,'board','slow20',20,C.camera())
        with self.assertRaisesRegex(C.Refusal, 'incompatible_ratio'):
            self.spec(ratio='1:1')
        with self.assertRaisesRegex(C.Refusal, 'incompatible_art'):
            L.layers(tmpl,'9:16',s['copy'],'PAS',{'art_id':'foreign'},'board','slow20',20,C.camera())

    def test_authored_source_and_reveal_tamper_refuse(self):
        s = self.spec(); s['copy']['right_item_0']='Removal is free.'
        with self.assertRaisesRegex(C.Refusal, 'unknown_string_slot_or_copy_tamper'):
            C.validate_spec(s, self.presets)
        s = self.spec(); s['layers'][8]['motion']['at_s']=.5
        s['layer_keyframes']=C.layer_keyframes(s['layers'],20)
        s.update(L.metadata(s))
        with self.assertRaisesRegex(C.Refusal, 'layer_tamper'):
            C.validate_spec(s, self.presets)

    def test_a15_fields_visible_masks_unchanged_all_layouts(self):
        cells = [('flat','9:16'),('flat','4:5'),('flat_record_first','9:16'),
                 ('flat_record_first','4:5'),('paper','9:16'),('laptop','4:5')]
        for layout,ratio in cells:
            base = self.spec('C13','A15',ratio,layout,'overview',20)
            masks = [l for l in base['layers'] if l.get('mask_bar')]
            for profile in ('slow20','hook_intro','paced15'):
                s = self.spec('C13','A15',ratio,layout,profile,20)
                C.validate_spec(s,self.presets)
                self.assertEqual(masks,[l for l in s['layers'] if l.get('mask_bar')])
                fields = [l for l in s['layers'] if l.get('field_highlight')]
                self.assertEqual([s['copy'][l['copy_ref']] for l in fields],['Name','Phone','Address'])
                data = C.profiles()['timing_profile'][profile]
                for l in fields:
                    self.assertEqual(l['motion']['preset'],'sequential_highlight')
                    self.assertEqual(l['motion']['at_s'],[data['highlight_first_s']+i*data['step_s'] for i in range(3)])
                    self.assertEqual(l['reveal_at_s'],0)
                    self.assertFalse(l['highlight_retain'])
                    self.assertTrue(all(f['opacity']==1 for f in s['layer_keyframes'][l['id']]))

    def test_a15_overview_layers_match_prechange_goldens(self):
        # Captured before BRIEF-34 edits, against the staged BRIEF-31 implementation.
        goldens = {
            ('flat','9:16'):'47f7d8905d3fb4e9eac510276536a9c43e5a153f83ced6f30e0be0da156d4fef',
            ('flat','4:5'):'1b6887e0893b170fe41b7a60ee25fd9859747d2dcf362366b401089e1d9f082f',
            ('flat_record_first','9:16'):'9946010abb5cbf496675451431970fc413bc91ed3a296f7b326118a62d92edc8',
            ('flat_record_first','4:5'):'aae7ac2a3649c8856c678f65c791b1535bce7373fe4263244e451bce10661046',
            ('paper','9:16'):'532d3085d38285e88eca9595c7f8304f1f23b2285beb1979a8e25a2f0950b22e',
            ('laptop','4:5'):'f51a150cfb7c36864f8c131121ab32b35152a2a78a991f7043cb18623a75ace3'}
        for (layout,ratio), digest in goldens.items():
            s = self.spec('C13','A15',ratio,layout,'overview',15,disclosure='allow')
            self.assertEqual(C.digest(s['layers']),digest,(layout,ratio))
            self.assertFalse(any(l.get('field_highlight') for l in s['layers']))

    def test_a15_field_timing_cannot_be_reordered_in_spec(self):
        s = self.spec('C13','A15',layout='flat_record_first')
        l = next(l for l in s['layers'] if l['id']=='field_0')
        l['motion']['order']=['field_2','field_1','field_0']
        s['layer_keyframes']=C.layer_keyframes(s['layers'],20)
        s.update(L.metadata(s))
        with self.assertRaisesRegex(C.Refusal, 'layer_tamper'):
            C.validate_spec(s,self.presets)


if __name__=='__main__':
    unittest.main()
