import hashlib
import json
import os
import shutil
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from factory import reference_video as RV

HERE = Path(__file__).resolve().parents[1]

RAW = {
    'summary_ru': 'Короткий ролик с говорящим человеком и подписями.',
    'what_it_is': {'format': 'talking_head', 'looks_like': 'selfie video in a parked car',
                   'native_feel': 'organic_post'},
    'cast': [{'id': 'Z', 'who': 'a woman', 'age_range': '50-60', 'wardrobe': 'grey jacket', 'role': 'presenter'}],
    'audio': {'voice': 'on_camera', 'voice_feel': 'calm', 'music': 'none', 'sfx': ['phone buzz on shot 2']},
    'captions': {'present': True, 'weight': 'bold', 'case': 'upper', 'color': '#FFF', 'position': 'lower third'},
    'shots': [{'n': 1, 'purpose': 'hook', 'shot_size': 'close', 'angle': 'eye_level', 'camera_move': 'handheld',
               'subject': 'a woman', 'action': 'she looks into the lens', 'start': 99, 'end': 99},
              {'n': 2, 'purpose': 'cta', 'camera_move': 'zoom_in', 'transition_in': 'jump', 'action': 'she points down'}],
    'look': {'device_look': 'phone_candid', 'grade': 'flat', 'texture': 'grain'},
    'strategy': {'awareness': 'problem_aware', 'pain': 'fear', 'mechanic': 'shock', 'why_it_stops': 'face',
                 'retention': 'the story'},
}


def shots_fixture():
    return [{'n': 1, 'start': 0.0, 'end': 2.0, 'forced': False},
            {'n': 2, 'start': 2.0, 'end': 4.0, 'forced': False},
            {'n': 3, 'start': 4.0, 'end': 5.0, 'forced': False}]


def png_bytes(size=8):
    def chunk(kind, payload):
        return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', zlib.crc32(kind + payload))
    row = b'\x00' + b'\xff\xaa\x00' * size
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(row * size)) + chunk(b'IEND', b''))


def _ffmpeg_ready():
    try:
        from factory import anim
        anim.ensure_ffmpeg()
    except Exception:
        return False
    return bool(shutil.which('ffmpeg') and shutil.which('ffprobe'))


class DetectShotsTests(unittest.TestCase):
    def test_contiguous_and_numbered(self):
        shots = RV.detect_shots('x', 10.0, scene_fn=lambda path, threshold: [2.0, 5.0])
        self.assertEqual([s['n'] for s in shots], [1, 2, 3])
        self.assertEqual(shots[0]['start'], 0.0)
        self.assertEqual(shots[-1]['end'], 10.0)
        for a, b in zip(shots, shots[1:]):
            self.assertEqual(a['end'], b['start'])

    def test_near_duplicate_cuts_merged(self):
        shots = RV.detect_shots('x', 5.0, scene_fn=lambda path, threshold: [1.0, 1.2, 3.0])
        self.assertEqual([s['start'] for s in shots], [0.0, 1.0, 3.0])

    def test_long_take_is_split_and_forced(self):
        shots = RV.detect_shots('x', 20.0, scene_fn=lambda path, threshold: [])
        self.assertGreater(len(shots), 1)
        self.assertTrue(all(s['forced'] for s in shots))
        for shot in shots:
            self.assertLessEqual(shot['end'] - shot['start'], 8.0 + 1e-6)
        self.assertEqual(shots[0]['start'], 0.0)
        self.assertEqual(shots[-1]['end'], 20.0)

    def test_over_the_limit_merges_and_keeps_shot_one(self):
        cuts = [i * 1.0 for i in range(1, 15)]
        shots = RV.detect_shots('x', 15.0, scene_fn=lambda path, threshold: cuts, max_shots=4)
        self.assertLessEqual(len(shots), 4)
        self.assertEqual(shots[0]['start'], 0.0)
        self.assertEqual(shots[0]['end'], 1.0)  # shot 1 untouched
        self.assertEqual(shots[-1]['end'], 15.0)
        for a, b in zip(shots, shots[1:]):
            self.assertEqual(a['end'], b['start'])

    def test_bad_scene_fn_is_tolerated(self):
        def boom(path, threshold):
            raise RuntimeError('no ffmpeg')
        shots = RV.detect_shots('x', 3.0, scene_fn=boom)
        self.assertEqual(len(shots), 1)


