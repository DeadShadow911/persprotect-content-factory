# -*- coding: utf-8 -*-
"""BRIEF-9: offline library, isolated variations and iteration regression tests."""
import copy
import csv
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "factory"))
from factory import factory as planner
from concepts import AXES, concept_slots, load_concepts, validate_concepts
from prompt_builder import load_presets

ENV = dict(os.environ, FACTORY_NOW="2026-10-02T12:00:00+03:00", PYTHONIOENCODING="utf-8")


class ProductionConceptTests(unittest.TestCase):
    def test_rev2_omit_all_concept_formats(self):
        'L1.1 L1.7'
        from production import configure, forbidden_text
        from prompt_builder import QUALITY, TEXT_NEGATIVE
        p = configure(load_presets(), prompt_rev=2, disclosure='omit')
        for concept in (c for c in load_concepts(p) if not c.get('grid')):
            for fmt in concept['formats']:
                with self.subTest(concept=concept['id'], format=fmt):
                    slots = concept_slots(p, dict(concept, formats=[fmt]), 1, None, ['1:1', '9:16', '4:5'], {})
                    item = planner.plan_items(p, slots, 1, 'AIF', False, 'chatgpt')[0]
                    self.assertEqual((item['prompt_rev'], item['disclosure']), (2, 'omit'))
                    self.assertEqual(item['effective_snapshot']['disclosure'], 'omit')
                    self.assertEqual(item['prompt'].count(QUALITY), 1)
                    self.assertEqual(item['prompt'].count(TEXT_NEGATIVE), 1)
                    self.assertEqual(forbidden_text(item, p['guardrails'], item['copy'], item['prompt']), [])
                    self.assertFalse(planner.lint_items([item], p, False)[1])
                    if fmt == 'before_after':
                        self.assertTrue(item['copy']['labels'])
                        self.assertNotIn('Illustrative example', item['copy']['labels'])


class ConceptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out, self.state = Path(self.tmp.name) / "out", Path(self.tmp.name) / "state"
        self.presets = load_presets()
        fixed = patch.dict(os.environ, FACTORY_NOW=ENV["FACTORY_NOW"])
        fixed.start()
        self.addCleanup(fixed.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args, unattended=False):
        env = dict(ENV)
        if unattended:
            env["FACTORY_UNATTENDED"] = "1"
        else:
            env.pop("FACTORY_UNATTENDED", None)
        return subprocess.run([sys.executable, str(ROOT / "factory/factory.py"), *args, "--out", str(self.out), "--state", str(self.state)],
                              text=True, encoding="utf-8", capture_output=True, env=env)

    def plan(self, *args, **kwargs):
        return self.run_cli("plan", *args, **kwargs)

    def batch(self, number=None):
        files = sorted(self.out.glob("*/batch.json"))
        return json.loads(files[-1 if number is None else number - 1].read_text(encoding="utf-8"))

    def first(self):
        return self.batch()["items"][0]

    def test_library_validates(self):
        self.assertEqual(validate_concepts(self.presets), [])
        # 11 legacy concepts + BRIEF-30 drafts C13-C15 + BRIEF-34 C16.
        self.assertEqual(len([c for c in load_concepts(self.presets) if not c.get("grid")]), 20)
        self.assertEqual(len([c for c in load_concepts(self.presets) if c.get("grid")]), 6)
        self.assertEqual(len([s for s in self.presets['scenes'].values() if not s.get('profiles_only')]),23)
        self.assertEqual(len([s for s in self.presets['scenes'].values() if s.get('profiles_only')]),8)
        self.assertEqual(len(self.presets["emotions"]), 13)
        for c in load_concepts(self.presets):
            self.assertEqual(c["status"], next(g["status"] for g in self.presets["grids"]["grids"] if g["id"] == c["grid"]) if c.get("grid") else "approved" if c["dossier_angle"] == "A1" else "draft")

    def test_check_cli_and_memory_only(self):
        result = self.run_cli("concepts", "check")
        self.assertEqual(result.returncode, 0, result.stderr)
        # one OK line per concept x format pair (22 before BRIEF-30 + 3 for C13-C15)
        self.assertEqual(result.stdout.count("OK"), sum(len(c["formats"]) for c in load_concepts(self.presets)))
        self.assertFalse(self.out.exists())
        self.assertFalse(self.state.exists())

    def test_every_concept_format_lints(self):
        for c in load_concepts(self.presets):
            for fmt in c["formats"]:
                with self.subTest(concept=c["id"], format=fmt):
                    slots = concept_slots(self.presets, dict(c, formats=[fmt]), 1, None, ["1:1", "9:16", "4:5"], {})
                    items = planner.plan_items(self.presets, slots, 1, "AIF", False, None, c["awareness"])
                    _, blocks = planner.lint_items(items, self.presets, False)
                    self.assertEqual(blocks, [])
                    self.assertFalse(any(flag.startswith("lint:") for flag in items[0]["risk_flags"]))

    def test_all_axes_are_isolated_and_distinct(self):
        for axis in AXES:
            with self.subTest(axis=axis):
                result = self.plan("--concept", "C11" if axis == "format" else "C01" if axis == "scene" else "C03", "--vary", axis, "--n", "4", "--ratios", "9:16,4:5,1:1", "--prefix", "AX" + str(AXES.index(axis)))
                self.assertEqual(result.returncode, 0, result.stderr)
                items = self.batch()["items"]
                self.assertGreater(len(items), 1)
                self.assertEqual(len({it["prompt"] for it in items}), len(items))
                self.assertEqual(len({it[axis] for it in items}), len(items))
                for it in items:
                    self.assertEqual(it["vary"], axis if it["changed"] else None)
                    self.assertEqual(set(it["locked"]), set(AXES) - set(it["changed"]))
                    for locked in set(AXES) - {axis}:
                        self.assertEqual(it[locked], items[0][locked], locked)
                    self.assertEqual(it["angle"], items[0]["angle"])
                    self.assertEqual(it["concept_ref"], items[0]["concept_ref"])
                    self.assertEqual(it["formula"], items[0]["formula"])

    def test_default_hook_axis_stops_without_repeats(self):
        result = self.plan("--concept", "C03", "--n", "20")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(self.batch()["items"]), 3)
        self.assertIn("no repeats", result.stderr)
        self.assertTrue(all(i["vary"] == "hook" for i in self.batch()["items"][1:]))

    def test_emotion_replaces_persona_default(self):
        result = self.plan("--concept", "C01", "--n", "1", "--change", "emotion=calm", "scene=S02")
        self.assertEqual(result.returncode, 0, result.stderr)
        hero = self.first()["prompt"].split("ENVIRONMENT:")[0]
        self.assertIn(self.presets["emotions"]["calm"]["face"], hero)
        self.assertIn(self.presets["emotions"]["calm"]["body"], hero)
        self.assertNotIn("looking annoyed", hero)

    def test_recipe_scene_is_preserved_until_explicit_override(self):
        recipe = next(h for h in self.presets["hooks"] if h["id"] == "H002")["recipe"]
        self.assertEqual(self.plan("--concept", "C01", "--n", "1").returncode, 0)
        self.assertEqual(self.first()["scene"], "S11")
        self.assertIn(self.presets["scenes"]["S11"]["moment"], self.first()["prompt"])
        self.assertNotIn(recipe["scene"], self.first()["prompt"])
        self.assertEqual(self.plan("--concept", "C01", "--n", "1", "--change", "scene=S06").returncode, 0)
        self.assertIn(self.presets["scenes"]["S06"]["moment"], self.first()["prompt"])
        self.assertNotIn(recipe["visual"], self.first()["prompt"])
        self.assertEqual(self.first()["scene_source"], "change")

    def test_no_person_still_life(self):
        self.assertEqual(self.plan("--concept", "C10", "--n", "1").returncode, 0)
        self.assertIn(self.presets["scenes"]["S03"]["moment"], self.first()["prompt"])
        self.assertIn("HERO: no people;", self.first()["prompt"])

    def test_scene_person_requirements_exit_three(self):
        for concept, scene in (("C10", "S07"), ("C03", "S09")):
            result = self.plan("--concept", concept, "--change", "scene=" + scene)
            self.assertEqual(result.returncode, 3, result.stderr)
            self.assertFalse(self.out.exists())

    def test_overriding_varied_axis_exit_three(self):
        for axis, value in (("emotion", "calm"), ("scene", "S06"), ("hook", "H139")):
            result = self.plan("--concept", "C03", "--vary", axis, "--change", f"{axis}={value}")
            self.assertEqual(result.returncode, 3)
            self.assertIn("varied axis", result.stderr)

    def test_concept_cli_exclusions(self):
        for args in (("--spread",), ("--hook", "text"), ("--hook-id", "H037"), ("--angle", "spam_calls"),
                     ("--format", "alert_card"), ("--persona", "woman_55"), ("--style", "editorial"), ("--awareness", "PA")):
            result = self.plan("--concept", "C03", *args)
            self.assertEqual(result.returncode, 3)
            self.assertIn("use --change", result.stderr)

    def test_invalid_override_values(self):
        for value in ("emotion=bad", "scene=bad", "ratio=3:4", "persona=bad", "style=bad", "format=bad", "hook=ad hoc", "bogus=calm"):
            with self.subTest(value=value):
                self.assertEqual(self.plan("--concept", "C03", "--change", value).returncode, 3)

    def test_iteration_version_and_lineage(self):
        self.assertEqual(self.plan("--concept", "C03", "--n", "1").returncode, 0)
        parent = self.first()
        for version, emotion in ((2, "determined"), (3, "annoyed")):
            result = self.run_cli("iterate", "--from", parent["id"], "--change", "emotion=" + emotion)
            self.assertEqual(result.returncode, 0, result.stderr)
            child = self.first()
            self.assertEqual(child["concept"], parent["concept"])
            self.assertIn(f"_v{version}_", child["id"])
            self.assertEqual(child["parent_id"], parent["id"])
            self.assertEqual(child["changed"], {"emotion": ["worried", emotion]})
            self.assertEqual(set(child["locked"]), set(AXES) - {"emotion"})
            self.assertIsNone(child["vary"])
            self.assertEqual(len(self.batch()["items"]), 1)

    def test_iteration_reserves_registry_versions_across_ratios(self):
        self.assertEqual(self.plan("--concept", "C03", "--n", "1").returncode, 0)
        parent = self.first()
        self.state.mkdir(exist_ok=True)
        planner.write_json(self.state / "registry.json", {"next_concept": 1, "items": {parent["concept"] + "_v7_9x16": {}}})
        result = self.run_cli("iterate", "--from", parent["id"], "--change", "emotion=determined")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("_v8_", self.first()["id"])

    def test_iteration_new_hook_new_concept(self):
        self.assertEqual(self.plan("--concept", "C01", "--n", "1").returncode, 0)
        parent = self.first()
        result = self.run_cli("iterate", "--from", parent["id"], "--change", "hook=H004")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotEqual(self.first()["concept"], parent["concept"])
        self.assertEqual(self.first()["hook_id"], "H004")
        self.assertEqual(set(self.first()["changed"]), {"hook"})

    def test_iteration_new_format_new_concept(self):
        self.assertEqual(self.plan("--concept", "C10", "--n", "1").returncode, 0)
        parent = self.first()
        result = self.run_cli("iterate", "--from", parent["id"], "--change", "format=alert_card")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotEqual(self.first()["concept"], parent["concept"])
        self.assertEqual(set(self.first()["changed"]), {"format"})

    def test_iteration_invalid_and_no_op(self):
        self.assertEqual(self.run_cli("iterate", "--from", "AIF_999_v1_1x1", "--change", "emotion=calm").returncode, 3)
        self.assertEqual(self.plan("--concept", "C03", "--n", "1").returncode, 0)
        parent = self.first()
        for args in ((), ("--change", "emotion=worried"), ("--change", "hook=some ad hoc text")):
            result = self.run_cli("iterate", "--from", parent["id"], *args)
            self.assertEqual(result.returncode, 3, result.stderr)
        result = self.run_cli("iterate", "--from", parent["id"], "--change", "emotion=worried")
        self.assertIn("nothing to change", result.stderr)

    def test_iteration_varies_one_axis_and_legacy_parent(self):
        self.assertEqual(self.plan("--angle", "spam_calls", "--format", "character_text", "--ratios", "1:1").returncode, 0)
        parent = self.first()
        self.assertIsNone(parent["scene"])
        self.assertIsNone(parent["emotion"])
        result = self.run_cli("iterate", "--from", parent["id"], "--vary", "scene", "--n", "3")
        self.assertEqual(result.returncode, 0, result.stderr)
        for child in self.batch()["items"]:
            self.assertEqual(set(child["changed"]), {"scene", "staging", "emotion", "composition", "copy"})
            self.assertEqual(child["concept"], parent["concept"])
        self.assertEqual(len({i["prompt"] for i in self.batch()["items"]}), 3)

    def test_repeat_command_determinism(self):
        self.assertEqual(self.plan("--concept", "C03", "--vary", "emotion", "--n", "4").returncode, 0)
        original = self.batch()
        result = self.plan("--concept", "C03", "--vary", "emotion", "--n", "4")
        self.assertEqual(result.returncode, 3)
        self.assertIn(original["items"][0]["id"], result.stderr)
        self.assertEqual(self.batch(), original)

    def test_legacy_spread_prompt_hash(self):
        from production import configure
        self.presets = configure(self.presets, prompt_rev=1, disclosure='allow')
        ratios = ["1:1", "9:16", "4:5"]
        combos = planner.spread_combos(self.presets, 12, False, ratios)
        slots, _ = planner.fill_slots(self.presets, planner.slots_for(self.presets, combos, ratios, False), 12, 1)
        items = planner.plan_items(self.presets, slots, 1, "AIF", False, None)
        digest = hashlib.sha256("\n".join(i["prompt"] for i in items).encode("utf-8")).hexdigest()
        self.assertEqual(digest, "a8b484687bd951946c557d8fd41f90cfb346ab043715d04b5b3708d5cd3c35c9")
        for item in items:
            for field in ("concept_ref", "formula", "scene", "emotion", "parent_id", "changed", "locked", "vary"):
                self.assertIn(field, item)
                self.assertIsNone(item[field])

    def test_unattended_concept_and_credit_cap(self):
        self.assertEqual(self.plan("--concept", "C03", "--n", "1", "--model", "default", unattended=True).returncode, 0)
        result = self.plan("--concept", "C03", "--vary", "emotion", "--n", "4", "--max-credits", "1", "--prefix", "CAP", "--model", "default")
        self.assertEqual(result.returncode, 3)
        self.assertIn("above the cap", result.stderr)

    def test_list_show_and_batch_show(self):
        result = self.run_cli("concepts", "list", "--json")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(len(json.loads(result.stdout)), len(load_concepts(self.presets)))
        result = self.run_cli("concepts", "show", "C03")
        self.assertEqual(result.returncode, 0)
        self.assertIn("HERO:", result.stdout)
        self.assertFalse(self.out.exists())
        self.assertEqual(self.run_cli("concepts", "show", "C99").returncode, 3)
        self.assertEqual(self.plan("--concept", "C03", "--n", "1").returncode, 0)
        parent = self.first()
        self.assertEqual(self.run_cli("iterate", "--from", parent["id"], "--change", "emotion=determined").returncode, 0)
        result = self.run_cli("show", "--batch", str(sorted(self.out.iterdir())[-1]))
        self.assertEqual(result.returncode, 0)
        self.assertIn("concept C03 · BAB (intended) · scene S10 · determined · from " + parent["id"] + " (emotion: worried→determined)", result.stdout)

    def test_gallery_and_csv_metadata(self):
        self.assertEqual(self.plan("--concept", "C03", "--n", "1").returncode, 0)
        parent = self.first()
        self.assertEqual(self.run_cli("iterate", "--from", parent["id"], "--change", "emotion=determined").returncode, 0)
        bdir = sorted(p.parent for p in self.out.glob("*/batch.json"))[-1]
        self.assertEqual(self.run_cli("gallery", "--batch", str(bdir)).returncode, 0)
        page = (bdir / "gallery.html").read_text(encoding="utf-8")
        self.assertIn("C03 · BAB (intended) · iteration (emotion) · Waiting for the doctor · determined · ⤷ " + parent["id"] + " (emotion)", page)
        result = self.run_cli("csv", "--batch", str(bdir))
        self.assertEqual(result.returncode, 0, result.stderr)
        with (bdir / "concepts.csv").open(encoding="utf-8", newline="") as fh:
            rows = list(csv.reader(fh))
        self.assertEqual(rows[0][:12], ["concept", "hook", "angle", "format", "persona", "style", "files", "status", "drive_folder", "author", "qa", "verdict"])
        self.assertEqual(rows[0][12:], ["concept_ref", "formula", "scene", "emotion", "parent_id"])
        self.assertEqual(rows[1][12:], ["C03", "BAB", "S10", "determined", parent["id"]])

    def test_validation_failures(self):
        changes = [("scene", "unknown"), ("emotion", "unknown"), ("angle", "unknown"), ("formats", ["unknown"]),
                   ("personas", ["P99"]), ("hook_ids", ["H999"]), ("hook_ids", ["H006"]),
                   ("hook_ids", ["H017"]), ("hook_ids", ["H118"]), ("emotion_arc", ["unknown", "calm"])]
        for field, value in changes:
            presets = copy.deepcopy(self.presets)
            presets["concepts"][0][field] = value
            self.assertTrue(validate_concepts(presets), (field, value))
        presets = copy.deepcopy(self.presets)
        presets["concepts"].append(copy.deepcopy(presets["concepts"][0]))
        self.assertTrue(any("duplicate" in e for e in validate_concepts(presets)))
        for concept, scene in ((1, "S07"), (0, "S09")):
            presets = copy.deepcopy(self.presets)
            presets["concepts"][concept]["scene"] = scene
            self.assertTrue(any("incompatible" in e for e in validate_concepts(presets)))

    def test_explicit_slot_extras_override_recipe(self):
        card = self.presets["concepts"][0]
        slot = concept_slots(self.presets, card, 1, None, ["1:1"], {"scene": "S06"})[0]
        item = planner.plan_items(self.presets, [slot], 1, "AIF", False, None)[0]
        self.assertEqual(item["scene"], "S06")
        self.assertIn(self.presets["scenes"]["S06"]["moment"], item["prompt"])

    def test_emotion_arc_and_scene_order(self):
        result = self.plan("--concept", "C03", "--vary", "emotion", "--n", "2")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([i["emotion"] for i in self.batch()["items"]], ["worried", "annoyed"])
        self.assertIn("arc_role=after", result.stderr)
        result = self.plan("--concept", "C01", "--vary", "scene", "--n", "3")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([i["scene"] for i in self.batch()["items"]], ["S11", "S03", "S08"])

    def test_no_person_axes_do_not_repeat_prompts(self):
        for axis in ("persona", "emotion"):
            result = self.plan("--concept", "C10", "--vary", axis, "--n", "4")
            self.assertEqual(result.returncode, 3, result.stderr)
            self.assertIn("not applicable", result.stderr)
        self.assertFalse(self.out.exists())

    def test_iteration_preserves_explicit_scene(self):
        self.assertEqual(self.plan("--concept", "C01", "--n", "1", "--change", "scene=S06").returncode, 0)
        parent = self.first()
        result = self.run_cli("iterate", "--from", parent["id"], "--change", "emotion=calm")
        self.assertEqual(result.returncode, 0, result.stderr)
        child = self.first()
        self.assertIn(self.presets["scenes"]["S06"]["moment"], child["prompt"])
        self.assertEqual(set(child["changed"]), {"emotion"})
        self.assertEqual(child["scene_source"], "parent")

    def test_iteration_newest_parent_first(self):
        self.assertEqual(self.plan("--concept", "C01", "--n", "1").returncode, 0)
        parent = self.first()
        newer = self.batch()
        newer["batch_id"] = "AIF-20261002-999"
        newer["created"] = "2026-10-02T14:00:00+03:00"
        newer["items"][0]["emotion"] = "determined"
        newer["items"][0]["effective_snapshot"]["emotion"] = "determined"
        from prompt_builder import build_concept_prompt
        newer["items"][0]["prompt"] = build_concept_prompt(self.presets, newer["items"][0]["effective_snapshot"])
        planner.write_json(self.out / newer["batch_id"] / "batch.json", newer)
        result = self.run_cli("iterate", "--from", parent["id"], "--change", "emotion=annoyed")
        self.assertEqual(result.returncode, 0, result.stderr)
        child = next(json.loads(path.read_text("utf-8"))["items"][0] for path in self.out.glob("*/batch.json") if json.loads(path.read_text("utf-8"))["items"][0].get("kind") == "iteration")
        self.assertEqual(child["changed"], {"emotion": ["determined", "annoyed"]})

    def test_check_exit_codes(self):
        import argparse
        import contextlib
        import io
        args = argparse.Namespace(action="check", id=None, json=False)
        invalid = copy.deepcopy(self.presets)
        invalid["concepts"][0]["scene"] = "unknown"
        with patch.object(planner, "load_presets", return_value=invalid), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(planner.cmd_concepts(args), 3)
        blocked = copy.deepcopy(self.presets)
        blocked["guardrails"]["forbidden_claims"].append("HOW TO GET RID")
        with patch.object(planner, "load_presets", return_value=blocked), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(planner.cmd_concepts(args), 2)
        with patch.object(planner, "lint_items", return_value=([], ["test block"])), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(planner.cmd_concepts(args), 2)

    def test_optional_presets_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            for path in (ROOT / "factory/presets").glob("*"):
                if path.is_file() and path.name not in ("scenes.json", "emotions.json", "concepts.json"):
                    (target / path.name).write_bytes(path.read_bytes())
            presets = load_presets(target)
            self.assertEqual(presets["scenes"], {})
            self.assertEqual(presets["emotions"], {})
            self.assertEqual(load_concepts(presets), [])


if __name__ == "__main__":
    unittest.main()
