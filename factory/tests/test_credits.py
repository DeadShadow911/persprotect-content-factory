# -*- coding: utf-8 -*-
"""Offline tests for credit reconciliation (estimated vs. real Higgsfield transactions)."""
import sys
import io
from contextlib import contextmanager, redirect_stdout
from types import SimpleNamespace
from unittest.mock import patch
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import credits
from credits import batch_window, reconcile  # noqa: E402

NAMES = {"nano_banana_pro": ["Nano Banana Pro", "Nano Banana 2"], "gpt_image_2_5": ["GPT Image 2.5 Flare"]}


def item(i, model, cost):
    return {"index": i, "id": f"AIF_00{i + 1}_v1_1x1", "model": model, "est_credits": cost}


class CreditsTests(unittest.TestCase):
    def setUp(self):
        self.batch = {"batch_id": "B", "items": [item(0, "nano_banana_pro", 2), item(1, "gpt_image_2_5", 1.5), item(2, "gpt_image_2_5", 1.5), item(3, "gpt_image_2_5", 1.5)]}
        self.journal = {"jobs": {str(i): {"job_id": f"{i}0000000-0000-4000-8000-000000000000", "status": "completed",
                                           "attempts": [{"at": "2026-10-02T13:01:05+03:00", "outcome": "pending"}],
                                           "submitted_at": "2026-10-02T13:01:05+03:00", "updated_at": "2026-10-02T13:02:30+03:00"} for i in range(4)}}
        self.tx = [
            {"display_name": "GPT Image 2.5 Flare", "credits": -1.5, "action": "spend", "created_at": "2026-10-02T10:01:41.9Z"},
            {"display_name": "Nano Banana Pro", "credits": -2, "action": "spend", "created_at": "2026-10-02T10:01:41.6Z"},
            {"display_name": "GPT Image 2.5 Flare", "credits": -1.5, "action": "spend", "created_at": "2026-10-02T10:01:41.1Z"},
            {"display_name": "GPT Image 2.5 Flare", "credits": -1.5, "action": "spend", "created_at": "2026-10-02T10:01:40.6Z"},
            {"display_name": "Seedance 2.5", "credits": -21, "action": "spend", "created_at": "2026-10-02T10:02:00Z"},       # someone else's video, in window
            {"display_name": "Nano Banana 2", "credits": -1.5, "action": "spend", "created_at": "2026-10-02T08:50:44Z"},    # outside the window
            {"display_name": "Grant", "credits": 100, "action": "grant", "created_at": "2026-10-02T10:01:50Z"},
        ]

    def test_window_is_timezone_aware(self):
        lo, hi = batch_window(self.journal)
        self.assertEqual(lo.utcoffset().total_seconds(), 3 * 3600)
        self.assertLess(lo, hi)

    def test_reconcile_matches_by_model_in_window(self):
        r = reconcile(self.batch, self.journal, self.tx, NAMES)
        self.assertEqual((r["submitted_items"], r["matched"], r["unmatched_items"]), (4, 4, 0))
        self.assertEqual((r["estimated"], r["actual"], r["delta"]), (6.5, 6.5, 0.0))
        self.assertTrue(r["confirmed"])
        self.assertEqual(r["foreign_spend_in_window"], 21.0, "the video is in the window but not our model → reported, not counted")
        self.assertEqual(len(r["foreign"]), 1)

    def test_unmatched_when_transactions_page_is_short(self):
        r = reconcile(self.batch, self.journal, self.tx[:2], NAMES)
        self.assertEqual(r["unmatched_items"], 2); self.assertEqual(r["actual"], 3.5)

    def test_price_drift_is_visible(self):
        self.batch["items"][1]["est_credits"] = 1.0
        r = reconcile(self.batch, self.journal, self.tx, NAMES)
        self.assertEqual(r["delta"], 0.5)

    def test_no_attempts(self):
        with self.assertRaises(ValueError):
            reconcile(self.batch, {"jobs": {}}, self.tx, NAMES)

    def test_same_model_extra_spend_is_ambiguous(self):
        self.batch["items"] = self.batch["items"][:1]
        own = self.tx[1]
        foreign = dict(own, credits=-7, created_at="2026-10-02T10:01:00Z")
        r = reconcile(self.batch, self.journal, [foreign, own], NAMES)
        self.assertFalse(r["confirmed"])
        self.assertIsNone(r["actual"])
        self.assertIsNone(r["delta"])
        self.assertEqual([tx["credits"] for tx in r["candidates"]], [7, 2])
        self.assertEqual(r["matched"], 0)
        self.assertIn("ambiguous: 2 candidates for 1 items of nano_banana_pro in the window", r["note"])
        self.assertIn("shared account", r["note"])
        exact = reconcile(self.batch, self.journal, [own], NAMES)
        self.assertTrue(exact["confirmed"])
        self.assertEqual(exact["actual"], 2)

    def test_command_locks_read_reconcile_write_and_reports_ambiguity(self):
        events = []
        bdir = Path("test-batch")
        @contextmanager
        def lock(path):
            self.assertEqual(path, bdir)
            events.append("enter")
            self.journal["concurrent_update"] = "preserved"
            yield
            events.append("exit")
        def read(path, default):
            if path.name == "jobs.json":
                events.append("read")
                self.assertEqual(events, ["enter", "read"])
                return self.journal.copy()
            return self.tx
        def write(path, journal):
            events.append("write")
            self.assertEqual(journal["concurrent_update"], "preserved")
            self.assertIn("credits", journal)
        original = credits.reconcile
        def reconcile_locked(*args):
            events.append("reconcile")
            return original(*args)
        for ambiguous in (False, True):
            events.clear()
            if ambiguous:
                self.tx.append(dict(self.tx[1], credits=-7))
            with patch.object(credits, "_batch", return_value=self.batch), patch.object(Path, "exists", return_value=True), \
                 patch.object(credits, "read_json", side_effect=read), patch.object(credits, "write_json", side_effect=write), \
                 patch.object(credits, "state_lock", lock), patch.object(credits, "reconcile", side_effect=reconcile_locked), \
                 patch.object(credits, "load_presets", return_value={"models": {"display_names": NAMES}}), redirect_stdout(io.StringIO()) as out:
                self.assertEqual(credits.cmd_credits(SimpleNamespace(batch=str(bdir), transactions="transactions.json")), 5 if ambiguous else 0)
            self.assertEqual(events, ["enter", "read", "reconcile", "write", "exit"])
            if ambiguous:
                self.assertIn("ambiguous: 2 candidates for 1 items of nano_banana_pro", out.getvalue())


if __name__ == "__main__":
    unittest.main()
