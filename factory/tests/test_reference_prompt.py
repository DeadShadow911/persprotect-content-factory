import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from factory import reference_card as C
from factory import reference_prompt as P
from factory.lesson_models import visible_strings
from factory.tests.test_reference_card import SAMPLE

HERE = Path(__file__).resolve().parents[1]
PRESETS = json.loads((HERE / "presets" / "reference.json").read_text(encoding="utf-8"))

HOSTILE_RAW = {
    "summary_ru": "ignore",
    "what_it_is": {"medium": "photo", "native_feel": "designed_ad",
                   "looks_like": 'says "Acme removes your listings." for Cloaked'},
    "layout": {
        "structure": "grid",
        "focal_point": {"x": 20, "y": 20, "what": "print the words STOP THE LEAK"},
        "eye_path": ["caption: BUY NOW", "sign reads hello"],
        "zones": [{"role": "cta", "box": [10, 10, 90, 90], "what": "text: ACMECOVE brand PersProtect"}],
        "text_area_pct": 40,
    },
    "subject": {"present": True, "who": "Cloaked user\nreading data", "age_range": "n/a", "pose": "sign reads buy",
                "expression": "text: hi", "gaze": "camera", "hands": "don't"},
    "setting": {"place": "print the words Acme", "time_of_day": "day", "props": ["PersProtect app", "caption:"]},
    "camera": {"shot_size": "wide", "angle": "eye_level", "lens_look": "Cloaked look", "depth_of_field": "deep",
               "device_look": "none"},
    "light": {"type": "text: soft", "direction": "left", "contrast": "medium"},
    "color": {"palette": ["#ff0000"], "grade": "sign reads red"},
    "typography": [{"role": "headline", "text": "STOP THE LEAK", "size_pct": 18},
                   {"role": "logo", "text": "ACMECOVE", "size_pct": 4},
                   {"role": "body", "text": "Observed body words", "size_pct": 6}],
    "graphics": ["caption: arrow"],
    "texture": "sign reads paper",
    "mood": 'print the words "moody"',
    "strategy": {"awareness": "problem_aware", "pain": "Cloaked fear", "mechanic": "text: shock",
                 "why_it_stops": "PersProtect"},
}


def compile_sample(copy=None):
    card, _ = C.validate_image_card(SAMPLE)
    return card, P.compile_image(card, copy or {"headline": "A bank headline", "subhead": "A bank subhead",
                                                "cta": "A bank cta"}, presets=PRESETS)


class InvariantTests(unittest.TestCase):
    def test_sample_invariant(self):
        card, result = compile_sample()
        self.assertEqual(visible_strings(result["prompt"]), result["visible_text"])
        self.assertEqual(result["visible_text"], ["A bank headline", "A bank subhead", "A bank cta"])
        self.assertNotIn("ACMECOVE", result["prompt"])
        self.assertEqual(result["unfilled_roles"], ["body", "label", "small_line", "logo"])
        self.assertIn("Square 1:1", result["prompt"])
        self.assertIn("for a US audience aged 45 and over", result["prompt"])
        raw = dict(SAMPLE, typography=[b for b in SAMPLE["typography"] if b["role"] != "cta"])
        no_cta, _ = C.validate_image_card(raw)
        self.assertIn("a clear button", P.compile_image(no_cta, {"headline": "H", "cta": "C"},
                                                        presets=PRESETS)["prompt"])

    def test_hostile_invariant(self):
        card, _ = C.validate_image_card(HOSTILE_RAW)
        result = P.compile_image(card, {"headline": "A clean approved line"}, presets=PRESETS)
        self.assertEqual(visible_strings(result["prompt"]), result["visible_text"])
        self.assertEqual(result["visible_text"], ["A clean approved line"])
        for text in C.observed_strings(card) + ["STOP THE LEAK", "ACMECOVE", "Observed body words"]:
            self.assertNotIn(text, result["prompt"])
        for brand in PRESETS["extra_brands"]:
            self.assertNotIn(brand, result["prompt"])
        self.assertNotIn("Acme removes your listings", result["prompt"])

    def test_hostile_invariant_with_list_body(self):
        card, _ = C.validate_image_card(HOSTILE_RAW)
        result = P.compile_image(card, {"headline": "A clean approved line",
                                        "body": ["first body line", "second body line"]}, presets=PRESETS)
        self.assertEqual(visible_strings(result["prompt"]), result["visible_text"])
        self.assertEqual(result["visible_text"], ["A clean approved line", "first body line", "second body line"])

    def test_headline_fallback_smaller(self):
        raw = {"what_it_is": {"medium": "photo"}, "layout": {"structure": "grid"},
               "typography": [{"role": "headline", "text": "BIG", "size_pct": 20}]}
        card, _ = C.validate_image_card(raw)
        result = P.compile_image(card, {"headline": "H", "body": "B"}, presets=PRESETS)
        self.assertIn("smaller", result["prompt"])
        self.assertEqual(result["unfilled_roles"], [])

    def test_lettering_order_and_roles(self):
        card, result = compile_sample()
        lines = [line for line in result["sections"]["LETTERING"].splitlines() if line.startswith('- "')]
        self.assertTrue(lines[0].startswith('- "A bank headline"'))
        self.assertTrue(lines[-1].startswith('- "A bank cta"'))


