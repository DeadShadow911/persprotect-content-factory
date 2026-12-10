# -*- coding: utf-8 -*-
"""Тесты к video_text.py (BRIEF-56H): валидация спецификации, HTML-слои,
сборка команд ffmpeg, рендер с подставными shot/run, qa с подставными
frame/ocr/probe и батч по направлениям. Без сети, без настоящих ffmpeg
и Chrome: внешние шаги подставляются параметрами и пустыми файлами.
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import video_text as VT
from core import read_json

PARAGRAPH = ('One quiet minute changes the whole day at home with your phone '
             'by your side and nothing urgent on the screen.')


def make_spec(base, **kw):
    data = {
        'id': 'dare_SP',
        'size': [720, 1280],
        'fps': 30,
        'base': base,
        'focus': [0.5, 0.45],
        'zoom_percent': 5,
        'main_seconds': 7,
        'end_seconds': 3,
        'text': PARAGRAPH,
        'text_y': 0.22,
        'font_px': 46,
        'end': {'brand': 'PersProtect', 'cta': 'Start the free check'},
    }
    data.update(kw)
    return data


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='vtext56-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.base = self.root / 'frame.png'
        self.base.write_bytes(b'base-frame')
        self.spec = make_spec(str(self.base))

    # подставные внешние шаги
    def shot(self, html_text, w, h, png, transparent):
        Path(png).parent.mkdir(parents=True, exist_ok=True)
        Path(png).write_bytes(b'png-layer')
        return png

    def ffrun(self, cmd):
        dest = Path(cmd[-1])
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b'synthetic-unit-video')

    def frame(self, mp4, t, png):
        png = Path(png)
        png.parent.mkdir(parents=True, exist_ok=True)
        png.write_bytes(b'frame')
        return png

    def ocr(self, png):
        name = Path(png).name
        if name.startswith('qa_main'):
            return [PARAGRAPH]
        if name.startswith('qa_cta'):
            return ['Start the free check']
        return []

    def probe(self, mp4):
        return {'duration': 10.0, 'width': 720, 'height': 1280}


class ValidateSpecTest(Base):
    def test_ok_spec_returns_empty(self):
        self.assertEqual(VT.validate_spec(self.spec), [])

    def test_each_broken_field_has_its_own_line(self):
        cases = [
            (dict(size=[721, 1280]), 'нечётн'),
            (dict(font_px=20), 'font_px'),
            (dict(text='x' * 321), 'длиннее'),
            (dict(base=str(self.root / 'missing.png')), 'base'),
            (dict(end={'brand': 'PersProtect'}), 'end без cta'),
        ]
        for change, fragment in cases:
            bad = dict(self.spec, **change)
            errors = VT.validate_spec(bad)
            self.assertTrue(errors, fragment)
            self.assertTrue(any(fragment in e for e in errors), (fragment, errors))


class TextHtmlTest(Base):
    def test_escapes_and_br(self):
        s = dict(self.spec, text='<script>alert(1)</script>\nsecond line')
        out = VT.text_html(s)
        self.assertIn('&lt;script&gt;', out)
        self.assertNotIn('<script>alert(1)</script>', out)
        self.assertIn('<br>', out)
        self.assertIn('font-weight:700', out)

    def test_end_html_brand_cta_and_shield(self):
        out = VT.end_html(self.spec)
        self.assertIn('PersProtect', out)
        self.assertIn('Start the free check', out)
        self.assertIn('<svg', out)
        self.assertIn('#22c55e', out)
        self.assertNotIn("f'<div", out)


class ZoomFilterTest(Base):
    def test_contains_size_and_frame_count(self):
        zf = VT.zoom_filter(self.spec)
        self.assertIn('720:1280', zf)
        self.assertIn('loop=loop=209', zf)      # 7 с * 30 к/с, первый кадр плюс 209 повторов
        self.assertIn('perspective=', zf)
        self.assertIn('cos', zf)


class PlanCommandsTest(Base):
    def test_three_commands_with_ending(self):
        out_dir = self.root / 'out'
        out_dir.mkdir()
        overlay = out_dir / 'overlay.png'
        end_png = out_dir / 'end.png'
        out_mp4 = out_dir / 'dare_SP.mp4'
        cmds = VT.plan_commands(self.spec, overlay, end_png, out_mp4)
        self.assertEqual(len(cmds), 3)
        joined = ' '.join(cmds[-1])
        self.assertIn('anullsrc', joined)
        self.assertIn('yuv420p', joined)
        self.assertIn('+faststart', joined)
        self.assertIn('xfade', joined)
        self.assertIn('-t 10', joined)
        self.assertEqual(Path(cmds[-1][-1]), out_mp4)

    def test_one_or_two_commands_without_ending(self):
        s = dict(self.spec, end_seconds=0)
        cmds = VT.plan_commands(s, self.root / 'overlay.png', self.root / 'end.png',
                                self.root / 'no_end.mp4')
        self.assertGreaterEqual(len(cmds), 1)
        self.assertLessEqual(len(cmds), 2)
        self.assertNotIn('xfade', ' '.join(cmds[-1]))


class RenderTest(Base):
    def test_render_writes_result_json_and_refuses_rewrite(self):
        out_dir = self.root / 'rendered'
        result = VT.render(self.spec, out_dir, shot=self.shot, run=self.ffrun)
        self.assertEqual(result['id'], 'dare_SP')
        self.assertEqual(result['seconds'], 10.0)
        self.assertEqual(result['size'], [720, 1280])
        for name in ('overlay.png', 'end.png', 'spec.json', 'dare_SP.mp4', 'result.json'):
            self.assertTrue((out_dir / name).is_file(), name)
        saved = read_json(out_dir / 'result.json')
        self.assertEqual(saved['sha256'], result['sha256'])
        self.assertEqual(len(saved['base_sha256']), 64)   # sha256 кадра-основы
        self.assertEqual(saved['text'], PARAGRAPH)
        with self.assertRaises(ValueError):
            VT.render(self.spec, out_dir, shot=self.shot, run=self.ffrun)


class QaTest(Base):
    def setUp(self):
        super().setUp()
        out_dir = self.root / 'rendered'
        res = VT.render(self.spec, out_dir, shot=self.shot, run=self.ffrun)
        self.result = dict(res, spec=dict(self.spec))

    def test_all_read_ok_true(self):
        out = VT.qa(self.result, frame=self.frame, ocr=self.ocr, probe=self.probe)
        self.assertTrue(out['ok'])
        self.assertTrue(all(c['ok'] is True for c in out['checks']))

    def test_length_miss_is_false(self):
        out = VT.qa(self.result, frame=self.frame, ocr=self.ocr,
                    probe=lambda mp4: dict(self.probe(mp4), duration=9.5))
        self.assertFalse(out['ok'])
        by_name = {c['name']: c['ok'] for c in out['checks']}
        self.assertFalse(by_name['length'])
        self.assertTrue(by_name['size'])

    def test_without_ocr_checks_none_and_overall_not_false(self):
        out = VT.qa(self.result, frame=self.frame, ocr=lambda png: None, probe=self.probe)
        by_name = {c['name']: c['ok'] for c in out['checks']}
        self.assertIsNone(by_name['paragraph_ocr'])
        self.assertIsNone(by_name['cta_ocr'])
        self.assertIsNot(out['ok'], False)

    def test_spec_loaded_from_spec_json_when_result_has_no_spec(self):
        plain = {k: v for k, v in self.result.items() if k != 'spec'}
        out = VT.qa(plain, frame=self.frame, ocr=self.ocr, probe=self.probe)
        self.assertTrue(out['ok'])


class BatchTest(Base):
    def test_two_directions_two_results_different_ids(self):
        texts = {'SP': PARAGRAPH, 'RU': 'Одна спокойная минута меняет весь день дома.'}
        with patch.object(VT, 'render', side_effect=lambda spec, out_dir: dict(
                id=spec['id'], seconds=10.0, size=spec['size'], file=str(out_dir / 'x.mp4'),
                sha256='a' * 64, text=spec['text'], base_sha256='b' * 64)):
            results = VT.batch('dare', str(self.base), texts, self.root / 'batch',
                               end={'brand': 'PersProtect', 'cta': 'Start the free check'},
                               focus=[0.5, 0.45])
        self.assertEqual(len(results), 2)
        ids = [r['id'] for r in results]
        self.assertEqual(ids, ['dare_SP', 'dare_RU'])
        self.assertEqual(len(set(ids)), 2)


class RegisterTest(Base):
    def test_vcopy_text_render_and_qa_parse(self):
        import argparse
        p = argparse.ArgumentParser()
        sub = p.add_subparsers(dest='cmd', required=True)
        vcopy = sub.add_parser('vcopy')
        actions = vcopy.add_subparsers(dest='action', required=True)

        def common(x):
            x.add_argument('--out', default='.')
            x.add_argument('--state', default='.')

        VT.register(actions, common)
        args = p.parse_args(['vcopy', 'text', 'render', '--spec', 'spec.json', '--out', 'out'])
        self.assertEqual(args.action, 'text')
        self.assertEqual(args.text_action, 'render')
        self.assertTrue(callable(args.fn))
        args = p.parse_args(['vcopy', 'text', 'qa', '--file', 'result.json'])
        self.assertEqual(args.text_action, 'qa')
        self.assertTrue(callable(args.fn))


if __name__ == '__main__':
    unittest.main()