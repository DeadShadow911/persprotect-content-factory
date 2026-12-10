# -*- coding: utf-8 -*-
"""VIF slice 5: editable timeline JSON -> ffmpeg render (1080x1920 H.264 yuv420p 30 fps, AAC when there is speech) -> QA -> package.
Fixtures are synthetic (ffmpeg lavfi test patterns and tones), generated offline per test class."""
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "factory"))
import vif_edit as E  # noqa: E402
import vif_qa as Q  # noqa: E402
from production import visible_policy_version
from textcheck import compare_frame


def ff(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


WORDS = [  # fixture ASR words for a 5 s presenter cut (clip1 0-3 s, clip2 0-2 s)
    {"w": "Stop", "s": 0.10, "e": 0.40}, {"w": "blocking", "s": 0.40, "e": 0.80}, {"w": "spam", "s": 0.80, "e": 1.10}, {"w": "calls.", "s": 1.10, "e": 1.50},
    {"w": "We", "s": 1.90, "e": 2.05}, {"w": "ask", "s": 2.05, "e": 2.30}, {"w": "the", "s": 2.30, "e": 2.40}, {"w": "sites", "s": 2.40, "e": 2.80},
    {"w": "to", "s": 2.80, "e": 2.90}, {"w": "take", "s": 2.90, "e": 3.10}, {"w": "it", "s": 3.10, "e": 3.20}, {"w": "down.", "s": 3.20, "e": 3.60},
    {"w": "Take", "s": 3.90, "e": 4.10}, {"w": "the", "s": 4.10, "e": 4.20}, {"w": "free", "s": 4.20, "e": 4.45}, {"w": "check.", "s": 4.45, "e": 4.90}]
SCRIPT = {"lines": [{"beat": "hook", "text": "Stop blocking spam calls."}, {"beat": "level_line", "text": "We ask the sites to take it down."},
                    {"beat": "cta", "text": "Take the free check."}], "spoken": "Stop blocking spam calls. We ask the sites to take it down. Take the free check."}


class Fixtures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = cls.d = Path(cls.tmp.name)
        ff("-f", "lavfi", "-i", "testsrc2=s=540x960:r=30:d=3", "-f", "lavfi", "-i", "sine=f=440:d=3:sample_rate=44100", "-shortest",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(d / "clip1.mp4"))
        ff("-f", "lavfi", "-i", "color=c=red:s=1076x1926:r=30:d=2", "-f", "lavfi", "-i", "sine=f=660:d=2:sample_rate=44100", "-shortest",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(d / "clip2.mp4"))
        ff("-f", "lavfi", "-i", "testsrc=s=1024x1024:d=1", "-frames:v", "1", str(d / "square.png"))
        ff("-f", "lavfi", "-i", "color=c=blue:s=720x1280:d=1", "-frames:v", "1", str(d / "tall.png"))
        ff("-f", "lavfi", "-i", "sine=f=300:d=6:sample_rate=48000", str(d / "voice.wav"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()


class TimelineTests(Fixtures):
    def _talking(self, out):
        return E.build_timeline("talking_presenter", {
            "id": "T1", "title": "talking test", "script": SCRIPT, "labels": ["Actor portrayal · AI-generated"], "words": WORDS,
            "clips": [{"path": str(self.d / "clip1.mp4"), "in": 0, "out": 3}, {"path": str(self.d / "clip2.mp4"), "in": 0, "out": 2}],
            "hook": "STOP BLOCKING SPAM CALLS", "cta": "Take the free check"}, out)

    def test_validate_catches_bad_timelines(self):
        t = self._talking(self.d / "v1")
        self.assertEqual(E.validate_timeline(t), [])
        bad = json.loads(json.dumps(t))
        bad["video"][0]["out"] = bad["video"][0]["in"]
        bad["overlays"].append({"text": "x", "start": 0, "end": 99, "style": "hook"})
        bad["overlays"].append({"text": "y", "start": 0, "end": 1, "style": "nope"})
        bad["sources"]["ghost"] = {"path": str(self.d / "missing.mp4"), "kind": "video"}
        problems = " | ".join(E.validate_timeline(bad))
        for needle in ("out", "99", "nope", "missing.mp4"):
            self.assertIn(needle, problems)

    def test_talking_presenter_structure(self):
        t = self._talking(self.d / "v2")
        self.assertAlmostEqual(t["duration"], 5.0, places=2)
        self.assertEqual([s["name"] for s in t["sections"]], ["hook", "body", "cta"])
        hook = t["sections"][0]
        self.assertAlmostEqual(hook["end"], 1.5, delta=0.35)
        self.assertTrue(all(len(c["text"].split()) <= 4 for c in t["captions"]["cues"]))
        self.assertEqual(" ".join(c["text"] for c in t["captions"]["cues"]).replace(".", ""), " ".join(w["w"] for w in WORDS).replace(".", ""))
        styles = {o["style"] for o in t["overlays"]}
        self.assertTrue({"hook", "label", "cta"} <= styles)
        self.assertEqual(len(t["audio"]), 2, "presenter audio comes from the clips themselves")

    def test_render_and_qa_talking(self):
        out = self.d / "v3"
        t = self._talking(out)
        res = E.render(t, out)
        self.assertTrue(Path(res["video"]).exists())
        qa = Q.qa_video(res["video"], t, asr_words=WORDS)
        self.assertTrue(qa["pass"], json.dumps([c for c in qa["checks"] if not c["ok"]], indent=1))
        names = {c["name"] for c in qa["checks"]}
        for n in ("codec_h264", "pix_fmt_yuv420p", "size_1080x1920", "fps_30", "duration", "audio_aac", "full_decode", "cuts_visible",
                  "captions_match_speech", "script_match_speech", "no_black_frames"):
            self.assertIn(n, names)
        self.assertTrue(Path(qa["contact_sheet"]).exists())
        ass = (out / "timeline.ass").read_text(encoding="utf-8")
        self.assertIn("Style: hook,Arial", ass)
        self.assertIn("STOP BLOCKING SPAM CALLS", ass)

    def test_montage_images_blur_fill_and_jump_cut_audio(self):
        out = self.d / "v4"
        t = E.build_timeline("montage", {
            "id": "M1", "title": "montage", "script": SCRIPT, "labels": [], "words": WORDS,
            "voice": [{"path": str(self.d / "voice.wav"), "in": 0, "out": 2.5}, {"path": str(self.d / "voice.wav"), "in": 3.5, "out": 6.0}],
            "stills": [str(self.d / "square.png"), str(self.d / "tall.png")], "hook": "STOP BLOCKING SPAM CALLS", "cta": "Take the free check"}, out)
        self.assertAlmostEqual(t["duration"], 5.0, places=2)
        self.assertEqual(t["video"][0]["fit"], "blur_fill")
        self.assertTrue(any(v.get("motion") for v in t["video"]))
        res = E.render(t, out)
        qa = Q.qa_video(res["video"], t, asr_words=WORDS)
        self.assertTrue(qa["pass"], json.dumps([c for c in qa["checks"] if not c["ok"]], indent=1))

    def test_text_motion_silent_has_no_audio_stream(self):
        out = self.d / "v5"
        t = E.build_timeline("text_motion", {"id": "X1", "title": "cards", "script": SCRIPT, "labels": [], "duration": 6,
                                             "hook": "STOP BLOCKING SPAM CALLS", "cta": "Take the free check"}, out)
        res = E.render(t, out)
        qa = Q.qa_video(res["video"], t)
        self.assertTrue(qa["pass"], json.dumps([c for c in qa["checks"] if not c["ok"]], indent=1))
        self.assertNotIn("audio", Q.probe(res["video"]))
        self.assertIn("no_audio_expected", {c["name"] for c in qa["checks"]})

    def test_chat_template_bubbles(self):
        out = self.d / "v6"
        script = {"lines": [{"beat": "hook", "text": "Another one of those calls?"},
                            {"beat": "chat", "speaker": "in", "text": "Did you get another one of those calls today?"},
                            {"beat": "chat", "speaker": "out", "text": "Three before lunch. Blocking does nothing."},
                            {"beat": "level_line", "text": "We ask the sites that sell your number to take it down."},
                            {"beat": "cta", "text": "Take the free check."}], "spoken": ""}
        t = E.build_timeline("chat", {"id": "C1", "title": "chat", "script": script, "labels": ["Dramatization"], "backdrop": str(self.d / "square.png"),
                                      "hook": "Another one of those calls?", "cta": "Take the free check", "duration": 10}, out)
        bubbles = [o for o in t["overlays"] if o["style"] in ("chat_in", "chat_out")]
        self.assertEqual(len(bubbles), 2)
        self.assertLess(bubbles[0]["start"], bubbles[1]["start"])
        res = E.render(t, out)
        qa = Q.qa_video(res["video"], t)
        self.assertTrue(qa["pass"], json.dumps([c for c in qa["checks"] if not c["ok"]], indent=1))

    def test_edit_json_then_rerender(self):
        out = self.d / "v7"
        t = self._talking(out)
        E.render(t, out)
        tl = json.loads((out / "timeline.json").read_text(encoding="utf-8"))
        hook = next(o for o in tl["overlays"] if o["style"] == "hook")
        hook["text"] = "EDITED HOOK LINE"
        tl["styles"]["hook"]["size"] = 91
        (out / "timeline.json").write_text(json.dumps(tl), encoding="utf-8")
        res = E.render(E.load_timeline(out / "timeline.json"), out)
        ass = (out / "timeline.ass").read_text(encoding="utf-8")
        self.assertIn("EDITED HOOK LINE", ass)
        self.assertIn("Style: hook,Arial,91", ass)
        self.assertTrue(Q.qa_video(res["video"], tl, asr_words=WORDS)["pass"])


class TextChecks(unittest.TestCase):
    def test_captions_from_words(self):
        'L2.15'
        cues = E.captions_from_words(WORDS, max_words=4, max_chars=26)
        self.assertTrue(all(len(c["text"].split()) <= 4 and len(c["text"]) <= 26 for c in cues))
        self.assertTrue(all(c["end"] > c["start"] for c in cues))
        self.assertEqual(cues[0]["text"], "Stop blocking spam calls.")
        self.assertTrue(all(a["end"] <= b["start"] + 1e-6 for a, b in zip(cues, cues[1:])))

    def test_wer_normalization_and_homophones(self):
        self.assertEqual(Q.wer("Re-checked every 30 days.", "rechecked every thirty days"), 0.0)
        r = Q.compare_text("PersProtect sends removal requests.", "Purse Protect sends removal requests", homophones=Q.HOMOPHONES)
        self.assertEqual(r["wer"], 0.0)
        self.assertTrue(r["homophones_used"])
        self.assertGreater(Q.wer("take the free check", "take a paid plan"), 0.4)

    def test_brand_heard_as_one_token_keeps_script_spelling(self):
        self.assertEqual(Q.compare_text("PersProtect sends requests.", "PerseProtect sends requests")["wer"], 0.0)
        words = [{"w": "PerseProtect", "s": 0.0, "e": 0.6}, {"w": "sends", "s": 0.6, "e": 0.9}]
        al = E.align_script("PersProtect sends", words, Q.HOMOPHONES)
        self.assertEqual([w["w"] for w in al["words"]], ["PersProtect", "sends"])
        self.assertEqual(al["mismatches"], [])

    def test_hyphenated_word_split_by_asr_keeps_script_spelling(self):
        # review 03.10: ASR heard "opt-out" as "opt" + "-out"; the burned-in captions showed "opt -out"
        words = [{"w": "no", "s": 0.0, "e": 0.2}, {"w": "opt", "s": 0.2, "e": 0.4}, {"w": "-out", "s": 0.4, "e": 0.6},
                 {"w": "forms.", "s": 0.6, "e": 0.9}]
        al = E.align_script("No opt-out forms.", words, Q.HOMOPHONES)
        self.assertEqual([w["w"] for w in al["words"]], ["No", "opt-out", "forms."])
        self.assertEqual((al["words"][1]["s"], al["words"][1]["e"]), (0.2, 0.6))
        self.assertEqual(al["mismatches"], [])
        self.assertEqual(E.captions_from_words(al["words"])[0]["text"], "No opt-out forms.")
        # a real wording difference is still kept as spoken and reported
        al2 = E.align_script("No opt-out forms.", [dict(w, w="paper") if w["w"] == "opt" else w for w in words], Q.HOMOPHONES)
        self.assertTrue(al2["mismatches"])

    def test_caption_agreement_detects_drift(self):
        cues = E.captions_from_words(WORDS)
        self.assertGreaterEqual(Q.caption_agreement(cues, WORDS)["ratio"], 0.95)
        shifted = [dict(c, start=c["start"] + 1.5, end=c["end"] + 1.5) for c in cues]
        self.assertLess(Q.caption_agreement(shifted, WORDS)["ratio"], 0.6)


class PackageTests(Fixtures):
    def test_package_zip_manifest_gallery(self):
        out = self.d / "p1"
        t = E.build_timeline("text_motion", {"id": "P1", "title": "cards", "script": SCRIPT, "labels": [], "duration": 5,
                                             "hook": "STOP BLOCKING SPAM CALLS", "cta": "Take the free check",
                                             "rehearsal": True, "disclosure": "LOCAL EDITING REHEARSAL - not a generated video"}, out)
        res = E.render(t, out)
        qa = Q.qa_video(res["video"], t)
        # Legacy technical QA does not run OCR. Supply explicit synthetic transcripts
        # for this packaging test, with one record per authored overlay/caption.
        qa['text_check'] = dict(status='PASS', visible_policy_version=visible_policy_version(),
                               overlays=[compare_frame(o['text'], [o['text'].replace('\\N', ' ')])
                                         for o in t['overlays'] + t['captions']['cues']])
        Q.save_qa(qa, out)
        # `vif.py qa` always binds the checked video/timeline hashes (vif.py:main → bind_qa); package now
        # refuses QA without them as stale (BRIEF-29 C5), so mirror the real CLI path here.
        from vif_assemble import bind_qa
        bind_qa(out)
        pkg = E.package([out], self.d / "pkg", title="test package", statics=[self.d / "tall.png"])
        man = json.loads(Path(pkg["manifest"]).read_text(encoding="utf-8"))
        v = man["videos"][0]
        self.assertTrue(v["rehearsal"])
        self.assertIn("REHEARSAL", v["disclosure"])
        self.assertEqual(len(v["sha256"]), 64)
        self.assertTrue(v["qa_pass"])
        with zipfile.ZipFile(pkg["zip"]) as z:
            names = z.namelist()
        self.assertTrue(any(n.endswith(".mp4") for n in names))
        self.assertTrue(any(n.endswith("timeline.json") for n in names))
        self.assertTrue(any(n.endswith("qa.json") for n in names))
        self.assertTrue(any(n.endswith("tall.png") for n in names))
        html = Path(pkg["gallery"]).read_text(encoding="utf-8")
        self.assertIn("<video", html)
        self.assertIn("REHEARSAL", html)


if __name__ == "__main__":
    unittest.main()
