# -*- coding: utf-8 -*-
"""Тесты etalon_extra (BRIEF-56G): used_samples, fresh_rows, trends, take,
animate_spec, animate.

Запуск: python -m unittest tests.test_etalon_extra
"""
from __future__ import annotations

import json
import os
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'vendor'))

# etalon_extra мы тестируем; etalon нужен только для take / register_extra
import etalon_extra as X

# попытка импортировать etalon (требует PIL)
try:
    import etalon as E
    HAS_ETALON = True
except ImportError:
    HAS_ETALON = False


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def make_png(path, width=80, height=60):
    """Минимальный PNG без PIL (struct/zlib)."""
    raw = b''
    for _ in range(height):
        raw += b'\x00' + bytes([120, 90, 60]) * width
    def chunk(tag, data):
        crc = zlib.crc32(tag + data) & 0xffffffff
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', crc)
    ihdr = struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)
    data = (b'\x89PNG\r\n\x1a\n' +
            chunk(b'IHDR', ihdr) +
            chunk(b'IDAT', zlib.compress(raw)) +
            chunk(b'IEND', b''))
    Path(path).write_bytes(data)


def make_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')


# ---------------------------------------------------------------------------
# used_samples
# ---------------------------------------------------------------------------

class UsedSamplesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='etalon56g_'))

    def tearDown(self):
        import shutil
        shutil.rmtree(str(self.tmp), ignore_errors=True)

    def test_etalon_source_parses_adradar_id(self):
        """source 'adradar:abc Guardio 100 дн.' → id 'abc'."""
        make_json(
            self.tmp / 'etalon' / 't1' / 'etalon.json',
            {'source': 'adradar:abc Guardio 100 дн.', 'stage': 'sample'},
        )
        result = X.used_samples(self.tmp)
        self.assertIn('abc', result['ids'])
        self.assertIn('adradar:abc Guardio 100 дн.', result['sources'])

    def test_vcopy_plan_adds_card_and_asset_id(self):
        """plan.json с card/asset_id → ids."""
        make_json(
            self.tmp / 'vcopy' / 'v1' / 'plan.json',
            {'card': 'card001', 'asset_id': 'ast002'},
        )
        result = X.used_samples(self.tmp)
        self.assertIn('card001', result['ids'])
        self.assertIn('ast002', result['ids'])

    def test_both_sources_merge_ids(self):
        make_json(
            self.tmp / 'etalon' / 't1' / 'etalon.json',
            {'source': 'adradar:x1 Some brand 30 дн.'},
        )
        make_json(
            self.tmp / 'vcopy' / 'v1' / 'plan.json',
            {'card': 'y2'},
        )
        result = X.used_samples(self.tmp)
        self.assertIn('x1', result['ids'])
        self.assertIn('y2', result['ids'])

    def test_empty_state_returns_empty(self):
        result = X.used_samples(self.tmp)
        self.assertEqual(result, {'ids': set(), 'sources': []})


# ---------------------------------------------------------------------------
# fresh_rows
# ---------------------------------------------------------------------------

class FreshRowsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='etalon56g_'))

    def tearDown(self):
        import shutil
        shutil.rmtree(str(self.tmp), ignore_errors=True)

    def make_image(self, name='still.png'):
        p = self.tmp / name
        make_png(p)
        return str(p)

    def test_filters_used_id(self):
        used = {'ids': {'used_id'}, 'sources': []}
        rows = [{'id': 'used_id', 'days': 20, 'still': self.make_image()}]
        result = X.fresh_rows(rows, used)
        self.assertEqual(len(result), 0)

    def test_filters_low_days(self):
        used = {'ids': set(), 'sources': []}
        rows = [{'id': 'a', 'days': 5, 'still': self.make_image()}]
        result = X.fresh_rows(rows, used, min_days=14)
        self.assertEqual(len(result), 0)

    def test_filters_none_days(self):
        used = {'ids': set(), 'sources': []}
        rows = [{'id': 'a', 'days': None, 'still': self.make_image()}]
        result = X.fresh_rows(rows, used)
        self.assertEqual(len(result), 0)

    def test_filters_missing_still(self):
        used = {'ids': set(), 'sources': []}
        rows = [{'id': 'a', 'days': 20, 'still': '/nonexistent/still.png'}]
        result = X.fresh_rows(rows, used)
        self.assertEqual(len(result), 0)

    def test_filters_missing_video_for_video_row(self):
        used = {'ids': set(), 'sources': []}
        rows = [{'id': 'a', 'media': 'video', 'days': 20,
                 'still': self.make_image(), 'video': '/nonexistent/vid.mp4'}]
        result = X.fresh_rows(rows, used)
        self.assertEqual(len(result), 0)

    def test_keeps_valid_row(self):
        used = {'ids': set(), 'sources': []}
        rows = [{'id': 'good', 'days': 30, 'still': self.make_image()}]
        result = X.fresh_rows(rows, used)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['id'], 'good')

    def test_keeps_valid_video_row(self):
        used = {'ids': set(), 'sources': []}
        vid = self.tmp / 'vid.mp4'
        vid.write_text('fake video')
        rows = [{'id': 'vid', 'media': 'video', 'days': 30,
                 'still': self.make_image(), 'video': str(vid)}]
        result = X.fresh_rows(rows, used)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['id'], 'vid')


