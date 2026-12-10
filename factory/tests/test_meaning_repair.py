# -*- coding: utf-8 -*-
"""Самопроверка черновика: модель исправляет свой черновик по замечаниям проверок.

Фейковый run, патч dossier.promise_findings, патч draft_prompt — сеть не нужна.
Запуск: python -m unittest tests.test_meaning_repair
"""
import copy
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

FACTORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FACTORY))

import meaning  # noqa: E402


# Направления для фикстур
GOOD_DIRECTION = {
    'd': 'SC',
    'hook_type': 'situational',
    'motivation': 'safety_to_action',
    'geo': 'WW',
    'lines': {'hook': 'I nearly fell for a fake delivery notice.',
              'subtext': 'PersProtect showed which leaks had my email.',
              'cta': 'See what leaked'},
    'scene': 'A worried woman reads a text on her phone.',
}

BAD_DIRECTION = {
    'd': 'ID',
    'hook_type': 'situational',
    'motivation': 'safety_to_action',
    'geo': 'WW',
    'story': {'moment': 'I never asked for that password reset.', 'step': 'PersProtect warned me.', 'result': 'I changed it in time.'},
    'lines': {'hook': 'I never asked for that password reset.', 'subtext': 'PersProtect warned me. I changed it in time.', 'cta': 'See what leaked'},
    'scene': 'A worried woman reads a text on her phone.',
}

GOOD_ANSWER = {'ref_market': 'other', 'mode': 'A', 'directions': [GOOD_DIRECTION]}
BAD_ANSWER = {'ref_market': 'other', 'mode': 'A', 'directions': [BAD_DIRECTION]}

# Worše: BAD_DIRECTION with a 25-word hook (hook_too_long + story_wordy)
LONG_HOOK = 'I never asked for that password reset that came from a strange number I did not recognize at all yesterday'
WORSE_DIRECTION = dict(BAD_DIRECTION)
WORSE_DIRECTION['lines'] = dict(WORSE_DIRECTION['lines'])
WORSE_DIRECTION['lines']['hook'] = LONG_HOOK
WORSE_ANSWER = {'ref_market': 'other', 'mode': 'A', 'directions': [WORSE_DIRECTION]}


class FakeRun:
    """Фейковый run, возвращает предопределённые результаты по порядку."""
    def __init__(self, queue):
        self.queue = list(queue)
        self.calls = []

    def __call__(self, prompt, images, **kw):
        self.calls.append({'prompt': prompt, 'images': images, 'kw': kw})
        if not self.queue:
            return {'json': None, 'cost': 0.0, 'model': 'fake'}
        return self.queue.pop(0)


