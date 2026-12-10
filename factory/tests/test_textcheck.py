"""Pinned OCR, offline QA contracts, and journal-safe redo integration."""
import contextlib
import copy
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "factory"))
import textcheck
import outputs
from production import visible_policy_version
from core import load_registry, write_json
from factory import factory as cli

FIXTURES = Path(__file__).parent / "fixtures" / "textcheck"
PINNED = json.loads((FIXTURES / "transcripts.json").read_text(encoding="utf-8"))


class CompareTests(unittest.TestCase):
    def test_pinned_real_transcripts(self):
        for iid, fixture in PINNED.items():
            with self.subTest(iid=iid):
                check = textcheck.compare(fixture["expected"], fixture["ocr_lines"])
                bad = iid in ("AIF_039_v1_1x1", "AIF_039_v7_1x1")
                self.assertEqual(check["status"], "fail" if bad else "pass")
                if bad:
                    self.assertIn("duplicated_word", [i["type"] for i in check["issues"]])

    def test_cet_noise_casefold_punctuation_and_star(self):
        self.assertEqual(textcheck.compare(["GET RID OF SPAM CALLS"], ["CET RID OF SPAM CALLS!"])["status"], "pass")
        self.assertEqual(textcheck.tokens("F*CK! RE-check."), ["f*ck", "re", "check"])
        self.assertEqual(textcheck.compare(["Headline"], ["HEADLINE."])["status"], "pass")

    def test_missing_cta(self):
        check = textcheck.compare(["Headline", "Take the free check"], ["Headline"])
        self.assertEqual(check["status"], "fail")
        self.assertEqual(len(check["issues"]), 4)

    def test_headline_and_rest_thresholds(self):
        for expected, actual, status in [(["Go check"], ["Go"], "fail"),
                                          (["Headline", "one two"], ["Headline"], "pass"),
                                          (["Headline", "one two three"], ["Headline"], "fail"),
                                          (["Headline"], ["new Headline"], "fail"),
                                          (["Headline", "body"], ["Headline", "body added words"], "pass"),
                                          (["Headline", "body"], ["Headline", "body added words again"], "fail"),
                                          (["Headline", "body"], ["Headline added", "body"], "fail")]:
            with self.subTest(expected=expected, actual=actual):
                self.assertEqual(textcheck.compare(expected, actual)["status"], status)

    def test_duplicated_word_across_lines_and_legal_repetition(self):
        self.assertEqual(textcheck.compare(["We ask to take it down"], ["We ask to", "to take it down"])["status"], "fail")
        self.assertEqual(textcheck.compare(["Very very good"], ["Very very good"])["status"], "pass")
        self.assertEqual(textcheck.compare(["Headline", "body text"], ["Headline body text text"])["status"], "fail")

    def test_ignore_only_extra_ui_noise(self):
        check = textcheck.compare(["Headline", "Body"], ["Headline Body x ✓ Unknown icon"])
        self.assertEqual(check["issues"], [])
        self.assertEqual(textcheck.compare(["Unknown"], [""])["status"], "fail")

    def test_order_does_not_masquerade_as_missing_words(self):
        check = textcheck.compare(["Headline", "Call to action", "Source label"], ["Headline Source label Call to action"])
        self.assertEqual(check["status"], "pass")
        self.assertEqual([i["type"] for i in check["issues"]], ["order"])

    def test_expected_slots_and_screen_exclusion(self):
        item = {"format": "chat_screenshot", "copy": {"hook": "Hook", "sub": "Sub", "explain": ["Explain"],
                "bullets": ["Bullet one", "Bullet two"], "story": ["incoming: Hello", "outgoing: Hi"],
                "cta": "CTA", "labels": ["Label"], "screen": ["Secret"], "awareness": "PA"}}
        self.assertEqual(textcheck.expected_strings(item), ["Hook", "Sub", "Explain", "Bullet one", "Bullet two", "Hello", "Hi", "CTA", "Label"])
        item["copy"]["story"] = "A paragraph story"
        self.assertIn("A paragraph story", textcheck.expected_strings(item))
        expected = textcheck.expected_strings(item)
        self.assertEqual(textcheck.compare(expected, expected)["status"], "pass")
        self.assertEqual(textcheck.compare(expected, [s for s in expected if s != "Bullet one"])["status"], "pass")
        self.assertEqual(textcheck.compare(expected, [s for s in expected if s != "A paragraph story"])["status"], "fail")

    def test_unavailable_and_empty_ocr(self):
        self.assertEqual(textcheck.compare(["Hook"], None)["status"], "unavailable")
        self.assertEqual(textcheck.compare(["Hook"], [])["status"], "fail")


