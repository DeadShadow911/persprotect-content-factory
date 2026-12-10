# -*- coding: utf-8 -*-
"""Offline tests for the planner side of the static creative factory (no network)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FACTORY = ROOT / "factory" / "factory.py"
sys.path.insert(0, str(ROOT / "factory"))
from prompt_builder import ID_RE, GuardrailError, apply_word_rule, check_guardrails, load_presets, make_copy  # noqa: E402

ENV = dict(os.environ, FACTORY_NOW="2026-10-02T12:00:00+03:00", PYTHONIOENCODING="utf-8")


def run(*args, cwd=None):
    return subprocess.run([sys.executable, str(FACTORY), *args], capture_output=True, text=True, env=ENV, cwd=cwd or ROOT, encoding="utf-8")


def strip_ids(items):
    # BRIEF-29 adds provenance for repeats; the prompt selection remains deterministic.
    return [{k: v for k, v in it.items() if k not in ("id", "concept", "repeat_of")} for it in items]


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); t = Path(self.tmp.name)
        self.out, self.state = t / "out", t / "state"

    def tearDown(self):
        self.tmp.cleanup()

    def _plan(self, *args):
        # Historical paid planner checks keep an explicit Higgsfield profile.
        if "--model" not in args: args = (*args, "--model", "default")
        return run("plan", "--out", str(self.out), "--state", str(self.state), *args)

    def _batch(self, n=1):
        with open(self.out / f"AIF-20261002-{n:03d}" / "batch.json", encoding="utf-8") as fh:
            return json.load(fh)

    # --- casting: dossier persona tags ---
    def test_persona_matches_hook_dossier_tags(self):
        """A hook tagged for dossier personas (P1..P4) is cast with a persona carrying one of those tags; untagged hooks never get the non-buyer dating persona."""
        p = load_presets()
        tags = {h["text"]: set(h.get("personas") or []) for h in p["hooks"]}
        for n, aw in enumerate(("UA", "PA", "SA"), 1):
            self.assertEqual(self._plan("--spread", "--n", "12", "--awareness", aw).returncode, 0, aw)
            for it in self._batch(n)["items"]:
                if not it["persona"]:
                    continue
                dossier = p["personas"][it["persona"]].get("dossier")
                self.assertIsNotNone(dossier, f"{it['id']}: non-buyer persona {it['persona']} cast by default")
                if tags.get(it["hook"]):
                    self.assertIn(dossier, tags[it["hook"]], f"{it['id']}: {it['persona']} ({dossier}) cast for a hook tagged {sorted(tags[it['hook']])}")
        tagged = [it for n in (1, 2, 3) for it in self._batch(n)["items"] if it["persona"] and tags.get(it["hook"])]
        self.assertGreater(len(tagged), 0, "no tagged hook was cast with a persona; the check never ran")

    # --- determinism, ids, numbering ---
    def test_plan_deterministic_and_ids(self):
        self.assertEqual(self._plan("--spread", "--n", "12").returncode, 0)
        self.assertEqual(self._plan("--spread", "--n", "12").returncode, 0)
        b1, b2 = self._batch(1), self._batch(2)
        self.assertEqual(strip_ids(b1["items"]), strip_ids(b2["items"]))
        self.assertEqual([it["repeat_of"] for it in b2["items"]], [it["id"] for it in b1["items"]])
        for it in b1["items"]:
            self.assertRegex(it["id"], ID_RE)
            self.assertIn(f'"{it["hook"]}"', it["prompt"])
            self.assertIn(it["ratio"], it["prompt"])
            self.assertNotIn("{", it["prompt"])

    def test_numbering_reserved_across_planned_batches(self):
        self._plan("--spread", "--n", "6"); self._plan("--spread", "--n", "6")
        c1 = {i["concept"] for i in self._batch(1)["items"]}
        c2 = {i["concept"] for i in self._batch(2)["items"]}
        self.assertFalse(c1 & c2, "second batch reused concept ids of the first one")
        self.assertEqual(min(c2), f"AIF_{len(c1) + 1:03d}")

    def test_spread_ids_unique_and_ratios_compatible(self):
        self._plan("--spread", "--n", "24", "--ratios", "1:1")
        b = self._batch()
        ids = [i["id"] for i in b["items"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(ids), 24)
        fmts = load_presets()["formats"]
        for it in b["items"]:
            self.assertIn(it["ratio"], fmts[it["format"]]["ratios"], it["id"])

    def test_concept_numbering_continues_from_registry(self):
        self.state.mkdir(parents=True)
        (self.state / "registry.json").write_text(json.dumps({"items": {}, "next_concept": 7}), encoding="utf-8")
        self._plan("--angle", "spam_calls", "--format", "character_text", "--persona", "woman_55", "--style", "iphone_ugc", "--ratios", "1:1,9:16", "--variants", "2")
        b = self._batch()
        self.assertEqual([i["id"] for i in b["items"]], ["AIF_007_v1_1x1", "AIF_007_v2_1x1", "AIF_007_v1_9x16", "AIF_007_v2_9x16"])

    # --- spread content ---
    def test_spread_coverage_hooks_fit_no_losers(self):
        self._plan("--spread", "--n", "12")
        b = self._batch()
        self.assertEqual(len(b["items"]), 12, "--n counts creatives, not combos")
        self.assertGreaterEqual(len({i["ratio"] for i in b["items"]}), 2, "spread cycles over requested ratios")
        self.assertGreaterEqual(len({i["angle"] for i in b["items"]}), 5)
        self.assertGreaterEqual(len({i["format"] for i in b["items"]}), 4)
        p = load_presets()
        hooks = {h["text"]: h for h in p["hooks"]}
        self.assertFalse({i["hook"] for i in b["items"]} & {t for t, h in hooks.items() if not h.get("use", True)})
        for it in b["items"]:
            self.assertTrue(hooks[it["hook"]]["type"] != "casting" or it["format"] == "casting_card", it["id"])

    def test_spread_restricted_to_angle_and_format(self):
        r = self._plan("--spread", "--angle", "scammers", "--format", "chat_screenshot", "--n", "4")
        self.assertEqual(r.returncode, 0, r.stderr)
        b = self._batch()
        self.assertEqual(len(b["items"]), 4)
        self.assertEqual({i["angle"] for i in b["items"]}, {"scammers"})
        self.assertEqual({i["format"] for i in b["items"]}, {"chat_screenshot"})
        self.assertTrue(all(isinstance(i["copy"]["story"], list) for i in b["items"]))
        self.assertEqual(len({i["id"] for i in b["items"]}), 4)

    def test_explicit_plan_defaults_style_and_persona(self):
        r = self._plan("--angle", "scammers", "--format", "chat_screenshot", "--variants", "2", "--ratios", "1:1,9:16")
        self.assertEqual(r.returncode, 0, r.stderr)
        b = self._batch()
        self.assertEqual(b["items"][0]["style"], "screenshot_ui")
        self.assertEqual([i["ratio"] for i in b["items"]], ["9:16", "9:16"])  # 1:1 is not allowed for chat_screenshot

    # --- guardrails ---
    def test_guardrail_brand_case_insensitive_and_numbers(self):
        r = self._plan("--angle", "leaks", "--format", "meme_text", "--hook", "APPLE sold your data")
        self.assertEqual(r.returncode, 2)
        r = self._plan("--angle", "leaks", "--format", "meme_text", "--hook", "APPLE sold your data", "--allow-risky")
        self.assertEqual(r.returncode, 0)
        self.assertIn("brand:Apple", self._batch()["items"][0]["risk_flags"])
        r = self._plan("--angle", "leaks", "--format", "meme_text", "--hook", "Your data is on 999 sites")
        self.assertEqual(r.returncode, 2, "a site count is blocked by the dossier lint even inside the hook")
        r = self._plan("--angle", "spam_calls", "--format", "meme_text", "--hook", "3 years blocking spam calls like an idiot")
        self.assertEqual(r.returncode, 0, "a plain number inside the hook itself is allowed: " + r.stderr)
        p = load_presets()
        with self.assertRaises(GuardrailError):
            check_guardrails({"hook": "Check exposure", "sub": "Remove 999 sites"}, "Check exposure", p["guardrails"], [], False)
        flags = check_guardrails({"hook": "Check exposure", "sub": "Remove 999 sites"}, "Check exposure", p["guardrails"], [], True)
        self.assertIn("number:999", flags)

    def test_casting_card_flagged_and_word_rule(self):
        # the age call-out hook is policy-blocked by the dossier lint; it can only be planned explicitly with --allow-risky, and keeps its flags
        r = self._plan("--angle", "data_brokers", "--format", "casting_card", "--hook", "WOMEN AGED 55+ — FREE PRIVACY CHECK", "--include-losers")
        self.assertEqual(r.returncode, 2, r.stderr)
        r = self._plan("--angle", "data_brokers", "--format", "casting_card", "--hook", "WOMEN AGED 55+ — FREE PRIVACY CHECK", "--include-losers", "--allow-risky")
        self.assertEqual(r.returncode, 0, r.stderr)
        flags = self._batch()["items"][0]["risk_flags"]
        self.assertIn("personal_attributes", flags); self.assertTrue(any(f.startswith("lint:") for f in flags), flags)
        # the default casting hook is now a compliant identity/statistic hook
        r = self._plan("--angle", "spam_calls", "--format", "casting_card")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("AGED", self._batch(2)["items"][0]["hook"])
        p = load_presets()
        copy = make_copy(p["angles"]["scammers"], "Scammers don't guess. They buy your details.", p["personas"]["grandpa_68"], ["hook", "sub", "story", "cta"])
        self.assertNotIn("spam", json.dumps(copy).lower())
        self.assertEqual(apply_word_rule("SpAm messages and SPAM calls", "scammers"), "Scam messages and SCAM calls")

    # --- argument validation (exit 3) ---
    def test_bad_arguments_exit_3(self):
        self.assertEqual(self._plan("--spread", "--ratios", "2:1").returncode, 3)
        self.assertEqual(self._plan("--spread", "--n", "0").returncode, 3)
        self.assertEqual(self._plan("--spread", "--ratios", ",").returncode, 3)
        self.assertEqual(self._plan("--spread", "--model", "bogus").returncode, 3)
        self.assertEqual(self._plan("--spread", "--prefix", "../escape").returncode, 3)
        self.assertEqual(self._plan("--angle", "spam_calls", "--format", "meme_text", "--hook", "If you like spam calls, keep scrolling.").returncode, 3)
        self.assertEqual(self._plan("--angle", "spam_calls", "--format", "chat_screenshot", "--ratios", "1:1").returncode, 3)
        self.assertFalse(self.out.exists() and any(self.out.iterdir()))

    def test_presets_hash_and_verdicts(self):
        self._plan("--spread", "--n", "3")
        b = self._batch()
        self.assertRegex(b["presets_hash"], r"^[0-9a-f]{12}$")
        bdir = self.out / "AIF-20261002-001"
        ids = [i["id"] for i in b["items"]]
        (bdir / "verdicts.json").write_text(json.dumps({ids[0]: "approve", ids[1]: "reject", "AIF_999_v1_1x1": "approve"}), encoding="utf-8")
        self.assertEqual(run("verdicts", "--batch", str(bdir), "--state", str(self.state)).returncode, 4, "unknown id must be rejected")
        # a verdict needs a result: ingest first, then judge
        res = [{"index": i, "job_id": f"00000000-0000-4000-8000-00000000000{i}", "status": "completed", "url": f"https://192.0.2.1/{i}.png", "error": None} for i in range(3)]
        (bdir / "results.json").write_text(json.dumps(res), encoding="utf-8")
        self.assertEqual(run("ingest", "--batch", str(bdir), "--state", str(self.state), "--no-download").returncode, 0)
        (bdir / "verdicts.json").write_text(json.dumps({ids[0]: "approve", ids[1]: "reject"}), encoding="utf-8")
        r = run("verdicts", "--batch", str(bdir), "--state", str(self.state))
        self.assertEqual(r.returncode, 0, r.stderr)
        reg = json.load(open(self.state / "registry.json", encoding="utf-8"))
        self.assertEqual(reg["items"][ids[0]]["verdict"], "approve")
        self.assertEqual(reg["items"][ids[1]]["verdict"], "reject")
        # re-ingest of the same results keeps the verdict
        self.assertEqual(run("ingest", "--batch", str(bdir), "--state", str(self.state), "--no-download").returncode, 0)
        reg = json.load(open(self.state / "registry.json", encoding="utf-8"))
        self.assertEqual(reg["items"][ids[0]]["verdict"], "approve")

    # --- spread contract: exactly n items, honest ratios, safe numbering ---
    def test_spread_exact_n_with_rerolls(self):
        # a scarce selection (the usable leaks hooks that fit alert_card × 2 ratios) must still yield exactly n items
        p = load_presets()
        fit = [h for h in p["hooks"] if h["angle"] == "leaks" and h.get("use", True) and h["type"] in p["formats"]["alert_card"]["hook_types"]]
        u = 2 * len(fit)
        self.assertGreater(u, 0); self.assertLess(u, 12)
        r = self._plan("--spread", "--angle", "leaks", "--format", "alert_card", "--n", str(u + 4))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("re-rolls", r.stderr)
        b = self._batch()
        self.assertEqual(len(b["items"]), u + 4)
        self.assertEqual([i["reroll"] for i in b["items"]], [False] * u + [True] * 4)
        self.assertEqual(len({i["prompt"] for i in b["items"]}), u + 4, "re-rolls vary the style, so prompts differ")
        self.assertFalse(any(i["same_prompt"] for i in b["items"]))
        r = self._plan("--spread", "--n", "12", "--variants", "2")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(self._batch(2)["items"]), 12, "--n is the exact number of items even with --variants")

    def test_spread_ratio_strictness(self):
        r = self._plan("--spread", "--format", "chat_screenshot", "--ratios", "1:1", "--n", "2")
        self.assertEqual(r.returncode, 3, "explicit format that cannot render the requested ratio must fail")
        r = self._plan("--spread", "--ratios", "1:1", "--n", "12")
        self.assertEqual(r.returncode, 0, r.stderr)
        b = self._batch()
        self.assertEqual({i["ratio"] for i in b["items"]}, {"1:1"})
        self.assertFalse({"chat_screenshot", "story_note", "ugc_selfie"} & {i["format"] for i in b["items"]})

    def test_corrupted_or_foreign_batches(self):
        self._plan("--spread", "--n", "2")
        # a valid batch with another prefix is ignored by our counter
        first = self._batch(1); foreign = self.out / "AIF-20261002-900"; foreign.mkdir()
        fitems = [dict(it, id=it["id"].replace("AIF_", "FOO_"), concept=it["concept"].replace("AIF_", "FOO_")) for it in first["items"]]
        (foreign / "batch.json").write_text(json.dumps(dict(first, batch_id="x", items=fitems)), encoding="utf-8")
        r = self._plan("--spread", "--n", "2")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self._batch(2)["items"][0]["concept"], "AIF_003", "foreign prefixes must not move our counter")
        # a partial/corrupt batch file blocks planning (it could hide numbers)
        for name, text in (("AIF-20261002-901", "{not json"), ("AIF-20261002-902", json.dumps({"batch_id": "x", "items": [{"id": "AIF_999999_v1_1x1"}]}))):
            bad = self.out / name; bad.mkdir(); (bad / "batch.json").write_text(text, encoding="utf-8")
            r = self._plan("--spread", "--n", "2")
            self.assertEqual(r.returncode, 3, name); self.assertIn(name, r.stderr)
            (bad / "batch.json").unlink(); bad.rmdir()
        # a portrait style can not be forced onto a no-person format
        self.assertEqual(self._plan("--angle", "spam_calls", "--format", "alert_card", "--style", "editorial").returncode, 3)

    def test_labels_pass_through_word_rule_and_guardrails(self):
        p = load_presets()
        copy = make_copy(p["angles"]["scammers"], "Scammers don't guess.", None, ["hook", "sub", "cta"], "paragraph", ["BEFORE", "SpAm", "APPLE"])
        self.assertEqual(copy["labels"], ["BEFORE", "Scam", "APPLE"])
        with self.assertRaises(GuardrailError):
            check_guardrails(copy, "Scammers don't guess.", p["guardrails"], [], False)
        self._plan("--angle", "data_brokers", "--format", "before_after", "--ratios", "1:1", "--disclosure", "allow")
        prompt = self._batch()["items"][0]["prompt"]
        for label in ("BEFORE", "AFTER", "Removal requested"):
            self.assertIn(f'label: "{label}"', prompt)
        self.assertNotIn('label: "Removed"', prompt, "removal is requested, never shown as done (dossier 14)")

    def test_credit_cap(self):
        r = self._plan("--spread", "--n", "48")
        self.assertEqual(r.returncode, 3, "48 items at 1-2 credits exceed the 60-credit default cap")
        self.assertIn("--max-credits", r.stderr)
        self.assertEqual(list(self.out.glob("AIF-*")), [], "no batch written above the cap")
        self.assertEqual(self._plan("--spread", "--n", "48", "--max-credits", "120").returncode, 0)
        self.assertEqual(len(self._batch()["items"]), 48)

    def test_validate_batch_requires_consumer_fields(self):
        from core import validate_batch
        self._plan("--spread", "--n", "2")
        b = self._batch()
        validate_batch(json.loads(json.dumps(b)))
        for key in ("style", "persona", "hook"):
            broken = json.loads(json.dumps(b)); del broken["items"][0][key]
            with self.assertRaises(ValueError, msg=key):
                validate_batch(broken)
        broken = json.loads(json.dumps(b)); del broken["created"]
        with self.assertRaises(ValueError):
            validate_batch(broken)

    def test_awareness_copy_without_disclaimer(self):
        from prompt_builder import make_copy
        p = load_presets()
        ang, per = p["angles"]["spam_calls"], p["personas"]["woman_55"]
        slots = ["hook", "sub", "cta"]
        ua = make_copy(ang, "Had the same phone number for 10+ years?", per, slots, awareness="UA")
        self.assertEqual(ua["sub"], ang["reveal"] if ang["reveal"].endswith(".") else ang["reveal"] + ".")
        self.assertEqual(ua["cta"], "Take the free check"); self.assertNotIn("legal", ua)
        sa = make_copy(ang, "Stop blocking spam calls. Do this first.", per, slots, awareness="SA")
        self.assertIn("re-check every 30 days", sa["sub"]); self.assertEqual(sa["cta"], "See your real result first")
        pra = make_copy(ang, "See your results before you pay a cent", per, slots, awareness="PrA")
        self.assertIn("30-day money-back", pra["cta"])
        self.assertNotIn("data broker", (sa["sub"] + ua["sub"]).lower(), "plain words per the dossier: sites that sell your number")
        # the planned prompt carries the persona's situation and no disclaimer caption (Max 02.10.2026)
        self._plan("--spread", "--angle", "spam_calls", "--format", "character_text", "--n", "1")
        it = self._batch()["items"][0]
        self.assertNotIn("paid plan", it["prompt"].lower()); self.assertNotIn("caption", it["prompt"].lower())
        self.assertIn("the moment:", it["prompt"]); self.assertEqual(it["awareness"], "PA")
        r = self._plan("--angle", "spam_calls", "--format", "character_text", "--hook", "Had the same phone number for 10+ years?", "--awareness", "PrA")
        self.assertEqual(r.returncode, 3, "a bank hook written for UA cannot be planned as PrA: " + r.stderr)
        self.assertIn("written for UA", r.stderr)

    def test_missing_results_exit_4(self):
        self._plan("--spread", "--n", "2")
        r = run("ingest", "--batch", str(self.out / "AIF-20261002-001"), "--state", str(self.state))
        self.assertEqual(r.returncode, 4)


if __name__ == "__main__":
    unittest.main()
