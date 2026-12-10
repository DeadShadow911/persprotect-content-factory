# -*- coding: utf-8 -*-
"""Тест предупреждения base_mood_warning при сборке направления (Max 27.1).
Запуск: python -m unittest tests.test_etalon_base_mood
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import etalon  # noqa: E402


class TestBaseMoodWarning(unittest.TestCase):

    def test_cheerful_trouble_text(self):
        """prompt с cheerful, текст про жалобу → предупреждение."""
        prompt = ("A cheerful man in his late sixties with a neat white beard, "
                  "wearing a plaid shirt, with a dry, slightly amused expression")
        texts = ["I blocked number after number"]
        result = etalon.base_mood_warning(prompt, texts)
        self.assertIn('base_mood', result)
        self.assertIn('cheerful', result)

    def test_no_smile(self):
        """no smile перед первым mood-словом → ''."""
        prompt = "A tired, serious man with deep wrinkles, no smile"
        texts = ["I blocked number after number"]
        result = etalon.base_mood_warning(prompt, texts)
        self.assertEqual(result, '')

    def test_not_smiling(self):
        """not smiling перед mood-словом → ''."""
        prompt = "A woman, not smiling, lowers the phone"
        texts = ["The 'bank' called the day my data leaked."]
        result = etalon.base_mood_warning(prompt, texts)
        self.assertEqual(result, '')

    def test_calm_no_pain(self):
        """calm есть, но нет слов про беду → ''."""
        prompt = "A calm sea at dawn"
        texts = ["Cancel anytime."]
        result = etalon.base_mood_warning(prompt, texts)
        self.assertEqual(result, '')

    def test_empty_prompt(self):
        """Пустой промпт → ''."""
        prompt = ""
        texts = ["Spam calls again?"]
        result = etalon.base_mood_warning(prompt, texts)
        self.assertEqual(result, '')

    def test_russian_positive(self):
        """Русское слово улыбающаяся + текст про беду → предупреждение."""
        prompt = "Улыбающаяся женщина на кухне"
        texts = ["A scam text used my full name."]
        result = etalon.base_mood_warning(prompt, texts)
        self.assertIn('base_mood', result)


if __name__ == '__main__':
    unittest.main()