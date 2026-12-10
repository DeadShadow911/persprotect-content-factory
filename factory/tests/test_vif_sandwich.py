# -*- coding: utf-8 -*-
"""Integration slice (03.10): Guardio research recipes drive the planner (beat order, spoken CTA) and the UGC sandwich
(A-roll lipsync / voice-over inserts / A-roll lipsync) is planned, assembled and QA'd from fetched stage media.
Media are synthetic lavfi fixtures; ASR is injected."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "factory"))
sys.path.insert(0, str(ROOT / "factory" / "tests"))
import vif_assemble as A  # noqa: E402
import vif_recipes as R  # noqa: E402
from test_vif_assemble import AssembleTests, fake_asr_from_script  # noqa: E402

RESEARCH = ROOT / "outputs" / "factory-upgrade-2026-10-03" / "research" / "recipes.json"
if not RESEARCH.exists():
    # Use the actual checked-in import in staging; never fabricate missing research or access a parent checkout.
    RESEARCH = R.RESEARCH_IMPORT


class SandwichRecipe(unittest.TestCase):
    def test_builtin_sandwich_is_valid_and_research_variant_maps_to_it(self):
        lib = R.load_recipes(research_file=None)
        self.assertEqual(lib["issues"], [])
        r = lib["recipes"]["ugc_presenter_sandwich"]
        self.assertEqual(r["template"], "sandwich")
        if r["status"] == "production_tested":
            self.assertTrue(r["production_evidence"]["qa"].endswith("qa.json"))
        self.assertEqual(R.RESEARCH_BASE["ugc_talking_head_ui_sandwich"], "ugc_presenter_sandwich")

    def test_bad_segments_are_rejected(self):
        r = json.loads(json.dumps(R.load_recipes(research_file=None)["recipes"]["ugc_presenter_sandwich"]))
        r["segments"]["c"] = ["cta"]          # proof_1 no longer grouped
        self.assertTrue(any("segments" in x for x in R.validate_recipe(r)))

    def test_research_beats_drive_unsegmented_variant(self):
        lib = R.load_recipes(research_file=RESEARCH)
        self.assertEqual(lib["issues"], [])
        fv = lib["recipes"]["faceless_voiced_ui_montage"]
        self.assertEqual(fv["beats"][0], "hook")
        self.assertIn("mechanism", fv["beats"])
        self.assertIn("offer", fv["beats"])             # research 'demo' is spoken as the offer
        self.assertTrue(fv["spoken_cta"].startswith("Tap the link below"))
        sw = lib["recipes"]["ugc_talking_head_ui_sandwich"]
        self.assertEqual(sw["template"], "sandwich")
        self.assertEqual(sw["segments"], lib["recipes"]["ugc_presenter_sandwich"]["segments"])
        self.assertTrue(any(e["reference_id"] == "guardio:1040456075347458" for e in sw["evidence"]))


class SandwichPlanAndAssemble(AssembleTests):
    def _fake_fetched(self, bdir, durations):
        """Base fixture, but insert stills get clearly different luma (lavfi red and green have equal luma, so a cut between them is
        invisible to scene detection — a fixture artefact, not a pipeline property)."""
        b = super()._fake_fetched(bdir, durations)
        from test_vif_assemble import ff
        for k, it in enumerate([it for it in b["items"] if it["stage"] == "insert"]):
            ff("-f", "lavfi", "-i", f"color=c={['white', 'darkorange', 'skyblue'][k % 3]}:s=768x1344:d=1", "-frames:v", "1",
               str(bdir / "media" / f"{it['id']}.png"))
        return b

    def test_plan_has_segment_voices_and_two_lipsyncs_on_one_character(self):
        'CALL.7 L2.1 L2.10 L2.12 L2.14 KL.5'
        bdir = self._plan("video 1 recipe=ugc_presenter_sandwich duration=25 persona=man_48")
        b = json.loads((bdir / "batch.json").read_text(encoding="utf-8"))
        out = json.loads((bdir / "outputs.json").read_text(encoding="utf-8"))[0]
        by = {it["stage"] + str(it["id"][-1] if it["stage"] == "insert" else ""): it for it in b["items"]}
        self.assertEqual(set(out["script"]["segments"]), {"a", "b", "c"})
        self.assertTrue(out["script"]["lines"][0]["beat"] == "hook" and out["script"]["lines"][-1]["beat"] == "cta")
        self.assertTrue(out["script"]["lines"][-1]["text"].startswith("Tap the link below"))
        for seg in "abc":
            self.assertEqual(by[f"voice_{seg}"]["params"]["dialogue"][0]["text"], out["script"]["segments"][seg])
        char = by["character"]["index"]
        self.assertEqual(by["lipsync_a"]["depends_on"], sorted([char, by["voice_a"]["index"]]))
        self.assertEqual(by["lipsync_c"]["depends_on"], sorted([char, by["voice_c"]["index"]]))
        self.assertLessEqual(by["lipsync_a"]["params"]["duration"], 15)
        self.assertNotIn("lipsync_b", by)                   # the middle segment is voice-over on inserts, no lipsync
        self.assertEqual(out["segment_roles"], {"a": "aroll", "b": "inserts", "c": "aroll"})
        self.assertNotIn("Actor portrayal · AI-generated", out["labels"])

    def test_sandwich_assembles_aroll_inserts_aroll_with_continuous_audio(self):
        bdir = self._plan("video 1 recipe=ugc_presenter_sandwich duration=25 persona=man_48")
        self._fake_fetched(bdir, {"voice": 4, "video": 5})
        out = json.loads((bdir / "outputs.json").read_text(encoding="utf-8"))[0]
        rep = A.assemble(bdir, out["id"], asr=fake_asr_from_script(out["script"]["spoken"], 12.3))
        self.assertTrue(rep["qa"]["pass"], [c for c in rep["qa"]["checks"] if not c["ok"]])
        tl = json.loads((Path(rep["render_dir"]) / "timeline.json").read_text(encoding="utf-8"))
        roles = [v["role"] for v in tl["video"]]
        self.assertEqual(roles[0], "aroll")
        self.assertEqual(roles[-1], "aroll")
        self.assertIn("insert", roles)
        self.assertEqual(len(tl["audio"]), 3)
        # audio is gapless: each piece starts where the previous one ended
        for a, b in zip(tl["audio"], tl["audio"][1:]):
            self.assertAlmostEqual(a["at"] + a["out"] - a["in"], b["at"], places=2)
        # A-roll is cut to its voice length (+0.15 s), not to the longer clip
        self.assertAlmostEqual(tl["video"][0]["out"], 4.15, delta=0.06)
        self.assertAlmostEqual(tl["duration"], 4.15 + 4.0 + 4.15, delta=0.15)
        self.assertTrue(all(s["provenance"].get("job_id") for s in tl["sources"].values()))

    def test_montage_splits_long_lines_into_short_shots_using_all_stills(self):
        'CALL.10'
        bdir = self._plan("video 1 recipe=faceless_voiced_montage duration=30 angle=data_brokers")
        self._fake_fetched(bdir, {"voice": 22, "video": 0})
        out = json.loads((bdir / "outputs.json").read_text(encoding="utf-8"))[0]
        rep = A.assemble(bdir, out["id"], asr=fake_asr_from_script(out["script"]["spoken"], 22.0))
        tl = json.loads((Path(rep["render_dir"]) / "timeline.json").read_text(encoding="utf-8"))
        shots = [v["out"] - v["in"] for v in tl["video"]]
        self.assertLessEqual(max(shots), 4.81)
        self.assertGreater(len(shots), len([l for l in out["script"]["lines"]]))
        self.assertEqual(len({v["src"] for v in tl["video"]}), 6)     # every generated still is used
        self.assertAlmostEqual(sum(shots), tl["duration"], delta=0.05)

    def test_broll_scenes_follow_the_angle(self):
        bdir = self._plan("video 1 recipe=faceless_voiced_montage duration=30 angle=data_brokers")
        b = json.loads((bdir / "batch.json").read_text(encoding="utf-8"))
        prompts = [it["prompt"] for it in b["items"] if it["stage"] == "broll"]
        self.assertTrue(prompts and all("phone book" in p or "address" in p or "search" in p or "names" in p or "laptop" in p
                                        or "house" in p for p in prompts), prompts)
        self.assertFalse(any("incoming call" in p for p in prompts))

    def test_sandwich_refuses_without_lipsync_media(self):
        bdir = self._plan("video 1 recipe=ugc_presenter_sandwich duration=25 persona=man_48")
        self._fake_fetched(bdir, {"voice": 4, "video": 5})
        media = json.loads((bdir / "media.json").read_text(encoding="utf-8"))
        b = json.loads((bdir / "batch.json").read_text(encoding="utf-8"))
        lip = next(it["index"] for it in b["items"] if it["stage"] == "lipsync_c")
        media.pop(str(lip))
        (bdir / "media.json").write_text(json.dumps(media), encoding="utf-8")
        out = json.loads((bdir / "outputs.json").read_text(encoding="utf-8"))[0]
        with self.assertRaises(A.AssembleError):
            A.assemble(bdir, out["id"], asr=fake_asr_from_script(out["script"]["spoken"], 12.0))


for _name in [n for n in vars(AssembleTests) if n.startswith("test_")]:
    setattr(SandwichPlanAndAssemble, _name, None)   # inherited base tests run in their own module only
del AssembleTests

if __name__ == "__main__":
    unittest.main()
