# -*- coding: utf-8 -*-
"""VIF slice 6: assemble a planned video output from its fetched stage media (media.json) -> timeline -> render -> QA.
Media are synthetic lavfi fixtures registered as if fetched; ASR is injected (fixture words), the CLI path uses local faster-whisper."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VIF = ROOT / "factory" / "vif.py"
sys.path.insert(0, str(ROOT / "factory"))
import vif_assemble as A  # noqa: E402

ENV = dict(os.environ, PYTHONIOENCODING="utf-8", FACTORY_NOW="2026-10-03T02:00:00+03:00", VIF_HF_CLI="__disabled__")


def ff(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def fake_asr_from_script(spoken, dur):
    toks = spoken.split()
    step = dur / len(toks)
    return lambda media, dest: {"words": [{"w": t, "s": round(i * step, 3), "e": round((i + 1) * step - 0.02, 3)} for i, t in enumerate(toks)]}


class AssembleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.out, self.state = t / "out", t / "state"

    def tearDown(self):
        self.tmp.cleanup()

    def _plan(self, order):
        r = subprocess.run([sys.executable, str(VIF), "order", order, "--out", str(self.out), "--state", str(self.state)],
                           capture_output=True, text=True, env=ENV, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        plan = json.loads(Path(r.stdout.split("-> ")[-1].strip()).read_text(encoding="utf-8"))
        return Path(plan["batches"][0]["dir"])

    def _fake_fetched(self, bdir, durations):
        """Mark every stage completed and register synthetic media like `fetch` would."""
        b = json.loads((bdir / "batch.json").read_text(encoding="utf-8"))
        (bdir / "media").mkdir(exist_ok=True)
        media, jobs = {}, {"batch_id": b["batch_id"], "updated": None, "attempt_seq": 0, "jobs": {}, "conflicts": [], "disputed_jobs": [], "merged_payloads": []}
        for it in b["items"]:
            p = bdir / "media" / f"{it['id']}.{ {'image': 'png', 'audio': 'mp3', 'video': 'mp4'}[it['kind']] }"
            if it["kind"] == "image":
                ff("-f", "lavfi", "-i", f"color=c={['red', 'green', 'blue', 'yellow', 'purple', 'orange'][it['index'] % 6]}:s=768x1344:d=1", "-frames:v", "1", str(p))
            elif it["kind"] == "audio":
                ff("-f", "lavfi", "-i", f"sine=f=220:d={durations['voice']}", "-c:a", "libmp3lame", str(p))
            else:
                ff("-f", "lavfi", "-i", f"testsrc2=s=720x1280:r=24:d={durations['video']}", "-f", "lavfi", "-i", f"sine=f=330:d={durations['video']}",
                   "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(p))
            jid = f"{it['index']:08x}-0000-4000-8000-000000000000"
            jobs["jobs"][str(it["index"])] = {"job_id": jid, "status": "completed", "url": f"https://cdn.example.test/{jid}", "error": None, "attempts": []}
            media[str(it["index"])] = {"index": it["index"], "id": it["id"], "output_id": it["output_id"], "stage": it["stage"], "kind": it["kind"],
                                       "job_id": jid, "path": str(p.relative_to(bdir)).replace("\\", "/"), "sha256": "x", "probe": {}}
        (bdir / "jobs.json").write_text(json.dumps(jobs), encoding="utf-8")
        (bdir / "media.json").write_text(json.dumps(media), encoding="utf-8")
        return b

    def test_talking_presenter_from_fetched_stages(self):
        bdir = self._plan("video 1 recipe=ugc_talking_presenter duration=10")
        self._fake_fetched(bdir, {"voice": 6, "video": 6})
        out = json.loads((bdir / "outputs.json").read_text(encoding="utf-8"))[0]
        rep = A.assemble(bdir, out["id"], asr=fake_asr_from_script(out["script"]["spoken"], 6.0))
        self.assertTrue(rep["qa"]["pass"], [c for c in rep["qa"]["checks"] if not c["ok"]])
        tl = json.loads((Path(rep["render_dir"]) / "timeline.json").read_text(encoding="utf-8"))
        self.assertFalse(tl["rehearsal"])
        self.assertEqual(tl["template"], "talking_presenter")
        self.assertTrue(tl["captions"]["cues"])
        prov = [s["provenance"] for s in tl["sources"].values()]
        self.assertTrue(all(p.get("job_id") and p.get("batch_id") == bdir.name for p in prov))
        self.assertAlmostEqual(tl["duration"], 6.0, delta=0.1)

    def test_montage_uses_voice_and_broll(self):
        bdir = self._plan("video 1 recipe=faceless_voiced_montage duration=15")
        self._fake_fetched(bdir, {"voice": 8, "video": 0})
        out = json.loads((bdir / "outputs.json").read_text(encoding="utf-8"))[0]
        rep = A.assemble(bdir, out["id"], asr=fake_asr_from_script(out["script"]["spoken"], 8.0))
        self.assertTrue(rep["qa"]["pass"], [c for c in rep["qa"]["checks"] if not c["ok"]])
        tl = json.loads((Path(rep["render_dir"]) / "timeline.json").read_text(encoding="utf-8"))
        self.assertEqual(tl["template"], "montage")
        self.assertGreaterEqual(len({v["src"] for v in tl["video"]}), 2)

    def test_text_only_recipe_needs_no_media(self):
        bdir = self._plan("video 1 recipe=text_motion_graphic duration=10")
        out = json.loads((bdir / "outputs.json").read_text(encoding="utf-8"))[0]
        rep = A.assemble(bdir, out["id"], asr=None)
        self.assertTrue(rep["qa"]["pass"], [c for c in rep["qa"]["checks"] if not c["ok"]])

    def test_chat_without_backdrop_uses_plain_background(self):
        bdir = self._plan("video 1 recipe=chat_sms_reenactment duration=15")
        out = json.loads((bdir / "outputs.json").read_text(encoding="utf-8"))[0]
        rep = A.assemble(bdir, out["id"], asr=None)
        self.assertTrue(rep["qa"]["pass"], [c for c in rep["qa"]["checks"] if not c["ok"]])
        tl = json.loads((Path(rep["render_dir"]) / "timeline.json").read_text(encoding="utf-8"))
        self.assertEqual(tl["sources"][tl["video"][0]["src"]]["kind"], "color")
        self.assertNotIn("Dramatization", tl["labels"])  # BRIEF-36: disclosure captions are empty unless Max allows them explicitly

    def test_missing_stage_media_refuses(self):
        bdir = self._plan("video 1 recipe=ugc_talking_presenter duration=10")
        out = json.loads((bdir / "outputs.json").read_text(encoding="utf-8"))[0]
        with self.assertRaises(A.AssembleError) as e:
            A.assemble(bdir, out["id"], asr=None)
        self.assertIn("lipsync", str(e.exception))


if __name__ == "__main__":
    unittest.main()
