# -*- coding: utf-8 -*-
"""Поведенческие тесты приёмов урока 12 (BRIEF-56E)."""
import json
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import podcast
import podcast_request
import podcast_assemble
from lesson_models import digest, sha


def png(path, width=64, height=112):
    """Minimal valid PNG file."""
    raw = b''.join(b'\x00' + bytes([120, 90, 60]) * width for _ in range(height))

    def chunk(tag, data):
        l = struct.pack('>I', len(data))
        return l + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)

    Path(path).write_bytes(
        b'\x89PNG\r\n\x1a\n'
        + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
        + chunk(b'IDAT', zlib.compress(raw))
        + chunk(b'IEND', b'')
    )


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def approved(lines=None):
    """Return a copy_approval dict for the given lines (list of strings)."""
    if lines is None:
        lines = [
            'Why do the spam calls never stop?',
            'Because blocking never touches the lists. Your number may be on sites that sell it.',
            'Where do people start?',
            'With a free email check. About two minutes. No card.',
        ]
    copy = dict(story=lines)
    return dict(reviewer='max', evidence='слова Max', copy=copy, sha256=digest(copy))


DEFAULT_LINES = [
    ('A', 'Why do the spam calls never stop?', 'hook'),
    ('B', 'Because blocking never touches the lists. Your number may be on sites that sell it.', 'body'),
    ('A', 'Where do people start?', 'body'),
    ('B', 'With a free email check. About two minutes. No card.', 'cta'),
]

DEFAULT_TURN_TEXTS = [t for _, t, _ in DEFAULT_LINES]


def brief(**kw):
    """Build a brief dict.  Pass a key with value None to omit that field."""
    data = dict(
        format='podcast',
        setting='warm_studio',
        model='kling3_0',
        ratio='9:16',
        direction='SP',
        production='turns',
        people=dict(
            A=dict(look='a man of about 58 with short gray hair and a navy sweater'),
            B=dict(look='a woman of about 62 with short silver hair and glasses'),
        ),
        turns=[dict(speaker=s, text=t, role=r) for s, t, r in DEFAULT_LINES],
        copy_approval=approved(DEFAULT_TURN_TEXTS),
    )
    for k, v in kw.items():
        if v is None:
            data.pop(k, None)
        else:
            data[k] = v
    return data


