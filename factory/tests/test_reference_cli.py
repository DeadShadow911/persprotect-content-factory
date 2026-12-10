import argparse
import contextlib
import io
import json
import os
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from factory import core
from factory import reference as R
from factory import reference_vision as V

HERE = Path(__file__).resolve().parents[1]


def png(path, size=64):
    def chunk(kind, payload):
        return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', zlib.crc32(kind + payload))
    row = b'\x00' + b'\xff\x00\x00' * size
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0))
                     + chunk(b'IDAT', zlib.compress(row * size)) + chunk(b'IEND', b''))
    return path


CARD = {"what_it_is": {"medium": "photo", "looks_like": "a street scene", "native_feel": "organic_post"},
        "layout": {"structure": "grid", "focal_point": {"x": 50, "y": 50, "what": "center"}},
        "typography": [{"role": "headline", "text": "STOP", "size_pct": 12}]}


class AnalyzeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.state = self.root / 'state'
        self.image = png(self.root / 'source.png')
        self.env = patch.dict(os.environ, OPENROUTER_API_KEY='secret-key-value')
        self.env.start()
        self.addCleanup(self.env.stop)

    def http(self, calls):
        def call(url, body, headers, timeout):
            calls.append(body)
            return {'choices': [{'message': {'content': json.dumps(CARD)}}], 'model': 'fake/model',
                    'provider': 'fake', 'usage': {'total_tokens': 10, 'cost': 0.001}}
        return call

    def test_stores_and_repeat_does_not_spend(self):
        calls = []
        record = R.analyze_image(self.image, state=self.state, http=self.http(calls), ocr=lambda path: ['STOP'])
        self.assertEqual(record['schema'], 'persprotect.reference-card/v1')
        self.assertEqual(record['source'], '')
        self.assertEqual(record['ocr_lines'], ['STOP'])
        self.assertEqual(len(calls), 1)
        stored = self.root / 'state' / 'reference' / 'cards' / (record['id'] + '.json')
        self.assertTrue(stored.exists())

        again = R.analyze_image(self.image, state=self.state, http=self.http(calls))
        self.assertEqual(again['id'], record['id'])
        self.assertEqual(len(calls), 1)

        R.analyze_image(self.image, state=self.state, http=self.http(calls), force=True)
        self.assertEqual(len(calls), 2)

    def test_record_keeps_raw_answer_and_checks(self):
        record = R.analyze_image(self.image, state=self.state, http=self.http([]), ocr=lambda path: ['STOP', 'zz'])
        self.assertEqual(record['raw_answer'], CARD)
        self.assertEqual(record['checks'], {'ocr_words_in_card': 1.0, 'zones_kept': 0, 'zones_raw': 0})

    def test_ledger_written_without_key(self):
        R.analyze_image(self.image, state=self.state, http=self.http([]), ocr=lambda path: None)
        ledger = (self.state / 'reference' / 'spend.jsonl').read_text(encoding='utf-8')
        self.assertIn('openrouter', ledger)
        self.assertNotIn('secret-key-value', ledger)

    def test_prompt_has_format_list_only_when_synced(self):
        calls = []
        R.analyze_image(self.image, state=self.state, http=self.http(calls), ocr=lambda path: None)
        text = calls[0]['messages'][0]['content'][0]['text']
        self.assertNotIn('post-it: a note', text)

        synced = self.root / 'synced'
        root = synced / 'reference' / 'library'
        root.mkdir(parents=True)
        (root / 'index.md').write_text('| [post-it](post-it/) | a note | [c](c) | [e](e) |\n', encoding='utf-8')
        calls = []
        R.analyze_image(self.image, state=synced, http=self.http(calls), ocr=lambda path: None)
        text = calls[0]['messages'][0]['content'][0]['text']
        self.assertIn('FORMAT LIST', text)
        self.assertIn('post-it: a note', text)

    def test_failed_retry_spend_is_added_to_the_ledger(self):
        calls = []

        def http(url, body, headers, timeout):
            calls.append(body)
            if len(calls) == 1:
                return {'choices': [{'message': {'content': json.dumps(
                    {'what_it_is': {}, 'layout': {'structure': 'grid'}})}}],
                    'model': 'm', 'provider': 'p', 'usage': {'cost': 0.01}}
            return {'choices': [{'message': {'content': '{"what_it_is"'}}],
                    'model': 'm', 'provider': 'p', 'usage': {'cost': 0.02}}

        with self.assertRaises(V.VisionError):
            R.analyze_image(self.image, state=self.state, http=http, ocr=lambda path: None)
        lines = [json.loads(line) for line in
                 (self.state / 'reference' / 'spend.jsonl').read_text(encoding='utf-8').splitlines()]
        self.assertAlmostEqual(sum(line['cost'] for line in lines), 0.05)
        self.assertTrue(any(line.get('failed') for line in lines))


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.state = self.root / 'state'

    def test_build_parser_accepts_list(self):
        from factory import factory
        args = factory.build_parser().parse_args(['reference', 'list'])
        self.assertEqual(args.cmd, 'reference')
        self.assertEqual(args.fn.__name__, 'cmd')

    def test_build_parser_accepts_slots_and_template(self):
        from factory import factory
        parser = factory.build_parser()
        self.assertEqual(parser.parse_args(['reference', 'slots', 'abcdef']).reference_action, 'slots')
        self.assertEqual(parser.parse_args(['reference', 'template', 'abcdef']).reference_action, 'template')
        prompt = parser.parse_args(['reference', 'prompt', 'abcdef', '--hook', 'H001', '--body', 'x', '--body', 'y'])
        self.assertEqual(prompt.body, ['x', 'y'])

    def test_show_and_list_handlers(self):
        with contextlib.redirect_stdout(io.StringIO()):
            code = R.cmd(argparse.Namespace(reference_action='list', state=str(self.state), json=True))
        self.assertEqual(code, 0)

    def test_slots_and_template_handlers(self):
        env = patch.dict(os.environ, OPENROUTER_API_KEY='secret-key-value')
        env.start()
        self.addCleanup(env.stop)

        def call(url, body, headers, timeout):
            return {'choices': [{'message': {'content': json.dumps(CARD)}}], 'model': 'fake/model',
                    'provider': 'fake', 'usage': {'total_tokens': 10, 'cost': 0.001}}
        record = R.analyze_image(png(self.root / 'source.png'), state=self.state, http=call)

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = R.cmd(argparse.Namespace(reference_action='slots', id=record['id'][:6], state=str(self.state), json=True))
        self.assertEqual(code, 0)
        self.assertIn('STOP', output.getvalue())

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = R.cmd(argparse.Namespace(reference_action='template', id=record['id'][:6], state=str(self.state),
                                            ratio=None, save=None, json=False))
        self.assertEqual(code, 0)
        self.assertIn('LETTERING', output.getvalue())
        self.assertNotIn('STOP', output.getvalue())

    def test_unknown_id_returns_3(self):
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            code = R.cmd(argparse.Namespace(reference_action='show', id='abcdef', state=str(self.state), json=True))
        self.assertEqual(code, 3)
        self.assertIn('abcdef', errors.getvalue())

    def test_prompt_handler(self):
        calls = []
        env = patch.dict(os.environ, OPENROUTER_API_KEY='secret-key-value')
        env.start()
        self.addCleanup(env.stop)

        def call(url, body, headers, timeout):
            calls.append(body)
            return {'choices': [{'message': {'content': json.dumps(CARD)}}], 'model': 'fake/model',
                    'provider': 'fake', 'usage': {'total_tokens': 10, 'cost': 0.001}}
        record = R.analyze_image(png(self.root / 'source.png'), state=self.state, http=call)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = R.cmd(argparse.Namespace(reference_action='prompt', id=record['id'][:6], hook='H001', sub=None,
                                            cta=None, ratio=None, save=None, json=False, state=str(self.state)))
        self.assertEqual(code, 0)
        self.assertIn('RULES:', output.getvalue())


class ResolveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(self.tmp.cleanup)
        self.state = Path(self.tmp.name) / 'state'

    def store(self, card_id):
        core.write_json(self.state / 'reference' / 'cards' / (card_id + '.json'), {'id': card_id})

    def test_rejects_a_non_hex_prefix(self):
        with self.assertRaisesRegex(ValueError, 'card id is 6 to 16 hex characters'):
            R._resolve(self.state, 'ABCDEF')
        with self.assertRaisesRegex(ValueError, 'card id is 6 to 16 hex characters'):
            R._resolve(self.state, 'not-a-card')

    def test_rejects_a_short_or_long_prefix(self):
        for bad in ('abcde', 'a' * 17, '', 'abcd'):
            with self.assertRaises(ValueError):
                R._resolve(self.state, bad)

    def test_prefix_matches_by_startswith(self):
        self.store('abcdef0123456789')
        self.assertEqual(R._resolve(self.state, 'abcdef'), 'abcdef0123456789')

    def test_unknown_hex_prefix(self):
        with self.assertRaisesRegex(ValueError, 'unknown reference id'):
            R._resolve(self.state, 'abcdef')

    def test_ambiguous_hex_prefix(self):
        self.store('abcdef0000000001')
        self.store('abcdef0000000002')
        with self.assertRaisesRegex(ValueError, 'ambiguous'):
            R._resolve(self.state, 'abcdef')

    def test_compare_help_names_the_prefix_form(self):
        from factory import factory
        parser = factory.build_parser()
        top = next(a for a in parser._actions if getattr(a, 'choices', None) and 'reference' in a.choices)
        reference = top.choices['reference']
        actions = next(a for a in reference._actions if getattr(a, 'choices', None) and 'compare' in a.choices)
        help_text = actions.choices['compare'].format_help()
        self.assertIn('stored card id or its first 6 characters (see', help_text)
        self.assertIn('reference list)', help_text)


class VisionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.state = self.root / 'state'
        self.image = png(self.root / 'source.png')
        self.config = V.load_config()
        self.env = patch.dict(os.environ, OPENROUTER_API_KEY='KEY-SENTINEL')
        self.env.start()
        self.addCleanup(self.env.stop)

    def response(self, content, cost):
        return {'choices': [{'message': {'content': content}}], 'model': 'fake/model', 'provider': 'fake',
                'usage': {'total_tokens': 7, 'cost': cost}}

    def test_empty_content_retried_and_costs_summed(self):
        calls = []

        def http(url, body, headers, timeout):
            calls.append(body)
            if len(calls) == 1:
                return self.response('', 0.001)
            return self.response(json.dumps(CARD), 0.002)

        result = V.call_openrouter('prompt', [self.image], config=self.config, http=http)
        self.assertEqual(len(calls), 2)
        self.assertAlmostEqual(result['cost'], 0.003)
        self.assertEqual(result['json']['what_it_is']['medium'], 'photo')
        self.assertEqual(result['tokens'], 7)

    def test_parse_json_code_fences(self):
        self.assertEqual(V.parse_json('```json\n{"a": 1}\n```'), {'a': 1})

    def test_limit_reached_before_any_call(self):
        calls = []
        with self.assertRaisesRegex(V.VisionError, 'spend limit reached'):
            V.run('p', [self.image], state=self.state, config=self.config,
                  http=lambda *a: calls.append(a) or {}, spent_so_far=0.05, max_cost=0.05)
        self.assertEqual(calls, [])

    def test_ledger_line_and_no_key(self):
        def http(url, body, headers, timeout):
            return self.response(json.dumps(CARD), 0.001)

        V.run('p', [self.image], state=self.state, config=self.config, http=http, kind='image', ref_id='abc')
        ledger = (self.state / 'reference' / 'spend.jsonl').read_text(encoding='utf-8')
        self.assertIn('"kind": "image"', ledger)
        self.assertIn('"ref_id": "abc"', ledger)
        self.assertNotIn('KEY-SENTINEL', ledger)

    def test_error_text_never_has_key(self):
        def http(url, body, headers, timeout):
            raise V.VisionError('HTTP 400: bad request')

        with self.assertRaisesRegex(V.VisionError, 'HTTP 400'):
            V.call_openrouter('p', [self.image], config=self.config, http=http)

    def test_no_key_raises(self):
        with patch.object(V, 'load_key', return_value=None):
            with self.assertRaisesRegex(V.VisionError, 'no OpenRouter key'):
                V.call_openrouter('p', [self.image], config=self.config, http=lambda *a: {})

    def test_vision_error_cost_defaults_to_zero(self):
        self.assertEqual(V.VisionError('boom').cost, 0.0)
        self.assertEqual(V.VisionError('boom', cost=0.25).cost, 0.25)

    def test_truncated_twice_writes_one_failed_ledger_line(self):
        calls = []

        def http(url, body, headers, timeout):
            calls.append(body)
            return self.response('{"a": 1', 0.001 if len(calls) == 1 else 0.002)

        with self.assertRaises(V.VisionError) as ctx:
            V.run('p', [self.image], state=self.state, config=self.config, http=http, kind='image', ref_id='abc')
        self.assertEqual(len(calls), 2)
        self.assertAlmostEqual(ctx.exception.cost, 0.003)
        lines = [json.loads(line) for line in
                 (self.state / 'reference' / 'spend.jsonl').read_text(encoding='utf-8').splitlines()]
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0]['failed'])
        self.assertAlmostEqual(lines[0]['cost'], 0.003)
        self.assertEqual(lines[0]['kind'], 'image')

    def test_budget_exhausted_after_a_failed_answer_skips_the_retry(self):
        calls = []

        def http(url, body, headers, timeout):
            calls.append(body)
            return self.response('{"a": 1', 0.05)

        with self.assertRaisesRegex(V.VisionError, 'spend limit reached after a failed answer') as ctx:
            V.call_openrouter('p', [self.image], config=self.config, http=http, budget=0.01)
        self.assertEqual(len(calls), 1)
        self.assertAlmostEqual(ctx.exception.cost, 0.05)


