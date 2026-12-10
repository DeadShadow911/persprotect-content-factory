# -*- coding: utf-8 -*-
"""Поведенческие тесты урока 17: пост с длинным текстом от первого лица (волна 57). Без сети и без браузера."""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import longread as L  # noqa: E402


def row(pid='A', **change):
    r = deepcopy(L.post(pid))
    r.update(change)
    return r


class Lesson17(unittest.TestCase):

    # ------------------------------------------------------------------ lesson rules U17.1–U17.12

    def test_l17_1_post_not_banner(self):
        got = L.preview_html('A')
        self.assertIn('Sponsored', got)
        self.assertIn('data:image/png;base64,', got)

    def test_l17_2_long_first_person(self):
        got = L.check(row(text=L.post('A')['text'].replace('I ', 'We ').replace("I've", "We've").replace('my ', 'our ').replace('My ', 'Our ')))
        self.assertTrue(any('first person' in p for p in got))
        self.assertEqual(L.check(L.post('A')), [])

    def test_l17_3_reader_recognises_self(self):
        got = L.check(row(beats={'hook': [0], 'scene': [1], 'tried': [2], 'thought': [3], 'turn': [4], 'proof': [5], 'how': [6], 'cta': [7]}))
        self.assertTrue(any(p.startswith('beats must be exactly') for p in got))

    def test_l17_4_one_step_at_the_end(self):
        paras = L.paragraphs(L.post('A')['text'])
        paras[2] = paras[2] + ' Take the quiz now.'
        got = L.check(row(text='\n\n'.join(paras)))
        self.assertTrue(any('exactly one CTA' in p for p in got))

    def test_l17_5_caption_beats(self):
        got = L.catalogue()
        self.assertEqual(got['beats'], ['hook', 'scene', 'thought', 'tried', 'turn', 'proof', 'how', 'cta'])

    def test_l17_6_mobile_paragraphs(self):
        paras = L.paragraphs(L.post('B')['text'])
        got = L.check(row('B', text=' '.join(paras[:3]) + '\n\n' + '\n\n'.join(paras[3:]),
                          beats={'hook': [0], 'scene': [0], 'thought': [0], 'tried': [1], 'turn': [2], 'proof': [3], 'how': [4], 'cta': [5]}))
        self.assertTrue(any('too long for a phone' in p or 'beats must' in p for p in got))

    def test_l17_7_credibility_over_hype(self):
        got = L.check(row(text=L.post('C')['text'].replace('A short quiz first.', 'A guaranteed miracle fix overnight.')))
        self.assertTrue(any(p.startswith('banned words') for p in got))

    def test_l17_8_personas(self):
        got = L.distinct(L.posts())
        self.assertTrue(all(p['persona'] for p in got))

    def test_l17_9_variants_not_rewrites(self):
        got = L.distinct(L.posts())
        self.assertTrue(all(p['ok'] for p in got))

    def test_l17_10_image_prompt(self):
        got = L.post('B')
        self.assertIn('no text', got['image_prompt'].lower())

    def test_l17_11_english_only(self):
        got = L.post('C')['text']
        self.assertTrue(all(ord(ch) < 0x400 for ch in got))

    def test_l17_12_one_intake(self):
        got = L.catalogue()
        self.assertIn('page', got)

    # ------------------------------------------------------------------ factory rules F17.13–F17.17

    def test_l17_13_brand_page_not_a_fake_person(self):
        got = L.preview_html('C')
        self.assertIn('>PersProtect<', got)

    def test_l17_14_product_steps_from_the_description(self):
        text = L.post('A')['text'].replace('as your authorized agent in the US', 'for you')
        got = L.check(row(text=text))
        self.assertTrue(any('how it works must use the product description' in p for p in got))

    def test_l17_15_no_invented_numbers_in_proof(self):
        text = L.post('A')['text'].replace('Before, I chased numbers', 'Before, I got 14 calls a day and chased numbers')
        got = L.check(row(text=text))
        self.assertTrue(any(p.startswith('numbers in the proof') for p in got))

    def test_l17_16_draft_until_max(self):
        with self.assertRaises(ValueError):
            L.approve('A', 'claude-agent', 'the agent approves itself')
        got = L.post('A')
        self.assertEqual(got['status'], 'draft')

    def test_l17_17_approved_text_free_photo(self):
        from callout import plate
        got = plate(L.catalogue()['plates']['A'])
        self.assertTrue(got['text_free'] and got['ok_sha'])

    # ------------------------------------------------------------------ guards

    def test_dossier_lint_per_sentence(self):
        text = L.post('B')['text'].replace('Spreadsheets for every big purchase', 'Spreadsheets for car insurance')
        got = L.check(row('B', text=text))
        self.assertTrue(any('forbidden_words' in p for p in got))


if __name__ == '__main__':
    unittest.main()
