import argparse
import contextlib
import io
import json
import sqlite3
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from factory import reference as R  # noqa: E402
from factory import reference_find as F  # noqa: E402

HERE = Path(__file__).resolve().parents[1]

DIRECTIONS = {'SC': {'label': 'social_comment', 'label_ru': 'Соцдоказательство'},
              'PR': {'label': 'problem', 'label_ru': 'Проблема'}}
ANGLES = {'A1': {'label': 'fear', 'label_ru': 'Страх', 'direction_id': 'SC'},
          'A2': {'label': 'trust', 'label_ru': 'Доверие', 'direction_id': 'PR'}}
FORMATS = [{'slug': 'sms', 'code': 'SMS', 'en': 'sms_screenshot', 'ru': 'Скриншот СМС'},
           {'slug': 'news', 'code': 'NEWS', 'en': 'news_style', 'ru': 'Новость'}]
TABLES = SimpleNamespace(directions=DIRECTIONS, angles=ANGLES, formats=FORMATS)

CARD = {'what_it_is': {'medium': 'photo', 'looks_like': 'street'}, 'layout': {'structure': 'grid'},
        'summary_ru': 'карточка', 'strategy': {'mechanic': 'm', 'why_it_stops': 'w'},
        'typography': []}


def png(path, size=8):
    def chunk(kind, payload):
        return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', zlib.crc32(kind + payload))
    row = b'\x00' + b'\xff\x00\x00' * size
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0))
                     + chunk(b'IDAT', zlib.compress(row * size)) + chunk(b'IEND', b''))
    return path


def row(**kw):
    base = dict(source='adradar', id='a_1', brand='Acme', media='image', days=10, live=True, kept=False,
                copies=1, formats=['sms'], formats_ru=['Скриншот СМС'], directions=['SC'], angles=['A1'],
                sample=False, hook='', summary='', mechanic='', meaning=None, snippet=None)
    base.update(kw)
    return base


def fake_modules(creatives, sample_ids=(), meaning=()):
    lib = SimpleNamespace(_creatives=lambda conn: list(creatives))
    semantic = SimpleNamespace(index_ready=lambda conn: True,
                               search_meaning=lambda conn, q: [dict(m, score=0.9, snippet='строка') for m in meaning])
    label = SimpleNamespace(public_formats=lambda: FORMATS, VOCAB={'directions': DIRECTIONS, 'angles': ANGLES})
    return SimpleNamespace(creative_library=lib, semantic=semantic, label_standard=label,
                           samples=SimpleNamespace(sample_brand_ids=lambda conn: list(sample_ids)))


