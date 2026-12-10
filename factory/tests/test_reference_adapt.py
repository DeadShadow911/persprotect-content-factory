# -*- coding: utf-8 -*-
"""`reference adapt`: rewrite the visual idea of a reference for our product (BRIEF-55H)."""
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

from factory import reference as R
from factory import reference_adapt as A
from factory import reference_make as RM
from factory import reference_video as RV
from factory import reference_video_prompt as RP
from factory import reference_card as C
from factory.lesson_models import visible_strings
from factory.reference_card import CardError

HERE = Path(__file__).resolve().parents[1]

WHITEBOARD = {
    'what_it_is': {'medium': 'handwritten_note',
                   'looks_like': 'handwritten whiteboard comparing a crossed-out old option to a checked new '
                                 'option, with a note about no bloating',
                   'native_feel': 'real_world_object'},
    'product': {'present': True, 'what': 'a drink powder', 'physical': True,
                'idea_without_product': 'handwritten whiteboard comparing a crossed-out old option to a checked '
                                        'new option'},
    'layout': {'structure': 'object_in_scene',
               'focal_point': {'x': 50, 'y': 50, 'what': 'hand-drawn jar and tub sketches'},
               'eye_path': ['the crossed-out old option', 'the checked new option'],
               'zones': [{'role': 'product', 'box': [10, 10, 90, 60], 'what': 'hand-drawn jar and tub sketches'},
                         {'role': 'headline', 'box': [5, 5, 95, 12], 'what': 'big words'}],
               'text_area_pct': 20},
    'setting': {'place': 'a kitchen counter', 'time_of_day': 'indoor_warm',
                'props': ['a jar of gummies', 'a tub of powder']},
    'graphics': ['a hand-drawn jar', 'a check mark'],
    'typography': [{'role': 'headline', 'text': 'NO BLOATING', 'size_pct': 12}],
    'texture': 'chalk on a whiteboard',
    'mood': 'friendly and casual',
}

ADAPTED = {
    'looks_like': 'handwritten whiteboard comparing a crossed-out phone to a checked phone next to a stack of mail',
    'focal': 'a laptop on a kitchen table with a blurred people-search style page',
    'eye_path': ['the crossed-out phone', 'the checked phone'],
    'zones': ['a laptop with blurred blocks on the screen', 'large handwritten words'],
    'place': 'a kitchen table at home',
    'props': ['a stack of mail', 'a phone that keeps ringing'],
    'graphics': ['a crossed-out phone icon', 'a check mark'],
    'texture': 'chalk marks on a whiteboard',
    'mood': 'calm and hopeful',
    'hero': 'an ordinary smartphone and a stack of mail',
}

HOSTILE = {
    'looks_like': 'a billboard that says "Cloaked removes your listings." for PersProtect',
    'focal': 123,
    'eye_path': ['Text: BUY NOW', 'Elon Musk points at it'],
    'zones': ['$19.99 only', 'PersProtect'],
    'place': 'Elon Musk at home',
    'props': 'not a list',
    'graphics': ['gummies'],
    'texture': None,
    'mood': 'Text: BUY',
    'hero': 'Cloaked PersProtect box with Elon Musk',
}

EVIDENCE = 'I read every prompt of this batch myself'


def png(path, size=64):
    def chunk(kind, payload):
        return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', zlib.crc32(kind + payload))
    row = b'\x00' + b'\xff\x00\x00' * size
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0))
                     + chunk(b'IDAT', zlib.compress(row * size)) + chunk(b'IEND', b''))
    return path


def http_json(payload, cost=0.001, calls=None):
    def call(url, body, headers, timeout):
        if calls is not None:
            calls.append(body)
        return {'choices': [{'message': {'content': json.dumps(payload)}}], 'model': 'deepseek/fake-model',
                'provider': 'fake', 'usage': {'total_tokens': 10, 'cost': cost}}
    return call


def image_record():
    card, _ = C.validate_image_card(WHITEBOARD)
    return {'schema': 'persprotect.reference-card/v1', 'id': 'a' * 16, 'media': 'image', 'card': card,
            'measured': {'ratio': '1:1'}, 'ocr_lines': [], 'source': ''}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.state = self.root / 'state'
        self.out = self.root / 'out'
        env = patch.dict(os.environ, OPENROUTER_API_KEY='secret-key-value')
        env.start()
        self.addCleanup(env.stop)

    def stored(self, card_id):
        return (self.state / 'reference' / 'cards' / (card_id + '.json')).is_file()