# ---------------------------------------------------------------------------
# trends
# ---------------------------------------------------------------------------

class TrendsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='etalon56g_'))

    def tearDown(self):
        import shutil
        shutil.rmtree(str(self.tmp), ignore_errors=True)

    def make_image(self, name='still.png'):
        p = self.tmp / name
        make_png(p)
        return str(p)

    def test_returns_only_non_used_rows_within_limit(self):
        """Из 3 годных строк с limit=2 вернулось 2; все не в used."""
        rows = [
            {'id': 'r1', 'brand': 'A', 'media': 'image', 'days': 30,
             'live': False, 'copies': 5, 'still': self.make_image('s1.png'),
             'formats': ['f1'], 'formats_ru': ['Ф1'],
             'directions': [], 'directions_ru': [],
             'angles': [], 'angles_ru': [],
             'kept': False, 'video': None, 'hook': '', 'summary': '',
             'mechanic': '', 'awareness': '', 'started': None,
             'library_url': None, 'transcript': None, 'phash': None,
             'sample': False, 'meaning': None, 'snippet': None,
             'duration_sec': None, 'source': 'adradar'},
            {'id': 'r2', 'brand': 'B', 'media': 'image', 'days': 25,
             'live': False, 'copies': 3, 'still': self.make_image('s2.png'),
             'formats': ['f2'], 'formats_ru': ['Ф2'],
             'directions': [], 'directions_ru': [],
             'angles': [], 'angles_ru': [],
             'kept': False, 'video': None, 'hook': '', 'summary': '',
             'mechanic': '', 'awareness': '', 'started': None,
             'library_url': None, 'transcript': None, 'phash': None,
             'sample': False, 'meaning': None, 'snippet': None,
             'duration_sec': None, 'source': 'adradar'},
            {'id': 'r3', 'brand': 'C', 'media': 'image', 'days': 20,
             'live': False, 'copies': 1, 'still': self.make_image('s3.png'),
             'formats': ['f1'], 'formats_ru': ['Ф1'],
             'directions': [], 'directions_ru': [],
             'angles': [], 'angles_ru': [],
             'kept': False, 'video': None, 'hook': '', 'summary': '',
             'mechanic': '', 'awareness': '', 'started': None,
             'library_url': None, 'transcript': None, 'phash': None,
             'sample': False, 'meaning': None, 'snippet': None,
             'duration_sec': None, 'source': 'adradar'},
        ]
        result = X.trends(self.tmp, rows=rows, limit=2, media='image',
                          min_days=14)
        self.assertEqual(len(result), 2)
        ids = {r['id'] for r in result}
        self.assertNotIn('used', ids)
        # все из rows, ни один не использован
        self.assertTrue(ids.issubset({'r1', 'r2', 'r3'}))

    def test_live_rows_prioritised(self):
        """Если живых >= limit, берутся только они."""
        rows = [
            {'id': 'live1', 'brand': 'A', 'media': 'image', 'days': 30,
             'live': True, 'copies': 5, 'still': self.make_image('l1.png'),
             'formats': ['f1'], 'formats_ru': ['Ф1'],
             'directions': [], 'directions_ru': [],
             'angles': [], 'angles_ru': [],
             'kept': False, 'video': None, 'hook': '', 'summary': '',
             'mechanic': '', 'awareness': '', 'started': None,
             'library_url': None, 'transcript': None, 'phash': None,
             'sample': False, 'meaning': None, 'snippet': None,
             'duration_sec': None, 'source': 'adradar'},
            {'id': 'live2', 'brand': 'B', 'media': 'image', 'days': 28,
             'live': True, 'copies': 3, 'still': self.make_image('l2.png'),
             'formats': ['f2'], 'formats_ru': ['Ф2'],
             'directions': [], 'directions_ru': [],
             'angles': [], 'angles_ru': [],
             'kept': False, 'video': None, 'hook': '', 'summary': '',
             'mechanic': '', 'awareness': '', 'started': None,
             'library_url': None, 'transcript': None, 'phash': None,
             'sample': False, 'meaning': None, 'snippet': None,
             'duration_sec': None, 'source': 'adradar'},
            {'id': 'dead1', 'brand': 'C', 'media': 'image', 'days': 20,
             'live': False, 'copies': 1, 'still': self.make_image('d1.png'),
             'formats': ['f1'], 'formats_ru': ['Ф1'],
             'directions': [], 'directions_ru': [],
             'angles': [], 'angles_ru': [],
             'kept': False, 'video': None, 'hook': '', 'summary': '',
             'mechanic': '', 'awareness': '', 'started': None,
             'library_url': None, 'transcript': None, 'phash': None,
             'sample': False, 'meaning': None, 'snippet': None,
             'duration_sec': None, 'source': 'adradar'},
        ]
        result = X.trends(self.tmp, rows=rows, limit=2, media='image',
                          min_days=14)
        self.assertEqual(len(result), 2)
        self.assertTrue(all(r.get('live') for r in result))


