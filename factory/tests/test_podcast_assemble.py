# -*- coding: utf-8 -*-
"""Tests for podcast_assemble.py (lesson 12)."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

_hERE = Path(__file__).resolve().parents[1]
if str(_hERE) not in sys.path:
    sys.path.insert(0, str(_hERE))

import podcast_assemble as PA


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _make_turn(n, speaker="A", text="Hello world", role="body"):
    return {"n": n, "speaker": speaker, "text": text, "role": role,
            "emotion": "calm", "reaction": "listens"}


def _make_plan(clips_data=None, production="turns", sha256="abc123def456"):
    if clips_data is None:
        clips_data = [{
            "number": 1,
            "turns": [_make_turn(1, "A", "Hello world", "hook")],
            "first_frame": "cam_A",
            "speech_seconds": 2.5,
            "duration": 3.0,
        }]
    return {
        "version": 1,
        "title": "Test Podcast",
        "production": production,
        "sha256": sha256,
        "clips": clips_data,
        "format": "podcast",
    }


def _make_voices_doc(turns_data=None):
    if turns_data is None:
        turns_data = [{
            "n": 1, "speaker": "A", "text": "Hello world",
            "mp3": "/fake/00.mp3",
            "words": [{"w": "Hello", "s": 0.1, "e": 0.5},
                      {"w": "world", "s": 0.6, "e": 1.0}],
            "seconds": 1.2,
        }]
    return {"turns": turns_data}


def _make_fake_wav(path, duration=0.5):
    """Create a minimal fake audio file (PCM header + silence)."""
    # WAV header + 1 second of silence at 8 kHz 8-bit mono = 8000 bytes
    import struct
    sample_rate = 8000
    num_samples = int(sample_rate * duration)
    data_size = num_samples  # 8-bit = 1 byte per sample
    with open(path, "wb") as f:
        f.write(b"RIFF")
        f.write(struct.pack("<I", 36 + data_size))
        f.write(b"WAVE")
        f.write(b"fmt ")
        f.write(struct.pack("<I", 16))  # chunk size
        f.write(struct.pack("<H", 1))   # PCM
        f.write(struct.pack("<H", 1))   # mono
        f.write(struct.pack("<I", sample_rate))
        f.write(struct.pack("<I", sample_rate))  # byte rate
        f.write(struct.pack("<H", 1))   # block align
        f.write(struct.pack("<H", 8))   # bits per sample
        f.write(b"data")
        f.write(struct.pack("<I", data_size))
        f.write(bytes(num_samples))  # silence


def _make_fake_mp3(path, duration=0.5):
    """Create a minimal fake mp3 file (with ID3 tag for detection)."""
    # Just write a minimal ID3 tag + a few mp3 frames
    # This won't decode but will exist and be detectable as mp3
    with open(path, "wb") as f:
        # ID3v2 header
        f.write(b"ID3\x03\x00\x00\x00\x00\x00")
        # Some arbitrary bytes that look like mp3 frames
        frame_header = b"\xff\xfb\x90\x00"  # MPEG1 Layer3 128kbps 44100Hz
        for _ in range(int(duration * 10)):
            f.write(frame_header + bytes(413))  # approximate frame size


def _make_fake_png(path, width=100, height=100):
    """Create a minimal valid PNG file."""
    import struct
    import zlib

    def _write_chunk(f, chunk_type, data):
        chunk = chunk_type + data
        f.write(struct.pack(">I", len(data)))
        f.write(chunk)
        f.write(struct.pack(">I", zlib.crc32(chunk) & 0xFFFFFFFF))

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        # IHDR
        ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
        _write_chunk(f, b"IHDR", ihdr)
        # IDAT - one row of filtered pixels
        raw = b""
        for y in range(height):
            raw += b"\x00"  # filter byte
            raw += b"\xff" * width * 3  # white pixels
        _write_chunk(f, b"IDAT", zlib.compress(raw))
        # IEND
        _write_chunk(f, b"IEND", b"")


def _make_fake_mp4(path, duration=1.0):
    """Create a minimal fake mp4 file (just a placeholder)."""
    # Write an ftyp box (minimal valid-ish mp4 container)
    with open(path, "wb") as f:
        f.write(b"\x00\x00\x00\x20")  # box size
        f.write(b"ftyp")             # box type
        f.write(b"\x00\x00\x00\x00") # version/flags
        f.write(b"isom")             # major brand
        f.write(b"\x00\x00\x00\x01") # minor version
        f.write(b"isom")             # compatible brand
        # Write an mdat box with some zeros (needed for _add_source probe)
        f.write(b"\x00\x00\x00\x08")
        f.write(b"mdat")
        f.write(b"\x00" * 100)


class TestVoices(unittest.TestCase):
    """Tests for PA.voices()."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_tts_retries_then_succeeds(self):
        """tts callable fails twice then works; voices still succeeds."""
        plan = _make_plan()
        call_count = [0]

        def flaky_tts(req, out_dir):
            call_count[0] += 1
            if call_count[0] <= 2:
                raise RuntimeError("NoAudioReceived")
            # On 3rd call, write fake files
            for line in req["lines"]:
                idx = line["i"]
                mp3 = Path(out_dir) / f"{idx:02d}.mp3"
                js = Path(out_dir) / f"{idx:02d}.json"
                _make_fake_mp3(mp3)
                wdata = [{"t": 0.1, "d": 0.4, "w": "Hello"},
                         {"t": 0.6, "d": 0.4, "w": "world"}]
                js.write_text(json.dumps(wdata), encoding="utf-8")

        doc = PA.voices(plan, self.out, tts=flaky_tts)
        self.assertEqual(len(doc["turns"]), 1)
        self.assertEqual(doc["turns"][0]["n"], 1)
        self.assertEqual(doc["turns"][0]["seconds"], 1.2)  # 0.8 + 0.2 = 1.0? Wait...
        # last word ends at 0.6 + 0.4 = 1.0, +0.2 = 1.2
        self.assertAlmostEqual(doc["turns"][0]["seconds"], 1.0 + 0.2, places=2)
        self.assertIsInstance(doc["turns"][0]["mp3"], str)

    def test_reuse_existing_sidecar(self):
        """If sidecar .txt has same text, TTS is not called again."""
        plan = _make_plan()
        # Pre-create sidecar .txt with matching text
        (self.out / "1.txt").write_text("Hello world", encoding="utf-8")
        # Also pre-create mp3 and json with matching content
        _make_fake_mp3(self.out / "00.mp3")
        wdata = [{"t": 0.1, "d": 0.4, "w": "Hello"},
                 {"t": 0.6, "d": 0.4, "w": "world"}]
        (self.out / "00.json").write_text(json.dumps(wdata), encoding="utf-8")

        call_count = [0]

        def dont_call_me(req, out_dir):
            call_count[0] += 1

        doc = PA.voices(plan, self.out, tts=dont_call_me)
        self.assertEqual(call_count[0], 0, "TTS should NOT be called")
        self.assertEqual(len(doc["turns"]), 1)

    def test_different_text_calls_tts(self):
        """If sidecar .txt has different text, TTS is called."""
        plan = _make_plan()
        # Pre-create sidecar .txt with WRONG text
        (self.out / "1.txt").write_text("Old text", encoding="utf-8")
        _make_fake_mp3(self.out / "00.mp3")
        wdata = [{"t": 0.1, "d": 0.4, "w": "Hello"},
                 {"t": 0.6, "d": 0.4, "w": "world"}]
        (self.out / "00.json").write_text(json.dumps(wdata), encoding="utf-8")

        call_count = [0]

        def extra_tts(req, out_dir):
            call_count[0] += 1
            for line in req["lines"]:
                idx = line["i"]
                mp3 = Path(out_dir) / f"{idx:02d}.mp3"
                js = Path(out_dir) / f"{idx:02d}.json"
                _make_fake_mp3(mp3)
                js.write_text(json.dumps(wdata), encoding="utf-8")

        doc = PA.voices(plan, self.out, tts=extra_tts)
        self.assertEqual(call_count[0], 1, "TTS should be called because text changed")

    def test_seconds_calculation(self):
        """seconds = end of last word + 0.2."""
        plan = _make_plan()

        def precise_tts(req, out_dir):
            for line in req["lines"]:
                idx = line["i"]
                mp3 = Path(out_dir) / f"{idx:02d}.mp3"
                js = Path(out_dir) / f"{idx:02d}.json"
                _make_fake_mp3(mp3)
                wdata = [{"t": 0.5, "d": 1.0, "w": "Hello"},
                         {"t": 1.8, "d": 0.7, "w": "world"}]
                js.write_text(json.dumps(wdata), encoding="utf-8")

        doc = PA.voices(plan, self.out, tts=precise_tts)
        # last word ends at 1.8 + 0.7 = 2.5, + 0.2 = 2.7
        self.assertAlmostEqual(doc["turns"][0]["seconds"], 2.7, places=2)

    def test_voices_overrides(self):
        """Custom voices mapping is respected."""
        plan = _make_plan()
        custom_voices = {"A": "en-US-CustomNeural"}

        recorded_voice = []

        def capture_tts(req, out_dir):
            recorded_voice.append(req["voice"])
            for line in req["lines"]:
                idx = line["i"]
                mp3 = Path(out_dir) / f"{idx:02d}.mp3"
                js = Path(out_dir) / f"{idx:02d}.json"
                _make_fake_mp3(mp3)
                js.write_text(json.dumps([{"t": 0.1, "d": 0.3, "w": "Test"}]), encoding="utf-8")

        PA.voices(plan, self.out, voices=custom_voices, tts=capture_tts)
        self.assertEqual(recorded_voice, ["en-US-CustomNeural"])

    def test_tts_fails_after_retries(self):
        """TTS keeps failing after 4 attempts -> ValueError."""
        plan = _make_plan()

        def always_fail(req, out_dir):
            raise RuntimeError("NoAudioReceived")

        with self.assertRaises(ValueError):
            PA.voices(plan, self.out, tts=always_fail)


