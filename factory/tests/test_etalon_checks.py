# -*- coding: utf-8 -*-
"""Тесты BRIEF-56F: жалобы Max как жёсткие проверки копии статики.

quad_metrics / panel_quad, проверка «экран прямой», промпт основы с устройством,
основа без букв, один герой на серию (ref), разнообразие направлений, наклон строк.

Без сети, браузера и настоящего OCR: ocr подставной. Картинки — PIL
(sys.path на vendor, как в tests/test_etalon.py; etalon.py сам уберёт vendor,
если большой _imaging не собран). Запуск: python -m unittest tests.test_etalon_checks
"""
import math
import sys
import tempfile
import types
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'vendor'))

SKIP_REASON = (
    'нет рабочего PIL (vendor/_imaging не собран и системный Pillow не найден); '
    'тесты требуют настоящего PIL')


# ---------------------------------------------------------------- импорт с запасом
def _import_pil_anywhere():
    """Сначала vendor/PIL; если большой _imaging не собран — системный Pillow без vendor
    (та же логика, что в etalon._import_pil)."""
    try:
        from PIL import Image, ImageChops, ImageDraw, ImageFilter  # noqa: F401
        return True
    except ImportError:
        vendor = (ROOT / 'vendor').resolve()
        sys.path[:] = [p for p in sys.path
                       if Path(str(p)).resolve() != vendor]
        try:
            from PIL import Image, ImageChops, ImageDraw, ImageFilter  # noqa: F401
            return True
        except ImportError:
            return False


HAVE_PIL = _import_pil_anywhere()

E = kit = textcheck = Image = ImageDraw = None
HAVE_ETALON = HAVE_KIT = False
if HAVE_PIL:
    try:
        import etalon as E
        HAVE_ETALON = True
    except ImportError:
        HAVE_ETALON = False
    try:
        from format_samples import kit
        import textcheck
        from PIL import Image, ImageDraw
        HAVE_KIT = True
    except ImportError:
        HAVE_KIT = False


# ---------------------------------------------------------------- подставной OCR
def word(text, x, y, w, h):
    return {'text': text, 'bbox': [x, y, w, h]}


def line(text, words):
    return {'text': text, 'words': words}


def ocr_data(lines, width=1200, height=1600):
    return {'schema': 'windows.ocr-geometry/v1', 'engine': 'fake', 'width': width,
            'height': height, 'confidence': None, 'lines': lines}


def make_ocr(data):
    def ocr(path):
        return data
    return ocr


def _manual_etalon(state, id_, size=(1080, 1350)):
    """Эталон без measure-пайплайна: для base-команд достаточно папки и measure.json."""
    folder = Path(state) / 'etalon' / id_
    (folder / 'out').mkdir(parents=True, exist_ok=True)
    E._write_json(folder / 'measure.json', {'size': list(size)})
    E._write_json(folder / 'bases.json', {})
    E._write_json(folder / 'copy.json', {})
    return folder


# ---------------------------------------------------------------- quad_metrics

@unittest.skipUnless(HAVE_KIT, SKIP_REASON)
class QuadMetricsTest(unittest.TestCase):
    def test_straight_rectangle(self):
        q = [(10, 10), (110, 10), (110, 210), (10, 210)]  # tl, tr, br, bl
        m = kit.quad_metrics(q)
        self.assertAlmostEqual(m['rotation'], 0.0, delta=0.01)
        self.assertAlmostEqual(m['keystone'], 1.0, delta=0.001)
        self.assertAlmostEqual(m['worst_edge'], 0.0, delta=0.01)

    def test_rotated_10_degrees(self):
        cx, cy = 60, 110
        pts = [(10, 10), (110, 10), (110, 210), (10, 210)]
        a = math.radians(10)
        q = []
        for x, y in pts:
            dx, dy = x - cx, y - cy
            q.append((cx + dx * math.cos(a) - dy * math.sin(a),
                      cy + dx * math.sin(a) + dy * math.cos(a)))
        m = kit.quad_metrics(q)
        self.assertAlmostEqual(abs(m['rotation']), 10.0, delta=0.6, msg=str(m))
        self.assertAlmostEqual(m['keystone'], 1.0, delta=0.05)

    def test_trapezoid_keystone(self):
        # верх 100, низ 150 -> keystone 1.5
        q = [(10, 10), (110, 10), (160, 210), (10, 210)]
        m = kit.quad_metrics(q)
        self.assertAlmostEqual(m['keystone'], 1.5, delta=0.01)