class DraftTest(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.data = {'cards': [], 'cases': [], 'defects': {}, 'decisions': []}
        self.patcher_prompt = patch('meaning.draft_prompt', return_value='PROMPT')
        self.patcher_prompt.start()

    def tearDown(self):
        self.patcher_prompt.stop()

    # ----------------------------------------------------------------
    # 1. draft_findings on good answer → []
    def test_draft_findings_good(self):
        with patch('dossier.promise_findings', return_value=[]):
            findings = meaning.draft_findings(GOOD_ANSWER, geo='WW')
        self.assertEqual(findings, [])

    # 2. draft_findings on bad answer → harm_missing; series_too_long not in REPAIR_RULES
    def test_draft_findings_bad(self):
        with patch('dossier.promise_findings', return_value=[]):
            findings = meaning.draft_findings(BAD_ANSWER, geo='WW')
        rules = [f['rule'] for f in findings]
        self.assertIn('harm_missing', rules)
        # series_too_long must NOT appear even if we put a long series (it's not in REPAIR_RULES)
        ans_with_series = copy.deepcopy(BAD_ANSWER)
        ans_with_series['directions'][0]['series'] = list(range(10))
        with patch('dossier.promise_findings', return_value=[]):
            findings2 = meaning.draft_findings(ans_with_series, geo='WW')
        rules2 = [f['rule'] for f in findings2]
        self.assertNotIn('series_too_long', rules2)
        self.assertIn('harm_missing', rules2)

    # 3. Promise findings appear with rule promise_*, warn level ignored
    def test_draft_findings_promise_block(self):
        fake_promise = [
            {'level': 'block', 'rule': 'promise_geo_calls', 'text': 'stops the calls', 'fix': 'PR11 fix'},
        ]
        with patch('dossier.promise_findings', return_value=fake_promise):
            findings = meaning.draft_findings(GOOD_ANSWER, geo='WW')
        rules = [f['rule'] for f in findings]
        self.assertIn('promise_geo_calls', rules)
        for f in findings:
            if f['rule'] == 'promise_geo_calls':
                self.assertIn('SC.lines', f['where'])
                self.assertIn('PR11 fix', f['text'])

    def test_draft_findings_promise_warn_ignored(self):
        fake_promise = [
            {'level': 'warn', 'rule': 'promise_PR01', 'text': 'something', 'fix': 'fix'},
        ]
        with patch('dossier.promise_findings', return_value=fake_promise):
            findings = meaning.draft_findings(GOOD_ANSWER, geo='WW')
        rules = [f['rule'] for f in findings]
        self.assertNotIn('promise_PR01', rules)

    # 4. Truth items pass through
    def test_draft_findings_truth(self):
        truth = [{'level': 'block', 'rule': 'truth_false', 'where': 'SC.lines', 'text': 'x'}]
        findings = meaning.draft_findings(GOOD_ANSWER, geo='WW', truth=truth)
        self.assertIn('truth_false', [f['rule'] for f in findings])

    # 5. repair_weight
    def test_repair_weight(self):
        f1 = [{'level': 'block'}, {'level': 'warn'}, {'level': 'block'}]
        self.assertEqual(meaning.repair_weight(f1), 21)  # 10+10 + 1
        self.assertEqual(meaning.repair_weight([]), 0)
        # по шкале Max: вред и «нет человека» весят 5, мост и итог 3, длина 1
        f2 = [{'level': 'warn', 'rule': 'harm_missing'}, {'level': 'warn', 'rule': 'story_wordy'}, {'level': 'warn', 'rule': 'bridge_missing'}]
        self.assertEqual(meaning.repair_weight(f2), 9)
        # вернуть вред ценой лишнего слова — выгодно
        self.assertLess(meaning.repair_weight([{'level': 'warn', 'rule': 'story_wordy'}]),
                        meaning.repair_weight([{'level': 'warn', 'rule': 'harm_missing'}]))

    # 6. repair_prompt content checks
    def test_repair_prompt_contains_hints(self):
        findings = [
            {'level': 'warn', 'rule': 'harm_missing', 'where': 'ID.lines', 'text': 'x'},
            {'level': 'block', 'rule': 'promise_geo_calls', 'where': 'ID.lines', 'text': 'y'},
            {'level': 'block', 'rule': 'truth_false', 'where': 'ID.lines', 'text': 'z'},
        ]
        prompt = meaning.repair_prompt(GOOD_ANSWER, findings, geo='WW')
        self.assertIn('## How to fix', prompt)
        self.assertIn('harm_missing', prompt)
        self.assertIn(meaning.REPAIR_HINTS['harm_missing'][:30], prompt)
        self.assertIn(meaning.REPAIR_HINTS['promise'][:30], prompt)
        self.assertIn(meaning.REPAIR_HINTS['truth'][:30], prompt)
        self.assertIn('## Findings', prompt)
        self.assertIn('[ID.lines] harm_missing', prompt)
        self.assertIn('## Your answer', prompt)
        self.assertIn('I nearly fell for a fake delivery notice.', prompt)  # answer's hook text
        self.assertIn('Every direction is for: WW', prompt)
        self.assertNotIn('story_wordy', prompt)  # not in findings

    def test_repair_prompt_no_geo(self):
        findings = [{'level': 'warn', 'rule': 'harm_missing', 'where': 'ID.lines', 'text': 'x'}]
        prompt = meaning.repair_prompt(GOOD_ANSWER, findings, geo='')
        self.assertNotIn('Every direction is for:', prompt)

    # 7. draft: repair improves (bad → good), kept='repaired'
    def test_draft_repair_success(self):
        fake_queue = [
            {'json': BAD_ANSWER, 'cost': 0.01, 'model': 'fake'},
            {'json': GOOD_ANSWER, 'cost': 0.01, 'model': 'fake'},
        ]
        fake_run = FakeRun(fake_queue)
        with patch('dossier.promise_findings', return_value=[]):
            result = meaning.draft(
                self.data, 'img.png', 'text', card_id='test',
                run=fake_run, use_truth=False, geo='WW',
            )
        # second call got the repair prompt with harm_missing
        self.assertEqual(len(fake_run.calls), 2)
        self.assertIn('harm_missing', fake_run.calls[1]['prompt'])
        self.assertEqual(fake_run.calls[1]['images'], [])
        # result is the repaired answer
        new_json = result.get('json')
        self.assertIsNotNone(new_json)
        self.assertEqual(new_json['directions'][0]['d'], 'SC')  # good answer direction
        self.assertEqual(result['repair']['kept'], 'repaired')
        self.assertIn('harm_missing', result['repair']['before'])
        self.assertEqual(result['repair']['after'], [])
        self.assertEqual(result['cost'], 0.02)

    # 8. draft: repair returns worse answer → kept='first'
    def test_draft_repair_worse(self):
        fake_queue = [
            {'json': BAD_ANSWER, 'cost': 0.01, 'model': 'fake'},
            {'json': WORSE_ANSWER, 'cost': 0.01, 'model': 'fake'},
        ]
        fake_run = FakeRun(fake_queue)
        with patch('dossier.promise_findings', return_value=[]):
            result = meaning.draft(
                self.data, 'img.png', 'text', card_id='test',
                run=fake_run, use_truth=False, geo='WW',
            )
        self.assertEqual(result['repair']['kept'], 'first')
        # json stays the first answer (BAD_ANSWER)
        self.assertEqual(result['json']['directions'][0]['d'], 'ID')

    # 9. draft: good answer → only one call, kept='none'
    def test_draft_repair_none(self):
        fake_queue = [
            {'json': GOOD_ANSWER, 'cost': 0.01, 'model': 'fake'},
        ]
        fake_run = FakeRun(fake_queue)
        with patch('dossier.promise_findings', return_value=[]):
            result = meaning.draft(
                self.data, 'img.png', 'text', card_id='test',
                run=fake_run, use_truth=False, geo='WW',
            )
        self.assertEqual(len(fake_run.calls), 1)
        self.assertEqual(result['repair']['kept'], 'none')

    # 10. draft: repair_rounds=0 → one call, no repair key
    def test_draft_no_repair(self):
        fake_queue = [
            {'json': BAD_ANSWER, 'cost': 0.01, 'model': 'fake'},
        ]
        fake_run = FakeRun(fake_queue)
        result = meaning.draft(
            self.data, 'img.png', 'text', card_id='test',
            run=fake_run, use_truth=False, geo='WW', repair_rounds=0,
        )
        self.assertEqual(len(fake_run.calls), 1)
        self.assertNotIn('repair', result)

    # 11. repair raises RuntimeError → kept='first', note repair_error
    def test_draft_repair_error(self):
        fake_run = FakeRun([
            {'json': BAD_ANSWER, 'cost': 0.01, 'model': 'fake'},
        ])
        # second call would raise because queue is empty, but we intercept differently
        # Let's make the second call raise by patching repair
        original_repair = meaning.repair
        def broken_repair(*a, **kw):
            raise RuntimeError('mock failure')
        meaning.repair = broken_repair
        try:
            with patch('dossier.promise_findings', return_value=[]):
                result = meaning.draft(
                    self.data, 'img.png', 'text', card_id='test',
                    run=fake_run, use_truth=False, geo='WW',
                )
        finally:
            meaning.repair = original_repair
        self.assertEqual(result['repair']['kept'], 'first')
        self.assertIn('repair_error', result['repair'].get('note', ''))

    # 12. truth_run raises → note truth_error, draft still works
    def test_draft_truth_error(self):
        fake_queue = [
            {'json': BAD_ANSWER, 'cost': 0.01, 'model': 'fake'},
        ]
        fake_run = FakeRun(fake_queue)
        def broken_truth(*a, **kw):
            raise RuntimeError('truth crashed')
        with patch('dossier.promise_findings', return_value=[]):
            result = meaning.draft(
                self.data, 'img.png', 'text', card_id='test',
                run=fake_run, use_truth=True, truth_run=broken_truth, geo='WW',
            )
        # repair still happens (truth error is caught, empty truth findings)
        # After draft_findings with empty truth, before is from check_banner only (harm_missing)
        self.assertIn('repair', result)
        note = result['repair'].get('note', '')
        self.assertIn('truth_error', note)

    # 13. use_truth=True with fake truth_run returning false verdict → truth_false in before
    def test_draft_truth_false_in_findings(self):
        fake_queue = [
            {'json': BAD_ANSWER, 'cost': 0.01, 'model': 'fake'},
        ]
        fake_run = FakeRun(fake_queue)

        truth_result = {'json': {'items': [{'key': 'ID', 'verdict': 'false', 'why': 'w', 'pr': 'PR11'}]}, 'cost': 0.001}
        def truth_run(prompt, images, **kw):
            return truth_result

        # We need draft_findings to call truth_check with truth_run
        # But truth_check calls the model, so we patch it to use truth_run
        # Actually truth_check is called inside draft via truth_of which is defined inside draft
        # truth_of calls truth_check with run=truth_run
        # truth_check will call truth_run with the right prompt
        # Let's just verify that with use_truth=True, the findings include truth_false
        with patch('dossier.promise_findings', return_value=[]):
            result = meaning.draft(
                self.data, 'img.png', 'text', card_id='test',
                run=fake_run, use_truth=True, truth_run=truth_run, geo='WW',
            )
        self.assertIn('repair', result)
        before_rules = result['repair']['before']
        self.assertIn('truth_false', before_rules)

    # ----------------------------------------------------------------
    # Stub: repair_prompt alone
    def test_repair_prompt_basic(self):
        findings = [{'level': 'warn', 'rule': 'harm_missing', 'where': 'ID.lines', 'text': 'big text lacks harm'}]
        prompt = meaning.repair_prompt(GOOD_ANSWER, findings, geo='')
        self.assertIn('## How to fix', prompt)
        self.assertIn('- harm_missing:', prompt)
        self.assertIn('## Findings', prompt)
        self.assertIn('[ID.lines] harm_missing', prompt)
        self.assertIn('## Your answer', prompt)
        # Rules that stay section
        self.assertIn('## Rules that stay', prompt)
        self.assertIn('Big text (hook + subtext + body): aim for 12 words', prompt)
        # No geo line
        self.assertNotIn('Every direction is for:', prompt)

    # ----------------------------------------------------------------
    # С 09.11: draft_findings видит и карточные запреты, которые автор может снять сам
    # (CARD_REPAIR_RULES: number_no_source, lint_number, dossier_claim_unlinked, dossier_unknown).

    # 14. check_card brings a CARD_REPAIR_RULES finding, other card findings are filtered
    def test_draft_findings_card_repair_rules(self):
        with patch('meaning.check_card', return_value=[
            {'level': 'block', 'rule': 'number_no_source', 'where': 'ID.lines', 'text': 'n'},
            {'level': 'block', 'rule': 'thinking_empty', 'where': 'why_text', 'text': 't'},
        ]), patch('meaning.lint_card', return_value=[]), patch('dossier.promise_findings', return_value=[]):
            findings = meaning.draft_findings(BAD_ANSWER, geo='WW')
        rules = [f['rule'] for f in findings]
        self.assertIn('number_no_source', rules)
        self.assertNotIn('thinking_empty', rules)

    # 15. Dedupe: same (rule, where) from check_card and lint_card appears once
    def test_draft_findings_card_dedupe(self):
        dup = {'level': 'block', 'rule': 'number_no_source', 'where': 'ID.lines', 'text': 'n'}
        with patch('meaning.check_card', return_value=[dup, dict(dup)]), \
             patch('meaning.lint_card', return_value=[dict(dup)]), \
             patch('dossier.promise_findings', return_value=[]):
            findings = meaning.draft_findings(BAD_ANSWER, geo='WW')
        rules = [f['rule'] for f in findings]
        self.assertEqual(rules.count('number_no_source'), 1)

    # 16. lint_card raising ImportError → check_banner findings still come through
    def test_draft_findings_lint_error(self):
        def broken_lint(*a, **kw):
            raise ImportError('lint module missing')
        with patch('meaning.lint_card', broken_lint), patch('dossier.promise_findings', return_value=[]):
            findings = meaning.draft_findings(BAD_ANSWER, geo='WW')
        rules = [f['rule'] for f in findings]
        self.assertIn('harm_missing', rules)  # check_banner part still works

    # 17. Real check_card: a digit in the lines without a source fires number_no_source
    def test_draft_findings_card_number_real(self):
        ans = copy.deepcopy(BAD_ANSWER)
        ans['directions'][0]['lines'] = {'hook': 'Someone tried my bank account at 2 a.m.',
                                         'subtext': 'PersProtect warned me.',
                                         'cta': 'See what leaked'}
        # no patches of check_card/lint_card — the real rules run
        with patch('dossier.promise_findings', return_value=[]):
            findings = meaning.draft_findings(ans, geo='WW')
        rules = [f['rule'] for f in findings]
        # "2 a.m." is a digit with no evidence → number_no_source. If this copy's rule
        # fires under lint_number instead, accept that too — either is a CARD_REPAIR_RULES hit.
        self.assertTrue('number_no_source' in rules or 'lint_number' in rules,
                        msg='expected a card number rule, got rules=%r' % (rules,))

    # 18. repair_prompt gives a hint for dossier_claim_unlinked
    def test_repair_prompt_dossier_claim_hint(self):
        finding = {'rule': 'dossier_claim_unlinked', 'level': 'block', 'where': 'ID.dossier', 'text': 'x'}
        prompt = meaning.repair_prompt(GOOD_ANSWER, [finding], geo='')
        self.assertIn(meaning.REPAIR_HINTS['dossier_claim_unlinked'], prompt)
        self.assertIn('- dossier_claim_unlinked:', prompt)

    # 19. repair_prompt contains "every it, they or this points to a word on the ad"
    def test_repair_prompt_every_it_they_this(self):
        findings = [{'level': 'warn', 'rule': 'harm_missing', 'where': 'ID.lines', 'text': 'x'}]
        prompt = meaning.repair_prompt(GOOD_ANSWER, findings, geo='')
        self.assertIn('every it, they or this points to a word on the ad', prompt)

    # 20. self_repair on answer with no findings -> kept='none', rounds=0, no run call
    def test_self_repair_no_findings(self):
        fake_run = FakeRun([])
        with patch('dossier.promise_findings', return_value=[]):
            new_answer, audit = meaning.self_repair(
                GOOD_ANSWER, geo='WW', run=fake_run, use_truth=False,
            )
        self.assertEqual(audit['kept'], 'none')
        self.assertEqual(audit['rounds'], 0)
        self.assertEqual(new_answer, GOOD_ANSWER)
        self.assertEqual(len(fake_run.calls), 0)

    # 21. Two rounds: BAD (2 warns) -> better (1 warn) -> GOOD (0 warns) -> rounds=2, kept='repaired'
    def test_self_repair_two_rounds_success(self):
        # An answer that after first repair still has one warn,
        # after second repair is clean.
        ROUND1_DIR = copy.deepcopy(BAD_DIRECTION)
        ROUND1_DIR['lines'] = {'hook': 'Someone tried my bank account.',
                               'subtext': 'PersProtect showed which leaks had my email.',
                               'cta': 'Check my email'}
        ROUND1_ANSWER = {'ref_market': 'other', 'mode': 'A', 'directions': [ROUND1_DIR]}

        fake_queue = [
            {'json': ROUND1_ANSWER, 'cost': 0.01, 'model': 'fake'},
            {'json': GOOD_ANSWER, 'cost': 0.01, 'model': 'fake'},
        ]
        fake_run = FakeRun(fake_queue)

        original_findings = meaning.draft_findings

        def controlled_findings(ans, **kw):
            if ans is BAD_ANSWER:
                # 2 warns
                return [{'level': 'warn', 'rule': 'harm_missing', 'where': 'ID.lines', 'text': 'x'},
                        {'level': 'warn', 'rule': 'result_missing', 'where': 'ID.lines', 'text': 'y'}]
            if ans is ROUND1_ANSWER:
                # 1 warn — fewer than before
                return [{'level': 'warn', 'rule': 'bridge_missing', 'where': 'ID.lines', 'text': 'z'}]
            if ans is GOOD_ANSWER:
                return []
            return original_findings(ans, **kw)

        with patch('dossier.promise_findings', return_value=[]), \
             patch('meaning.draft_findings', side_effect=controlled_findings):
            new_answer, audit = meaning.self_repair(
                BAD_ANSWER, geo='WW', rounds=2, run=fake_run, use_truth=False,
            )
        self.assertEqual(new_answer, GOOD_ANSWER)
        self.assertEqual(audit['rounds'], 2)
        self.assertEqual(audit['kept'], 'repaired')
        self.assertEqual(audit['after'], [])
        self.assertEqual(len(fake_run.calls), 2)

    # 22. Second round worse: BAD (2 warns) -> better (1 warn) -> worse (2 warns + 1 block) -> kept round-1 answer
    def test_self_repair_second_round_worse(self):
        ROUND1_DIR = copy.deepcopy(BAD_DIRECTION)
        ROUND1_DIR['lines'] = {'hook': 'Someone tried my bank account.',
                               'subtext': 'PersProtect showed which leaks had my email.',
                               'cta': 'Check my email'}
        ROUND1_ANSWER = {'ref_market': 'other', 'mode': 'A', 'directions': [ROUND1_DIR]}

        WORSE_ROUND2 = copy.deepcopy(BAD_ANSWER)
        WORSE_ROUND2['directions'][0]['lines'] = {
            'hook': 'I never asked for that password reset call from a strange number I do not know.',
            'subtext': 'PersProtect warned me. I changed it.',
            'cta': 'See what leaked'
        }

        fake_queue = [
            {'json': ROUND1_ANSWER, 'cost': 0.01, 'model': 'fake'},
            {'json': WORSE_ROUND2, 'cost': 0.01, 'model': 'fake'},
        ]
        fake_run = FakeRun(fake_queue)

        original_findings = meaning.draft_findings

        def controlled_findings(ans, **kw):
            if ans is BAD_ANSWER:
                # 2 warns
                return [{'level': 'warn', 'rule': 'harm_missing', 'where': 'ID.lines', 'text': 'x'},
                        {'level': 'warn', 'rule': 'result_missing', 'where': 'ID.lines', 'text': 'y'}]
            if ans is ROUND1_ANSWER:
                # 1 warn — fewer than before, so accepted
                return [{'level': 'warn', 'rule': 'bridge_missing', 'where': 'ID.lines', 'text': 'z'}]
            if ans is WORSE_ROUND2:
                # more findings than ROUND1 (worse)
                return [{'level': 'warn', 'rule': 'harm_missing', 'where': 'ID.lines', 'text': 'x'},
                        {'level': 'block', 'rule': 'hook_too_long', 'where': 'ID.lines', 'text': 'w'}]
            return original_findings(ans, **kw)

        with patch('dossier.promise_findings', return_value=[]), \
             patch('meaning.draft_findings', side_effect=controlled_findings):
            new_answer, audit = meaning.self_repair(
                BAD_ANSWER, geo='WW', rounds=2, run=fake_run, use_truth=False,
            )
        # json is the round-1 answer (better than original but not perfected)
        self.assertEqual(new_answer, ROUND1_ANSWER)
        self.assertEqual(audit['rounds'], 2)
        self.assertEqual(audit['kept'], 'repaired')
        self.assertEqual(len(fake_run.calls), 2)

    # 23. repair_rounds=1 -> at most one repair call even when findings remain
    def test_self_repair_rounds_1_stops_after_one(self):
        # An answer that after first repair still has findings (fewer, but not zero)
        ROUND1_DIR = copy.deepcopy(BAD_DIRECTION)
        ROUND1_DIR['lines'] = {'hook': 'Someone tried my bank account.',
                               'subtext': 'PersProtect showed which leaks had my email.',
                               'cta': 'Check my email'}
        ROUND1_ANSWER = {'ref_market': 'other', 'mode': 'A', 'directions': [ROUND1_DIR]}

        fake_queue = [
            {'json': ROUND1_ANSWER, 'cost': 0.01, 'model': 'fake'},
        ]
        fake_run = FakeRun(fake_queue)

        original_findings = meaning.draft_findings

        def controlled_findings(ans, **kw):
            if ans is BAD_ANSWER:
                # 2 warns before
                return [{'level': 'warn', 'rule': 'harm_missing', 'where': 'ID.lines', 'text': 'x'},
                        {'level': 'warn', 'rule': 'result_missing', 'where': 'ID.lines', 'text': 'y'}]
            if ans is ROUND1_ANSWER:
                # 1 warn after first repair (fewer, but still findings)
                return [{'level': 'warn', 'rule': 'bridge_missing', 'where': 'ID.lines', 'text': 'z'}]
            return original_findings(ans, **kw)

        with patch('dossier.promise_findings', return_value=[]), \
             patch('meaning.draft_findings', side_effect=controlled_findings):
            new_answer, audit = meaning.self_repair(
                BAD_ANSWER, geo='WW', rounds=1, run=fake_run, use_truth=False,
            )
        self.assertEqual(audit['rounds'], 1)
        # Only one repair call even though findings remain
        self.assertEqual(len(fake_run.calls), 1)
        # The round-1 answer is better, so kept='repaired'
        self.assertEqual(new_answer, ROUND1_ANSWER)
        self.assertEqual(audit['kept'], 'repaired')

    # ----------------------------------------------------------------
    # autolink_claims tests

    # 24. Direction gets PR ids from dossier_claim_unlinked finding
    def test_autolink_claims_adds_ids(self):
        finding = {'level': 'block', 'rule': 'dossier_claim_unlinked', 'where': 'ID.dossier',
                   'text': 'ID: строки обещают то, что в досье записано как PR18, PR26; добавь эти id в dossier'}
        answer = {
            'ref_market': 'other', 'mode': 'A', 'directions': [
                {'d': 'ID', 'dossier': ['A13', 'PR01'], 'lines': {'hook': 'x'}}
            ]
        }
        with patch('meaning.check_dossier', return_value=[finding]):
            new_ans, added = meaning.autolink_claims(answer)
        # the copy's dossier gets the new ids
        self.assertEqual(new_ans['directions'][0]['dossier'], ['A13', 'PR01', 'PR18', 'PR26'])
        self.assertEqual(added, {'ID': ['PR18', 'PR26']})
        # the original is untouched
        self.assertEqual(answer['directions'][0]['dossier'], ['A13', 'PR01'])

    # 25. Direction without a 'dossier' key gets ['PR18']
    def test_autolink_claims_no_dossier_key(self):
        answer = {
            'ref_market': 'other', 'mode': 'A', 'directions': [
                {'d': 'ID', 'lines': {'hook': 'x'}}
            ]
        }
        with patch('meaning.check_dossier', return_value=[
            {'level': 'block', 'rule': 'dossier_claim_unlinked', 'where': 'ID.dossier',
             'text': 'ID: строки обещают то, что в досье записано как PR18; добавь эти id в dossier'}
        ]):
            new_ans, added = meaning.autolink_claims(answer)
        self.assertEqual(new_ans['directions'][0]['dossier'], ['PR18'])
        self.assertEqual(added, {'ID': ['PR18']})

    # 26. An id already present is not duplicated
    def test_autolink_claims_no_duplicate(self):
        answer = {
            'ref_market': 'other', 'mode': 'A', 'directions': [
                {'d': 'ID', 'dossier': ['PR18'], 'lines': {'hook': 'x'}}
            ]
        }
        with patch('meaning.check_dossier', return_value=[
            {'level': 'block', 'rule': 'dossier_claim_unlinked', 'where': 'ID.dossier',
             'text': 'ID: строки обещают то, что в досье записано как PR18; добавь эти id в dossier'}
        ]):
            new_ans, added = meaning.autolink_claims(answer)
        self.assertEqual(new_ans['directions'][0]['dossier'], ['PR18'])
        self.assertEqual(added, {})

    # 27. check_dossier raises RuntimeError → returns a copy and {}
    def test_autolink_claims_raises(self):
        answer = {
            'ref_market': 'other', 'mode': 'A', 'directions': [
                {'d': 'ID', 'dossier': ['A13'], 'lines': {'hook': 'x'}}
            ]
        }
        def broken_check(*a, **kw):
            raise RuntimeError('boom')
        with patch('meaning.check_dossier', broken_check):
            new_ans, added = meaning.autolink_claims(answer)
        self.assertEqual(added, {})
        # the copy should still be a dict
        self.assertIsInstance(new_ans, dict)
        # original untouched
        self.assertEqual(answer['directions'][0]['dossier'], ['A13'])

    # 28. self_repair with use_truth=False, FakeRun, and check_dossier that returns
    #     the unlinked PR18 finding only when dossier lacks 'PR18'
    def test_self_repair_autolink_removes_dossier_claim_finding(self):
        # Answer with an ID direction that has dossier=['A13'] but lines claim PR18
        ID_WITHOUT_PR = {'d': 'ID', 'dossier': ['A13'],
                         'lines': {'hook': 'I nearly fell for a fake delivery notice.',
                                   'subtext': 'PersProtect showed which leaks had my email.',
                                   'cta': 'See what leaked'}}
        answer = {'ref_market': 'other', 'mode': 'A', 'directions': [ID_WITHOUT_PR]}

        # The repaired answer will have PR18 added
        ID_WITH_PR = {'d': 'ID', 'dossier': ['A13', 'PR18'],
                      'lines': {'hook': 'I nearly fell for a fake delivery notice.',
                                'subtext': 'PersProtect showed which leaks had my email.',
                                'cta': 'See what leaked'}}
        repaired = {'ref_market': 'other', 'mode': 'A', 'directions': [ID_WITH_PR]}

        fake_queue = [
            {'json': repaired, 'cost': 0.01, 'model': 'fake'},
        ]
        fake_run = FakeRun(fake_queue)

        # check_dossier: only returns unlinked finding when PR18 is not in dossier
        def side_effect_check(card):
            for e in (card.get('directions') or []):
                if not isinstance(e, dict):
                    continue
                dossier = e.get('dossier')
                if not isinstance(dossier, list) or 'PR18' not in dossier:
                    return [{'level': 'block', 'rule': 'dossier_claim_unlinked', 'where': 'ID.dossier',
                             'text': 'ID: строки обещают то, что в досье записано как PR18; добавь эти id в dossier'}]
            return []

        with patch('dossier.promise_findings', return_value=[]), \
             patch('meaning.check_dossier', side_effect=side_effect_check):
            new_answer, audit = meaning.self_repair(
                answer, geo='WW', run=fake_run, use_truth=False,
            )
        # The kept answer's direction has PR18 in its dossier
        self.assertEqual(new_answer['directions'][0]['dossier'], ['A13', 'PR18'])
        # dossier_claim_unlinked is not in audit['after']
        self.assertNotIn('dossier_claim_unlinked', audit['after'])
        # завод дописывает PR18 ещё до первого счёта: в «до» этой находки уже нет
        self.assertNotIn('dossier_claim_unlinked', audit['before'])


if __name__ == '__main__':
    unittest.main()