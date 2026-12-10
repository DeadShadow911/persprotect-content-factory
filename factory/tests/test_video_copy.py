# -*- coding: utf-8 -*-
"""Тесты к video_copy.py (BRIEF-56D2): сцены карточки, ритм, проверки плана,
бриф для podcast.build_plan и нумерация вставок. Без сети, ffmpeg и картинок:
кадры и вставки — пустые временные файлы в tempfile."""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import video_copy as V
import podcast


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

SAMPLE_SOURCE = 'competitor:Acme:a_1'
SAMPLE_SPEECH = 'the recording was made on a phone stand near the sofa'

# реплики чистого плана: (role, text); суммарно ~29.4с по podcast.turn_seconds
LINES = [
    ('hook', 'Nobody tells you the first hour at home decides the whole day'),
    ('body', 'It starts with one small thing you can do right now'),
    ('body', 'Open the window, put the phone face down, and sit still'),
    ('body', 'The room gets quieter and the rush inside your head slows'),
    ('body', 'Then pick one task that takes five minutes and finish it'),
    ('cta', 'Save this and try it tomorrow morning before the coffee'),
]

LOOK_A = 'a tired woman in a grey hoodie with short dark hair and no makeup'


def _shot(n, start, end, purpose, action, on_screen='person A at home'):
    return {'n': n, 'start': start, 'end': end, 'purpose': purpose,
            'action': action, 'on_screen': on_screen}


def _card(shots=None):
    """Подставная карточка образца — обычный dict."""
    return {
        'source': SAMPLE_SOURCE,
        'measured': {'duration': 30.0},
        'frames': [],
        'speech': {'text': SAMPLE_SPEECH},
        'card': {'shots': shots if shots is not None else CARD_SHOTS},
    }


def _shots_card(shots):
    return _card(shots)


CARD_SHOTS = [
    _shot(1, 0.0, 4.0, 'hook', 'speaks to camera'),
    _shot(2, 4.0, 8.0, 'body', 'static screen with a receipt', 'screen recording'),
    _shot(3, 8.0, 12.0, 'body', 'talking while walking through the flat'),
    _shot(4, 12.0, 16.0, 'body', 'b-roll of a kettle on the stove', 'kettle'),
    _shot(5, 16.0, 20.0, 'body', 'speaks to camera from the sofa'),
    _shot(6, 20.0, 24.0, 'body', 'static screen of a notes app', 'screen recording'),
    _shot(7, 24.0, 27.0, 'body', 'says the last line and smiles'),
    _shot(8, 27.0, 30.0, 'cta', 'speaks to camera and points at the phone'),
]


# ---------------------------------------------------------------------------
# shots_of
# ---------------------------------------------------------------------------

class TestShotsOf(unittest.TestCase):

    def test_talk_and_insert_kinds_with_seconds(self):
        rows = [
            _shot(1, 0.0, 2.5, 'hook', 'speaks to camera'),
            _shot(2, 2.5, 5.0, 'body', 'talking while cooking'),
            _shot(3, 5.0, 7.5, 'body', 'says the price to the lens'),
            _shot(4, 7.5, 10.0, 'body', 'static screen with a receipt'),
        ]
        shots = V.shots_of(_shots_card(rows))
        self.assertEqual([s['kind'] for s in shots], ['talk', 'talk', 'talk', 'insert'])
        self.assertEqual([s['seconds'] for s in shots], [2.5, 2.5, 2.5, 2.5])
        self.assertEqual([s['n'] for s in shots], [1, 2, 3, 4])
        self.assertEqual(shots[3]['on_screen'], 'person A at home')
        self.assertEqual(shots[0]['purpose'], 'hook')
        self.assertEqual(shots[1]['action'], 'talking while cooking')

    def test_card_fields_are_copied(self):
        rows = [_shot(7, 3.0, 6.5, 'body', 'talking', 'person A in the kitchen')]
        shots = V.shots_of(_shots_card(rows))
        self.assertEqual(shots[0]['start'], 3.0)
        self.assertEqual(shots[0]['end'], 6.5)
        self.assertEqual(shots[0]['seconds'], 3.5)
        self.assertEqual(shots[0]['on_screen'], 'person A in the kitchen')

    def test_shot_without_end_has_zero_seconds(self):
        rows = [_shot(1, 3.0, None, 'body', 'speaks to camera')]
        shots = V.shots_of(_shots_card(rows))
        self.assertEqual(shots[0]['end'], 3.0)
        self.assertEqual(shots[0]['seconds'], 0.0)

    def test_empty_or_broken_card_gives_empty_list(self):
        self.assertEqual(V.shots_of({}), [])
        self.assertEqual(V.shots_of({'card': {}}), [])
        self.assertEqual(V.shots_of(_card([])), [])


