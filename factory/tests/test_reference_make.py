# -*- coding: utf-8 -*-
"""Plan -> human review -> dry-run send gate for reference_copy batches (BRIEF-55D)."""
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
from factory import reference_make as RM
from factory import refs as refs_mod
from factory import textcheck
from factory.lesson_models import visible_strings
from factory.reference_card import CardError

HERE = Path(__file__).resolve().parents[1]

CARD = {"what_it_is": {"medium": "photo", "looks_like": "a kitchen scene", "native_feel": "organic_post"},
        "layout": {"structure": "band_top", "focal_point": {"x": 50, "y": 40, "what": "the phone"},
                   "zones": [{"role": "headline", "box": [5, 5, 95, 25], "what": "big words"}]},
        "typography": [{"role": "headline", "text": "STOP THE LEAK", "size_pct": 14}]}

OUT_OF_BANK = "A new number does not mean a new caller"
EVIDENCE = "I read every prompt of this batch myself"


def png(path, size=64):
    def chunk(kind, payload):
        return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', zlib.crc32(kind + payload))
    row = b'\x00' + b'\xff\x00\x00' * size
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0))
                     + chunk(b'IDAT', zlib.compress(row * size)) + chunk(b'IEND', b''))
    return path


def vision_http(url, body, headers, timeout):
    return {'choices': [{'message': {'content': json.dumps(CARD)}}], 'model': 'fake/model', 'provider': 'fake',
            'usage': {'total_tokens': 10, 'cost': 0.001}}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.out = self.root / 'out'
        self.state = self.root / 'state'
        self.image = png(self.root / 'source.png')
        env = patch.dict(os.environ, OPENROUTER_API_KEY='secret-key-value')
        env.start()
        self.addCleanup(env.stop)

    def record(self, **kwargs):
        kwargs.setdefault('ocr', lambda path: ['STOP THE LEAK'])
        return R.analyze_image(self.image, state=self.state, http=vision_http, **kwargs)

    def entry(self, headline, **kwargs):
        entry = dict(copy={'headline': headline}, hook_id=None, angle='spam_calls', approval=None)
        entry.update(kwargs)
        return entry