def make_db(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript('''
        CREATE TABLE assets (asset_id TEXT, still_path TEXT, video_path TEXT, transcript TEXT,
                             duration_ms INTEGER, width INTEGER, height INTEGER, phash TEXT);
        CREATE TABLE creative_dna_labels (asset_id TEXT, dim TEXT, value_id TEXT, role TEXT, rank INTEGER);
        CREATE TABLE own_creatives (key TEXT, name TEXT, thumb_path TEXT, purchases INTEGER, spend REAL,
                                    live INTEGER, first_day TEXT, last_day TEXT, title TEXT, body TEXT, cta TEXT);
    ''')
    return conn


class FilterTests(unittest.TestCase):
    def test_media_image_matches_carousel(self):
        rows = [row(id='a_1', media='image'), row(id='a_2', media='carousel'), row(id='a_3', media='video')]
        out = F.apply_filters(rows, media='image', tables=TABLES)
        self.assertEqual([r['id'] for r in out], ['a_1', 'a_2'])
        self.assertEqual([r['id'] for r in F.apply_filters(rows, media='video', tables=TABLES)], ['a_3'])

    def test_direction_by_id_russian_and_english(self):
        rows = [row(id='a_1', directions=['SC']), row(id='a_2', directions=['PR'])]
        for value in ('SC', 'sc', 'Соцдоказательство', 'social_comment'):
            self.assertEqual([r['id'] for r in F.apply_filters(rows, direction=value, tables=TABLES)], ['a_1'])

    def test_angle_and_format_and_unknown(self):
        rows = [row(id='a_1', angles=['A1'], formats=['sms']), row(id='a_2', angles=['A2'], formats=['news'])]
        self.assertEqual([r['id'] for r in F.apply_filters(rows, angle='Страх', tables=TABLES)], ['a_1'])
        self.assertEqual([r['id'] for r in F.apply_filters(rows, fmt='SMS', tables=TABLES)], ['a_1'])
        for kwargs in ({'direction': 'XX'}, {'angle': 'XX'}, {'fmt': 'XX'}):
            with self.assertRaises(ValueError) as ctx:
                F.apply_filters(rows, tables=TABLES, **kwargs)
            self.assertIn('allowed', str(ctx.exception))
        try:
            F.apply_filters(rows, direction='XX', tables=TABLES)
        except ValueError as exc:
            self.assertIn('SC', str(exc))

    def test_niches_and_brand_and_days_and_flags(self):
        rows = [row(id='a_1', brand='Acme', sample=False, days=2, live=True, kept=False),
                row(id='a_2', brand='Nord', sample=True, days=90, live=False, kept=True)]
        self.assertEqual([r['id'] for r in F.apply_filters(rows, tables=TABLES)], ['a_1'])
        self.assertEqual([r['id'] for r in F.apply_filters(rows, niches='other', tables=TABLES)], ['a_2'])
        self.assertEqual(len(F.apply_filters(rows, niches='all', tables=TABLES)), 2)
        self.assertEqual([r['id'] for r in F.apply_filters(rows, brand='nord', niches='all', tables=TABLES)], ['a_2'])
        self.assertEqual([r['id'] for r in F.apply_filters(rows, min_days=30, niches='all', tables=TABLES)], ['a_2'])
        self.assertEqual([r['id'] for r in F.apply_filters(rows, live=True, niches='all', tables=TABLES)], ['a_1'])
        self.assertEqual([r['id'] for r in F.apply_filters(rows, kept=True, niches='all', tables=TABLES)], ['a_2'])

    def test_query_words_and_meaning(self):
        rows = [row(id='a_1', hook='SMS from a bank', summary=''), row(id='a_2', summary='nothing'),
                row(id='a_3', meaning=0.5, snippet='anything')]
        out = F.apply_filters(rows, query='sms bank', tables=TABLES)
        self.assertEqual(sorted(r['id'] for r in out), ['a_1', 'a_3'])


class ScoreTests(unittest.TestCase):
    def test_longevity_beats_short(self):
        old = row(id='a_1', days=158, live=True, copies=3)
        new = row(id='a_2', days=5, live=False)
        self.assertGreater(F.score(old), F.score(new))
        self.assertIn('держит 158 дней', F.why(old))

    def test_meaning_outweighs_small_longevity(self):
        matched = row(id='a_1', days=10, meaning=0.9)
        plain = row(id='a_2', days=20, meaning=0.0)
        self.assertGreater(F.score(matched), F.score(plain))

    def test_query_weights_shift_to_meaning(self):
        strong_meaning = row(id='a_1', days=0, live=False, copies=1, meaning=1.0)
        long_plain = row(id='a_2', days=180, live=True, copies=10, meaning=0.0)
        self.assertGreater(F.score(strong_meaning, query=True), F.score(long_plain, query=True))
        self.assertLess(F.score(strong_meaning), F.score(long_plain))

    def test_why_facts_then_match(self):
        r = row(id='a_1', days=189, copies=19, live=True, meaning=0.9, snippet='строка запроса')
        text = F.why(r)
        self.assertTrue(text.startswith('держит 189 дней, 19 копий, живой; совпало: строка запроса'))

    def test_plural(self):
        cases = {1: 'день', 2: 'дня', 5: 'дней', 11: 'дней', 21: 'день'}
        for n, expected in cases.items():
            self.assertEqual(F.plural(n, 'день', 'дня', 'дней'), expected)

    def test_own_uses_purchases(self):
        strong = dict(source='own', id='o1', purchases=20, live=True)
        weak = dict(source='own', id='o2', purchases=1, live=False)
        self.assertGreater(F.score(strong), F.score(weak))
        self.assertIn('20 покупок', F.why(dict(strong, cpa=112)))
        self.assertIn('CPA $112', F.why(dict(strong, cpa=112)))


class PickTests(unittest.TestCase):
    def test_per_brand_limit(self):
        rows = [row(id='a_%d' % i, brand='Acme', days=100 - i) for i in range(5)]
        picked = F.pick(rows, limit=5, per_brand=2)
        self.assertEqual(len(picked), 2)

    def test_own_rows_not_limited_by_brand_or_hook(self):
        rows = [dict(row(id='o%d' % i, source='own', brand='PersProtect', hook='same header',
                         purchases=5, live=True)) for i in range(3)]
        picked = F.pick(rows, limit=10, per_brand=1)
        self.assertEqual(len(picked), 3)

    def test_per_format_limit_with_fill_up(self):
        rows = [row(id='a_%d' % i, brand='B%d' % i, formats=['sms'], days=100 - i) for i in range(5)]
        picked = F.pick(rows, limit=5, per_brand=1, per_format=2)
        self.assertEqual(len(picked), 5)
        self.assertTrue(all('score' in r and 'why' in r for r in picked))

    def test_pick_balances_two_sources(self):
        rows = [row(id='a_%d' % i, brand='B%d' % i, source='adradar', days=100 - i) for i in range(5)]
        rows += [dict(row(id='o_%d' % i, source='own', brand='P%d' % i, purchases=5, live=True))
                 for i in range(5)]
        picked = F.pick(rows, limit=4, per_brand=5, per_format=5)
        counts = {}
        for r in picked:
            counts[r['source']] = counts.get(r['source'], 0) + 1
        self.assertEqual(set(counts), {'adradar', 'own'})
        self.assertEqual(max(counts.values()), 2)  # ceil(4 / 2 sources)

    def test_pick_single_source_is_unchanged(self):
        rows = [row(id='a_%d' % i, brand='B%d' % i, days=100 - i) for i in range(5)]
        self.assertEqual(len(F.pick(rows, limit=3, per_brand=5, per_format=5)), 3)

    def test_near_duplicate_and_equal_hook_skipped(self):
        rows = [row(id='a_1', brand='B1', phash='0000000000000000'),
                row(id='a_2', brand='B2', phash='0000000000000001'),
                row(id='a_3', brand='B3', hook='same'),
                row(id='a_4', brand='B4', hook='SAME')]
        picked = F.pick(rows, limit=10, per_brand=5, per_format=5)
        self.assertEqual([r['id'] for r in picked], ['a_1', 'a_3'])

    def test_deterministic_order(self):
        rows = [row(id='a_2', days=10), row(id='a_1', days=10)]
        first = [r['id'] for r in F.pick(rows, limit=10)]
        second = [r['id'] for r in F.pick(list(reversed(rows)), limit=10)]
        self.assertEqual(first, second)


class AdradarRowsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / 'data' / 'media').mkdir(parents=True)
        self.conn = make_db(':memory:')

    def _asset(self, asset_id, **kw):
        kw.setdefault('still_path', None)
        kw.setdefault('video_path', None)
        kw.setdefault('transcript', None)
        kw.setdefault('phash', None)
        self.conn.execute('INSERT INTO assets VALUES (?,?,?,?,?,?,?,?)',
                          (asset_id, kw['still_path'], kw['video_path'], kw['transcript'], None, 100, 100, kw['phash']))

    def test_labels_files_and_video_still_only(self):
        png(self.root / 'data' / 'media' / 'a.jpg')
        (self.root / 'data' / 'media' / 'b.mp4').write_bytes(b'x')
        self._asset('a_1', still_path='a.jpg')
        self._asset('a_2', video_path='b.mp4')
        self._asset('a_3', still_path='missing.jpg')       # skipped: no file
        self._asset('a_4', still_path='a.jpg')             # video with no video file, still present
        self.conn.execute("INSERT INTO creative_dna_labels VALUES ('a_1','direction','SC','primary',1)")
        self.conn.execute("INSERT INTO creative_dna_labels VALUES ('a_1','angle','A1','primary',1)")
        creatives = [
            dict(asset_id='a_1', analysis={'formats': ['sms'], 'hooks': {'spoken': 'hello'}, 'mechanic': 'm'},
                 media_kind='image', ads=3, days=40, long_running=True, live=True, brand='Acme', brand_id=1),
            dict(asset_id='a_2', analysis={'hooks': {'text_overlay': 'over'}}, media_kind='video', ads=1,
                 days=2, long_running=False, live=True, brand='Acme', brand_id=1),
            dict(asset_id='a_3', analysis={}, media_kind='image', ads=1, days=1, long_running=False,
                 live=True, brand='Acme', brand_id=1),
            dict(asset_id='a_4', analysis={}, media_kind='video', ads=1, days=1, long_running=False,
                 live=False, brand='Other', brand_id=9),
        ]
        modules = fake_modules(creatives, sample_ids=[9], meaning=[{'asset_id': 'a_1'}])
        rows = F.adradar_rows(root=self.root, conn=self.conn, modules=modules, query='sms')
        by_id = {r['id']: r for r in rows}
        self.assertEqual(sorted(by_id), ['a_1', 'a_2', 'a_4'])
        self.assertEqual(by_id['a_1']['directions'], ['SC'])
        self.assertEqual(by_id['a_1']['angles'], ['A1'])
        self.assertEqual(by_id['a_1']['formats_ru'], ['Скриншот СМС'])
        self.assertEqual(by_id['a_1']['hook'], 'hello')
        self.assertEqual(by_id['a_2']['media'], 'video')
        self.assertEqual(by_id['a_4']['media'], 'video_still_only')
        self.assertTrue(by_id['a_4']['sample'])
        self.assertEqual(by_id['a_1']['meaning'], 0.9)
        self.assertTrue(by_id['a_1']['still'])

    def test_read_only_connection_used_by_default(self):
        png(self.root / 'data' / 'media' / 'a.jpg')
        db = self.root / 'data' / 'adradar.sqlite'
        disk = make_db(str(db))
        disk.execute("INSERT INTO assets VALUES ('a_1','a.jpg',NULL,NULL,NULL,100,100,NULL)")
        disk.commit()
        disk.close()
        seen = []
        real = sqlite3.connect

        def spy(*args, **kwargs):
            seen.append(args[0] if args else kwargs.get('database'))
            return real(*args, **kwargs)
        modules = fake_modules([dict(asset_id='a_1', analysis={}, media_kind='image', ads=1, days=1,
                                     long_running=False, live=True, brand='A', brand_id=1)])
        with patch.object(F.sqlite3, 'connect', spy):
            rows = F.adradar_rows(root=self.root, modules=modules)
        self.assertEqual(len(rows), 1)
        self.assertIn('mode=ro', seen[0])

    def test_ro_uri_helper(self):
        self.assertTrue(F.ro_uri(Path('x.sqlite')).startswith('file://'))
        self.assertTrue(F.ro_uri(Path('x.sqlite')).endswith('?mode=ro'))

    def test_missing_root_raises(self):
        with self.assertRaisesRegex(ValueError, 'competitor base not found'):
            F.adradar_rows(root=self.root / 'nowhere', modules=fake_modules([]))