if __name__ == '__main__':
    unittest.main()


def _small_png():
    import struct
    import zlib

    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff)
    raw = b''.join(b'\x00' + b'\xff\x00\x00' * 4 for _ in range(4))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 4, 4, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))


class VisionRetryChecks(unittest.TestCase):
    def test_cut_off_json_is_retried_with_a_bigger_budget(self):
        from factory import reference_vision as V
        calls = []

        def http(url, body, headers, timeout):
            calls.append(body['max_tokens'])
            text = '{"a": 1' if len(calls) == 1 else '{"a": 1}'
            return {'choices': [{'message': {'content': text}}], 'usage': {'cost': 0.001, 'total_tokens': 5}, 'model': 'm', 'provider': 'p'}

        with tempfile.TemporaryDirectory() as folder:
            image = Path(folder) / 'x.png'
            image.write_bytes(_small_png())
            old = V.load_key
            V.load_key = lambda: 'secret-key-value'
            try:
                result = V.call_openrouter('p', [image], config={'vision': {'model': 'm', 'max_tokens': 10, 'retry_max_tokens': 20}}, http=http)
            finally:
                V.load_key = old
        self.assertEqual(calls, [10, 20])
        self.assertEqual(result['json'], {'a': 1})
        self.assertAlmostEqual(result['cost'], 0.002)


