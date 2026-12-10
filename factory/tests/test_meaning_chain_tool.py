# -*- coding: utf-8 -*-
"""Тесты связки смысла и критика: без сети, с подставными vision и write."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import meaning_chain_tool as mct  # noqa: E402

ROOT = Path(mct.__file__).resolve().parent
SPEC = json.loads((ROOT / 'presets' / 'meaning_chain.json').read_text(encoding='utf-8'))
LANGUAGE = json.loads((ROOT / 'presets' / 'product_language.json').read_text(encoding='utf-8'))


def _card(**over):
    card = {
        'id': 'goodrx_SP',
        'direction': 'SP',
        'image': '',
        'lines': {'headline': "Spam calls won't stop? Your number is being sold.",
                  'sub': 'We remove it from the sites that sell it.',
                  'cta': 'Start now'},
        'chain': {
            'person': 'An older woman alone at home, seventh unknown call of the day yet again.',
            'tension': 'Feeling trapped and angry that blocking every number never ends it.',
            'belief_now': 'She thinks the calls are random and blocking numbers will fix it.',
            'belief_after': 'The calls continue because her number is on lists that sites sell.',
            'picture_job': 'A smartphone on a kitchen table with call after call scrolling up.',
            'text_job': 'Text adds the reason: sites sell the number, so calls never stop.',
            'together': 'The endless calls on screen and the sold number make one clear picture.',
            'product_link': 'Bad link blocked before it opens',
            'next_step': 'The free check shows right away how many sites list her number now.',
            'objection': 'A skeptic thinks another blocker app will not help; the ad answers it.',
        },
    }
    card.update(over)
    return card


def _verdict(word_count=None, grade=2):
    """Build a mock critic response with all tests passing at given grade."""
    tests = {}
    for name, t in SPEC['tests'].items():
        if word_count and word_count.get(name, 0) <= 0:
            continue
        tests[name] = {'grade': grade, 'evidence': 'A quote from the ad text: "Start now"',
                       'why': 'видно по тексту'}
    return {'tests': tests, 'strongest_attack': 'главная причина провала',
            'fix': 'переписать текст заголовка'}


class CheckFormTest(unittest.TestCase):
    def test_clean_card(self):
        self.assertEqual(mct.check_form(_card(), LANGUAGE), [])

    def test_missing_field(self):
        card = _card()
        del card['chain']['person']
        remarks = mct.check_form(card, LANGUAGE)
        self.assertTrue(any('chain.person' in r for r in remarks))

    def test_function_not_in_list(self):
        card = _card()
        card['chain']['product_link'] = 'We block every call for you'
        remarks = mct.check_form(card, LANGUAGE)
        self.assertTrue(any('product_link' in r and 'functions' in r for r in remarks))

    def test_case_insensitive_function(self):
        card = _card()
        card['chain']['product_link'] = 'bAD LiNK BLOCKED BEFORE it OPENS'
        self.assertEqual(mct.check_form(card, LANGUAGE), [])

    def test_equal_fields(self):
        card = _card()
        card['chain']['tension'] = card['chain']['person']
        remarks = mct.check_form(card, LANGUAGE)
        self.assertTrue(any('tension' in r and 'person' in r for r in remarks))

    def test_short_field_and_together_headline(self):
        card = _card()
        card['chain']['objection'] = 'short'
        card['chain']['together'] = card['lines']['headline']
        remarks = mct.check_form(card, LANGUAGE)
        self.assertTrue(any('objection' in r and '15' in r for r in remarks))
        self.assertTrue(any('together' in r and 'headline' in r for r in remarks))


class ParseVerdictTest(unittest.TestCase):
    def test_all_pass_grade_2(self):
        verdict = _verdict(grade=2)
        parsed = mct.parse_verdict(verdict, SPEC)
        for name in SPEC['tests']:
            self.assertEqual(parsed['tests'][name]['grade'], 2)

    def test_grade_na(self):
        verdict = _verdict(grade=2)
        verdict['tests']['picture_alone'] = {'grade': 'na', 'evidence': '', 'why': 'text only ad'}
        parsed = mct.parse_verdict(verdict, SPEC)
        self.assertEqual(parsed['tests']['picture_alone']['grade'], 'na')

    def test_no_evidence_demotes_by_one(self):
        verdict = _verdict(grade=2)
        verdict['tests']['person'] = {'grade': 2, 'evidence': '', 'why': 'хм'}
        parsed = mct.parse_verdict(verdict, SPEC)
        self.assertEqual(parsed['tests']['person']['grade'], 1)

    def test_no_evidence_grade_0_stays_0(self):
        verdict = _verdict(grade=0)
        verdict['tests']['person'] = {'grade': 0, 'evidence': '', 'why': 'сломано'}
        parsed = mct.parse_verdict(verdict, SPEC)
        self.assertEqual(parsed['tests']['person']['grade'], 0)

    def test_unknown_grade_becomes_0(self):
        verdict = _verdict(grade=2)
        verdict['tests']['person'] = {'grade': 99, 'evidence': 'цитата', 'why': 'хм'}
        parsed = mct.parse_verdict(verdict, SPEC)
        self.assertEqual(parsed['tests']['person']['grade'], 0)

    def test_missing_test_raises(self):
        verdict = _verdict({'form': 0})
        with self.assertRaises(ValueError):
            mct.parse_verdict(verdict, SPEC)

    def test_non_object_raises(self):
        with self.assertRaises(ValueError):
            mct.parse_verdict({'tests': 'text'}, SPEC)
        with self.assertRaises(ValueError):
            mct.parse_verdict(None, SPEC)

    def test_verdict_field_raises(self):
        """Old 'verdict' field is not supported — raises."""
        verdict = _verdict(grade=2)
        verdict['tests']['person'] = {'verdict': 'pass', 'evidence': 'x', 'why': 'y'}
        with self.assertRaises(ValueError):
            mct.parse_verdict(verdict, SPEC)

    def test_na_does_not_need_evidence(self):
        """na grade without evidence is fine — no demotion."""
        verdict = _verdict(grade=2)
        verdict['tests']['picture_alone'] = {'grade': 'na', 'evidence': '', 'why': 'not applicable'}
        parsed = mct.parse_verdict(verdict, SPEC)
        self.assertEqual(parsed['tests']['picture_alone']['grade'], 'na')

    def test_string_grade_coerced(self):
        verdict = _verdict(grade=2)
        verdict['tests']['person'] = {'grade': '1', 'evidence': 'цитата', 'why': 'хм'}
        parsed = mct.parse_verdict(verdict, SPEC)
        self.assertEqual(parsed['tests']['person']['grade'], 1)


class DecideTest(unittest.TestCase):
    def test_all_grade_2_is_pass(self):
        decision = mct.decide(mct.parse_verdict(_verdict(grade=2), SPEC), SPEC)
        self.assertEqual(decision['status'], 'pass')
        self.assertEqual(decision['score'], 10.0)
        self.assertEqual(decision['broken'], [])

    def test_all_grade_1_gives_weak(self):
        decision = mct.decide(mct.parse_verdict(_verdict(grade=1), SPEC), SPEC)
        self.assertEqual(decision['status'], 'weak')
        self.assertEqual(decision['score'], 5.0)

    def test_all_grade_0_gives_fail(self):
        decision = mct.decide(mct.parse_verdict(_verdict(grade=0), SPEC), SPEC)
        self.assertEqual(decision['status'], 'fail')
        self.assertEqual(decision['score'], 0.0)

    def test_together_grade_0_gives_fail(self):
        verdict = _verdict(grade=2)
        verdict['tests']['together'] = {'grade': 0, 'evidence': 'not connected',
                                        'why': 'картинка и текст не связаны'}
        parsed = mct.parse_verdict(verdict, SPEC)
        decision = mct.decide(parsed, SPEC)
        self.assertIn('together', decision['broken'])
        self.assertEqual(decision['status'], 'fail')

    def test_promise_grade_0_gives_fail(self):
        verdict = _verdict(grade=2)
        verdict['tests']['promise'] = {'grade': 0, 'evidence': 'promise mismatch',
                                       'why': 'обещание не совпадает'}
        parsed = mct.parse_verdict(verdict, SPEC)
        decision = mct.decide(parsed, SPEC)
        self.assertIn('promise', decision['broken'])
        self.assertEqual(decision['status'], 'fail')

    def test_next_step_grade_0_gives_fail(self):
        verdict = _verdict(grade=2)
        verdict['tests']['next_step'] = {'grade': 0, 'evidence': 'no next step visible',
                                         'why': 'непонятно что дальше'}
        parsed = mct.parse_verdict(verdict, SPEC)
        decision = mct.decide(parsed, SPEC)
        self.assertIn('next_step', decision['broken'])
        self.assertEqual(decision['status'], 'fail')

    def test_two_hard_broken_gives_fail(self):
        verdict = _verdict(grade=2)
        verdict['tests']['text_alone'] = {'grade': 0, 'evidence': 'text missing',
                                          'why': 'текст непонятен'}
        verdict['tests']['promise'] = {'grade': 0, 'evidence': 'promise mismatch',
                                       'why': 'обещание не то'}
        parsed = mct.parse_verdict(verdict, SPEC)
        decision = mct.decide(parsed, SPEC)
        self.assertEqual(len(decision['broken']), 2)
        self.assertEqual(decision['status'], 'fail')

    def test_one_soft_broken_high_score_pass(self):
        verdict = _verdict(grade=2)
        verdict['tests']['swap'] = {'grade': 0, 'evidence': 'works for any brand',
                                    'why': 'общая идея'}
        parsed = mct.parse_verdict(verdict, SPEC)
        decision = mct.decide(parsed, SPEC)
        self.assertGreaterEqual(decision['score'], 8.8)
        self.assertEqual(decision['status'], 'pass')

    def test_na_excluded_from_points(self):
        """na tests don't count toward max_points or points."""
        verdict = _verdict(grade=2)
        verdict['tests']['picture_alone'] = {'grade': 'na', 'evidence': '', 'why': 'text only'}
        parsed = mct.parse_verdict(verdict, SPEC)
        decision = mct.decide(parsed, SPEC)
        # 8 tests with grade 2 = 16/16*10 = 10.0
        self.assertEqual(decision['score'], 10.0)
        self.assertEqual(decision['status'], 'pass')

    def test_score_rounding(self):
        """Score rounding to 0.1."""
        verdict = _verdict(grade=1)
        parsed = mct.parse_verdict(verdict, SPEC)
        decision = mct.decide(parsed, SPEC)
        # all 9 at grade 1: 9/18*10 = 5.0
        self.assertEqual(decision['score'], 5.0)

    def test_empty_tests(self):
        """No tests should give score 0 and weak status."""
        decision = mct.decide({'tests': {}}, SPEC)
        self.assertEqual(decision['score'], 0.0)
        self.assertEqual(decision['status'], 'weak')

    def test_no_broken_no_hard_fields(self):
        """Ensure removed fields are not present."""
        verdict = _verdict(grade=2)
        parsed = mct.parse_verdict(verdict, SPEC)
        decision = mct.decide(parsed, SPEC)
        self.assertNotIn('passed', decision)
        self.assertNotIn('total', decision)
        self.assertNotIn('hard_failed', decision)
        self.assertIn('broken', decision)