class FieldsTests(Base):
    def test_image_fields(self):
        fields = A.fields_of(image_record())
        self.assertEqual(fields['looks_like'],
                         'handwritten whiteboard comparing a crossed-out old option to a checked new option')
        self.assertEqual(fields['focal'], 'hand-drawn jar and tub sketches')
        self.assertEqual(fields['eye_path'], ['the crossed-out old option', 'the checked new option'])
        self.assertEqual(len(fields['zones']), 2)
        self.assertEqual(fields['place'], 'a kitchen counter')
        self.assertEqual(fields['props'], ['a jar of gummies', 'a tub of powder'])
        self.assertEqual(fields['graphics'], ['a hand-drawn jar', 'a check mark'])
        self.assertEqual(fields['texture'], 'chalk on a whiteboard')
        self.assertEqual(fields['mood'], 'friendly and casual')

    def test_logo_zone_keeps_its_position(self):
        card, _ = C.validate_image_card({
            'what_it_is': {'medium': 'photo'}, 'layout': {'structure': 'grid', 'zones': [
                {'role': 'headline', 'box': [5, 5, 95, 25], 'what': 'big words'},
                {'role': 'logo', 'box': [80, 80, 95, 90], 'what': 'ACMECOVE'},
                {'role': 'small_line', 'box': [5, 90, 40, 95], 'what': 'since 2019'},
                {'role': 'object', 'box': [10, 40, 50, 70], 'what': 'a phone'}]},
            'typography': [{'role': 'headline', 'text': 'BIG', 'size_pct': 10}]})
        fields = A.fields_of({'media': 'image', 'card': card})
        self.assertEqual(fields['zones'], ['big words', '', '', 'a phone'])

    def test_direction_words(self):
        self.assertEqual(A.direction_words('spam_calls'), 'spam and robocalls')
        self.assertEqual(A.direction_words('data_brokers'),
                         'data broker and people-search sites selling personal details')
        self.assertEqual(A.direction_words('unknown'), 'personal data exposure')


class ValidateTests(Base):
    def test_wrong_shapes_blank_and_never_fall_back(self):
        fields = A.fields_of(image_record())
        out = A.validate_adaptation(HOSTILE, fields)
        self.assertEqual(out['focal'], '')
        self.assertEqual(out['texture'], '')
        self.assertEqual(out['props'], ['', ''])
        self.assertEqual(out['graphics'], ['', ''])
        self.assertEqual(out['looks_like'], '')
        self.assertEqual(out['zones'][1], '')
        self.assertNotIn('Musk', json.dumps(out))
        self.assertNotIn('Cloaked', json.dumps(out))
        self.assertNotIn('PersProtect', json.dumps(out))
        self.assertNotIn('19.99', json.dumps(out))

    def test_wrong_list_length_is_blanked(self):
        fields = {'eye_path': ['a', 'b', 'c'], 'mood': 'calm'}
        out = A.validate_adaptation({'eye_path': ['x'], 'mood': 'calm'}, fields)
        self.assertEqual(out['eye_path'], ['', '', ''])

    def test_hero_is_at_most_twelve_words(self):
        fields = {'mood': 'x'}
        out = A.validate_adaptation({'hero': ' '.join(['word'] * 20), 'mood': 'ok'}, fields)
        self.assertEqual(len(out['hero'].split()), 12)

    def test_all_empty_raises(self):
        with self.assertRaises(CardError):
            A.validate_adaptation({'looks_like': '', 'mood': 5}, {'looks_like': 'x', 'mood': 'y'})


