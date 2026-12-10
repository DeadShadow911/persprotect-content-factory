# -*- coding: utf-8 -*-
"""Тесты адаптации статики: без сети и браузера, через подставные vision/write/shot/fetch."""
import json
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import adapt_static  # noqa: E402

ROOT = Path(adapt_static.__file__).resolve().parent
LANGUAGE = json.loads((ROOT / 'presets' / 'product_language.json').read_text(encoding='utf-8'))
TRUTH = json.loads((ROOT / 'presets' / 'product_truth.json').read_text(encoding='utf-8'))


def _ad(i, niche, domain, score, kind='static'):
    return dict(id=i, niche=niche, domain=domain, brand='Brand' + i, score=score, days=2,
                hooks=[], kind=kind, img='', body='Sample body text for ' + i, countries=['US'])


class TopTest(unittest.TestCase):
    def test_filter_sort_per_domain(self):
        ads = [
            _ad('1', 'spam', 'a.com', 90),
            _ad('2', 'spam', 'a.com', 80),
            _ad('3', 'spam', 'a.com', 70),
            _ad('4', 'spam', 'b.com', 60),
            _ad('5', 'scam', 'a.com', 95),
            _ad('6', 'spam', 'a.com', 50, kind='video'),
        ]
        rows = adapt_static.top(ads, kind='static', niche='spam', per_domain=2, limit=10)
        self.assertEqual([r['id'] for r in rows], ['1', '2', '4'])
        rows2 = adapt_static.top(ads, kind='static', niche='spam', per_domain=2, limit=2)
        self.assertEqual([r['id'] for r in rows2], ['1', '2'])
        rows3 = adapt_static.top(ads, kind='static', per_domain=2)
        self.assertEqual([r['id'] for r in rows3], ['5', '1', '4'])
        # видео отсекается при kind='static'
        self.assertEqual(adapt_static.top(ads, kind='video', per_domain=10), [_ad('6', 'spam', 'a.com', 50, kind='video')])


class AdsFromTest(unittest.TestCase):
    def test_skip_inactive_and_unscored(self):
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            (folder / 'spam__facebook.json').write_text(json.dumps({
                'niche': 'spam', 'domain': 'facebook.com', 'total': 3,
                'ads': [
                    {'ad_id': 'a1', 'is_active': True, 'body': 'hello', 'display_format': 'static',
                     'video_url': '', 'preview_url': 'http://x/a.jpg', 'page_name': 'Brand',
                     'countries': ['US'],
                     'adheart': {'badges': {'general': 87.5}, 'active_days': 12, 'hooks': ['h'],
                                 'likes': 3}},
                    {'ad_id': 'a2', 'is_active': False, 'body': 'x',
                     'adheart': {'badges': {'general': 50}}},
                    {'ad_id': 'a3', 'is_active': True, 'body': 'y', 'video_url': 'http://x/v.mp4'},
                ],
            }), encoding='utf-8')
            ads = adapt_static.ads_from(folder)
        self.assertEqual(len(ads), 1)
        a = ads[0]
        self.assertEqual(a['id'], 'a1')
        self.assertEqual(a['niche'], 'spam')
        self.assertEqual(a['domain'], 'facebook.com')
        self.assertEqual(a['brand'], 'Brand')
        self.assertEqual(a['score'], 87.5)
        self.assertEqual(a['days'], 12)
        self.assertEqual(a['kind'], 'static')
        self.assertEqual(a['img'], 'http://x/a.jpg')


class ParseLayoutTest(unittest.TestCase):
    def test_garbage(self):
        for bad in (None, {}, {'blocks': []}, {'blocks': [{'role': 'sub'}]}, 'text'):
            with self.assertRaises(ValueError):
                adapt_static.parse_layout(bad)

    def test_normalize(self):
        data = {
            'ratio_w': '9', 'ratio_h': 16,
            'background': {'kind': 'weird', 'colors': ['red', '#abc', '#12ffab']},
            'needs_photo': 'yes',
            'scene': 'phone on a table',
            'blocks': [
                {'role': 'headline', 'x': -5, 'y': 30, 'w': 200, 'h': 5, 'font': 'gothic',
                 'weight': 1000, 'color': 'red', 'bg': 'nope', 'align': 'middle',
                 'upper': 1, 'text': 'Hi'},
                {'role': 'logo', 'x': 10, 'y': 10, 'w': 20, 'h': 8, 'font': 'serif'},
                {'role': 'note', 'x': 80, 'y': 50, 'w': 50, 'h': 10},
            ],
        }
        layout = adapt_static.parse_layout(data)
        blocks = layout['blocks']
        self.assertEqual([b['role'] for b in blocks], ['logo', 'headline', 'note'])  # по y сверху вниз
        head = blocks[1]
        self.assertEqual(head['x'], 0)          # сжат с -5
        self.assertEqual(head['w'], 100)        # сжат с 200, x+w = 100
        self.assertEqual(head['y'], 30)
        self.assertEqual(head['font'], 'sans')  # неизвестный font
        self.assertEqual(head['weight'], 900)   # сжат в 400-900
        self.assertEqual(head['color'], '#000000')
        self.assertEqual(head['bg'], '')
        self.assertEqual(head['align'], 'left')
        self.assertTrue(head['upper'])
        note = blocks[2]
        self.assertEqual(note['x'], 80)
        self.assertEqual(note['w'], 20)         # x+w не больше 100
        self.assertEqual(layout['background']['kind'], 'solid')   # неизвестный kind
        self.assertEqual(layout['background']['colors'], ['#abc', '#12ffab'])
        self.assertTrue(layout['needs_photo'])
        self.assertEqual(layout['ratio_w'], 9)
        self.assertEqual(layout['ratio_h'], 16)

    def test_no_colors_default_black(self):
        layout = adapt_static.parse_layout({
            'blocks': [{'role': 'headline', 'w': 50, 'h': 10, 'text': 'x'}],
        })
        self.assertEqual(layout['background']['colors'], ['#000000'])
        b = layout['blocks'][0]
        self.assertEqual(b['role'], 'headline')
        self.assertEqual(b['x'], 0)
        self.assertEqual(b['w'], 50)