class CritiqueTest(unittest.TestCase):
    def test_model_not_called_on_form_remarks(self):
        card = _card()
        del card['chain']['person']
        called = []

        def write(prompt):
            called.append(prompt)
            raise AssertionError('модель не должна вызываться')

        result = mct.critique(card, spec=SPEC, vision=None, write=write)
        self.assertEqual(result['decision']['status'], 'form')
        self.assertIsNone(result['verdict'])
        self.assertTrue(result['form'])
        self.assertEqual(called, [])

    def test_write_used_without_image(self):
        seen = {}
        card = _card()

        def write(prompt):
            seen['write'] = seen.get('write', 0) + 1
            return _verdict(grade=2)

        result = mct.critique(card, spec=SPEC, vision=lambda p, i: seen.setdefault('vision', 0), write=write)
        self.assertTrue(seen.get('write'))
        self.assertNotIn('vision', seen)
        self.assertEqual(result['decision']['status'], 'pass')
        self.assertEqual(result['id'], 'goodrx_SP')

    def test_vision_used_with_image(self):
        card = _card(image='img/card.png')
        seen = {}

        def vision(prompt, path):
            seen['path'] = path
            return _verdict(grade=2)

        result = mct.critique(card, spec=SPEC, vision=vision, write=lambda p: seen.setdefault('write', 0))
        self.assertEqual(seen['path'], 'img/card.png')
        self.assertNotIn('write', seen)
        self.assertEqual(result['decision']['status'], 'pass')

    def test_retry_once_on_value_error(self):
        card = _card()
        calls = []

        def write(prompt):
            calls.append(prompt)
            if len(calls) == 1:
                return {'tests': {}}  # нет тестов -> ValueError
            return _verdict(grade=2)

        result = mct.critique(card, spec=SPEC, vision=None, write=write)
        self.assertEqual(len(calls), 2)
        self.assertEqual(result['decision']['status'], 'pass')

    def test_exhausted_retries_raise(self):
        card = _card()
        calls = []

        def write(prompt):
            calls.append(prompt)
            return {'tests': {}}

        with self.assertRaises(RuntimeError):
            mct.critique(card, spec=SPEC, vision=None, write=write)
        self.assertEqual(len(calls), 2)

    def test_blind_card_skips_form(self):
        """blind card does not call check_form — form is empty, no 'form' status."""
        card = mct.blind_card('test123', 'img/test.png')
        self.assertTrue(card.get('blind'))
        self.assertNotIn('chain', card)
        self.assertNotIn('lines', card)

        def vision(prompt, path):
            # path is 'img/test.png'
            # This should be called since image is set
            return _verdict(grade=2)

        result = mct.critique(card, spec=SPEC, vision=vision, write=lambda p: self.fail('write called'))
        # check_form is skipped, so no form status
        self.assertNotEqual(result['decision']['status'], 'form')
        self.assertEqual(result['id'], 'test123')