# ---------------------------------------------------------------------------
# rhythm
# ---------------------------------------------------------------------------

class TestRhythm(unittest.TestCase):

    def _shots(self, purposes=('hook', 'body', 'hook')):
        rows = [
            _shot(1, 0.0, 2.0, purposes[0], 'speaks to camera'),
            _shot(2, 2.0, 5.0, purposes[1], 'static screen'),
            _shot(3, 5.0, 8.0, purposes[2], 'talking'),
        ]
        return V.shots_of(_shots_card(rows))

    def test_talk_and_insert_share(self):
        r = V.rhythm(self._shots(), 10.0)
        self.assertEqual(r['talk_share'], 0.5)     # 2с + 3с речи из 10с
        self.assertEqual(r['insert_share'], 0.5)
        self.assertEqual(r['duration'], 10.0)
        self.assertEqual(r['shots'], 3)
        self.assertEqual(r['cuts_per_10s'], 2.0)

    def test_first_cut_is_end_of_first_shot(self):
        self.assertEqual(V.rhythm(self._shots(), 10.0)['first_cut'], 2.0)

    def test_hook_seconds_is_last_hook_end(self):
        self.assertEqual(V.rhythm(self._shots(), 10.0)['hook_seconds'], 8.0)

    def test_without_hook_hook_seconds_equals_first_cut(self):
        r = V.rhythm(self._shots(purposes=('body', 'body', 'body')), 10.0)
        self.assertEqual(r['hook_seconds'], r['first_cut'])
        self.assertEqual(r['hook_seconds'], 2.0)

    def test_no_shots_and_no_duration(self):
        r = V.rhythm([], 12.0)
        self.assertEqual(r['first_cut'], 12.0)
        self.assertEqual(r['hook_seconds'], 12.0)
        self.assertEqual(r['talk_share'], 0.0)
        self.assertEqual(r['cuts_per_10s'], 0.0)


# ---------------------------------------------------------------------------
# validate_plan: чистый план и по одной поломке на проверку
# ---------------------------------------------------------------------------

