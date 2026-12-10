# -*- coding: utf-8 -*-
"""BRIEF-21 offline pack CLI and menu contracts."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "factory"))
import factory.factory as F
import concepts as C
import pack as P
from core import read_json, write_json
from prompt_builder import load_presets


class PackBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.out, self.state = self.root / "out", self.root / "state"
        self.env = patch.dict(os.environ, VIF_HF_CLI="__disabled__", PYTHONIOENCODING="utf-8")
        self.env.start()
        self.addCleanup(self.env.stop)

    def cli(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            try:
                code = F.main([*args, "--out", str(self.out), "--state", str(self.state)])
            except SystemExit as exc:
                code = exc.code
        return code, stdout.getvalue(), stderr.getvalue()

    def plan(self, *args):
        code, out, err = self.cli("pack", "--concept", "C01", *args)
        self.assertEqual(code, 0, out + err)
        bdir = Path(out.rsplit("-> ", 1)[1].strip()).parent
        return bdir, read_json(bdir / "batch.json")


class PackPlanningTests(PackBase):
    def test_default_mix_and_one_factor_attribution(self):
        bdir, b = self.plan()
        self.assertEqual(len(b["items"]), 4)
        self.assertEqual(b["pack"]["axes"], ["hook", "emotion", "formula"])
        base = b["items"][0]
        self.assertEqual(base["kind"], "base")
        self.assertEqual(base["changed"], {})
        for axis, item in zip(b["pack"]["axes"], b["items"][1:]):
            self.assertEqual(item["base_ref"], base["id"])
            self.assertEqual(set(item["changed"]), {axis})
            self.assertEqual(C.attribution_flags(base, item), [])
            self.assertEqual(C.conflict_flags(load_presets(), item), [])
        self.assertEqual(len(list(self.out.glob("*/batch.json"))), 1)

    def test_vary_sizes_changes_model_and_ratios(self):
        for size in range(2, 7):
            with self.subTest(size=size):
                self.out = self.root / str(size)
                code, out, err = self.cli("pack", "--concept", "C01", "--size", str(size), "--vary", "emotion", "--model", "alt", "--ratios", "4:5", "--change", "style=editorial")
                self.assertEqual(code, 0, out + err)
                self.assertEqual("warning" in err, size not in (3, 4))
                b = read_json(Path(out.rsplit("-> ", 1)[1].strip()))
                self.assertEqual(len(b["items"]), size)
                for item in b["items"]:
                    self.assertEqual(item["model"], "gpt_image_2_5")
                    self.assertEqual(item["ratio"], "4:5")
                    self.assertEqual(item["style"], "editorial")
                self.assertTrue(all(set(i["changed"]) == {"emotion"} for i in b["items"][1:]))

    def test_mix_hook_scene_formula(self):
        _, b = self.plan("--mix", "hook,scene,formula")
        self.assertEqual([list(i["changed"]) for i in b["items"]], [[], ["hook"], ["scene"], ["formula"]])
        self.assertEqual(len({i["prompt"] for i in b["items"]}), 4)

    def test_explicit_hook_change_is_a_base_change(self):
        _, b = self.plan("--vary", "emotion", "--change", "hook=H004")
        self.assertEqual(b["items"][0]["hook_id"], "H004")
        self.assertEqual(b["items"][0]["changed"], {})
        self.assertTrue(all(set(it["changed"]) == {"emotion"} for it in b["items"][1:]))

    def test_sample_then_pack_reuses_the_exact_sample_item(self):
        """Max 05.10: one sample first, then a pack — the pack keeps the sample item (the same PNG), no new base (BRIEF-35)."""
        for model in ("alt", "chatgpt"):
            with self.subTest(model=model):
                bdir, b = self.plan("--size", "1", "--change", "brand=on", "--model", model)
                self.assertEqual(len(b["items"]), 1)
                self.assertTrue(b["pack"]["sample"])
                sample = b["items"][0]
                self.assertEqual(sample["kind"], "base")
                code, out, err = self.cli("pack", "--concept", "C01", "--size", "1", "--change", "brand=on", "--model", model)
                self.assertEqual(code, 0, out + err)
                self.assertIn(sample["id"], out)
                _, pack = self.plan("--size", "4", "--vary", "emotion", "--change", "brand=on", "--model", model)
                self.assertEqual(pack["pack"]["base_ref"], sample["id"])
                self.assertEqual(len(pack["items"]), 3)
                self.assertTrue(all(set(it["changed"]) == {"emotion"} for it in pack["items"]))

    def test_plan_pack_without_writing(self):
        presets = load_presets()
        res = P.plan_pack(presets, "C01", {"brand": "on"}, "9:16", 1, model="alt", out=self.out, state=self.state, write=False)
        self.assertEqual(len(res["batch"]["items"]), 1)
        self.assertFalse(self.out.exists() and any(self.out.iterdir()))
        res = P.plan_pack(presets, "C01", {"brand": "on"}, "9:16", 1, out=self.out, state=self.state, write=False)
        self.assertEqual(res["batch"]["items"][0]["model"], "chatgpt_imagegen", "no --model follows static_default=chatgpt")
        self.assertEqual(res["batch"]["pack"]["generate_command"], "gen --confirm-images 1")

    def test_refusals_leave_no_batch(self):
        cases = [("--size", "0"), ("--size", "7"), ("--size", "1", "--vary", "emotion"), ("--mix", "hook,hook,emotion"),
                 ("--mix", "hook,scene"), ("--vary", "persona", "--size", "4"),
                 ("--max-credits", "1", "--model", "default"), ("--ratios", "99:99")]
        for args in cases:
            with self.subTest(args=args):
                code, out, err = self.cli("pack", "--concept", "C01", *args)
                self.assertNotEqual(code, 0, out + err)
                self.assertEqual(list(self.out.glob("*/batch.json")), [])
        code, _, err = self.cli("pack", "--concept", "C02", "--vary", "emotion")
        self.assertEqual(code, 3)
        self.assertIn("no-person", err)
        self.assertIn("nearest alternative", err)

    def test_menu_complete_and_targets_executable_C01_C02_C10(self):
        presets = load_presets()
        for cid in ("C01", "C02", "C10"):
            with self.subTest(cid=cid):
                code, out, err = self.cli("pack", "options", cid, "--json")
                self.assertEqual(code, 0, err)
                menu = json.loads(out)
                self.assertEqual({e["axis"] for e in menu["elements"]}, set(C.PLANNING_AXES))
                for el in menu["elements"]:
                    self.assertIn("id", el["current"])
                    self.assertTrue(el["needs_paid_image"])
                    self.assertEqual(el["changeable"], bool(el["alternatives"]))
                    self.assertTrue(all("id" in v and v["label_ru"] for v in el["alternatives"]))
                if cid == "C02":
                    self.assertFalse(next(e for e in menu["elements"] if e["axis"] == "emotion")["changeable"])

    def test_lint_audit_and_duplicate_gates(self):
        with patch.object(C, "conflict_flags", return_value=["test_conflict"]):
            code, _, err = self.cli("pack", "--concept", "C01")
            self.assertNotEqual(code, 0)
        self.plan("--vary", "emotion")
        code, _, err = self.cli("pack", "--concept", "C01", "--vary", "emotion")
        self.assertEqual(code, 3)
        self.assertIn("duplicate refused", err)