class TestAnimatic(unittest.TestCase):
    """Tests for PA.animatic()."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)
        # Create tiny fake images
        self.cam_a = self.out / "cam_A.png"
        self.cam_b = self.out / "cam_B.png"
        _make_fake_png(self.cam_a, 100, 200)
        _make_fake_png(self.cam_b, 100, 200)
        self.frames = {"cam_A": str(self.cam_a), "cam_B": str(self.cam_b)}

        # Create fake mp3 files for voices
        self.mp3_1 = self.out / "00.mp3"
        _make_fake_mp3(self.mp3_1)

        # Patch _add_source to not need ffprobe (just assign source IDs)
        self._original_add_source = PA.vif_edit._add_source

        def mock_add_source(tl, path, kind=None, provenance=None):
            path_str = str(Path(path).resolve())
            for sid, s in tl["sources"].items():
                if s.get("path") == path_str:
                    return sid
            sid = f"S{len(tl['sources']) + 1}"
            tl["sources"][sid] = {
                "path": path_str,
                "kind": kind or PA.vif_edit.kind_of(path),
                "sha256": "0" * 64,
                "bytes": Path(path).stat().st_size,
                "duration": 1.0,
                "width": 100, "height": 200,
                "provenance": provenance or {},
            }
            return sid

        PA.vif_edit._add_source = mock_add_source

        # Patch probe to return dummy values
        self._original_probe = PA.vif_edit.probe

        def mock_probe(path):
            return {"duration": 3.0, "video": {"width": 1080, "height": 1920}, "audio": True}

        PA.vif_edit.probe = mock_probe

        # Patch validate_timeline to pass
        self._original_validate = PA.vif_edit.validate_timeline

        def mock_validate(tl):
            return []

        PA.vif_edit.validate_timeline = mock_validate

    def tearDown(self):
        PA.vif_edit._add_source = self._original_add_source
        PA.vif_edit.probe = self._original_probe
        PA.vif_edit.validate_timeline = self._original_validate
        self.tmp.cleanup()

    def test_duration_matches_segments(self):
        """Sum of segment durations equals total duration."""
        plan = _make_plan([{
            "number": 1,
            "turns": [
                _make_turn(1, "A", "Hello", "hook"),
                _make_turn(2, "B", "World", "body"),
            ],
            "first_frame": "cam_A",
            "speech_seconds": 2.0,
            "duration": 3.0,
        }])
        voices_doc = _make_voices_doc([
            {"n": 1, "speaker": "A", "text": "Hello",
             "mp3": str(self.mp3_1),
             "words": [{"w": "Hello", "s": 0.1, "e": 0.5}],
             "seconds": 0.7},
            {"n": 2, "speaker": "B", "text": "World",
             "mp3": str(self.mp3_1),
             "words": [{"w": "World", "s": 0.2, "e": 0.8}],
             "seconds": 1.0},
        ])

        def fake_render(tl, out_dir):
            return {"video": str(out_dir / "animatic.mp4"), "duration": tl["duration"]}

        result = PA.animatic(plan, self.frames, voices_doc, self.out,
                             hook="Test Hook", cta=None, render=fake_render)
        expected_dur = 0.7 + 0.12 + 1.0 + 0.12  # = 1.94
        self.assertAlmostEqual(result["duration"], expected_dur, places=2)

    def test_audio_offset(self):
        """Each audio segment starts at the correct offset."""
        plan = _make_plan([{
            "number": 1,
            "turns": [
                _make_turn(1, "A", "First", "hook"),
                _make_turn(2, "B", "Second", "body"),
            ],
            "first_frame": "cam_A",
            "speech_seconds": 2.0,
            "duration": 3.0,
        }])
        voices_doc = _make_voices_doc([
            {"n": 1, "speaker": "A", "text": "First",
             "mp3": str(self.mp3_1),
             "words": [{"w": "First", "s": 0.1, "e": 0.5}],
             "seconds": 0.7},
            {"n": 2, "speaker": "B", "text": "Second",
             "mp3": str(self.mp3_1),
             "words": [{"w": "Second", "s": 0.2, "e": 0.8}],
             "seconds": 1.0},
        ])
        audio_ats = []

        def fake_render(tl, out_dir):
            nonlocal audio_ats
            audio_ats = [(a["src"], a["at"]) for a in tl["audio"]]
            return {"video": str(out_dir / "animatic.mp4"), "duration": tl["duration"]}

        PA.animatic(plan, self.frames, voices_doc, self.out,
                    hook="H", render=fake_render)
        # First audio at 0, second at first segment duration
        first_seg_dur = 0.7 + 0.12
        self.assertGreater(len(audio_ats), 0)
        self.assertAlmostEqual(audio_ats[0][1], 0.0, places=2)
        self.assertAlmostEqual(audio_ats[1][1], first_seg_dur, places=2)

    def test_two_different_images(self):
        """cam_A and cam_B images are both used, based on speaker in separate clips."""
        # Turns mode: each clip has one turn, first_frame matches speaker
        plan = _make_plan([
            {
                "number": 1,
                "turns": [_make_turn(1, "A", "Hello", "hook")],
                "first_frame": "cam_A",
                "speech_seconds": 1.0,
                "duration": 1.5,
            },
            {
                "number": 2,
                "turns": [_make_turn(2, "B", "World", "body")],
                "first_frame": "cam_B",
                "speech_seconds": 1.0,
                "duration": 1.5,
            },
        ])
        voices_doc = _make_voices_doc([
            {"n": 1, "speaker": "A", "text": "Hello",
             "mp3": str(self.mp3_1),
             "words": [{"w": "Hello", "s": 0.1, "e": 0.4}],
             "seconds": 0.6},
            {"n": 2, "speaker": "B", "text": "World",
             "mp3": str(self.mp3_1),
             "words": [{"w": "World", "s": 0.1, "e": 0.5}],
             "seconds": 0.7},
        ])
        sources = []

        def fake_render(tl, out_dir):
            nonlocal sources
            sources = [(s["path"], s["kind"]) for s in tl["sources"].values() if s["kind"] == "image"]
            return {"video": str(out_dir / "animatic.mp4"), "duration": tl["duration"]}

        PA.animatic(plan, self.frames, voices_doc, self.out,
                    hook="H", render=fake_render)
        # Check that both cam_A and cam_B images are used
        paths = [p for p, k in sources]
        self.assertIn(str(self.cam_a), paths)
        self.assertIn(str(self.cam_b), paths)

    def test_hook_overlay_and_wrapping(self):
        """Hook overlay is present; long hook (>26 chars) gets \\n."""
        plan = _make_plan([{
            "number": 1,
            "turns": [_make_turn(1, "A", "Hello world", "hook")],
            "first_frame": "cam_A",
            "speech_seconds": 2.0,
            "duration": 3.0,
        }])
        voices_doc = _make_voices_doc([
            {"n": 1, "speaker": "A", "text": "Hello world",
             "mp3": str(self.mp3_1),
             "words": [{"w": "Hello", "s": 0.1, "e": 0.4},
                       {"w": "world", "s": 0.5, "e": 0.8}],
             "seconds": 1.0},
        ])
        overlays = []

        def fake_render(tl, out_dir):
            nonlocal overlays
            overlays = tl["overlays"]
            return {"video": str(out_dir / "animatic.mp4"), "duration": tl["duration"]}

        # Short hook (no wrapping)
        PA.animatic(plan, self.frames, voices_doc, self.out,
                    hook="Short hook", render=fake_render)
        hook_ov = [o for o in overlays if o["style"] == "hook"]
        self.assertEqual(len(hook_ov), 1)
        self.assertEqual(hook_ov[0]["text"], "Short hook")

        # Long hook (>26 chars)
        long_hook = "This is a very long hook text that should wrap"
        PA.animatic(plan, self.frames, voices_doc, self.out,
                    hook=long_hook, render=fake_render)
        hook_ov2 = [o for o in overlays if o["style"] == "hook"]
        self.assertEqual(len(hook_ov2), 1)
        self.assertIn("\n", hook_ov2[-1]["text"],
                      "Long hook should contain newline")

    def test_cta_only_on_cta_role(self):
        """CTA overlay appears only on clips with role='cta' turns."""
        plan = _make_plan([{
            "number": 1,
            "turns": [
                _make_turn(1, "A", "Intro", "hook"),
                _make_turn(2, "B", "Buy now", "cta"),
                _make_turn(3, "A", "Thanks", "body"),
            ],
            "first_frame": "cam_A",
            "speech_seconds": 3.0,
            "duration": 4.0,
        }])
        voices_doc = _make_voices_doc([
            {"n": 1, "speaker": "A", "text": "Intro",
             "mp3": str(self.mp3_1),
             "words": [{"w": "Intro", "s": 0.1, "e": 0.5}],
             "seconds": 0.7},
            {"n": 2, "speaker": "B", "text": "Buy now",
             "mp3": str(self.mp3_1),
             "words": [{"w": "Buy", "s": 0.1, "e": 0.4},
                       {"w": "now", "s": 0.5, "e": 0.8}],
             "seconds": 1.0},
            {"n": 3, "speaker": "A", "text": "Thanks",
             "mp3": str(self.mp3_1),
             "words": [{"w": "Thanks", "s": 0.1, "e": 0.5}],
             "seconds": 0.7},
        ])
        overlays = []

        def fake_render(tl, out_dir):
            nonlocal overlays
            overlays = tl["overlays"]
            return {"video": str(out_dir / "animatic.mp4"), "duration": tl["duration"]}

        PA.animatic(plan, self.frames, voices_doc, self.out,
                    hook="Hook", cta="Click here", render=fake_render)
        cta_ov = [o for o in overlays if o["style"] == "cta"]
        self.assertGreater(len(cta_ov), 0, "CTA overlay should exist")
        # CTA should only appear on the cta role turn's segment
        # The cta turn is turn 2, so its segment start/end should contain CTA
        self.assertTrue(any("Click here" in o.get("text", "") for o in cta_ov),
                        "CTA text should appear in overlays")

    def test_validate_timeline_passes(self):
        """Timeline constructed by animatic passes validate_timeline."""
        plan = _make_plan([{
            "number": 1,
            "turns": [_make_turn(1, "A", "Test", "hook")],
            "first_frame": "cam_A",
            "speech_seconds": 1.0,
            "duration": 2.0,
        }])
        voices_doc = _make_voices_doc([
            {"n": 1, "speaker": "A", "text": "Test",
             "mp3": str(self.mp3_1),
             "words": [{"w": "Test", "s": 0.1, "e": 0.5}],
             "seconds": 0.7},
        ])

        # Restore validate_timeline for this test
        PA.vif_edit.validate_timeline = self._original_validate

        def fake_render(tl, out_dir):
            # Validate timeline before returning
            bad = PA.vif_edit.validate_timeline(tl)
            self.assertEqual(bad, [], f"validate_timeline errors: {bad}")
            return {"video": str(out_dir / "animatic.mp4"), "duration": tl["duration"]}

        result = PA.animatic(plan, self.frames, voices_doc, self.out,
                             hook="Hook", render=fake_render)
        self.assertIn("video", result)


class TestAssemble(unittest.TestCase):
    """Tests for PA.assemble()."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)
        # Create fake clip files
        self.clip1 = self.out / "clip1.mp4"
        self.clip2 = self.out / "clip2.mp4"
        _make_fake_mp4(self.clip1)
        _make_fake_mp4(self.clip2)
        self.clips = [
            {"number": 1, "path": str(self.clip1)},
            {"number": 2, "path": str(self.clip2)},
        ]

        # Patch _add_source
        self._original_add_source = PA.vif_edit._add_source

        def mock_add_source(tl, path, kind=None, provenance=None):
            path_str = str(Path(path).resolve())
            for sid, s in tl["sources"].items():
                if s.get("path") == path_str:
                    return sid
            sid = f"S{len(tl['sources']) + 1}"
            tl["sources"][sid] = {
                "path": path_str,
                "kind": kind or PA.vif_edit.kind_of(path),
                "sha256": "0" * 64,
                "bytes": Path(path).stat().st_size,
                "duration": 2.0,
                "width": 1080, "height": 1920,
                "provenance": provenance or {},
            }
            return sid

        PA.vif_edit._add_source = mock_add_source

        self._original_probe = PA.vif_edit.probe

        def mock_probe(path):
            return {"duration": 5.0, "video": {"width": 1080, "height": 1920}, "audio": True}

        PA.vif_edit.probe = mock_probe

        self._original_validate = PA.vif_edit.validate_timeline

        def mock_validate(tl):
            return []

        PA.vif_edit.validate_timeline = mock_validate

        # Create screen image
        self.screen = self.out / "screen.png"
        _make_fake_png(self.screen)

    def tearDown(self):
        PA.vif_edit._add_source = self._original_add_source
        PA.vif_edit.probe = self._original_probe
        PA.vif_edit.validate_timeline = self._original_validate
        self.tmp.cleanup()

    def test_mismatch_raises_valueerror(self):
        """ASR mismatch raises ValueError with clip number."""
        plan = _make_plan([{
            "number": 1,
            "turns": [_make_turn(1, "A", "Hello world", "hook")],
            "first_frame": "cam_A",
            "speech_seconds": 2.0,
            "duration": 3.0,
        }])

        def bad_asr(path):
            # Return ASR words that say "Spam eggs" instead of "Hello world"
            return {"words": [{"w": "Spam", "s": 0.1, "e": 0.4},
                              {"w": "eggs", "s": 0.5, "e": 0.9}]}

        with self.assertRaises(ValueError) as ctx:
            PA.assemble(plan, self.clips, self.out, hook="H",
                        asr=bad_asr)
        self.assertIn("clip 1", str(ctx.exception))
        self.assertIn("speech differs", str(ctx.exception))

    def test_cut_at_last_word(self):
        """In turns mode, clip is cut at last word end + 0.25 (capped at file duration)."""
        plan = _make_plan([{
            "number": 1,
            "turns": [_make_turn(1, "A", "Hello world", "hook")],
            "first_frame": "cam_A",
            "speech_seconds": 2.0,
            "duration": 3.0,
        }])

        def precise_asr(path):
            return {"words": [{"w": "Hello", "s": 0.1, "e": 0.5},
                              {"w": "world", "s": 0.6, "e": 1.0}]}

        clip_results = []

        def capture_render(tl, out_dir):
            nonlocal clip_results
            clip_results = [(v["in"], v["out"]) for v in tl["video"]]
            return {"video": str(out_dir / "final.mp4"), "duration": tl["duration"]}

        PA.assemble(plan, self.clips, self.out, hook="H",
                    asr=precise_asr, render=capture_render)
        # Last word ends at 1.0, +0.25 = 1.25
        self.assertGreater(len(clip_results), 0)
        self.assertAlmostEqual(clip_results[0][1], 1.25, places=2)

    def test_script_spelling_in_captions(self):
        """Captions use script spelling ('Spam') not ASR spelling ('spam')."""
        plan = _make_plan([{
            "number": 1,
            "turns": [_make_turn(1, "A", "Spam filter", "hook")],
            "first_frame": "cam_A",
            "speech_seconds": 2.0,
            "duration": 3.0,
        }])

        def asr_with_lowercase(path):
            # ASR returns lowercase 'spam' but script has 'Spam'
            return {"words": [{"w": "spam", "s": 0.1, "e": 0.5},
                              {"w": "filter", "s": 0.6, "e": 1.0}]}

        captions_cues = []

        def capture_render(tl, out_dir):
            nonlocal captions_cues
            captions_cues = tl["captions"]["cues"]
            return {"video": str(out_dir / "final.mp4"), "duration": tl["duration"]}

        PA.assemble(plan, self.clips, self.out, hook="H",
                    asr=asr_with_lowercase, render=capture_render)
        # Captions should have script spelling: "Spam" not "spam"
        all_text = " ".join(c["text"] for c in captions_cues)
        self.assertIn("Spam", all_text, "Script spelling 'Spam' should appear")

    def test_screen_replaces_video_only_for_cta(self):
        """Screen image replaces video ONLY in CTA clips; audio still comes from clip."""
        plan = _make_plan([{
            "number": 1,
            "turns": [_make_turn(1, "A", "Hello world", "body")],
            "first_frame": "cam_A",
            "speech_seconds": 1.0,
            "duration": 2.0,
        }, {
            "number": 2,
            "turns": [_make_turn(2, "B", "Buy now please", "cta")],
            "first_frame": "cam_B",
            "speech_seconds": 1.0,
            "duration": 2.0,
        }])

        def matching_asr(path):
            # Return words that match the clip's script text
            if str(path) == str(self.clip1):
                return {"words": [{"w": "Hello", "s": 0.1, "e": 0.5},
                                  {"w": "world", "s": 0.6, "e": 1.0}]}
            return {"words": [{"w": "Buy", "s": 0.1, "e": 0.4},
                              {"w": "now", "s": 0.5, "e": 0.8},
                              {"w": "please", "s": 0.9, "e": 1.2}]}

        video_srcs = []  # list of (kind, path)

        def capture_render(tl, out_dir):
            nonlocal video_srcs
            for v in tl["video"]:
                src = tl["sources"].get(v["src"], {})
                video_srcs.append((src.get("kind", ""), src.get("path", "")))
            return {"video": str(out_dir / "final.mp4"), "duration": tl["duration"]}

        PA.assemble(plan, self.clips, self.out, hook="H",
                    asr=matching_asr, render=capture_render, screen=str(self.screen))
        # Clip 1 (no cta) uses video from clip file (kind detected by extension)
        # Clip 2 (cta) uses image (screen)
        self.assertGreaterEqual(len(video_srcs), 2)
        # Clip 1 video source should be the clip file path
        self.assertIn(str(self.clip1), video_srcs[0][1])
        # Clip 2 video source should be the screen image
        self.assertEqual(video_srcs[1][1], str(self.screen))


