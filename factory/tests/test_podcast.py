# -*- coding: utf-8 -*-
"""Tests for podcast.py (lesson 12)."""
from __future__ import annotations

import json
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path

# Add parent directory so import podcast works
_hERE = Path(__file__).resolve().parents[1]
if str(_hERE) not in sys.path:
    sys.path.insert(0, str(_hERE))

import podcast


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _fmt(key='podcast'):
    return podcast.catalogue()['formats'][key]


def _model(key='seedance_2_0'):
    return podcast.catalogue()['models'][key]


def _make_turn(text, speaker='A', **kw):
    data = {'speaker': speaker, 'text': text}
    data.update(kw)
    return data


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestSplitClips(unittest.TestCase):

    def test_seedance_8_turns(self):
        """8 turns on seedance_2_0: no clip exceeds 13s speech, max 3 turns per clip."""
        turns_text = [
            "Hello and welcome to our show today",
            "Thanks for having me, I'm excited to be here",
            "We have a lot of interesting topics to cover",
            "Absolutely, I've been looking forward to this discussion",
            "Let's start with the first question",
            "That's a great question, let me think about it",
            "The research shows some fascinating results",
            "In conclusion, this has been a wonderful conversation",
        ]
        turns = []
        for i, txt in enumerate(turns_text):
            spk = 'A' if i % 2 == 0 else 'B'
            turns.append(_make_turn(txt, speaker=spk))

        turns_norm = podcast.normalize_turns(turns, _fmt('podcast'))
        clips = podcast.split_clips(turns_norm, 'seedance_2_0', delivery='natural',
                                    fmt=_fmt('podcast'))

        self.assertTrue(len(clips) >= 1, 'at least 1 clip')
        for clip in clips:
            self.assertLessEqual(
                clip['speech_seconds'],
                _model('seedance_2_0')['speech_max'] + 0.01,
                f'clip {clip["number"]} speech exceeds speech_max'
            )
            self.assertLessEqual(
                len(clip['turns']),
                _model('seedance_2_0')['shots_max'] - 1,
                f'clip {clip["number"]} has too many turns'
            )

    def test_kling_8_turns(self):
        """8 turns on kling3_0: max 2 turns per clip, duration <= 10."""
        turns_text = [
            "Hello and welcome to our show today",
            "Thanks for having me, I'm excited to be here",
            "We have a lot of interesting topics to cover",
            "Absolutely, I've been looking forward to this discussion",
            "Let's start with the first question",
            "That's a great question, let me think about it",
            "The research shows some fascinating results",
            "In conclusion, this has been a wonderful conversation",
        ]
        turns = []
        for i, txt in enumerate(turns_text):
            spk = 'A' if i % 2 == 0 else 'B'
            turns.append(_make_turn(txt, speaker=spk))

        turns_norm = podcast.normalize_turns(turns, _fmt('podcast'))
        clips = podcast.split_clips(turns_norm, 'kling3_0', delivery='natural',
                                    fmt=_fmt('podcast'))

        for clip in clips:
            self.assertLessEqual(
                len(clip['turns']),
                _model('kling3_0')['shots_max'] - 1,
                f'clip {clip["number"]} has too many turns'
            )
            self.assertLessEqual(
                clip['duration'],
                _model('kling3_0')['clip_max'],
                f'clip {clip["number"]} duration {clip["duration"]} exceeds clip_max'
            )

    def test_long_replica_raises(self):
        """A turn longer than speech_max -> ValueError."""
        long_text = "word " * 200
        turns = [
            _make_turn("Hello", speaker='A'),
            _make_turn("Hi there", speaker='B'),
            _make_turn(long_text, speaker='A'),
            _make_turn("Goodbye", speaker='B'),
        ]
        turns_norm = podcast.normalize_turns(turns, _fmt('podcast'))
        with self.assertRaises(ValueError) as ctx:
            podcast.split_clips(turns_norm, 'kling3_0', delivery='natural',
                                fmt=_fmt('podcast'))
        self.assertIn('longer than one clip', str(ctx.exception).lower())

    def test_segments_no_gaps_last_hold(self):
        """Segments have no gaps, last is hold, end equals duration."""
        turns = [
            _make_turn("Hello", speaker='A'),
            _make_turn("Hi there", speaker='B'),
            _make_turn("How are you", speaker='A'),
            _make_turn("I'm fine thanks", speaker='B'),
        ]
        turns_norm = podcast.normalize_turns(turns, _fmt('podcast'))
        clips = podcast.split_clips(turns_norm, 'kling3_0', delivery='natural',
                                    fmt=_fmt('podcast'))

        for clip in clips:
            segs = clip['segments']
            self.assertGreater(len(segs), 0)
            # No gaps: segments cover 0..duration without holes
            self.assertAlmostEqual(segs[0]['start'], 0.0, delta=0.01)
            for i in range(len(segs) - 1):
                self.assertAlmostEqual(segs[i]['end'], segs[i+1]['start'], delta=0.1)
            self.assertAlmostEqual(segs[-1]['end'], float(clip['duration']), delta=0.01)
            # Last is hold
            self.assertEqual(segs[-1]['kind'], 'hold')

    def test_prompt_length_and_quotes(self):
        """Prompt within 2000 chars, lines in curly quotes, no forbidden words."""
        turns = [
            _make_turn("Hello everyone welcome to the podcast", speaker='A'),
            _make_turn("Thank you I am glad to be here", speaker='B'),
            _make_turn("Today we discuss important topics", speaker='A'),
        ]
        turns_norm = podcast.normalize_turns(turns, _fmt('podcast'))
        clips = podcast.split_clips(turns_norm, 'kling3_0', delivery='natural',
                                    fmt=_fmt('podcast'))
        plan = _make_plan(turns_norm, clips, 'kling3_0', _fmt('podcast'))

        for clip in clips:
            prompt = podcast.clip_prompt(plan, clip)
            self.assertLessEqual(
                len(prompt), 2000,
                f'prompt length {len(prompt)} exceeds 2000'
            )
            # Lines are in curly quotes in prompt
            for t in clip['turns']:
                self.assertIn(
                    f'\u201c{t["text"]}\u201d',
                    prompt,
                    f'line text not found in prompt with curly quotes'
                )
            # No straight double quotes
            self.assertNotIn('"', prompt.replace('\u201c', '').replace('\u201d', ''))
            # No forbidden words
            for word in ['caption', 'headline']:
                self.assertNotIn(word, prompt.lower())

    def test_prompt_compression(self):
        """Long look + 3 turns fits within limit or raises, but line never truncated."""
        long_look = "A tall person with " + "very " * 50 + "long hair and blue eyes"
        brief = {
            'format': 'podcast', 'model': 'kling3_0', 'ratio': '9:16',
            'production': 'series',
            'people': {
                'A': {'look': long_look},
                'B': {'look': 'A short person with brown hair and green eyes wearing a casual shirt'},
            },
            'turns': [
                {'speaker': 'A', 'text': 'Hello and welcome to our podcast'},
                {'speaker': 'B', 'text': 'Thank you for having me here'},
                {'speaker': 'A', 'text': 'Let me tell you about our topic'},
            ],
        }
        try:
            plan = podcast.build_plan(brief)
            for clip in plan['clips']:
                self.assertLessEqual(len(clip['prompt']), 2000,
                                     f'prompt length {len(clip["prompt"])} exceeds 2000')
        except ValueError as e:
            # It's acceptable if compression fails (line not cut)
            self.assertNotIn('cut a line', str(e).lower())

    def test_look_with_doctor_raises(self):
        """look containing 'doctor' -> ValueError."""
        brief = {
            'format': 'podcast', 'model': 'kling3_0', 'ratio': '9:16',
            'people': {
                'A': {'look': 'A woman doctor with long brown hair and glasses'},
            },
            'turns': [
                {'speaker': 'A', 'text': 'Hello'},
            ],
        }
        with self.assertRaises(ValueError) as ctx:
            podcast.build_plan(brief)
        self.assertIn('profession or title', str(ctx.exception).lower())

    def test_honesty_findings(self):
        """I tried it and saved -> finding; free outside cta -> finding; in cta -> ok."""
        text1 = "I tried this product and saved money"
        findings = podcast.honesty_findings(text1)
        self.assertTrue(len(findings) > 0, 'should find first person experience')

        # free outside cta
        turns = [
            {'speaker': 'A', 'text': 'Get our free guide', 'role': 'body', 'n': 1},
        ]
        findings = podcast.dialogue_findings(turns)
        self.assertTrue(len(findings) > 0, 'free outside cta should be found')

        # free in cta -> ok
        turns2 = [
            {'speaker': 'A', 'text': 'Get our free guide', 'role': 'cta', 'n': 1},
        ]
        findings2 = podcast.dialogue_findings(turns2)
        self.assertEqual(len(findings2), 0, 'free in cta should be allowed')

    def test_approval_validation(self):
        """Approval with wrong sha -> ValueError; missing line -> ValueError; no approval -> awaiting_script_approval."""
        copy = {'story': ['Hello', 'World']}
        good_sha = podcast.digest(copy)
        good_approval = {
            'reviewer': 'max',
            'evidence': 'screenshot',
            'copy': copy,
            'sha256': good_sha,
        }
        result = podcast.approved_lines(good_approval)
        self.assertEqual(result['sha256'], good_sha)

        # Wrong sha
        bad_approval = dict(good_approval, sha256='badsha')
        with self.assertRaises(ValueError) as ctx:
            podcast.approved_lines(bad_approval)
        self.assertIn('sha256', str(ctx.exception).lower())

        # Line not in approval
        brief = {
            'format': 'podcast', 'model': 'kling3_0', 'ratio': '9:16',
            'people': {
                'A': {'look': 'A tall person with long hair and blue eyes'},
                'B': {'look': 'A short person with brown hair and green eyes'},
            },
            'turns': [
                {'speaker': 'A', 'text': 'Hello'},
                {'speaker': 'B', 'text': 'Hi'},
            ],
            'copy_approval': good_approval,
        }
        with self.assertRaises(ValueError) as ctx:
            podcast.build_plan(brief)
        self.assertIn('not in the approved script', str(ctx.exception).lower())

        # No approval -> awaiting_script_approval
        brief_no_approval = {
            'format': 'podcast', 'model': 'kling3_0', 'ratio': '9:16',
            'people': {
                'A': {'look': 'A tall person with long hair and blue eyes'},
                'B': {'look': 'A short person with brown hair and green eyes'},
            },
            'turns': [
                {'speaker': 'A', 'text': 'Hello', 'role': 'hook'},
                {'speaker': 'B', 'text': 'Hi there', 'role': 'body'},
                {'speaker': 'A', 'text': 'Nice to meet you', 'role': 'body'},
            ],
        }
        plan = podcast.build_plan(brief_no_approval)
        self.assertEqual(plan['status'], 'awaiting_script_approval')

    def test_stage_no_speaker_b(self):
        """Stage format: speaker B -> ValueError."""
        brief = {
            'format': 'stage', 'model': 'kling3_0', 'ratio': '9:16',
            'people': {
                'A': {'look': 'A tall person with long hair and blue eyes standing on stage'},
            },
            'turns': [
                {'speaker': 'A', 'text': 'Hello everyone welcome to my talk'},
                {'speaker': 'B', 'text': 'I should not be here'},
            ],
        }
        with self.assertRaises(ValueError) as ctx:
            podcast.build_plan(brief)
        self.assertIn('not allowed', str(ctx.exception).lower())

    def test_stage_prompt_no_listens(self):
        """Stage prompt does not contain 'listens'."""
        brief = {
            'format': 'stage', 'model': 'kling3_0', 'ratio': '9:16',
            'production': 'series',
            'people': {
                'A': {'look': 'A tall person with long hair and blue eyes standing on stage'},
            },
            'turns': [
                {'speaker': 'A', 'text': 'Hello everyone welcome to my talk'},
                {'speaker': 'A', 'text': 'Today I want to discuss something important'},
            ],
        }
        plan = podcast.build_plan(brief)
        for clip in plan['clips']:
            prompt = clip['prompt']
            self.assertNotIn('listens', prompt.lower())

    def test_intone_limits(self):
        """Intone: 7 turns -> ValueError (files_max=6)."""
        many_turns = []
        for i in range(7):
            spk = 'A' if i % 2 == 0 else 'B'
            many_turns.append({'speaker': spk, 'text': f'Line number {i+1}'})

        with self.assertRaises(ValueError) as ctx:
            turns_norm = podcast.normalize_turns(many_turns, _fmt('podcast'))
            podcast.split_clips(turns_norm, 'intone', delivery='natural',
                                fmt=_fmt('podcast'))
        self.assertIn('files_max', str(ctx.exception).lower())

    def test_intone_total_over_30(self):
        """Intone: total > 30s -> ValueError."""
        long_turns = [
            {'speaker': 'A', 'text': 'Hello ' * 50},
            {'speaker': 'B', 'text': 'Hi there ' * 50},
            {'speaker': 'A', 'text': 'How are you ' * 50},
        ]
        with self.assertRaises(ValueError) as ctx:
            turns_norm = podcast.normalize_turns(long_turns, _fmt('podcast'))
            podcast.split_clips(turns_norm, 'intone', delivery='natural',
                                fmt=_fmt('podcast'))
        self.assertIn('outside', str(ctx.exception).lower())

    def test_unknown_brief_field(self):
        """Unknown field in brief -> ValueError."""
        brief = {
            'format': 'podcast', 'model': 'kling3_0', 'ratio': '9:16',
            'people': {
                'A': {'look': 'A tall person with long hair and blue eyes'},
            },
            'turns': [{'speaker': 'A', 'text': 'Hello'}],
            'unknown_field': 'something',
        }
        with self.assertRaises(ValueError) as ctx:
            podcast.build_plan(brief)
        self.assertIn('unknown brief field', str(ctx.exception).lower())

    def test_sha256_stability(self):
        """SHA256 is stable across repeated builds and changes with turn change."""
        brief = {
            'format': 'podcast', 'model': 'kling3_0', 'ratio': '9:16',
            'people': {
                'A': {'look': 'A tall person with long hair and blue eyes wearing a blue shirt'},
                'B': {'look': 'A short person with brown hair and green eyes wearing a red dress'},
            },
            'turns': [
                {'speaker': 'A', 'text': 'Hello everyone'},
                {'speaker': 'B', 'text': 'Nice to be here'},
            ],
        }
        plan1 = podcast.build_plan(brief)
        plan2 = podcast.build_plan(brief)
        self.assertEqual(plan1['sha256'], plan2['sha256'],
                         'SHA256 should be stable across repeated builds')

        # Change a turn
        brief2 = dict(brief)
        brief2['turns'] = [
            {'speaker': 'A', 'text': 'Hello everyone'},
            {'speaker': 'B', 'text': 'Great to be here'},  # different
        ]
        plan3 = podcast.build_plan(brief2)
        self.assertNotEqual(plan1['sha256'], plan3['sha256'],
                            'SHA256 should change when turns change')


