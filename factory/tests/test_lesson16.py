# -*- coding: utf-8 -*-
"""Поведенческие тесты урока 16: анимационная история с маскотом (волна 57). Без сети: аниматик (голос Microsoft) проверяется живьём."""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import mascot_story as M  # noqa: E402


def row(sid='A', **change):
    r = deepcopy(M.script(sid))
    r.update(change)
    return r


class Lesson16(unittest.TestCase):

    # ------------------------------------------------------------------ lesson rules U16.1–U16.12

    def test_l16_1_mascot_not_people(self):
        got = M.storyboard('A', allow_draft=True)
        self.assertTrue(all('mascot' in c['prompt'] for c in got['clips']))
        self.assertFalse(any('actor' in c['prompt'].lower() or 'talking head' in c['prompt'].lower() for c in got['clips']))

    def test_l16_2_three_roles_in_frame(self):
        got = M.storyboard('B', allow_draft=True)
        b = M.belief('nothing_to_steal')
        prompts = ' '.join(c['prompt'] for c in got['clips'])
        self.assertIn(b['me'], prompts)
        self.assertIn(b['antagonist'], prompts)
        self.assertIn(b['allegory'], prompts)

    def test_l16_3_six_beats_in_order(self):
        bad = row(beats={'loop': [0, 1], 'belief': [2], 'insight': [3, 4, 5, 6, 7, 8], 'discovery': [9, 10, 11], 'new_state': [12], 'cta': [13]})
        got = M.check(bad)
        self.assertTrue(any(p.startswith('beats must be exactly') for p in got))
        self.assertEqual(M.check(M.script('A')), [])

    def test_l16_4_minimal_input(self):
        got = M.catalogue()
        self.assertEqual(len(got['beliefs']), 3)

    def test_l16_5_three_different_versions(self):
        got = M.distinct(M.scripts())
        self.assertEqual(len(got), 3)
        self.assertTrue(all(p['ok'] for p in got))

    def test_l16_6_plain_language(self):
        got = M.check(row(text=M.script('A')['text'].replace('A short check showed me', 'You should take this therapy and the check showed me')))
        self.assertTrue(any(p.startswith('clinical language') for p in got))
        self.assertTrue(any(p.startswith('advice language') for p in got))

    def test_l16_7_words_format_and_soft_cta(self):
        got = M.check(row(text=M.script('A')['text'] + ' Act now!'))
        self.assertTrue(any('exclamation' in p for p in got))
        self.assertTrue(any(p.startswith('beats must cover') or 'CTA' in p for p in got))

    def test_l16_8_self_checks_product_as_lens(self):
        text = M.script('A')['text'].replace("It didn't fix anything.", 'It fixed everything.')
        got = M.check(row(text=text))
        self.assertTrue(any('the product is a fix' in p for p in got))

    def test_l16_9_quality_bar(self):
        got = M.distinct([M.script('A'), row('A', id='A2', belief='my_fault', mode='realization', lens='shame')])
        self.assertFalse(got[0]['ok'])          # the same words cannot pass as a different version

    def test_l16_10_character_sheet(self):
        got = M.storyboard('C', allow_draft=True)
        self.assertIn('Character reference sheet', got['character_sheet_prompt'])

    def test_l16_11_video_prompts_by_model(self):
        got = M.storyboard('A', model='seedance_2_5', allow_draft=True)
        self.assertTrue(all(c['seconds'] <= 15 for c in got['clips']))
        self.assertTrue(all('No text' in c['prompt'] for c in got['clips']))

    def test_l16_12_reasoning_model_note(self):
        got = M.catalogue()
        self.assertIn('minimax_h3', got['video']['models'])

    # ------------------------------------------------------------------ factory rules F16.13–F16.17

    def test_l16_13_beliefs_from_dossier(self):
        got = M.belief_source_ok('block_it')
        self.assertTrue(got)
        self.assertTrue(all(M.belief_source_ok(b['id']) for b in M.catalogue()['beliefs']))

    def test_l16_14_draft_until_max(self):
        with self.assertRaises(ValueError):
            M.storyboard('A')
        with self.assertRaises(ValueError):
            M.approve('A', 'claude-agent', 'approved by the agent itself')
        got = M.approved_text(M.script('A'))
        self.assertFalse(got)

    def test_l16_15_storyboard_without_sound(self):
        got = M.storyboard('A', allow_draft=True)
        captions = ' '.join(s['caption'] for s in got['scenes'])
        self.assertEqual(captions, ' '.join(M.sentences(M.script('A')['text'])))
        self.assertTrue(all(c['seconds'] <= 10 for c in got['clips']))

    def test_l16_16_free_animatic_cards(self):
        got = M.scene_page(dict(beat='insight', caption='A short check showed me where my email appeared.', seconds=4))
        html = got.html()
        self.assertEqual(html.count('data-text='), 1)
        self.assertIn('<circle', html)

    def test_l16_17_clips_only_by_go(self):
        got = M.storyboard('A', model='kling3_0', allow_draft=True)
        self.assertFalse(got['sends'])
        self.assertEqual(got['credits_estimate'], got['seconds'] * 2)

    # ------------------------------------------------------------------ guards

    def test_free_in_the_cta_sentence_only(self):
        text = M.script('A')['text'].replace('My name and my phone sat on sites that sell them', 'My free phone number sat on sites that sell them')
        got = M.check(row(text=text))
        self.assertTrue(any('free_scope' in p for p in got))


if __name__ == '__main__':
    unittest.main()