class OwnAndRegistryTests(unittest.TestCase):
    def test_own_rows_filters_and_media(self):
        tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        png(root / 'data' / 'media' / 'thumb.png')
        conn = make_db(':memory:')
        conn.execute('INSERT INTO own_creatives VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                     ('key1', 'clip.mp4', 'thumb.png', 5, 560.0, 1, 'd1', 'd2', 'Title', 'body', 'cta'))
        conn.execute('INSERT INTO own_creatives VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                     ('key2', 'still.png', 'thumb.png', 1, 10.0, 0, 'd1', 'd2', '', 'first line', ''))
        rows = F.own_rows(root=root, conn=conn, min_purchases=2)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['id'], 'key1')
        self.assertEqual(rows[0]['media'], 'video')
        self.assertEqual(rows[0]['brand'], 'PersProtect')
        self.assertEqual(rows[0]['cpa'], 112.0)
        self.assertEqual(rows[0]['hook'], 'Title')

    def test_registry_rows(self):
        tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / 'assets' / 'refs').mkdir(parents=True)
        (root / 'assets' / 'refs' / 'R001.png').write_bytes(b'x')
        (root / 'assets' / 'refs' / 'registry.json').write_text(json.dumps({'items': [
            {'id': 'R001', 'path': 'assets/refs/R001.png', 'source': 'competitor:Acme:a_1',
             'metadata': {'brand': 'Acme', 'format': 'sms', 'direction': 'SC', 'angle': 'A1'}}]}),
            encoding='utf-8')
        rows = F.registry_rows(root=root)
        self.assertEqual(rows[0]['id'], 'R001')
        self.assertEqual(rows[0]['origin'], 'competitor')
        self.assertEqual(rows[0]['brand'], 'Acme')
        self.assertEqual(rows[0]['formats'], ['sms'])

    def test_card_rows(self):
        tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(tmp.cleanup)
        state = Path(tmp.name)
        folder = state / 'reference' / 'cards'
        folder.mkdir(parents=True)
        (folder / 'abc.json').write_text(json.dumps({'id': 'abc', 'media': 'image', 'file': '/x.png',
                                                     'card': CARD, 'source': 'competitor:Acme:a_1'}),
                                         encoding='utf-8')
        rows = F.card_rows(state)
        self.assertEqual(rows[0]['medium'], 'photo')
        self.assertEqual(rows[0]['structure'], 'grid')
        self.assertEqual(rows[0]['mechanic'], 'm')

    def test_card_rows_vf_filters(self):
        tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(tmp.cleanup)
        state = Path(tmp.name)
        folder = state / 'reference' / 'cards'
        folder.mkdir(parents=True)
        card = dict(CARD, what_it_is={'medium': 'photo', 'looks_like': 'x', 'visual_formats': ['post-it']})
        (folder / 'abc.json').write_text(json.dumps({'id': 'abc', 'media': 'image', 'file': '/x.png',
                                                     'card': card, 'source': ''}), encoding='utf-8')
        rows = F.card_rows(state)
        self.assertEqual(rows[0]['vf'], ['post-it'])
        self.assertEqual([r['id'] for r in F.apply_filters(rows, vf='post-it', tables=TABLES)], ['abc'])
        self.assertEqual(F.apply_filters(rows, vf='other', tables=TABLES), [])