# ---------------------------------------------------------------------------
# BRIEF-56A2: new tests
# ---------------------------------------------------------------------------

class TestBrief56A2(unittest.TestCase):
    """Tests for brief-56A2 changes."""

    def test_series_kling_prompt_format(self):
        """Series, kling: prompt has [Person A: and Person B listens; no . A, ."""
        brief = {
            'format': 'podcast', 'model': 'kling3_0', 'ratio': '9:16',
            'production': 'series',
            'people': {
                'A': {'look': 'A tall person with long hair and blue eyes wearing a blue shirt'},
                'B': {'look': 'A short person with brown hair and green eyes wearing a red dress'},
            },
            'turns': [
                {'speaker': 'A', 'text': 'Hello everyone'},
                {'speaker': 'B', 'text': 'Nice to be here'},
            ],
        }
        plan = podcast.build_plan(brief)
        prompt = plan['clips'][0]['prompt']
        self.assertIn('[Person A: ', prompt)
        self.assertIn('Person B listens', prompt)
        # Must not have ". A, " (the old format)
        self.assertNotIn('. A, ', prompt)

    def test_series_seedance_prompt_format(self):
        """Series, seedance: Person A, and says exactly: "."""
        brief = {
            'format': 'podcast', 'model': 'seedance_2_0', 'ratio': '9:16',
            'production': 'series',
            'people': {
                'A': {'look': 'A tall person with long hair and blue eyes wearing a blue shirt'},
                'B': {'look': 'A short person with brown hair and green eyes wearing a red dress'},
            },
            'turns': [
                {'speaker': 'A', 'text': 'Hello everyone'},
                {'speaker': 'B', 'text': 'Nice to be here'},
            ],
        }
        plan = podcast.build_plan(brief)
        prompt = plan['clips'][0]['prompt']
        self.assertIn('Person A, ', prompt)
        self.assertIn('says exactly: \u201c', prompt)

    def test_turns_kling_split(self):
        """Turns, kling: 6 turns = 6 clips; durations by table; 25 words -> ValueError."""
        # Build exact word counts for predictable durations
        w7 = ' '.join(['word'] * 7)      # 7 words -> 3s
        w14 = ' '.join(['word'] * 14)    # 14 words -> 6s
        w24 = ' '.join(['word'] * 24)    # 24 words -> 10s
        w25 = ' '.join(['word'] * 25)    # 25 words -> error
        brief = {
            'format': 'podcast', 'model': 'kling3_0', 'ratio': '9:16',
            'production': 'turns',
            'people': {
                'A': {'look': 'A tall person with long hair and blue eyes wearing a blue shirt'},
                'B': {'look': 'A short person with brown hair and green eyes wearing a red dress'},
            },
            'turns': [
                {'speaker': 'A', 'text': w7},
                {'speaker': 'B', 'text': w14},
                {'speaker': 'A', 'text': w24},
                {'speaker': 'B', 'text': 'hello world'},
                {'speaker': 'A', 'text': 'hello world foo'},
                {'speaker': 'B', 'text': 'last turn here'},
            ],
        }
        plan = podcast.build_plan(brief)
        self.assertEqual(len(plan['clips']), 6)
        # Check durations
        durations = [c['duration'] for c in plan['clips']]
        self.assertEqual(durations[0], 3, f'7 words should give 3s, got {durations[0]}')
        self.assertEqual(durations[1], 6, f'14 words should give 6s, got {durations[1]}')
        self.assertEqual(durations[2], 10, f'24 words should give 10s, got {durations[2]}')

        # 25 words -> ValueError
        bad_turns = [
            {'speaker': 'A', 'text': w25},
            {'speaker': 'B', 'text': 'short reply here'},
        ]
        bad_brief = dict(brief, turns=bad_turns)
        with self.assertRaises(ValueError) as ctx:
            podcast.build_plan(bad_brief)
        self.assertIn('longer than one clip', str(ctx.exception).lower())

    def test_turns_seedance_duration(self):
        """Turns, seedance: duration >= 4; says exactly: "."""
        brief = {
            'format': 'podcast', 'model': 'seedance_2_0', 'ratio': '9:16',
            'production': 'turns',
            'people': {
                'A': {'look': 'A tall person with long hair and blue eyes wearing a blue shirt'},
                'B': {'look': 'A short person with brown hair and green eyes wearing a red dress'},
            },
            'turns': [
                {'speaker': 'A', 'text': 'Hello'},
                {'speaker': 'B', 'text': 'Welcome to the show today'},
            ],
        }
        plan = podcast.build_plan(brief)
        for clip in plan['clips']:
            self.assertGreaterEqual(clip['duration'], 4,
                                    f'seedance duration must be >= 4, got {clip["duration"]}')
            self.assertIn('says exactly: \u201c', clip['prompt'])

    def test_turns_clip_structure(self):
        """Turns: A clip first_frame=cam_A, B clip cam_B; one segment; cam CAM2/CAM3."""
        brief = {
            'format': 'podcast', 'model': 'kling3_0', 'ratio': '9:16',
            'production': 'turns',
            'people': {
                'A': {'look': 'A tall person with long hair and blue eyes wearing a blue shirt'},
                'B': {'look': 'A short person with brown hair and green eyes wearing a red dress'},
            },
            'turns': [
                {'speaker': 'A', 'text': 'Hello everyone'},
                {'speaker': 'B', 'text': 'Nice to be here'},
            ],
        }
        plan = podcast.build_plan(brief)
        self.assertEqual(len(plan['clips']), 2)
        # Clip 1: A
        c1 = plan['clips'][0]
        self.assertEqual(c1['first_frame'], 'cam_A')
        self.assertEqual(len(c1['segments']), 1)
        self.assertEqual(c1['segments'][0]['cam'], 'CAM2')
        self.assertEqual(c1['segments'][0]['speaker'], 'A')
        # Clip 2: B
        c2 = plan['clips'][1]
        self.assertEqual(c2['first_frame'], 'cam_B')
        self.assertEqual(len(c2['segments']), 1)
        self.assertEqual(c2['segments'][0]['cam'], 'CAM3')
        self.assertEqual(c2['segments'][0]['speaker'], 'B')
        # Both prompts have "Single continuous take"
        for clip in plan['clips']:
            self.assertIn('Single continuous take', clip['prompt'])

    def test_series_first_frame(self):
        """Series: first_frame master for clip 1, previous_last_frame for others."""
        brief = {
            'format': 'podcast', 'model': 'kling3_0', 'ratio': '9:16',
            'production': 'series',
            'people': {
                'A': {'look': 'A tall person with long hair and blue eyes wearing a blue shirt'},
                'B': {'look': 'A short person with brown hair and green eyes wearing a red dress'},
            },
            'turns': [
                {'speaker': 'A', 'text': 'Hello everyone'},
                {'speaker': 'B', 'text': 'Nice to be here'},
                {'speaker': 'A', 'text': 'How are you'},
                {'speaker': 'B', 'text': 'I am fine'},
            ],
        }
        plan = podcast.build_plan(brief)
        self.assertEqual(plan['clips'][0]['first_frame'], 'master')
        for cl in plan['clips'][1:]:
            self.assertEqual(cl['first_frame'], 'previous_last_frame')

    def test_every_frame_prompt_names_the_frame_shape(self):
        """Подписка рисует по тексту: без формы кадра 04.11 вышло 1672x941 вместо 9:16."""
        for fmt, setting, people, turns in (('talk_show', 'night_city', ('A', 'B'), ('A', 'B')), ('stage', 'conference', ('A',), ('A',))):
            plan = {'format': fmt, 'setting': setting, 'ratio': '9:16', 'production': 'turns',
                    'people': {k: {'look': 'an ordinary person with short gray hair'} for k in people}}
            got = podcast.asset_prompts(plan)
            self.assertIn('cam_A', got)
            for name, prompt in got.items():
                self.assertTrue(prompt.startswith('Vertical 9:16'), name)
                self.assertEqual(prompt.count('Vertical 9:16'), 1, name)

    def test_assets_contain_cameras(self):
        """Assets include cam_A, cam_B, master, location; stage no cam_B."""
        brief = {
            'format': 'podcast', 'model': 'kling3_0', 'ratio': '9:16',
            'production': 'turns',
            'people': {
                'A': {'look': 'A tall person with long hair and blue eyes wearing a blue shirt'},
                'B': {'look': 'A short person with brown hair and green eyes wearing a red dress'},
            },
            'turns': [
                {'speaker': 'A', 'text': 'Hello there'},
                {'speaker': 'B', 'text': 'Hi how are you'},
            ],
        }
        plan = podcast.build_plan(brief)
        assets = plan['assets']
        self.assertIn('cam_A', assets)
        self.assertIn('cam_B', assets)
        self.assertIn('master', assets)
        self.assertIn('location', assets)
        # podast cam_A has 'lower left'
        self.assertIn('lower left', assets['cam_A'])
        # podcast cam_B has 'lower right'
        self.assertIn('lower right', assets['cam_B'])

        # Stage: no cam_B
        stage_brief = {
            'format': 'stage', 'model': 'kling3_0', 'ratio': '9:16',
            'production': 'turns',
            'people': {
                'A': {'look': 'A tall person with long hair and blue eyes standing on a stage'},
            },
            'turns': [
                {'speaker': 'A', 'text': 'Hello everyone'},
            ],
        }
        stage_plan = podcast.build_plan(stage_brief)
        stage_assets = stage_plan['assets']
        self.assertIn('cam_A', stage_assets)
        self.assertNotIn('cam_B', stage_assets)

        # Interview: no 'lower left' in cam_A (no side-specific mic phrase)
        interview_brief = {
            'format': 'interview', 'model': 'kling3_0', 'ratio': '9:16',
            'production': 'turns',
            'people': {
                'A': {'look': 'A tall person with long hair and blue eyes wearing a blue shirt'},
                'B': {'look': 'A short person with brown hair and green eyes wearing a red dress'},
            },
            'turns': [
                {'speaker': 'A', 'text': 'Hello there'},
                {'speaker': 'B', 'text': 'Hi how are you'},
            ],
        }
        interview_plan = podcast.build_plan(interview_brief)
        interview_assets = interview_plan['assets']
        self.assertIn('cam_A', interview_assets)
        self.assertNotIn('lower left', interview_assets['cam_A'])
        # Interview uses lavalier mic text
        self.assertIn('lavalier', interview_assets['cam_A'])

    def test_not_too_long_fails(self):
        """not_too_long check fails when total > 40s."""
        brief = {
            'format': 'podcast', 'model': 'seedance_2_0', 'ratio': '9:16',
            'production': 'series',
            'people': {
                'A': {'look': 'A tall person with long hair and blue eyes wearing a blue shirt'},
                'B': {'look': 'A short person with brown hair and green eyes wearing a red dress'},
            },
            'turns': [
                {'speaker': 'A', 'text': 'first long line word ' * 4},
                {'speaker': 'B', 'text': 'second long line word ' * 4},
                {'speaker': 'A', 'text': 'third long line word ' * 4},
                {'speaker': 'B', 'text': 'fourth long line word ' * 4},
                {'speaker': 'A', 'text': 'fifth long line word ' * 4},
                {'speaker': 'B', 'text': 'sixth long line word ' * 4},
            ],
        }
        plan = podcast.build_plan(brief)
        self.assertGreater(plan['summary']['seconds'], 40)
        checks = {c['name']: c for c in plan['checks']}
        self.assertFalse(checks['not_too_long']['ok'])


# ---------------------------------------------------------------------------
# Helper: build minimal plan for testing clip_prompt
# ---------------------------------------------------------------------------

def _make_plan(turns_norm, clips, model, fmt):
    return {
        'format': 'podcast',
        'setting': 'warm_studio',
        'model': model,
        'ratio': '9:16',
        'delivery': 'natural',
        'direction': '',
        'production': 'series',
        'people': {
            'A': {'look': 'A tall person with long hair and blue eyes'},
            'B': {'look': 'A short person with brown hair and green eyes'},
        },
        'turns': turns_norm,
        'clips': clips,
    }


if __name__ == '__main__':
    unittest.main()