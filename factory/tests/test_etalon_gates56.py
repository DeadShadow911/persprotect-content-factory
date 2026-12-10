# -*- coding: utf-8 -*-
"""Ворота копии статики, правленные Claude: линтер, чтение букв, смена промпта, пропуск направления, образ героя."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import etalon  # noqa: E402
from PIL import Image  # noqa: E402


def words(*items):
    return dict(lines=[dict(text=t, words=[]) for t in items])


class Gates(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='etalon56gates_'))
        self.png = self.tmp / 'x.png'
        Image.new('RGB', (40, 40), 'white').save(self.png)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def sample(self, id_='t1'):
        folder = self.tmp / 'etalon' / id_
        folder.mkdir(parents=True)
        (folder / 'measure.json').write_text(json.dumps(dict(size=[1080, 1920])), encoding='utf-8')
        (folder / 'bases.json').write_text('{}', encoding='utf-8')
        (folder / 'etalon.json').write_text('{}', encoding='utf-8')
        return folder

    def test_microphone_is_not_a_phone(self):
        self.assertEqual(etalon.device_prompt_findings('She speaks into a microphone with headphones on.'), [])
        self.assertEqual(len(etalon.device_prompt_findings('A phone in a hand showing a notification')), 3)
        self.assertEqual(etalon.device_prompt_findings('A closed laptop on the table.'), [])

    def test_linter_sees_every_slot(self):
        seen = {}

        def fn(rec):
            seen.update(rec)
            return []
        etalon.check_copy_policy(dict(hook='h', sub='s', cta='c', mid='forever gone', _fx='1', brand='B', base='SP'), 'SP', fn)
        self.assertIn('forever gone', seen['copy']['sub'])
        self.assertNotIn('B', seen['copy']['sub'].split())
        self.assertNotIn('1', seen['copy']['sub'].split())

    def test_ocr_retries_other_scales_only_when_unread(self):
        calls = []

        def ocr(path):
            calls.append(path)
            return words('Why', 'Stop') if '_ocr50' in path else words('Why')
        got = etalon.check_ocr_reads(self.png, dict(hook='Why', big='Stop'), ocr)
        self.assertTrue(got['ok'])
        self.assertEqual(len(calls), 2)
        calls.clear()

        def plain(path):
            calls.append(path)
            return words('Why Stop')
        got = etalon.check_ocr_reads(self.png, dict(hook='Why', big='Stop'), plain)
        self.assertTrue(got['ok'])
        self.assertEqual(len(calls), 1)
        self.assertEqual(sorted(p.name for p in self.tmp.iterdir()), ['x.png'])

    def test_ocr_still_fails_when_never_read(self):
        got = etalon.check_ocr_reads(self.png, dict(hook='Why', big='Stop'), lambda path: words('Why'))
        self.assertFalse(got['ok'])
        self.assertIn('stop', got['detail'])

    def test_new_prompt_resets_the_picture_and_the_number(self):
        folder = self.sample()
        prompt = self.tmp / 'p.txt'
        prompt.write_text('A plain calm wall.', encoding='utf-8')
        etalon.base('t1', ['SP'], prompt, self.tmp)
        bases = json.loads((folder / 'bases.json').read_text(encoding='utf-8'))
        bases['SP']['file'] = 'old.png'
        (folder / 'bases.json').write_text(json.dumps(bases), encoding='utf-8')
        etalon.base('t1', ['SP'], prompt, self.tmp)
        self.assertEqual(json.loads((folder / 'bases.json').read_text(encoding='utf-8'))['SP']['file'], 'old.png')
        prompt.write_text('A different calm wall.', encoding='utf-8')
        etalon.base('t1', ['SP'], prompt, self.tmp)
        self.assertIsNone(json.loads((folder / 'bases.json').read_text(encoding='utf-8'))['SP']['file'])
        self.assertNotEqual(etalon._frame_id('t1:SP:a', 0, '9:16'), etalon._frame_id('t1:SP:b', 0, '9:16'))

    def test_skipped_direction_is_refused_with_its_reason(self):
        folder = self.sample()
        (folder / 'template.html').write_text('<html><body></body></html>', encoding='utf-8')
        (folder / 'copy.json').write_text(json.dumps(dict(_skip=dict(FS='нет смысла'))), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'нет смысла'):
            etalon.render('t1', 'FS', state=self.tmp)

    def test_person_as_reference_needs_a_human_decision(self):
        folder = self.sample()
        (folder / 'bases.json').write_text(json.dumps(dict(A=dict(prompt='a', file=str(self.png)), B=dict(prompt='b'))), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'решение человека'):
            etalon.base_link_ref('t1', 'B', 'A', self.tmp, role='identity')
        with self.assertRaisesRegex(ValueError, 'роль'):
            etalon.base_link_ref('t1', 'B', 'A', self.tmp, role='hero')

    def test_series_needs_the_reference_first(self):
        folder = self.sample()
        (folder / 'bases.json').write_text(json.dumps(dict(A=dict(prompt='a'), B=dict(prompt='b'))), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'сначала нарисуй'):
            etalon.base_link_ref('t1', 'B', 'A', self.tmp)
        bases = dict(A=dict(prompt='a', file=str(self.png)), B=dict(prompt='b', ref='A'))
        (folder / 'bases.json').write_text(json.dumps(bases), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'base-ref'):
            etalon.base_batch('t1', 'BS-20261104-99', 'max', 'слова', self.tmp)


if __name__ == '__main__':
    unittest.main()
