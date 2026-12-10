# -*- coding: utf-8 -*-
"""Тесты эталона (BRIEF-56C): замер, guide, шаблон, основы, партия, рендер, проверки,
сверка, одобрение, этапы. Без сети, Chrome и настоящего OCR: подставляются.

Запуск: python -m unittest tests.test_etalon
"""
import html
import json
import re
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'vendor'))

from PIL import Image, ImageDraw  # noqa: E402

import etalon as E  # noqa: E402

# vendor/PIL в песочнице может быть без собранного _imaging: etalon.py при импорте сам
# уберёт vendor из sys.path, если он сломан, поэтому PIL берём уже после импорта etalon.
from PIL import Image, ImageDraw  # noqa: E402


# ---------------------------------------------------------------- утилиты тестов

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


def make_etalon(state, id_='t1', w=600, h=800, ocr_lines=None, draw=None):
    """Создаёт образец и прогоняет new() с подставным OCR. Возвращает папку эталона."""
    if ocr_lines is None:
        ocr_lines = []
    folder = Path(state) / 'etalon' / id_
    samples = Path(state) / 'samples'
    samples.mkdir(parents=True, exist_ok=True)
    img = Image.new('RGB', (w, h), 'white')
    d = ImageDraw.Draw(img)
    if draw:
        draw(d, w, h)
    sample = samples / f'{id_}.png'
    img.save(sample)
    E.new(id_, state, sample, 'source-' + id_, ocr=make_ocr(ocr_data(ocr_lines)))
    return folder


def sample_with_blocks(d, w, h):
    """Красная плашка и три чёрные полоски «текста»: замер даёт 2 блока."""
    d.rectangle([350, 500, 550, 700], fill=(255, 0, 0))
    d.rectangle([24, 44, 124, 61], fill=(0, 0, 0))
    d.rectangle([24, 74, 124, 91], fill=(0, 0, 0))
    d.rectangle([24, 404, 154, 421], fill=(0, 0, 0))


def measure_ocr(scale=1):
    s = scale
    return [
        line('Hello world', [word('Hello', 40 * s, 80 * s, 110 * s, 50 * s),
                             word('world', 150 * s, 80 * s, 120 * s, 50 * s)]),
        line('Apple banana', [word('Apple', 40 * s, 140 * s, 110 * s, 50 * s),
                              word('banana', 150 * s, 140 * s, 140 * s, 50 * s)]),
        line('Footer text', [word('Footer', 40 * s, 800 * s, 120 * s, 50 * s),
                             word('text', 160 * s, 800 * s, 110 * s, 50 * s)]),
    ]


def set_template(state, id_, html_text):
    (E._folder(state, id_) / 'template.html').write_text(html_text, encoding='utf-8')


def set_copy(state, id_, texts_by_dir):
    folder = E._folder(state, id_)
    copy = E._load_json(folder / 'copy.json', {}) or {}
    copy.update(texts_by_dir)
    E._write_json(folder / 'copy.json', copy)


def set_base(state, id_, png_color='white', name='SP', size=(600, 800)):
    folder = E._folder(state, id_)
    out = folder / 'out'
    out.mkdir(parents=True, exist_ok=True)
    base_file = out / 'base.png'
    Image.new('RGB', size, png_color).save(base_file)
    bases = E._load_json(folder / 'bases.json', {}) or {}
    bases[name] = {'prompt': 'A calm clean empty scene.', 'batch': None,
                   'file': str(base_file.relative_to(folder))}
    E._write_json(folder / 'bases.json', bases)


