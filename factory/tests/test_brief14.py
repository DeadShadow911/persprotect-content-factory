"""BRIEF-14 regressions from the critic's rendered and journal probes."""
import contextlib
import copy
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
import credits
from lint import FREE_RE
from factory.tests import test_credits as credit_fixture
NAMES = credit_fixture.NAMES


class Brief14Tests(unittest.TestCase):
    def setUp(self):
        self.p = pb.load_presets()

    def item(self, cid='C01', changes=None, presets=None):
        p = presets or self.p
        c = next(c for c in p['concepts'] if c['id'] == cid)
        with contextlib.redirect_stderr(io.StringIO()):
            slots = co.concept_slots(p, c, 1, None, ['1:1', '9:16', '4:5'], changes or {})
        return f.plan_items(p, slots, 1, 'AIF', False, None)[0]

    def test_absent_overlay_elements_and_rendered_mutations(self):
        for cid in ('C01', 'C02', 'C10'):
            concept = next(c for c in self.p['concepts'] if c['id'] == cid)
            for density in self.p['formats'][concept['formats'][0]]['concept_text_densities']:
                item = self.item(cid, {'text_density': density})
                self.assertNotIn('instruction_without_string', co.semantic_flags(self.p, item))
                if density in ('hook', 'hook_sub', 'story'):
                    parts = co.prompt_sections(item['prompt'])
                    outside = ' '.join(v for k, v in parts.items() if k not in ('TEXT OVERLAY', 'NEGATIVES'))
                    self.assertNotRegex(outside.lower(), r'\bbutton\b|\bcta\b')
        item = self.item('C01', {'text_density': 'hook'})
        for directive in ('A separate button beneath the supporting line.', 'Use benefit bullets.',
                          'Use a product explanation.', 'Place a small label in the corner.',
                          'Place the first-person story below the headline.'):
            bad = dict(item, prompt=item['prompt'].replace('COMPOSITION: ', 'COMPOSITION: ' + directive + ' '))
            self.assertIn('instruction_without_string', co.semantic_flags(self.p, bad), directive)

    def test_brand_tokens_provenance_conditional_cta_and_pin(self):
        brand = self.p['brand']
        self.assertEqual(brand['source'], 'persprotect.com CSS tokens, 2026-10-03')
        for token in ('#16181B', '#363B41', '#0E93B8', '#16AAD2', '#FBFCFD', '#F4F6F8', '#C23B3B', '#0E8A5E'):
            self.assertIn(token, brand['palette'])
        self.assertIn('Geist', brand['headline_font'])
        self.assertEqual(brand['cta_button'], 'solid #0E93B8 rounded button with white text')
        self.assertEqual(self.item()['brand'], 'off')
        for axis, value in (('text_density', 'hook'), ('framing', 'half_body'), ('vibe', 'mixed'), ('archetype', 'striking')):
            self.assertEqual(self.item(changes={axis: value})['brand'], 'on')
        self.assertNotIn('CTA button:', self.item('C02', {'text_density': 'hook'})['prompt'])
        fixtures = json.loads((ROOT / 'factory/tests/fixtures/rehearsal11.json').read_text('utf-8'))
        for old in fixtures:
            self.assertEqual(pb.build_concept_prompt(self.p, old['effective_snapshot']).encode(), old['prompt'].encode())

    def test_copy_every_angle_free_synonyms_only_in_cta(self):
        for angle in self.p['angles'].values():
            for key in ('explain', 'bullets', 'explainer_sub', 'density_story'):
                value = angle[key]
                self.assertIsNone(FREE_RE.search(' '.join(value) if isinstance(value, list) else value))
            self.assertIn('30 days', ' '.join(angle['explain']))
            self.assertIn('removal requests', ' '.join(angle['explain']))
        item = self.item(changes={'text_density': 'explainer'})
        for word in ('free', 'no cost', 'at no charge', 'costs nothing', 'complimentary', 'without paying', 'for nothing'):
            bad = dict(item, prompt=item['prompt'].replace('We send removal requests', word + ' removal requests'))
            self.assertIn('free_outside_cta', co.semantic_flags(self.p, bad), word)
        self.assertEqual(co.semantic_flags(self.p, item), [])

    def test_object_scene_hero_is_one_exact_subject(self):
        for cid in ('C02', 'C10'):
            item = self.item(cid, {'archetype': 'object'})
            hero = co.prompt_sections(item['prompt'])['HERO']
            self.assertIn(self.p['scenes'][item['scene']]['hero_object'], hero)
            self.assertEqual(hero.count('central subject'), 1)
            self.assertNotIn(' or ', hero)
            self.assertNotIn('the message is', hero)

    def test_sides_framings_scene_interactions_and_repairs(self):
        c = self.p['concepts'][0]
        base = self.item()['effective_snapshot']
        for side in ('left', 'right', 'top', 'bottom'):
            for framing in ('headshot', 'half_body', 'full_body'):
                for fmt in ('character_text', 'ugc_selfie'):
                    with self.subTest(side=side, framing=framing, fmt=fmt):
                        changes = {'text_side': side, 'framing': framing, 'format': fmt, 'ratio': '9:16'}
                        if framing == 'headshot' or (framing == 'full_body' and fmt == 'ugc_selfie'):
                            with self.assertRaises(SystemExit):
                                self.item(changes=changes)
                        else:
                            self.assertEqual(co.semantic_flags(self.p, self.item(changes=changes)), [])
        self.assertIsNone(co.transition_changes(self.p, c, base, 'framing', 'headshot'))
        item = self.item(changes={'framing': 'half_body'})
        bad = dict(item, framing='headshot', prompt=item['prompt'].replace('half-body', 'headshot'))
        self.assertIn('framing_vs_scene', co.semantic_flags(self.p, bad))
        # Positive probe: a scene actually limited to head, shoulders and phone.
        p = copy.deepcopy(self.p)
        scene = p['scenes']['S11']
        scene.update(headshot_compatible=True,
                     location='a lived-in hallway beside a broad window, with soft morning light across a pale wooden door and warm reflected light from the linen curtain behind the shoulders, leaving an uncluttered area beside the face',
                     props=['black glass phone held at the ear', 'cotton jacket collar', 'wool scarf'],
                     controlled_visual='The whole head and shoulders are visible, with the phone at the ear beside the cheek.',
                     controlled_visual_illustrated='The whole head and shoulders are visible, with the phone at the ear beside the cheek.')
        self.assertEqual(co.semantic_flags(p, self.item(changes={'framing': 'headshot', 'text_side': 'right'}, presets=p)), [])

    def test_studio_fonts_prose_mutations(self):
        studio = self.item(changes={'style': 'studio', 'brand': 'on'})
        self.assertIn('studio-quality soft key light', studio['prompt'])
        self.assertNotIn('seamless backdrop', studio['prompt'])
        bad = dict(studio, prompt=studio['prompt'].replace('soft key light', 'soft key light and a seamless backdrop'))
        self.assertIn('studio_vs_location', co.semantic_flags(self.p, bad))
        ui = self.item('C02', {'brand': 'on'})
        self.assertNotIn('generic system fonts', ui['prompt'])
        bad = dict(ui, prompt=ui['prompt'].replace('LIGHTING AND RENDER: ', 'LIGHTING AND RENDER: Use generic system fonts. '))
        self.assertIn('two_font_sources', co.semantic_flags(self.p, bad))
        for prose in ('half-body framing. ', 'the scene is clear. ', 'Keep safe margins of at least 8%. '):
            bad = dict(ui, prompt=ui['prompt'].replace('COMPOSITION: ', 'COMPOSITION: ' + prose))
            self.assertIn('prose_hygiene', co.semantic_flags(self.p, bad), prose)
        snapshot = copy.deepcopy(ui['effective_snapshot'])
        snapshot['copy']['hook'] = 'Quiet. caller on the line.'
        prompt = pb.build_concept_prompt(self.p, snapshot)
        self.assertIn('headline: "Quiet. caller on the line."', prompt)

    def test_striking_and_vibes_preserve_every_persona(self):
        template = ' heritage, natural everyday appearance.'
        self.assertTrue(all(v['prompt'].endswith(template) for v in self.p['vibes'].values()))
        baseline = self.item(changes={'archetype': 'striking'})
        for pid, persona in self.p['personas'].items():
            snapshot = copy.deepcopy(baseline['effective_snapshot'])
            snapshot['persona'] = pid
            rendered = pb.build_concept_prompt(self.p, snapshot)
            self.assertIn(persona['look_neutral'], rendered)
            self.assertNotIn('sculptural silver curls', rendered)

    def test_critic_authority_likeness_positive_and_negative_probes(self):
        expert = self.item(changes={'archetype': 'expert', 'scene': 'S02', 'emotion': 'calm'})
        for phrase in ('official government investigator beside a government seal', 'a federal agent',
                       'an agency detective with a badge', 'an official'):
            bad = dict(expert, prompt=expert['prompt'].replace('ordinary knit shirt', phrase))
            self.assertIn('expert_authority_costume', co.semantic_flags(self.p, bad), phrase)
        stylized = self.item(changes={'archetype': 'stylized'})
        for phrase in ('a recognizable copy of a famous animated-series protagonist', 'a celebrity',
                       'a well-known character', 'Mickey Mouse', 'Batman', 'Harry Potter', 'Gotham Nights character'):
            bad = dict(stylized, prompt=stylized['prompt'].replace('expressive drawn features', phrase))
            self.assertIn('stylized_likeness', co.semantic_flags(self.p, bad), phrase)
        for phrase in ('No recognizable famous character.', 'No government seal or federal badge.'):
            item = expert if 'government' in phrase else stylized
            clean = dict(item, prompt=item['prompt'].replace(' ENVIRONMENT:', ' ' + phrase + ' ENVIRONMENT:'))
            self.assertEqual(co.semantic_flags(self.p, clean), [])

    def test_rehearsal_fixture_has_exact_one_factor_pairs(self):
        rows = json.loads((ROOT / 'factory/tests/fixtures/plan11.json').read_text('utf-8'))
        self.assertEqual(len(rows), 12)
        for row in rows:
            self.assertEqual((row['n'], row['ratios'], row['change']['brand']), (1, ['1:1'], 'on'))
        for control, treatment, axis in ((0,1,'text_side'), (0,2,'vibe'), (0,3,'archetype'),
                                         (4,5,'archetype'), (4,6,'archetype'), (7,8,'text_density'),
                                         (7,9,'text_density'), (10,11,'archetype')):
            a, b = rows[control]['change'], rows[treatment]['change']
            self.assertEqual({k for k in a.keys() | b.keys() if a.get(k) != b.get(k)}, {axis})

    def test_full_concepts_audit_cli_exit_and_coverage(self):
        env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1')
        result = subprocess.run([sys.executable, '-B', str(ROOT / 'factory/factory.py'), 'concepts', 'audit', '--json'],
                                capture_output=True, text=True, encoding='utf-8', env=env)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout[:500])
        audit = json.loads(result.stdout)
        self.assertEqual(audit['conflicts'], 0)
        self.assertEqual(set(audit['rules']), set(co.RULES))
        # rows = every concept x format pair x axis (22 before BRIEF-30; C13-C15 add 3 pairs)
        self.assertEqual(len(audit['coverage']), sum(len(c['formats']) for c in self.p['concepts']) * len(co.AXES))
        for row in audit['coverage']:
            self.assertEqual(row['checked'], row['available'])
            self.assertEqual(row['explicit_checked'], row['explicit_available'])

    def test_credits_unknown_mixed_and_proven_submission_failure(self):
        data = credit_fixture.CreditsTests()
        data.setUp()
        for mode in ('all_unknown', 'mixed', 'submission_failed', 'open_attempt', 'old_open_attempt', 'known_open_attempt'):
            journal = copy.deepcopy(data.journal)
            indexes = range(4) if mode == 'all_unknown' else [1]
            for index in indexes:
                record = journal['jobs'][str(index)]
                record['job_id'] = None
                record['status'] = 'submission_failed' if mode == 'submission_failed' else 'unknown'
                record['attempts'][-1]['outcome'] = 'submission_failed' if mode == 'submission_failed' else None if mode in ('open_attempt', 'known_open_attempt') else 'unknown'
                if mode == 'known_open_attempt':
                    record['job_id'] = 'known-job'
                if mode == 'old_open_attempt':
                    record['job_id'] = 'known-job'
                    record['attempts'].append({'at': record['updated_at'], 'outcome': 'completed', 'job_id': 'known-job'})
            tx = data.tx if mode != 'submission_failed' else [data.tx[0], data.tx[1], data.tx[2]]
            r = credits.reconcile(data.batch, journal, tx, NAMES)
            if mode == 'submission_failed':
                self.assertTrue(r['confirmed'])
                self.assertEqual(r['actual'], 5)
                self.assertEqual(r['unknown_items'], [])
            else:
                self.assertFalse(r['confirmed'])
                self.assertIsNone(r['actual'])
                self.assertIsNone(r['delta'])
                self.assertEqual(r['unknown_items'], list(indexes))
                self.assertTrue(r['possibly_this_batch'])
                self.assertEqual(r['foreign_spend_in_window'], 21)
            self.assertEqual(r['planned_estimate'], 6.5)

    def test_credits_cli_reads_real_unknown_journal_and_returns_five(self):
        data = credit_fixture.CreditsTests()
        data.setUp()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            journal = copy.deepcopy(data.journal)
            for rec in journal['jobs'].values():
                rec.update(job_id=None, status='unknown')
                rec['attempts'][-1]['outcome'] = 'unknown'
            batch = dict(data.batch, est_credits=6.5, created='2026-10-02T13:00:00+03:00')
            batch['items'] = [dict(self.item(), **item) for item in data.batch['items']]
            (folder / 'batch.json').write_text(json.dumps(batch), encoding='utf-8')
            (folder / 'jobs.json').write_text(json.dumps(journal), encoding='utf-8')
            tx = folder / 'tx.json'
            tx.write_text(json.dumps(data.tx), encoding='utf-8')
            result = subprocess.run([sys.executable, '-B', str(ROOT / 'factory/factory.py'), 'credits', '--batch', str(folder), '--transactions', str(tx)],
                                    capture_output=True, text=True, encoding='utf-8', env=dict(os.environ, PYTHONIOENCODING='utf-8'))
            self.assertEqual(result.returncode, 5, result.stderr)
            saved = json.loads((folder / 'jobs.json').read_text('utf-8'))['credits']
            self.assertFalse(saved['confirmed'])
            self.assertEqual(saved['unknown_items'], [0, 1, 2, 3])
            self.assertEqual(saved['possibly_this_batch_spend'], 6.5)