@unittest.skipUnless(HAVE_KIT, SKIP_REASON)
class PanelQuadTest(unittest.TestCase):
    def test_straight_magenta_rectangle(self):
        img = Image.new('RGB', (600, 800), 'white')
        d = ImageDraw.Draw(img)
        d.rectangle([50, 60, 450, 660], fill='#ff00ff')
        q = kit.panel_quad(img, (255, 0, 255))
        expected = [(50, 60), (450, 60), (450, 660), (50, 660)]
        self.assertEqual(len(q), 4)
        for (ex, ey), (ax, ay) in zip(expected, q):
            self.assertLess(abs(ex - ax), 3, (ex, ey, ax, ay))
            self.assertLess(abs(ey - ay), 3, (ex, ey, ax, ay))


# ---------------------------------------------------------------- экран прямой

@unittest.skipUnless(HAVE_ETALON, SKIP_REASON)
class PanelStraightTest(unittest.TestCase):
    def test_straight_phone_ok(self):
        c = E.check_panel_straight(
            {'rotation': 0.5, 'worst_edge': 1.0, 'keystone': 1.02}, 'phone')
        self.assertIs(c['ok'], True)
        self.assertEqual(c['name'], 'panel_straight')

    def test_rotated_9_fails(self):
        c = E.check_panel_straight(
            {'rotation': 9.0, 'worst_edge': 9.0, 'keystone': 1.40}, 'phone')
        self.assertIs(c['ok'], False)
        self.assertIn('9', c['detail'])

    def test_note_surface_is_not_applicable(self):
        c = E.check_panel_straight(
            {'rotation': 9.0, 'worst_edge': 9.0, 'keystone': 1.40}, 'note')
        self.assertIsNone(c['ok'])

    def test_none_metrics(self):
        self.assertIsNone(E.check_panel_straight(None, 'phone')['ok'])

    def test_meta_surface_default_phone(self):
        meta = E._panel_meta(
            '<html><meta name="panel" content=\'{"color": "#ff00ff"}\'></html>')
        self.assertEqual(meta['surface'], 'phone')

    def test_meta_surface_from_attribute(self):
        meta = E._panel_meta(
            '<html><meta name="panel" content=\'{"color": "#00ff00", "surface": "tablet"}\'></html>')
        self.assertEqual(meta['surface'], 'tablet')


# ---------------------------------------------------------------- промпт основы

@unittest.skipUnless(HAVE_ETALON, SKIP_REASON)
class DevicePromptFindingsTest(unittest.TestCase):
    def test_no_device_empty(self):
        self.assertEqual(E.device_prompt_findings('a calm clean empty room'), [])

    def test_device_hidden_screen_empty(self):
        self.assertEqual(
            E.device_prompt_findings('the back of the phone on a table'), [])

    def test_device_ok(self):
        self.assertEqual(
            E.device_prompt_findings('a phone straight on with magenta screen'), [])

    def test_bad_prompt_three_findings(self):
        res = E.device_prompt_findings('a phone in a hand showing a notification')
        self.assertEqual(len(res), 3)

    def test_case_insensitive(self):
        self.assertEqual(
            E.device_prompt_findings('IPHONE FACING THE CAMERA ON A BLANK SCREEN'),
            [])

    def test_base_refuses_bad_prompt_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / 'state'
            folder = _manual_etalon(state, 'bp')
            pf = Path(tmp) / 'prompt.txt'
            pf.write_text('a phone in a hand showing a notification', encoding='utf-8')
            with self.assertRaises(ValueError) as ctx:
                E.base('bp', ['SP'], pf, state)
            joined = str(ctx.exception)
            self.assertIn('наклоном', joined)
            self.assertIn('пустым', joined)
            self.assertIn('браузер', joined)
            # bases.json не тронут: записи нет
            self.assertEqual(E._load_json(folder / 'bases.json', {}), {})


# ---------------------------------------------------------------- основа без букв