def simple_template(slots, w=600, h=800, extra=''):
    """slots: список (имя, x, y, w). Шаблон с {{base}} и слотами."""
    divs = ''.join(
        f'<div class="t" data-slot="{name}" data-w="{ww}" '
        f'style="left:{x}px;top:{y}px;width:{ww}px;font-size:40px;color:#000">'
        f'{{{{{name}}}}}</div>' for name, x, y, ww in slots)
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<style>html,body{{margin:0;padding:0;width:{w}px;height:{h}px;'
            f'overflow:hidden;background:#fff}}</style></head>'
            f'<body><img src="{{{{base}}}}" style="position:absolute;inset:0;'
            f'width:{w}px;height:{h}px">{divs}{extra}</body></html>')


def slot_box(slot, x, y, w, h, fs=40, shrink=1.0, overflow=False, small=False):
    return {'slot': slot, 'x': x, 'y': y, 'w': w, 'h': h, 'orig': fs, 'font_size': fs,
            'shrink': shrink, 'overflow': overflow, 'small': small}


def make_runner(measure_slots, text_fill=(10, 10, 10), bg='white'):
    """Подставной рендер: рисует PNG нужного размера и отдаёт замер в <title>."""
    def runner(out, name, html_text, w, h, dump_dom=False):
        out = Path(out)
        out.mkdir(parents=True, exist_ok=True)
        (out / f'{name}.html').write_text(html_text, encoding='utf-8')
        png = out / f'{name}.png'
        im = Image.new('RGB', (w, h), bg)
        d = ImageDraw.Draw(im)
        for s in measure_slots or []:
            d.rectangle([s['x'] + 4, s['y'] + 8, s['x'] + s['w'] // 2, s['y'] + s['h'] // 2], fill=text_fill)
        im.save(png)
        if dump_dom:
            inner = html.escape(json.dumps({'slots': measure_slots or []}))
            dom = f'<html><head><title>{inner}</title></head><body></body></html>'
            return png, dom
        return png, None
    return runner


def empty_copy_policy():
    return lambda rec: []


def badge(name, result):
    for c in result['checks']:
        if c['name'] == name:
            return c
    return None


def re_strip_comments(text):
    return re.sub(r'<!--.*?-->', '', text, flags=re.S)


class EtalonTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.state = Path(self._tmp.name) / 'state'
        self.folder = make_etalon(self.state, 't1', 600, 800,
                                  ocr_lines=measure_ocr(2), draw=sample_with_blocks)

    def load(self, name):
        return E._load_json(E._folder(self.state, 't1') / name, {}) or {}


# ---------------------------------------------------------------- замер и new

class MeasureTest(EtalonTestCase):
    def test_blocks_merge_align_and_upscale(self):
        m = self.load('measure.json')
        self.assertEqual(m['size'], [600, 800])
        self.assertEqual(m['ratio'], '3:4')
        self.assertEqual(len(m['sha256']), 64)
        # маленькая картинка увеличивалась в 2 раза: координаты вернулись в исходные px
        self.assertEqual(m['blocks'][0]['box'], [40, 80, 250, 110])
        self.assertEqual(m['blocks'][1]['box'], [40, 800, 230, 50])
        self.assertEqual(m['blocks'][0]['text'], 'Hello world\nApple banana')
        self.assertEqual(m['blocks'][0]['lines'], 2)
        self.assertEqual(m['blocks'][0]['align'], 'left')
        self.assertEqual(m['blocks'][1]['text'], 'Footer text')
        self.assertEqual(len(m['blocks']), 2)

    def test_letters_vs_bg_black_on_white(self):
        m = self.load('measure.json')
        b = m['blocks'][0]
        self.assertTrue(b['bg'] in ('#ffffff', '#fefefe', '#fdfdfd'), b['bg'])
        dark = int(b['color'][1:3], 16) + int(b['color'][3:5], 16) + int(b['color'][5:7], 16)
        self.assertLess(dark, 90, b['color'])
        self.assertGreater(b['size_guess'], 10)

    def test_flat_region_found(self):
        m = self.load('measure.json')
        big = [r for r in m['flat_regions'] if r[2] * r[3] > 0.04 * 600 * 800]
        self.assertTrue(big, 'плоская область больше 4 % кадра не найдена')
        red = [r for r in m['flat_regions'] if r[4].startswith('#f8')]
        self.assertTrue(red, 'красная плашка не собрана в плоскую область')

    def test_clean_zones_and_corners(self):
        m = self.load('measure.json')
        self.assertTrue(m['clean_zones_pct'])
        self.assertEqual(len(m['corners']), 4)
        self.assertTrue(m['bg_guess'].startswith('#'))

    def test_new_same_sha_is_idempotent_and_different_is_error(self):
        same = E.new('t1', self.state, E._sample_path(self.folder), 'src',
                     ocr=make_ocr(ocr_data(measure_ocr(2))))
        self.assertEqual(same['id'], 't1')
        img = Image.new('RGB', (600, 800), 'blue')
        other = Path(self._tmp.name) / 'samples' / 'other.png'
        other.parent.mkdir(parents=True, exist_ok=True)
        img.save(other)
        with self.assertRaises(ValueError):
            E.new('t1', self.state, other, 'src')


class GuideAndTemplateTest(EtalonTestCase):
    def test_guide_png_size(self):
        guide = self.folder / 'guide.png'
        self.assertTrue(guide.is_file())
        self.assertEqual(list(Image.open(guide).size), [600, 800])

    def test_starter_template_slots_and_no_sample_text(self):
        m = self.load('measure.json')
        tpl = (self.folder / 'template.html').read_text(encoding='utf-8')
        self.assertEqual(tpl.count('data-slot='), len(m['blocks']))
        stripped = re_strip_comments(tpl)
        for b in m['blocks']:
            for piece in b['text'].splitlines():
                self.assertNotIn(piece, stripped)
        self.assertIn('{{base}}', tpl)
        self.assertIn('ETALON-FONTS', tpl)
        for b in m['blocks']:
            self.assertIn(b['text'], tpl)  # текст образца есть только в комментарии


# ---------------------------------------------------------------- основы

class BaseTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.state = Path(self._tmp.name) / 'state'
        make_etalon(self.state, 'b1', 1080, 1350, ocr_lines=measure_ocr(1))
        self.folder = E._folder(self.state, 'b1')
        self.prompt_file = Path(self._tmp.name) / 'prompt.txt'

    def test_nearest_ratio(self):
        self.assertEqual(E.nearest_ratio(1080, 1350), '4:5')
        self.assertEqual(E.nearest_ratio(1080, 1920), '9:16')
        self.assertEqual(E.nearest_ratio(1200, 1200), '1:1')

    def test_base_appends_frame_and_no_text(self):
        self.prompt_file.write_text('A calm clean empty scene with soft light.', encoding='utf-8')
        stored = E.base('b1', ['SP', 'SC'], self.prompt_file, self.state)
        for name in ('SP', 'SC'):
            prompt = stored[name]['prompt']
            self.assertTrue(prompt.startswith('Vertical 4:5 image, portrait frame.'), prompt)
            self.assertTrue(prompt.endswith('No text of any kind.'), prompt)
            self.assertIn('clean', prompt)

    def test_base_no_duplicate_frame(self):
        self.prompt_file.write_text('Vertical 4:5 image, portrait frame. Empty background.',
                                    encoding='utf-8')
        stored = E.base('b1', ['SP'], self.prompt_file, self.state)
        self.assertEqual(stored['SP']['prompt'].count('Vertical 4:5 image'), 1)


class BaseBatchTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.state = Path(self._tmp.name) / 'state'
        make_etalon(self.state, 'bb', 1080, 1350, ocr_lines=measure_ocr(1))
        self.folder = E._folder(self.state, 'bb')
        pf = Path(self._tmp.name) / 'p.txt'
        pf.write_text('A calm clean empty scene.', encoding='utf-8')
        E.base('bb', ['SP', 'SC'], pf, self.state)
        # SP уже «готовая» основа: у неё есть картинка -> в партию не попадает
        set_base(self.state, 'bb', name='SP', size=(1080, 1350))

    def test_batch_only_bases_without_file_and_preflight(self):
        batch = E.base_batch('bb', 'BS-20261104-01', 'max', 'слова Max: рисуем основы по образцу',
                             self.state)
        self.assertEqual(len(batch['items']), 1)
        item = batch['items'][0]
        self.assertEqual(item['scene_source'], 'base:SC')
        self.assertEqual(item['ratio'], '4:5')
        self.assertTrue(item['id'].endswith('_v1_4x5'))
        bdir = self.folder / 'out' / 'BS-20261104-01'
        self.assertTrue((bdir / 'batch.json').is_file())
        # preflight уже прошёл внутри base_batch и сохранённая партия снова его проходит
        import pain_matrix as M
        saved = E._load_json(bdir / 'batch.json')
        self.assertEqual(M.preflight(saved, bdir), [])
        bases = E._load_json(self.folder / 'bases.json')
        self.assertEqual(bases['SC']['batch'], 'BS-20261104-01')
        self.assertIsNone(bases['SP']['batch'])

    def test_ids_unique(self):
        pf = Path(self._tmp.name) / 'p2.txt'
        pf.write_text('A calm clean empty scene.', encoding='utf-8')
        E.base('bb', ['LK', 'FS', 'DB'], pf, self.state)
        batch = E.base_batch('bb', 'BS-20261104-02', 'max', 'слова Max: рисуем основы по образцу',
                             self.state)
        ids = [it['id'] for it in batch['items']]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(ids), 4)  # SC из setUp и три новые
        from core import ID_RE
        self.assertTrue(all(ID_RE.fullmatch(i) for i in ids), ids)
        self.assertTrue(all(i.endswith('_v1_4x5') for i in ids))

    def test_base_link_missing_image_is_error_then_links(self):
        E.base_batch('bb', 'BS-20261104-03', 'max', 'слова Max: рисуем основы по образцу',
                     self.state)
        bdir = self.folder / 'out' / 'BS-20261104-03'
        with self.assertRaises(ValueError):
            E.base_link('bb', 'BS-20261104-03', self.state)
        img = bdir / 'img'
        img.mkdir(parents=True)
        saved = E._load_json(bdir / 'batch.json')
        Image.new('RGB', (10, 10), 'white').save(img / (saved['items'][0]['id'] + '.png'))
        linked = E.base_link('bb', 'BS-20261104-03', self.state)
        self.assertEqual(linked, ['SC'])
        bases = E._load_json(self.folder / 'bases.json')
        self.assertTrue(bases['SC']['file'].endswith('.png'))


# ---------------------------------------------------------------- рендер и проверки

class RenderTest(EtalonTestCase):
    def setUp(self):
        super().setUp()
        set_template(self.state, 't1', simple_template([('t1', 10, 10, 200)]))
        set_copy(self.state, 't1', {'SP': {'t1': 'Stop robocalls', 'base': 'SP'}})
        set_base(self.state, 't1')
        self.clean_ocr = make_ocr(ocr_data([
            line('Stop robocalls', [word('Stop', 10, 10, 60, 20),
                                    word('robocalls', 80, 10, 120, 20)])]))

    def render(self, slots, runner=None, **kw):
        runner = runner or make_runner(slots)
        return E.render('t1', 'SP', runner=runner, state=self.state,
                        ocr=self.clean_ocr, copy_policy_fn=empty_copy_policy(), **kw)[0]

    def test_full_pipeline_ok(self):
        res = self.render([slot_box('t1', 10, 10, 200, 40)])
        self.assertTrue(res['ok'])
        by_name = {c['name']: c for c in res['checks']}
        self.assertTrue(by_name['size_same']['ok'])
        self.assertTrue(by_name['no_overflow']['ok'])
        self.assertTrue(by_name['text_overlap']['ok'])
        self.assertTrue(by_name['readable_on_phone']['ok'])
        self.assertTrue(by_name['contrast']['ok'])
        self.assertTrue(by_name['copy_policy']['ok'])
        self.assertTrue(by_name['ocr_reads']['ok'])
        self.assertTrue(by_name['no_sample_text']['ok'])
        self.assertTrue(by_name['no_foreign_brand']['ok'])
        self.assertTrue((self.folder / 'out' / 'SP.png').is_file())
        self.assertTrue((self.folder / 'out' / 'SP.json').is_file())

    def test_unfilled_slot_is_error(self):
        set_template(self.state, 't1',
                     simple_template([('t1', 10, 10, 100), ('t2', 10, 60, 100)]))
        set_copy(self.state, 't1', {'SP': {'t1': 'x', 'base': 'SP'}})
        with self.assertRaises(ValueError):
            self.render([slot_box('t1', 10, 10, 100, 20)])

    def test_html_escape_and_br(self):
        set_copy(self.state, 't1', {'SP': {'t1': '<b>hi</b>\nline', 'base': 'SP'}})
        self.render([slot_box('t1', 10, 10, 200, 40)])
        page = (self.folder / 'out' / 'SP.html').read_text(encoding='utf-8')
        self.assertIn('&lt;b&gt;hi&lt;/b&gt;<br>line', page)

    def test_all_without_approval_is_error(self):
        with self.assertRaises(ValueError):
            E.render('t1', 'all', runner=make_runner([]), state=self.state,
                     ocr=self.clean_ocr, copy_policy_fn=empty_copy_policy())

    def test_overflow_fails(self):
        res = self.render([slot_box('t1', 10, 10, 200, 40, overflow=True)])
        self.assertFalse(badge('no_overflow', res)['ok'])
        self.assertFalse(res['ok'])

    def test_shrink_below_60_fails(self):
        res = self.render([slot_box('t1', 10, 10, 200, 40, fs=40, shrink=0.5)])
        self.assertFalse(badge('no_overflow', res)['ok'])

    def test_small_font_fails_readable(self):
        res = self.render([slot_box('t1', 10, 10, 200, 40, fs=10)])
        self.assertFalse(badge('readable_on_phone', res)['ok'])

    def test_small_flag_is_excused(self):
        res = self.render([slot_box('t1', 10, 10, 200, 40, fs=10, small=True)])
        self.assertTrue(badge('readable_on_phone', res)['ok'])

    def test_overlap_fails(self):
        slots = [slot_box('t1', 10, 10, 200, 40), slot_box('t2', 180, 30, 200, 40)]
        set_template(self.state, 't1', simple_template([
            ('t1', 10, 10, 200), ('t2', 180, 30, 200)]))
        set_copy(self.state, 't1', {'SP': {'t1': 'one', 't2': 'two', 'base': 'SP'}})
        res = self.render(slots)
        self.assertFalse(badge('text_overlap', res)['ok'])

    def test_low_contrast_on_real_png_fails(self):
        slots = [slot_box('t1', 10, 10, 200, 40)]
        runner = make_runner(slots, text_fill=(240, 240, 240), bg='white')
        res = E.render('t1', 'SP', runner=runner, state=self.state, ocr=self.clean_ocr,
                       copy_policy_fn=empty_copy_policy())[0]
        self.assertFalse(badge('contrast', res)['ok'])

    def test_copy_policy_stub_fails(self):
        def bad(rec):
            return ['number:900']
        res = E.render('t1', 'SP', runner=make_runner([slot_box('t1', 10, 10, 200, 40)]),
                       state=self.state, ocr=self.clean_ocr, copy_policy_fn=bad)[0]
        self.assertFalse(badge('copy_policy', res)['ok'])
        self.assertIn('900', badge('copy_policy', res)['detail'])

    def test_extra_copy_slot_warns(self):
        set_copy(self.state, 't1', {'SP': {'t1': 'x', 'extra': 'y', 'base': 'SP'}})
        res = self.render([slot_box('t1', 10, 10, 200, 40)])
        self.assertTrue(any('extra' in w for w in res['warnings']))


class NoSampleTextTest(EtalonTestCase):
    def _png(self):
        png = self.folder / 'out' / 'x.png'
        png.parent.mkdir(parents=True, exist_ok=True)
        Image.new('RGB', (10, 10), 'white').save(png)
        return png

    def test_three_consecutive_words_fail(self):
        png = self._png()
        blocks = [{'text': 'one two three four', 'box': [0, 0, 10, 10]}]
        ocr = make_ocr(ocr_data([line('one two three', [word('one', 0, 0, 5, 5),
                                                        word('two', 5, 0, 5, 5),
                                                        word('three', 10, 0, 5, 5)])]))
        c = E.check_no_sample_text(png, blocks, ocr)
        self.assertFalse(c['ok'])

    def test_two_words_pass(self):
        png = self._png()
        blocks = [{'text': 'one two three four', 'box': [0, 0, 10, 10]}]
        ocr = make_ocr(ocr_data([line('one two', [word('one', 0, 0, 5, 5),
                                                  word('two', 5, 0, 5, 5)])]))
        c = E.check_no_sample_text(png, blocks, ocr)
        self.assertTrue(c['ok'])


# ---------------------------------------------------------------- сверка и одобрение

class CompareApproveTest(EtalonTestCase):
    def _put_ours(self, color):
        ours = self.folder / 'out' / 'SP.png'
        ours.parent.mkdir(parents=True, exist_ok=True)
        Image.new('RGB', (600, 800), color).save(ours)

    def test_compare_same_image_too_close(self):
        (self.folder / 'out').mkdir(exist_ok=True)
        sample = E._sample_path(self.folder)
        Image.open(sample).convert('RGB').save(self.folder / 'out' / 'SP.png')
        res = E.compare('t1', 'SP', ocr=make_ocr(ocr_data([])), state=self.state)
        self.assertTrue(res['compare']['too_close'])
        self.assertEqual(res['compare']['dhash_distance'], 0)
        self.assertTrue((self.folder / 'out' / 'compare_SP.png').is_file())

    def test_compare_different_image_not_too_close(self):
        self._put_ours('black')
        res = E.compare('t1', 'SP', ocr=make_ocr(ocr_data([])), state=self.state)
        self.assertFalse(res['compare']['too_close'])
        self.assertIn('size_same', res['compare'])
        self.assertTrue((self.folder / 'out' / 'compare_SP.png').is_file())

    def test_approve_short_evidence_error(self):
        with self.assertRaises(ValueError):
            E.approve('t1', 'claude', 'коротко', self.state)

    def test_approve_without_compare_error_then_works(self):
        with self.assertRaises(ValueError):
            E.approve('t1', 'claude', 'достаточно длинное evidence для теста', self.state)
        self._put_ours('white')
        E.compare('t1', 'SP', ocr=make_ocr(ocr_data([])), state=self.state)
        etalon = E.approve('t1', 'max', 'слова Max: направление одобрено после сверки рядом',
                           self.state)
        self.assertEqual(etalon['stage'], 'approved')
        self.assertEqual(etalon['approved']['by'], 'max')
        self.assertIn('слова Max', etalon['history'][-1]['note'])

    def test_approve_refuses_copy_that_failed_the_check(self):
        # 05.11: сборка писала «НАДО ПРАВИТЬ», а одобрение и дальнейшая работа этого не видели
        self._put_ours('white')
        E.compare('t1', 'SP', ocr=make_ocr(ocr_data([])), state=self.state)
        result = self.folder / 'out' / 'SP.json'
        result.write_text(json.dumps({'direction': 'SP', 'stage': 'render', 'checks': [{'name': 'copy_policy', 'ok': False, 'detail': 'lint:medicare'}]}), encoding='utf-8')
        with self.assertRaises(ValueError) as ctx:
            E.approve('t1', 'max', 'слова Max: направление одобрено после сверки рядом', self.state)
        self.assertIn('lint:medicare', str(ctx.exception))
        result.write_text(json.dumps({'direction': 'SP', 'stage': 'render', 'checks': [{'name': 'copy_policy', 'ok': True, 'detail': 'чисто'}]}), encoding='utf-8')
        self.assertEqual(E.approve('t1', 'max', 'слова Max: направление одобрено после сверки рядом', self.state)['stage'], 'approved')

    def test_render_all_after_approval(self):
        self._put_ours('white')
        E.compare('t1', 'SP', ocr=make_ocr(ocr_data([])), state=self.state)
        E.approve('t1', 'claude', 'слова одобрения: направление matches образец', self.state)
        set_base(self.state, 't1')
        set_template(self.state, 't1', simple_template([('t1', 10, 10, 200)]))
        set_copy(self.state, 't1', {d: {'t1': 'text ' + d, 'base': 'SP'} for d in E.DIRECTIONS})
        res = E.render('t1', 'all', runner=make_runner([slot_box('t1', 10, 10, 200, 40)]),
                       state=self.state, ocr=lambda path: None,
                       copy_policy_fn=empty_copy_policy())
        self.assertEqual(len(res), 6)
        self.assertTrue(all(r['ok'] for r in res))


# ---------------------------------------------------------------- этапы и статус

class StagesTest(EtalonTestCase):
    def test_stages_in_order_and_next_step(self):
        folder = E._folder(self.state, 't1')
        etalon = self.load('etalon.json')
        self.assertEqual(etalon['stage'], 'sample')
        self.assertEqual(E.stage_of(folder), 'template')
        report = E.status_report(folder)
        self.assertTrue(report['next'])
        self.assertIn('base', report['next'])

        pf = Path(self._tmp.name) / 'p.txt'
        pf.write_text('A calm clean empty scene.', encoding='utf-8')
        E.base('t1', ['SP'], pf, self.state)
        self.assertEqual(E.stage_of(folder), 'base')
        self.assertIn('base-batch', E.status_report(folder)['next'])

        set_template(self.state, 't1', simple_template([('t1', 10, 10, 200)]))
        set_copy(self.state, 't1', {'SP': {'t1': 'x', 'base': 'SP'}})
        set_base(self.state, 't1')
        E.render('t1', 'SP', runner=make_runner([slot_box('t1', 10, 10, 200, 40)]),
                 state=self.state, ocr=make_ocr(ocr_data([])),
                 copy_policy_fn=empty_copy_policy())
        self.assertEqual(E.stage_of(folder), 'render')
        self.assertIn('compare', E.status_report(folder)['next'])

        E.compare('t1', 'SP', ocr=make_ocr(ocr_data([])), state=self.state)
        self.assertEqual(E.stage_of(folder), 'compare')
        self.assertIn('approve', E.status_report(folder)['next'])

        E.approve('t1', 'claude', 'слова одобрения: направление matches образец', self.state)
        self.assertEqual(E.stage_of(folder), 'approved')
        self.assertIn('all', E.status_report(folder)['next'])


class ListStatusCmdTest(EtalonTestCase):
    def test_cmd_list_and_cmd_status(self):
        args = types.SimpleNamespace(state=str(self.state), json=False, id='t1')
        self.assertEqual(E.cmd_status(args), 0)
        args_list = types.SimpleNamespace(state=str(self.state), json=False)
        self.assertEqual(E.cmd_list(args_list), 0)


if __name__ == '__main__':
    unittest.main()