# -*- coding: utf-8 -*-
"""Items 0 and 1 of the strategy review (Max 02.10): persona ages, placements, season, and the ranked hook queue with recipes."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from prompt_builder import load_presets, make_copy, build_prompt  # noqa: E402
from factory.factory import explore_sequence, hook_tier, in_season, pick_hook, rank_hooks, signal_from_stats  # noqa: E402

FACTORY = ROOT / "factory.py"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8", FACTORY_NOW="2026-10-02T12:00:00+03:00")
P = load_presets()


def run(*args, env=None):
    return subprocess.run([sys.executable, str(FACTORY), *args], capture_output=True, text=True, env=env or ENV, cwd=ROOT.parent, encoding="utf-8")


class Item0(unittest.TestCase):
    def test_persona_ages_match_their_labels(self):
        'L1.11'
        self.assertIn("aged 50–62", P["personas"]["man_48"]["look"])
        self.assertIn("aged 40–50", P["personas"]["mom_38"]["look"])
        self.assertIn("aged 45–58", P["personas"]["dad_52"]["look"])

    def test_placements(self):
        self.assertNotIn("3:4", P["models"]["ratios"])
        self.assertEqual(P["models"]["default_ratios"], ["1:1", "9:16", "4:5"])
        r = run("plan", "--spread", "--n", "12", "--ratios", "1:1,9:16,4:5", "--out", str(Path(tempfile.mkdtemp()) / "o"), "--state", str(Path(tempfile.mkdtemp()) / "s"))
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_optional_presets_are_loaded(self):
        self.assertTrue(P["brief"].startswith("PRODUCT:"))
        self.assertTrue(any("free check" in x["yes"].lower() for x in P["style_examples"]))
        self.assertEqual(P["criteria"]["winner"], {"min_purchases": 5, "max_cpa": 80, "note": P["criteria"]["winner"]["note"]})

    def test_medicare_hooks_are_in_season_until_december_7(self):
        med = [h for h in P["hooks"] if h.get("medicare")]
        self.assertGreaterEqual(len(med), 5)
        for h in med:
            self.assertTrue(in_season(h, "2026-10-02")); self.assertTrue(in_season(h, "2026-12-07")); self.assertFalse(in_season(h, "2026-12-08"))
            self.assertEqual(hook_tier(h, "2026-11-01"), 3); self.assertEqual(hook_tier(h, "2026-12-20"), 5)


class HookQueue(unittest.TestCase):
    def test_signals_follow_the_criteria(self):
        c = P["criteria"]
        # Max 06.10: winner = 5+ purchases at CPA <= 80 (was 87); F*CK SPAM CALLS at $82.9 is now proven, not winner
        self.assertEqual(signal_from_stats({"spend": 1326, "purchases": 16, "cpa": 82.9}, c), "proven")
        self.assertEqual(signal_from_stats({"spend": 400, "purchases": 5, "cpa": 80.0}, c), "winner")
        self.assertEqual(signal_from_stats({"spend": 395, "purchases": 5, "cpa": 79.0}, c), "winner")
        self.assertEqual(signal_from_stats({"spend": 7382, "purchases": 75, "cpa": 98.4}, c), "proven")
        self.assertEqual(signal_from_stats({"spend": 350, "purchases": 4, "cpa": 87.5}, c), "promising")
        self.assertEqual(signal_from_stats({"spend": 160, "purchases": 0, "cpa": None}, c), "loser")
        self.assertEqual(signal_from_stats({"spend": 382, "purchases": 2, "cpa": 191}, c), "loser")
        self.assertEqual(signal_from_stats({"spend": 60, "purchases": 1, "cpa": 60}, c), "low_data")

    def test_bank_carries_ids_stats_and_recipes(self):
        'L0.14'
        ids = [h["id"] for h in P["hooks"]]
        self.assertEqual(len(ids), len(set(ids)))
        by_text = {h["text"]: h for h in P["hooks"]}
        fck = by_text["F*CK SPAM CALLS"]
        self.assertEqual(fck["signal"], "proven"); self.assertTrue(fck["use"]); self.assertEqual(fck["stats"]["purchases"], 16); self.assertEqual(fck["meta_risk"], "profanity")
        how = by_text["HOW TO GET RID OF SPAM CALLS"]
        self.assertEqual(how["signal"], "proven"); self.assertEqual(how["stats"]["purchases"], 75); self.assertIn("scene", how["recipe"])
        self.assertEqual(by_text["Was this you?"]["signal"], "proven")
        self.assertEqual(by_text["Remove your number from spam lists"]["signal"], "loser"); self.assertFalse(by_text["Remove your number from spam lists"]["use"])
        self.assertGreaterEqual(sum(1 for h in P["hooks"] if h.get("stats")), 50)
        self.assertEqual(sum(1 for h in P["hooks"] if h.get("recipe")), 5)

    def test_ranking_puts_results_before_drafts(self):
        spam = [h for h in P["hooks"] if h["angle"] == "spam_calls" and h.get("use")]
        ranked = rank_hooks(spam, "2026-10-02")
        # no winner under CPA <= 80 (Max 06.10): both spam-calls results are proven; the queue still puts results before drafts
        self.assertEqual({ranked[0]["text"], ranked[1]["text"]}, {"F*CK SPAM CALLS", "HOW TO GET RID OF SPAM CALLS"})
        tiers = [hook_tier(h, "2026-10-02") for h in ranked]
        self.assertEqual(tiers, sorted(tiers))

    def test_exploration_slots(self):
        proven = [{"text": f"p{i}", "signal": "proven"} for i in range(4)]
        drafts = [{"text": f"d{i}", "signal": "dossier"} for i in range(3)]
        seq = [h["text"] for h in explore_sequence(proven + drafts, 3)]
        self.assertEqual(seq, ["p0", "p1", "d0", "p2", "p3", "d1", "d2"])
        self.assertEqual([h["text"] for h in explore_sequence(drafts, 3)], ["d0", "d1", "d2"])

    def test_pick_hook_takes_the_queue_and_respects_allowed_formats(self):
        first = pick_hook(P, "spam_calls", "alert_card", 0, False)
        self.assertEqual(first, "F*CK SPAM CALLS")
        self.assertEqual(pick_hook(P, "spam_calls", "character_text", 0, False), "HOW TO GET RID OF SPAM CALLS")
        for fmt in ("character_text", "ugc_selfie", "before_after"):
            for k in range(40):
                self.assertNotEqual(pick_hook(P, "spam_calls", fmt, k, False), "F*CK SPAM CALLS", "the PP_056 recipe is pinned to alert_card and meme_text")

    def test_recipe_shapes_copy_and_prompt(self):
        how = next(h for h in P["hooks"] if h["text"] == "HOW TO GET RID OF SPAM CALLS")
        ang, per = P["angles"]["spam_calls"], P["personas"]["woman_55"]
        c = make_copy(ang, how["text"], per, ["hook", "sub", "cta"], awareness="PA", sub_override=how["recipe"]["sub"])
        self.assertIn("still have the number", c["sub"])
        prompt = build_prompt(ang, P["formats"]["character_text"], per, P["styles"]["iphone_ugc"], how["text"], "1:1", c, P["guardrails"], how["recipe"])
        self.assertIn("the moment: she has just picked up yet another unknown call", prompt)
        self.assertIn("caller-vs-hero moment", prompt)

    def test_cli_hook_id_and_rank(self):
        tmp = Path(tempfile.mkdtemp())
        r = run("plan", "--angle", "spam_calls", "--format", "alert_card", "--ratios", "1:1", "--hook-id", "H999", "--out", str(tmp / "o"), "--state", str(tmp / "s"))
        self.assertEqual(r.returncode, 3)
        fck = next(h for h in P["hooks"] if h["text"] == "F*CK SPAM CALLS")
        r = run("plan", "--angle", "spam_calls", "--format", "alert_card", "--ratios", "1:1", "--hook-id", fck["id"], "--out", str(tmp / "o"), "--state", str(tmp / "s"))
        self.assertEqual(r.returncode, 0, r.stderr)
        it = json.load(open(tmp / "o" / "AIF-20261002-001" / "batch.json", encoding="utf-8"))["items"][0]
        self.assertEqual(it["hook_id"], fck["id"]); self.assertEqual(it["signal"], "proven"); self.assertIn("profanity", it["risk_flags"])
        r = run("hooks", "rank", "--angle", "spam_calls")
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = [l for l in r.stdout.splitlines() if l.startswith("H")]
        self.assertTrue(lines[0].split()[1] == "proven" and any("F*CK" in l for l in lines[:2]), lines[:2])
        r = run("hooks", "refresh")
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("0 hook(s) changed", r.stdout)

    def test_spread_starts_with_proven_hooks_and_explores(self):
        tmp = Path(tempfile.mkdtemp())
        r = run("plan", "--spread", "--angle", "spam_calls", "--n", "12", "--out", str(tmp / "o"), "--state", str(tmp / "s"))
        self.assertEqual(r.returncode, 0, r.stderr)
        b = json.load(open(tmp / "o" / "AIF-20261002-001" / "batch.json", encoding="utf-8"))
        signals = [i["signal"] for i in b["items"]]
        self.assertIn("proven", signals)  # no winner in the bank under CPA <= 80 (Max 06.10)
        self.assertTrue(any(s in ("dossier", "test", "plan", "draft") for s in signals), "exploration slots keep untested hooks in the mix: " + str(signals))
        self.assertEqual(len({i["ratio"] for i in b["items"]}), 3, "placements rotate: " + str({i["ratio"] for i in b["items"]}))


if __name__ == "__main__":
    unittest.main()