class OCRTests(unittest.TestCase):
    def test_non_windows(self):
        with patch.object(textcheck.os, "name", "posix"), patch.object(textcheck.subprocess, "run") as run:
            self.assertIsNone(textcheck.ocr("missing.png"))
            run.assert_not_called()

    @unittest.skipUnless(os.name == "nt", "Windows command contract")
    def test_command_timeout_and_failure(self):
        with patch.object(textcheck.subprocess, "run", return_value=SimpleNamespace(returncode=0, stdout="a\nb\n")) as run:
            self.assertEqual(textcheck.ocr(FIXTURES / "AIF_039_v2_1x1.png"), ["a", "b"])
            self.assertEqual(run.call_args.kwargs["timeout"], 60)
            self.assertEqual(run.call_args.args[0][:4], ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass"])
            self.assertTrue(Path(run.call_args.args[0][-1]).is_absolute())
        for error in (OSError("missing powershell"), subprocess.TimeoutExpired("powershell", 60)):
            with patch.object(textcheck.subprocess, "run", side_effect=error):
                self.assertIsNone(textcheck.ocr("missing.png"))
        with patch.object(textcheck.subprocess, "run", return_value=SimpleNamespace(returncode=1)):
            self.assertIsNone(textcheck.ocr("missing.png"))

    def test_real_ocr_four_pngs(self):
        first = textcheck.ocr(FIXTURES / "AIF_039_v1_1x1.png")
        if first is None:
            self.skipTest("Windows en-US OCR unavailable")
        for iid, fixture in PINNED.items():
            with self.subTest(iid=iid):
                lines = first if iid == "AIF_039_v1_1x1" else textcheck.ocr(FIXTURES / (iid + ".png"))
                self.assertIsNotNone(lines)
                self.assertEqual(textcheck.compare(fixture["expected"], lines)["status"],
                                 "fail" if iid in ("AIF_039_v1_1x1", "AIF_039_v7_1x1") else "pass")


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.out, self.state = self.root / "out", self.root / "state"
        self.bdir = self.out / "AIF-20261003-001"
        # A staging suite must not depend on a production out/ batch. Build the
        # three local rerolls with the same bank headline as the pinned OCR case.
        presets = cli.load_presets()
        hook = next(h['text'] for h in presets['hooks'] if h['id'] == 'H002')
        slots = [(('spam_calls', 'character_text', 'woman_55', 'cinematic', hook), '1:1')] * 3
        items = cli.plan_items(presets, slots, 39, 'AIF', False, 'alt')
        self.batch = dict(batch_id=self.bdir.name, created='2026-10-03T00:00:00+03:00', prefix='AIF',
                          presets_hash=cli.presets_fingerprint(), planner_version=cli.PLANNER_VERSION,
                          items=items, est_credits=sum(i['est_credits'] for i in items))
        write_json(self.bdir / "batch.json", self.batch)
        self.records = {}
        for idx, item in enumerate(self.batch["items"]):
            rec = copy.deepcopy(item)
            lines = textcheck.expected_strings(item)
            if idx == 0:
                # A real mismatch in the synthetic transcript backs the cached fail.
                lines[0] = lines[0].replace('TO ', 'TO TO ', 1)
            checked = dict(textcheck.compare(textcheck.expected_strings(item), lines),
                           engine='synthetic OCR fixture', visible_policy_version=visible_policy_version())
            rec.update(batch_id=self.batch["batch_id"], job_id=f"old-{idx}", verdict_job=f"old-{idx}",
                       status="completed", local_path=f"img/{item['id']}.png", verdict="approve",
                       image={"verified": True, "check": "png-full", "ratio_ok": True},
                       text_check=checked)
            p = self.bdir / rec["local_path"]; p.parent.mkdir(exist_ok=True); p.write_bytes(b"fixture")
            self.records[item["id"]] = rec
        self.records[self.batch["items"][2]["id"]]["risk_flags"].append("image_error")
        write_json(self.state / "registry.json", {"items": self.records, "next_concept": 42})
        write_json(self.bdir / "jobs.json", {"sentinel": "old journal"})

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return cli.main([*args, "--out", str(self.out), "--state", str(self.state)])

    def new_batches(self):
        return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(self.out.glob("*/batch.json")) if p.parent != self.bdir]

    def test_redo_failed_only_exact_prompt_alt_and_journal(self):
        originals = {p: p.read_bytes() for p in (self.bdir / "batch.json", self.bdir / "jobs.json", self.state / "registry.json")}
        self.assertEqual(self.run_cli("redo", "--batch", str(self.bdir), "--model", "alt"), 0)
        batch = self.new_batches()[0]
        self.assertEqual(len(batch["items"]), 2)
        for child, parent in zip(batch["items"], [self.batch["items"][0], self.batch["items"][2]]):
            self.assertEqual(child["prompt"], parent["prompt"])
            self.assertEqual(child["parent_id"], parent["id"])
            self.assertEqual(child["kind"], "reroll")
            self.assertEqual(child["model"], "gpt_image_2_5")
            self.assertEqual(child["model_reason"], "redo after text_fail")
            self.assertTrue(child["redo_reason"])
            self.assertTrue(child["prompt_cache_reason"])
            self.assertNotIn("job_id", child)
        self.assertEqual(batch["items"][0]["model_reason"], "redo after text_fail")
        self.assertEqual(batch["est_credits"], 3)
        for p, data in originals.items():
            self.assertEqual(p.read_bytes(), data)
        childdir = self.out / batch["batch_id"]
        self.assertFalse((childdir / "jobs.json").exists())
        self.assertEqual(self.run_cli("jobs", "--batch", str(childdir), "--attempt", "0,1"), 0)
        self.assertEqual(self.run_cli("jobs", "--batch", str(childdir), "--attempt", "0,1"), 3)
        self.assertEqual(self.run_cli("redo", "--batch", str(self.bdir)), 0)
        ids = [i["id"] for b in self.new_batches() for i in b["items"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_redo_ids_pass_filter_and_cap(self):
        with self.assertRaises(SystemExit) as invalid_cap:
            self.run_cli("redo", "--batch", str(self.bdir), "--model", "alt", "--max-credits", "nan")
        self.assertEqual(invalid_cap.exception.code, 3)
        self.assertEqual(self.run_cli("redo", "--batch", str(self.bdir), "--model", "alt", "--ids", self.batch["items"][1]["id"]), 3)
        self.assertEqual(self.run_cli("redo", "--batch", str(self.bdir), "--model", "alt", "--ids", "unknown"), 3)
        self.assertEqual(self.run_cli("redo", "--batch", str(self.bdir), "--model", "alt", "--max-credits", "1"), 3)
        self.assertEqual(self.new_batches(), [])
        self.assertEqual(self.run_cli("redo", "--batch", str(self.bdir), "--model", "alt", "--ids", self.batch["items"][0]["id"]), 0)
        child = self.new_batches()[0]["items"][0]
        self.assertEqual(child["model"], self.batch["items"][0]["model"])

    def test_textcheck_cache_force_registry_approved_gallery_csv(self):
        # Registry/derived-artifact unit test: the fixture is deliberately not
        # a raster PNG. Exercise failed transforms at a fake process boundary.
        with patch.object(textcheck, "ocr", return_value=["HOW TO TO GET RID OF SPAM CALLS"]) as ocr, \
             patch.object(textcheck.subprocess,'run',return_value=subprocess.CompletedProcess([],1)) as transform:
            self.assertEqual(self.run_cli("textcheck", "--batch", str(self.bdir)), 0)
            ocr.assert_not_called()
            self.assertEqual(self.run_cli("textcheck", "--batch", str(self.bdir), "--force"), 0)
            self.assertEqual(ocr.call_count, 3)
            self.assertEqual(transform.call_count,6)
        reg = load_registry(self.state)
        check = reg["items"][self.batch["items"][0]["id"]]["text_check"]
        self.assertEqual(check["status"], "fail")
        self.assertEqual(check["engine"], textcheck.ENGINE)
        self.assertTrue(check["checked_at"])
        self.assertEqual((self.bdir / "approved.txt").read_text(), "")
        self.assertIn("TO TO", (self.bdir / "approved-blocked.txt").read_text())
        self.assertIn("текст: TO TO", (self.bdir / "gallery.html").read_text(encoding="utf-8"))
        self.assertIn("text_fail", (self.bdir / "concepts.csv").read_text(encoding="utf-8-sig"))
        with patch.object(textcheck, "ocr", return_value=None):
            self.assertEqual(self.run_cli("textcheck", "--batch", str(self.bdir), "--force"), 0)
        self.assertNotIn(self.batch["items"][0]["id"], (self.bdir / "approved.txt").read_text())
        self.assertIn('text_unchecked', (self.bdir / 'approved-blocked.txt').read_text())
        self.assertIn("текст не проверен", (self.bdir / "gallery.html").read_text(encoding="utf-8"))

    def test_ingest_download_hook(self):
        rec = copy.deepcopy(self.records[self.batch["items"][0]["id"]]); rec.pop("text_check")
        path = self.bdir / rec["local_path"]
        with patch.object(outputs, "_valid_image", return_value=True), \
             patch.object(outputs, "verify_image", return_value={"ok": True}), \
             patch.object(outputs, "_inspect"), patch.object(outputs, "check_item", return_value={"status": "fail"}) as check:
            outputs._download(rec, path, self.bdir, False)
            self.assertEqual(rec["text_check"]["status"], "fail")
            check.assert_called_once()


if __name__ == "__main__":
    unittest.main()