class FontPxTest(unittest.TestCase):
    def test_fits_and_deterministic(self):
        text = 'A fairly long line of copy that surely wraps over several rows'
        size = adapt_static.font_px(text, 300, 120)
        self.assertGreaterEqual(size, 12)
        self.assertLessEqual(size, 400)
        lines = math.ceil(len(text) * 0.52 * size / 300)
        self.assertLessEqual(lines * 1.15 * size, 120)
        self.assertEqual(adapt_static.font_px(text, 300, 120), size)
        # больше высота -> не меньший кегль
        self.assertGreaterEqual(adapt_static.font_px(text, 300, 400), size)
        # upper уже -> кегль не больше, condensed уже -> кегль не меньше
        up = adapt_static.font_px(text.upper(), 300, 120, upper=True)
        self.assertLessEqual(up, adapt_static.font_px(text.upper(), 300, 120))
        cond = adapt_static.font_px(text, 300, 120, condensed=True)
        self.assertGreaterEqual(cond, size)

    def test_one_line_fits_width(self):
        text = 'Start now'
        one = adapt_static.font_px(text, 100, 200, one_line=True)
        self.assertGreaterEqual(one, 12)
        self.assertLessEqual(len(text) * 0.52 * one, 100)          # влезает по ширине
        many = adapt_static.font_px(text, 100, 200)
        self.assertLessEqual(one, many)                            # одна строка никогда не больше
        self.assertEqual(adapt_static.font_px(text, 100, 200, one_line=True), one)  # детерминированно

    def test_size_of_even(self):
        w, h = adapt_static.size_of({'ratio_w': 9, 'ratio_h': 16})
        self.assertEqual(w % 2, 0)
        self.assertEqual(h % 2, 0)
        self.assertEqual((w, h), (1080, 1920))
        w, h = adapt_static.size_of({'ratio_w': 1, 'ratio_h': 1}, long_side=1000)
        self.assertEqual((w, h), (1000, 1000))


