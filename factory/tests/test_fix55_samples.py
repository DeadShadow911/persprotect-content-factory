"""Fixes found while preparing the paid samples of lessons 8 and 10B (02.11.2026)."""
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import broll_prompts as B
import core
import ugc_images as I
import ugc_prompts as P


def batch(**item):
    it = dict(index=0, id='AIF_001_v1_9x16', prompt='p', model='chatgpt_imagegen', ratio='9:16', concept='c', angle='a',
              format='f', hook='hook', style='s', persona=None, risk_flags=[], copy={}, params={}, est_credits=0)
    it.update(item)
    return dict(schema_version=1, batch_id='AIF-20261102-099', items=[it], est_credits=0, created='2026-11-02')


class FrameBatch(unittest.TestCase):
    def check(self, **item):
        import tempfile, json, os
        with tempfile.TemporaryDirectory() as d:
            b = batch(**item)
            path = os.path.join(d, 'batch.json')
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(b, f)
            return core.validate_batch(b) if hasattr(core, 'validate_batch') else None

    def test_ugc_frame_with_screen_text_has_no_hook(self):
        got = self.check(kind='ugc_reference', hook='', textless=False, copy=dict(labels=['Screen line']))
        self.assertEqual(got['items'][0]['copy'], dict(labels=['Screen line']))

    def test_ordinary_item_still_needs_a_hook(self):
        with self.assertRaisesRegex(ValueError, 'lacks hook'):
            self.check(hook='', textless=False)
        with self.assertRaisesRegex(ValueError, 'lacks hook'):
            self.check(hook='', textless=False, kind='static')

    def test_textless_keyframe_keeps_working(self):
        self.check(hook='', textless=True)


class VideoPrompt(unittest.TestCase):
    refs = dict(direct=[
        dict(alias='Image1', role='CHARACTER', preserve=['face', 'hair'], ignore=['grid']),
        dict(alias='Image2', role='UI', preserve=['funnel', 'screen_sha256', 'first_screen_sha256', 'state'], ignore=['grid']),
    ])

    def test_screen_file_is_described_in_plain_words(self):
        prose = P.input_prose(self.refs)
        self.assertIn('exact content of the phone screen', prose)
        self.assertIn('Image1 — CHARACTER: preserve face, hair; ignore grid.', prose)
        for word in ('sha256', 'funnel', 'state'):
            self.assertNotIn(word, prose)


class SeedanceFrameOnly(unittest.TestCase):
    def test_single_start_frame_is_described_as_the_first_frame(self):
        got = P.input_prose(dict(direct=[dict(alias='Image1', role='START FRAME', preserve=['composition'], ignore=[])]))
        self.assertIn('exact first frame', got)
        self.assertIn('phone screen with every word unchanged', got)
        self.assertNotIn('Image1', got)


class FramePrompt(unittest.TestCase):
    card = dict(concept=dict(look='look', setting='a kitchen', framing='medium near-frontal shot', camera='static phone'))
    state = dict(emotion='calm', hands='resting beside phone', phone='upright on table', pose='seated', screen='approved')

    def test_frame_with_exact_text_asks_for_a_readable_screen(self):
        n = dict(role='START FRAME', operation='generate', state=self.state, exact_text=['Question?', 'Yes', 'No'])
        got = I.image_prompt(n, self.card)
        self.assertIn('about one third of the frame width', got)
        self.assertIn('Question? / Yes / No', got)
        self.assertIn('Preserve the exact approved UI text', got)

    def test_on_camera_part_needs_eyes_on_the_camera(self):
        card = dict(self.card, parts=[dict(number=1, delivery='ON CAMERA'), dict(number=2, delivery='VOICEOVER')])
        n = dict(role='START FRAME', operation='generate', state=self.state, parts=[1])
        self.assertIn('looks straight into the camera', I.image_prompt(n, card))
        n = dict(role='START FRAME', operation='generate', state=self.state, parts=[2])
        self.assertNotIn('looks straight into the camera', I.image_prompt(n, card))

    def test_image_prompts_state_the_shape_in_words(self):
        n = dict(role='START FRAME', operation='generate', state=self.state, ratio='9:16')
        self.assertTrue(I.image_prompt(n, self.card).startswith('Tall vertical 9:16 image'))
        n = dict(role='CHARACTER', operation='generate', ratio='2:3')
        self.assertTrue(I.image_prompt(n, dict(concept=dict(look='look'))).startswith('Tall vertical 2:3 image'))

    def test_frame_without_text_is_unchanged(self):
        n = dict(role='START FRAME', operation='generate', state=self.state)
        got = I.image_prompt(n, self.card)
        self.assertNotIn('one third', got)
        self.assertNotIn('near foreground', got)


class BrollSound(unittest.TestCase):
    audio = dict(native=False, dialogue=[], voiceover=False, ambience=[], foley=[], human_sounds=[], music=[])

    def test_shot_without_a_face_does_not_mention_lips(self):
        got = B.sound(dict(audio=deepcopy(self.audio), duration=6, face_free=True), 'kling3_0')
        self.assertEqual(got, 'Silent picture only. No generated audio, speech or music.')

    def test_shot_with_a_face_keeps_the_lips_rule(self):
        got = B.sound(dict(audio=deepcopy(self.audio), duration=6, face_free=False), 'kling3_0')
        self.assertIn('visible lips remain completely closed', got)
        got = B.sound(dict(audio=deepcopy(self.audio), duration=6), 'kling3_0')
        self.assertIn('visible lips remain completely closed', got)

    def test_voiceover_keeps_the_rule_even_without_a_face(self):
        a = deepcopy(self.audio)
        a['native'] = True
        self.assertIn('Visible lips', B.sound(dict(audio=a, duration=6, face_free=False), 'kling3_0'))
        self.assertIn('Visible lips', B.sound(dict(audio=a, duration=6, face_free=True), 'kling3_0'))


class CutAfterSpeech(unittest.TestCase):
    def cut(self, speech_end, duration):
        import json, os, tempfile
        import ugc_assemble as A
        with tempfile.TemporaryDirectory() as d:
            qa = os.path.join(d, 'qa.json')
            with open(qa, 'w', encoding='utf-8') as f:
                json.dump(dict(speech_end=speech_end), f)
            with patch.object(A, 'local_path', side_effect=Path):
                return A.cut_point(dict(duration=duration), dict(qa_file=qa))

    def test_silence_after_the_phrase_is_cut(self):
        self.assertEqual(self.cut(3.7, 6), 4.45)

    def test_never_past_the_planned_end(self):
        self.assertEqual(self.cut(5.25, 6), 6)
        self.assertEqual(self.cut(5.9, 6), 6)


if __name__ == '__main__':
    unittest.main()