class AdaptTests(Base):
    def test_whiteboard_adaptation_reaches_the_prompt(self):
        record = image_record()
        entry = A.adapt(record, angle='spam_calls', state=self.state, http=http_json(ADAPTED))
        self.assertEqual(entry['model'], 'deepseek/fake-model')
        self.assertAlmostEqual(entry['cost'], 0.001)
        self.assertTrue(entry['created_at'])
        self.assertTrue(self.stored(record['id']))
        result = R.compile_record(record, {'headline': 'A clean approved line'}, adapted=True, angle='spam_calls')
        prompt = result['prompt']
        for word in ('bloating', 'jar', 'tub', 'gummies'):
            self.assertNotIn(word, prompt.lower())
        self.assertIn('crossed-out phone', prompt.lower())
        self.assertIn('stack of mail', prompt.lower())
        self.assertIn('blurred people-search', prompt.lower())
        self.assertIn('an ordinary smartphone and a stack of mail', prompt)
        self.assertEqual(visible_strings(prompt), result['visible_text'])
        self.assertTrue(result['adapted'])

    def test_hostile_answer_never_reaches_the_prompt(self):
        record = image_record()
        A.adapt(record, angle='spam_calls', state=self.state, http=http_json(HOSTILE))
        result = R.compile_record(record, {'headline': 'A clean approved line'}, adapted=True, angle='spam_calls')
        prompt = result['prompt']
        for token in ('Cloaked', 'PersProtect', 'Elon', 'Musk', '19.99', 'Text:', 'BUY', 'jar', 'gummies'):
            self.assertNotIn(token, prompt)
        self.assertEqual(visible_strings(prompt), result['visible_text'])

    def test_empty_values_blank_the_reference_text(self):
        record = image_record()
        empty = dict.fromkeys(A.fields_of(record), '')
        empty['eye_path'] = ['', '']
        empty['zones'] = ['', '']
        empty['props'] = ['', '']
        empty['graphics'] = ['', '']
        empty['hero'] = 'an ordinary smartphone'
        A.adapt(record, angle='spam_calls', state=self.state, http=http_json(empty))
        result = R.compile_record(record, {'headline': 'A clean approved line'}, adapted=True, angle='spam_calls')
        prompt = result['prompt'].lower()
        for word in ('jar', 'tub', 'gummies', 'bloating', 'hand-drawn', 'chalk'):
            self.assertNotIn(word, prompt)
        self.assertIn('an ordinary smartphone', result['prompt'])

    def test_repeat_spends_nothing_and_force_calls_again(self):
        calls = []
        record = image_record()
        first = A.adapt(record, angle='spam_calls', state=self.state, http=http_json(ADAPTED, calls=calls))
        self.assertEqual(len(calls), 1)
        again = A.adapt(record, angle='spam_calls', state=self.state, http=http_json(ADAPTED, calls=calls))
        self.assertEqual(len(calls), 1)
        self.assertEqual(first['fields'], again['fields'])
        A.adapt(record, angle='spam_calls', state=self.state, http=http_json(ADAPTED, calls=calls), force=True)
        self.assertEqual(len(calls), 2)
        ledger = (self.state / 'reference' / 'spend.jsonl').read_text(encoding='utf-8')
        self.assertIn('"kind": "adapt"', ledger)

    def test_prompt_carries_the_direction(self):
        calls = []
        record = image_record()
        A.adapt(record, angle='data_brokers', state=self.state, http=http_json(ADAPTED, calls=calls))
        text = calls[0]['messages'][0]['content'][0]['text']
        self.assertIn('data broker and people-search sites selling personal details', text)
        self.assertNotIn('DIRECTION', text)
        self.assertIn('"looks_like"', text)

    def test_adapted_true_without_a_stored_adaptation_raises(self):
        record = image_record()
        with self.assertRaisesRegex(CardError, 'run reference adapt first'):
            R.compile_record(record, {'headline': 'A clean approved line'}, adapted=True, angle='spam_calls')


class PlanTests(Base):
    def test_plan_items_records_the_flag_and_passes_check(self):
        image = png(self.root / 'source.png')
        record = R.analyze_image(image, state=self.state, http=http_json(WHITEBOARD),
                                 ocr=lambda path: ['NO BLOATING'])
        A.adapt(record, angle='spam_calls', state=self.state, http=http_json(ADAPTED))
        copies = RM.copies_from_args(hooks=['H001'])
        self.assertEqual(copies[0]['angle'], 'spam_calls')
        items = RM.plan_items(record, copies, adapted=True)
        self.assertTrue(items[0]['reference_card']['adapted'])
        self.assertNotIn('bloating', items[0]['prompt'].lower())
        batch = RM.plan(record, copies, out=self.out, state=self.state, adapted=True)
        bdir = self.out / batch['batch_id']
        RM.review(bdir, self.state, 'max', EVIDENCE)
        self.assertEqual(RM.check(bdir), {'items': 1, 'bad': {}})