class RenderHtmlTest(unittest.TestCase):
    def _layout(self):
        return {
            'ratio_w': 1, 'ratio_h': 1,
            'background': {'kind': 'solid', 'colors': ['#ffffff']},
            'needs_photo': False, 'scene': '',
            'blocks': [
                {'role': 'headline', 'x': 10, 'y': 10, 'w': 80, 'h': 30, 'font': 'sans',
                 'weight': 700, 'color': '#000000', 'bg': '', 'align': 'left',
                 'upper': False, 'text': 'x'},
                {'role': 'sub', 'x': 10, 'y': 50, 'w': 80, 'h': 30, 'font': 'sans',
                 'weight': 400, 'color': '#000000', 'bg': '#eeeeee', 'align': 'center',
                 'upper': False, 'text': 'y'},
            ],
        }

    def test_escape_and_skip_empty(self):
        page = adapt_static.render_html(
            self._layout(), ['Big <script>alert(1)</script> head', ''])
        self.assertIn('&lt;script&gt;', page)
        self.assertEqual(page.count('<script>'), 1)  # только свой подбор шрифта, текст рекламы экранирован
        self.assertEqual(page.count('position:absolute'), 1)  # пустой блок не выводится
        self.assertIn('https://fonts.googleapis.com/css2?', page)
        self.assertIn('background:#ffffff', page)

    def test_gradient_and_base(self):
        layout = self._layout()
        layout['background'] = {'kind': 'gradient', 'colors': ['#ff0000', '#0000ff']}
        page = adapt_static.render_html(layout, ['Ok', ''])
        self.assertIn('linear-gradient(180deg, #ff0000, #0000ff)', page)

    def test_caption_nowrap_one_line(self):
        layout = adapt_static.parse_layout({
            'blocks': [
                {'role': 'headline', 'x': 10, 'y': 10, 'w': 80, 'h': 20, 'bg': '#111111', 'text': 'Head'},
                {'role': 'eyebrow', 'x': 10, 'y': 35, 'w': 50, 'h': 8, 'bg': '#000000', 'text': 'TRENDING'},
                {'role': 'cta', 'x': 10, 'y': 50, 'w': 60, 'h': 10, 'bg': '#ffcc00', 'text': 'Start now'},
                {'role': 'logo', 'x': 10, 'y': 70, 'w': 50, 'h': 10, 'bg': '#ffffff', 'text': 'Brand'},
                {'role': 'eyebrow', 'x': 10, 'y': 85, 'w': 50, 'h': 8, 'bg': '#000000', 'text': 'two\nlines'},
            ],
        })
        page = adapt_static.render_html(layout, ['Head', 'TRENDING', 'Start now', 'PersProtect', 'two lines'])
        # nowrap только у eyebrow/cta/logo с плашкой, чей текст в образце без перевода строки
        self.assertEqual(page.count('white-space:nowrap'), 3)
        self.assertIn('font-size:', page)

    def test_scrim_css_borders_and_color(self):
        layout = self._layout()
        layout['background'] = {'kind': 'photo', 'colors': ['#123456']}
        # logo и note в границы затемнения не входят: даже далеко внизу не сдвигают bottom
        layout['blocks'].append({'role': 'logo', 'x': 5, 'y': 90, 'w': 20, 'h': 8, 'font': 'sans',
                                 'weight': 700, 'color': '#000000', 'bg': '', 'align': 'left',
                                 'upper': False, 'text': 'logo'})
        css = adapt_static.scrim_css(layout)
        self.assertIn('linear-gradient(180deg', css)
        self.assertIn('rgba(18,52,86,0.86)', css)   # первый цвет background.colors
        self.assertIn('rgba(0,0,0,0) 2.0%', css)    # прозрачно до top-8 (top=10)
        self.assertIn('10.0%', css)                 # верхняя граница блоков (headline y=10)
        self.assertIn('80.0%', css)                 # нижняя граница блоков (sub y=50+h=30)
        self.assertIn('rgba(0,0,0,0) 88.0%', css)   # прозрачно после bottom+8
        self.assertNotIn('98.0%', css)              # logo не считается
        # без цветов — #111111
        layout['background'] = {'kind': 'photo', 'colors': []}
        self.assertIn('rgba(17,17,17,0.86)', adapt_static.scrim_css(layout))

    def test_scrim_layer_only_for_base_uri(self):
        layout = self._layout()
        layout['background'] = {'kind': 'photo', 'colors': ['#123456']}
        plain = adapt_static.render_html(layout, ['Ok', ''])
        self.assertNotIn('linear-gradient', plain)          # без фото слоя затемнения нет
        page = adapt_static.render_html(layout, ['Ok', ''], base_uri='base.jpg')
        self.assertIn('linear-gradient(180deg', page)       # слой есть только при base_uri
        self.assertIn('rgba(0,0,0,0)', page)
        self.assertLess(page.index('rgba(0,0,0,0)'), page.index('>Ok<'))  # над фоном, под shapes/текстом


class ParseCopyTest(unittest.TestCase):
    def _layout(self):
        return adapt_static.parse_layout({
            'blocks': [
                {'role': 'headline', 'x': 0, 'y': 0, 'w': 100, 'h': 30},
                {'role': 'logo', 'x': 0, 'y': 40, 'w': 20, 'h': 10},
                {'role': 'note', 'x': 0, 'y': 60, 'w': 100, 'h': 5},
                {'role': 'sub', 'x': 0, 'y': 70, 'w': 80, 'h': 20},
            ],
        })

    def test_logo_and_note(self):
        layout = self._layout()
        texts = adapt_static.parse_copy({'blocks': [{'i': 0, 'text': 'Headline here'}]}, layout)
        self.assertEqual(len(texts), 4)
        self.assertEqual(texts[0], 'Headline here')
        self.assertEqual(texts[1], 'PersProtect')
        self.assertEqual(texts[2], '')
        self.assertEqual(texts[3], '')

    def test_headline_required(self):
        layout = self._layout()
        with self.assertRaises(ValueError):
            adapt_static.parse_copy({'blocks': [{'i': 1, 'text': 'logo jailbreak'}]}, layout)