class PlanTests(Base):
    def test_bank_plan_is_a_valid_reference_copy_batch(self):
        record = self.record()
        copies = RM.copies_from_args(hooks=['H001'])
        self.assertEqual(copies[0]['angle'], 'spam_calls')
        batch = RM.plan(record, copies, out=self.out, state=self.state)
        core.validate_batch(batch)
        self.assertEqual(batch['mode'], 'reference_copy')
        item = batch['items'][0]
        self.assertTrue(item['id'].startswith('AIF_'))
        self.assertEqual(item['kind'], 'reference_copy')
        self.assertEqual(item['model'], 'chatgpt_imagegen')
        self.assertEqual(item['ratio'], '1:1')
        self.assertTrue((self.out / batch['batch_id'] / 'batch.json').is_file())
        compiled = R.compile_record(record, copies[0]['copy'])
        self.assertEqual(textcheck.expected_strings(item), compiled['visible_text'])
        self.assertEqual(visible_strings(item['prompt']), compiled['visible_text'])
        self.assertEqual(item['reference_card']['prompt_sha256'], RM.lesson_models.digest(item['prompt']))

    def test_body_sub_and_cta_reach_the_expected_strings(self):
        record = self.record()
        copies = [self.entry('Getting spam calls? Check if your info was exposed')]
        item = RM.plan_items(record, copies)[0]
        self.assertEqual(item['copy']['hook'], 'Getting spam calls? Check if your info was exposed')
        self.assertEqual(textcheck.expected_strings(item), visible_strings(item['prompt']))

    def test_video_record_is_refused(self):
        record = dict(self.record())
        record['media'] = 'video'
        with self.assertRaisesRegex(CardError, 'video pack'):
            RM.plan_items(record, [self.entry('A headline')])

    def test_plan_items_passes_the_entry_angle_to_the_hero(self):
        from factory import reference_card as C
        card, _ = C.validate_image_card({
            'what_it_is': {'medium': 'photo', 'looks_like': 'white box with two bottles'},
            'product': {'present': True, 'what': 'shampoo bottles', 'physical': True,
                        'idea_without_product': 'two handwritten sticky notes stuck on the main object'},
            'layout': {'structure': 'object_in_scene'},
            'typography': [{'role': 'headline', 'text': 'BIG', 'size_pct': 10}]})
        record = dict(card=card, source='own:x', media='image', measured={'ratio': '1:1'}, ocr_lines=[],
                      id='abc', sha256='s')
        items = RM.plan_items(record, [self.entry('A headline', angle='data_brokers')])
        self.assertIn('an open laptop with its screen lit', items[0]['prompt'])
        self.assertNotIn('shampoo', items[0]['prompt'].lower())

    def test_with_ref_replaces_the_first_line(self):
        record = self.record()
        try:
            ref = refs_mod.add(png(self.root / 'ref.png'), ['layout', 'style'], 'own:test', root=self.root)
        except (ValueError, OSError) as exc:
            self.skipTest('refs registry not writable in a temp root: ' + str(exc))
        with patch.object(refs_mod, 'HERE', self.root):
            items = RM.plan_items(record, [self.entry('A headline')], with_ref=ref['id'])
        self.assertEqual(items[0]['prompt'].split('\n')[0], RM.REFERENCE_LINE)
        self.assertEqual([row['role'] for row in items[0]['refs']], ['layout'])
        self.assertEqual(items[0]['refs'][0]['id'], ref['id'])

    def test_approved_copy_file(self):
        path = self.root / 'approved.json'
        path.write_text(json.dumps({'reviewer': 'max', 'evidence': EVIDENCE,
                                    'copy': {'headline': OUT_OF_BANK}, 'angle': 'spam_calls'}), encoding='utf-8')
        copies = RM.copies_from_args(hooks=[], approved_file=str(path))
        self.assertEqual(len(copies), 1)
        self.assertIsNone(copies[0]['hook_id'])
        approval = copies[0]['approval']
        self.assertEqual(approval['reviewer'], 'max')
        self.assertEqual(approval['copy'], {'hook': OUT_OF_BANK})
        self.assertEqual(approval['sha256'], RM.lesson_models.digest({'hook': OUT_OF_BANK}))

    def test_approved_copy_file_is_refused_without_max(self):
        path = self.root / 'approved.json'
        path.write_text(json.dumps({'reviewer': 'claude', 'evidence': EVIDENCE,
                                    'copy': {'headline': OUT_OF_BANK}, 'angle': 'spam_calls'}), encoding='utf-8')
        with self.assertRaises(CardError):
            RM.copies_from_args(hooks=[], approved_file=str(path))

    def test_approved_copy_file_is_refused_with_short_evidence(self):
        path = self.root / 'approved.json'
        path.write_text(json.dumps({'reviewer': 'max', 'evidence': 'ok',
                                    'copy': {'headline': OUT_OF_BANK}, 'angle': 'spam_calls'}), encoding='utf-8')
        with self.assertRaises(CardError):
            RM.copies_from_args(hooks=[], approved_file=str(path))

    def test_parser_accepts_the_plan_action(self):
        from factory import factory
        args = factory.build_parser().parse_args(['reference', 'plan', 'abc123', '--hook', 'H001'])
        self.assertEqual(args.reference_action, 'plan')
        self.assertEqual(args.id, 'abc123')
        self.assertEqual(args.hook, 'H001')

    def test_parser_accepts_the_new_actions(self):
        from factory import factory
        parser = factory.build_parser()
        self.assertEqual(parser.parse_args(['reference', 'check', '--batch', 'b']).reference_action, 'check')
        review = parser.parse_args(['reference', 'review', '--batch', 'b', '--reviewer', 'max', '--evidence', 'x' * 12])
        self.assertEqual(review.id, None)
        self.assertEqual(parser.parse_args(['reference', 'variety', 'a.png', '--threshold', '0.5']).threshold, 0.5)
        compare = parser.parse_args(['reference', 'compare', '--batch', 'b'])
        self.assertIsNone(compare.ref_id)
        self.assertIsNone(compare.image)


class CliTests(Base):
    def namespace(self, **kwargs):
        import argparse
        base = dict(reference_action='plan', id='', hook=None, hooks=None, sub=None, cta=None, body=None,
                    approved_copy=None, ratio=None, with_ref=None, json=False, out=str(self.out), state=str(self.state), no_meaning='тест')
        base.update(kwargs)
        return argparse.Namespace(**base)

    def test_cli_plan_prints_the_batch_and_the_next_steps(self):
        import contextlib
        import io
        record = self.record()
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = R.cmd(self.namespace(id=record['id'][:6], hook='H001'))
        self.assertEqual(code, 0)
        text = output.getvalue()
        self.assertIn('Batch: ', text)
        self.assertIn('reference review', text)
        self.assertIn('reference check', text)
        self.assertIn('--confirm-images 1', text)
        self.assertIn('LETTERING:', text)

    def test_cli_plan_needs_a_meaning_review(self):
        import contextlib
        import io
        record = self.record()
        with contextlib.redirect_stderr(io.StringIO()) as err:
            code = R.cmd(self.namespace(id=record['id'][:6], hook='H001', no_meaning=''))
        self.assertNotEqual(code, 0)
        self.assertIn('разбора смысла', err.getvalue())
        self.assertFalse(list(Path(self.out).glob('*/batch.json')))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(R.cmd(self.namespace(id=record['id'][:6], hook='H001', no_meaning='проверка')), 0)
        stored = json.loads(next(Path(self.out).glob('*/batch.json')).read_text(encoding='utf-8'))
        self.assertEqual(stored['no_meaning'], 'проверка')

    def test_cli_check_and_review_exit_codes(self):
        import argparse
        import contextlib
        import io
        record = self.record()
        batch = RM.plan(record, RM.copies_from_args(hooks=['H001']), out=self.out, state=self.state)
        bdir = str(self.out / batch['batch_id'])
        with contextlib.redirect_stdout(io.StringIO()):
            code = R.cmd(argparse.Namespace(reference_action='check', batch=bdir, json=False,
                                            out=str(self.out), state=str(self.state)))
        self.assertEqual(code, 3)
        with contextlib.redirect_stdout(io.StringIO()):
            code = R.cmd(argparse.Namespace(reference_action='review', batch=bdir, reviewer='max', evidence=EVIDENCE,
                                            id=None, out=str(self.out), state=str(self.state)))
        self.assertEqual(code, 0)
        with contextlib.redirect_stdout(io.StringIO()):
            code = R.cmd(argparse.Namespace(reference_action='check', batch=bdir, json=True,
                                            out=str(self.out), state=str(self.state)))
        self.assertEqual(code, 0)