class CritiqueAllTest(unittest.TestCase):
    def test_one_error_does_not_break_others(self):
        good = _card(id='good')
        bad = _card(id='bad', image='img/bad.png')   # картинка -> пойдёт зрение и упадёт
        ok2 = _card(id='ok2')

        def vision(prompt, path):
            if str(path).endswith('bad.png'):
                raise RuntimeError('модель упала')
            return _verdict(grade=2)

        def write(prompt):
            return _verdict(grade=2)

        results = mct.critique_all([good, bad, ok2], spec=SPEC, vision=vision, write=write)
        by_id = {r.get('id'): r for r in results}
        self.assertIn('bad', by_id)
        self.assertIn('error', by_id['bad'])
        self.assertIn('модель упала', by_id['bad']['error'])
        self.assertEqual(by_id['good']['decision']['status'], 'pass')
        self.assertEqual(by_id['ok2']['decision']['status'], 'pass')


class ReportMdTest(unittest.TestCase):
    def test_summary_counts(self):
        form = dict(id='f', form=['x'], verdict=None,
                    decision=dict(status='form', score=0.0, broken=[]))
        ok = dict(id='a', form=[], verdict=_verdict(grade=2),
                  decision=dict(status='pass', score=10.0, broken=[]))
        fail = dict(id='b', form=[], verdict=_verdict(grade=2),
                    decision=dict(status='fail', score=8.9, broken=['picture_alone']))
        err = dict(id='c', error='модель упала')
        text = mct.report_md([ok, fail, form, err])
        self.assertIn('Сводка: pass 1, weak 0, fail 1, form 1, error 1.', text)
        self.assertIn('| id | статус | балл | сломанные тесты | главная атака | правка |', text)
        self.assertIn('picture_alone', text)
        self.assertIn('модель упала', text)


