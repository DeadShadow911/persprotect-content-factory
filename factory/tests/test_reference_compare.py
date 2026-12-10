# -*- coding: utf-8 -*-
"""Fidelity and variety checks of reference_compare (BRIEF-55D)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from factory import core
from factory import reference_compare as RC

HERE = Path(__file__).resolve().parents[1]


def card(*, medium='photo', structure='band_top', native_feel='organic_post', shot_size='medium',
         angle='eye_level', device_look='phone_candid', present=True, typography=None, zones=None):
    return {'what_it_is': {'medium': medium, 'looks_like': 'a scene', 'native_feel': native_feel},
            'layout': {'structure': structure, 'focal_point': {'x': 50, 'y': 40, 'what': ''},
                       'zones': zones if zones is not None else [{'role': 'headline', 'box': [5, 5, 95, 25], 'what': ''},
                                                                 {'role': 'hero', 'box': [5, 30, 95, 95], 'what': ''},
                                                                 {'role': 'background', 'box': [0, 0, 100, 100], 'what': ''}]},
            'subject': {'present': present},
            'camera': {'shot_size': shot_size, 'angle': angle, 'device_look': device_look},
            'typography': typography if typography is not None else [{'role': 'headline', 'text': 'LEAK',
                                                                      'size_pct': 14, 'box': [5, 5, 95, 25]}]}


def rec(rid, *, card_data=None, palette=None, dhash='0000000000000000', ocr=()):
    return {'id': rid, 'media': 'image', 'card': card_data if card_data is not None else card(),
            'measured': {'palette': palette if palette is not None else [{'hex': '#ff0000', 'share': 1.0}],
                         'dhash': dhash},
            'ocr_lines': list(ocr)}


class PureTests(unittest.TestCase):
    def test_palette_similarity(self):
        red = [{'hex': '#ff0000', 'share': 1.0}]
        self.assertAlmostEqual(RC.palette_similarity(red, red), 1.0)
        self.assertEqual(RC.palette_similarity([], red), 0.0)
        self.assertEqual(RC.palette_similarity(red, []), 0.0)
        green = [{'hex': '#00ff00', 'share': 1.0}]
        self.assertAlmostEqual(RC.palette_similarity(red, green), 0.0)
        near = [{'hex': '#fe0000', 'share': 1.0}]
        self.assertGreater(RC.palette_similarity(red, near), 0.9)

    def test_palette_similarity_weights_by_share(self):
        a = [{'hex': '#ff0000', 'share': 9.0}, {'hex': '#00ff00', 'share': 1.0}]
        b = [{'hex': '#ff0000', 'share': 1.0}]
        self.assertGreater(RC.palette_similarity(a, b), 0.8)

    def test_iou(self):
        self.assertAlmostEqual(RC.iou([0, 0, 10, 10], [0, 0, 10, 10]), 1.0)
        self.assertEqual(RC.iou([0, 0, 10, 10], [20, 20, 30, 30]), 0.0)
        self.assertAlmostEqual(RC.iou([0, 0, 10, 10], [5, 0, 15, 10]), 1 / 3)

    def test_zone_match(self):
        rows = [{'role': 'headline', 'box': [0, 0, 50, 10]}, {'role': 'background', 'box': [0, 0, 100, 100]}]
        same = [{'role': 'headline', 'box': [0, 0, 50, 10]}]
        self.assertAlmostEqual(RC.zone_match(rows, same), 1.0)
        self.assertEqual(RC.zone_match(rows, []), 0.0)
        self.assertIsNone(RC.zone_match([{'role': 'background', 'box': [0, 0, 100, 100]}], same))

    def test_copied_words_and_brands(self):
        ref = rec('a' * 16, card_data=card(typography=[{'role': 'headline', 'text': 'STOP THE LEAK NOW', 'size_pct': 14},
                                                        {'role': 'logo', 'text': 'ACMECOVE', 'size_pct': 3}]),
                  ocr=['STOP THE LEAK NOW'])
        new_card = card(typography=[{'role': 'headline', 'text': 'Stop the leak now!', 'size_pct': 14}])
        hits = RC.copied(ref, ['stop the leak now', 'ACMECOVE'], new_card, ['ACMECOVE'])
        self.assertEqual(hits['words'], ['stop the leak now'])
        self.assertEqual(hits['brands'], ['acmecove'])
        allowed = RC.copied(ref, ['stop the leak now', 'ACMECOVE'], new_card, ['ACMECOVE'],
                            allowed=['STOP THE LEAK NOW'])
        self.assertEqual(allowed['words'], [])


class CompareTests(unittest.TestCase):
    def test_identical_cards_score_100_and_are_blocked_by_near_copy(self):
        result = RC.compare(rec('a' * 16), rec('b' * 16))
        self.assertEqual(result['score'], 100)
        self.assertEqual(result['level'], 'blocked')
        self.assertIn('near_copy', result['blockers'])
        self.assertEqual(result['dhash_distance'], 0)
        self.assertEqual(result['note'], 'Это техническая сверка, не одобрение.')
        self.assertTrue(result['differences_ru'])

    def test_different_dhash_gives_close(self):
        result = RC.compare(rec('a' * 16), rec('b' * 16, dhash='ffffffffffffffff'))
        self.assertEqual(result['score'], 100)
        self.assertEqual(result['level'], 'close')
        self.assertEqual(result['blockers'], [])

    def test_changed_medium_and_structure_lowers_the_score_by_30(self):
        new = rec('b' * 16, card_data=card(medium='phone_screenshot', structure='grid'),
                  dhash='ffffffffffffffff')
        result = RC.compare(rec('a' * 16), new)
        self.assertEqual(result['score'], 70)
        self.assertEqual(result['level'], 'close')
        self.assertIn('Вид другой: в референсе photo, здесь phone_screenshot.', result['differences_ru'])
        self.assertIn('Композиция другая.', result['differences_ru'])

    def test_copied_phrase_and_brand_are_blockers(self):
        ref = rec('a' * 16, card_data=card(typography=[{'role': 'headline', 'text': 'STOP THE LEAK NOW', 'size_pct': 14},
                                                       {'role': 'logo', 'text': 'ACMECOVE', 'size_pct': 3}]))
        new = rec('b' * 16, card_data=card(typography=[{'role': 'headline', 'text': 'STOP THE LEAK NOW', 'size_pct': 14}]),
                  dhash='ffffffffffffffff', ocr=['ACMECOVE'])
        result = RC.compare(ref, new, brands=('ACMECOVE',))
        self.assertIn('copied_words', result['blockers'])
        self.assertIn('copied_brand', result['blockers'])
        self.assertEqual(result['level'], 'blocked')
        self.assertIn('Слова из референса скопированы.', result['differences_ru'])

    def test_expected_text_found_or_missing(self):
        new = rec('b' * 16, dhash='ffffffffffffffff', ocr=['Check your email'])
        found = RC.compare(rec('a' * 16), new, expected=('Check your email',))
        self.assertNotIn('missing_text', found['blockers'])
        missing = RC.compare(rec('a' * 16), new, expected=('Check your phone number',))
        self.assertIn('missing_text', missing['blockers'])
        self.assertIn('Ожидаемый текст не найден.', missing['differences_ru'])

    def test_expected_words_in_any_order_count_as_found(self):
        new = rec('b' * 16, dhash='ffffffffffffffff', ocr=['email your check today'])
        result = RC.compare(rec('a' * 16), new, expected=('Check your email',))
        self.assertNotIn('missing_text', result['blockers'])

    def test_copied_brand_sentence_wording(self):
        ref = rec('a' * 16, card_data=card(typography=[{'role': 'logo', 'text': 'ACMECOVE', 'size_pct': 3}]))
        new = rec('b' * 16, dhash='ffffffffffffffff', ocr=['ACMECOVE'])
        result = RC.compare(ref, new, brands=('ACMECOVE',))
        self.assertIn('copied_brand', result['blockers'])
        self.assertIn('На картинке виден чужой бренд.', result['differences_ru'])

    def test_none_parts_are_excluded_from_the_weights(self):
        ref = rec('a' * 16, card_data=card(shot_size='none', angle='none', device_look='none'))
        result = RC.compare(ref, rec('b' * 16, dhash='ffffffffffffffff'))
        self.assertIsNone(result['parts']['shot_size'])
        self.assertIsNone(result['parts']['angle'])
        self.assertIsNone(result['parts']['device_look'])
        self.assertEqual(result['score'], 100)

    def test_palette_and_zone_failures_are_named(self):
        new = rec('b' * 16, palette=[{'hex': '#0000ff', 'share': 1.0}], dhash='ffffffffffffffff',
                  card_data=card(zones=[{'role': 'headline', 'box': [60, 80, 99, 99], 'what': ''}]))
        result = RC.compare(rec('a' * 16), new)
        self.assertLess(result['parts']['palette'], 0.6)
        self.assertLess(result['parts']['zones'], 0.4)
        self.assertIn('Цвета ушли от референса.', result['differences_ru'])
        self.assertIn('Области не совпали.', result['differences_ru'])

    def test_different_subject_is_a_failed_part(self):
        result = RC.compare(rec('a' * 16), rec('b' * 16, card_data=card(present=False), dhash='ffffffffffffffff'))
        self.assertEqual(result['parts']['subject'], 0)
        self.assertIn('Герой другой.', result['differences_ru'])


class IOTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(self.tmp.cleanup)
        self.state = Path(self.tmp.name) / 'state'

    def test_compare_files_writes_one_report(self):
        ref = rec('a' * 16)
        ref['source'] = 'competitor:Guardio:x'
        core.write_json(self.state / 'reference' / 'cards' / (ref['id'] + '.json'), ref)
        new = rec('b' * 16, dhash='ffffffffffffffff', ocr=['Check your email'])
        with patch.object(RC.reference, 'analyze_image', return_value=new):
            result = RC.compare_files(ref['id'], Path(self.tmp.name) / 'new.png', state=self.state,
                                      expected=['Check your email'])
        self.assertEqual(result['new_id'], 'b' * 16)
        self.assertEqual(result['level'], 'close')
        written = core.read_json(self.state / 'reference' / 'compare' / ('%s__%s.json' % (ref['id'], new['id'])))
        self.assertEqual(written['score'], result['score'])

    def test_compare_files_refuses_a_video_card(self):
        ref = rec('a' * 16)
        ref['media'] = 'video'
        core.write_json(self.state / 'reference' / 'cards' / (ref['id'] + '.json'), ref)
        with self.assertRaises(ValueError):
            RC.compare_files(ref['id'], Path(self.tmp.name) / 'new.png', state=self.state)

    def test_compare_batch_lists_missing_images(self):
        bdir = Path(self.tmp.name) / 'batch'
        core.write_json(bdir / 'batch.json', {'batch_id': 'B', 'mode': 'reference_copy',
                                              'items': [{'id': 'AIF_001_v1_1x1', 'reference_card': {'id': 'a' * 16}}]})
        rows = RC.compare_batch(bdir, state=self.state)
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]['missing'])
        self.assertIn('image not found', rows[0]['reason'])

    def test_compare_files_reports_the_cost_it_spent(self):
        ref = rec('a' * 16)
        ref['source'] = 'competitor:Guardio:x'
        core.write_json(self.state / 'reference' / 'cards' / (ref['id'] + '.json'), ref)
        new = rec('b' * 16, dhash='ffffffffffffffff')
        new['vision'] = {'cost': 0.007}
        with patch.object(RC.reference, 'analyze_image', return_value=new):
            result = RC.compare_files(ref['id'], Path(self.tmp.name) / 'new.png', state=self.state)
        self.assertAlmostEqual(result['spent'], 0.007)

    def test_compare_files_repeat_costs_zero(self):
        ref = rec('a' * 16)
        ref['source'] = 'competitor:Guardio:x'
        core.write_json(self.state / 'reference' / 'cards' / (ref['id'] + '.json'), ref)
        core.write_json(self.state / 'reference' / 'cards' / ('b' * 16 + '.json'), rec('b' * 16))
        new = rec('b' * 16, dhash='ffffffffffffffff')
        new['vision'] = {'cost': 0.007}
        with patch.object(RC.reference, 'analyze_image', return_value=new):
            result = RC.compare_files(ref['id'], Path(self.tmp.name) / 'new.png', state=self.state)
        self.assertEqual(result['spent'], 0.0)

    def test_compare_batch_shares_one_budget_and_lists_skipped(self):
        bdir = Path(self.tmp.name) / 'batch'
        ref_ids = ['a' * 16, 'b' * 16]
        for rid in ref_ids:
            ref = rec(rid)
            ref['source'] = 'competitor:Guardio:x'
            core.write_json(self.state / 'reference' / 'cards' / (rid + '.json'), ref)
        items = []
        (bdir / 'img').mkdir(parents=True)
        for i, rid in enumerate(ref_ids):
            item_id = 'AIF_%03d_v1_1x1' % i
            (bdir / 'img' / (item_id + '.png')).write_text('x', encoding='utf-8')
            items.append({'id': item_id, 'reference_card': {'id': rid}})
        core.write_json(bdir / 'batch.json', {'batch_id': 'B', 'mode': 'reference_copy', 'items': items})
        calls = []

        def fake(image, **kwargs):
            calls.append(image)
            new = rec('c' * 16, dhash='ffffffffffffffff')
            new['vision'] = {'cost': 0.6}
            return new

        with patch.object(RC.reference, 'analyze_image', side_effect=fake):
            rows = RC.compare_batch(bdir, state=self.state, max_cost=0.5)
        self.assertEqual(len(calls), 1)
        self.assertEqual(len(rows), 2)
        self.assertTrue(rows[1]['skipped'])
        self.assertEqual(rows[1]['item_id'], items[1]['id'])


def fake_measure(gray, palette, dhash):
    return {'gray': bytes(gray), 'palette': palette, 'dhash': dhash}


RED = [{'hex': '#ff0000', 'share': 1.0}]
GREEN = [{'hex': '#00ff00', 'share': 1.0}]


class VarietyTests(unittest.TestCase):
    def measure(self, path):
        return {'a.png': fake_measure(range(256), RED, '0000000000000000'),
                'b.png': fake_measure(range(256), RED, '0000000000000000'),
                'c.png': fake_measure([255 - v for v in range(256)], GREEN, 'ffffffffffffffff')}[Path(path).name]

    def test_two_of_three_are_one_group(self):
        result = RC.variety(['a.png', 'b.png', 'c.png'], measure=self.measure)
        self.assertEqual(result['images'], 3)
        self.assertEqual(result['distinct'], 2)
        self.assertEqual(len(result['groups']), 1)
        self.assertEqual(sorted(result['groups'][0]), ['a.png', 'b.png'])
        self.assertEqual(result['note_ru'], 'Из 3 картинок разных по виду 2.')
        self.assertEqual(result['share_distinct'], 0.667)
        self.assertEqual(result['closest'][0]['similarity'], 1.0)

    def test_threshold_is_respected(self):
        result = RC.variety(['a.png', 'b.png', 'c.png'], threshold=1.1, measure=self.measure)
        self.assertEqual(result['distinct'], 3)
        self.assertEqual(result['groups'], [])

    def test_pair_similarity_components(self):
        a = fake_measure(range(256), RED, '0000000000000000')
        b = fake_measure(range(256), RED, '0000000000000000')
        c = fake_measure([255 - v for v in range(256)], GREEN, 'ffffffffffffffff')
        self.assertAlmostEqual(RC.pair_similarity(a, b), 1.0)
        self.assertAlmostEqual(RC.pair_similarity(a, c), 0.0)


if __name__ == '__main__':
    unittest.main()