@unittest.skipUnless(HAVE_ETALON, SKIP_REASON)
class BaseCleanTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Только во временной папке: тест не пишет в живое состояние завода.
        cls.dir = tempfile.TemporaryDirectory(prefix='etalon_base_clean_')
        cls.addClassCleanup(cls.dir.cleanup)
        cls.png = Path(cls.dir.name) / 'tmp_base_clean.png'
        from PIL import Image as PilImage
        PilImage.new('RGB', (10, 10), 'white').save(cls.png)

    def test_two_letter_lines_fail(self):
        ocr = make_ocr(ocr_data([
            line('Hello world', [word('Hello', 0, 0, 50, 20),
                                  word('world', 55, 0, 50, 20)]),
            line('Some letters', [word('Some', 0, 30, 50, 20),
                                   word('letters', 55, 30, 70, 20)]),
        ]))
        c = E.check_base_clean(self.png, ocr)
        self.assertIs(c['ok'], False)
        self.assertIn('«', c['detail'])
        self.assertIn('Hello', c['detail'])

    def test_one_letter_line_ok(self):
        ocr = make_ocr(ocr_data([
            line('Hello world', [word('Hello', 0, 0, 50, 20),
                                  word('world', 55, 0, 50, 20)]),
        ]))
        self.assertIs(E.check_base_clean(self.png, ocr)['ok'], True)

    def test_no_ocr(self):
        self.assertIsNone(E.check_base_clean(self.png, None)['ok'])

    def test_no_text_lines_ok(self):
        ocr = make_ocr(ocr_data([line('', [])]))
        self.assertIs(E.check_base_clean(self.png, ocr)['ok'], True)

    def test_base_file_helper(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / 'state'
            folder = _manual_etalon(state, 'bf')
            bfile = folder / 'out' / 'base.png'
            bfile.write_bytes(b'x')
            bases = {'SP': {'prompt': 'x', 'file': str(bfile.relative_to(folder))}}
            p = E._base_file(bases, {'base': 'SP'}, folder, 'SP')
            self.assertIsInstance(p, Path)
            self.assertTrue(p.is_file())


# ---------------------------------------------------------------- один герой на серию

@unittest.skipUnless(HAVE_ETALON, SKIP_REASON)
class BaseRefTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.state = Path(self._tmp.name) / 'state'
        self.folder = _manual_etalon(self.state, 'br')
        pf = Path(self._tmp.name) / 'prompt.txt'
        pf.write_text('A calm clean empty scene.', encoding='utf-8')
        E.base('br', ['SP', 'SC', 'OO'], pf, self.state)

    def test_unknown_ref_is_error(self):
        with self.assertRaises(ValueError):
            E.base_link_ref('br', 'SP', 'NOPE', self.state)
        with self.assertRaises(ValueError):
            E.base_link_ref('br', 'NOPE', 'SP', self.state)

    def _with_picture(self):
        # Настоящий реестр образов не трогаем: тест не пишет в живое состояние завода.
        bfile = self.folder / 'out' / 'base.png'
        bfile.parent.mkdir(parents=True, exist_ok=True)
        bfile.write_bytes(b'x')
        bases = E._load_json(self.folder / 'bases.json')
        bases['SP']['file'] = str(bfile)
        E._write_json(self.folder / 'bases.json', bases)

    def test_link_ref_ok(self):
        self._with_picture()
        with mock.patch('refs.add', return_value=dict(id='R999')) as add:
            rec = E.base_link_ref('br', 'SC', 'SP', self.state)
        self.assertEqual(rec['ref'], 'SP')
        self.assertEqual(rec['ref_id'], 'R999')
        self.assertEqual(add.call_args[0][1], ['style'])
        self.assertTrue(add.call_args[0][2].startswith('own:'))
        saved = E._load_json(self.folder / 'bases.json')
        self.assertEqual(saved['SC']['ref'], 'SP')

    def test_base_batch_ref_without_file_is_error(self):
        bfile = self.folder / 'out' / 'base.png'
        bfile.write_bytes(b'x')
        bases = E._load_json(self.folder / 'bases.json')
        bases['SP']['file'] = str(bfile.relative_to(self.folder))
        bases['SC']['ref'] = 'OO'
        E._write_json(self.folder / 'bases.json', bases)
        with self.assertRaises(ValueError) as ctx:
            E.base_batch('br', 'BS-20261104-01', 'max',
                         'слова Max: один герой на серию', self.state)
        self.assertIn('сначала нарисуй основу OO', str(ctx.exception))

    def test_cmd_base_ref(self):
        self._with_picture()
        args = types.SimpleNamespace(state=str(self.state), id='br', name='SC', ref='SP',
                                     role='style', reviewer=None, evidence='')
        with mock.patch('refs.add', return_value=dict(id='R999')):
            self.assertEqual(E.cmd_base_ref(args), 0)


# ---------------------------------------------------------------- разнообразие

@unittest.skipUnless(HAVE_ETALON and HAVE_KIT, SKIP_REASON)
class VarietyTest(unittest.TestCase):
    def _setup(self, sp, sc, dst):
        state = Path(self._tmp.name) / 'state'
        folder = _manual_etalon(state, dst, size=(600, 800))
        out = folder / 'out'
        sp.save(out / 'SP.png')
        sc.save(out / 'SC.png')
        return state, folder

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)

    def test_identical_images_are_twins(self):
        img = Image.new('RGB', (100, 150), '#123456')
        state, folder = self._setup(img, img.copy(), 'vv1')
        res = E.variety('vv1', state)
        self.assertEqual(res['twins'], [('SP', 'SC')])
        self.assertEqual(res['pairs'][0]['dhash'], 0)
        self.assertEqual(res['same_base'], {})

    def test_noise_and_white_not_twins(self):
        noise = Image.effect_noise((100, 150), 80).convert('RGB')
        white = Image.new('RGB', (100, 150), 'white')
        state, folder = self._setup(noise, white, 'vv2')
        res = E.variety('vv2', state)
        self.assertEqual(res['twins'], [])
        self.assertEqual(len(res['pairs']), 1)

    def test_same_base_directions(self):
        state, folder = self._setup(
            Image.new('RGB', (100, 150), 'white'),
            Image.new('RGB', (100, 150), 'white'), 'vv3')
        copy = E._load_json(folder / 'copy.json', {}) or {}
        copy.update({'SP': {'base': 'HANDS'}, 'SC': {'base': 'HANDS'},
                     'LK': {'base': 'DESK'}})
        E._write_json(folder / 'copy.json', copy)
        res = E.variety('vv3', state)
        self.assertEqual(res['same_base']['HANDS'], ['SP', 'SC'])
        self.assertEqual(res['same_base']['DESK'], ['LK'])