class SheetTests(unittest.TestCase):
    def test_escaped_grid_and_failed_thumb(self):
        rows = [dict(row(id='a_1', brand='<Acme>', hook='<b>hi</b>'), why='держит 10 дней')]
        def boom(path):
            raise RuntimeError('no ffmpeg')
        out = F.sheet_html(rows, title='Референсы <x>', thumb=boom)
        self.assertIn('&lt;Acme&gt;', out)
        self.assertIn('&lt;b&gt;hi&lt;/b&gt;', out)
        self.assertIn('repeat(auto-fill, minmax(260px, 1fr))', out)
        self.assertIn('prefers-color-scheme: dark', out)
        self.assertIn('python factory.py reference take a_1', out)
        self.assertIn('a_1', out)
        self.assertIn('width: 100%', out)
        self.assertIn('object-fit: contain', out)
        self.assertIn('height: 260px', out)
        self.assertNotIn('%%', out)

    def test_why_snippet_appears_at_most_once(self):
        rows = [dict(row(id='a_1', days=189, copies=19, live=True, meaning=0.9, snippet='строка запроса'))]
        out = F.sheet_html(rows, title='t', thumb=lambda path: '')
        self.assertEqual(out.count('строка запроса'), 1)

    def test_default_thumb_failure_is_silent(self):
        rows = [dict(row(id='a_1'), why='w')]
        out = F.sheet_html(rows, title='t')
        self.assertIn('a_1', out)