class Lesson12(unittest.TestCase):
    """Behavioural tests for lesson 12 idioms."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        # Write assets JSON with three frames
        self.assets_path = self.dir / 'assets.json'
        rows = {}
        for name in ('cam_A', 'cam_B', 'master'):
            file = self.dir / (name + '.png')
            png(file)
            value = sha(file)
            rows[name] = dict(
                file=str(file), sha256=value, origin='own:generated test',
                decision=dict(reviewer='max', verdict='approved', sha256=value, evidence='смотрел кадр'),
            )
        self.assets_path.write_text(json.dumps(dict(assets=rows)), encoding='utf-8')

    def tearDown(self):
        self.tmp.cleanup()

    def approved(self, lines=None):
        return approved(lines)

    def turns(self, lines=None):
        """Normalized turns from brief() with optional custom (speaker, text, role) list."""
        if lines is None:
            b = brief()
        else:
            b = brief(turns=[dict(speaker=s, text=t, role=r) for s, t, r in lines])
        fmt = podcast.catalogue()['formats'][b['format']]
        return podcast.normalize_turns(b['turns'], fmt)

    def plan(self, **kw):
        return podcast.build_plan(brief(**kw))

    # ------------------------------------------------------------------
    # l12_1 — frames_only
    # ------------------------------------------------------------------
    def test_l12_1_frames_only(self):
        plan = self.plan()
        assets = podcast_request.load_assets(self.assets_path)
        got = podcast_request.request(plan, plan['clips'][0], assets, str(self.assets_path))
        self.assertIn('start_image', got['media'])
        self.assertTrue(Path(got['media']['start_image'][0]).is_file())

    # ------------------------------------------------------------------
    # l12_2 — small_input
    # ------------------------------------------------------------------
    def test_l12_2_small_input(self):
        # brief without setting and production → defaults
        got = podcast.build_plan(brief(setting=None, production=None))
        self.assertEqual(got['production'], 'turns')
        self.assertEqual(got['setting'], 'warm_studio')

    # ------------------------------------------------------------------
    # l12_4 — clip_limit
    # ------------------------------------------------------------------
    def test_l12_4_clip_limit(self):
        norm = self.turns()
        # kling3_0: each clip ≤ 10 s
        got = podcast.split_turns(norm, 'kling3_0', 'natural')
        self.assertTrue(all(c['duration'] <= 10 for c in got))
        # seedance_2_0: each clip ≤ 15 s
        got2 = podcast.split_turns(norm, 'seedance_2_0', 'natural')
        self.assertTrue(all(c['duration'] <= 15 for c in got2))

    # ------------------------------------------------------------------
    # l12_5 — prompt_limit
    # ------------------------------------------------------------------
    def test_l12_5_prompt_limit(self):
        plan = self.plan()
        got = podcast.turn_prompt(plan, plan['clips'][1])
        self.assertLessEqual(len(got), 2000)
        self.assertIn(plan['clips'][1]['turns'][0]['text'], got)

    # ------------------------------------------------------------------
    # l12_8 — speech_share
    # ------------------------------------------------------------------
    def test_l12_8_speech_share(self):
        norm = self.turns()
        got = podcast.split_clips(norm, 'seedance_2_0', 'natural')
        self.assertTrue(all(c['speech_seconds'] <= 13 for c in got))

    # ------------------------------------------------------------------
    # l12_10 — inventory
    # ------------------------------------------------------------------
    def test_l12_10_inventory(self):
        plan = self.plan()
        got = podcast.asset_prompts(plan)
        for key in ('cam_A', 'cam_B', 'master', 'location'):
            self.assertIn(key, got)

    # ------------------------------------------------------------------
    # l12_11 — human_look
    # ------------------------------------------------------------------
    def test_l12_11_human_look(self):
        got = podcast_request.load_assets(str(self.assets_path))
        self.assertIn('cam_A', got.get('assets', {}))
        # empty evidence → ValueError
        data = json.loads(self.assets_path.read_text(encoding='utf-8'))
        data['assets']['cam_A']['decision']['evidence'] = ''
        self.assets_path.write_text(json.dumps(data), encoding='utf-8')
        with self.assertRaises(ValueError):
            podcast_request.load_assets(str(self.assets_path))

    # ------------------------------------------------------------------
    # l12_13 — clean_room
    # ------------------------------------------------------------------
    def test_l12_13_clean_room(self):
        plan = self.plan()
        got = podcast.asset_prompts(plan)['location']
        self.assertIn('No people in the frame', got)

    # ------------------------------------------------------------------
    # l12_14 — master_frame
    # ------------------------------------------------------------------
    def test_l12_14_master_frame(self):
        plan = self.plan()
        got = podcast.asset_prompts(plan)['master']
        self.assertIn('opposite each other', got)

    # ------------------------------------------------------------------
    # l12_15 — camera_frames
    # ------------------------------------------------------------------
    def test_l12_15_camera_frames(self):
        plan = self.plan()
        got = podcast.asset_prompts(plan)
        self.assertIn('three-quarter', got['cam_A'])
        self.assertIn('three-quarter', got['cam_B'])

    # ------------------------------------------------------------------
    # l12_16 — one_ratio
    # ------------------------------------------------------------------
    def test_l12_16_one_ratio(self):
        plan = self.plan()
        got = podcast.run_checks(plan)
        checks = {c['name']: c for c in got}
        self.assertTrue(checks['same_ratio']['ok'])

    # ------------------------------------------------------------------
    # l12_17 — camera_plan
    # ------------------------------------------------------------------
    def test_l12_17_camera_plan(self):
        # series mode: A turns → CAM2 (except first → CAM1), B → CAM3, last hold CAM1
        lines = [
            ('A', 'Hello everyone welcome', 'body'),
            ('B', 'Thanks for having me', 'body'),
            ('A', 'We have a great topic', 'body'),
            ('B', 'I agree completely', 'body'),
        ]
        texts = [t for _, t, _ in lines]
        got = podcast.build_plan(dict(
            format='podcast', setting='warm_studio', model='seedance_2_0',
            ratio='9:16', direction='SP', production='series',
            people=dict(
                A=dict(look='a man of about 58 with short gray hair and a navy sweater'),
                B=dict(look='a woman of about 62 with short silver hair and glasses'),
            ),
            turns=[dict(speaker=s, text=t, role=r) for s, t, r in lines],
            copy_approval=dict(reviewer='max', evidence='слова Max',
                               copy=dict(story=texts), sha256=digest(dict(story=texts))),
        ))
        self.assertGreater(len(got['clips']), 0)
        clips = got['clips']
        for clip in clips:
            segs = clip['segments']
            # Last segment must be hold CAM1
            self.assertEqual(segs[-1]['kind'], 'hold')
            self.assertEqual(segs[-1]['cam'], 'CAM1')
            for seg in segs[:-1]:  # line segments
                if clip['number'] == 1 and seg == segs[0]:
                    # First clip first segment is CAM1
                    self.assertEqual(seg['cam'], 'CAM1')
                else:
                    if seg['speaker'] == 'A':
                        self.assertEqual(seg['cam'], 'CAM2')
                    else:
                        self.assertEqual(seg['cam'], 'CAM3')

    # ------------------------------------------------------------------
    # l12_20 — chain
    # ------------------------------------------------------------------
    def test_l12_20_chain(self):
        # series with 4+ replicas so we get >1 clip
        lines = [
            ('A', 'Hello everyone welcome to our show today', 'body'),
            ('B', 'Thanks for having me I am excited to be here', 'body'),
            ('A', 'We have a lot of interesting topics to cover', 'body'),
            ('B', 'Absolutely I have been looking forward to this discussion', 'body'),
        ]
        texts = [t for _, t, _ in lines]
        got = podcast.build_plan(dict(
            format='podcast', setting='warm_studio', model='seedance_2_0',
            ratio='9:16', direction='SP', production='series',
            people=dict(
                A=dict(look='a man of about 58 with short gray hair and a navy sweater'),
                B=dict(look='a woman of about 62 with short silver hair and glasses'),
            ),
            turns=[dict(speaker=s, text=t, role=r) for s, t, r in lines],
            copy_approval=dict(reviewer='max', evidence='слова Max',
                               copy=dict(story=texts), sha256=digest(dict(story=texts))),
        ))
        self.assertEqual(got['clips'][0]['first_frame'], 'master')
        for cl in got['clips'][1:]:
            self.assertEqual(cl['first_frame'], 'previous_last_frame')

    # ------------------------------------------------------------------
    # l12_22 — output
    # ------------------------------------------------------------------
    def test_l12_22_output(self):
        plan = self.plan()
        got = podcast.render_md(plan)
        self.assertIn('“Why do the spam calls never stop?”', got)
        self.assertIn('знаков', got)

    # ------------------------------------------------------------------
    # l12_23 — prompt_parts
    # ------------------------------------------------------------------
    def test_l12_23_prompt_parts(self):
        plan = self.plan()
        got = podcast.turn_prompt(plan, plan['clips'][0])
        self.assertIn('exact first frame', got)
        self.assertIn('Speech starts at 0:00', got)
        self.assertIn('Single continuous take', got)
        self.assertIn('no dropped or repeated words', got)

    # ------------------------------------------------------------------
    # l12_24 — checks
    # ------------------------------------------------------------------
    def test_l12_24_checks(self):
        plan = self.plan()
        got = podcast.run_checks(plan)
        names = {c['name'] for c in got}
        self.assertTrue(all(c['ok'] for c in got))
        for expected in ('speech_fits', 'one_speaker_per_line', 'listener_reacts',
                         'no_repeats', 'prompts_within_limit'):
            self.assertIn(expected, names)

    # ------------------------------------------------------------------
    # l12_25 — negatives
    # ------------------------------------------------------------------
    def test_l12_25_negatives(self):
        plan = self.plan()
        got = podcast.turn_prompt(plan, plan['clips'][0])
        self.assertIn('no extra people', got)
        self.assertIn('no subtitles or logos', got)

    # ------------------------------------------------------------------
    # l12_26 — stage_format
    # ------------------------------------------------------------------
    def test_l12_26_stage_format(self):
        texts = ['Hello everyone welcome to my talk']
        got = podcast.build_plan(dict(
            format='stage', setting='conference',
            model='kling3_0', ratio='9:16', production='turns',
            people=dict(A=dict(look='a man of about 30 with short brown hair and a black suit on stage')),
            turns=[dict(speaker='A', text='Hello everyone welcome to my talk', role='hook')],
            copy_approval=dict(reviewer='max', evidence='слова Max',
                               copy=dict(story=texts), sha256=digest(dict(story=texts))),
        ))
        self.assertEqual(got['summary']['speakers'], 1)
        prompt = got['clips'][0]['prompt']
        self.assertNotIn('listens', prompt.lower())

    # ------------------------------------------------------------------
    # l12_27 — talk_show_format
    # ------------------------------------------------------------------
    def test_l12_27_talk_show_format(self):
        texts = ['Welcome to our show', 'Thank you for inviting me']
        got = podcast.build_plan(dict(
            format='talk_show', setting='night_city',
            model='kling3_0', ratio='9:16', production='turns',
            people=dict(
                A=dict(look='a woman of about 35 with long blond hair and a white blouse'),
                B=dict(look='a man of about 40 with short dark hair and a blue suit'),
            ),
            turns=[
                dict(speaker='A', text='Welcome to our show', role='hook'),
                dict(speaker='B', text='Thank you for inviting me', role='body'),
            ],
            copy_approval=dict(reviewer='max', evidence='слова Max',
                               copy=dict(story=texts), sha256=digest(dict(story=texts))),
        ))
        master = got['assets']['master']
        self.assertIn('armchair', master)

    # ------------------------------------------------------------------
    # l12_28 — honesty
    # ------------------------------------------------------------------
    def test_l12_28_honesty(self):
        # turns with "I tried it and saved money" → non-empty findings
        turns_with_claim = [
            dict(speaker='A', text='I tried it and saved money', role='body', n=1),
        ]
        got = podcast.dialogue_findings(turns_with_claim)
        self.assertTrue(len(got) > 0)
        # normal turn → empty
        turns_normal = [
            dict(speaker='B', text='Where do people start', role='body', n=1),
        ]
        got2 = podcast.dialogue_findings(turns_normal)
        self.assertEqual(len(got2), 0)

    # ------------------------------------------------------------------
    # l12_29 — lint_script
    # ------------------------------------------------------------------
    def test_l12_29_lint_script(self):
        # Normal plan → empty
        plan = self.plan()
        got = podcast_request.lint_script(plan)
        self.assertEqual(len(got), 0)
        # Plan with "Your number is on sites that sell it." as body → non-empty
        lint_lines = [
            ('A', 'Why do the spam calls never stop?', 'hook'),
            ('B', 'Your number is on sites that sell it.', 'body'),
        ]
        lint_brief = dict(
            format='podcast', setting='warm_studio', model='kling3_0',
            ratio='9:16', direction='SP', production='turns',
            people=dict(
                A=dict(look='a man of about 58 with short gray hair and a navy sweater'),
                B=dict(look='a woman of about 62 with short silver hair and glasses'),
            ),
            turns=[dict(speaker=s, text=t, role=r) for s, t, r in lint_lines],
            copy_approval=approved([t for _, t, _ in lint_lines]),
        )
        lint_plan = podcast.build_plan(lint_brief)
        got2 = podcast_request.lint_script(lint_plan)
        self.assertTrue(len(got2) > 0)

    # ------------------------------------------------------------------
    # l12_30 — money_gate
    # ------------------------------------------------------------------
    def test_l12_30_money_gate(self):
        plan = self.plan()
        out = self.dir / 'out'
        state = self.dir / 'state'
        got = podcast_request.package(plan, str(self.assets_path), str(out), str(state))
        self.assertFalse(got['automatic_spend'])
        for clip in got['clips']:
            self.assertEqual(clip['status'], 'quote_required')
        # Without approval → ValueError
        plan_no_approval = podcast.build_plan(brief(copy_approval=None))
        with self.assertRaises(ValueError):
            podcast_request.package(plan_no_approval, str(self.assets_path), str(out), str(state))

    # ------------------------------------------------------------------
    # l12_31 — voices
    # ------------------------------------------------------------------
    def test_l12_31_voices(self):
        plan = self.plan()
        out = self.dir / 'voices_out'
        calls = []

        def fake_tts(req, out_dir):
            calls.append(req)
            for line in req['lines']:
                idx = line['i']
                mp3 = Path(out_dir) / f'{idx:02d}.mp3'
                js = Path(out_dir) / f'{idx:02d}.json'
                Path(out_dir).mkdir(parents=True, exist_ok=True)
                # fake mp3 (just an ID3 header)
                mp3.write_bytes(b'ID3\x03\x00' + b'\x00' * 10)
                wdata = [{'t': 0.1, 'd': 0.4, 'w': 'Hello'},
                         {'t': 0.6, 'd': 0.4, 'w': 'world'}]
                js.write_text(json.dumps(wdata), encoding='utf-8')

        got = podcast_assemble.voices(plan, out, tts=fake_tts)
        # One entry per replica (4 turns)
        self.assertEqual(len(got['turns']), 4)
        # Second call with same plan → TTS not invoked again (sidecar .txt exists)
        calls.clear()
        got2 = podcast_assemble.voices(plan, out, tts=fake_tts)
        self.assertEqual(len(calls), 0)

    # ------------------------------------------------------------------
    # l12_32 — cuts_on_last_word
    # ------------------------------------------------------------------
    def test_l12_32_cuts_on_last_word(self):
        plan = self.plan()
        # Build ASR words that match each clip's script text
        def make_words(text, start_time=0.0):
            """Build matching ASR words for a script text."""
            tokens = text.split()
            words = []
            t = start_time
            for token in tokens:
                dur = max(0.15, len(token) * 0.05)
                words.append({'w': token, 's': round(t, 3), 'e': round(t + dur, 3)})
                t += dur + 0.02
            return words

        # Precompute script words per clip
        clip_words = {}
        for clip in plan['clips']:
            text = clip['turns'][0]['text']
            clip_words[clip['number']] = make_words(text)

        # Write fake clip mp4 files (one per clip)
        clips_info = []
        for clip in plan['clips']:
            clip_path = self.dir / f'clip_{clip["number"]:02d}.mp4'
            # Minimal mp4 ftyp box
            clip_path.write_bytes(
                b'\x00\x00\x00\x20ftyp\x00\x00\x00\x00isom\x00\x00\x00\x01isom'
                + b'\x00\x00\x00\x08mdat' + b'\x00' * 100
            )
            clips_info.append({'number': clip['number'], 'path': str(clip_path)})

        out = self.dir / 'assemble_out'

        # Patch vif_edit.probe
        original_probe = podcast_assemble.vif_edit.probe

        def mock_probe(path):
            return {'duration': 5.0, 'video': {'width': 1080, 'height': 1920}, 'audio': True}

        podcast_assemble.vif_edit.probe = mock_probe

        # Patch vif_edit._add_source to not need ffprobe
        original_add_source = podcast_assemble.vif_edit._add_source

        def mock_add_source(tl, path, kind=None, provenance=None):
            path_str = str(Path(path).resolve())
            for sid, s in tl['sources'].items():
                if s.get('path') == path_str:
                    return sid
            sid = f'S{len(tl["sources"]) + 1}'
            tl['sources'][sid] = {
                'path': path_str,
                'kind': kind or podcast_assemble.vif_edit.kind_of(path),
                'sha256': '0' * 64,
                'bytes': Path(path).stat().st_size,
                'duration': 2.0,
                'width': 1080, 'height': 1920,
                'provenance': provenance or {},
            }
            return sid

        podcast_assemble.vif_edit._add_source = mock_add_source

        original_validate = podcast_assemble.vif_edit.validate_timeline

        def mock_validate(tl):
            return []

        podcast_assemble.vif_edit.validate_timeline = mock_validate

        try:
            def matching_asr(path):
                # Determine which clip this is based on file name
                p = Path(path)
                for cn, wlist in clip_words.items():
                    if f'clip_{cn:02d}' in p.stem:
                        return {'words': wlist}
                return {'words': []}

            clip_results = []

            def capture_render(tl, out_dir):
                nonlocal clip_results
                clip_results = [(v['in'], v['out']) for v in tl['video']]
                return {'video': str(out_dir / 'final.mp4'), 'duration': tl['duration']}

            got = podcast_assemble.assemble(plan, clips_info, out, hook='Hook',
                                            asr=matching_asr, render=capture_render)
            # First clip: last word "stop?" ends at last value
            last_word = clip_words[1][-1]
            expected_end = round(last_word['e'] + 0.25, 3)
            self.assertGreater(len(clip_results), 0)
            self.assertAlmostEqual(clip_results[0][1], expected_end, places=2)
            self.assertAlmostEqual(got['clips'][0]['out'], expected_end, places=2)
        finally:
            podcast_assemble.vif_edit.probe = original_probe
            podcast_assemble.vif_edit._add_source = original_add_source
            podcast_assemble.vif_edit.validate_timeline = original_validate


if __name__ == '__main__':
    unittest.main()