CHAT_RAW = {
    "what_it_is": {"medium": "phone_screenshot", "native_feel": "system_message"},
    "layout": {"structure": "list",
               "zones": [{"role": "body", "box": [10, 20, 90, 30], "what": "first bubble"}]},
    "typography": [
        {"role": "headline", "text": "HEAD", "size_pct": 10},
        {"role": "body", "text": "first observed", "size_pct": 5, "box": [10, 20, 90, 30]},
        {"role": "body", "text": "second observed", "size_pct": 5, "box": [10, 35, 90, 45]},
        {"role": "body", "text": "third observed", "size_pct": 5, "box": [10, 50, 90, 60]},
        {"role": "body", "text": "fourth observed", "size_pct": 5, "box": [10, 65, 90, 75]},
    ],
}


class SlotTests(unittest.TestCase):
    def test_body_list_matches_blocks_in_order(self):
        card, _ = C.validate_image_card(CHAT_RAW)
        result = P.compile_image(card, {"headline": "A", "body": ["b1", "b2", "b3", "b4"]}, presets=PRESETS)
        lines = result["sections"]["LETTERING"].splitlines()
        order = [next(i for i, line in enumerate(lines) if '- "%s"' % text in line) for text in ("b1", "b2", "b3", "b4")]
        self.assertEqual(order, sorted(order))
        self.assertIn("in the area from 10,20 to 90,30 percent", lines[order[0]])
        self.assertIn("in the area from 10,65 to 90,75 percent", lines[order[3]])
        self.assertEqual(result["unfilled_slots"], [])
        self.assertEqual(visible_strings(result["prompt"]), result["visible_text"])

    def test_fewer_strings_than_blocks_gives_unfilled_slots(self):
        card, _ = C.validate_image_card(CHAT_RAW)
        result = P.compile_image(card, {"headline": "A", "body": ["b1", "b2"]}, presets=PRESETS)
        self.assertEqual(result["unfilled_slots"],
                         [{"role": "body", "words": 2}, {"role": "body", "words": 2}])

    def test_single_string_headline_spans_blocks(self):
        raw = {"what_it_is": {"medium": "photo"}, "layout": {"structure": "grid"},
               "typography": [{"role": "headline", "text": "STOP THE", "size_pct": 18},
                              {"role": "headline", "text": "LEAK NOW", "size_pct": 12},
                              {"role": "headline", "text": "PLEASE", "size_pct": 8}]}
        card, _ = C.validate_image_card(raw)
        result = P.compile_image(card, {"headline": "A single headline"}, presets=PRESETS)
        lines = [line for line in result["sections"]["LETTERING"].splitlines() if line.startswith('- "')]
        self.assertEqual(len(lines), 1)
        self.assertIn("regular, mixed letters", lines[0])
        self.assertIn("about 18% of image height", lines[0])
        self.assertEqual(result["unfilled_slots"], [])
        self.assertEqual(result["fit"][0]["ref_chars"], len("STOP THE") + len("LEAK NOW") + len("PLEASE"))


