# -*- coding: utf-8 -*-
"""Поведенческие тесты урока 14: спасение почти готового ролика (волна 57).

Диагноз проверяется на подставных данных (длина, склейки, звук, распознанная речь); ffmpeg-тесты делают настоящий ролик через lavfi.
Платные шаги только собираются: ни один тест ничего не отправляет.
"""
from __future__ import annotations

from array import array
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import rescue  # noqa: E402

RATE = 16000


def tone(seconds, amp=12000, freq=220):
    return [int(amp * math.sin(2 * math.pi * freq * i / RATE)) for i in range(int(RATE * seconds))]


def quiet(seconds, amp=0):
    return [amp if i % 2 else -amp for i in range(int(RATE * seconds))]


WORDS = [dict(w='your', s=0.0, e=0.4), dict(w='number', s=0.4, e=0.9), dict(w='is', s=1.4, e=1.6), dict(w='listed', s=1.6, e=2.0)]


def samples_speech_then_gaps(gap_amp=0):
    """Speech-level tone inside word spans, the gap filled at gap_amp."""
    return array('h', tone(0.9) + quiet(0.5, gap_amp) + tone(0.6) + quiet(0.5, gap_amp))


def fake_probe(duration=3.0, has_audio=True):
    return dict(duration=duration, width=1080, height=1920, fps=30.0, has_audio=has_audio, audio_codec='aac' if has_audio else None)


TMP = Path(tempfile.gettempdir())


def patched(cuts=(), duration=3.0, has_audio=True, samples=None):
    """Measurements stand in for ffprobe / scene detection / decoding; rescue.diagnose itself runs for real."""
    from contextlib import ExitStack
    samples = samples if samples is not None else samples_speech_then_gaps()
    stack = ExitStack()
    stack.enter_context(mock.patch.object(rescue, 'probe', return_value=fake_probe(duration, has_audio)))
    stack.enter_context(mock.patch.object(rescue, 'scene_cuts', return_value=list(cuts)))
    stack.enter_context(mock.patch.object(rescue, 'pcm_of', return_value=(RATE, samples)))
    return stack


def lipsync_tools(report):
    return next(p['tools'] for p in report['problems'] if p['problem'] == 'lipsync')


def ffmpeg_ready():
    rescue._tools_on_path()
    import shutil
    return bool(shutil.which('ffmpeg') and shutil.which('ffprobe'))


def make_clip(path, seconds=2, cut=False):
    """A real test clip: a tone and a picture; with cut=True the colour changes at the middle (one edit)."""
    if cut:
        half = seconds / 2
        graph = (f'color=c=navy:size=360x640:duration={half}[a];color=c=orange:size=360x640:duration={half}[b];'
                 '[a][b]concat=n=2:v=1:a=0[v]')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'sine=frequency=330:duration={seconds}',
                        '-filter_complex', graph, '-map', '[v]', '-map', '0:a', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                        '-c:a', 'aac', '-shortest', str(path)], check=True, capture_output=True)
    else:
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'sine=frequency=330:duration={seconds}',
                        '-f', 'lavfi', '-i', f'color=c=navy:size=360x640:duration={seconds}', '-c:v', 'libx264', '-pix_fmt',
                        'yuv420p', '-c:a', 'aac', '-shortest', str(path)], check=True, capture_output=True)
    return path


