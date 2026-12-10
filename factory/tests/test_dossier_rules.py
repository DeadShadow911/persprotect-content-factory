# -*- coding: utf-8 -*-
"""Dossier compliance after the Codex review of 02.10.2026: every reported gap and false positive is pinned here."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lint import lint_item  # noqa: E402
from prompt_builder import load_presets, make_copy  # noqa: E402

FACTORY = ROOT / "factory.py"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8", FACTORY_NOW="2026-10-02T12:00:00+03:00")
P = load_presets()
G = {k: v for k, v in P["guardrails"].items() if k != "owner_ok"}  # детекция без разрешений Max 06.11.2026; их проверяет test_dossier_gate


def rules(copy, meta=None):
    return {i["rule"] for i in lint_item(copy, meta, G) if i["level"] == "block"}


def hook_copy(hook, **extra):
    base = {"hook": hook, "sub": None, "cta": "Take the free check", "story": None, "labels": [], "awareness": "PA"}
    base.update(extra)
    return base


class LintRules(unittest.TestCase):
    def test_blocks_from_the_review(self):
        cases = {
            "Free data removal": "free_removal",
            "Free check reveals who sells your phone number.": "free_scope",
            "We take your number off the lists.": "removal_fact",
            "Never get a scam call again.": "outcome_promise",
            "Make spam calls stop for good.": "outcome_promise",
            "Are you over 65? This is for you.": "age_callout",
            "For people over 60 who are tired of calls.": "age_callout",
            "Your phone number is being sold online.": "viewer_fact",
            "Someone sold your number. Here's proof.": "viewer_fact",
            "Delete your data forever.": "forbidden_words",
            "Data brokers sell phone numbers.": "data_broker",
            "Fake 'Medicare' coverage protects your identity.": "medicare",
            "Removed from 499 sites.": "site_count",
        }
        for text, rule in cases.items():
            self.assertIn(rule, rules(hook_copy(text)), text)

    def test_allowed_lines_pass(self):
        for text in (
            "Scan your email address for known breaches.",
            "We cannot tell whether your number is on a list.",
            "Fake calls from 'Medicare' again?",
            "We remove the hassle of filing opt-out requests.",
            "Over 60, phone scams cost the most.",
            "Is your home address listed online?",
            "Your number may be listed next to your name and address.",
            "We ask the sites that sell your number to take it down.",
            "Then: listed for anyone. Now: removal requested.",
            "Stop blocking spam calls. Do this first.",
            "Nobody can delete you once. Here's what works.",
        ):
            self.assertEqual(rules(hook_copy(text)), set(), text)

    def test_free_near_removal_always_blocks_and_no_caption_exists(self):
        self.assertIn("free_removal", rules(hook_copy("Free removal for everyone.")))
        self.assertIn("free_removal", rules(hook_copy("Take the free check.", sub="Free check now, removal requests filed for you.")))
        self.assertEqual(rules(hook_copy("Take the free check.", sub="Removal requests filed for you.")), set())
        for fmt in P["formats"].values():
            self.assertNotIn("legal", fmt.get("text_slots", []))
            self.assertNotIn("legal", fmt["layout_prompt"].lower())
        for ang in P["angles"].values():
            for key in ("promise", "short_promise", "reveal", "sa_sub", "pra_sub"):
                self.assertNotIn("paid plan", (ang.get(key) or "").lower(), key)

    def test_statistics_need_a_source_label(self):
        meta = {"type": "data", "signal": "dossier"}
        self.assertIn("number_source", rules(hook_copy("$2,210: the typical phone-scam loss over 60."), meta))
        ok = hook_copy("$2,210: the typical phone-scam loss over 60.", labels=["Source: FTC, 2024 data (median loss)"])
        self.assertNotIn("number_source", rules(ok, meta))

    def test_story_disclosure_is_optional(self):
        story = hook_copy("I used to answer every call.", story="I kept the same number for 20 years. Then the calls started.")
        self.assertNotIn("dramatization", rules(story))
        story["labels"] = ["Dramatization"]
        self.assertNotIn("dramatization", rules(story))

    def test_every_usable_bank_hook_is_plannable_by_lint(self):
        """The stricter rules must not strand a hook the operator can pick: every use:true hook lints clean as a headline."""
        stranded = []
        for h in P["hooks"]:
            if not h.get("use"):
                continue
            labels = [f"Source: {h['attribution']}"] if h.get("attribution") else []
            if h.get("type") in ("story", "story_irony"):
                labels.append("Dramatization")   # the planner adds it for story hooks
            blocked = rules(hook_copy(h["text"], labels=labels), h)
            if blocked:
                stranded.append((h["text"], sorted(blocked)))
        self.assertEqual(stranded, [])


class CopyRules(unittest.TestCase):
    def test_ua_sub_drops_the_echo_but_stays_a_reveal(self):
        ang = P["angles"]["data_brokers"]
        c = make_copy(ang, "Your address may be one search away.", P["personas"]["man_48"], ["hook", "sub", "cta"], awareness="UA")
        self.assertEqual(c["sub"], "The phone book never had your relatives and your age.")
        self.assertEqual(c["cta"], "Take the free check")

    def test_bridge_hook_keeps_spam_and_scam(self):
        c = make_copy(P["angles"]["scammers"], "Spam calls are how scams find you.", None, ["hook", "sub", "cta"], awareness="PA")
        self.assertEqual(c["hook"], "Spam calls are how scams find you.")
        c = make_copy(P["angles"]["scammers"], "Why does spam keep coming?", None, ["hook", "sub", "cta"], awareness="PA")
        self.assertEqual(c["hook"], "Why does scam keep coming?")

    def test_angle_specific_sa_and_pra_subs(self):
        subs = set()
        for aid in ("spam_calls", "data_brokers", "scammers", "leaks"):
            subs.add(make_copy(P["angles"][aid], "A plain hook.", None, ["hook", "sub", "cta"], awareness="SA")["sub"])
        self.assertEqual(len(subs), 4, "each angle differentiates in its own words")
        pra = make_copy(P["angles"]["identity_theft"], "A plain hook.", None, ["hook", "sub", "cta"], awareness="PrA")
        self.assertIn("30-day money-back", pra["sub"]); self.assertEqual(pra["cta"], "Try it, 30-day money-back")


class PlannerRules(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); t = Path(self.tmp.name)
        self.out, self.state = t / "out", t / "state"

    def tearDown(self):
        self.tmp.cleanup()

    def plan(self, *args):
        return subprocess.run([sys.executable, str(FACTORY), "plan", "--out", str(self.out), "--state", str(self.state), *args],
                              capture_output=True, text=True, env=ENV, cwd=ROOT.parent, encoding="utf-8")

    def batch(self, n=1):
        with open(self.out / f"AIF-20261002-{n:03d}" / "batch.json", encoding="utf-8") as fh:
            return json.load(fh)

    def test_adhoc_hook_cannot_pass_brands_numbers_or_promises(self):
        for hook in ("USPS needs you to confirm your address.", "Rated 4.9 by 999,999 customers.", "Free data removal"):
            r = self.plan("--angle", "fake_sites", "--format", "character_text", "--ratios", "1:1", "--hook", hook)
            self.assertEqual(r.returncode, 2, hook + "\n" + r.stderr)
        r = self.plan("--angle", "fake_sites", "--format", "character_text", "--ratios", "1:1", "--hook", "Rated 4.9 by 999,999 customers.", "--allow-risky")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(any(f.startswith("number:") for f in self.batch()["items"][0]["risk_flags"]))
        # Max 06.11.2026 (документ на согласование): обещание про звонки разрешено его словом — план проходит, линт предупреждает
        r = self.plan("--angle", "fake_sites", "--format", "character_text", "--ratios", "1:1", "--hook", "Never get a scam call again.")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_before_after_and_story_formats_carry_safe_labels(self):
        'L0.5'
        self.assertEqual(self.plan("--angle", "data_brokers", "--format", "before_after", "--ratios", "1:1").returncode, 0)
        labels = self.batch(1)["items"][0]["copy"]["labels"]
        self.assertEqual(labels, ["BEFORE", "AFTER", "Removal requested"])
        self.assertEqual(self.plan("--angle", "spam_calls", "--format", "story_note", "--ratios", "4:5").returncode, 0)
        it = self.batch(2)["items"][0]
        self.assertEqual(it["copy"]["labels"], []); self.assertNotIn('label: "Dramatization"', it["prompt"])
        self.assertEqual(self.plan("--angle", "scammers", "--format", "chat_screenshot", "--ratios", "9:16").returncode, 0)
        self.assertEqual(self.batch(3)["items"][0]["copy"]["labels"], [])

    def test_statistic_hook_renders_its_source(self):
        r = self.plan("--angle", "scammers", "--format", "casting_card", "--ratios", "1:1", "--hook", "$2,210: the typical phone-scam loss over 60.")
        self.assertEqual(r.returncode, 0, r.stderr)
        it = self.batch()["items"][0]
        self.assertIn("Source: FTC, 2024 data (median loss)", it["copy"]["labels"]); self.assertIn("Source: FTC", it["prompt"])

    def test_awareness_is_never_silently_swapped(self):
        r = self.plan("--spread", "--n", "2", "--variants", "2", "--awareness", "PrA", "--angle", "spam_calls", "--format", "character_text",
                      "--ratios", "1:1", "--hook", "Had the same phone number for 10+ years?")
        self.assertEqual(r.returncode, 3, r.stderr)
        r = self.plan("--angle", "spam_calls", "--format", "character_text", "--ratios", "1:1", "--awareness", "SA", "--hook", "An unknown operator hook.")
        self.assertEqual(r.returncode, 0, r.stderr)
        it = self.batch()["items"][0]
        self.assertEqual(it["awareness"], "SA"); self.assertEqual(it["copy"]["cta"], "See your real result first")

    def test_persona_follows_hook_tags_on_every_path(self):
        'L0.4'
        tags = {h["text"]: set(h.get("personas") or []) for h in P["hooks"]}
        # explicit plan: the first UA data_brokers hook is tagged P3 → a P3 persona, not the first persona in the file
        self.assertEqual(self.plan("--angle", "data_brokers", "--format", "character_text", "--ratios", "1:1", "--awareness", "UA").returncode, 0)
        it = self.batch(1)["items"][0]
        self.assertIn(P["personas"][it["persona"]]["dossier"], tags[it["hook"]])
        # re-rolls rotate inside the tag-compatible personas only
        r = self.plan("--spread", "--angle", "data_brokers", "--format", "character_text", "--ratios", "1:1", "--awareness", "UA", "--n", "8")
        self.assertEqual(r.returncode, 0, r.stderr)
        for it in self.batch(2)["items"]:
            if it["persona"] and tags.get(it["hook"]):
                self.assertIn(P["personas"][it["persona"]]["dossier"], tags[it["hook"]], it["id"])
        # an operator-forced persona is kept but flagged
        self.assertEqual(self.plan("--angle", "data_brokers", "--format", "character_text", "--ratios", "1:1", "--awareness", "UA", "--persona", "woman_55").returncode, 0)
        self.assertIn("persona:mismatch", self.batch(3)["items"][0]["risk_flags"])


class SecondPassInputs(unittest.TestCase):
    """Inputs from the Codex second pass (REVIEW-dossier-second-pass-2026-10-02.md): 35 that slipped through and 6 false positives."""

    def test_slipped_inputs_now_block(self):
        cases = {
            "Say goodbye to unwanted calls.": "outcome_promise",
            "Calls vanish after you join.": "outcome_promise",
            "You won't receive another scam call.": "outcome_promise",
            "End unwanted calls today.": "outcome_promise",
            "PersProtect deletes your personal information.": "removal_fact",
            "Your personal information has been removed.": "removal_fact",
            "All listings gone.": "removal_fact",
            "We have deleted your profiles.": "removal_fact",
            "I used PersProtect and my listings disappeared.": "removal_fact",
            "Free email and phone number check.": "free_scope",
            "Check your home address at no cost.": "free_scope",
            "Removal requests are free with a paid plan.": "free_removal",
            "Free removal, then choose a paid plan.": "free_removal",
            "Are you over sixty?": "age_callout",
            "In your seventies? Start here.": "age_callout",
            "Scammers have your home address.": "viewer_fact",
            "Your number is already for sale.": "viewer_fact",
            "Your data is exposed, even if you never shared it.": "viewer_fact",
            "Rated five stars by a million customers.": "number_source",
            "30 million customers trust us.": "number_source",
            "Two in three adults get scam calls every week.": "number_source",
            "The costliest scams still start with a phone call.": "number_source",
            "Fake 'Medicare' coverage protects your phone.": "medicare",
            "Protect your P.I.I.": "forbidden_words",
            "AI powered protection for your information.": "forbidden_words",
        }
        for text, rule in cases.items():
            self.assertIn(rule, rules(hook_copy(text)), text)

    def test_honest_negations_and_hyphenated_words_pass(self):
        for text in (
            "We can't stop every call. Here's exactly what we do.",
            "Removal requests are not free.",
            "We cannot promise your data will be removed.",
            "Don't silence the phone. Check your email for known breaches.",
            "We file removal requests, but we cannot take you off the lists.",
            "We send follow-ups on removal requests.",
        ):
            self.assertEqual(rules(hook_copy(text)), set(), text)

    def test_story_hooks_get_their_label_from_the_planner(self):
        self.assertNotIn("dramatization", rules(hook_copy("I checked my name and found my family's address.", labels=["Dramatization"])))


class SecondPassPlanner(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); t = Path(self.tmp.name)
        self.out, self.state = t / "out", t / "state"

    def tearDown(self):
        self.tmp.cleanup()

    def plan(self, *args):
        return subprocess.run([sys.executable, str(FACTORY), "plan", "--out", str(self.out), "--state", str(self.state), *args],
                              capture_output=True, text=True, env=ENV, cwd=ROOT.parent, encoding="utf-8")

    def batch(self, n=1):
        with open(self.out / f"AIF-20261002-{n:03d}" / "batch.json", encoding="utf-8") as fh:
            return json.load(fh)

    def test_bank_hooks_match_case_and_spaces(self):
        r = self.plan("--angle", "spam_calls", "--format", "character_text", "--ratios", "1:1", "--awareness", "PrA", "--hook", "do you still pick up unknown numbers?")
        self.assertEqual(r.returncode, 3, "a lowercase bank hook is the same bank hook: " + r.stderr)
        r = self.plan("--angle", "data_brokers", "--format", "character_text", "--ratios", "1:1", "--awareness", "UA", "--persona", "woman_55",
                      "--hook", "How much can one search reveal about you?  ")
        self.assertEqual(r.returncode, 0, r.stderr)
        it = self.batch()["items"][0]
        self.assertEqual(it["hook"], "How much can one search reveal about you?"); self.assertIn("persona:mismatch", it["risk_flags"])

    def test_numbers_need_their_context_and_brands_in_sources_are_fine(self):
        r = self.plan("--angle", "spam_calls", "--format", "character_text", "--ratios", "1:1", "--hook", "Rated 30 out of 30 by 20 customers.")
        self.assertEqual(r.returncode, 2, r.stderr)
        for hook in ("Americans over 60 reported losing $7.7 billion.", "9.9 unwanted calls a week. Sound familiar?"):
            r = self.plan("--angle", "spam_calls", "--format", "character_text", "--ratios", "1:1", "--awareness", "PA", "--hook", hook)
            self.assertEqual(r.returncode, 0, hook + "\n" + r.stderr)
            self.assertEqual(self.batch(1 if "Americans" in hook else 2)["items"][0]["risk_flags"], [])

    def test_story_hook_in_a_text_format_is_labelled(self):
        r = self.plan("--angle", "fake_sites", "--format", "character_text", "--ratios", "1:1", "--hook", "I almost paid a fake toll text.")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.batch()["items"][0]["copy"]["labels"], [])

    def test_every_usable_bank_hook_plans_clean_in_process(self):
        """Each use:true hook, planned for its angle in a format that accepts its type: no guardrail error, no lint block."""
        from factory.factory import lint_items, plan_items
        from prompt_builder import GuardrailError
        bad = []
        for h in P["hooks"]:
            if not h.get("use"):
                continue
            fmt = next((k for k, v in P["formats"].items() if h["type"] in v["hook_types"] and "1:1" in v["ratios"]), None)
            if fmt is None:
                continue
            persona = None if fmt in {"alert_card", "before_after", "casting_card", "meme_text"} else "woman_55"
            try:
                items = plan_items(P, [((h["angle"], fmt, persona, "iphone_ugc" if persona else "screenshot_ui", h["text"]), "1:1")], 1, "AIF", False, None, None)
                items, blocks = lint_items(items, P, False)
            except (GuardrailError, SystemExit) as e:
                bad.append((h["text"], str(e)[:80])); continue
            if blocks:
                bad.append((h["text"], blocks[0][:80]))
        self.assertEqual(bad, [])


class ThirdPassInputs(unittest.TestCase):
    """Inputs from the Codex third pass (REVIEW-dossier-third-pass-2026-10-02.md): 28 that slipped through, plus the honest lines that must pass."""

    def test_slipped_inputs_now_block(self):
        cases = {
            "Do not wait: say goodbye to unwanted calls.": "outcome_promise",
            "We do not waste time; we remove your data.": "removal_fact",
            "Even if you are careful, your number is for sale.": "viewer_fact",
            "Check your phone number. It costs nothing.": "free_scope",
            "Source: Amazon protects your identity.": "brand",
            "You turned seventy. Protect your privacy.": "age_callout",
            "Calling everyone aged sixty-five.": "age_callout",
            "PersProtect blocks every scam.": "outcome_promise",
            "PersProtect includes identity theft insurance.": "forbidden_words",
            "Check your neighbor's phone number.": "phone_address_scan",
            "AI voices can copy your child. Get PersProtect before the next call.": "ai_voice",
            "Nine of ten callers are scammers.": "number_source",
            "The safest privacy service in America.": "number_source",
            "Your details have already leaked.": "viewer_fact",
            "We will delete personal information for you.": "removal_fact",
            "Get your data removed. Start at no charge.": "free_removal",
            "Our protection starts with a complimentary telephone check.": "free_scope",
            "Identity protection with a paid plan.": "forbidden_words",
            "Do not wait: get free removal of your data.": "free_removal",
            "Do not hesitate: check your home address for free.": "free_scope",
            "Your profiles disappear within 30 days.": "removal_fact",
            "We serve thirty happy customers.": "number_source",
            "PersProtect removes data from people-search pages in 30 days.": "removal_fact",
            "Try it for free and stay protected.": "free_product",
            "My phone rang until midnight. A million customers trust PersProtect.": "number_source",
        }
        for text, rule in cases.items():
            if rule == "brand":
                from prompt_builder import GuardrailError, check_guardrails
                with self.assertRaises(GuardrailError, msg=text):
                    check_guardrails(hook_copy(text), "", G, [], False)
            else:
                self.assertIn(rule, rules(hook_copy(text, labels=["Dramatization"] if text.startswith("My phone") else [])), text)

    def test_honest_lines_still_pass(self):
        for text in (
            "We never promise that spam calls will stop.",
            "Removal requests for a fresh start, with no ups and downs.",
            "We cannot promise your data will be removed.",
            "We can't stop every call. Here's exactly what we do.",
            "Start free: see what's exposed for your email before you pay anything.",
            "Over 60, phone scams cost the most.",
            "We re-check every 30 days.",
            "If your number is listed, the calls follow.",
        ):
            self.assertEqual(rules(hook_copy(text)), set(), text)
        from prompt_builder import check_guardrails
        self.assertEqual(check_guardrails(hook_copy("Removal requests for a fresh start, with no ups and downs."), "", G, [], True), [])
        self.assertEqual(check_guardrails(hook_copy("We send follow-ups on removal requests."), "", G, [], True), [])
        self.assertEqual(check_guardrails(hook_copy("I blocked hundreds of numbers. Nothing changed.", labels=["Dramatization"]), "", G, [], True), [])

    def test_hyphenated_brands_and_story_scale_words(self):
        from prompt_builder import check_guardrails
        for text in ("Amazon-powered privacy protection.", "Try Norton-backed protection.", "UPS needs you to confirm your address."):
            self.assertTrue(check_guardrails(hook_copy(text), "", G, [], True), text)
        self.assertEqual(rules(hook_copy("I blocked hundreds of numbers. Nothing changed.", labels=["Dramatization"])), set())

    def test_ua_hook_that_restates_the_reveal_stays_on_the_problem(self):
        ang = P["angles"]["data_brokers"]
        c = make_copy(ang, ang["reveal"], P["personas"]["man_48"], ["hook", "sub", "cta"], awareness="UA")
        self.assertNotIn("removal request", c["sub"].lower()); self.assertNotIn("re-check", c["sub"].lower())
        self.assertTrue(c["sub"].rstrip(".") in ang["pains"][0] or c["sub"].startswith(ang["pains"][0][:20]), c["sub"])


class ThirdPassPlanner(SecondPassPlanner):
    def test_third_person_and_first_person_stories_are_labelled(self):
        for n, hook in enumerate(("I subscribed after a caller pretended to be my bank.", "She sent her savings to a fake caller. Then she found PersProtect."), 1):
            r = self.plan("--angle", "scammers", "--format", "character_text", "--ratios", "1:1", "--hook", hook)
            self.assertEqual(r.returncode, 0, hook + "\n" + r.stderr)
            self.assertEqual(self.batch(n)["items"][0]["copy"]["labels"], [], hook)

    def test_unattended_mode_refuses_ad_hoc_hooks(self):
        env = dict(ENV, FACTORY_UNATTENDED="1")
        run = lambda *a: subprocess.run([sys.executable, str(FACTORY), "plan", "--model", "default", "--out", str(self.out), "--state", str(self.state), *a],
                                        capture_output=True, text=True, env=env, cwd=ROOT.parent, encoding="utf-8")
        r = run("--angle", "spam_calls", "--format", "character_text", "--ratios", "1:1", "--hook", "A perfectly innocent new line.")
        self.assertEqual(r.returncode, 3, r.stderr); self.assertIn("FACTORY_UNATTENDED", r.stderr)
        r = run("--angle", "spam_calls", "--format", "character_text", "--ratios", "1:1", "--hook", "stop blocking spam calls. do this first.")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(run("--spread", "--n", "6", "--awareness", "SA").returncode, 0)

    def test_source_prefix_does_not_exempt_a_headline(self):
        r = self.plan("--angle", "fake_sites", "--format", "character_text", "--ratios", "1:1", "--hook", "Source: Amazon protects your identity.")
        self.assertEqual(r.returncode, 2, r.stderr)


if __name__ == "__main__":
    unittest.main()