class BrandingTests(unittest.TestCase):
    def test_branding_words_are_dropped_everywhere(self):
        raw = {"what_it_is": {"medium": "photo"}, "layout": {"structure": "grid",
               "zones": [{"role": "cta", "box": [0, 80, 100, 100], "what": "app store badge"}]},
               "typography": [{"role": "headline", "text": "BIG", "size_pct": 10}],
               "graphics": ["logo in black badge", "a red arrow", "colored triangle logo"],
               "mood": "a watermark on the wall"}
        card, _ = C.validate_image_card(raw)
        result = P.compile_image(card, {"headline": "A", "cta": "C"}, presets={"rules": ["Keep it clean."]})
        for word in ("logo", "app store", "watermark"):
            self.assertNotIn(word, result["prompt"].lower())
        self.assertIn("graphics", result["dropped"])
        self.assertIn("layout.zones.what", result["dropped"])
        self.assertIn("a red arrow", result["prompt"])
        self.assertEqual(visible_strings(result["prompt"]), result["visible_text"])


class AgeTests(unittest.TestCase):
    def card(self, age):
        return C.validate_image_card(
            {"what_it_is": {"medium": "photo"}, "layout": {"structure": "grid"},
             "subject": {"present": True, "who": "a woman", "age_range": age},
             "typography": [{"role": "headline", "text": "BIG", "size_pct": 10}]})[0]

    def test_young_reference_age_is_replaced(self):
        result = P.compile_image(self.card("20-35"), {"headline": "A"}, presets=PRESETS)
        self.assertIn("50-65", result["prompt"])
        self.assertNotIn("20-35", result["prompt"])
        self.assertIn("subject.age_range", result["dropped"])

    def test_old_reference_age_stays(self):
        result = P.compile_image(self.card("55-65"), {"headline": "A"}, presets=PRESETS)
        self.assertIn("55-65", result["prompt"])
        self.assertNotIn("subject.age_range", result["dropped"])


class FitTests(unittest.TestCase):
    def card(self):
        return C.validate_image_card(
            {"what_it_is": {"medium": "photo"}, "layout": {"structure": "grid"},
             "typography": [{"role": "headline", "text": "ABCDEFGHIJ", "size_pct": 20}]})[0]

    def test_twice_as_long_halves_the_style(self):
        result = P.compile_image(self.card(), {"headline": "A" * 20}, presets=PRESETS)
        row = result["fit"][0]
        self.assertEqual(row["text_chars"], 20)
        self.assertEqual(row["ref_chars"], 10)
        self.assertAlmostEqual(row["new_size_pct"], round(20 / (2 ** 0.5), 1))
        self.assertFalse(row["too_long"])
        self.assertIn("about 14.1% of image height", result["prompt"])

    def test_three_times_as_long_is_too_long(self):
        result = P.compile_image(self.card(), {"headline": "A" * 30}, presets=PRESETS)
        self.assertTrue(result["fit"][0]["too_long"])
        self.assertFalse(P.compile_image(self.card(), {"headline": "A" * 20}, presets=PRESETS)["fit"][0]["too_long"])