class Lesson14(unittest.TestCase):

    # ------------------------------------------------------------------ lesson rules U14.1–U14.11

    def test_l14_1_fix_only_the_broken_part(self):
        got = rescue.plan('voice', 'clip.mp4', voice_id='speaker_42')
        paid = [s for s in got['steps'] if s['kind'] == 'paid']
        self.assertEqual([s['request']['model'] for s in paid], ['voice_change'])

    def test_l14_2_single_shot_prefers_sync_pro_2(self):
        with patched(cuts=()):
            got = rescue.diagnose('clip.mp4', asr=list(WORDS), scratch=TMP, lips='bad', occluded='no')
        self.assertEqual(lipsync_tools(got)[0], 'sync_pro_2')

    def test_l14_3_cuts_prefer_sync_3(self):
        with patched(cuts=(1.2,)):
            got = rescue.diagnose('clip.mp4', asr=list(WORDS), scratch=TMP, lips='bad', occluded='no')
        self.assertEqual(lipsync_tools(got)[:2], ['sync_3', 'veed_2'])

    def test_l14_4_occluded_prefers_pixverse(self):
        with patched(cuts=(1.2,)):
            got = rescue.diagnose('clip.mp4', asr=list(WORDS), scratch=TMP, lips='bad', occluded='yes')
        self.assertEqual(lipsync_tools(got)[0], 'pixverse_lipsync')

    def test_l14_5_where_to_find(self):
        got = rescue.tools('lipsync')
        self.assertEqual({t['id'] for t in got}, {'sync_pro_2', 'sync_3', 'veed_2', 'pixverse_lipsync'})
        self.assertTrue(all(t['where'] and t['strengths_ru'] and t['weaknesses_ru'] for t in got))

    def test_l14_6_extract_audio_local(self):
        if not ffmpeg_ready():
            self.skipTest('ffmpeg missing')
        with tempfile.TemporaryDirectory() as tmp:
            clip = make_clip(Path(tmp) / 'clip.mp4')
            got = rescue.extract(clip, Path(tmp) / 'voice.wav')
            info = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', got['path']],
                                             capture_output=True, text=True).stdout)
        self.assertEqual(info['streams'][0]['codec_name'], 'pcm_s16le')

    def test_l14_7_clean_routes(self):
        got = rescue.plan('clean', 'clip.mp4')
        self.assertEqual([s['tool'] for s in got['steps']][:2], ['ffmpeg_denoise', 'higgsfield_stems'])
        self.assertIn('rescue clean', got['steps'][0]['command'])

    def test_l14_8_sound_routes(self):
        got = rescue.plan('sound', 'clip.mp4', music='track.mp3')
        self.assertEqual(got['steps'][0]['tool'], 'music_library')
        self.assertGreaterEqual(sum(s['kind'] == 'manual' for s in got['steps']), 3)

    def test_l14_9_voice_change_request(self):
        got = rescue.plan('voice', 'clip.mp4', voice_id='X')
        self.assertEqual(got['steps'][0]['request']['voice_id'], 'X')
        with self.assertRaises(ValueError):
            rescue.plan('voice', 'clip.mp4')

    def test_l14_10_translate_dub_then_sync(self):
        got = rescue.plan('translate', 'clip.mp4', language='es')
        paid = [s['request'].get('model') or s['request'].get('tool') for s in got['steps'] if s['kind'] == 'paid']
        self.assertEqual(paid, ['separate_stems', 'audio_dubbing', 'sync_so'])
        self.assertIn('heygen_translate', [s['tool'] for s in got['steps'] if s['kind'] == 'manual'])

    def test_l14_11_translate_without_music(self):
        got = rescue.plan('translate', 'clip.mp4', language='es')
        self.assertEqual(got['steps'][0]['request']['tool'], 'separate_stems')
        self.assertIn('--music <no_vocals.flac>', next(s['command'] for s in got['steps'] if s['kind'] == 'local'))

    # ------------------------------------------------------------------ factory rules F14.12–F14.16

    def test_l14_12_free_diagnosis(self):
        with patched(samples=samples_speech_then_gaps(gap_amp=0)):
            got = rescue.diagnose('clip.mp4', asr=list(WORDS), scratch=TMP)
        self.assertLess(got['levels']['gap_db'], got['levels']['speech_db'] - 24)
        self.assertEqual(got['credits'], 0)
        with patched(samples=samples_speech_then_gaps(gap_amp=9000)):
            loud = rescue.diagnose('clip.mp4', asr=list(WORDS), scratch=TMP)
        self.assertIn('clean', [p['problem'] for p in loud['problems']])

    def test_l14_13_tool_by_availability(self):
        got = rescue.tools('lipsync')
        self.assertEqual([t['id'] for t in got if t['usable_now']], ['sync_3'])

    def test_l14_14_paid_steps_drafted_not_sent(self):
        got = rescue.plan('lipsync', 'clip.mp4', audio='voice.wav', diagnosis=dict(segments=[[0, 3]], occluded='no'))
        self.assertFalse(got['sends'])
        self.assertEqual(got['credits_spent'], 0)
        request = next(s['request'] for s in got['steps'] if s['kind'] == 'paid')
        self.assertEqual([m['role'] for m in request['medias']], ['input_video', 'input_audio'])
        with self.assertRaises(ValueError):
            rescue.plan('lipsync', 'clip.mp4')

    def test_l14_15_local_mux(self):
        if not ffmpeg_ready():
            self.skipTest('ffmpeg missing')
        with tempfile.TemporaryDirectory() as tmp:
            clip = make_clip(Path(tmp) / 'clip.mp4', seconds=2)
            voice = rescue.extract(clip, Path(tmp) / 'voice.wav')['path']
            got = rescue.mux(clip, Path(tmp) / 'fixed.mp4', audio=voice)
            after = rescue.probe(got['path'])
        self.assertTrue(after['has_audio'])
        self.assertAlmostEqual(after['duration'], 2.0, delta=0.15)

    def test_l14_16_check_after_fix(self):
        if not ffmpeg_ready():
            self.skipTest('ffmpeg missing')
        with tempfile.TemporaryDirectory() as tmp:
            clip = make_clip(Path(tmp) / 'clip.mp4', seconds=2)
            voice = rescue.extract(clip, Path(tmp) / 'voice.wav')['path']
            fixed = rescue.mux(clip, Path(tmp) / 'fixed.mp4', audio=voice)['path']
            got = rescue.check(clip, fixed)
            short = make_clip(Path(tmp) / 'short.mp4', seconds=1)
            bad = rescue.check(clip, short)
        self.assertEqual(got['status'], 'PASS')
        self.assertEqual(bad['status'], 'FAIL')

    # ------------------------------------------------------------------ guards

    def test_scene_cuts_find_a_real_edit(self):
        if not ffmpeg_ready():
            self.skipTest('ffmpeg missing')
        with tempfile.TemporaryDirectory() as tmp:
            clip = make_clip(Path(tmp) / 'cut.mp4', seconds=2, cut=True)
            got = rescue.scene_cuts(clip, rescue.catalogue()['limits']['scene_threshold'])
        self.assertEqual(len(got), 1)
        self.assertAlmostEqual(got[0], 1.0, delta=0.1)

    def test_parse_showinfo(self):
        got = rescue.parse_showinfo('[Parsed_showinfo_1] n:0 pts:512 pts_time:1.0 ...\n[Parsed_showinfo_1] n:1 pts:9 pts_time:3.533 x')
        self.assertEqual(got, [1.0, 3.533])

    def test_segments_cover_duration_and_cut_at_edits(self):
        got = rescue.segments(40, [12.0, 31.5], 15)
        self.assertEqual(got[0], [0.0, 12.0])
        self.assertEqual(got[-1][1], 40)
        self.assertTrue(all(b - a <= 15 for a, b in got))
        self.assertTrue(all(got[i][1] == got[i + 1][0] for i in range(len(got) - 1)))

    def test_speech_off_script_asks_for_the_voice_first(self):
        with mock.patch.object(rescue, 'probe', return_value=fake_probe()), \
                mock.patch.object(rescue, 'scene_cuts', return_value=[]), \
                mock.patch.object(rescue, 'pcm_of', return_value=(RATE, samples_speech_then_gaps())):
            got = rescue.diagnose('clip.mp4', script='Your number may be listed online today', asr=list(WORDS),
                                  scratch=Path(tempfile.gettempdir()))
        lip = next(p for p in got['problems'] if p['problem'] == 'lipsync')
        self.assertIn('сначала утвердить голос', lip['evidence_ru'])

    def test_prototype_music_stays_out_of_finished_video(self):
        with self.assertRaises(ValueError):
            rescue.music_track('assets/music/mixkit_130.mp3')
        self.assertEqual(rescue.music_track('assets/music/mixkit_130.mp3', draft=True)['status'], 'prototype_only')
        self.assertEqual(rescue.music_track('assets/music/sonilo_persprotect_classical_20261006.wav')['status'], 'approved')

    def test_mux_never_shortens_the_picture(self):
        if not ffmpeg_ready():
            self.skipTest('ffmpeg missing')
        with tempfile.TemporaryDirectory() as tmp:
            clip = make_clip(Path(tmp) / 'clip.mp4', seconds=3)
            short = make_clip(Path(tmp) / 'short.mp4', seconds=1)
            voice = rescue.extract(short, Path(tmp) / 'short.wav')['path']
            fixed = rescue.mux(clip, Path(tmp) / 'fixed.mp4', audio=voice, music=voice)
            after = rescue.probe(fixed['path'])
        self.assertAlmostEqual(after['duration'], 3.0, delta=0.15)

    def test_steady_noise_goes_to_the_free_denoiser(self):
        rng = [((i * 7919) % 200) - 100 for i in range(RATE)]
        samples = array('h', tone(0.9) + [v * 3 for v in rng[:int(RATE * 0.5)]] + tone(0.6) + [v * 3 for v in rng[:int(RATE * 0.5)]])
        hiss = array('h', [x + (rng[i % RATE] * 40) for i, x in enumerate(samples)])
        with patched(samples=hiss):
            got = rescue.diagnose('clip.mp4', asr=list(WORDS), scratch=TMP)
        clean = next(p for p in got['problems'] if p['problem'] == 'clean')
        self.assertEqual(clean['tools'][0], 'ffmpeg_denoise')

    def test_silent_clip_needs_sound(self):
        with patched(samples=array('h', [0] * RATE * 3)):
            got = rescue.diagnose('clip.mp4', asr=list(WORDS), scratch=TMP)
        self.assertIn('sound', [p['problem'] for p in got['problems']])


if __name__ == '__main__':
    unittest.main()