class LoadModulesTests(unittest.TestCase):
    def test_missing_adradar_code_is_a_value_error(self):
        tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(tmp.cleanup)
        # A full test run may already have imported the real package; hide it for this one check.
        hidden = {name: mod for name, mod in sys.modules.items() if name == 'adradar' or name.startswith('adradar.')}
        for name in hidden:
            del sys.modules[name]
        self.addCleanup(sys.modules.update, hidden)
        path = list(sys.path)
        self.addCleanup(sys.path.__setitem__, slice(None), path)
        sys.path[:] = [item for item in sys.path if 'adradar' not in str(item).lower()]
        with self.assertRaisesRegex(ValueError, 'competitor base code not found'):
            F.load_modules(Path(tmp.name))

    def test_sqlite_error_becomes_a_value_error(self):
        conn = sqlite3.connect(':memory:')
        with self.assertRaisesRegex(ValueError, 'competitor base read failed'):
            F.own_rows(conn=conn)


class TakeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.state = self.root / 'state'
        self.image = png(self.root / 'source.png')

    def test_adradar_image_registers_then_analyzes(self):
        added, analyzed = [], []

        def add(file, roles, source, **kw):
            added.append((file, roles, source, kw))
            return {'id': 'R001'}

        def analyze(file, **kw):
            analyzed.append((file, kw))
            return {'id': 'card1', 'media': 'image', 'vision': {'cost': 0.01},
                    'measured': {'width': 8, 'height': 8, 'ratio': '1:1'}, 'card': CARD, 'source': kw.get('source')}

        rowd = dict(row(id='a_1', brand='Acme', still=str(self.image)), transcript='hello')
        with patch('refs.add', add), patch.object(R, 'analyze_image', analyze):
            result = R.take_row(rowd, state=self.state)
        self.assertEqual(result['kind'], 'image')
        self.assertEqual(added[0][2], 'competitor:Acme:a_1')
        self.assertEqual(added[0][3]['metadata']['creative_key'], 'a_1')
        self.assertEqual(analyzed[0][1]['source'], 'competitor:Acme:a_1')

    def test_video_goes_to_analyze_video_with_transcript(self):
        video = self.root / 'clip.mp4'
        video.write_bytes(b'x')
        seen = []

        def analyze_video(file, **kw):
            seen.append((file, kw))
            return {'id': 'vid1', 'media': 'video', 'vision': {'cost': 0.02},
                    'measured': {'width': 8, 'height': 8, 'ratio': '1:1', 'duration': 2.0, 'shots': []},
                    'card': dict(CARD, what_it_is={'format': 'text_story', 'looks_like': 'x'}),
                    'source': kw.get('source')}

        rowd = dict(row(id='a_2', media='video', video=str(video), transcript='words'))
        with patch.object(R.reference_video, 'analyze_video', analyze_video):
            result = R.take_row(rowd, state=self.state)
        self.assertEqual(result['kind'], 'video')
        self.assertEqual(seen[0][1]['transcript'], 'words')
        self.assertEqual(seen[0][1]['source'], 'competitor:Acme:a_2')

    def test_top_stops_at_spend_limit(self):
        calls = []

        def analyze(file, **kw):
            calls.append(file)
            return {'id': 'c%d' % len(calls), 'media': 'image', 'vision': {'cost': 0.2},
                    'measured': {'width': 8, 'height': 8, 'ratio': '1:1'}, 'card': CARD, 'source': ''}

        rows = [dict(row(id='a_%d' % i, still=str(self.image))) for i in range(3)]
        find_file = self.root / 'find.json'
        find_file.write_text(json.dumps(rows), encoding='utf-8')
        errors = io.StringIO()
        args = argparse.Namespace(reference_action='take', id='a_0', from_file=str(find_file), source_kind='adradar',
                                  top=3, backend=None, model=None, force=False, max_cost=0.25, json=False,
                                  state=str(self.state))
        with patch('refs.add', lambda *a, **k: {'id': 'R'}), patch.object(R, 'analyze_image', analyze), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(errors):
            code = R.cmd(args)
        self.assertEqual(code, 0)
        self.assertEqual(len(calls), 2)
        self.assertIn('spend limit', errors.getvalue())

    def test_repeat_spends_nothing(self):
        calls = []

        def analyze(file, **kw):
            calls.append(file)
            cost = 0.01 if len(calls) == 1 else None
            return {'id': 'card', 'media': 'image', 'vision': {'cost': cost},
                    'measured': {'width': 8, 'height': 8, 'ratio': '1:1'}, 'card': CARD, 'source': ''}

        rowd = dict(row(id='a_1', still=str(self.image)))
        with patch('refs.add', lambda *a, **k: {'id': 'R'}), patch.object(R, 'analyze_image', analyze):
            first = R.take_row(rowd, state=self.state)
            second = R.take_row(rowd, state=self.state)
        self.assertEqual(first['cost'], 0.01)
        self.assertEqual(second['cost'], 0.0)

    def test_library_row_downloads_and_never_registers(self):
        added, analyzed = [], []

        def download(url, dest, **kw):
            path = Path(dest) / 'x.png'
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'x')
            return path

        def analyze(file, **kw):
            analyzed.append((file, kw))
            return {'id': 'card1', 'media': 'image', 'vision': {'cost': 0.01},
                    'measured': {'width': 8, 'height': 8, 'ratio': '1:1'}, 'card': CARD, 'source': kw.get('source')}

        rowd = dict(source='library', id='L:a.png', brand='Acme', media='image',
                    url='https://cdn.jsdelivr.net/files/a.png')
        with patch.object(R.reference_library, 'download', download), \
                patch.object(R, 'analyze_image', analyze), \
                patch('refs.add', side_effect=lambda *a, **k: added.append(a)):
            result = R.take_row(rowd, state=self.state)
        self.assertEqual(result['kind'], 'image')
        self.assertEqual(added, [])
        self.assertEqual(analyzed[0][1]['source'], 'library:Acme:a.png')

    def test_runneth_row_source(self):
        analyzed = []

        def download(url, dest, **kw):
            path = Path(dest) / 'x.mp4'
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'x')
            return path

        def analyze_video(file, **kw):
            analyzed.append(kw)
            return {'id': 'v1', 'media': 'video', 'vision': {'cost': 0.0},
                    'measured': {'width': 8, 'height': 8, 'ratio': '1:1', 'duration': 1.0, 'shots': []},
                    'card': {'what_it_is': {'format': 'mixed'}}, 'source': kw.get('source')}

        rowd = dict(source='runneth', id='N:abc', brand='Brand', media='video',
                    url='https://motionswipefile.blob.core.windows.net/x.mp4')
        with patch.object(R.reference_library, 'download', download), \
                patch.object(R.reference_video, 'analyze_video', analyze_video):
            result = R.take_row(rowd, state=self.state)
        self.assertEqual(result['kind'], 'video')
        self.assertEqual(analyzed[0]['source'], 'runneth:Brand:abc')