# ---------------------------------------------------------------- наклон строк

@unittest.skipUnless(HAVE_KIT, SKIP_REASON)
class LineTiltsTest(unittest.TestCase):
    @staticmethod
    def _words_on_slope(text, slope_deg, step=100, w=50, h=40, y0=20):
        slope = math.tan(math.radians(slope_deg))
        words = []
        for k, t in enumerate(text.split()):
            x = k * step
            y = y0 + x * slope
            words.append({'text': t, 'bbox': [x, y, w, h]})
        return {'text': text, 'words': words}

    def test_angle_5_degrees(self):
        ev = {'lines': [self._words_on_slope('one two three four five six', 5.0)]}
        rows = textcheck.line_tilts(ev)
        self.assertEqual(len(rows), 1)
        self.assertAlmostEqual(rows[0]['angle'], 5.0, delta=0.2)
        tilted = textcheck.tilted_lines(ev, limit=3.0)
        self.assertEqual([r['text'] for r in tilted],
                         ['one two three four five six'])

    def test_three_words_not_counted(self):
        ev = {'lines': [self._words_on_slope('one two three', 45.0)]}
        self.assertEqual(textcheck.line_tilts(ev), [])
        self.assertEqual(textcheck.tilted_lines(ev, limit=3.0), [])

    def test_under_limit_ignored(self):
        ev = {'lines': [self._words_on_slope('a b c d e f g', 2.0)]}
        rows = textcheck.line_tilts(ev, min_words=4)
        self.assertEqual(len(rows), 1)
        self.assertEqual(textcheck.tilted_lines(ev, limit=3.0, min_words=4), [])


if __name__ == '__main__':
    unittest.main()