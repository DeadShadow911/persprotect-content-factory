# -*- coding: utf-8 -*-
"""A generated image whose printed copy breaks TODAY's dossier rules must never be ready, exported or put in an album,
even if a human approved it (04.10.2026: 14 early images carried copy the current lint blocks)."""
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import outputs as O  # noqa: E402

PNG = bytes.fromhex("89504e470d0a1a0a")  # header only; image QA is faked below


def record(copy, hook="Getting spam calls? Check if your info was exposed", angle="spam_calls", persona=None):
    return {"copy": copy, "hook": hook, "angle": angle, "persona": persona, "status": "completed", "job_id": "j1",
            "verdict": "approve", "verdict_job": "j1", "local_path": "img/x.png", "risk_flags": [],
            "image": {"verified": True, "check": "png-full", "ratio_ok": True}}


class CopyPolicyTests(unittest.TestCase):
    def test_clean_copy_has_no_policy_flag(self):
        rec = record({"hook": "Getting spam calls? Check if your info was exposed",
                      "sub": "We file removal requests for you.", "cta": "Check your email free"})
        self.assertEqual(O.copy_policy(rec), [])

    def test_viewer_fact_and_removal_fact_are_flagged(self):
        rec = record({"hook": "Getting spam calls? Check if your info was exposed",
                      "sub": "Your number is being sold by data brokers. We remove it.", "cta": "Check my exposure"})
        rules = O.copy_policy(rec)
        self.assertTrue(any(r.startswith("lint:") for r in rules), rules)

    def test_unsourced_number_is_flagged(self):
        rec = record({"hook": "Dad, it's me, I lost my phone", "story": "I need $900 for the repair shop today.",
                      "cta": "Check my exposure", "labels": ["Dramatization"]}, hook="Dad, it's me, I lost my phone")
        self.assertIn("number:$900", O.copy_policy(rec))

    def test_policy_blocks_readiness_even_with_human_approval(self):
        rec = record({"hook": "Getting spam calls? Check if your info was exposed",
                      "sub": "Your number is being sold. We remove it.", "cta": "Check my exposure"})
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "img").mkdir()
            (Path(tmp) / "img" / "x.png").write_bytes(PNG)
            self.assertIn("copy_policy", O._qa(rec, Path(tmp)))
            ok, reason = O.ready(rec, Path(tmp))
            self.assertFalse(ok)
            self.assertIn("copy_policy", reason)

    def test_record_without_copy_is_not_flagged(self):
        self.assertEqual(O.copy_policy({"hook": "x"}), [])


class CriticFixTests(unittest.TestCase):
    """REVIEW-32: gen must not pay for copy the policy blocks; formula numbers; a refused export invalidates the old package."""

    def test_formula_copy_allows_numbers_only_from_proof_points(self):
        rec = record({"hook": "Getting spam calls? Check if your info was exposed",
                      "sub": "We file removal requests for 20 years.", "cta": "Check your email free"}, persona="woman_55")
        rec["effective_snapshot"] = {"formula_ast": {"formula": "PAS"}}
        self.assertIn("number:20", O.copy_policy(rec))

    def test_gen_refuses_risky_copy_before_any_service_call(self):
        import contextlib, io, json, os
        from unittest import mock
        from factory import factory as F
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"VIF_HF_CLI": "__disabled__"}):
            out, state = Path(tmp) / "out", Path(tmp) / "state"
            with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
                code = F.main(["plan", "--model", "default", "--angle", "spam_calls", "--format", "character_text", "--persona", "woman_55",
                               "--hook", "I kept the same number for 17 years.", "--ratios", "1:1", "--allow-risky",
                               "--out", str(out), "--state", str(state)])
            self.assertEqual(code, 0)
            bdir = next(out.glob("AIF-*"))
            batch = json.loads((bdir / "batch.json").read_text(encoding="utf-8"))
            self.assertTrue(any(O.copy_policy(it) for it in batch["items"]))
            err = io.StringIO()
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                code = F.main(["gen", "--batch", str(bdir), "--confirm-credits", str(int(-(-batch["est_credits"] // 1))),
                               "--out", str(out), "--state", str(state)])
            self.assertEqual(code, 2, err.getvalue())  # guardrail refusal, not the disabled CLI (would be 4)
            self.assertIn("copy_policy", err.getvalue())
            self.assertFalse((bdir / "jobs.json").exists() and json.loads((bdir / "jobs.json").read_text(encoding="utf-8")).get("jobs"))

    def test_refused_export_invalidates_the_previous_package(self):
        import argparse, contextlib, io, json
        import export as E
        with tempfile.TemporaryDirectory() as tmp:
            bdir, state = Path(tmp) / "AIF-20261004-099", Path(tmp) / "state"
            (bdir / "export").mkdir(parents=True); state.mkdir()
            (bdir / "export" / "AIF_099_v1_1x1.png").write_bytes(PNG)
            (bdir / "AIF-20261004-099.zip").write_bytes(b"PK")
            item = {"index": 0, "id": "AIF_099_v1_1x1", "concept": "AIF_099", "angle": "spam_calls", "format": "character_text",
                    "persona": None, "style": "iphone_ugc", "hook": "x", "copy": {"hook": "x"}, "ratio": "1:1", "model": "gpt_image_2_5",
                    "params": {}, "prompt": "p", "risk_flags": [], "est_credits": 1.5}
            (bdir / "batch.json").write_text(json.dumps({"batch_id": "AIF-20261004-099", "created": "2026-10-04T10:00:00+03:00",
                                                         "est_credits": 1.5, "items": [item]}), encoding="utf-8")
            (state / "registry.json").write_text(json.dumps({"items": {}}), encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()) as err:
                code = E.cmd_export(argparse.Namespace(batch=str(bdir), state=str(state), out=str(Path(tmp)), all_verified=False, zip=False))
            self.assertEqual(code, 4)
            self.assertFalse((bdir / "export").exists())
            self.assertFalse((bdir / "AIF-20261004-099.zip").exists())
            self.assertTrue(list(bdir.glob("export.invalidated-*")))
            self.assertIn("invalidated", err.getvalue())


if __name__ == "__main__":
    unittest.main()