class CliTests(unittest.TestCase):
    def test_parser_accepts_find_and_take(self):
        from factory import factory
        parser = factory.build_parser()
        args = parser.parse_args(['reference', 'find', '--media', 'video'])
        self.assertEqual(args.reference_action, 'find')
        self.assertEqual(args.media, 'video')
        args = parser.parse_args(['reference', 'take', 'a_1', '--from-file', 'f.json', '--top', '2'])
        self.assertEqual(args.reference_action, 'take')
        self.assertEqual(args.top, 2)

    def test_find_handler_with_patched_sources(self):
        rows = [row(id='a_1', days=158, live=True, copies=3)]
        args = argparse.Namespace(reference_action='find', source='adradar', query=None, media=None, direction=None,
                                  angle=None, format=None, brand=None, min_days=None, live=False, kept=False,
                                  niches='ours', medium=None, limit=12, per_brand=2, per_format=3, min_purchases=2,
                                  sheet=None, save=None, json=False, state='state')
        output = io.StringIO()
        with patch.object(F, 'adradar_rows', lambda **k: list(rows)), contextlib.redirect_stdout(output):
            code = R.cmd(args)
        self.assertEqual(code, 0)
        self.assertIn('a_1', output.getvalue())
        self.assertIn('держит 158 дней', output.getvalue())