class PickFramesTests(unittest.TestCase):
    def test_hook_frames_present(self):
        shots = [{'n': 1, 'start': 0.0, 'end': 2.0, 'forced': False},
                 {'n': 2, 'start': 2.0, 'end': 8.0, 'forced': False},
                 {'n': 3, 'start': 8.0, 'end': 12.0, 'forced': False}]
        frames = RV.pick_frames(shots)
        times = [f['t'] for f in frames]
        self.assertIn(0.05, times)
        self.assertIn(1.0, times)
        self.assertEqual(times, sorted(times))

    def test_limit_respected_and_hooks_kept(self):
        shots = [{'n': i, 'start': (i - 1) * 0.5, 'end': i * 0.5, 'forced': False} for i in range(1, 41)]
        frames = RV.pick_frames(shots)
        self.assertLessEqual(len(frames), RV.FRAME_LIMIT)
        # every frame of the very first hook shot is present
        for t in (0.05, 0.25):
            self.assertIn(t, [f['t'] for f in frames])


class ValidateTests(unittest.TestCase):
    def test_enum_aliases_and_defaults(self):
        raw = dict(RAW, what_it_is={'format': 'screen_recording', 'looks_like': 'screen', 'native_feel': '??'})
        raw['shots'] = [{'n': 1, 'purpose': 'nonsense', 'shot_size': 'close_up', 'camera_move': 'zoom_out'},
                        {'n': 2, 'transition_in': 'jump', 'angle': 'weird'}]
        card, warnings = RV.validate_video_card(raw, shots_fixture())
        self.assertEqual(card['what_it_is']['format'], 'screen_demo')
        self.assertEqual(card['what_it_is']['native_feel'], 'designed_ad')
        self.assertEqual(card['shots'][0]['shot_size'], 'close')
        self.assertEqual(card['shots'][0]['camera_move'], 'zoom_out')
        self.assertEqual(card['shots'][0]['purpose'], 'transition')
        self.assertEqual(card['shots'][1]['transition_in'], 'jump_cut')
        self.assertEqual(card['shots'][1]['angle'], 'none')
        self.assertTrue(warnings)

    def test_demo_purpose_stays_demo(self):
        raw = {'what_it_is': {'format': 'talking_head'}, 'shots': [{'n': 1, 'purpose': 'demo'}]}
        card, warnings = RV.validate_video_card(raw, [shots_fixture()[0]])
        self.assertEqual(card['shots'][0]['purpose'], 'demo')
        self.assertFalse(any('demo' in w for w in warnings))

    def test_model_times_ignored_and_missing_filled(self):
        raw = {'what_it_is': {'format': 'talking_head'},
               'shots': [{'n': 1, 'action': 'a', 'start': 99, 'end': 99}, {'n': 2, 'action': 'b'}]}
        card, warnings = RV.validate_video_card(raw, shots_fixture())
        self.assertEqual(len(card['shots']), 3)
        self.assertEqual(card['shots'][0]['start'], 0.0)
        self.assertEqual(card['shots'][0]['end'], 2.0)
        self.assertEqual(card['shots'][0]['action'], 'a')
        self.assertEqual(card['shots'][2]['action'], '')
        self.assertEqual(card['shots'][2]['purpose'], 'transition')
        self.assertTrue(any('missing' in w for w in warnings))

    def test_unknown_numbers_dropped(self):
        raw = {'what_it_is': {'format': 'talking_head'},
               'shots': [{'n': 1, 'action': 'a'}, {'n': 99, 'action': 'z'}, {'n': 2, 'action': 'b'}]}
        card, warnings = RV.validate_video_card(raw, shots_fixture())
        self.assertEqual([s['n'] for s in card['shots']], [1, 2, 3])
        self.assertTrue(any('99' in w for w in warnings))

    def test_too_few_shots_raises(self):
        four = [{'n': i, 'start': i - 1.0, 'end': float(i), 'forced': False} for i in range(1, 5)]
        with self.assertRaises(RV.CardError):
            RV.validate_video_card({'what_it_is': {'format': 'mixed'}, 'shots': [{'n': 1}]}, four)

    def test_required_fields(self):
        with self.assertRaises(RV.CardError):
            RV.validate_video_card([], shots_fixture())
        with self.assertRaises(RV.CardError):
            RV.validate_video_card({'what_it_is': {}, 'shots': []}, shots_fixture())
        with self.assertRaises(RV.CardError):
            RV.validate_video_card({'what_it_is': {'format': 'talking_head'}}, shots_fixture())

    def test_cast_letters_and_empty_words(self):
        raw = {'what_it_is': {'format': 'talking_head'}, 'shots': [{'n': 1}],
               'cast': [{'id': 'X', 'who': 'n/a', 'role': 'presenter'}, {'id': 'Q', 'who': 'a man', 'role': '??'}]}
        card, _ = RV.validate_video_card(raw, [shots_fixture()[0]])
        self.assertEqual([m['id'] for m in card['cast']], ['A', 'B'])
        self.assertEqual(card['cast'][0]['who'], '')
        self.assertEqual(card['cast'][1]['role'], 'stranger')

    def test_unknown_keys_dropped(self):
        raw = dict(RAW, mystery=1)
        card, warnings = RV.validate_video_card(raw, shots_fixture())
        self.assertNotIn('mystery', card)
        self.assertTrue(any('unknown keys' in w for w in warnings))

    def test_visual_formats(self):
        raw = {'what_it_is': {'format': 'talking_head', 'visual_formats': ['Post-It', 'Bad_Token', 'Second-Token']},
               'shots': [{'n': 1}]}
        card, warnings = RV.validate_video_card(raw, [shots_fixture()[0]])
        self.assertEqual(card['what_it_is']['visual_formats'], ['post-it', 'second-token'])
        card, _ = RV.validate_video_card({'what_it_is': {'format': 'talking_head'}, 'shots': [{'n': 1}]},
                                         [shots_fixture()[0]])
        self.assertEqual(card['what_it_is']['visual_formats'], [])

    def test_product_present_without_a_name_warns(self):
        raw = {'what_it_is': {'format': 'talking_head'}, 'shots': [{'n': 1}],
               'product': {'present': True, 'what': ''}}
        card, warnings = RV.validate_video_card(raw, [shots_fixture()[0]])
        self.assertTrue(card['product']['present'])
        self.assertIn('product.what empty', warnings)