if __name__ == '__main__':
    unittest.main()


class ExperimentAttributionTests(unittest.TestCase):
    """--from-file label/base: every item states what it tests relative to its base, from the effective snapshots."""

    def test_plan11_one_factor_attribution(self):
        import json, os, subprocess, sys, tempfile
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, FACTORY_NOW="2026-10-03T12:00:00+03:00")
            r = subprocess.run([sys.executable, str(root / "factory.py"), "plan", "--from-file", str(root / "tests" / "fixtures" / "plan11.json"),
                                "--out", tmp, "--state", os.path.join(tmp, "st")], capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stderr)
            batch = json.loads(next(Path(tmp).glob("*/batch.json")).read_text(encoding="utf-8"))
            items = {it["experiment"]: it for it in batch["items"]}
            expect = {"A_text_side": {"text_side"}, "A_vibe": {"vibe"}, "A_stylized": {"archetype"}, "B_expert": {"archetype"},
                      "B_aspirational": {"archetype"}, "C_hook_only": {"text_density"}, "C_explainer": {"text_density"}, "D_object": {"archetype"}}
            for label, axes in expect.items():
                it = items[label]
                self.assertEqual(it["kind"], "variation", label)
                self.assertTrue(axes <= set(it["changed"]), (label, it["changed"]))
                self.assertTrue(set(it["changed"]).isdisjoint(set(it["locked"])))
            self.assertEqual(set(items["B0"]["changed"]), {"scene", "emotion"})
            self.assertNotIn("base_ref", items["A0"])
            self.assertEqual(items["A_vibe"]["base_ref"], items["A0"]["id"])

    def test_base_must_name_an_earlier_label(self):
        import json, os, subprocess, sys, tempfile
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / "p.json"
            plan.write_text(json.dumps([{"concept": "C01", "n": 1, "base": "X"}]), encoding="utf-8")
            r = subprocess.run([sys.executable, str(root / "factory.py"), "plan", "--from-file", str(plan), "--out", tmp, "--state", os.path.join(tmp, "st")],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 3)
            self.assertIn("EARLIER row", r.stderr)