class AdapterTest(unittest.TestCase):
    def _search(self, folder):
        (folder / 'spam__facebook.json').write_text(json.dumps({
            'niche': 'spam', 'domain': 'facebook.com', 'total': 1,
            'ads': [{
                'ad_id': 'ad_1', 'is_active': True, 'body': 'their words', 'display_format': 'static',
                'video_url': '', 'preview_url': 'http://x/ref.jpg', 'page_name': 'Brand',
                'countries': ['US'],
                'adheart': {'badges': {'general': 90.0}, 'active_days': 12, 'hooks': ['h'], 'likes': 1},
            }],
        }), encoding='utf-8')
        return adapt_static.ads_from(folder)[0]

    @staticmethod
    def _layout(needs_photo=False):
        return {
            'ratio_w': 1, 'ratio_h': 1,
            'background': {'kind': 'solid', 'colors': ['#f2f2f2']},
            'needs_photo': needs_photo, 'scene': 'a phone on a table',
            'blocks': [
                {'role': 'headline', 'x': 10, 'y': 10, 'w': 80, 'h': 30, 'font': 'sans',
                 'weight': 700, 'color': '#000000', 'bg': '', 'align': 'center',
                 'upper': False, 'text': 'old'},
                {'role': 'cta', 'x': 30, 'y': 70, 'w': 40, 'h': 12, 'font': 'sans',
                 'weight': 600, 'color': '#111111', 'bg': '', 'align': 'center',
                 'upper': True, 'text': 'old cta'},
            ],
        }

    @staticmethod
    def _copy():
        return {'blocks': [
            {'i': 0, 'text': 'Protect everything you do and own online'},
            {'i': 1, 'text': 'Start now'},
        ]}

    def _run(self, needs_photo, base=None):
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td) / 'search'
            folder.mkdir()
            ad = self._search(folder)
            out = Path(td) / 'out'
            seen = {}

            def fetch(url, path):
                seen['fetch'] = True
                Path(path).write_bytes(b'jpg')
                return path

            def vision(prompt, path):
                seen['vision'] = True
                self.assertTrue(Path(path).exists())
                return self._layout(needs_photo)

            def write(prompt):
                seen['write'] = True
                return self._copy()

            def shot(name, html_text, w, h):
                seen['shot'] = True
                self.assertIn('Protect everything', html_text)
                return str(out / f'{name}.png')

            result = adapt_static.adapt(ad, 'SP', vision=vision, write=write, shot=shot,
                                        out=out, language=LANGUAGE, truth=TRUTH,
                                        base=base, fetch=fetch)
            json_path = out / f"ad_1_SP.json"
            saved = json.loads(json_path.read_text(encoding='utf-8')) if json_path.exists() else None
            return result, saved, sorted(p.name for p in out.iterdir()), seen

    def test_ok(self):
        result, saved, files, seen = self._run(needs_photo=False)
        self.assertEqual(result['status'], 'ok')
        for key in ('ad', 'layout', 'texts', 'policy', 'status'):
            self.assertIn(key, result)
        self.assertEqual(result['texts'][1], 'Start now')
        self.assertEqual(result['texts'][0], 'Protect everything you do and own online')
        self.assertIn('ad_1_SP.json', files)
        self.assertIn('ad_1_ref.jpg', files)
        self.assertEqual(saved['status'], 'ok')
        self.assertEqual(saved['ad']['id'], 'ad_1')
        for name in ('fetch', 'vision', 'write', 'shot'):
            self.assertTrue(seen[name], name)

    def test_ok_with_base_on_photo(self):
        # фото требуется, но base дан -> ok
        result, saved, files, seen = self._run(needs_photo=True, base='stub/base.jpg')
        self.assertEqual(result['status'], 'ok')
        self.assertNotIn('base_prompt', result)

    def test_needs_base(self):
        result, saved, files, seen = self._run(needs_photo=True)
        self.assertEqual(result['status'], 'needs_base')
        self.assertIn('base_prompt', result)
        self.assertIn('a phone on a table', result['base_prompt'])
        self.assertIn('no text, no brands, no logos', result['base_prompt'])
        self.assertIn('ad_1_SP.json', files)
        self.assertEqual(saved['status'], 'needs_base')
        self.assertIn('base_prompt', saved)


def _short_ad(ad_id='ad_2'):
    return dict(id=ad_id, niche='spam', domain='x.com', brand='B', score=90.0, days=2, hooks=[],
                kind='static', img='http://x/ref.jpg', body='', countries=['US'])


def _short_layout():
    return {
        'ratio_w': 1, 'ratio_h': 1,
        'background': {'kind': 'solid', 'colors': ['#f2f2f2']},
        'needs_photo': False, 'scene': '',
        'blocks': [
            {'role': 'headline', 'x': 10, 'y': 10, 'w': 80, 'h': 30, 'font': 'sans',
             'weight': 700, 'color': '#000000', 'bg': '', 'align': 'center',
             'upper': False, 'text': 'STOP CRIME'},
            {'role': 'sub', 'x': 10, 'y': 45, 'w': 80, 'h': 20, 'font': 'sans',
             'weight': 400, 'color': '#111111', 'bg': '', 'align': 'center',
             'upper': False, 'text': 'BEFORE IT STARTS'},
            {'role': 'cta', 'x': 30, 'y': 70, 'w': 40, 'h': 12, 'font': 'sans',
             'weight': 600, 'color': '#111111', 'bg': '', 'align': 'center',
             'upper': True, 'text': 'Start now'},
        ],
        'shapes': [],
    }


class OverLengthTest(unittest.TestCase):
    def test_limit_is_original_plus_twenty_and_floor_twelve(self):
        self.assertEqual(adapt_static.length_limit(''), 12)          # минимум 12 символов
        self.assertEqual(adapt_static.length_limit('STOP CRIME'), 12)  # 10 символов + 20 % < 12
        self.assertEqual(adapt_static.length_limit('BEFORE IT STARTS'), 20)  # 16 символов

    def test_numbers_of_long_blocks(self):
        layout = _short_layout()
        texts = ['STOP CRIME', 'BEFORE IT STARTS', 'Start now']
        self.assertEqual(adapt_static.over_length(layout, texts), [])
        texts = ['Stop crime, scam texts and fake calls now', 'BEFORE IT STARTS', 'Start now, it is free for you']
        self.assertEqual(adapt_static.over_length(layout, texts), [0, 2])
        self.assertEqual(adapt_static.over_length(layout, ['x']), [])  # короткого списка хватает

    def test_phrase_groups_join_one_phrase(self):
        groups = adapt_static.phrase_groups(_short_layout())
        self.assertEqual(groups, [[0, 1], [2]])  # «STOP CRIME / BEFORE IT STARTS» — одна фраза


