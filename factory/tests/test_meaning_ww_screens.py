# -*- coding: utf-8 -*-
"""Проверка мировых первых экранов (first_screen_ww) для не-US аудитории.

Запуск: python -m unittest tests.test_meaning_ww_screens -v
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

FACTORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FACTORY))

import meaning as M  # noqa: E402
import dossier  # noqa: E402

_CACHES = (dossier._text, dossier._angles, dossier._formats, dossier._metaphors,
           dossier._personas, dossier._themes, dossier._promises, dossier._passports,
           dossier._bundles)


def clear_dossier_caches():
    for cache in _CACHES:
        cache.cache_clear()


class TestWwScreens(unittest.TestCase):
    """_render_first_screens с гео."""

    maxDiff = None

    def setUp(self):
        clear_dossier_caches()

    def tearDown(self):
        clear_dossier_caches()

    # ----------------------------------------------------------------
    # 1. US/empty unchanged
    def test_us_and_empty_identical(self):
        root = M._root(None)
        us = M._render_first_screens(root, 'US')
        empty = M._render_first_screens(root, '')
        none = M._render_first_screens(root, None)  # geo=None treated as empty
        no_geo = M._render_first_screens(root)
        self.assertEqual(us, empty)
        self.assertEqual(empty, none)
        self.assertEqual(none, no_geo)

    def test_us_contains_us_answer(self):
        root = M._root(None)
        text = M._render_first_screens(root, 'US')
        self.assertIn('SP: вопрос', text)
        self.assertIn('ответ «The calls just won\'t stop»', text)  # US first_screen

    # ----------------------------------------------------------------
    # 2. WW contains worldwide quiz info
    def test_ww_contains_worldwide_elements(self):
        root = M._root(None)
        text = M._render_first_screens(root, 'WW')
        self.assertIn('Worldwide quiz /q/spam-wwa', text)
        self.assertIn('SP: ответ «The calls just won\'t stop»', text)
        self.assertIn('LK: ответ «My number leaked somewhere»', text)
        self.assertIn('ID: worldwide quiz has no answer for this', text)
        self.assertIn('Outside the US the only quiz is /q/spam-wwa', text)

    def test_ww_does_not_contain_us_sc_answer(self):
        """WW output should NOT contain the US SC answer «I almost fell for one»."""
        root = M._root(None)
        text = M._render_first_screens(root, 'WW')
        self.assertNotIn('I almost fell for one', text)

    # ----------------------------------------------------------------
    # 3. GB same as WW; ['US'] same as US
    def test_gb_same_as_ww(self):
        root = M._root(None)
        ww = M._render_first_screens(root, 'WW')
        gb = M._render_first_screens(root, 'GB')
        self.assertEqual(ww, gb)

    def test_us_list_same_as_us(self):
        root = M._root(None)
        us = M._render_first_screens(root, 'US')
        us_list = M._render_first_screens(root, ['US'])
        self.assertEqual(us, us_list)

    # ----------------------------------------------------------------
    # 4. Without first_screen_ww key -> WW output equals US output
    def test_no_ww_key_falls_back(self):
        tmp = Path(tempfile.mkdtemp(prefix='meaning-ww-'))
        try:
            presets = tmp / 'presets'
            presets.mkdir(parents=True, exist_ok=True)
            # Copy the real product_language.json but delete first_screen_ww
            real_path = M._root(None) / 'presets' / 'product_language.json'
            lang = json.loads(real_path.read_text(encoding='utf-8'))
            lang.pop('first_screen_ww', None)
            (presets / 'product_language.json').write_text(
                json.dumps(lang, ensure_ascii=False, indent=1) + '\n',
                encoding='utf-8', newline='\n')
            # Also need meaning_cards.json et al for load() — copy empty stubs
            for fname in ('meaning_cards.json', 'meaning_cases.json',
                          'meaning_defects.json', 'meaning_decisions.json'):
                stub = {'schema': 'x', fname.replace('meaning_', '').replace('.json', ''): []}
                (presets / fname).write_text(
                    json.dumps(stub, ensure_ascii=False, indent=1) + '\n',
                    encoding='utf-8', newline='\n')
            us_text = M._render_first_screens(tmp, 'US')
            ww_text = M._render_first_screens(tmp, 'WW')
            self.assertEqual(us_text, ww_text)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    # ----------------------------------------------------------------
    # 5. draft_prompt with geo='WW' contains the worldwide quiz line
    def test_draft_prompt_ww_contains_worldwide(self):
        try:
            data = M.load(None)
        except (OSError, ValueError):
            data = {'cards': [], 'cases': [], 'defects': {}, 'decisions': []}
        prompt_ww = M.draft_prompt(data, 'ref text', geo='WW')
        self.assertIn('Worldwide quiz /q/spam-wwa', prompt_ww)

    def test_draft_prompt_no_geo_does_not_contain_worldwide(self):
        try:
            data = M.load(None)
        except (OSError, ValueError):
            data = {'cards': [], 'cases': [], 'defects': {}, 'decisions': []}
        prompt = M.draft_prompt(data, 'ref text')
        self.assertNotIn('Worldwide quiz /q/spam-wwa', prompt)
        prompt_empty = M.draft_prompt(data, 'ref text', geo='')
        self.assertNotIn('Worldwide quiz /q/spam-wwa', prompt_empty)


if __name__ == '__main__':
    unittest.main()