# -*- coding: utf-8 -*-
"""Проверка обещаний карточки моделью по правде о продукте (truth_check).

Использует фейковый run, никогда не ходит в сеть. Настоящее досье — то, что
лежит по умолчанию (FACTORY_DOSSIER или outputs/dossier-v2-2026-11-06/DOSSIER.md).
Если в нём нет таблицы §19, тест промпта (test_prompt_content) пропускается.

Запуск: python -m unittest tests.test_meaning_truth
"""
import copy
import sys
import unittest
from pathlib import Path

FACTORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FACTORY))

import meaning  # noqa: E402
import dossier as DS  # noqa: E402


def card(directions):
    return {'id': 'test_card', 'directions': directions}


def direction(d, geo='WW', lines=None):
    entry = {'d': d, 'geo': geo}
    if lines:
        entry['lines'] = dict(lines)
    return entry


class TruthCheckTest(unittest.TestCase):
    def setUp(self):
        self.prompt_captured = []

    def fake_run(self, prompt, images, **kw):
        self.prompt_captured.append(prompt)
        return self._fake_result

    # --- test 1
    def test_false_verdict_creates_block(self):
        """SP false PR11, LK true → ровно одна находка block truth_false."""
        c = card([
            direction('SP', geo='WW', lines={'hook': 'PersProtect stops spam calls.', 'cta': 'Start'}),
            direction('LK', geo='WW', lines={'hook': 'See which leaks your email is in.', 'cta': 'Check my email'}),
        ])
        self._fake_result = {'json': {'items': [
            {'key': 'SP', 'verdict': 'false', 'pr': 'PR11', 'why': 'PR11 says nothing stops calls outside the US'},
            {'key': 'LK', 'verdict': 'true', 'pr': '', 'why': 'Email check exists'},
        ]}}
        findings = meaning.truth_check(c, run=self.fake_run)
        self.assertEqual(len(findings), 1)
        f = findings[0]
        self.assertEqual(f['level'], 'block')
        self.assertEqual(f['rule'], 'truth_false')
        self.assertEqual(f['where'], 'SP.lines')
        self.assertIn('PR11', f['text'])

    # --- test 2
    def test_unchecked_item_gets_warn(self):
        """Фейк отвечает только по LK → SP получает truth_unchecked warn."""
        c = card([
            direction('SP', geo='WW', lines={'hook': 'PersProtect stops spam calls.', 'cta': 'Start'}),
            direction('LK', geo='WW', lines={'hook': 'See which leaks your email is in.', 'cta': 'Check my email'}),
        ])
        self._fake_result = {'json': {'items': [
            {'key': 'LK', 'verdict': 'true', 'pr': '', 'why': 'Email check exists'},
        ]}}
        findings = meaning.truth_check(c, run=self.fake_run)
        self.assertEqual(len(findings), 1)
        f = findings[0]
        self.assertEqual(f['level'], 'warn')
        self.assertEqual(f['rule'], 'truth_unchecked')
        self.assertIn('SP', f['text'])

    # --- test 3
    def test_hedge_verdict_creates_warn(self):
        """verdict hedge → truth_hedge warn."""
        c = card([
            direction('SP', geo='WW', lines={'hook': 'We remove your data.', 'cta': 'Start'}),
        ])
        self._fake_result = {'json': {'items': [
            {'key': 'SP', 'verdict': 'hedge', 'pr': 'PR02', 'why': 'Removal is requests, not result'},
        ]}}
        findings = meaning.truth_check(c, run=self.fake_run)
        self.assertEqual(len(findings), 1)
        f = findings[0]
        self.assertEqual(f['level'], 'warn')
        self.assertEqual(f['rule'], 'truth_hedge')

    # --- test 4
    def test_prompt_content(self):
        """Промпт содержит ключевые разделы и фиксированные правила."""
        if not DS.promises():
            self.skipTest('досье без таблицы §19 (первая версия) — проверка промпта '
                          'требует реальной таблицы обещаний')
        c = card([
            direction('SP', geo='WW', lines={'hook': 'PersProtect stops spam calls.', 'cta': 'Start'}),
        ])
        self._fake_result = {'json': {'items': [{'key': 'SP', 'verdict': 'true', 'pr': '', 'why': ''}]}}
        meaning.truth_check(c, run=self.fake_run)
        prompt = self.prompt_captured[0]
        self.assertIn('## Promise table', prompt)
        self.assertIn('PR01', prompt)
        self.assertIn('## Items', prompt)
        self.assertIn('[SP] geo=WW: PersProtect stops spam calls. / Start', prompt)
        self.assertIn('nothing stops or blocks calls or texts', prompt)

    # --- test 5
    def test_card_unchanged(self):
        """Карточка не меняется после truth_check."""
        original = card([
            direction('SP', geo='WW', lines={'hook': 'PersProtect stops spam calls.', 'cta': 'Start'}),
        ])
        c = copy.deepcopy(original)
        self._fake_result = {'json': {'items': [{'key': 'SP', 'verdict': 'true', 'pr': '', 'why': ''}]}}
        meaning.truth_check(c, run=self.fake_run)
        self.assertEqual(c, original)

    # --- test 6
    def test_no_directions_returns_empty(self):
        """Без направлений → [], фейк не вызывается."""
        c = card([])
        called = []

        def never_run(prompt, images, **kw):
            called.append(True)
            return {'json': {'items': []}}

        findings = meaning.truth_check(c, run=never_run)
        self.assertEqual(findings, [])
        self.assertEqual(called, [])


if __name__ == '__main__':
    unittest.main()