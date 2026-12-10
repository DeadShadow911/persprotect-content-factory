# -*- coding: utf-8 -*-
"""Static executor uses only the existing fake CLI and temporary state."""
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

from factory.tests.test_pack_planning import PackBase, ROOT
from core import read_json, write_json
import hf_cli as H
import jobs as J
import static_exec as S


class StaticExecutorTests(PackBase):
    def setUp(self):
        super().setUp()
        self.bdir, self.batch = self.plan("--mix", "hook,scene,formula", "--model", "default")
        self.fake = self.root / "fake"
        self.fake.mkdir()
        os.environ["FAKE_HF_DIR"] = str(self.fake)
        os.environ["VIF_HF_CLI"] = json.dumps([sys.executable, str(ROOT / "factory/tests/fake_higgsfield.py")])

    def scenario(self, **kw):
        write_json(self.fake / "scenario.json", kw)

    def calls(self, command=None):
        path = self.fake / "calls.jsonl"
        rows = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
        return [r for r in rows if not command or r["argv"][:2] == command]

    def submit(self):
        return S.submit_batch(self.bdir, self.state, 8, log=lambda _: None)

    def test_confirmation_mismatch_and_missing_call_nothing(self):
        for confirm in (None, 0, 7, 9):
            with self.assertRaises(H.ArgError):
                S.submit_batch(self.bdir, self.state, confirm)
        self.assertEqual(self.calls(), [])
        self.assertFalse((self.bdir / "jobs.json").exists())

    def test_happy_path_schema_cache_journal_status_results_ingest(self):
        real = H.run_cli
        def checked(args, **kw):
            if args[:2] == ["generate", "create"]:
                journal = J.load_jobs(self.bdir, self.batch)
                pending = [r for r in journal["jobs"].values() if r["status"] == "submitting"]
                self.assertEqual(len(pending), 1)
                self.assertIn("request_fingerprint", pending[0]["attempts"][-1])
            return real(args, **kw)
        with patch.object(H, "run_cli", side_effect=checked):
            report = self.submit()
        self.assertEqual(report["submitted"], [0, 1, 2, 3])
        self.assertEqual(len(self.calls(["model", "get"])), 1)
        self.assertEqual(len(list((self.bdir / "raw-cli").glob("*.json"))), 4)
        status = H.wait_batch(self.bdir, self.state, timeout_s=5, interval_s=0, log=lambda _: None)
        self.assertEqual(status["completed"], [0, 1, 2, 3])
        self.assertEqual(self.cli("status", "--batch", str(self.bdir), "--json")[0], 0)
        self.assertEqual(self.cli("results", "--batch", str(self.bdir))[0], 0)
        with patch("outputs.urllib.request.urlretrieve", side_effect=OSError("test download disabled")):
            self.assertEqual(self.cli("ingest", "--batch", str(self.bdir))[0], 0)
        self.assertEqual(len(read_json(self.state / "registry.json")["items"]), 4)
        self.assertEqual(self.submit()["submitted"], [])
        self.assertEqual(len(self.calls(["generate", "create"])), 4)

    def test_alt_mapping_exact(self):
        b = read_json(self.bdir / "batch.json")
        for it in b["items"]:
            it.update(model="gpt_image_2_5", params={"resolution": "1k", "quality": "high"}, est_credits=1.5)
        b["est_credits"] = 6
        write_json(self.bdir / "batch.json", b)
        self.scenario(cost_credits={"gpt_image_2_5": 1.5})
        rep = S.submit_batch(self.bdir, self.state, 6, log=lambda _: None)
        self.assertEqual(rep["submitted"], [0, 1, 2, 3])
        args = self.calls(["generate", "create"])[0]["argv"]
        self.assertEqual(args[args.index("--quality") + 1], "high")
        self.assertEqual(args[args.index("--aspect_ratio") + 1], "1:1")
        self.assertEqual(args[args.index("--resolution") + 1], "1k")

    def test_unknown_outcome_never_resubmitted_prompt_only_not_adopted(self):
        self.scenario(create="garbage")
        self.assertEqual(self.submit()["unknown"], [0])
        self.scenario()
        self.submit()
        self.assertEqual(len(self.calls(["generate", "create"])), 1)
        self.assertEqual(J.load_jobs(self.bdir, self.batch)["jobs"]["0"]["status"], "unknown")

    def test_exact_full_fingerprint_recovery_only(self):
        self.scenario(create="crash")
        self.submit()
        journal = J.load_jobs(self.bdir, self.batch)
        attempt = journal["jobs"]["0"]["attempts"][-1]
        database = read_json(self.fake / "jobs.json")
        job = next(iter(database.values()))
        job["created_at"] = attempt["at"]
        job["params"] = dict(attempt["request_fingerprint"]["params"], aspect_ratio="9:16")
        write_json(self.fake / "jobs.json", database)
        self.assertEqual(H.recover_batch(self.bdir, self.state, adopt=True, log=lambda _: None)["adopted"], [])
        job["params"] = attempt["request_fingerprint"]["params"]
        write_json(self.fake / "jobs.json", database)
        self.assertEqual(H.recover_batch(self.bdir, self.state, adopt=True, log=lambda _: None)["adopted"], [0])
        self.assertEqual(len(self.calls(["generate", "create"])), 1)

    def test_crash_after_create_before_raw_and_journal(self):
        real = H.run_cli
        def crashed(args, **kw):
            result = real(args, **kw)
            if args[:2] == ["generate", "create"]:
                raise RuntimeError("test process died before raw response save")
            return result
        with patch.object(H, "run_cli", side_effect=crashed), self.assertRaises(RuntimeError):
            self.submit()
        self.submit()
        self.assertEqual(len(self.calls(["generate", "create"])), 1)
        self.assertEqual(J.load_jobs(self.bdir, self.batch)["jobs"]["0"]["status"], "unknown")

    def test_crash_after_raw_replays_without_create(self):
        env = dict(os.environ, VIF_TEST_CRASH_AFTER_RAW="1")
        proc = subprocess.run([sys.executable, str(ROOT / "factory/factory.py"), "gen", "--batch", str(self.bdir),
                               "--state", str(self.state), "--out", str(self.out), "--confirm-credits", "8",
                               # отдельный процесс: подмена проверки смысла из tests/__init__.py сюда не доходит (Max 06.11.2026)
                               "--no-meaning", "test fixture", "--geo", "US"], env=env, capture_output=True)
        self.assertEqual(proc.returncode, 9, proc.stderr)
        self.assertEqual(len(self.calls(["generate", "create"])), 1)
        rep = self.submit()
        self.assertEqual(rep["submitted"], [1, 2, 3])
        journal = J.load_jobs(self.bdir, self.batch)
        self.assertTrue(journal["jobs"]["0"]["job_id"])
        self.assertEqual(len(journal["jobs"]["0"]["attempts"]), 1)

    def test_at_most_three_attempts_and_wait_timeout(self):
        self.scenario(create="validation")
        for _ in range(5):
            self.submit()
        journal = J.load_jobs(self.bdir, self.batch)
        self.assertEqual(len(journal["jobs"]["0"]["attempts"]), 3)
        self.scenario(never_finish=True)
        self.submit()
        status = H.wait_batch(self.bdir, self.state, timeout_s=0, interval_s=0, log=lambda _: None)
        self.assertTrue(status["waiting"])
        self.assertEqual(status["failed"], [])

    def test_fresh_quote_unknown_or_over_confirm_refused(self):
        for scenario in ({"cost": "error"}, {"cost_credits": {"nano_banana_pro": 100}}):
            self.scenario(**scenario)
            with self.assertRaises(H.ArgError):
                self.submit()
        self.assertEqual(self.calls(["generate", "create"]), [])

    def test_gen_pipeline_ingests_and_runs_textcheck(self):
        import outputs as O
        from factory.tests.test_imagecheck import png
        self.scenario(finish_after=1)
        def download(url, dest):
            dest.write_bytes(png(2, 2))
        import textcheck as T
        from production import visible_policy_version
        with patch.object(O.urllib.request, "urlretrieve", side_effect=download), \
                patch.object(O, "check_item", side_effect=lambda item, path: dict(
                    T.compare(T.expected_strings(item), T.expected_strings(item)),
                    engine='synthetic OCR fixture', visible_policy_version=visible_policy_version())) as ocr:
            code, out, err = self.cli("gen", "--batch", str(self.bdir), "--confirm-credits", "8", "--interval", "0")
        self.assertEqual(code, 0, out + err)
        self.assertEqual(ocr.call_count, 4)
        self.assertIn("album 4", out)

    def test_gen_timeout_success_then_resume_without_new_creates(self):
        self.scenario(never_finish=True)
        code, out, err = self.cli("gen", "--batch", str(self.bdir), "--confirm-credits", "8", "--timeout", "0")
        self.assertEqual(code, 0, out + err)
        self.assertIn("waiting 4", out)
        self.scenario(finish_after=1)
        with patch("outputs.urllib.request.urlretrieve", side_effect=OSError("test network disabled")):
            code, out, err = self.cli("gen", "--batch", str(self.bdir), "--confirm-credits", "8", "--timeout", "0")
        self.assertEqual(code, 0, out + err)
        self.assertEqual(len(self.calls(["generate", "create"])), 4)
