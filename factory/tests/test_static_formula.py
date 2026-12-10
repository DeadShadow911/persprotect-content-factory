"""BRIEF-20: explicit static formula contracts, attribution and pinned copy."""
import contextlib
import copy
import hashlib
import io
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from factory import factory as planner
import concepts as C
import prompt_builder as PB
import vif_script as S
from factory.tests.audit_cache import cached_audit

FACTORY = Path(__file__).resolve().parents[1]


def rehearsal_rows():
    rows = []
    for cid in ('C01', 'C10'):
        base = cid + '-PAS'
        for formula in ('PAS', 'BAB', 'FAB', 'contrast'):
            row = dict(concept=cid, label=cid + '-' + formula, n=1, ratios=['1:1'],
                       change=dict(formula=formula, text_density='explainer'))
            if cid == 'C10':
                row['change']['format'] = 'alert_card'
            if formula != 'PAS':
                row['base'] = base
            rows.append(row)
    return rows


class StaticFormulaTests(unittest.TestCase):
    def setUp(self):
        self.p = PB.load_presets()

    def items(self, cid='C01', formula='PAS', fmt=None, density=None, vary=None, n=1, presets=None):
        p = presets or self.p
        card = copy.deepcopy(next(c for c in C.load_concepts(p) if c['id'] == cid))
        if fmt:
            card['formats'] = [fmt]
        changes = {} if vary else {'formula': formula}
        if density:
            changes['text_density'] = density
        with contextlib.redirect_stderr(io.StringIO()):
            slots = C.concept_slots(p, card, n, vary, ['9:16', '4:5', '1:1'], changes)
        return planner.plan_items(p, slots, 1, 'AIF', False, 'alt' if density in ('explainer','story') else 'default')

    def cli(self, *args):
        if args[0] in ("plan", "iterate", "redo") and "--model" not in args:
            args = (*args, "--model", "alt")  # frozen long-copy Higgsfield rehearsal
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        out, state = Path(temp.name)/'out', Path(temp.name)/'state'
        result = subprocess.run([sys.executable, '-B', str(FACTORY/'factory.py'), *args,
                                 '--out', str(out), '--state', str(state)],
                                capture_output=True, text=True, encoding='utf-8',
                                env=dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1'))
        batches = list(out.glob('*/batch.json'))
        return result, json.loads(batches[0].read_text(encoding='utf-8')) if batches else None

    def test_each_formula_in_character_alert_and_meme_formats(self):
        'L0.18'
        for formula, (cid, fmt) in itertools.product(S.FORMULAS, [('C01', 'character_text'), ('C02', 'alert_card'), ('C02', 'meme_text')]):
            with self.subTest(formula=formula, format=fmt):
                item = self.items(cid, formula, fmt)[0]
                self.assertEqual(item['formula_status'], 'implemented')
                self.assertEqual(C.conflict_flags(self.p, item), [])
                self.assertEqual(planner.lint_items([item], self.p, False)[1], [])
                self.assertLessEqual(C.overlay_words(item['prompt']), C.WORD_BUDGETS[item['ratio']])
                roles = [b['semantic_role'] for b in item['effective_snapshot']['formula_ast']]
                self.assertEqual(roles, S.FORMULAS[formula])
                self.assertTrue(item['copy']['sub'])

    def test_all_formulas_explainer_map_roles_to_lines_and_bullets(self):
        'L0.10'
        for formula in S.FORMULAS:
            for cid, fmt in [('C01', 'character_text'), ('C02', 'alert_card')]:
                item = self.items(cid, formula, fmt, 'explainer')[0]
                self.assertEqual(C.semantic_flags(self.p, item), [])
                self.assertEqual(len(item['copy']['explain']), 2)
                self.assertEqual(len(item['copy']['bullets']), 2)
                self.assertEqual(item['model'], 'gpt_image_2_5')

    def test_story_and_illustrative_panel_reading_order(self):
        for formula in ('HSO', 'PAS'):
            item = self.items('C03', formula, 'story_note', 'story')[0]
            self.assertTrue(item['copy']['story'])
            self.assertEqual(item['copy']['labels'], [])
            self.assertEqual(C.semantic_flags(self.p, item), [])
            self.assertEqual(item['copy']['cta'], 'Check your email free.')
        for formula in ('BAB', 'contrast'):
            item = self.items('C10', formula, 'before_after')[0]
            self.assertEqual(C.semantic_flags(self.p, item), [])
            self.assertEqual(item['copy']['labels'], [])
            ast = item['effective_snapshot']['formula_ast']
            self.assertEqual(item['copy']['panel_labels'], [b['text'] for b in ast[1:3]])
            if formula == 'BAB':
                self.assertIn('next step', item['copy']['panel_labels'][1])
                self.assertNotIn('removed', item['copy']['panel_labels'][1].lower())

    def test_required_role_refused_at_compile_and_rendered_oracle(self):
        for formula in S.FORMULAS:
            for role in S.FORMULAS[formula][1:]:
                p = copy.deepcopy(self.p)
                p['angles']['spam_calls']['static_formula_roles'][role] = ''
                with self.subTest(formula=formula, role=role), self.assertRaisesRegex(SystemExit, role):
                    self.items(formula=formula, presets=p)
            item = self.items(formula=formula)[0]
            role = S.FORMULAS[formula][1]
            text = next(b['text'] for b in item['effective_snapshot']['formula_ast'] if b['semantic_role'] == role)
            item['prompt'] = item['prompt'].replace(text, 'Unrelated overlay sentence.')
            self.assertIn('formula_roles_in_overlay', C.semantic_flags(self.p, item))
        item = self.items()[0]
        ast = item['effective_snapshot']['formula_ast']
        a, b = ast[1]['text'], ast[2]['text']
        item['prompt'] = item['prompt'].replace(a + ' ' + b, b + ' ' + a)
        self.assertIn('formula_roles_in_overlay', C.semantic_flags(self.p, item))

    def test_capacity_refusals_and_unknown_formula_are_explicit(self):
        for density in ('hook', 'hook_sub'):
            with self.assertRaisesRegex(SystemExit, 'missing required roles'):
                self.items(density=density)
        with self.assertRaisesRegex(SystemExit, 'before_after capacity'):
            self.items('C10', 'PAS', 'before_after')
        with self.assertRaisesRegex(SystemExit, 'Unknown formula'):
            self.items(formula='UNKNOWN')
        p = copy.deepcopy(self.p)
        p['angles']['spam_calls']['static_formula_roles']['mechanism'] += ' personal details' * 60
        with self.assertRaisesRegex(SystemExit, 'format capacity'):
            self.items(presets=p)
        item = self.items()[0]
        item['prompt'] = item['prompt'].replace('TEXT OVERLAY: ', 'TEXT OVERLAY: label: "' + 'word ' * 100 + '"; ')
        self.assertIn('formula_format_capacity', C.semantic_flags(self.p, item))

    def test_formula_axis_changes_overlay_only_and_cli_prints_implemented(self):
        items = self.items(vary='formula', n=5)
        self.assertEqual({i['formula'] for i in items}, set(S.FORMULAS))
        for item in items[1:]:
            self.assertEqual(set(item['changed']), {'formula'})
            self.assertEqual(C.attribution_flags(items[0], item), [])
            self.assertEqual(set(item['locked']), set(C.PLANNING_AXES) - {'formula'})
        bad = copy.deepcopy(items[1]); bad['prompt'] = bad['prompt'].replace('HERO: ', 'HERO: changed scene, ')
        self.assertIn('formula_attribution', C.attribution_flags(items[0], bad))
        result, batch = self.cli('plan', '--concept', 'C01', '--vary', 'formula', '--n', '5', '--ratios', '9:16')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(batch['items']), 5)
        self.assertIn('BAB (implemented)', planner.concept_line(batch['items'][1]))

    def test_static_uses_shared_compiler_and_projection_is_pure(self):
        with patch.object(S, 'compile_formula', wraps=S.compile_formula) as compile_mock:
            item = self.items(formula='BAB')[0]
        self.assertGreater(compile_mock.call_count, 0)
        ast = item['effective_snapshot']['formula_ast']; original = copy.deepcopy(ast)
        authored = self.p['angles']['spam_calls']['static_formula_roles']
        S.project_static(ast, 'BAB', 'character_text', None, authored, [], 75)
        self.assertEqual(ast, original)

    def test_compiler_missing_role_refuses_and_parent_formula_iteration_is_attributed(self):
        real_compile = S.compile_formula
        def missing(*args, **kwargs):
            beats, script, authored = real_compile(*args, **kwargs)
            return [b for b in beats if b['semantic_role'] != 'mechanism'], script, authored
        with patch.object(S, 'compile_formula', side_effect=missing), self.assertRaisesRegex(SystemExit, 'mechanism'):
            self.items()
        parent = self.items()[0]
        slots = C.iteration_slots(self.p, parent, 1, None, ['9:16'], {'formula': 'BAB'})
        child = planner.plan_items(self.p, slots, 1, 'AIF', False, 'default')[0]
        self.assertEqual(set(child['changed']), {'formula'})
        self.assertEqual(child['parent_id'], parent['id'])
        self.assertEqual(C.attribution_flags(parent, child), [])

    def test_guardrails_numbers_only_from_proof_and_free_only_cta(self):
        'L0.20'
        p = copy.deepcopy(self.p)
        p['angles']['spam_calls']['static_formula_roles']['offer'] = 'We file 99 removal requests for you.'
        with self.assertRaises(PB.GuardrailError):
            self.items(presets=p)
        p = copy.deepcopy(self.p)
        p['angles']['spam_calls']['static_formula_roles']['offer'] = 'We file free removal requests for you.'
        item = self.items(presets=p)[0]
        self.assertTrue(planner.lint_items([item], p, False)[1])

    def test_eight_item_rehearsal_from_file_attribution_and_credit_cap(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'rows.json'; path.write_text(json.dumps(rehearsal_rows()), encoding='utf-8')
            result, batch = self.cli('plan', '--from-file', str(path), '--model', 'alt', '--max-credits', '14')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(batch['items']), 8)
        self.assertEqual(batch['est_credits'], 12)
        self.assertEqual(len({i['prompt'] for i in batch['items']}), 8)
        for item in batch['items']:
            self.assertEqual(item['model'], 'gpt_image_2_5')
            self.assertEqual(item['formula_status'], 'implemented')
            self.assertEqual(C.conflict_flags(self.p, item), [])
            if item.get('base_ref'):
                self.assertEqual(set(item['changed']), {'formula'})

    def test_pinned_twelve_rehearsal_prompts_without_formula_control(self):
        expected = ['998e2730f9401b3c91e298009aced6a12bf01f4bc2bdf32876a61f856374e9de', 'c4cdda83b6f4f3a34ca388578633faa0c9555103b030f9c1370399ef3900a550', '631b4a4239a7f3ce31f16f1845a3944c022a508e8bef5eb920515f753244cbf0', '944d25bb57e6d9fe6438fcc153a800406e0afe625223f9f7c4fe48f74add1bea', '70bd2224f06f33dc013537fa0b7dcd7a77bc696e64d135a80f463f33c62627c6', '39bf91a4d1216c298cd4d4dbe4098ef1d965b672afba22c0479de1d70962411f', 'ab5e532cc9d6aebfeb7dac676cce031419e2a08604b1802afbd915f7142cc3da', '5af350d7761aff053491b7887028bb69de2f70e00db5e9bb8e2ef8e2558fc47e', '367dd34891353a9f81ea4756ec9144b2b6e80160985b5c35d66e4700c9a00386', '1f74a53771154a52c8101568f6340e963467b351a093f39fd39a2878ad4610e1', 'ada4d7b50775c9cdf7f6308a314798c209526062effebd4f36fbb4f89fa2fc92', '7d2e1a1899c7599e26aa8d06c6789b36ca4c3f4bb1d094fe8f99ee21654b9ee9']
        result, batch = self.cli('plan', '--from-file', str(FACTORY/'tests/fixtures/plan11.json'), '--model', 'alt', '--max-credits', '20', '--prompt-rev', '1', '--disclosure', 'allow')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([hashlib.sha256(i['prompt'].encode()).hexdigest() for i in batch['items']], expected)
        self.assertTrue(all(i['formula_status'] == 'intended' for i in batch['items']))

    def test_audit_zero_and_full_formula_coverage(self):
        audit = cached_audit(self.p)
        self.assertEqual(audit['conflicts'], 0, audit['records'][:10])
        rows = audit['formula_coverage']
        expected = sum((1 + len(self.p['formats'][fmt].get('concept_text_densities', []))) * len(S.FORMULAS)
                       for c in C.load_concepts(self.p) for fmt in c['formats'])
        self.assertEqual(len(rows), expected)
        self.assertTrue(all(r['checked'] == r['available'] for r in rows))
        self.assertTrue(any(not r['accepted'] and 'missing required roles' in r['reason'] for r in rows))
        self.assertGreater(audit['by_axis']['formula']['items'], 0)


if __name__ == '__main__':
    unittest.main()
