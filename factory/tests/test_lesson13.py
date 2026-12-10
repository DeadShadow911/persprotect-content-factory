# -*- coding: utf-8 -*-
"""Поведенческие тесты приёмов урока 13: инфографика, график, диаграмма по референсу (волна 57).

Без сети и без браузера: рендер проверяется подставным растеризатором и подставным OCR, живой прогон — `infographic render`.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import diagnostics  # noqa: E402
import diagnostic_quiz  # noqa: E402
import infographic  # noqa: E402
import infographic_render  # noqa: E402
from prompt_builder import load_presets  # noqa: E402


def png_bytes(w, h, rgb=(246, 240, 228)):
    raw = b''.join(b'\x00' + bytes(rgb) * w for _ in range(h))

    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))


def idea(iid):
    return deepcopy(next(i for i in infographic.catalogue()['ideas'] if i['id'] == iid))


def cta_for(i):
    return infographic.default_cta(load_presets(), i['funnel'])


class Lesson13(unittest.TestCase):

    # ------------------------------------------------------------------ lesson rules U13.1–U13.12

    def test_l13_1_format_lecture_look(self):
        i = idea('IG06')
        got = infographic.prompt(i, '4:5', cta_for(i))
        self.assertTrue(got['text'].startswith('An educational infographic poster titled'))
        self.assertIn('research report', got['text'])

    def test_l13_2_self_locate_quiz_cta(self):
        got = infographic.ideas(n=5)
        located = [c for c in got['ideas'] if any(t['role'] in ('title', 'subtitle') and t['source'].startswith('quiz:') for t in c['texts'])]
        self.assertGreaterEqual(len(located), 2)
        for card in got['ideas']:
            cta = next(t['text'] for t in card['texts'] if t['role'] == 'cta')
            self.assertTrue(diagnostics.cta_allowed(load_presets(), cta, [card['funnel']]))

    def test_l13_3_reference_skeletons(self):
        got = infographic.catalogue()
        drawn = [r for r in got['lesson_refs'] if r['skeleton']]
        self.assertTrue(all(r['skeleton'] in infographic_render.DRAW for r in drawn))
        self.assertTrue(all(r.get('note_ru') for r in got['lesson_refs'] if not r['skeleton']))

    def test_l13_4_nine_refs(self):
        got = infographic.catalogue()
        self.assertEqual(len(got['lesson_refs']), 9)
        self.assertEqual(set(got['skeletons']), set(infographic_render.DRAW))

    def test_l13_5_five_ideas(self):
        got = infographic.ideas(n=5)
        self.assertEqual(len(got['ideas']), 5)
        self.assertTrue(all(c['prompt'] for c in got['ideas']))

    def test_l13_6_meaning_ours_style_theirs(self):
        got = infographic.ideas(n=8)
        for card in got['ideas']:
            for t in card['texts']:
                if t['role'] in ('source', 'cta'):
                    continue
                self.assertRegex(t['source'], r'^(quiz:|hook:|truth:|[a-z0-9_]+$)')
        self.assertEqual(got['refused'], [])

    def test_l13_7_max_diverse(self):
        got = infographic.ideas(n=5)
        self.assertEqual(got['diversity']['skeletons'], 5)
        self.assertGreaterEqual(got['diversity']['palettes'], 4)
        self.assertGreaterEqual(got['diversity']['families'], 2)

    def test_l13_8_card_fields(self):
        got = infographic.ideas(n=5)
        for card in got['ideas']:
            self.assertTrue(card['name_ru'] and card['skeleton'] and card['like_ref'] and card['prompt'])

    def test_l13_9_prompt_parts(self):
        i = idea('IG04')
        cta = cta_for(i)
        got = infographic.prompt(i, '4:5', cta)
        for row in i['rows']:
            self.assertIn('"%s"' % row['text'], got['text'])
        self.assertIn('exactly: "%s"' % cta, got['text'])
        self.assertIn('vertical 4:5', got['text'])
        self.assertIn('labels and numbers only', got['text'])
        self.assertIn('no paragraphs', got['text'])

    def test_l13_10_refine_less_figures(self):
        i = idea('IG04')
        got = infographic.refine(i, ['less', 'figures'])
        self.assertEqual([r['text'] for r in got['rows']][0], i['rows'][0]['text'])
        self.assertEqual([r['text'] for r in got['rows']][-1], i['rows'][-1]['text'])
        self.assertEqual(len(got['rows']), 4)
        self.assertTrue(got['figures'])

    def test_l13_11_prompt_order(self):
        i = idea('IG03')
        got = infographic.prompt(i, '4:5', cta_for(i))
        self.assertEqual(len(got['sections']), len(infographic.catalogue()['prompt_order']))
        self.assertTrue(got['sections'][0].startswith('An educational infographic poster titled'))
        self.assertIn('Instagram feed ad', got['sections'][-1])

    def test_l13_12_brief_dialogue(self):
        got = infographic.brief_text(['spam-b'])
        self.assertIn('5 different', got)
        self.assertIn('visual style', got)
        for option in diagnostic_quiz.question('spam-b', 'q2')['options']:
            self.assertIn('"%s"' % option, got)

    # ------------------------------------------------------------------ factory additions L13.13–L13.18

    def test_l13_13_numbers_need_dossier_source(self):
        i = idea('IG05')
        got = infographic.copy_of(i, cta_for(i))
        self.assertIn('Source: AARP Research, 2025', got['labels'])
        bad = deepcopy(i)
        bad['facts'] = ['made_up_fact']
        self.assertTrue(infographic.gate(bad, cta_for(i)))

    def test_l13_14_composed_text_refused(self):
        i = idea('IG02')
        i['rows'][0] = {'text': 'Your phone is hacked', 'source': 'quiz:spam-b:q2'}
        got = infographic.gate(i, cta_for(i))
        self.assertTrue(any(p.startswith('row[0]') for p in got))

    def test_l13_15_exact_text_render_qa(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, state = Path(tmp) / 'out', Path(tmp) / 'state'
            out.mkdir()
            state.mkdir()
            batch = infographic.plan('IG01', out=out, state=state)['batch']
            item = batch['items'][0]
            strings = [t['text'] for t in item['effective_snapshot']['infographic']['texts']]
            data = png_bytes(1080, 1350)
            sha = hashlib.sha256(data).hexdigest()

            crops = {}

            def raster(it, media, doc):
                media.write_bytes(data)
                clips = []
                for n, text in enumerate(strings):
                    crop = Path(tmp) / ('crop%02d.png' % n)
                    crop.write_bytes(data)
                    crops[str(crop)] = text
                    clips.append(dict(text=text, path=str(crop), sha256=sha))
                return dict(method='fake', parts=[], texts=[dict(text=s, box=[10, 10 + 40 * n, 300, 30], color='rgb(17, 17, 17)',
                                                                 bg='rgb(255, 255, 255)') for n, s in enumerate(strings)],
                            overlaps=False, overflow=False, stray=0, clips=clips)

            def engine(path):              # the whole frame reads every string; each crop reads only its own string
                return [crops[str(path)]] if str(path) in crops else list(strings)
            got = infographic_render.render_batch(out / batch['batch_id'], rasterizer=raster, engine=engine)
        self.assertEqual(got[item['id']]['text']['status'], 'PASS')
        self.assertEqual(got[item['id']]['provenance']['status'], 'PASS')

    def test_l13_16_data_shapes_follow_numbers(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, state = Path(tmp) / 'out', Path(tmp) / 'state'
            out.mkdir()
            state.mkdir()
            item = infographic.plan('IG05', out=out, state=state)['batch']['items'][0]
            got = infographic_render.html_document(item)
        arcs = re.findall(r'stroke-dasharray="([\d.]+) ([\d.]+)"', got)
        shares = sorted(round(float(a) / float(b), 2) for a, b in arcs)
        self.assertEqual(shares, [0.39, 0.95])

    def test_l13_17_llm_ideas_pass_same_gate(self):
        good = idea('IG03')
        bad = idea('IG04')
        bad['id'] = 'IG99'
        bad['rows'][0] = {'text': 'Credit card number', 'source': 'quiz:spam-b:q6'}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'answer.json'
            path.write_text(json.dumps([good, bad]), encoding='utf-8')
            got = infographic.import_ideas(path)
        self.assertEqual(got['accepted'], ['IG03'])
        self.assertEqual([r['id'] for r in got['refused']], ['IG99'])

    def test_l13_18_text_fills_keep_contrast(self):
        got = infographic_render.safe('#d9772f')
        self.assertGreaterEqual(max(infographic_render.contrast('#111111', got), infographic_render.contrast('#ffffff', got)), 4.6)

    # ------------------------------------------------------------------ guards

    def test_fact_quote_checked_against_dossier_line(self):
        got = infographic.fact('ftc_phone_median')
        self.assertTrue(got['ok'], got.get('reason'))
        cat = infographic.catalogue()
        self.assertTrue(all(infographic.fact(fid)['ok'] for fid in cat['facts']))

    def test_generated_route_is_prompt_only(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
            infographic.plan('IG01', route='generated', out=Path(tmp), state=Path(tmp))

    def test_verdict_needs_a_human(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
            infographic_render.verdict(tmp, 'X', 'approve', 'claude-agent', 'test')


if __name__ == '__main__':
    unittest.main()