class ShotKindTests(unittest.TestCase):
    def test_kinds(self):
        self.assertEqual(RV.shot_kind({'subject': 'a man', 'action': 'he talks'}), 'live')
        self.assertEqual(RV.shot_kind({'subject': 'black frame'}), 'black')
        self.assertEqual(RV.shot_kind({'action': 'fade to black'}), 'black')
        self.assertEqual(RV.shot_kind({'shot_size': 'screen'}), 'screen')
        self.assertEqual(RV.shot_kind({'subject': 'a phone screen'}), 'screen')
        self.assertEqual(RV.shot_kind({'subject': 'an end card with the logo'}), 'screen')
        self.assertEqual(RV.shot_kind({'subject': 'a dashboard'}), 'screen')


class SpeechTests(unittest.TestCase):
    def test_assign_without_timing_marks_whole_video(self):
        rows = RV.assign_speech(shots_fixture(), {'status': 'given', 'text': 'hello world'})
        self.assertEqual(rows[0], 'hello world (whole video)')
        self.assertEqual(rows[1:], ['', ''])

    def test_assign_with_timing(self):
        heard = {'words': [{'s': 0.5, 'w': 'a'}, {'s': 2.5, 'w': 'b'}]}
        rows = RV.assign_speech(shots_fixture(), heard)
        self.assertEqual(rows, ['a', 'b', ''])

    def test_given_transcript_never_calls_asr(self):
        def boom(*args, **kwargs):
            raise AssertionError('ASR must not run')
        result = RV.speech('x', transcript='hello', asr=boom, workdir=tempfile.mkdtemp())
        self.assertEqual(result['status'], 'given')
        self.assertEqual(result['source'], 'given')

    def test_failed_asr_is_contained(self):
        def boom(path, dest):
            raise RuntimeError('no model')
        with patch.object(RV, '_ffprobe', return_value={'audio': {'codec': 'aac'}}):
            result = RV.speech('x', asr=boom, workdir=tempfile.mkdtemp())
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['text'], '')

    def test_no_audio_is_none(self):
        with patch.object(RV, '_ffprobe', return_value={'video': {}}):
            result = RV.speech('x', asr=lambda *a: {}, workdir=tempfile.mkdtemp())
        self.assertEqual(result['status'], 'none')


class AnalyzeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.state = self.root / 'state'
        self.video = self.root / 'clip.mp4'
        self.video.write_bytes(b'\x00' * 2048)
        self.env = patch.dict(os.environ, OPENROUTER_API_KEY='secret-key-value')
        self.env.start()
        self.addCleanup(self.env.stop)
        self.info = {'video': {'width': 320, 'height': 568, 'fps': 30}, 'duration': 4.0,
                     'audio': {'codec': 'aac'}, 'format': 'mp4'}

    def patches(self, calls):
        def extract(path, frames, folder, *, max_side=720, runner=None):
            folder = Path(folder)
            folder.mkdir(parents=True, exist_ok=True)
            out = []
            for i, frame in enumerate(frames, 1):
                dest = folder / ('f_%d_%g.jpg' % (i, frame['t']))
                dest.write_bytes(png_bytes())
                out.append(dest)
            return out

        stack = [patch.object(RV, '_ffprobe', return_value=self.info),
                 patch.object(RV, 'extract_frames', side_effect=extract),
                 patch.object(RV, 'screen_text', side_effect=lambda paths, ocr=None: [['STOP THE LEAK'] for _ in paths]),
                 patch.object(RV.reference_measure, 'palette', return_value=[{'hex': '#ff0000', 'share': 0.5}]),
                 patch.object(RV.reference_measure, 'dhash', return_value='0000000000000000')]
        for item in stack:
            item.start()
            self.addCleanup(item.stop)

    def analyze(self, calls, **kwargs):
        self.patches(calls)
        kwargs.setdefault('scene_fn', lambda path, threshold: [2.0])
        kwargs.setdefault('asr', lambda path, dest: {'text': 'hello world', 'segments': [], 'words': []})
        kwargs.setdefault('ocr', lambda path: ['STOP THE LEAK'])
        kwargs.setdefault('loudness_fn', lambda path: {'mean_db': -18.0, 'max_db': -1.0})
        kwargs.setdefault('http', self.http_fake(calls))
        kwargs.setdefault('state', self.state)
        return RV.analyze_video(self.video, **kwargs)

    def http_fake(self, calls):
        def http(url, body, headers, timeout):
            calls.append(body)
            return {'choices': [{'message': {'content': json.dumps(RAW)}}], 'model': 'fake/model',
                    'provider': 'fake', 'usage': {'total_tokens': 10, 'cost': 0.001}}
        return http

    def test_stores_and_repeat_does_not_spend(self):
        calls = []
        record = self.analyze(calls)
        self.assertEqual(record['schema'], 'persprotect.reference-card/v1')
        self.assertEqual(record['media'], 'video')
        self.assertGreaterEqual(len(record['frames']), len(record['measured']['shots']))
        self.assertIn('first_frame_palette', record['measured'])
        self.assertTrue((self.state / 'reference' / 'cards' / (record['id'] + '.json')).exists())
        self.assertEqual(len(calls), 1)

        again = self.analyze(calls)
        self.assertEqual(again['id'], record['id'])
        self.assertEqual(len(calls), 1)

        self.analyze(calls, force=True)
        self.assertEqual(len(calls), 2)

    def test_transcript_given_skips_asr(self):
        calls = []
        self.patches(calls)

        def boom(*args, **kwargs):
            raise AssertionError('ASR must not run')
        record = RV.analyze_video(self.video, state=self.state, scene_fn=lambda p, t: [2.0],
                                  asr=boom, ocr=lambda p: [], loudness_fn=lambda p: {},
                                  http=self.http_fake(calls), transcript='known words here')
        self.assertEqual(record['speech']['status'], 'given')
        self.assertEqual(record['speech']['text'], 'known words here')

    def test_failed_asr_does_not_stop(self):
        calls = []
        self.patches(calls)

        def boom(path, dest):
            raise RuntimeError('no model')
        record = RV.analyze_video(self.video, state=self.state, scene_fn=lambda p, t: [2.0],
                                  asr=boom, ocr=lambda p: [], loudness_fn=lambda p: {},
                                  http=self.http_fake(calls))
        self.assertEqual(record['speech']['status'], 'failed')
        self.assertTrue(record['card']['what_it_is']['format'])