class RetryTest(unittest.TestCase):
    def _run(self, answers):
        """answers — ответы write по очереди; возвращает (result, prompts, seen)."""
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / 'out'
            prompts, seen = [], {}

            def fetch(url, path):
                Path(path).write_bytes(b'jpg')
                return path

            def vision(prompt, path):
                seen['vision'] = seen.get('vision', 0) + 1
                return _short_layout()

            def write(prompt):
                prompts.append(prompt)
                return answers[min(len(prompts), len(answers)) - 1]

            def shot(name, html_text, w, h):
                return str(out / f'{name}.png')

            result = adapt_static.adapt(_short_ad(), 'SP', vision=vision, write=write, shot=shot,
                                        out=out, language=LANGUAGE, truth=TRUTH, fetch=fetch)
            return result, prompts, seen

    @staticmethod
    def _copy(headline, sub='Before it starts', cta='Check now'):
        return {'blocks': [{'i': 0, 'text': headline}, {'i': 1, 'text': sub}, {'i': 2, 'text': cta}]}

    def test_one_retry_shortens(self):
        long_head = 'Protect everything you do and own online'
        result, prompts, seen = self._run([self._copy(long_head), self._copy('Stop spam')])
        self.assertEqual(len(prompts), 2)  # ровно один повтор
        self.assertIn('FIX NEEDED', prompts[1])
        self.assertIn('limit is 12', prompts[1])
        self.assertEqual(result['texts'][0], 'Stop spam')
        self.assertEqual(result['too_long'], [])

    def test_still_long_is_reported_not_cut(self):
        long_head = 'Protect everything you do and own online'
        long_sub = 'Scam texts, spam calls and fake websites all at once on your phone'
        result, prompts, seen = self._run([self._copy(long_head, long_sub), self._copy('Stop spam', long_sub)])
        self.assertEqual(len(prompts), 2)
        self.assertEqual(result['too_long'], [1])
        self.assertEqual(result['texts'][1], long_sub)  # не обрезаем

    def test_short_copy_is_not_retried(self):
        result, prompts, seen = self._run([self._copy('Stop spam')])
        self.assertEqual(len(prompts), 1)
        self.assertEqual(result['too_long'], [])
        self.assertEqual(seen['vision'], 1)

    def test_layout_is_cached(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / 'out'
            seen = {}

            def fetch(url, path):
                seen['fetch'] = seen.get('fetch', 0) + 1
                Path(path).write_bytes(b'jpg')
                return path

            def vision(prompt, path):
                seen['vision'] = seen.get('vision', 0) + 1
                return _short_layout()

            def write(prompt):
                return self._copy('Stop spam')

            def shot(name, html_text, w, h):
                return str(out / f'{name}.png')

            kwargs = dict(vision=vision, write=write, shot=shot, out=out, language=LANGUAGE,
                          truth=TRUTH, fetch=fetch)
            adapt_static.adapt(_short_ad(), 'SP', **kwargs)
            self.assertTrue((out / 'ad_2_layout.json').exists())
            adapt_static.adapt(_short_ad(), 'SC', **kwargs)
            self.assertEqual(seen['vision'], 1)  # второй запуск разметку не заказывает
            self.assertEqual(seen['fetch'], 1)   # образец тоже не скачивается заново


class ShapesTest(unittest.TestCase):
    def _raw(self, shapes=None):
        data = {'blocks': [{'role': 'headline', 'x': 10, 'y': 10, 'w': 80, 'h': 20, 'text': 'Head'}]}
        if shapes is not None:
            data['shapes'] = shapes
        return data

    def test_parse_shapes(self):
        layout = adapt_static.parse_layout(self._raw([
            {'kind': 'rect', 'x': 10, 'y': 10, 'w': 50, 'h': 10, 'color': '#ffcc00', 'radius': 80},
            {'kind': 'circle', 'x': 60, 'y': 60, 'w': 20, 'h': 20, 'color': 'blue'},
            {'kind': 'line', 'x': 10, 'y': 40, 'w': 30, 'h': 0, 'color': '#ff0000'},
            {'kind': 'arrow', 'x': 80, 'y': 80, 'w': 150, 'h': 10, 'color': '#00aa00'},
            {'kind': 'star', 'x': 0, 'y': 0, 'w': 10, 'h': 10},
            'nope',
        ]))
        shapes = layout['shapes']
        self.assertEqual([s['kind'] for s in shapes], ['rect', 'circle', 'line', 'arrow'])
        self.assertEqual(shapes[0]['radius'], 50)      # зажат в 0-50
        self.assertEqual(shapes[0]['color'], '#ffcc00')
        self.assertEqual(shapes[1]['color'], '#000000')  # неизвестный цвет
        self.assertEqual(shapes[3]['w'], 20)           # x+w не больше 100

    def test_missing_shapes_is_empty_list(self):
        self.assertEqual(adapt_static.parse_layout(self._raw())['shapes'], [])

    def test_render_shapes_under_text(self):
        layout = adapt_static.parse_layout(self._raw([
            {'kind': 'rect', 'x': 10, 'y': 10, 'w': 50, 'h': 10, 'color': '#ffcc00', 'radius': 20},
            {'kind': 'circle', 'x': 60, 'y': 60, 'w': 20, 'h': 20, 'color': '#0000ff'},
            {'kind': 'line', 'x': 10, 'y': 40, 'w': 30, 'h': 0, 'color': '#ff0000'},
            {'kind': 'arrow', 'x': 80, 'y': 80, 'w': 10, 'h': 10, 'color': '#00aa00'},
        ]))
        page = adapt_static.render_html(layout, ['Head'])
        self.assertIn('background:#ffcc00', page)
        self.assertIn('border-radius:20%', page)
        self.assertIn('border-radius:50%', page)
        self.assertIn('background:#ff0000', page)  # подчёркивание
        self.assertIn('→', page)
        self.assertIn('color:#fff', page)
        self.assertLess(page.index('background:#ffcc00'), page.index('Head'))  # shapes под текстом

    def test_arrow_is_square_at_bottom_right(self):
        layout = adapt_static.parse_layout(self._raw([
            {'kind': 'arrow', 'x': 10, 'y': 20, 'w': 30, 'h': 10, 'color': '#00aa00'},
        ]))
        page = adapt_static.render_html(layout, ['Head'])
        w, h = adapt_static.size_of(layout)
        x = round(10 / 100 * w, 2)
        y = round(20 / 100 * h, 2)
        sw = round(30 / 100 * w, 2)
        sh = round(10 / 100 * h, 2)
        side = min(sw, sh)
        ax = round(x + sw - side, 2)   # прижат к правому нижнему углу рамки
        ay = round(y + sh - side, 2)
        self.assertIn(f'left:{ax}px;top:{ay}px;width:{side}px;height:{side}px', page)  # квадрат
        self.assertIn('border-radius:50%', page)   # круг цвета
        self.assertIn('background:#00aa00', page)
        self.assertIn('→', page)                   # символ
        self.assertIn('color:#fff', page)
        self.assertIn(f'font-size:{max(8, round(side * 0.55))}px', page)  # 55 % стороны
        self.assertEqual(page.count('→'), 1)

    def test_text_shadow_only_on_photo_without_bg_and_light_text(self):
        layout = adapt_static.parse_layout(self._raw())
        layout['blocks'][0]['color'] = '#ffffff'
        page = adapt_static.render_html(layout, ['Head'], base_uri='base.jpg')
        self.assertIn('text-shadow:0 2px 12px rgba(0,0,0,.45)', page)
        # тёмный текст тени не получает
        layout['blocks'][0]['color'] = '#111111'
        self.assertNotIn('text-shadow', adapt_static.render_html(layout, ['Head'], base_uri='base.jpg'))
        # своя плашка — тоже
        layout['blocks'][0]['bg'] = '#000000'
        self.assertNotIn('text-shadow', adapt_static.render_html(layout, ['Head'], base_uri='base.jpg'))
        # без фотографии тень не нужна
        layout['blocks'][0].pop('bg')
        layout['blocks'][0]['color'] = '#ffffff'
        self.assertNotIn('text-shadow', adapt_static.render_html(layout, ['Head']))


class AdaptSetTest(unittest.TestCase):
    def test_six_directions_share_one_layout(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / 'out'
            seen = {'vision': 0, 'write': 0, 'shot': []}

            def fetch(url, path):
                Path(path).write_bytes(b'jpg')
                return path

            def vision(prompt, path):
                seen['vision'] += 1
                return _short_layout()

            def write(prompt):
                seen['write'] += 1
                return {'blocks': [{'i': 0, 'text': 'Stop spam'}, {'i': 1, 'text': 'Before it starts'},
                                   {'i': 2, 'text': 'Check now'}]}

            def shot(name, html_text, w, h):
                seen['shot'].append(name)
                return str(out / f'{name}.png')

            results = adapt_static.adapt_set(_short_ad(), adapt_static.DIRECTIONS, vision=vision, write=write,
                                             shot=shot, out=out, language=LANGUAGE, truth=TRUTH, fetch=fetch)
            files = sorted(p.name for p in out.iterdir())
        self.assertEqual([r['direction'] for r in results], list(adapt_static.DIRECTIONS))
        self.assertEqual(len(results), 6)
        self.assertEqual(seen['vision'], 1)   # разметка одна
        self.assertEqual(seen['write'], 6)
        self.assertIn('ad_2_SP.json', files)
        self.assertIn('ad_2_ID.json', files)
        self.assertIn('ad_2_layout.json', files)
        for r in results:
            self.assertEqual(r['status'], 'ok')


class SetPageTest(unittest.TestCase):
    def test_page_escapes_and_lists_versions(self):
        results = [
            dict(ad={'id': 'ad_1'}, direction='SP', status='ok', policy=[], too_long=[]),
            dict(ad={'id': 'ad_1'}, direction='SC', status='needs_base', policy=[]),
            dict(ad={'id': 'ad_1'}, direction='LK', status='policy', policy=['lint:claim <b>']),
            dict(ad={'id': 'ad_1'}, direction='DB', status='ok', policy=[], too_long=[1, 2]),
            dict(ad={'id': '<script>alert(1)</script>'}, direction='SP', status='ok', policy=[]),
        ]
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            page = adapt_static.set_page(results, out)
            text = page.read_text(encoding='utf-8')
        self.assertEqual(page.name, 'page.html')
        self.assertNotIn('<script>', text)
        self.assertIn('&lt;script&gt;', text)
        self.assertIn('lint:claim &lt;b&gt;', text)
        self.assertIn('src="ad_1_ref.jpg"', text)      # относительный путь к образцу
        self.assertIn('src="ad_1_SP.png"', text)
        self.assertIn('SP · ок', text)
        self.assertIn('нужна основа', text)
        self.assertIn('замечания проверки', text)
        self.assertIn('слишком длинно: блоки 1, 2', text)
        self.assertEqual(text.count('class="sample"'), 2)
        self.assertIn('viewport', text)
        self.assertIn('overflow-x:auto', text)


class CommandsTest(unittest.TestCase):
    def _parser(self):
        import argparse
        parser = argparse.ArgumentParser()
        adapt_static.register(parser.add_subparsers(dest='cmd'))
        return parser

    def test_adapt_set_and_page_registered(self):
        parser = self._parser()
        a = parser.parse_args(['adapt-set', 'ad_1', '--dir', 'd', '--out', 'o'])
        self.assertIs(a.fn, adapt_static.cmd_adapt_set)
        self.assertEqual(a.ad_id, 'ad_1')
        self.assertEqual(a.directions, 'SP,SC,LK,DB,FS,ID')
        self.assertEqual(a.max_cost, 0.05)
        b = parser.parse_args(['adapt-set', 'ad_1', '--dir', 'd', '--out', 'o', '--directions', 'SP,LK',
                              '--base', 'base.jpg', '--max-cost', '0.02'])
        self.assertEqual(b.directions, 'SP,LK')
        self.assertEqual(b.base, 'base.jpg')
        self.assertEqual(b.max_cost, 0.02)
        self.assertIs(parser.parse_args(['adapt-page', '--out', 'o']).fn, adapt_static.cmd_adapt_page)

    def test_page_command_collects_versions(self):
        import argparse
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            (out / 'ad_1_layout.json').write_text('{}', encoding='utf-8')  # не версия
            (out / 'ad_1_LK.json').write_text(json.dumps(dict(ad={'id': 'ad_1'}, status='ok')), encoding='utf-8')
            (out / 'ad_1_SP.json').write_text(json.dumps(dict(ad={'id': 'ad_1'}, status='needs_base')),
                                              encoding='utf-8')
            code = adapt_static.cmd_adapt_page(argparse.Namespace(out=str(out)))
            text = (out / 'page.html').read_text(encoding='utf-8')
        self.assertEqual(code, 0)
        self.assertEqual(text.count('class="sample"'), 1)  # один образец на строку
        self.assertIn('ad_1_SP.png', text)
        self.assertIn('ad_1_LK.png', text)
        self.assertNotIn('ad_1_layout', text)
        self.assertLess(text.index('ad_1_SP.png'), text.index('ad_1_LK.png'))  # порядок направлений
        self.assertIn('нужна основа', text)  # направление взято из имени файла


class PolicyTest(unittest.TestCase):
    def test_policy_of(self):
        # чистая фраза не даёт замечаний
        self.assertEqual(adapt_static.policy_of({'headline': 'Protect everything you do and own online',
                                                 'cta': 'Start now'}), [])
        # запрещённое слово даёт замечание
        self.assertTrue(adapt_static.policy_of({'headline': 'Your number is being sold by 499 sites',
                                                'cta': 'Start now'}))


class AdaptSetErrorTest(unittest.TestCase):
    def test_one_direction_error_does_not_break_others(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / 'out'
            seen = {'write': 0}

            def fetch(url, path):
                Path(path).write_bytes(b'jpg')
                return path

            def vision(prompt, path):
                return _short_layout()

            def write(prompt):
                seen['write'] += 1
                if seen['write'] == 1:
                    raise RuntimeError('модель не ответила')
                return {'blocks': [{'i': 0, 'text': 'Stop spam'}, {'i': 1, 'text': 'Before it starts'},
                                   {'i': 2, 'text': 'Check now'}]}

            def shot(name, html_text, w, h):
                return str(out / f'{name}.png')

            results = adapt_static.adapt_set(_short_ad(), ['SP', 'SC'], vision=vision, write=write,
                                             shot=shot, out=out, language=LANGUAGE, truth=TRUTH, fetch=fetch)
            files = sorted(p.name for p in out.iterdir())
            page = adapt_static.set_page(results, out)  # такие результаты страницу не ломают
            text = page.read_text(encoding='utf-8')
        self.assertEqual(results[0]['status'], 'error')
        self.assertEqual(results[0]['direction'], 'SP')
        self.assertIn('error', results[0])
        self.assertIn('модель не ответила', results[0]['error'])
        self.assertEqual(results[1]['status'], 'ok')
        self.assertNotIn('ad_2_SP.json', files)   # файл упавшего не пишется
        self.assertIn('ad_2_SC.json', files)
        self.assertIn('ошибка', text)             # на странице сверки видно падение


class AdaptBasesTest(unittest.TestCase):
    @staticmethod
    def _layouts(out):
        def write_l(ad_id, rw, rh, needs):
            (out / f'{ad_id}_layout.json').write_text(json.dumps({
                'ratio_w': rw, 'ratio_h': rh, 'background': {'kind': 'photo', 'colors': ['#123456']},
                'needs_photo': needs, 'scene': 'a phone on a table',
                'blocks': [
                    {'role': 'headline', 'x': 10, 'y': 10, 'w': 20, 'h': 20, 'font': 'sans',
                     'weight': 700, 'color': '#ffffff', 'bg': '', 'align': 'left',
                     'upper': False, 'text': 'old'},
                    {'role': 'cta', 'x': 30, 'y': 80, 'w': 40, 'h': 10, 'font': 'sans',
                     'weight': 600, 'color': '#ffffff', 'bg': '', 'align': 'center',
                     'upper': True, 'text': 'old cta'},
                    {'role': 'note', 'x': 80, 'y': 95, 'w': 20, 'h': 4, 'font': 'sans',
                     'weight': 400, 'color': '#ffffff', 'bg': '', 'align': 'left',
                     'upper': False, 'text': ''},
                ],
                'shapes': [],
            }), encoding='utf-8')
        write_l('a1', 9, 16, True)
        write_l('a2', 1, 1, False)   # без needs_photo — в партию не берётся
        write_l('a3', 4, 5, True)

    def test_writes_batch_once_and_refuses_second_time(self):
        import argparse
        from unittest import mock
        with tempfile.TemporaryDirectory() as td, \
                mock.patch('pain_matrix.preflight', return_value=[]) as preflight:
            folder = Path(td)
            out = folder / 'out'
            out.mkdir()
            self._layouts(out)
            gen = folder / 'gen'
            args = argparse.Namespace(out=str(out), batch_id='BS-20260101-01', gen_root=str(gen),
                                      reviewer='max', evidence='слова Max')
            code1 = adapt_static.cmd_adapt_bases(args)
            self.assertEqual(code1, 0)
            preflight.assert_called_once()
            bpath = gen / 'out' / 'BS-20260101-01' / 'batch.json'
            self.assertTrue(bpath.exists())
            batch = json.loads(bpath.read_text(encoding='utf-8'))
            self.assertEqual(batch['batch_id'], 'BS-20260101-01')
            self.assertEqual(len(batch['items']), 2)      # только needs_photo
            ids = [it['id'] for it in batch['items']]
            self.assertIn('BS_001_v1_9x16', ids)          # ближайший к 9:16
            self.assertIn('BS_002_v1_4x5', ids)           # ближайший к 4:5
            for item in batch['items']:
                self.assertEqual(item['model'], 'chatgpt_imagegen')
                self.assertEqual(item['est_credits'], 0)
                self.assertIn(item['ratio'], ('1:1', '4:5', '9:16', '16:9'))
                self.assertTrue(item['scene_source'].startswith('adapt:'))
                prompt = item['prompt']
                self.assertIn('No letters, numbers, logos', prompt)
                self.assertIn('no text, no brands, no logos', prompt)
                self.assertIn('calm, clean and empty', prompt)
                self.assertIn('top left; bottom', prompt)   # зоны словами: сверху, слева, снизу
                self.assertNotIn('note', prompt)
            # вторая попытка: отказ с кодом 2, файл не перезаписывается
            before = bpath.read_text(encoding='utf-8')
            code2 = adapt_static.cmd_adapt_bases(args)
            self.assertEqual(code2, 2)
            self.assertEqual(bpath.read_text(encoding='utf-8'), before)

    def test_registered_with_evidence_required(self):
        import argparse
        parser = argparse.ArgumentParser()
        adapt_static.register(parser.add_subparsers(dest='cmd'))
        a = parser.parse_args(['adapt-bases', '--out', 'o', '--batch-id', 'BS-20260101-01',
                               '--gen-root', 'g', '--reviewer', 'max', '--evidence', 'слова Max'])
        self.assertIs(a.fn, adapt_static.cmd_adapt_bases)
        self.assertEqual(a.evidence, 'слова Max')
        with self.assertRaises(SystemExit):   # без --evidence argparse отказывает
            parser.parse_args(['adapt-bases', '--out', 'o', '--batch-id', 'BS-20260101-01',
                               '--gen-root', 'g', '--reviewer', 'max'])


class EmptyModelAnswerTest(unittest.TestCase):
    def test_write_retries_twice_then_runtime_error(self):
        calls = []
        real = adapt_static._answer

        def fake_call(prompt, key):
            calls.append(prompt)
            raise AttributeError("'NoneType' object has no attribute 'strip'")

        with self.assertRaises(RuntimeError) as ctx:
            real(fake_call, 'first prompt', 'k')
        self.assertEqual(len(calls), 3)           # исходный + два повтора
        self.assertIn('не ответила', str(ctx.exception))
        self.assertTrue(all('Answer again with JSON only' in c for c in calls[1:]))

    def test_empty_answer_is_retried(self):
        calls = []
        real = adapt_static._answer
        data = None

        def fake_call(prompt, key):
            calls.append(prompt)
            return data, 0.0

        with self.assertRaises(RuntimeError):
            real(fake_call, 'p', 'k')
        self.assertEqual(len(calls), 3)
        data = {'blocks': [{'i': 0, 'text': 'Ok'}]}   # третий ответ непустой
        out = real(fake_call, 'p', 'k')
        self.assertEqual(out['blocks'][0]['text'], 'Ok')


if __name__ == '__main__':
    unittest.main()