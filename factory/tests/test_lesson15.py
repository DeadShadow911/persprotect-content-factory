# -*- coding: utf-8 -*-
"""Поведенческие тесты урока 15: обращение к сегменту (callout) на одобренных фото (волна 57). Без сети и без браузера."""
from __future__ import annotations

from copy import deepcopy
import hashlib
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import callout  # noqa: E402


def png_bytes(w, h):
    raw = b''.join(b'\x00' + bytes((200, 200, 200)) * w for _ in range(h))

    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw))
            + chunk(b'IEND', b''))


def with_hook(v, slot, hid):
    v = deepcopy(v)
    h = callout.bank().get(hid) or next(x for x in __import__('json').load(open(ROOT / 'presets/hooks.json', encoding='utf-8')) if x['id'] == hid)
    v[slot] = dict(text=h['text'], source='hook:' + hid)
    v['structure'] = callout.structure_of(v['callout']['text'])
    return v


class Lesson15(unittest.TestCase):

    # ------------------------------------------------------------------ lesson rules U15.1–U15.12

    def test_l15_1_callout_is_the_main_element(self):
        got = callout.variants(4)
        for v in got['variants']:
            self.assertEqual(callout.copy_of(v)['hook'], v['callout']['text'])
            self.assertIsNotNone(v['structure'])

    def test_l15_2_four_parts_varied_separately(self):
        got = callout.variants(4)
        self.assertGreaterEqual(len({v['core']['text'] for v in got['variants']}), 4)
        self.assertGreaterEqual(len({v['plate']['art_id'] for v in got['variants']}), 4)

    def test_l15_3_three_kinds_of_background(self):
        got = callout.catalogue()
        kinds = {callout.plate(c['plate'])['kind'] for c in got['candidates']}
        self.assertTrue({'surface', 'background', 'hero'} <= kinds)

    def test_l15_4_reference_prompts(self):
        got = callout.prompt(callout.variant('CO2'))
        self.assertIn('TEXT ON IMAGE — VERBATIM', got)

    def test_l15_5_four_callout_structures(self):
        got = callout.structure_of('Calling all neighbors')
        self.assertEqual(got, 'B')
        self.assertFalse(callout.catalogue()['structures'][got]['usable'])
        self.assertEqual(callout.structure_of("We're looking for people who've kept one number for decades"), 'A')
        self.assertEqual(callout.structure_of('To the one who protects everyone else'), 'C')
        self.assertEqual(callout.structure_of('Wanted: people tired of screening calls'), 'D')

    def test_l15_6_four_roles_each_different(self):
        got = callout.variants(4)
        self.assertEqual(got['roles'], ['A', 'B', 'C', 'D'])
        self.assertGreaterEqual(got['min_difference'], 3)

    def test_l15_7_word_limits(self):
        v = with_hook(callout.variant('CO1'), 'core', 'H122')     # an 11-word core over the 10-word limit
        v['core']['text'] = "For people who'd rather not be easy to find at all."
        got = callout.check(v)
        self.assertTrue(any(p.startswith('core: 11 words') for p in got))

    def test_l15_8_text_first_not_text_only(self):
        got = callout.variant('CO3')
        self.assertTrue(got['plate']['text_free'] and got['visual_en'])

    def test_l15_9_mobile_safe_zone(self):
        item = dict(effective_snapshot=dict(callout=callout.variant('CO3')))
        got = callout.safe_zone_check(item, dict(texts=[dict(text='x', box=[20, 900, 300, 60])]))
        self.assertEqual(got['status'], 'FAIL')
        inside = callout.safe_zone_check(item, dict(texts=[dict(text='x', box=[120, 400, 400, 60])]))
        self.assertEqual(inside['status'], 'PASS')

    def test_l15_10_responsible_rules(self):
        got = callout.check(with_hook(callout.variant('CO1'), 'callout', 'H008'))
        self.assertTrue(any('H008' in p or 'age_callout' in p for p in got))

    def test_l15_11_questions_answered_by_presets(self):
        got = callout.catalogue()
        self.assertTrue(got['candidates'] and got['limits'] and got['structures'])

    def test_l15_12_strict_prompt_format(self):
        got = callout.prompt(callout.variant('CO4'))
        order = [got.index(k) for k in ('SIZE:', 'CREATIVE INTENT:', 'VISUAL:', 'COMPOSITION:', 'TEXT ON IMAGE — VERBATIM:', 'TYPOGRAPHY:',
                                        'COLOR & FINISH:', 'CONSTRAINTS:')]
        self.assertEqual(order, sorted(order))
        self.assertIn('Details: NONE', got)

    # ------------------------------------------------------------------ factory rules F15.13–F15.17

    def test_l15_13_situation_not_age(self):
        v = callout.variant('CO1')
        v['callout'] = dict(text='Calling all neighbors who keep one number.', source='hook:H118')
        v['structure'] = callout.structure_of(v['callout']['text'])
        got = callout.check(v)
        self.assertTrue(any('structure B is not usable' in p for p in got))

    def test_l15_14_only_approved_bank_copy(self):
        got = callout.drafts()
        self.assertTrue(all(d['command'] is None or d['command'].startswith('python factory.py hooks draft') for d in got))
        self.assertTrue(any(d['usable_as_draft'] for d in got))
        self.assertFalse(any(d['structure'] == 'A' and d['usable_as_draft'] for d in got))   # every A version is over 8 words

    def test_l15_15_approved_photo_under_exact_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, state = Path(tmp) / 'out', Path(tmp) / 'state'
            out.mkdir()
            state.mkdir()
            item = callout.plan(['CO1'], out, state)['batch']['items'][0]
            got = callout.page_for(item)
            page = got.html()
        self.assertIn('class="plate"', page)
        self.assertEqual(page.count('data-text='), 3)

    def test_l15_16_safe_zone_never_on_the_face(self):
        v = callout.variant('CO3')
        fx, fy, fw, fh = v['plate']['face_roi']
        item = dict(effective_snapshot=dict(callout=v))
        got = callout.safe_zone_check(item, dict(texts=[dict(text='x', box=[1080 * (fx + 0.02), 1920 * (fy + 0.02), 60, 40])]))
        self.assertEqual(got['failing'][0]['why'], 'on the face')

    def test_l15_17_tested_loser_not_offered(self):
        got = callout.check(with_hook(callout.variant('CO1'), 'callout', 'H031'))
        self.assertTrue(any('H031' in p for p in got))

    # ------------------------------------------------------------------ guards

    def test_render_with_fake_rasterizer(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, state = Path(tmp) / 'out', Path(tmp) / 'state'
            out.mkdir()
            state.mkdir()
            batch = callout.plan(['CO2'], out, state)['batch']
            item = batch['items'][0]
            strings = [item['copy']['hook'], item['copy']['sub'], item['copy']['cta']]
            data = png_bytes(1080, 1920)
            sha = hashlib.sha256(data).hexdigest()
            crops = {}

            def raster(it, media, doc):
                media.write_bytes(data)
                clips = []
                for n, text in enumerate(strings):
                    crop = Path(tmp) / ('c%02d.png' % n)
                    crop.write_bytes(data)
                    crops[str(crop)] = text
                    clips.append(dict(text=text, path=str(crop), sha256=sha))
                return dict(texts=[dict(text=s, box=[120, 300 + 120 * n, 600, 80], color='rgb(17, 17, 17)', bg='rgb(255, 255, 255)')
                                   for n, s in enumerate(strings)], overflow=False, stray=0, clips=clips,
                            contrast=dict(status='PASS', method='test'))
            got = callout.render_batch(out / batch['batch_id'], rasterizer=raster,
                                       engine=lambda p: [crops[str(p)]] if str(p) in crops else list(strings))
        self.assertEqual(got[item['id']]['status'], 'PASS')


if __name__ == '__main__':
    unittest.main()