@unittest.skipUnless(_ffmpeg_ready(), 'ffmpeg unavailable after anim.ensure_ffmpeg()')
class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.video = self.build_video()

    def build_video(self):
        import subprocess
        red, blue, dest = self.root / 'red.mp4', self.root / 'blue.mp4', self.root / 'clip.mp4'
        for color, path in (('red', red), ('blue', blue)):
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                            'color=%s:s=320x568:d=2' % color, '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(path)],
                           check=True, capture_output=True)
        listing = self.root / 'list.txt'
        listing.write_text("file '%s'\nfile '%s'\n" % (red, blue), encoding='utf-8')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(listing),
                        '-c', 'copy', str(dest)], check=True, capture_output=True)
        return dest

    def test_probe_and_cut(self):
        info = RV.probe(self.video)
        self.assertGreaterEqual(info['duration'], 3.5)
        self.assertEqual((info['width'], info['height']), (320, 568))
        from factory import vif_qa
        shots = RV.detect_shots(self.video, info['duration'], scene_fn=vif_qa.scene_changes)
        self.assertGreaterEqual(len(shots), 2)
        self.assertTrue(any(abs(shot['start'] - 2.0) < 0.4 for shot in shots[1:]))

    def test_extract_frames_writes_jpegs(self):
        folder = self.root / 'frames'
        frames = [{'n': 1, 't': 0.5}, {'n': 1, 't': 1.5}]
        paths = RV.extract_frames(self.video, frames, folder)
        self.assertEqual(len(paths), 2)
        for path in paths:
            self.assertTrue(path.exists())
            self.assertTrue(path.read_bytes().startswith(b'\xff\xd8'))

    def test_contact_sheets_tile_frames(self):
        folder = self.root / 'frames'
        frames = [{'n': 1, 't': t} for t in (0.2, 0.6, 1.0, 1.4, 1.8, 2.2)]
        paths = RV.extract_frames(self.video, frames, folder)
        sheets = RV.contact_sheets(paths, self.root / 'sheets')
        self.assertEqual(len(sheets), 1)
        self.assertTrue(sheets[0].exists())
        self.assertTrue(sheets[0].read_bytes().startswith(b'\xff\xd8'))


class PresetCoverageTests(unittest.TestCase):
    def test_every_constant_value_in_preset(self):
        text = (HERE / 'presets' / 'reference_video.md').read_text(encoding='utf-8')
        for name in ('FORMAT', 'CAST_ROLE', 'VOICE', 'PURPOSE', 'MOVE', 'TRANSITION'):
            for value in getattr(RV, name):
                with self.subTest(constant=name, value=value):
                    self.assertIn(value, text)


class CliVideoTests(unittest.TestCase):
    def setUp(self):
        import contextlib  # noqa: F401
        self.tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(self.tmp.cleanup)
        self.state = Path(self.tmp.name) / 'state'
        from factory.tests.test_reference_video_prompt import record_of, shots_of
        self.record = record_of(shots_of(2, 6.0))
        folder = self.state / 'reference' / 'cards'
        folder.mkdir(parents=True, exist_ok=True)
        (folder / (self.record['id'] + '.json')).write_text(json.dumps(self.record), encoding='utf-8')

    def run_cmd(self, **kwargs):
        import argparse
        import contextlib
        import io
        from factory import reference as R
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = R.cmd(argparse.Namespace(state=str(self.state), **kwargs))
        return code, output.getvalue()

    def test_parser_accepts_video_and_lines(self):
        from factory import factory
        parser = factory.build_parser()
        video = parser.parse_args(['reference', 'video', 'x.mp4', '--transcript', 'hi', '--no-asr'])
        self.assertEqual(video.reference_action, 'video')
        self.assertEqual(video.file, 'x.mp4')
        prompt = parser.parse_args(['reference', 'prompt', 'abcdef', '--line', 'speech:1:H001',
                                    '--video-model', 'seedance_2_0'])
        self.assertEqual(prompt.line, ['speech:1:H001'])
        self.assertEqual(prompt.video_model, 'seedance_2_0')
        template = parser.parse_args(['reference', 'template', 'abcdef'])
        self.assertEqual(template.video_model, 'kling3_0')

    def test_show_slots_template_and_prompt(self):
        card_id = self.record['id'][:8]
        code, text = self.run_cmd(reference_action='show', id=card_id, json=False)
        self.assertEqual(code, 0)
        self.assertIn('Shots: 2', text)
        self.assertIn('Recipe hint:', text)

        code, text = self.run_cmd(reference_action='slots', id=card_id, json=True)
        self.assertEqual(code, 0)
        self.assertIn('hook', text)

        code, text = self.run_cmd(reference_action='template', id=card_id, json=False, ratio=None,
                                  save=None, video_model='kling3_0')
        self.assertEqual(code, 0)
        self.assertIn('Prompt pack', text)

        code, text = self.run_cmd(reference_action='prompt', id=card_id, json=False, ratio=None, save=None,
                                  hook=None, sub=None, cta=None, body=None, video_model='kling3_0',
                                  line=['screen:1:H001', 'speech:1:H001'])
        self.assertEqual(code, 0)
        self.assertIn('Frame prompt', text)
        self.assertIn('says exactly', text)


if __name__ == '__main__':
    unittest.main()