class LibraryAndRunnethTests(unittest.TestCase):
    def lib(self, **kw):
        base = dict(source='library', id='L:x', brand='Acme', media='image', vf=['post-it'],
                    formats=['post-it'], offers=['none'], season='evergreen', favorite=False,
                    fit='yes', url='https://cdn.jsdelivr.net/x.png', tags=[], category='',
                    summary='', live=None, meaning=None, snippet=None, days=None, kept=False,
                    copies=None, sample=False, directions=[], angles=[])
        base.update(kw)
        return base

    def rrow(self, **kw):
        base = dict(source='runneth', id='N:x', brand='Rune', media='video', active=True,
                    live=True, tags=['Before and After'], category='Supplements', summary='a story',
                    url='https://motionswipefile.blob.core.windows.net/x.mp4', formats=[], vf=[],
                    offers=[], season=None, favorite=False, fit=None, meaning=None, snippet=None,
                    days=None, kept=False, copies=None, sample=False, directions=[], angles=[])
        base.update(kw)
        return base

    def test_vf_library_and_runneth(self):
        rows = [self.lib(vf=['post-it']), self.lib(id='L:y', vf=['annotation']),
                self.rrow(tags=['Before and After'])]
        kept = F.apply_filters(rows, vf='post-it', tables=TABLES)
        self.assertEqual([r['id'] for r in kept], ['L:x'])
        kept = F.apply_filters(rows, vf='before-and-after', tables=TABLES)
        self.assertEqual([r['id'] for r in kept], ['N:x'])

    def test_category_season_offer(self):
        rows = [self.lib(id='L:1', category='Supplements', season='bfcm', offers=['amount-off']),
                self.lib(id='L:2', category='Vitamins', season='evergreen', offers=['none'])]
        self.assertEqual([r['id'] for r in F.apply_filters(rows, category='supp', tables=TABLES)], ['L:1'])
        self.assertEqual([r['id'] for r in F.apply_filters(rows, season='bfcm', tables=TABLES)], ['L:1'])
        self.assertEqual([r['id'] for r in F.apply_filters(rows, offer='amount-off', tables=TABLES)], ['L:1'])

    def test_fit_default_drops_no_and_any_fit_keeps(self):
        rows = [self.lib(id='L:1', fit='no'), self.lib(id='L:2', fit='risk'), self.lib(id='L:3', fit='yes')]
        self.assertEqual([r['id'] for r in F.apply_filters(rows, tables=TABLES)], ['L:2', 'L:3'])
        self.assertEqual(len(F.apply_filters(rows, any_fit=True, tables=TABLES)), 3)
        self.assertEqual([r['id'] for r in F.apply_filters(rows, fit='risk', tables=TABLES)], ['L:2'])

    def test_score_and_why(self):
        fav = self.lib(id='L:1', favorite=True)
        plain = self.lib(id='L:2')
        self.assertGreater(F.score(fav), F.score(plain))
        self.assertIn('любимое Alysha', F.why(fav))
        self.assertIn('пример вида post-it', F.why(plain))
        self.assertIn('кампания круглый год', F.why(plain))
        active = self.rrow(active=True)
        inactive = self.rrow(id='N:y', active=False)
        self.assertGreater(F.score(active), F.score(inactive))
        self.assertIn('библиотека Runneth, активна, Supplements, Before and After', F.why(active))

    def test_pick_groups_by_first_tag(self):
        rows = [self.rrow(id='N:1', brand='B1', tags=['t1']), self.rrow(id='N:2', brand='B2', tags=['t1']),
                self.rrow(id='N:3', brand='B3', tags=['t2'])]
        picked = F.pick(rows, limit=2, per_brand=5, per_format=1)
        self.assertEqual(sorted(r['id'] for r in picked), ['N:1', 'N:3'])

    def test_find_lines_use_vid_for_saved_pages(self):
        rows = [dict(row(id='a_1', formats_ru=['Скриншот СМС'], hook='')),
                dict(self.lib(id='L:x', vf=['post-it'])),
                dict(self.rrow(id='N:y', tags=['Before and After']))]
        text = '\n'.join(R._find_lines(rows))
        self.assertIn('Формат: Скриншот СМС', text)
        self.assertIn('Вид: post-it', text)
        self.assertIn('Вид: Before and After', text)
        self.assertNotIn('Формат: post-it', text)
        self.assertNotIn('Формат: Before and After', text)

    def test_sheet_uses_remote_url(self):
        rows = [dict(self.lib(url='https://cdn.jsdelivr.net/x.png'))]
        rows[0]['why'] = 'w'
        out = F.sheet_html(rows, title='t')
        self.assertIn('src="https://cdn.jsdelivr.net/x.png"', out)
        self.assertIn('библиотека', out)
        self.assertIn('Вид: post-it', out)
        rows = [dict(self.rrow(url='https://motionswipefile.blob.core.windows.net/x.mp4'))]
        rows[0]['why'] = 'w'
        out = F.sheet_html(rows, title='t')
        self.assertIn('<video class="pic" src="https://motionswipefile.blob.core.windows.net/x.mp4#t=1"'
                      ' preload="metadata" controls>', out)
        self.assertIn('Runneth', out)
        self.assertIn('Вид:', out)


if __name__ == '__main__':
    unittest.main()