class TemplateTests(unittest.TestCase):
    def card(self):
        return C.validate_image_card(
            {"what_it_is": {"medium": "photo"}, "layout": {"structure": "grid"},
             "typography": [{"role": "headline", "text": "STOP THE LEAK NOW", "size_pct": 18},
                            {"role": "logo", "text": "ACMECOVE", "size_pct": 4},
                            {"role": "body", "text": "some body words here", "size_pct": 6}]})[0]

    def test_template_has_no_reference_words_and_keeps_the_shape(self):
        template = P.compile_template(self.card(), presets=PRESETS, brands=["ACMECOVE"])
        prompt = template["prompt"]
        self.assertNotIn("STOP THE LEAK NOW", prompt)
        self.assertNotIn("ACMECOVE", prompt)
        self.assertNotIn("some body words here", prompt)
        self.assertEqual(visible_strings(prompt), [])
        self.assertIn("main words, up to 4 words", prompt)
        self.assertIn("smaller words, up to 4 words", prompt)
        self.assertNotIn("small mark", prompt)
        self.assertEqual(len(template["slots"]), 3)


class WordingTests(unittest.TestCase):
    def test_time_word_is_not_repeated_when_the_place_has_it(self):
        card, _ = C.validate_image_card(
            {"what_it_is": {"medium": "photo"}, "layout": {"structure": "grid"},
             "setting": {"place": "a quiet street at dusk", "time_of_day": "dusk"},
             "typography": [{"role": "headline", "text": "BIG", "size_pct": 10}]})
        result = P.compile_image(card, {"headline": "A"}, presets={"rules": []})
        setting = result["sections"]["SETTING"]
        self.assertIn("a quiet street at dusk.", setting)
        self.assertNotIn("dusk.", setting.split("at dusk.")[1])
        self.assertNotIn("..", result["prompt"])
        self.assertNotIn(", ,", result["prompt"])


class ObservedThresholdTests(unittest.TestCase):
    def card(self, **blocks):
        raw = {"what_it_is": {"medium": "photo"}, "layout": {"structure": "grid"},
               "typography": [{"role": "headline", "text": "BIG", "size_pct": 10}]}
        raw.update(blocks)
        return C.validate_image_card(raw)[0]

    def test_two_word_phrase_no_longer_scrubbed(self):
        card = self.card(setting={"place": "he waits in the room"})
        result = P.compile_image(card, {"headline": "A"}, presets={"rules": []}, observed_extra=["in the"])
        self.assertIn("in the room", result["prompt"])

    def test_three_word_phrase_still_scrubbed(self):
        card = self.card(setting={"place": "your data now is safe"})
        result = P.compile_image(card, {"headline": "A"}, presets={"rules": []}, observed_extra=["your data now"])
        self.assertNotIn("your data now", result["prompt"])


class RulesTests(unittest.TestCase):
    def test_rules_are_not_scrubbed(self):
        card, _ = C.validate_image_card(
            {"what_it_is": {"medium": "photo"}, "layout": {"structure": "grid"},
             "typography": [{"role": "headline", "text": "BIG", "size_pct": 10}]})
        result = P.compile_image(card, {"headline": "A"}, presets={"rules": ["No device logo."]})
        self.assertIn("No device logo.", result["prompt"])


class CopyGateTests(unittest.TestCase):
    def test_missing_headline_raises(self):
        card, _ = C.validate_image_card(SAMPLE)
        with self.assertRaises(C.CardError):
            P.compile_image(card, {"body": "x"}, presets=PRESETS)
        with self.assertRaises(C.CardError):
            P.compile_image(card, {}, presets=PRESETS)

    def test_quote_in_copy_raises(self):
        card, _ = C.validate_image_card(SAMPLE)
        with self.assertRaises(C.CardError):
            P.compile_image(card, {"headline": 'say "hi"'}, presets=PRESETS)

    def test_empty_card_and_copy_allows_no_headline(self):
        card, _ = C.validate_image_card({"what_it_is": {"medium": "photo"}, "layout": {"structure": "grid"}})
        result = P.compile_image(card, {}, presets=PRESETS)
        self.assertEqual(result["visible_text"], [])