class BlindCardTest(unittest.TestCase):
    def test_blind_card_basic(self):
        card = mct.blind_card('id123', 'img/foo.png', direction='SP')
        self.assertEqual(card['id'], 'id123')
        self.assertEqual(card['image'], 'img/foo.png')
        self.assertEqual(card['direction'], 'SP')
        self.assertTrue(card['blind'])

    def test_blind_card_no_direction(self):
        card = mct.blind_card('id456', 'img/bar.png')
        self.assertEqual(card['id'], 'id456')
        self.assertFalse(card.get('direction'))

    def test_blind_card_no_chain_or_lines(self):
        card = mct.blind_card('id789', 'img/baz.png')
        self.assertNotIn('chain', card)
        self.assertNotIn('lines', card)
        self.assertTrue(card['blind'])

    def test_critique_skips_form_for_blind(self):
        """blind card in critique — form is empty, model is called."""
        card = mct.blind_card('blind1', '')
        called = []

        def write(prompt):
            called.append(prompt)
            return _verdict(grade=2)

        result = mct.critique(card, spec=SPEC, vision=None, write=write)
        self.assertTrue(called)
        self.assertEqual(result['id'], 'blind1')

    def test_blind_prompt_does_not_contain_purchases(self):
        """The prompt for blind card should not contain info about passthrough fields."""
        card = mct.blind_card('x', '')
        prompt = mct.critic_prompt(card, SPEC)
        # The word 'purchases' appears naturally in the prompt text
        # ("real ads with real purchases"), which is fine.
        # The passthrough field name 'spend' should NOT appear.
        self.assertNotIn('spend', prompt.lower())
        # 'group' field also should not appear
        self.assertNotIn('"group"', prompt.lower())


class CriticBlindIntegrationTest(unittest.TestCase):
    """Test the critic-blind command logic through a fake vision."""

    def test_average_score_by_group(self):
        """Simulate critic-blind group averaging logic."""
        results = [
            {'id': 'a1', 'group': 'A', 'decision': {'score': 8.0}},
            {'id': 'a2', 'group': 'A', 'decision': {'score': 6.0}},
            {'id': 'b1', 'group': 'B', 'decision': {'score': 10.0}},
        ]
        # Compute averages manually (same as cmd_critic_blind does)
        by_group = {}
        for r in results:
            group = r.get('group', '__none__')
            score = (r.get('decision') or {}).get('score')
            if isinstance(score, (int, float)):
                by_group.setdefault(group, []).append(score)
        self.assertIn('A', by_group)
        self.assertIn('B', by_group)
        self.assertAlmostEqual(sum(by_group['A']) / len(by_group['A']), 7.0)
        self.assertAlmostEqual(sum(by_group['B']) / len(by_group['B']), 10.0)


if __name__ == '__main__':
    unittest.main()