class VideoTests(Base):
    SHOTS = [{'n': 1, 'start': 0.0, 'end': 6.0, 'forced': False}]
    RAW_SHOTS = [{'n': 1, 'purpose': 'hook', 'shot_size': 'close', 'camera_move': 'handheld',
                  'subject': 'two shampoo bottles', 'action': 'they sit on a table', 'setting': 'a studio'}]

    def record(self):
        card = RV.validate_video_card({'what_it_is': {'format': 'voiceover_broll', 'looks_like': 'a clean studio ad'},
                                       'product': {'present': True, 'what': 'shampoo bottles', 'physical': True},
                                       'shots': self.RAW_SHOTS}, self.SHOTS)[0]
        return {'schema': 'persprotect.reference-card/v1', 'id': 'b' * 16, 'media': 'video',
                'measured': {'duration': 6.0, 'width': 1080, 'height': 1920, 'ratio': '9:16',
                             'shots': self.SHOTS, 'first_frame_palette': [{'hex': '#ff0000', 'share': 0.5}]},
                'frames': [{'n': 1, 't': 3.0, 'path': 'x.jpg', 'ocr': []}],
                'speech': {'status': 'given', 'text': ''}, 'speech_by_shot': [''], 'card': card}

    def test_video_fields_and_apply(self):
        record = self.record()
        fields = A.fields_of(record)
        self.assertEqual(fields['shots'][0]['action'], 'they sit on a table')
        self.assertEqual(fields['shots'][0]['on_screen'], '')
        applied = A.apply(record['card'], {
            'looks_like': 'a kitchen table with a laptop showing blurred blocks',
            'shots': [{'n': 1, 'subject': 'an ordinary smartphone', 'action': 'the phone rings on the table',
                       'setting': 'a kitchen table', 'on_screen': 'blurred blocks'}],
            'texture': 'soft paper texture', 'mood': ''})
        self.assertEqual(applied['shots'][0]['action'], 'the phone rings on the table')
        self.assertEqual(applied['shots'][0]['subject'], 'an ordinary smartphone')
        self.assertEqual(applied['look']['texture'], 'soft paper texture')
        self.assertEqual(record['card']['shots'][0]['action'], 'they sit on a table')

    def test_compile_video_has_no_original_action_words(self):
        record = self.record()
        applied = A.apply(record['card'], {
            'looks_like': 'a kitchen table with a laptop showing blurred blocks',
            'shots': [{'n': 1, 'subject': 'an ordinary smartphone', 'action': 'the phone rings on the table',
                       'setting': 'a kitchen table', 'on_screen': ''}],
            'texture': '', 'mood': ''})
        presets = {'rules': ['Keep every line sharp and readable on a phone. No other words anywhere.'],
                   'extra_brands': ['Acme', 'Cloaked', 'PersProtect'], 'min_subject_age': 45,
                   'subject_age': '50-65'}
        result = RP.compile_video(dict(record, card=applied), {'lines': []}, presets=presets, brands=[],
                                  hero='an ordinary smartphone')
        clip = result['clips'][0]
        blob = clip['frame_prompt'] + '\n' + clip['motion_prompt']
        self.assertNotIn('sit on a table', blob)
        self.assertIn('rings on the table', blob)
        self.assertEqual(visible_strings(clip['frame_prompt']), [])


class ParserTests(Base):
    def test_cli_adapt_prints_the_stored_fields(self):
        import argparse
        import contextlib
        import io
        image = png(self.root / 'source.png')
        record = R.analyze_image(image, state=self.state, http=http_json(WHITEBOARD),
                                 ocr=lambda path: ['NO BLOATING'])
        A.adapt(record, angle='spam_calls', state=self.state, http=http_json(ADAPTED))
        args = argparse.Namespace(reference_action='adapt', id=record['id'][:6], angle='spam_calls', force=False,
                                  max_cost=None, json=False, state=str(self.state))
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = R.cmd(args)
        self.assertEqual(code, 0)
        self.assertIn('looks_like', output.getvalue())
        self.assertIn('crossed-out phone', output.getvalue())

    def test_parser_accepts_adapt(self):
        from factory import factory
        parser = factory.build_parser()
        args = parser.parse_args(['reference', 'adapt', 'abc123', '--angle', 'spam_calls'])
        self.assertEqual(args.reference_action, 'adapt')
        self.assertEqual(args.id, 'abc123')
        self.assertEqual(args.angle, 'spam_calls')
        self.assertFalse(args.force)

    def test_parser_accepts_prompt_adapt(self):
        from factory import factory
        args = factory.build_parser().parse_args(['reference', 'prompt', 'abc123', '--hook', 'H001', '--adapt'])
        self.assertTrue(args.adapt)
        self.assertEqual(args.hook, 'H001')

    def test_parser_accepts_template_and_plan_adapt(self):
        from factory import factory
        parser = factory.build_parser()
        template = parser.parse_args(['reference', 'template', 'abc123', '--adapt', '--angle', 'leaks'])
        self.assertTrue(template.adapt)
        self.assertEqual(template.angle, 'leaks')
        plan = parser.parse_args(['reference', 'plan', 'abc123', '--hook', 'H001', '--adapt'])
        self.assertTrue(plan.adapt)


if __name__ == '__main__':
    unittest.main()
