"""BRIEF-13: rendered cast/medium/pose regressions, independent of ids."""
import contextlib
import copy
import io
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'factory'))
from factory import factory as f
import concepts as co
import prompt_builder as pb
from factory.tests.audit_cache import cached_audit


class Brief13Tests(unittest.TestCase):
    def setUp(self):
        self.p = pb.load_presets()

    def item(self, cid='C10', change=None, presets=None):
        p = presets or self.p
        card = next(c for c in p['concepts'] if c['id'] == cid)
        with contextlib.redirect_stderr(io.StringIO()):
            axis = 'ratio' if 'hook' in (change or {}) else 'hook'
            slots = co.concept_slots(p, card, 1, axis, ['1:1', '9:16', '4:5'], change or {})
        return f.plan_items(p, slots, 1, 'AIF', False, None, card['awareness'])[0]

    def test_cast_branch_uses_only_its_authored_visual(self):
        for sid in ('S03', 'S05', 'S06', 'S08'):
            with self.subTest(scene=sid):
                p = copy.deepcopy(self.p)
                scene = p['scenes'][sid]
                scene['visual_person_illustrated'] = 'The seated hero rests both hands at the edge.'
                scene['visual_object_illustrated'] = 'Keep the flat objects aligned with generous space.'
                snap = dict(self.item()['effective_snapshot'], scene=sid)
                prompt = pb.build_concept_prompt(p, snap)
                self.assertIn(scene['visual_object_illustrated'], prompt)
                self.assertNotIn(scene['visual_person_illustrated'], prompt)
                snap.update(persona='grandpa_68', emotion='determined')
                prompt = pb.build_concept_prompt(p, snap)
                self.assertIn(scene['visual_person_illustrated'], prompt)
                self.assertNotIn(scene['visual_object_illustrated'], prompt)

    def test_object_rule_reads_all_sections_except_negatives(self):
        item = self.item()
        self.assertNotIn('person_text_in_object_prompt', co.semantic_flags(self.p, item))
        for word in ('hero', 'person', 'hands', 'sits', 'seated', 'face', 'faces'):
            for section in ('HERO', 'ENVIRONMENT', 'LIGHTING AND RENDER', 'COMPOSITION', 'TEXT OVERLAY', 'TYPOGRAPHY'):
                with self.subTest(word=word, section=section):
                    mutated = dict(item, prompt=item['prompt'].replace(section + ': ', section + ': ' + word.upper() + '. ', 1))
                    self.assertIn('person_text_in_object_prompt', co.semantic_flags(self.p, mutated))
        mutated = dict(item, prompt=item['prompt'] + ' person seated with hands beside a face.')
        self.assertNotIn('person_text_in_object_prompt', co.semantic_flags(self.p, mutated))

    def test_illustrated_staging_and_panels_have_no_photo_terms(self):
        for cid in ('C02', 'C10', 'C12', 'C09'):
            for style in ('flat_illustration', 'screenshot_ui'):
                item = self.item(cid, {'style': style})
                sections = co.prompt_sections(item['prompt'])
                staging = ' '.join(sections[k] for k in ('HERO', 'ENVIRONMENT', 'COMPOSITION'))
                self.assertFalse(co.matches(co.PHOTO_TERMS_RE, staging), staging)
                self.assertFalse(co.matches(r'camera|desk lamp|material sheen|black glass|brass', staging), staging)
                self.assertIn('solid colour', staging)
                self.assertEqual(co.conflict_flags(self.p, item), [])
        item = self.item('C10', {'style': 'dark_dramatic'})
        self.assertIn('50mm lens feel', item['prompt'])
        self.assertIn('black glass phone', item['prompt'])

    def test_photo_rule_reads_medium_and_rendered_sections_without_id_whitelist(self):
        p = copy.deepcopy(self.p)
        p['styles']['custom_medium'] = dict(p['styles']['flat_illustration'], id='custom_medium')
        item = self.item()
        snap = dict(item['effective_snapshot'], style='custom_medium')
        item = dict(item, style='custom_medium', effective_snapshot=snap, prompt=pb.build_concept_prompt(p, snap))
        for term in ('35mm', '50 mm', 'lens', 'bokeh', 'depth of field', 'lamp light', 'soft shadow', 'matte paper', 'grain', 'photo', 'photograph'):
            for section in ('HERO', 'ENVIRONMENT', 'COMPOSITION'):
                with self.subTest(term=term, section=section):
                    mutated = dict(item, prompt=item['prompt'].replace(section + ': ', section + ': ' + term.upper() + '. ', 1))
                    self.assertIn('photo_terms_in_nonphoto_style', co.semantic_flags(p, mutated))
        mutated = dict(item, prompt=item['prompt'].replace('LIGHTING AND RENDER: ', 'LIGHTING AND RENDER: no photo. '))
        self.assertNotIn('photo_terms_in_nonphoto_style', co.semantic_flags(p, mutated))
        p['styles']['custom_medium']['medium'] = 'photo'
        mutated = dict(item, prompt=item['prompt'].replace('COMPOSITION: ', 'COMPOSITION: 50mm lens. '))
        self.assertNotIn('photo_terms_in_nonphoto_style', co.semantic_flags(p, mutated))

    def test_s11_one_pose_without_readable_screen_for_both_personas(self):
        self.assertIsNone(self.p['scenes']['S11']['screen_text'])
        for persona in ('woman_55', 'grandpa_68'):
            item = self.item('C01', {'persona': persona})
            self.assertIn('phone at the ear', item['prompt'])
            self.assertIn('SCREEN: no readable text on any screen', item['prompt'])
            self.assertNotIn('remain visible', item['prompt'])
            self.assertNotIn("generic words 'Unknown caller'", item['prompt'])
            self.assertEqual(co.conflict_flags(self.p, item), [])

    def test_hidden_screen_pose_conflicts_with_allowlist_or_visibility(self):
        for cid, sid in (('C01', 'S11'), ('C01', 'S01'), ('C03', 'S08')):
            for cause in ('allowlist', 'visible'):
                with self.subTest(scene=sid, cause=cause):
                    from production import configure
                    p = configure(copy.deepcopy(self.p), prompt_rev=1)
                    if cause == 'allowlist':
                        p['scenes'][sid]['screen_text'] = 'Unknown caller'
                    else:
                        for field in ('visual_person', 'visual_object', 'visual_person_illustrated', 'visual_object_illustrated'):
                            p['scenes'][sid][field] += ' Angle the screen toward the camera so the words remain visible.'
                    changes = {'scene': sid}
                    if sid == 'S08': changes.update(hook='H109', format='character_text')
                    item = self.item(cid, changes, p)
                    self.assertIn('screen_visible_vs_pose', co.semantic_flags(p, item))
        item = self.item('C01')
        hidden = dict(item, prompt=item['prompt'].replace('COMPOSITION: ', 'COMPOSITION: The screen is not visible. '))
        self.assertNotIn('screen_visible_vs_pose', co.semantic_flags(self.p, hidden))

    def test_style_change_explains_staging_differences(self):
        a = self.item('C10', {'style': 'dark_dramatic'})
        b = self.item('C10', {'style': 'flat_illustration'})
        self.assertEqual(co.attribution_flags(a, b), [])
        self.assertNotEqual(co.prompt_sections(a['prompt'])['ENVIRONMENT'], co.prompt_sections(b['prompt'])['ENVIRONMENT'])
        self.assertEqual(co.prompt_sections(a['prompt'])['TEXT OVERLAY'], co.prompt_sections(b['prompt'])['TEXT OVERLAY'])

    def test_audit_catches_all_three_reintroduced_contradictions_with_full_coverage(self):
        p = copy.deepcopy(self.p)
        p['scenes']['S03']['visual_object_illustrated'] += ' In person layouts the hero sits with hands on the table.'
        p['scenes']['S14']['location_illustrated'] += ' matte paper with soft shadow and 50mm lens feel'
        p['scenes']['S11']['screen_text'] = 'Unknown caller'
        audit = cached_audit(p)
        for rule in ('person_text_in_object_prompt', 'photo_terms_in_nonphoto_style', 'screen_visible_vs_pose'):
            self.assertGreater(audit['rules'][rule], 0)
        for row in audit['coverage']:
            self.assertEqual(row['checked'], row['available'])
            self.assertEqual(row['explicit_checked'], row['explicit_available'])


if __name__ == '__main__':
    unittest.main()
