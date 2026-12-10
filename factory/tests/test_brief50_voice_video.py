"""Wave 50: voice-video route (Seedance 2.5 + a Max-approved voice). Offline: fake prober, no network, no credits."""
import re
import tempfile
import unittest
from pathlib import Path

import voice_video as V


def prober(seconds):
    return lambda path: seconds


class VoiceVideo(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.state = self.tmp / 'state'
        self.state.mkdir()
        self.audio = self.tmp / 'take.mp3'
        self.audio.write_bytes(b'fake mp3 bytes')
        self.image = self.tmp / 'frame.png'
        self.image.write_bytes(b'fake png bytes')

    def add(self, seconds=16.9, **kw):
        args = dict(file=self.audio, name='Old Man short', transcript='[sighs] Blocking hides one caller. Check your email free.',
                    reviewer='max', evidence='Max: голос утверждаю')
        args.update(kw)
        return V.voice_add(self.state, prober=prober(seconds), **args)

    def test_only_max_with_words_approves_a_voice(self):
        with self.assertRaises(ValueError):
            self.add(reviewer='polina')
        with self.assertRaises(ValueError):
            self.add(evidence='  ')
        with self.assertRaises(ValueError):
            self.add(transcript='')
        v = self.add()
        self.assertEqual(v['approval']['reviewer'], 'max')
        self.assertEqual(len(v['sha256']), 64)

    def test_take_longer_than_model_limit_is_refused_not_clamped(self):
        with self.assertRaises(ValueError):
            self.add(seconds=31)

    def test_changed_take_bytes_are_refused(self):
        self.add()
        self.audio.write_bytes(b'another take')
        with self.assertRaises(ValueError):
            V.build_spec(self.state, 'presenter', self.image, 'Old Man short')

    def test_unregistered_voice_is_refused(self):
        with self.assertRaises(ValueError):
            V.build_spec(self.state, 'presenter', self.image, 'Nobody')

    def test_voiced_spec_follows_take_length_and_media_roles(self):
        self.add(seconds=16.9)
        spec = V.build_spec(self.state, 'presenter', self.image, 'Old Man short')
        self.assertEqual(spec['model'], 'seedance_2_5')
        self.assertEqual(spec['params']['mode'], 'omni_reference')
        self.assertEqual(spec['params']['duration'], 17)
        self.assertEqual(set(spec['media']), {'start_image', 'audio_references'})
        with self.assertRaises(ValueError):
            V.build_spec(self.state, 'presenter', self.image, 'Old Man short', duration=15)

    def test_spoken_copy_keeps_free_in_the_cta_and_drops_audio_tags(self):
        self.add()
        copy = V.build_spec(self.state, 'emotion', self.image, 'Old Man short')['copy_approval']['copy']
        self.assertEqual(copy, dict(story='Blocking hides one caller.', cta='Check your email free.'))

    def test_asmr_has_no_voice_and_needs_the_bank_hook(self):
        self.add()
        with self.assertRaises(ValueError):
            V.build_spec(self.state, 'asmr', self.image)
        with self.assertRaises(ValueError):
            V.build_spec(self.state, 'asmr', self.image, 'Old Man short', hook='x')
        spec = V.build_spec(self.state, 'asmr', self.image, hook='Getting spam calls? Check if your info was exposed')
        self.assertEqual(set(spec['media']), {'start_image'})
        self.assertEqual(spec['params']['duration'], 6)

    def test_prompts_are_frame_continuations_not_identity_reuse(self):
        # lesson_models.validate_references treats these phrases as identity reuse that needs a separate human decision.
        for r in V.RECIPES.values():
            self.assertIsNone(re.search(r'\bidentity\b|same (?:face|person)|exact (?:face|person)', r['prompt'], re.I))
            self.assertIn('{note}', r['prompt'])

    def test_seedance_speech_cap_is_thirty_seconds_others_keep_fifteen(self):
        import hf_cli
        self.assertEqual(hf_cli.MAX_SPEECH_S['seedance_2_5'], 30)
        self.assertEqual(hf_cli.MAX_LIPSYNC_S, 15)


if __name__ == '__main__':
    unittest.main()