class ReviewCheckTests(Base):
    """The acceptance test: an item goes from `not reviewed yet` to no reasons at all."""

    def batch(self, copies):
        record = self.record()
        return RM.plan(record, copies, out=self.out, state=self.state)

    def test_unreviewed_then_reviewed_is_clean(self):
        batch = self.batch(RM.copies_from_args(hooks=['H001']))
        bdir = self.out / batch['batch_id']
        before = RM.check(bdir)
        self.assertEqual(before['items'], 1)
        item_id = batch['items'][0]['id']
        self.assertIn(item_id, before['bad'])
        self.assertTrue(any(reason.startswith('not reviewed yet: ') for reason in before['bad'][item_id]),
                        before['bad'][item_id])
        result = RM.review(bdir, self.state, 'max', EVIDENCE)
        self.assertEqual(result['reviewed'], [item_id])
        after = RM.check(bdir)
        self.assertEqual(after, {'items': 1, 'bad': {}})
        ledger = core.read_json(self.state / 'prompt-reviews.json')
        self.assertEqual(len(ledger), 1)
        self.assertEqual(ledger[0]['batch_id'], batch['batch_id'])
        self.assertEqual(ledger[0]['reviewed_by'], 'max')

    def test_text_outside_the_bank_is_reported(self):
        batch = self.batch([self.entry(OUT_OF_BANK)])
        bdir = self.out / batch['batch_id']
        result = RM.check(bdir)
        self.assertIn(batch['items'][0]['id'], result['bad'])
        self.assertTrue(result['bad'][batch['items'][0]['id']])

    def test_approved_copy_passes_the_gate(self):
        path = self.root / 'approved.json'
        path.write_text(json.dumps({'reviewer': 'max', 'evidence': EVIDENCE,
                                    'copy': {'headline': OUT_OF_BANK}, 'angle': 'spam_calls'}), encoding='utf-8')
        batch = self.batch(RM.copies_from_args(hooks=[], approved_file=str(path)))
        bdir = self.out / batch['batch_id']
        RM.review(bdir, self.state, 'max', EVIDENCE)
        self.assertEqual(RM.check(bdir), {'items': 1, 'bad': {}})

    def test_review_refuses_an_agent_name(self):
        batch = self.batch(RM.copies_from_args(hooks=['H001']))
        with self.assertRaises(ValueError):
            RM.review(self.out / batch['batch_id'], self.state, 'claude', EVIDENCE)

    def test_review_refuses_short_evidence(self):
        batch = self.batch(RM.copies_from_args(hooks=['H001']))
        with self.assertRaises(ValueError):
            RM.review(self.out / batch['batch_id'], self.state, 'max', 'short')

    def test_review_refuses_a_changed_prompt(self):
        batch = self.batch(RM.copies_from_args(hooks=['H001']))
        bdir = self.out / batch['batch_id']
        data = core.read_json(bdir / 'batch.json')
        data['items'][0]['prompt'] = data['items'][0]['prompt'] + '\nExtra line.'
        core.write_json(bdir / 'batch.json', data)
        with self.assertRaisesRegex(ValueError, 'changed after planning'):
            RM.review(bdir, self.state, 'max', EVIDENCE)

    def test_review_refuses_when_unattended(self):
        batch = self.batch(RM.copies_from_args(hooks=['H001']))
        with patch.dict(os.environ, FACTORY_UNATTENDED='1'):
            with self.assertRaises(ValueError):
                RM.review(self.out / batch['batch_id'], self.state, 'max', EVIDENCE)

    def test_review_applies_to_reference_copy_batches_only(self):
        bdir = self.root / 'other'
        core.write_json(bdir / 'batch.json', {'batch_id': 'X', 'mode': 'text_on_surface', 'items': []})
        with self.assertRaises(ValueError):
            RM.review(bdir, self.state, 'max', EVIDENCE)


if __name__ == '__main__':
    unittest.main()
