# -*- coding: utf-8 -*-
"""VIF slice 1: built-in video recipes and ingestion of the research recipes file (research/recipes.json)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import vif_recipes as R  # noqa: E402


class BuiltinRecipes(unittest.TestCase):
    def test_builtins_load_with_honest_status(self):
        lib = R.load_recipes(research_file=None)
        ids = set(lib["recipes"])
        for rid in ("ugc_talking_presenter", "faceless_voiced_montage", "chat_sms_reenactment", "text_motion_graphic",
                    "living_static", "staged_dialogue_story"):
            self.assertIn(rid, ids)
        for r in lib["recipes"].values():
            self.assertIn(r["status"], R.STATUSES)
            self.assertIn(r["template"], R.TEMPLATES)
            self.assertTrue(r["status_note"])
        self.assertEqual(lib["recipes"]["staged_dialogue_story"]["status"], "blocked")
        # integration 03.10: production_tested only with evidence of a real executor run whose render passed QA
        root = Path(__file__).resolve().parents[2]
        for r in [r for r in lib["recipes"].values() if r["status"] == "production_tested" and r.get("source") == "builtin"]:
            ev = r.get("production_evidence") or {}
            self.assertTrue(ev.get("qa") and ev.get("render"), f"{r['id']} claims production_tested without evidence")
            if (root / ev["qa"]).exists():          # the render lives in factory/out-vif (not shipped with the code)
                self.assertTrue(json.loads((root / ev["qa"]).read_text(encoding="utf-8"))["pass"], r["id"])
                self.assertTrue((root / ev["render"]).exists(), r["id"])
        self.assertEqual(lib["issues"], [])

    def test_stage_media_refer_to_earlier_stages(self):
        lib = R.load_recipes(research_file=None)
        for r in lib["recipes"].values():
            seen = set()
            for st in r["stages"]:
                for ref in R.stage_refs(st):
                    self.assertIn(ref, seen, f"{r['id']}:{st['id']} uses @{ref} before it exists")
                seen.add(st["id"])


class ResearchIngestion(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _write(self, payload):
        p = self.dir / "recipes.json"
        p.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        return p

    def test_evidence_attaches_to_builtin_and_variant_inherits_base(self):
        p = self._write({"recipes": [
            {"id": "ugc_talking_presenter", "evidence": [{"reference_id": "guardio:winner:123", "url": "https://www.facebook.com/ads/library/?id=123",
                                                          "timestamps": [{"at": "0:00-0:02", "note": "selfie hook, face fills frame"}],
                                                          "techniques": ["jump cut every 2-3 s", "burned captions"]}]},
            {"id": "guardio_scam_text_pov", "base": "faceless_voiced_montage", "label": "POV scam text explainer",
             "beats": ["hook", "level_line", "cta"], "evidence": [{"reference_id": "guardio:matrix:9", "url": "https://example.com/v.mp4"}]},
        ]})
        lib = R.load_recipes(research_file=p)
        self.assertEqual(lib["issues"], [])
        ugc = lib["recipes"]["ugc_talking_presenter"]
        self.assertEqual(ugc["evidence"][0]["reference_id"], "guardio:winner:123")
        var = lib["recipes"]["guardio_scam_text_pov"]
        self.assertEqual(var["template"], "montage")
        self.assertEqual(var["status"], lib["recipes"]["faceless_voiced_montage"]["status"])
        self.assertEqual(var["beats"], ["hook", "level_line", "cta"])
        self.assertEqual([s["id"] for s in var["stages"]], ["voice", "broll"])
        self.assertEqual(var["source"], "research")

    def test_research_cannot_claim_production_and_unknown_template_is_blocked(self):
        p = self._write([
            {"id": "text_motion_graphic", "status": "production_tested"},
            {"id": "split_screen_reaction", "template": "split_screen", "label": "reaction split screen"},
        ])
        lib = R.load_recipes(research_file=p)
        # (faceless_voiced_montage became production_tested on 03.10 through a real run; text_motion_graphic has no paid run)
        self.assertNotEqual(lib["recipes"]["text_motion_graphic"]["status"], "production_tested")
        self.assertTrue(any("production_tested" in i for i in lib["issues"]))
        blocked = lib["recipes"]["split_screen_reaction"]
        self.assertEqual(blocked["status"], "blocked")
        self.assertIn("split_screen", blocked["status_note"])

    def test_malformed_entries_are_reported_not_crashing(self):
        p = self._write({"recipes": [{"label": "no id"}, {"id": "x", "evidence": "not-a-list"}, {"id": "y", "base": "nope"}, 7]})
        lib = R.load_recipes(research_file=p)
        self.assertGreaterEqual(len(lib["issues"]), 4)
        self.assertNotIn("x", lib["recipes"])
        self.assertNotIn("y", lib["recipes"])

    def test_unreadable_file_is_an_issue(self):
        p = self.dir / "recipes.json"
        p.write_text("{broken", encoding="utf-8")
        lib = R.load_recipes(research_file=p)
        self.assertTrue(lib["issues"])
        self.assertIn("ugc_talking_presenter", lib["recipes"])

    def test_import_writes_validated_copy(self):
        p = self._write({"recipes": [{"id": "guardio_variant", "base": "text_motion_graphic", "evidence": [{"reference_id": "r1"}]}]})
        dest = self.dir / "video" / "recipes_research.json"
        report = R.import_research(p, dest)
        self.assertEqual(report["imported"], ["guardio_variant"])
        data = json.loads(dest.read_text(encoding="utf-8"))
        self.assertEqual(data["source_sha256"], R.sha256_file(p))
        lib = R.load_recipes(research_file=dest)
        self.assertIn("guardio_variant", lib["recipes"])


if __name__ == "__main__":
    unittest.main()


RESEARCH_FILE = Path(__file__).resolve().parents[2] / "outputs" / "factory-upgrade-2026-10-03" / "research" / "recipes.json"
if not RESEARCH_FILE.exists():
    # Isolated copies ship the validated import (with source SHA), not the original research folder.
    RESEARCH_FILE = R.RESEARCH_IMPORT


class ResearchSchemaV1(unittest.TestCase):
    """research/recipes.json uses schema persprotect-video-recipe/v1-candidate (recipe_id, name_ru, guardio_evidence[{ref_id, timestamps{}}],
    beat objects, kind for modifiers). It is adapted, mapped onto built-in bases, never allowed to raise a status."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = Path(self.tmp.name) / "recipes.json"
        self.p.write_text(json.dumps({"schema": "persprotect-video-recipe/v1-candidate", "recipes": [
            {"recipe_id": "ugc_talking_head_ui_sandwich", "name_ru": "UGC", "priority": 1,
             "guardio_evidence": [{"ref_id": "guardio:1040456075347458", "role": "rank #1", "timestamps": {"hook_headline": [0.0, 2.64], "cta": [31.13, 35.67]}}],
             "beats": [{"id": "hook", "dur_s": [2.5, 5], "visual": "A-roll"}], "target_duration_s": [24, 36], "edit_grammar": {"avg_shot_s": [1.5, 3]}},
            {"recipe_id": "greenscreen_presenter_over_broll", "name_ru": "PiP", "guardio_evidence": [{"ref_id": "guardio:1801202894377639", "timestamps": {"hook": [0, 1.77]}}],
             "required_capabilities": ["presenter cutout / keying"]},
            {"recipe_id": "chat_sms_reenactment", "name_ru": "chat", "guardio_evidence": [{"ref_id": "guardio:1489191792901571", "timestamps": {"sms_insert": [8.0, 8.7]}}]},
            {"recipe_id": "hook_stack_variants", "kind": "variation_method (applies to any recipe)", "name_ru": "hooks",
             "guardio_evidence": [{"ref_id": "guardio:2885177335167414", "timestamps": {"script_A": [0.0, 55.0]}}]},
            {"recipe_id": "loop_edit_cta_first", "kind": "structure modifier", "name_ru": "loop", "guardio_evidence": [{"ref_id": "guardio:27203184359277116"}]}]}),
            encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_v1_entries_map_to_bases_with_evidence(self):
        lib = R.load_recipes(research_file=self.p)
        self.assertEqual(lib["issues"], [])
        ugc = lib["recipes"]["ugc_talking_head_ui_sandwich"]
        # integration 03.10: the research sandwich maps to the segmented sandwich base (A-roll / inserts / A-roll), not the single clip
        self.assertEqual(ugc["base"], "ugc_presenter_sandwich")
        self.assertEqual(ugc["template"], "sandwich")
        self.assertEqual(ugc["evidence"][0]["reference_id"], "guardio:1040456075347458")
        self.assertEqual(ugc["evidence"][0]["timestamps"][0], {"beat": "hook_headline", "start": 0.0, "end": 2.64})
        self.assertEqual(ugc["research"]["target_duration_s"], [24, 36])
        self.assertEqual(ugc["research"]["beats"][0]["id"], "hook")
        self.assertIn("hook", ugc["beats"], "script beats stay the planner's own")
        pip = lib["recipes"]["greenscreen_presenter_over_broll"]
        self.assertEqual(pip["status"], "blocked")
        self.assertIn("keying", pip["status_note"])
        self.assertEqual(lib["recipes"]["chat_sms_reenactment"]["source"], "builtin+research")
        self.assertEqual(lib["recipes"]["chat_sms_reenactment"]["evidence"][0]["reference_id"], "guardio:1489191792901571")
        self.assertNotIn("hook_stack_variants", lib["recipes"])
        self.assertTrue(lib["modifiers"]["hook_stack_variants"]["implemented"])
        self.assertFalse(lib["modifiers"]["loop_edit_cta_first"]["implemented"])

    def test_real_research_file_imports_cleanly(self):
        lib = R.load_recipes(research_file=RESEARCH_FILE)
        self.assertEqual(lib["issues"], [], lib["issues"])
        statuses = {r["id"]: r["status"] for r in lib["recipes"].values()}
        base = R.load_recipes(research_file=None)["recipes"]
        for rid, st in statuses.items():   # research never promotes: production status only through an evidenced built-in base
            if st == "production_tested":
                own = lib["recipes"][rid]
                self.assertTrue((base.get(own.get("base") or rid) or {}).get("production_evidence"), rid)
        self.assertGreaterEqual(sum(1 for r in lib["recipes"].values() if r.get("evidence")), 6)