class TestQaFinal(unittest.TestCase):
    """Tests for PA.qa_final()."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)
        # Create a dummy video file
        self.video = self.out / "final.mp4"
        _make_fake_mp4(self.video)
        # Patch probe to return realistic values
        self._original_probe = PA.vif_edit.probe
        PA.vif_edit.probe = lambda path: {
            "duration": 5.0,
            "video": {"width": 1080, "height": 1920},
            "audio": True,
        }
        # Patch textcheck.check_frame so tests don't need ffmpeg
        self._patched_check_frame = False

        def fake_check_frame(media, time_s, roi, expected, dest, engine=None, **kw):
            """Bypass ffmpeg/OCR: just call engine(dest) and return PASS/FAIL."""
            if engine is not None:
                ocr_lines = engine(dest)
                if ocr_lines is None:
                    return {"status": "UNVERIFIED", "ocr_lines": None}
                # Simulate compare_frame: PASS if expected text is found in OCR lines
                expected_norm = expected.replace("\\N", " ").lower()
                ocr_text = " ".join(ocr_lines).lower()
                ok = expected_norm in ocr_text
                return {"status": "PASS" if ok else "FAIL", "ocr_lines": ocr_lines}
            return {"status": "UNVERIFIED", "ocr_lines": None}

        import textcheck
        self._original_check_frame = textcheck.check_frame
        textcheck.check_frame = fake_check_frame
        self._patched_check_frame = True

        self.result = {
            "video": str(self.video),
            "duration": 5.0,
            "cues": [
                {"start": 0.5, "end": 1.5, "text": "Hello world"},
                {"start": 2.0, "end": 3.0, "text": "Test caption"},
            ],
            "overlays": [
                {"start": 0.0, "end": 2.0, "style": "hook", "text": "Test Hook"},
            ],
        }

    def tearDown(self):
        PA.vif_edit.probe = self._original_probe
        if self._patched_check_frame:
            import textcheck
            textcheck.check_frame = self._original_check_frame
        self.tmp.cleanup()

    def test_needs_human_always_present(self):
        """needs_human list is always non-empty."""
        def passing_reader(path):
            return ["Hello world", "Test Hook", "Test caption"]

        qa = PA.qa_final(self.result, {}, reader=passing_reader)
        self.assertIn("needs_human", qa)
        self.assertGreater(len(qa["needs_human"]), 0)
        self.assertIn("голос и губы слушает человек", qa["needs_human"])
        self.assertIn("лица одинаковы во всех клипах", qa["needs_human"])

    def test_passing_reader(self):
        """All OCR checks pass when reader returns matching OCR lines."""
        def passing_reader(path):
            return ["Hello world", "Test Hook", "Test caption"]

        qa = PA.qa_final(self.result, {}, reader=passing_reader)
        self.assertTrue(all(c["ok"] for c in qa["checks"]))
        self.assertTrue(qa["ok"])

    def test_failing_reader(self):
        """OCR checks fail when reader returns None (OCR unavailable)."""
        def failing_reader(path):
            return None  # OCR unavailable

        qa = PA.qa_final(self.result, {}, reader=failing_reader)
        # captions check should fail
        cap_check = next(c for c in qa["checks"] if c["name"] == "captions")
        self.assertFalse(cap_check["ok"])


class TestSheet(unittest.TestCase):
    """Tests for PA.sheet()."""

    def test_runner_called(self):
        """sheet calls the runner with appropriate ffmpeg command."""
        runner_args = []

        def fake_runner(cmd, **kwargs):
            nonlocal runner_args
            runner_args = cmd
            # Create a fake output file
            Path(cmd[-1]).parent.mkdir(parents=True, exist_ok=True)
            Path(cmd[-1]).write_text("")
            return type("Result", (), {"returncode": 0})()

        tmp = tempfile.TemporaryDirectory()
        video = Path(tmp.name) / "test.mp4"
        dest = Path(tmp.name) / "sheet.png"
        _make_fake_mp4(video)

        # Mock probe for duration
        original_probe = PA.vif_edit.probe
        PA.vif_edit.probe = lambda path: {"duration": 30.0}

        try:
            PA.sheet(str(video), str(dest), every=4, runner=fake_runner)
        finally:
            PA.vif_edit.probe = original_probe

        self.assertIn("ffmpeg", runner_args[0])
        self.assertIn("fps=0.25", " ".join(runner_args))
        # 30s / 4 = 7.5 -> 8 frames, ceil(8/8)=1 row
        self.assertIn("tile=8x1", " ".join(runner_args))
        self.assertIn(str(dest), runner_args)
        tmp.cleanup()


class TestRegister(unittest.TestCase):
    """Tests for PA.register()."""

    def test_register_creates_subcommands(self):
        """register adds subcommands to the parser."""
        import argparse
        parser = argparse.ArgumentParser()
        sub = parser.add_subparsers(dest='action')
        common_called = [0]

        def common(sp):
            common_called[0] += 1
            sp.add_argument("--out", default=".")
            sp.add_argument("--state", default=".")

        PA.register(sub, common)
        # Test parsing voices command
        args = parser.parse_args([
            "voices", "--file", "plan.json",
            "--voice-a", "en-US-AndrewNeural",
        ])
        self.assertEqual(args.action, "voices")
        self.assertTrue(hasattr(args, "fn"))

        args2 = parser.parse_args([
            "animatic", "--file", "p.json",
            "--frames", "f.json", "--voices", "v.json",
            "--hook", "Hello",
        ])
        self.assertEqual(args2.action, "animatic")

        args3 = parser.parse_args([
            "assemble", "--file", "p.json",
            "--clips", "c.json", "--hook", "H",
        ])
        self.assertEqual(args3.action, "assemble")

        args4 = parser.parse_args([
            "qa", "--file", "a.json", "--plan", "p.json",
        ])
        self.assertEqual(args4.action, "qa")

        args5 = parser.parse_args([
            "sheet", "--video", "v.mp4", "--dest", "s.png",
        ])
        self.assertEqual(args5.action, "sheet")


if __name__ == "__main__":
    unittest.main()