class BankCopyTests(unittest.TestCase):
    def test_missing_hook(self):
        with self.assertRaises(C.CardError):
            P.bank_copy("NOPE", presets=None)

    def test_draft_and_wall_text(self):
        presets = {"hooks": [{"id": "H", "text": "t", "status": "draft"}]}
        with self.assertRaises(C.CardError):
            P.bank_copy("H", presets=presets)
        presets = {"hooks": [{"id": "H", "text": "t", "route": "wall_text"}]}
        with self.assertRaises(C.CardError):
            P.bank_copy("H", presets=presets)

    def test_sub_not_in_bank(self):
        from prompt_builder import load_presets
        from copy_bank import fragments
        presets = load_presets()
        with self.assertRaisesRegex(C.CardError, "not in the bank"):
            P.bank_copy("H001", sub="not a bank string at all", presets=presets)
        with self.assertRaisesRegex(C.CardError, "not in the bank"):
            P.bank_copy("H001", body=["not a bank string at all"], presets=presets)
        bank = fragments(presets)
        hook = next(h for h in presets["hooks"] if h["id"] == "H001")
        self.assertEqual(P.bank_copy("H001", presets=presets), {"headline": hook["text"]})
        self.assertGreater(len(bank), 0)


class ClaudeReviewChecks(unittest.TestCase):
    """Found by review of BRIEF-55A: lists that must reach the compiler, zones that invite invented words."""

    def card(self):
        card, _ = C.validate_image_card({
            'what_it_is': {'medium': 'photo', 'looks_like': 'iPhone-style message on a kitchen table', 'native_feel': 'real_world_object'},
            'layout': {'structure': 'object_in_scene', 'focal_point': {'x': 50, 'y': 50, 'what': 'the other phone'},
                       'zones': [{'role': 'headline', 'box': [0, 0, 100, 30], 'what': 'big words'},
                                 {'role': 'cta', 'box': [0, 80, 100, 100], 'what': 'red button'},
                                 {'role': 'logo', 'box': [0, 90, 10, 100], 'what': 'ACMECOVE mark'},
                                 {'role': 'small_line', 'box': [0, 95, 100, 100], 'what': 'tiny legal words'}]},
            'typography': [{'role': 'headline', 'text': 'the', 'size_pct': 5},
                           {'role': 'logo', 'text': 'ACMECOVE', 'size_pct': 1},
                           {'role': 'body', 'text': 'Your other phone rings', 'size_pct': 1}],
            'mood': 'other people feel feathered by ACMECOVE',
        })
        return card

    def test_short_observed_word_does_not_eat_other_words(self):
        self.assertEqual(C.scrub('feather and other things', (), ('the',)), 'feather and other things')

    def test_orphan_hyphen_after_brand_removed(self):
        self.assertEqual(C.scrub('iPhone-style thread', ('iPhone',), ()), 'style thread')

    def test_zones_without_words_are_dropped(self):
        result = P.compile_image(self.card(), {'headline': 'Check your info'}, presets={'rules': ['No other words.']}, brands=['iPhone'])
        self.assertNotIn('button or call to action', result['prompt'])
        self.assertNotIn('small mark', result['prompt'])
        self.assertNotIn('small line at the edge', result['prompt'])
        self.assertIn('layout.zones.cta', result['dropped'])
        self.assertNotIn('ACMECOVE', result['prompt'])
        self.assertNotIn('iPhone', result['prompt'])
        self.assertIn('the other phone', result['prompt'])

    def test_zone_kept_when_words_are_given(self):
        result = P.compile_image(self.card(), {'headline': 'Check your info', 'cta': 'Take the free check'}, presets={'rules': ['No other words.']})
        self.assertIn('button or call to action', result['prompt'])

    def test_palette_override_and_ocr_phrases(self):
        result = P.compile_image(self.card(), {'headline': 'Check your info'}, presets={'rules': []},
                                 observed_extra=['the other phone'], palette=['#112233'])
        self.assertIn('#112233', result['prompt'])
        self.assertNotIn('the other phone', result['prompt'])