# ---------------------------------------------------------------------------
# take  (требует etalon → PIL)
# ---------------------------------------------------------------------------

@unittest.skipUnless(HAS_ETALON, 'etalon (PIL) недоступен')
class TakeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='etalon56g_'))

    def tearDown(self):
        import shutil
        shutil.rmtree(str(self.tmp), ignore_errors=True)

    def make_image(self, name='still.png'):
        p = self.tmp / name
        make_png(p)
        return str(p)

    def test_unknown_id_raises(self):
        rows = [{'id': 'known', 'still': self.make_image(), 'brand': 'X',
                 'days': 10}]
        with self.assertRaises(ValueError):
            X.take(self.tmp, 'unknown', 'new1', rows=rows)

    def test_no_still_raises(self):
        rows = [{'id': 'known', 'still': '/nonexistent.png', 'brand': 'X',
                 'days': 10}]
        with self.assertRaises(ValueError):
            X.take(self.tmp, 'known', 'new1', rows=rows)

    def test_creates_etalon(self):
        still = self.make_image()
        rows = [{'id': 'abc123', 'still': still, 'brand': 'Guardio',
                 'days': 100}]
        ocr_calls = []
        def fake_ocr(path):
            ocr_calls.append(path)
            return {'lines': []}
        result = X.take(self.tmp, 'abc123', 'myid', rows=rows, ocr=fake_ocr)
        self.assertIsInstance(result, dict)
        self.assertEqual(result.get('id'), 'myid')
        self.assertIn('adradar:abc123 Guardio 100 дн.', str(result.get('source', '')))
        # папка etalon создана
        etalon_file = self.tmp / 'etalon' / 'myid' / 'etalon.json'
        self.assertTrue(etalon_file.is_file())
        data = json.loads(etalon_file.read_text(encoding='utf-8'))
        self.assertEqual(data.get('id'), 'myid')


# ---------------------------------------------------------------------------
# animate_spec
# ---------------------------------------------------------------------------

class AnimateSpecTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='etalon56g_'))

    def tearDown(self):
        import shutil
        shutil.rmtree(str(self.tmp), ignore_errors=True)

    def make_image(self, width=80, height=60, name='test.png'):
        p = self.tmp / name
        make_png(p, width=width, height=height)
        return str(p)

    def test_basic_fields(self):
        png = self.make_image()
        spec = X.animate_spec(
            png, evidence='max_cмотрел_10.10', approved_by='claude',
        )
        self.assertEqual(spec['media_type'], 'living_static')
        self.assertEqual(spec['creative_family'], 'static_zoom_music')
        self.assertEqual(spec['image_source'], 'import_approved_static')
        self.assertEqual(spec['local_route_approval'], 'max_cмотрел_10.10')
        self.assertEqual(spec['static_source']['approved'], True)
        self.assertEqual(spec['zoom']['profile'], 'push')
        self.assertEqual(spec['zoom']['amount_percent'], 4)
        self.assertEqual(spec['zoom']['width'], 80)
        self.assertEqual(spec['zoom']['height'], 60)
        self.assertEqual(spec['zoom']['duration_s'], 15)
        self.assertEqual(spec['music']['mode'], 'none')
        self.assertEqual(
            spec['static_source']['crop_review_evidence'],
            'кадр не обрезается: зум по всей картинке',
        )

    def test_prototype_fixture_true_when_not_max_or_human(self):
        png = self.make_image()
        spec = X.animate_spec(
            png, evidence='x', approved_by='claude',
        )
        self.assertIs(spec['prototype_fixture'], True)

        spec2 = X.animate_spec(
            png, evidence='x', approved_by='alysha',
        )
        self.assertIs(spec2['prototype_fixture'], True)

    def test_prototype_fixture_false_when_max(self):
        png = self.make_image()
        spec = X.animate_spec(
            png, evidence='x', approved_by='max',
        )
        self.assertIs(spec['prototype_fixture'], False)

    def test_prototype_fixture_false_when_human(self):
        png = self.make_image()
        spec = X.animate_spec(
            png, evidence='x', approved_by='human',
        )
        self.assertIs(spec['prototype_fixture'], False)

    def test_odd_width_raises(self):
        png = self.make_image(width=81, height=60)
        with self.assertRaises(ValueError):
            X.animate_spec(png, evidence='x', approved_by='claude')

    def test_odd_height_raises(self):
        png = self.make_image(width=80, height=61)
        with self.assertRaises(ValueError):
            X.animate_spec(png, evidence='x', approved_by='claude')


# ---------------------------------------------------------------------------
# animate
# ---------------------------------------------------------------------------

class AnimateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='etalon56g_'))

    def tearDown(self):
        import shutil
        shutil.rmtree(str(self.tmp), ignore_errors=True)

    def _make_rendered_state(self, id_='testid', direction='SP',
                             ok=True, width=80, height=60):
        """Создаёт state/etalon/<id>/out/ с png и json (ок)."""
        out = self.tmp / 'etalon' / id_ / 'out'
        out.mkdir(parents=True, exist_ok=True)
        make_png(out / f'{direction}.png', width=width, height=height)
        make_json(out / f'{direction}.json', {
            'direction': direction,
            'ok': ok,
            'stage': 'render',
            'checks': [],
            'sample_size': [width, height],
        })
        return out

    def test_missing_png_raises(self):
        with self.assertRaises(ValueError):
            X.animate(self.tmp, 'testid', 'SP', evidence='ev',
                      renderer=lambda *a, **kw: {'ok': True})

    def test_missing_json_raises(self):
        self._make_rendered_state(ok=True)
        # delete json
        meta = self.tmp / 'etalon' / 'testid' / 'out' / 'SP.json'
        meta.unlink()
        with self.assertRaises(ValueError):
            X.animate(self.tmp, 'testid', 'SP', evidence='ev',
                      renderer=lambda *a, **kw: {'ok': True})

    def test_not_ok_raises(self):
        self._make_rendered_state(ok=False)
        with self.assertRaises(ValueError):
            X.animate(self.tmp, 'testid', 'SP', evidence='ev',
                      renderer=lambda *a, **kw: {'ok': True})

    def test_creates_anim_folder_and_increments(self):
        self._make_rendered_state(ok=True)
        calls = []
        def renderer(spec, out, confirm_local=True, prototype=False):
            calls.append(dict(spec=spec, out=str(out), prototype=prototype))
            return {'status': 'complete', 'prototype_only': prototype}

        result = X.animate(self.tmp, 'testid', 'SP', evidence='ev',
                           approved_by='claude', renderer=renderer)
        # проверяем папку anim/SP-01
        anim_path = self.tmp / 'etalon' / 'testid' / 'anim' / 'SP-01'
        self.assertTrue(anim_path.is_dir())
        self.assertEqual(result['out'], str(anim_path))
        self.assertFalse(result['ad_ready'])
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]['prototype'], True)

        # второй вызов → SP-02
        result2 = X.animate(self.tmp, 'testid', 'SP', evidence='ev',
                            approved_by='claude', renderer=renderer)
        anim_path2 = self.tmp / 'etalon' / 'testid' / 'anim' / 'SP-02'
        self.assertTrue(anim_path2.is_dir())
        self.assertEqual(result2['out'], str(anim_path2))
        self.assertEqual(len(calls), 2)

    def test_max_sets_prototype_false_and_ad_ready_true(self):
        self._make_rendered_state(ok=True)
        calls = []
        def renderer(spec, out, confirm_local=True, prototype=False):
            calls.append(dict(prototype=prototype))
            return {'status': 'complete', 'prototype_only': prototype}

        result = X.animate(self.tmp, 'testid', 'SP', evidence='ev',
                           approved_by='max', renderer=renderer)
        self.assertTrue(result['ad_ready'])
        self.assertEqual(calls[0]['prototype'], False)

    def test_claude_sets_prototype_true_and_ad_ready_false(self):
        self._make_rendered_state(ok=True)
        calls = []
        def renderer(spec, out, confirm_local=True, prototype=False):
            calls.append(dict(prototype=prototype))
            return {'status': 'complete', 'prototype_only': prototype}

        result = X.animate(self.tmp, 'testid', 'SP', evidence='ev',
                           approved_by='claude', renderer=renderer)
        self.assertFalse(result['ad_ready'])
        self.assertEqual(calls[0]['prototype'], True)

    def test_passes_spec_to_renderer(self):
        self._make_rendered_state(ok=True)
        captured = {}
        def renderer(spec, out, confirm_local=True, prototype=False):
            captured.update(spec=spec, out=out, prototype=prototype)
            return {'status': 'complete'}

        X.animate(self.tmp, 'testid', 'SP', evidence='my_evidence',
                  approved_by='claude', renderer=renderer)
        self.assertIn('spec', captured)
        spec = captured['spec']
        self.assertEqual(spec['local_route_approval'], 'my_evidence')
        self.assertEqual(spec['media_type'], 'living_static')
        self.assertIs(spec['prototype_fixture'], True)


