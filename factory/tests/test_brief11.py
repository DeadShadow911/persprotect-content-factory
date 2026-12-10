"""Lesson controls, snapshot attribution and one journal for multiple concepts (offline)."""
import contextlib
import copy
import csv
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'factory'))
from factory import factory as f
import concepts as co
import prompt_builder as pb
from factory.tests.audit_cache import cached_audit


class LessonControlsTests(unittest.TestCase):
    def setUp(self):
        self.p = pb.load_presets()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out, self.state = Path(self.tmp.name) / 'out', Path(self.tmp.name) / 'state'

    def cli(self, *args):
        if args[0] in ("plan", "iterate", "redo") and "--model" not in args:
            args = (*args, "--model", "default")
        env = dict(os.environ, FACTORY_NOW='2026-10-03T12:00:00+03:00', FACTORY_UNATTENDED='1',
                   PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1')
        return subprocess.run([sys.executable, '-B', str(ROOT / 'factory/factory.py'), *args,
                               '--out', str(self.out), '--state', str(self.state)],
                              capture_output=True, text=True, encoding='utf-8', env=env)

    def batch(self):
        return json.loads(sorted(self.out.glob('*/batch.json'))[-1].read_text(encoding='utf-8'))

    def memory(self, cid='C01', vary='hook', change=None, n=1, ratios=None, presets=None):
        p = presets or self.p
        card = next(c for c in p['concepts'] if c['id'] == cid)
        with contextlib.redirect_stderr(io.StringIO()):
            slots = co.concept_slots(p, card, n, vary, ratios or ['1:1', '9:16', '4:5'], change or {})
        return f.plan_items(p, slots, 1, 'AIF', False, 'alt' if any(x[2]['effective_snapshot'].get('text_density') in ('explainer','story') for x in slots) else 'default')

    def test_every_new_axis_is_isolated_lint_clean_and_rendered(self):
        'L1.14'
        for axis in co.NEW_AXES:
            with self.subTest(axis=axis):
                items = self.memory('C01', axis, n=20)
                self.assertGreater(len(items), 1)
                self.assertEqual(len(items), len({i['prompt'] for i in items}))
                self.assertEqual(f.lint_items(items, self.p, False)[1], [])
                for item in items:
                    self.assertEqual(co.conflict_flags(self.p, item), [])
                    self.assertEqual(item['prompt'], pb.build_concept_prompt(self.p, item['effective_snapshot']))
                    self.assertEqual(item['changed'], co.snapshot_diff(items[0]['effective_snapshot'], item['effective_snapshot']))
                    self.assertEqual(set(item['locked']), set(co.AXES) - set(item['changed']))
                    for locked in set(co.AXES) - {axis}:
                        self.assertEqual(item[locked], items[0][locked], locked)
                for a, b in zip(items, items[1:]):
                    self.assertEqual(co.attribution_flags(a, b), [])

    def test_archetypes_expert_aspirational_and_object_constraints(self):
        for archetype in ('expert', 'aspirational'):
            with self.assertRaises(SystemExit):
                self.memory(change={'archetype': archetype})
            item = self.memory(change={'archetype': archetype, 'scene': 'S02', 'emotion': 'calm'})[0]
            self.assertIn('Synthetic adult face', item['prompt'])
            self.assertEqual(co.conflict_flags(self.p, item), [])
        with self.assertRaises(SystemExit):
            self.memory(change={'archetype': 'object'})
        self.assertIn('no people', self.memory('C10', change={'archetype': 'object'})[0]['prompt'].lower())
        with self.assertRaises(SystemExit):
            self.memory('C02', change={'archetype': 'object', 'format': 'meme_text'})
        with self.assertRaises(SystemExit):
            self.memory('C02', change={'archetype': 'striking'})

    def test_stylized_forces_nonphoto_staging_and_original_character(self):
        item = self.memory(change={'archetype': 'stylized'})[0]
        self.assertEqual(item['effective_snapshot']['medium'], 'illustration')
        self.assertNotIn('35mm', item['prompt'])
        self.assertIn('animated-series illustration', item['prompt'])
        self.assertEqual(co.semantic_flags(self.p, item), [])

    def test_all_vibes_are_neutral_and_default_is_not_random(self):
        'L1.12'
        self.assertEqual(len(self.p['vibes']), 6)
        baseline = self.memory()[0]
        self.assertIsNone(baseline['vibe'])
        for vibe, descriptor in self.p['vibes'].items():
            item = self.memory(change={'vibe': vibe})[0]
            self.assertIn(descriptor['prompt'], co.prompt_sections(item['prompt'])['HERO'])
        for persona in self.p['personas'].values():
            self.assertFalse(any(v['prompt'] in persona['look_neutral'] for v in self.p['vibes'].values()))

    def test_density_slots_models_and_all_ratio_budgets(self):
        'L1.5'
        for density, slots in co.DENSITY_SLOTS.items():
            for ratio in co.WORD_BUDGETS:
                with self.subTest(density=density, ratio=ratio):
                    item = self.memory(change={'text_density': density}, ratios=[ratio])[0]
                    self.assertEqual(co.semantic_flags(self.p, item), [])
                    self.assertLessEqual(co.overlay_words(item['prompt']), co.WORD_BUDGETS[ratio])
                    present = {k for k in co.DENSITY_SLOTS['explainer'] + ['story'] if item['copy'].get(k)}
                    self.assertEqual(present, set(slots))
                    if density in ('explainer', 'story'):
                        self.assertEqual(item['model'], 'gpt_image_2_5')
                        self.assertIn(density, item['model_reason'])
                    if density == 'explainer':
                        self.assertTrue(2 <= len(item['copy']['explain']) <= 3)
                        self.assertTrue(2 <= len(item['copy']['bullets']) <= 4)
        with self.assertRaises(SystemExit):
            self.memory(change={'text_density': 'explainer', 'format': 'ugc_selfie'})

    def test_explicit_text_model_and_long_copy_is_rejected(self):
        result = self.cli('plan', '--concept', 'C01', '--n', '1', '--model', 'alt',
                          '--change', 'text_density=explainer')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.batch()['items'][0]['model'], 'gpt_image_2_5')
        p = copy.deepcopy(self.p)
        p['angles']['spam_calls']['explain'][0] = ' '.join(['email'] * 100)
        with self.assertRaises(SystemExit):
            self.memory(change={'text_density': 'explainer'}, presets=p)
        # Existing long stories remain frozen, but adding any lesson control must
        # satisfy the same budget; a short density is an executable repair.
        controlled = self.memory('C08', change={'vibe': 'mixed'})[0]
        self.assertNotIn('free', controlled['copy']['story'])
        self.assertLessEqual(co.overlay_words(controlled['prompt']), 75)
        short = self.memory('C08', change={'vibe': 'mixed', 'format': 'character_text', 'text_density': 'hook_sub'}, ratios=['4:5'])[0]
        self.assertLessEqual(co.overlay_words(short['prompt']), 65)

    def test_new_copy_is_linted_and_numbers_require_proof_points(self):
        p = copy.deepcopy(self.p)
        p['angles']['spam_calls']['bullets'][0] = '500 customers protected.'
        self.assertTrue(any('numbers outside proof points' in e for e in co.validate_concepts(p)))
        p['angles']['spam_calls']['bullets'][0] = 'Free removal.'
        item = self.memory(change={'text_density': 'explainer'}, presets=p)[0]
        self.assertTrue(f.lint_items([item], p, False)[1])

    def test_side_and_framing_replace_competing_layout_instructions(self):
        'L1.10 L1.18'
        for side in ('left', 'right', 'top', 'bottom'):
            with self.assertRaisesRegex(SystemExit, 'Headshot cannot preserve'):
                self.memory(change={'format': 'ugc_selfie', 'ratio': '9:16', 'text_side': side, 'framing': 'headshot'})
            item = self.memory(change={'format': 'ugc_selfie', 'ratio': '9:16', 'text_side': side, 'framing': 'half_body'})[0]
            comp = co.prompt_sections(item['prompt'])['COMPOSITION']
            self.assertIn('negative space inside the scene on the ' + side, comp)
            self.assertIn('head, torso and required hands kept inside the frame', comp)
            self.assertNotIn('below the headline area', comp)
            self.assertIn('Use half-body framing.', comp)
        for axis, value in (('text_side', 'left'), ('framing', 'headshot'), ('vibe', 'mixed')):
            with self.assertRaises(SystemExit):
                self.memory('C02', change={axis: value})
        with self.assertRaises(SystemExit):
            self.memory(change={'format': 'ugc_selfie', 'ratio': '9:16', 'framing': 'full_body'})

    def test_new_photo_styles_only_in_two_allowed_formats(self):
        for style in ('flash_lit', 'cinematic', 'vintage_film', 'studio'):
            self.assertEqual(self.p['styles'][style]['medium'], 'photo')
            self.assertIn(self.p['styles'][style].get('concept_prompt', self.p['styles'][style]['prompt']), self.memory(change={'style': style})[0]['prompt'])
            for cid, change in (('C02', {'style': style}), ('C03', {'style': style, 'format': 'story_note'})):
                with self.assertRaises(SystemExit):
                    self.memory(cid, change=change)
            result = self.cli('plan', '--angle', 'spam_calls', '--format', 'before_after', '--style', style)
            self.assertEqual(result.returncode, 3, result.stderr)
            self.assertFalse(list(self.out.glob('*/batch.json')))

    def test_eight_rehearsal_prompts_are_byte_identical(self):
        from production import configure
        self.p = configure(self.p, prompt_rev=1, disclosure='allow')
        fixture = json.loads((ROOT / 'factory/tests/fixtures/rehearsal11.json').read_text(encoding='utf-8'))
        self.assertEqual(len(fixture), 8)
        for old in fixture:
            self.assertEqual(pb.build_concept_prompt(self.p, old['effective_snapshot']).encode(), old['prompt'].encode())
            card = next(c for c in self.p['concepts'] if c['id'] == old['concept_ref'])
            base = self.memory(card['id'])[0]['effective_snapshot']
            changes = {a: old[a] for a in co.AXES[:7] if old.get(a) != base.get(a)}
            changes.pop('hook', None)
            new = next(item for item in self.memory(card['id'], 'hook', changes, n=20) if item['hook_id'] == old['hook_id'])
            self.assertEqual(new['prompt'], old['prompt'])

    def test_brand_opt_in_and_iteration_diff_truth(self):
        base = self.memory()[0]
        self.assertEqual(base['brand'], 'off')
        self.assertEqual(co.prompt_sections(base['prompt'])['TYPOGRAPHY'], co.prompt_sections(self.memory()[0]['prompt'])['TYPOGRAPHY'])
        brand = self.memory(change={'brand': 'on'})[0]
        self.assertIn(self.p['brand']['cta_button'], brand['prompt'])
        with contextlib.redirect_stderr(io.StringIO()):
            slots = co.iteration_slots(self.p, base, 1, None, ['1:1'], {'vibe': 'mixed'})
        child = f.plan_items(self.p, slots, 2, 'AIF', False, None)[0]
        self.assertEqual(set(child['changed']), {'vibe', 'brand'})
        self.assertEqual(child['changed'], co.snapshot_diff(base['effective_snapshot'], child['effective_snapshot']))

    def test_multiconcept_cli_one_batch_one_journal_exact_reconciliation(self):
        result = self.cli('plan', '--concepts', 'C01,C02,C10', '--vary', 'hook', '--n', '2')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(list(self.out.glob('*/batch.json'))), 1)
        batch = self.batch()
        self.assertEqual(len(batch['items']), 6)
        self.assertEqual([i['index'] for i in batch['items']], list(range(6)))
        bdir = next(self.out.glob('*/batch.json')).parent
        attempt = self.cli('jobs', '--batch', str(bdir), '--attempt', '0,1,2,3,4,5')
        self.assertEqual(attempt.returncode, 0, attempt.stderr)
        journal = json.loads((bdir / 'jobs.json').read_text(encoding='utf-8'))
        self.assertEqual(len(journal['jobs']), 6)
        merged = Path(self.tmp.name) / 'jobs-result.json'
        payload = {'jobs': [{'index': i, 'job_id': f'{i+1:08d}-0000-4000-8000-000000000000', 'status': 'completed'} for i in range(6)]}
        merged.write_text(json.dumps(payload), encoding='utf-8')
        merge = self.cli('jobs', '--batch', str(bdir), '--merge-file', str(merged))
        self.assertEqual(merge.returncode, 0, merge.stderr)
        tx = Path(self.tmp.name) / 'transactions.json'
        tx.write_text(json.dumps([{'action': 'spend', 'created_at': '2026-10-03T09:00:30Z',
                                   'display_name': 'Nano Banana Pro' if i['model'] == 'nano_banana_pro' else 'GPT Image 2.5 Flare',
                                   'credits': -i['est_credits']} for i in batch['items']]), encoding='utf-8')
        result = self.cli('credits', '--batch', str(bdir), '--transactions', str(tx))
        self.assertEqual(result.returncode, 0, result.stderr)
        credits = json.loads((bdir / 'jobs.json').read_text(encoding='utf-8'))['credits']
        self.assertTrue(credits['confirmed'])
        self.assertEqual((credits['matched'], credits['actual'], credits['delta']), (6, 12, 0))

    def test_from_file_rehearsal_twelve_items_prompts_and_cap(self):
        source = ROOT / 'factory/tests/fixtures/plan11.json'
        result = self.cli('plan', '--from-file', str(source), '--model', 'alt', '--max-credits', '20')
        self.assertEqual(result.returncode, 0, result.stderr)
        batch = self.batch()
        self.assertEqual(len(batch['items']), 12)
        self.assertEqual(len({i['id'] for i in batch['items']}), 12)
        self.assertEqual(len({i['prompt'] for i in batch['items']}), 12)
        self.assertLessEqual(batch['est_credits'], 20)
        for item in batch['items']:
            self.assertEqual(co.conflict_flags(self.p, item), [])
        bdir = next(self.out.glob('*/batch.json')).parent
        for action in ('show', 'csv', 'gallery'):
            result = self.cli(action, '--batch', str(bdir))
            self.assertEqual(result.returncode, 0, result.stderr)
        with (bdir / 'items.csv').open(encoding='utf-8', newline='') as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(len(rows), 12)
        self.assertTrue(set(co.NEW_AXES) <= set(rows[0]))
        page = (bdir / 'gallery.html').read_text(encoding='utf-8')
        self.assertIn('text_side=left', page)
        self.assertIn('text_density=explainer', page)

    def test_invalid_multiconcept_requests_never_write_partial_batches(self):
        for args in (('--concepts', 'C01,unknown'), ('--concepts', 'C01,,C02'), ('--concepts', 'C01,C01'),
                     ('--concepts', 'C01,C02', '--spread'), ('--concept', 'C01', '--concepts', 'C02')):
            result = self.cli('plan', *args)
            self.assertEqual(result.returncode, 3, result.stderr)
        source = Path(self.tmp.name) / 'bad.json'
        for rows in ([], {}, [{'concept': 'C01', 'n': True}], [{'concept': 'C01'}, {'concept': 'C02', 'change': {'typo': 'x'}}]):
            source.write_text(json.dumps(rows), encoding='utf-8')
            result = self.cli('plan', '--from-file', str(source))
            self.assertEqual(result.returncode, 3, result.stderr)
        self.assertFalse(list(self.out.glob('*/batch.json')))

    def test_semantic_mutations_of_new_controls_are_detected(self):
        examples = [
            ({'archetype': 'expert', 'scene': 'S02', 'emotion': 'calm'}, 'ordinary knit shirt', 'official uniform with badge', 'expert_authority_costume'),
            ({'text_side': 'left'}, 'extended negative space', 'The hero on the left. extended negative space', 'text_side_vs_composition'),
            ({'framing': 'half_body'}, 'Use half-body framing', 'Use headshot framing, full-body view', 'framing_vs_format'),
            ({'brand': 'on'}, self.p['brand']['headline_font'], 'random decorative font', 'brand_typography'),
            ({'archetype': 'stylized'}, 'Use an original animated-series illustration', 'Use a DSLR photo', 'stylized_vs_medium')]
        for changes, old, new, rule in examples:
            item = self.memory(change=changes)[0]
            item['prompt'] = item['prompt'].replace(old, new)
            self.assertIn(rule, co.semantic_flags(self.p, item), rule)
        item = self.memory(change={'text_density': 'explainer'})[0]
        item['model'] = 'nano_banana_pro'
        self.assertIn('text_density_vs_model', co.semantic_flags(self.p, item))
        item['prompt'] = item['prompt'].replace('TEXT OVERLAY: ', 'TEXT OVERLAY: headline: "' + 'email ' * 100 + '"; ')
        self.assertIn('overlay_word_budget', co.semantic_flags(self.p, item))

    def test_new_descriptor_id_renames_preserve_semantic_results(self):
        original = self.memory(change={'archetype': 'expert', 'scene': 'S02', 'emotion': 'calm', 'vibe': 'mixed'})[0]
        p = copy.deepcopy(self.p)
        p['archetypes'] = {'renamed_'+k: dict(v, id='renamed_'+k) for k, v in p['archetypes'].items()}
        p['vibes'] = {'renamed_'+k: dict(v, id='renamed_'+k) for k, v in p['vibes'].items()}
        item = copy.deepcopy(original)
        item['archetype'] = item['effective_snapshot']['archetype'] = 'renamed_expert'
        item['vibe'] = item['effective_snapshot']['vibe'] = 'renamed_mixed'
        self.assertEqual(pb.build_concept_prompt(p, item['effective_snapshot']), original['prompt'])
        self.assertEqual(co.semantic_flags(p, item), co.semantic_flags(self.p, original))

    def test_full_audit_invariant_under_new_descriptor_id_renames(self):
        before = cached_audit(self.p)
        p = copy.deepcopy(self.p)
        for table in ('archetypes', 'vibes'):
            p[table] = {'renamed_'+k: dict(v, id='renamed_'+k) for k, v in p[table].items()}
        for profile in p.get('visual_profiles', []):
            profile['archetype'] = 'renamed_' + profile['archetype']
            profile['vibe'] = ['renamed_' + v for v in profile['vibe']] if profile['vibe'] else None
        after = cached_audit(p)
        self.assertEqual(before['rules'], after['rules'])
        self.assertEqual((before['items'], before['pairs'], before['conflicts']),
                         (after['items'], after['pairs'], after['conflicts']))
        self.assertEqual(before['conflicts'], 0)
        # rows = every concept x format pair x axis (22 before BRIEF-30; C13-C15 add 3 pairs)
        self.assertEqual(len(before['coverage']), sum(len(c['formats']) for c in self.p['concepts']) * len(co.AXES))
        for row in before['coverage']:
            self.assertEqual(row['checked'], row['available'])
            self.assertEqual(row['explicit_checked'], row['explicit_available'])


if __name__ == '__main__':
    unittest.main()