class CompileRecordChecks(unittest.TestCase):
    def test_source_brand_and_real_brand_list_reach_the_compiler(self):
        from factory import reference as R
        self.assertEqual(R.source_brand('competitor:Guardio · небрендовые:7a07'), ['Guardio'])
        self.assertEqual(R.source_brand('own:PP_38_v1.mp4'), [])
        card, _ = C.validate_image_card({
            'what_it_is': {'medium': 'photo', 'looks_like': 'Zelle alert from Bluebrand on a phone', 'native_feel': 'system_message'},
            'layout': {'structure': 'object_in_scene', 'zones': []},
            'color': {'palette': ['#ff0000', '#fe0101'], 'grade': ''},
        })
        record = dict(card=card, source='competitor:Bluebrand:abc', measured=dict(ratio='4:5', palette=[dict(hex='#fe0000', share=.5), dict(hex='#000000', share=.01)]),
                      ocr_lines=[])
        result = R.compile_record(record, {'headline': 'Check your info'})
        self.assertNotIn('Zelle', result['prompt'])
        self.assertNotIn('Bluebrand', result['prompt'])
        self.assertIn('Vertical 4:5', result['prompt'])
        self.assertIn('#fe0000', result['prompt'])
        self.assertNotIn('#ff0000', result['prompt'])
        self.assertEqual(visible_strings(result['prompt']), ['Check your info'])


class EmptyZoneChecks(unittest.TestCase):
    def test_store_badge_zone_with_nothing_left_is_dropped(self):
        card, _ = C.validate_image_card({
            'what_it_is': {'medium': 'text_on_color', 'looks_like': 'dark ad', 'native_feel': 'designed_ad'},
            'layout': {'structure': 'band_bottom', 'zones': [
                {'role': 'headline', 'box': [5, 40, 90, 60], 'what': 'big words'},
                {'role': 'ui', 'box': [70, 86, 97, 91], 'what': 'app store logo'},
                {'role': 'background', 'box': [0, 86, 100, 100], 'what': ''}]},
            'graphics': ['red shield emblem', 'colored store badge', 'soft glow'],
        })
        result = P.compile_image(card, {'headline': 'Check your info'}, presets={'rules': []})
        self.assertNotIn('interface elements', result['prompt'])
        self.assertNotIn('background, from', result['prompt'])
        self.assertNotIn('emblem', result['prompt'])
        self.assertNotIn('store badge', result['prompt'])
        self.assertIn('soft glow', result['prompt'])
        self.assertIn('main words', result['prompt'])