class _Fixture(unittest.TestCase):
    """Временные файлы кадра и вставок, образец и чистый план для проверок."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='vcopy56d2-'))
        self.frame = self.tmp / 'cam_A.jpg'
        self.frame.write_bytes(b'frame')
        self.cover = self.tmp / 'cover_1.jpg'
        self.cover.write_bytes(b'cover')
        self.cover2 = self.tmp / 'cover_2.jpg'
        self.cover2.write_bytes(b'cover')
        self.card = _card()
        self.source = {
            'duration': 30.0,
            'shots': V.shots_of(self.card),
            'speech_text': SAMPLE_SPEECH,
            'source': SAMPLE_SOURCE,
        }
        self.cover_line = 3                       # вставка на 4-й реплике (индекс 3)
        self.covers = [{'image': str(self.cover), 'from': 0.2, 'to': 0.6}]

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    # -- сборка ----------------------------------------------------------
    def _lines(self):
        lines = []
        for i, (role, text) in enumerate(LINES):
            line = {'speaker': 'A', 'role': role, 'text': text, 'emotion': 'calm'}
            if i == self.cover_line and self.covers:
                line['covers'] = [dict(c) for c in self.covers]
            lines.append(line)
        return lines

    def _plan(self, lines=None, frames=None):
        plan = {
            'format': 'selfie',
            'setting': 'living_room',
            'model': 'kling3_0',
            'ratio': '9:16',
            'direction': 'SP',
            'people': {'A': {'look': LOOK_A}},
            'hook': LINES[0][1],
            'cta': LINES[-1][1],
            'frames': {'cam_A': str(self.frame)} if frames is None else frames,
            'lines': self._lines() if lines is None else lines,
        }
        return plan

    def _checks(self, plan, source=None):
        return {c['name']: c for c in V.validate_plan(plan, source or self.source)}


class TestValidatePlan(_Fixture):
    """Чистый план проходит все проверки, каждая поломка ловится своей проверкой."""

    # -- чистый план -----------------------------------------------------
    def test_clean_plan_all_ok(self):
        checks = self._checks(self._plan())
        self.assertEqual(
            sorted(checks),
            ['covers_exist', 'covers_in_range', 'frames_exist', 'hook_first',
             'length_close', 'no_brand', 'no_copied_words', 'rhythm_close'],
        )
        failed = {name: c['detail'] for name, c in checks.items() if not c['ok']}
        self.assertEqual(failed, {})

    def test_plan_length_matches_sample(self):
        ours = V._plan_length(self._plan())
        self.assertGreaterEqual(ours, 25.0)
        self.assertLessEqual(ours, 32.0)

    # -- frames_exist ----------------------------------------------------
    def test_frames_exist_missing_file(self):
        gone = self.tmp / 'nothing.jpg'
        plan = self._plan(frames={'cam_A': str(gone)})
        self.assertFalse(self._checks(plan)['frames_exist']['ok'])

    # -- covers_exist ----------------------------------------------------
    def test_covers_exist_missing_file(self):
        self.covers = [{'image': str(self.tmp / 'no_such_cover.jpg'),
                        'from': 0.2, 'to': 0.6}]
        self.assertFalse(self._checks(self._plan())['covers_exist']['ok'])

    # -- covers_in_range -------------------------------------------------
    def test_covers_in_range_from_not_before_to(self):
        self.covers = [{'image': str(self.cover), 'from': 0.6, 'to': 0.4}]
        checks = self._checks(self._plan())
        self.assertFalse(checks['covers_in_range']['ok'])
        self.assertIn('0\u2264from<to\u22641', checks['covers_in_range']['detail'])

    def test_covers_in_range_overlapping_inserts(self):
        self.covers = [
            {'image': str(self.cover), 'from': 0.1, 'to': 0.6},
            {'image': str(self.cover2), 'from': 0.5, 'to': 0.9},
        ]
        checks = self._checks(self._plan())
        self.assertFalse(checks['covers_in_range']['ok'])
        self.assertIn('пересекаются', checks['covers_in_range']['detail'])

    # -- length_close ----------------------------------------------------
    def test_length_close_too_few_lines(self):
        lines = [
            {'speaker': 'A', 'role': 'hook', 'text': LINES[0][1]},
            {'speaker': 'A', 'role': 'cta', 'text': LINES[-1][1]},
        ]
        checks = self._checks(self._plan(lines=lines))
        self.assertFalse(checks['length_close']['ok'])

    # -- rhythm_close ----------------------------------------------------
    def test_rhythm_close_sample_has_thirty_scenes(self):
        shots = [{'n': i + 1, 'start': float(i), 'end': float(i + 1), 'seconds': 1.0,
                  'purpose': 'body', 'action': 'talking', 'on_screen': '',
                  'kind': 'talk'} for i in range(30)]
        source = dict(self.source, duration=30.0, shots=shots)
        checks = self._checks(self._plan(), source)
        self.assertFalse(checks['rhythm_close']['ok'])
        self.assertIn('30 сцен', checks['rhythm_close']['detail'])

    # -- hook_first ------------------------------------------------------
    def test_hook_first_first_line_is_not_hook(self):
        lines = self._lines()
        lines[0]['role'] = 'body'
        self.assertFalse(self._checks(self._plan(lines=lines))['hook_first']['ok'])

    # -- no_copied_words -------------------------------------------------
    def test_no_copied_words_four_words_in_a_row(self):
        source = dict(self.source, speech_text='morning light on the kitchen table')
        lines = self._lines()
        lines[1]['text'] = 'I wait for morning light on the kitchen table'
        checks = self._checks(self._plan(lines=lines), source)
        self.assertFalse(checks['no_copied_words']['ok'])
        self.assertIn('morning light on the', checks['no_copied_words']['detail'])

    def test_no_copied_words_three_words_in_a_row_is_fine(self):
        source = dict(self.source, speech_text='morning light on the kitchen table')
        lines = self._lines()
        lines[1]['text'] = 'every morning light on this wall is the same'
        self.assertTrue(self._checks(self._plan(lines=lines), source)['no_copied_words']['ok'])

    # -- no_brand --------------------------------------------------------
    def test_no_brand_in_different_case(self):
        lines = self._lines()
        lines[2]['text'] = 'The ACME version of this is not the same at all'
        checks = self._checks(self._plan(lines=lines))
        self.assertFalse(checks['no_brand']['ok'])
        self.assertIn('Acme', checks['no_brand']['detail'])


# ---------------------------------------------------------------------------
# to_brief
# ---------------------------------------------------------------------------

class TestToBrief(_Fixture):

    def test_brief_fields_and_build_plan(self):
        plan = self._plan()
        brief = V.to_brief(plan)
        self.assertEqual(brief['production'], 'turns')
        self.assertEqual(brief['format'], 'selfie')
        self.assertEqual(brief['setting'], 'living_room')
        self.assertEqual(brief['model'], 'kling3_0')
        self.assertEqual(brief['ratio'], '9:16')
        self.assertEqual(len(brief['turns']), len(LINES))

        # вставки и кадры в бриф не попали — ни на верхнем уровне, ни в репликах
        self.assertNotIn('covers', brief)
        self.assertNotIn('frames', brief)
        self.assertNotIn('lines', brief)
        for turn in brief['turns']:
            self.assertNotIn('covers', turn)
            self.assertNotIn('frames', turn)

        built = podcast.build_plan(brief)
        self.assertEqual(built['route'], 'podcast')
        self.assertEqual(built['format'], 'selfie')
        self.assertEqual(built['production'], 'turns')
        self.assertEqual(len(built['clips']), len(LINES))
        self.assertEqual([c['ok'] for c in built['checks']].count(False), 0)

    def test_second_speaker_b_breaks_selfie(self):
        brief = V.to_brief(self._plan())
        brief['turns'][1]['speaker'] = 'B'
        with self.assertRaises(ValueError):
            podcast.build_plan(brief)


# ---------------------------------------------------------------------------
# covers_of
# ---------------------------------------------------------------------------

class TestCoversOf(_Fixture):

    def test_numbering_starts_at_one_and_skips_empty(self):
        self.covers = None
        plan = self._plan()
        lines = plan['lines']
        lines[0].pop('covers', None)
        lines[1]['covers'] = [{'image': str(self.cover), 'from': 0.1, 'to': 0.3}]
        lines[2].pop('covers', None)
        lines[3]['covers'] = [
            {'image': str(self.cover), 'from': 0.1, 'to': 0.3},
            {'image': str(self.cover2), 'from': 0.5, 'to': 0.8},
        ]

        covers = V.covers_of(plan)
        self.assertEqual(sorted(covers), [2, 4])
        self.assertEqual(len(covers[2]), 1)
        self.assertEqual(len(covers[4]), 2)
        self.assertEqual(covers[4][1]['image'], str(self.cover2))

    def test_plan_without_covers_gives_empty_dict(self):
        self.covers = None
        self.assertEqual(V.covers_of(self._plan()), {})


if __name__ == '__main__':
    unittest.main()