class LibraryCliTests(unittest.TestCase):
    def test_parser_accepts_library_sync(self):
        from factory import factory
        args = factory.build_parser().parse_args(['reference', 'library', 'sync'])
        self.assertEqual(args.reference_action, 'library')
        self.assertEqual(args.library_action, 'sync')

    def test_parser_accepts_spread_library_and_format(self):
        from factory import factory
        parser = factory.build_parser()
        spread = parser.parse_args(['reference', 'spread', '--media', 'image', '--direction', 'SC'])
        self.assertEqual(spread.per_format, 2)
        self.assertEqual(parser.parse_args(['reference', 'library', 'index-runneth']).library_action, 'index-runneth')
        self.assertEqual(parser.parse_args(['reference', 'format', 'post-it']).token, 'post-it')
        find = parser.parse_args(['reference', 'find', '--source', 'library', '--vf', 'post-it', '--fit', 'risk'])
        self.assertEqual(find.source, 'library')
        self.assertEqual(find.vf, 'post-it')
        self.assertTrue(find.fit == 'risk')

    def test_spread_rows(self):
        fmts = [{'token': 'post-it', 'what': 'a note', 'fit': 'yes', 'why': ''},
                {'token': 'unboxing', 'what': 'a box', 'fit': 'no', 'why': 'needs a box'},
                {'token': 'news', 'what': 'the news', 'fit': 'risk', 'why': 'meta risk'},
                {'token': 'no-examples', 'what': 'z', 'fit': 'yes', 'why': ''}]
        entries = [{'file': 'a.png', 'formats': ['post-it'], 'media': 'image', 'url': 'u1'},
                   {'file': 'b.mp4', 'formats': ['post-it'], 'media': 'video', 'url': 'u2'},
                   {'file': 'c.png', 'formats': ['news'], 'media': 'image', 'url': 'u3'}]
        comps = [{'id': 'a_1', 'media': 'image', 'formats': ['post-it'], 'directions': ['SC'], 'hook': 'note',
                  'summary': ''}]
        runneth = [{'id': 'N:1', 'tags': ['post it'], 'media': 'image', 'url': 'r1', 'brand': 'B'}]
        rows = R.spread_rows(fmts, entries, comps, runneth, media='image', direction='SC')
        tokens = [row['token'] for row in rows]
        self.assertIn('post-it', tokens)
        self.assertIn('news', tokens)
        self.assertNotIn('unboxing', tokens)
        self.assertNotIn('no-examples', tokens)
        self.assertEqual(next(row for row in rows if row['token'] == 'news')['fit'], 'risk')
        post = next(row for row in rows if row['token'] == 'post-it')
        self.assertEqual([entry['file'] for entry in post['library']], ['a.png'])
        self.assertEqual(post['competitors'][0]['id'], 'a_1')
        self.assertEqual(post['runneth'][0]['id'], 'N:1')


class TakeAndCapabilitiesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.state = self.root / 'state'

    def test_spread_sheet_is_russian(self):
        rows = [{'token': 'post-it', 'what': 'a note', 'fit': 'yes', 'why': '',
                 'library': [{'url': 'u1', 'file': 'a.png'}], 'competitors': [], 'runneth': []},
                {'token': 'news', 'what': 'the news', 'fit': 'risk', 'why': 'meta risk',
                 'library': [{'url': 'u2', 'file': 'b.png'}], 'competitors': [], 'runneth': []}]
        dest = self.root / 'sheet.html'
        R._spread_sheet(rows, self.state, dest, 'Спам-звонки')
        text = dest.read_text(encoding='utf-8')
        self.assertIn('Боль: Спам-звонки. Видов: 2.', text)
        self.assertIn('подходит', text)
        self.assertIn('осторожно: meta risk', text)
        self.assertIn('a note', text)
        self.assertIn('библиотека', text)

    def test_take_parser_id_is_optional(self):
        from factory import factory
        parser = factory.build_parser()
        args = parser.parse_args(['reference', 'take', '--from-file', 'f.json', '--top', '2'])
        self.assertIsNone(args.id)
        self.assertEqual(args.top, 2)
        self.assertEqual(parser.parse_args(['reference', 'take', 'a_1']).id, 'a_1')

    def test_take_without_any_input_is_a_clear_error(self):
        args = argparse.Namespace(reference_action='take', id=None, from_file=None, top=None,
                                  source_kind=None, backend=None, model=None, force=False, max_cost=None,
                                  json=False, state=str(self.state))
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            code = R.cmd(args)
        self.assertEqual(code, 3)
        self.assertIn('reference id', errors.getvalue())

    def test_capabilities_with_empty_state(self):
        from factory import factory
        parsed = factory.build_parser().parse_args(['reference', 'capabilities', '--json'])
        self.assertEqual(parsed.reference_action, 'capabilities')
        self.assertTrue(parsed.json)
        info = R.capabilities(self.state)
        self.assertIsInstance(info, dict)
        self.assertIn('money_ru', info)
        self.assertEqual([step['name'] for step in info['steps']][:3], ['find', 'take', 'show'])
        args = argparse.Namespace(reference_action='capabilities', json=True, state=str(self.state))
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = R.cmd(args)
        self.assertEqual(code, 0)
        self.assertTrue(output.getvalue().strip())
