# -*- coding: utf-8 -*-
"""BRIEF-35 learning loop: ports of the CP book rules, file-level honesty, snapshot integrity. No network."""
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import learn as L  # noqa: E402

RULE = L.criteria()["cp_result"]


def metrics(**kw):
    m = dict(spend=0, impressions=0, clicks=0, leads=0, purchases=0)
    m.update(kw)
    return L.aggregate([m])


def snapshot(ads, registry=(), weekly=(), admin_ok=True, date="2026-10-05"):
    return dict(schema=2, date=date, observed_at=date + "T10:00:00+03:00",
                sources=dict(posthog=dict(ok=True), admin=dict(ok=admin_ok)), ads=list(ads), weekly=list(weekly),
                registry=list(registry), stripe=[], competitors={})


def ad(name, spend, purchases, ad_id=None, status="PAUSED", clicks=None, leads=None, first="2026-09-01", last="2026-09-20"):
    return dict(name=name, id=ad_id or name, status=status, spend=spend, purchases=purchases, clicks=clicks if clicks is not None else spend,
                leads=leads if leads is not None else max(1, spend // 10), impressions=spend * 20, first_day=first, last_day=last)


def reg(name, **tags):
    quiz = tags.pop("quiz", "spam")
    return dict(name=name, media_type=tags.pop("media_type", "video"), quiz=quiz, tags=tags)


class ConceptIdPort(unittest.TestCase):
    """Vectors from tests/concept_sync.test.js — the CP book and the factory must group files the same way."""

    def test_concept_id_of(self):
        cases = {"PP_38-100_SPAMCALLS_banner_TYPO_pzh_pzh_1x1_000542": "PP_38", "PP_036_v1.mp4": "PP_036", "PP_042.21": "PP_042",
                 "PP_9": "PP_9", "pp_017_v1 (1).mp4": "PP_017", "c4_video_spam_competitor": None,
                 "PP_GW_husband_joke_v1_blue": "GW3b", "PP_GW_husband_joke_v2_1x1.png": "GW3b", "PP_GW8a_v3": "GW8a",
                 "PP_GW8ab_v1": None, "PP_GW_wasthisyou_v4_9x16.png": "GW18", "pp_gw_casting_v1": "GW8b", "PP_015_v1.mp4": "PP_015",
                 "PP_076_GA4_v6": "PP_076"}
        for name, want in cases.items():
            with self.subTest(name=name):
                self.assertEqual(L.concept_id_of(name), want)

    def test_factory_ids_and_names(self):
        self.assertEqual(L.factory_id_of("AIF_039_v9_1x1.png"), "AIF_039_v9_1x1")
        self.assertEqual(L.factory_id_of("VIV_002_v1.mp4"), "VIV_002_v1")
        self.assertIsNone(L.factory_id_of("PP_036_v3.mp4"))
        self.assertEqual(L.norm_name("PP_036_v3.mp4"), L.norm_name("pp_036_v3 (1).MP4"))
        self.assertEqual(L.group_key("c4_video_spam_competitor"), "OTHER:c4_video_spam_competitor")


class ScoreResultPort(unittest.TestCase):
    """Vectors from tests/concept_sync.test.js (scoreResult)."""

    def test_dash_early(self):
        self.assertEqual(L.score_result(metrics(), RULE)["score"], L.DASH)
        self.assertEqual(L.score_result(metrics(spend=RULE["min_spend_early"] - 1, clicks=1, leads=0), RULE)["score"], L.DASH)
        sp = RULE["min_spend_early"] + 10
        self.assertEqual(L.score_result(metrics(spend=sp, clicks=sp, leads=-(-sp // 10)), RULE)["score"], L.DASH)

    def test_cpa_decides(self):
        base = dict(spend=1200, clicks=1200, leads=120, purchases=12)
        self.assertEqual(L.score_result(metrics(**base), RULE)["score"], "3")
        r = L.score_result(metrics(**dict(base, clicks=int(base["spend"] // RULE["max_cpc"]) - 1)), RULE)
        self.assertEqual(r["score"], "3")
        self.assertTrue(any(w.startswith("CPC") for w in r["warns"]))
        self.assertEqual(L.score_result(metrics(**dict(base, leads=int(base["spend"] // RULE["max_cpl"]) - 1)), RULE)["score"], "3")
        self.assertEqual(L.score_result(metrics(**dict(base, purchases=int(base["spend"] // RULE["max_cpa"]) - 1)), RULE)["score"], "1")

    def test_early_fail_and_spend_without_purchase(self):
        sp = RULE["min_spend_early"] + 10
        self.assertEqual(L.score_result(metrics(spend=sp, clicks=int(sp // RULE["max_cpc"]) - 1, leads=100), RULE)["score"], "1")
        r = L.score_result(metrics(spend=RULE["max_cpa"] + 20, clicks=200, leads=20), RULE)
        self.assertEqual(r["score"], "1")
        self.assertTrue(any(f.startswith("0 покупок") for f in r["fails"]))

    def test_tiers(self):
        def passing(sp):
            return metrics(spend=sp, clicks=sp, leads=-(-sp // 10), purchases=-(-sp // 100))
        for sp, want in ((500, "2"), (1500, "3"), (6000, "4"), (25000, "5"), (90, "2")):
            with self.subTest(spend=sp):
                self.assertEqual(L.score_result(passing(sp), RULE)["score"], want)

    def test_rule_matches_concept_sync_gs(self):
        gs = Path(os.environ.get("FACTORY_PROJECT_ROOT") or HERE.parent) / "sheets" / "concept_sync.gs"
        if not gs.exists():
            self.skipTest("sheets/concept_sync.gs not next to this factory copy")
        block = re.search(r"RULE:\s*\{(.*?)\n  \},", gs.read_text(encoding="utf-8"), re.S).group(1)
        num = lambda k: float(re.search(rf"{k}:\s*([\d.]+)", block).group(1))  # noqa: E731
        self.assertEqual(num("minSpendEarly"), RULE["min_spend_early"])
        self.assertEqual(num("maxCpc"), RULE["max_cpc"])
        self.assertEqual(num("maxCpl"), RULE["max_cpl"])
        self.assertEqual(num("maxCpa"), RULE["max_cpa"])
        tiers = [[int(a), int(b)] for a, b in re.findall(r"\[(\d+),\s*(\d+)\]", re.search(r"tiers:\s*\[(.*)\]", block).group(1))]
        self.assertEqual(tiers, RULE["tiers"])


class Analysis(unittest.TestCase):
    def test_file_level_tags_are_not_lent_to_siblings(self):
        """Codex REVIEW-35 #6: the winning version keeps its own tags; nine losing siblings do not take its purchases."""
        ads = [ad("PP_100_v1.mp4", 1000, 20)] + [ad(f"PP_100_v{i}.mp4", 100, 0) for i in range(2, 11)]
        registry = [reg("PP_100_v1", hook_type="curiosity_gap", emotion="interested")] + \
                   [reg(f"PP_100_v{i}", hook_type="shock_fact", emotion="fear") for i in range(2, 11)]
        a = L.analyze(snapshot(ads, registry))
        c = next(c for c in a["concepts"] if c["id"] == "PP_100")
        self.assertEqual(c["best_version"]["name"], "PP_100_v1.mp4")
        self.assertEqual(c["tag_mix"]["hook_type"]["value"], "mixed")
        shock = L.slice_row(a, "hook_type", "shock_fact")
        self.assertEqual(shock["purchases"], 0)
        self.assertEqual(L.slice_row(a, "hook_type", "curiosity_gap")["purchases"], 20)

    def test_leader_label_and_without_leader(self):
        ads = [ad("PP_1_v1", 1000, 18), ad("PP_2_v1", 300, 1), ad("PP_3_v1", 300, 1)]
        registry = [reg("PP_1_v1", style="ai_spokesperson"), reg("PP_2_v1", style="ai_spokesperson"), reg("PP_3_v1", style="ai_spokesperson")]
        r = L.slice_row(L.analyze(snapshot(ads, registry)), "style", "ai_spokesperson")
        self.assertEqual(r["leader"], "PP_1")
        self.assertTrue(r["label"].startswith("держится на PP_1"))
        self.assertAlmostEqual(r["cpa_without_leader"], 300.0)

    def test_robust_label_needs_independent_concepts(self):
        ads = [ad(f"PP_{i}_v1", 500, 5) for i in range(1, 5)]
        registry = [reg(f"PP_{i}_v1", emotion="interested") for i in range(1, 5)]
        self.assertEqual(L.slice_row(L.analyze(snapshot(ads, registry)), "emotion", "interested")["label"], "повторяется на 4 концептах")

    def test_without_admin_no_tag_slices(self):
        a = L.analyze(snapshot([ad("PP_1_v1", 500, 5)], [reg("PP_1_v1", emotion="fear")], admin_ok=False))
        self.assertFalse(a["tags_ok"])
        self.assertEqual(a["slices"], {})
        self.assertIn("срезы по тегам недоступны", L.render_report(a))

    def test_trend_windows_do_not_overlap(self):
        weeks = {"2026-08-31": (500, 6), "2026-09-07": (500, 6), "2026-09-21": (300, 0), "2026-09-28": (300, 0)}  # Mondays (PostHog mode 1)
        t = L.trend_of(weeks, "2026-10-05", {"weeks": 2, "cpa_ratio": 1.5, "min_spend": 150})
        self.assertEqual(t["recent_weeks"], ["2026-09-21", "2026-09-28"])
        self.assertEqual(t["earlier"]["purchases"], 12)
        self.assertEqual(t["state"], "ухудшение")
        self.assertEqual(L.trend_of({"2026-08-31": (500, 6)}, "2026-10-05", {})["state"], "не крутится")

    def test_hook_evidence_by_tagged_text(self):
        ads = [ad("PP_036_v3.mp4", 2000, 20), ad("PP_036_v1.mp4", 500, 0)]
        registry = [reg("PP_036_v3", hook_text="HOW TO GET RID OF SPAM CALLS"), reg("PP_036_v1", hook_text="HOW TO GET RID OF SCAMERS")]
        a = L.analyze(snapshot(ads, registry))
        ev = L.hook_evidence(a, "How to get rid of spam calls")
        self.assertEqual(ev["purchases"], 20)
        self.assertEqual(ev["files"], ["PP_036_v3.mp4"])
        self.assertIsNone(L.hook_evidence(a, "short"))
        # a longer on-screen text that merely starts with the hook is a different creative (Codex impl #8)
        b = L.analyze(snapshot([ad("PP_7_v1", 500, 10)], [reg("PP_7_v1", hook_text="Your data is sold secretly")]))
        self.assertIsNone(L.hook_evidence(b, "Your data is sold"))
        self.assertEqual(L.hook_evidence(b, "Your data is sold secretly")["purchases"], 10)

    def test_seasons(self):
        w = {"from": "10-15", "to": "12-07"}
        self.assertEqual(L.season_state(w, "10-05"), "soon")
        self.assertEqual(L.season_state(w, "11-01"), "on")
        self.assertIsNone(L.season_state(w, "06-01"))
        self.assertEqual(L.season_state({"from": "12-20", "to": "01-10"}, "01-05"), "on")


class Sync(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state = Path(self.tmp.name)

    def test_posthog_failure_keeps_old_snapshot(self):
        def boom():
            raise OSError("network down")
        code = L.sync(self.state, fetchers=dict(posthog=boom), log=lambda *_: None)
        self.assertEqual(code, L.EXIT_RESULTS)
        self.assertIsNone(L.load_latest(self.state))

    def test_inconsistent_posthog_is_refused(self):
        code = L.sync(self.state, fetchers=dict(posthog=lambda: ([ad("PP_1_v1", 100, 1, ad_id="1")], [dict(ad_id="1", week="2026-09-01", spend=10, purchases=1)])),
                      log=lambda *_: None)
        self.assertEqual(code, L.EXIT_RESULTS)
        self.assertIsNone(L.load_latest(self.state))

    def test_orphan_weekly_rows_are_reported(self):
        ads = [ad("PP_1_v1", 100, 1, ad_id="1")]
        weekly = [dict(ad_id="1", week="2026-09-01", spend=100, purchases=1), dict(ad_id="zzz", week="2026-09-01", spend=106.28, purchases=0)]
        c = L.check_posthog(ads, weekly)
        self.assertTrue(c["ok"])
        self.assertEqual(c["orphans"]["spend"], 106.28)
        self.assertFalse(L.check_posthog(ads, [dict(ad_id="1", week="2026-09-01", spend=150, purchases=1)])["ok"])

    def test_old_snapshot_completeness_is_recomputed(self):
        """Codex fix Ф7 / impl #8: orphans are shown for snapshots without a stored check; a repeated ad id counts once."""
        ads = [ad("PP_1_v1", 100, 1, ad_id="1"), ad("PP_1_v1", 100, 1, ad_id="1")]
        weekly = [dict(ad_id="1", week="2026-09-01", spend=100, purchases=1), dict(ad_id="zz", week="2026-09-01", spend=50, purchases=0)]
        a = L.analyze(dict(snapshot(ads, [reg("PP_1_v1")]), weekly=weekly))
        self.assertEqual(a["totals"]["spend"], 100)
        self.assertEqual(a["completeness"]["duplicate_ad_ids"], 1)
        self.assertEqual(a["completeness"]["check"]["orphans"]["spend"], 50)
        text = L.render_report(a)
        self.assertIn("без карточки", text)
        self.assertIn("повторных строк", text)

    def test_pins_survive_pruning(self):
        snap = dict(schema=2, date="2026-10-05", ads=[], weekly=[], registry=[], sources={})
        sha = L.pin_snapshot(self.state, snap)
        for i in range(12):
            L.save_snapshot(self.state, dict(snap, date=f"2026-11-{i + 1:02d}"))
        self.assertEqual(L.load_pin(self.state, sha)["date"], "2026-10-05")

    def test_admin_failure_is_recorded_not_hidden(self):
        def no_admin(**_):
            raise RuntimeError("401")
        ads = [ad("PP_1_v1", 100, 1, ad_id="1")]
        weekly = [dict(ad_id="1", week="2026-09-01", spend=100, purchases=1)]
        code = L.sync(self.state, fetchers=dict(posthog=lambda: (ads, weekly), admin=no_admin, competitors=lambda: {}), today="2026-10-05",
                      log=lambda *_: None)
        self.assertEqual(code, 0)
        snap = L.load_latest(self.state)
        self.assertFalse(snap["sources"]["admin"]["ok"])
        self.assertEqual(L.load_snapshot(self.state, sha256=L.snapshot_hash(snap))["date"], "2026-10-05")

    def test_registry_parser_counts_broken_records(self):
        rec = json.dumps({"drive": {"title": "PP_1_v1"}, "media": {"type": "video"}, "tags": {"hook_type": "question"}}, separators=(",", ":"))
        chunk = json.dumps(rec + ' {"drive":{"title": broken')[1:-1]
        recs, skipped = L.parse_registry(f'self.__next_f.push([1,"{chunk}"])')
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0]["drive"]["title"], "PP_1_v1")
        self.assertEqual(skipped, 1)

    def test_no_network_outside_sync(self):
        import ast
        tree = ast.parse((HERE / "learn.py").read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name not in ("posthog_query",):
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Import):
                        self.assertNotIn("urllib.request", [n.name for n in sub.names], node.name)


if __name__ == "__main__":
    unittest.main()