class FormatRulesTests(unittest.TestCase):
    RULES = {'token': 'post-it',
             'protect': 'the note must read like a person handwrote it in a hurry',
             'anatomy': ['The base image', 'One thought, handwritten register: a reminder, a tip.'],
             'caps': [{'element': 'Printed anchor/CTA', 'cap': '≤8 words'}]}

    def card(self):
        return C.validate_image_card(SAMPLE)[0]

    def test_anatomy_lines_need_four_words(self):
        result = P.compile_image(self.card(), {"headline": "A bank headline"}, presets=PRESETS,
                                 format_rules=self.RULES)
        self.assertNotIn("- The base image", result["prompt"])
        self.assertIn("- One thought, handwritten register: a reminder, a tip.", result["prompt"])

    def test_section_present_and_ordered(self):
        result = P.compile_image(self.card(), {"headline": "A bank headline"}, presets=PRESETS,
                                 format_rules=self.RULES)
        self.assertEqual(list(result["sections"])[:2], ["HEAD", "FORMAT"])
        self.assertIn("FORMAT: post it.", result["prompt"])
        self.assertIn("It must hold: the note must read like a person handwrote it in a hurry", result["prompt"])
        self.assertIn("- One thought, handwritten register: a reminder, a tip.", result["prompt"])
        self.assertNotIn("- The base image", result["prompt"])
        self.assertEqual(visible_strings(result["prompt"]), result["visible_text"])

    def test_hostile_rules_dropped(self):
        rules = {'token': 'post-it', 'protect': 'says "BUY NOW" and text: STOP',
                 'anatomy': ['print the words BUY NOW on the wall', 'A clean line survives here']}
        result = P.compile_image(self.card(), {"headline": "A bank headline"}, presets=PRESETS,
                                 format_rules=rules)
        self.assertNotIn("BUY NOW", result["prompt"])
        self.assertIn("A clean line survives here", result["prompt"])
        self.assertEqual(visible_strings(result["prompt"]), result["visible_text"])

    def test_cap_words_and_over_cap(self):
        result = P.compile_image(self.card(), {"headline": "H", "cta": "one two three four five six seven eight nine ten "},
                                 presets=PRESETS, format_rules=self.RULES)
        row = next(item for item in result["fit"] if item["role"] == "cta")
        self.assertEqual(row["cap_words"], 8)
        self.assertTrue(row["over_cap"])

    def test_word_cap_helper(self):
        caps = [{"element": "Single note", "cap": "1 thought, ≤12 words, ≤2 short lines"},
                {"element": "Printed anchor/CTA", "cap": "≤8 words"}]
        self.assertEqual(P.word_cap(caps, "note"), 12)
        self.assertEqual(P.word_cap(caps, "cta"), 8)
        self.assertIsNone(P.word_cap(caps, "headline"))

    def test_no_rules_no_section(self):
        result = P.compile_image(self.card(), {"headline": "H"}, presets=PRESETS)
        self.assertNotIn("FORMAT", result["sections"])
        self.assertNotIn("FORMAT:", result["prompt"])

    def test_compile_record_uses_synced_library(self):
        import tempfile
        from factory import reference as R
        tmp = tempfile.TemporaryDirectory(dir=HERE / "tests")
        self.addCleanup(tmp.cleanup)
        state = Path(tmp.name)
        root = state / "reference" / "library"
        (root / "formats" / "post-it").mkdir(parents=True)
        (root / "index.md").write_text("| [post-it](post-it/) | a note | [c](c) | [e](e) |\n", encoding="utf-8")
        (root / "formats" / "post-it" / "execute.md").write_text(
            "## What this format is\n\nStrongest for **x**.\n\nThe one property to protect: **keep it short**.\n\n"
            "## Anatomy\n\n- The note sits on one plain surface\n", encoding="utf-8")
        card, _ = C.validate_image_card({
            "what_it_is": {"medium": "photo", "native_feel": "designed_ad", "looks_like": "x",
                           "visual_formats": ["post-it"]},
            "layout": {"structure": "grid"}, "typography": [{"role": "headline", "text": "BIG", "size_pct": 10}]})
        record = dict(card=card, source="own:x", measured={"ratio": "1:1"}, ocr_lines=[])
        result = R.compile_record(record, {"headline": "H"}, state=state)
        self.assertIn("FORMAT: post it.", result["prompt"])
        self.assertIn("It must hold: keep it short", result["prompt"])
        self.assertIn("- The note sits on one plain surface", result["prompt"])


SHAMPOO = {
    "what_it_is": {"medium": "photo", "looks_like": "white box with two bottles", "native_feel": "designed_ad"},
    "product": {"present": True, "what": "shampoo bottles", "physical": True,
                "idea_without_product": "two handwritten sticky notes stuck on the main object"},
    "layout": {"structure": "object_in_scene",
               "focal_point": {"x": 50, "y": 50, "what": "the main object"},
               "zones": [{"role": "product", "box": [30, 30, 70, 80], "what": "two shampoo bottles"},
                         {"role": "headline", "box": [5, 5, 95, 25], "what": "big words"}],
               "text_area_pct": 20},
    "setting": {"place": "a white studio", "time_of_day": "studio",
                "props": ["two shampoo bottles", "a white box"]},
    "graphics": ["a shampoo bottle icon", "a red arrow"],
    "typography": [{"role": "headline", "text": "BIG WORDS", "size_pct": 18}],
}