# ---------------------------------------------------------------------------
# validate_spec (если доступен ffprobe)
# ---------------------------------------------------------------------------

class ValidateSpecTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='etalon56g_'))

    def tearDown(self):
        import shutil
        shutil.rmtree(str(self.tmp), ignore_errors=True)

    def make_image(self, width=80, height=60):
        p = self.tmp / 'test.png'
        make_png(p, width=width, height=height)
        return str(p)

    def test_validate_spec_empty_if_ffprobe_available(self):
        """Если ffprobe есть, validate_spec(animate_spec(...), prototype=True)
        возвращает пустой список."""
        try:
            import subprocess
            subprocess.run(['ffprobe', '-version'],
                           capture_output=True, timeout=5)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            raise unittest.SkipTest('ffprobe not available')
        png = self.tmp / 'even.png'
        make_png(png, 80, 64)
        spec = X.animate_spec(png, evidence='ev', approved_by='claude')
        from creative_control import tixu_zoom
        errors = tixu_zoom.validate_spec(spec, prototype=True)
        self.assertEqual(errors, [])


# ---------------------------------------------------------------------------
# smoke: register_extra structure
# ---------------------------------------------------------------------------

class RegisterExtraTest(unittest.TestCase):
    def test_subparsers_are_defined(self):
        """register_extra добавляет подкоманды trends, take, animate."""
        import argparse
        p = argparse.ArgumentParser()
        actions = p.add_subparsers(dest='etalon_action', required=True)
        def add_state(q):
            q.add_argument('--state', default='')
        X.register_extra(actions, add_state)
        # проверяем, что подкоманды зарегистрированы
        for name in ('trends', 'take', 'animate'):
            self.assertIn(name, actions.choices)

    def test_trends_has_expected_args(self):
        import argparse
        p = argparse.ArgumentParser()
        actions = p.add_subparsers(dest='etalon_action', required=True)
        def add_state(q):
            q.add_argument('--state', default='')
        X.register_extra(actions, add_state)
        trends = actions.choices['trends']
        args = trends.parse_args(['--media', 'video', '--limit', '5',
                                  '--min-days', '7', '--json'])
        self.assertEqual(args.media, 'video')
        self.assertEqual(args.limit, 5)
        self.assertEqual(args.min_days, 7)
        self.assertTrue(args.json)


# ---------------------------------------------------------------------------
# запуск
# ---------------------------------------------------------------------------

if __name__ == '__main__':
    unittest.main()