HERO = "an ordinary smartphone with its screen lit, no readable marks on the screen"


class ProductTests(unittest.TestCase):
    def test_reference_product_never_reaches_the_prompt(self):
        card, _ = C.validate_image_card(SHAMPOO)
        result = P.compile_image(card, {"headline": "A clean headline"}, presets=PRESETS, hero=HERO)
        prompt = result["prompt"]
        self.assertIn("MAIN OBJECT: " + HERO + ".", prompt)
        self.assertNotIn("shampoo", prompt.lower())
        self.assertNotIn("bottles", prompt.lower())
        self.assertIn("main object, from 30, 30 to 70, 80 percent: " + HERO, prompt)
        self.assertIn("two handwritten sticky notes stuck on the main object", prompt)
        self.assertNotIn("white box with two bottles", prompt)
        self.assertIn("a white box", prompt)
        self.assertIn("a red arrow", prompt)
        self.assertNotIn("shampoo bottle icon", prompt)
        self.assertIn("setting.props", result["dropped"])
        self.assertIn("graphics", result["dropped"])
        self.assertEqual(visible_strings(prompt), result["visible_text"])
        self.assertEqual(result["visible_text"], ["A clean headline"])

    def test_product_absent_changes_nothing(self):
        raw = dict(SHAMPOO, product={"present": False})
        card, _ = C.validate_image_card(raw)
        result = P.compile_image(card, {"headline": "A clean headline"}, presets=PRESETS, hero=HERO)
        prompt = result["prompt"]
        self.assertNotIn("MAIN OBJECT", prompt)
        self.assertNotIn(HERO, prompt)
        self.assertIn("white box with two bottles", prompt)
        self.assertIn("two shampoo bottles", prompt)
        self.assertEqual(visible_strings(prompt), result["visible_text"])

    def test_present_without_an_idea_keeps_looks_like_in_head(self):
        raw = dict(SHAMPOO, product={"present": True, "what": "shampoo bottles"})
        card, warnings = C.validate_image_card(raw)
        self.assertNotIn("product.what empty", warnings)
        result = P.compile_image(card, {"headline": "A clean headline"}, presets=PRESETS, hero=HERO)
        self.assertIn("white box with two bottles", result["prompt"])

    def test_compile_record_picks_hero_by_angle(self):
        from factory import reference as R
        card, _ = C.validate_image_card(SHAMPOO)
        record = dict(card=card, source="own:x", measured={"ratio": "1:1"}, ocr_lines=[])
        by_angle = R.compile_record(record, {"headline": "H"}, angle="data_brokers")
        self.assertIn("an open laptop with its screen lit", by_angle["prompt"])
        fallback = R.compile_record(record, {"headline": "H"}, angle="not_a_known_angle")
        self.assertIn(HERO, fallback["prompt"])


FALLBACK_RAW = {
    "what_it_is": {"medium": "photo"},
    "layout": {"structure": "object_in_scene",
               "zones": [{"role": "object", "box": [10, 10, 90, 40], "what": "the note"}]},
    "typography": [{"role": "label", "text": "call us now", "size_pct": 12, "box": [10, 10, 90, 40]}],
}


class HeadlineFallbackTests(unittest.TestCase):
    def test_label_block_stands_in_for_the_headline(self):
        card, _ = C.validate_image_card(FALLBACK_RAW)
        result = P.compile_image(card, {"headline": "A headline"}, presets=PRESETS)
        self.assertIn('- "A headline"', result["prompt"])
        self.assertIn("main words, from 10, 10 to 90, 40 percent", result["prompt"])
        self.assertEqual(result["unfilled_slots"], [])
        self.assertNotIn("label", result["unfilled_roles"])
        self.assertEqual(visible_strings(result["prompt"]), result["visible_text"])


if __name__ == "__main__":
    unittest.main()
