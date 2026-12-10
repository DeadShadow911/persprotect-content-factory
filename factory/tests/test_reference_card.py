import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from factory import reference_card as C

HERE = Path(__file__).resolve().parents[1]

FLAT_SAMPLE = {"medium": "billboard", "looks_like": "ransom note / threatening letter",
               "layout": "centered text on white background, with red banner at bottom",
               "focal_point": [0.5, 0.35], "eye_path": [[0.5, 0.15]],
               "zones": [{"role": "billboard_face", "box_pct": [0.12, 0.08, 0.88, 0.78],
                          "content": "White paper background with ransom-note text"}]}

SAMPLE = {
    "summary_ru": "Плакат с вырезанными буквами на щите у дороги.",
    "what_it_is": {"medium": "billboard", "looks_like": "ransom note pasted on a roadside billboard",
                   "native_feel": "real_world_object"},
    "layout": {
        "structure": "centered_text",
        "focal_point": {"x": 0.5, "y": 0.35, "what": "the large cut-out letters"},
        "eye_path": ["the cut-out headline", "the red banner"],
        "zones": [
            {"role": "headline", "box": [0.12, 0.08, 0.88, 0.78], "what": "white paper with cut-out letters"},
            {"role": "logo", "box": [40, 80, 60, 88], "what": "ACMECOVE"},
            {"role": "cta", "box": [0.10, 0.85, 0.90, 0.95],
             "what": "red banner with white text 'Acme removes your listings.'"},
        ],
        "text_area_pct": "30",
    },
    "subject": {"present": "false", "who": "n/a", "age_range": "none", "pose": "", "expression": "",
                "gaze": "n/a", "hands": "n/a"},
    "setting": {"place": "roadside", "time_of_day": "day", "props": ["billboard frame", ""]},
    "camera": {"shot_size": "wide", "angle": "eye_level", "lens_look": "phone", "depth_of_field": "deep",
               "device_look": "phone_candid"},
    "light": {"type": "overcast", "direction": "front", "contrast": "medium"},
    "color": {"palette": ["#FFF", "#d32f2f", "not-a-color", "#111111"], "grade": "flat"},
    "typography": [
        {"role": "headline", "text": "STOP THE LEAK", "size_pct": "18"},
        {"role": "headline", "text": "YOUR DATA IS FOR SALE", "size_pct": 12},
        {"role": "subhead", "text": "The broker industry", "size_pct": 8},
        {"role": "body", "text": "small print", "size_pct": 6},
        {"role": "cta", "text": "CHECK MY EXPOSURE", "size_pct": 7},
        {"role": "label", "text": "since 2019", "size_pct": 4},
        {"role": "small_line", "text": "advertisement", "size_pct": 3},
        {"role": "logo", "text": "ACMECOVE", "size_pct": 5},
    ],
    "graphics": ["a red arrow", {"kind": "stamp", "detail": "round"}],
    "texture": "crumpled paper",
    "mood": "urgent",
    "strategy": {"awareness": "problem_aware", "pain": "data exposure", "mechanic": "shock",
                 "why_it_stops": "very large letters"},
}


class ValidateTests(unittest.TestCase):
    def test_flat_shape_raises(self):
        with self.assertRaises(C.CardError):
            C.validate_image_card(FLAT_SAMPLE)

    def test_missing_medium_or_structure_raises(self):
        with self.assertRaises(C.CardError):
            C.validate_image_card({"what_it_is": {}, "layout": {"structure": "grid"}})
        with self.assertRaises(C.CardError):
            C.validate_image_card({"what_it_is": {"medium": "photo"}, "layout": {}})

    def test_sample_normalizes(self):
        card, warnings = C.validate_image_card(SAMPLE)
        self.assertEqual(set(card), set(C.TOP_KEYS))
        self.assertEqual(card["what_it_is"]["medium"], "mixed")
        self.assertTrue(any("medium" in w and "mixed" in w for w in warnings))
        self.assertIn("billboard", card["what_it_is"]["looks_like"])
        self.assertEqual(len(card["typography"]), 8)
        self.assertEqual(card["typography"][0]["size_pct"], 18)
        self.assertEqual(card["color"]["palette"], ["#ffffff", "#d32f2f", "#111111"])
        self.assertEqual(card["subject"]["present"], False)
        self.assertEqual(card["subject"]["who"], "")
        self.assertEqual(card["subject"]["gaze"], "none")
        self.assertEqual(card["setting"]["props"], ["billboard frame"])
        self.assertEqual(card["graphics"][0], "a red arrow")
        self.assertEqual(card["graphics"][1], "stamp round")
        self.assertEqual(card["layout"]["text_area_pct"], 30)
        # 0..1 focal point scaled to percents, clamped
        self.assertEqual(card["layout"]["focal_point"], {"x": 50.0, "y": 35.0, "what": "the large cut-out letters"})
        # 0..1 box scaled to percents
        self.assertEqual(card["layout"]["zones"][0]["box"], [12, 8, 88, 78])
        # unknown zone role -> object, warning
        card2, warns2 = C.validate_image_card(
            {"what_it_is": {"medium": "photo"}, "layout": {"structure": "grid",
             "zones": [{"role": "billboard_face", "box": [0, 0, 10, 10]}]}})
        self.assertEqual(card2["layout"]["zones"][0]["role"], "object")
        self.assertTrue(any("role" in w for w in warns2))

    def test_unknown_keys_dropped(self):
        raw = dict(SAMPLE, mystery=1)
        card, warnings = C.validate_image_card(raw)
        self.assertNotIn("mystery", card)
        self.assertTrue(any("unknown keys" in w for w in warnings))

    def test_hostile_types(self):
        raw = {"what_it_is": {"medium": "photo", "looks_like": 42},
               "layout": {"structure": "grid", "focal_point": "center", "eye_path": "not-a-list",
                          "zones": ["nope", {"role": "logo", "box": ["a", "b", "c", "d"]},
                                    {"role": "logo", "box": [10, 10, 0, 20]}],
                          "text_area_pct": None},
               "subject": "not-a-dict", "setting": ["x"], "camera": 3, "light": None,
               "color": {"palette": "red"}, "typography": [1, "two", {"text": "ok"}],
               "graphics": {"a": "b"}, "mood": ["m"], "strategy": None}
        card, warnings = C.validate_image_card(raw)
        self.assertEqual(card["what_it_is"]["looks_like"], "")
        self.assertEqual(card["layout"]["eye_path"], [])
        self.assertEqual(card["layout"]["zones"], [])
        self.assertEqual(card["layout"]["focal_point"], {"x": 50, "y": 50, "what": ""})
        self.assertEqual(card["color"]["palette"], [])
        self.assertEqual([b["text"] for b in card["typography"]], ["ok"])
        self.assertEqual(card["graphics"], [])
        self.assertEqual(card["mood"], "")
        self.assertTrue(warnings)

    def test_enum_aliases_and_defaults(self):
        raw = {"what_it_is": {"medium": "3d_render", "native_feel": "weird"},
               "layout": {"structure": "screenshot"},
               "light": {"contrast": "nope"},
               "typography": [{"role": "button", "text": "go", "weight": "x", "case": "y"}],
               "strategy": {"awareness": "??"}}
        card, warnings = C.validate_image_card(raw)
        self.assertEqual(card["what_it_is"]["medium"], "render_3d")
        self.assertEqual(card["what_it_is"]["native_feel"], "designed_ad")
        self.assertEqual(card["layout"]["structure"], "other")
        self.assertEqual(card["light"]["contrast"], "medium")
        self.assertEqual(card["typography"][0]["role"], "cta")
        self.assertEqual(card["typography"][0]["weight"], "regular")
        self.assertEqual(card["typography"][0]["case"], "mixed")
        self.assertEqual(card["strategy"]["awareness"], "problem_aware")
        self.assertTrue(warnings)

    def test_subject_inferred_and_na(self):
        raw = {"what_it_is": {"medium": "photo"}, "layout": {"structure": "grid"},
               "subject": {"who": "a man in his fifties", "pose": "none", "gaze": "camera"}}
        card, _ = C.validate_image_card(raw)
        self.assertEqual(card["subject"]["present"], True)
        self.assertEqual(card["subject"]["pose"], "")
        self.assertEqual(card["subject"]["gaze"], "camera")
        raw["subject"]["who"] = "n/a"
        card, _ = C.validate_image_card(raw)
        self.assertEqual(card["subject"]["present"], False)

    def test_observed_strings(self):
        card, _ = C.validate_image_card(SAMPLE)
        self.assertEqual(C.observed_strings(card)[0], "STOP THE LEAK")


class BoxTests(unittest.TestCase):
    def test_width_height_box_is_converted_with_a_warning(self):
        warnings = []
        self.assertEqual(C.normalize_box([6, 44, 80, 20], None, None, warnings), [6, 44, 86, 64])
        self.assertTrue(any("x,y,w,h" in w for w in warnings))

    def test_pixel_box_uses_the_measured_size(self):
        self.assertEqual(C.normalize_box([108, 135, 540, 675], 1080, 1350), [10, 10, 50, 50])

    def test_pixel_box_without_a_size_is_dropped(self):
        self.assertIsNone(C.normalize_box([108, 135, 540, 675]))
        card, warnings = C.validate_image_card(
            {"what_it_is": {"medium": "photo"}, "layout": {"structure": "grid",
             "zones": [{"role": "body", "box": [108, 135, 540, 675]}]}})
        self.assertEqual(card["layout"]["zones"], [])
        self.assertTrue(any("box" in w for w in warnings))

    def test_fraction_box_still_works(self):
        self.assertEqual(C.normalize_box([0.1, 0.1, 0.5, 0.5]), [10, 10, 50, 50])

    def test_typography_box_is_stored(self):
        card, _ = C.validate_image_card(
            {"what_it_is": {"medium": "photo"}, "layout": {"structure": "grid"},
             "typography": [{"role": "body", "text": "hello", "box_pct": [0.1, 0.2, 0.5, 0.8]},
                            {"role": "body", "text": "no box"}]})
        self.assertEqual(card["typography"][0]["box"], [10, 20, 50, 80])
        self.assertIsNone(card["typography"][1]["box"])


class NaWordsTests(unittest.TestCase):
    def test_none_visible_and_none_are_empty(self):
        card, _ = C.validate_image_card(
            {"what_it_is": {"medium": "photo"}, "layout": {"structure": "grid"},
             "subject": {"present": True, "who": "a man", "expression": "none visible"},
             "light": {"direction": "none"},
             "setting": {"props": ["none", "not applicable", "a table"], "place": "n/a"}})
        self.assertEqual(card["subject"]["expression"], "")
        self.assertEqual(card["light"]["direction"], "")
        self.assertEqual(card["setting"]["props"], ["a table"])
        self.assertEqual(card["setting"]["place"], "")

    def test_na_in_lists_and_graphics(self):
        card, _ = C.validate_image_card(
            {"what_it_is": {"medium": "photo"}, "layout": {"structure": "grid",
             "eye_path": ["unknown", "the arrow", "-"]},
             "graphics": ["n/a", "a red arrow", "unspecified"]})
        self.assertEqual(card["layout"]["eye_path"], ["the arrow"])
        self.assertEqual(card["graphics"], ["a red arrow"])


class ScrubTests(unittest.TestCase):
    def test_quotes_removed_with_content(self):
        self.assertNotIn("Acme", C.scrub('a banner saying "Acme removes your data"'))
        self.assertNotIn("hello", C.scrub("бanner «hello» text"))
        self.assertNotIn("hi", C.scrub("banner “hi” text"))

    def test_apostrophes_survive(self):
        self.assertIn("don't", C.scrub("the man who don't care"))
        self.assertIn("children's", C.scrub("children's faces"))

    def test_brands_removed(self):
        out = C.scrub("the Cloaked app compared with PersProtect", brands=("Cloaked", "PersProtect"))
        self.assertNotIn("Cloaked", out)
        self.assertNotIn("PersProtect", out)

    def test_money_and_counts_removed(self):
        out = C.scrub("pay $1,200 and save 50% of 100+ brokers")
        self.assertNotIn("$", out)
        self.assertNotIn("50", out)
        self.assertNotIn("100", out)

    def test_caption_replaced(self):
        self.assertIn("small line", C.scrub("a caption at the bottom"))

    def test_observed_removed(self):
        out = C.scrub("big words STOP THE LEAK here", observed=["STOP THE LEAK"])
        self.assertNotIn("STOP", out)

    def test_text_directives(self):
        out = C.scrub("sign reads buy now, text=hello")
        self.assertIn("with marks", out.lower())
        self.assertNotIn("text=", out.lower())


class DropNamesTests(unittest.TestCase):
    def test_the_three_hostile_examples_have_no_name(self):
        self.assertNotIn("Elon", C.scrub("Elon Musk"))
        self.assertNotIn("Musk", C.scrub("Elon Musk"))
        self.assertNotIn("Acme", C.scrub("Ac\u200bme bottle"))
        self.assertNotIn("Kanary", C.scrub("like Kanary ads"))

    def test_plain_lowercase_is_unchanged(self):
        self.assertEqual(C.scrub("soft warm light on a wooden table"), "soft warm light on a wooden table")

    def test_the_first_word_of_a_sentence_is_kept(self):
        self.assertEqual(C.scrub("Red rounded banner"), "Red rounded banner")

    def test_two_title_case_words_are_dropped(self):
        self.assertEqual(C.drop_names("a photo of Elon Musk on a stage"), "a photo of on a stage")

    def test_mixed_case_tokens_are_dropped(self):
        out = C.drop_names("the iMessage and YouTube and MySudo apps")
        for token in ("iMessage", "YouTube", "MySudo"):
            self.assertNotIn(token, out)

    def test_long_all_caps_is_dropped_but_short_stays(self):
        out = C.drop_names("ACMECOVE served a CTA for the UI OK")
        self.assertNotIn("ACMECOVE", out)
        self.assertIn("CTA", out)
        self.assertIn("UI", out)
        self.assertIn("OK", out)

    def test_name_after_a_comma_or_colon_is_dropped(self):
        self.assertNotIn("Kanary", C.drop_names("an ad, Kanary style"))
        self.assertNotIn("Kanary", C.drop_names("mood: Kanary bright"))

    def test_zero_width_and_nbsp_split_tokens(self):
        value = C.scrub("Ac\u200bme bottle")
        self.assertNotIn("\u200b", value)
        self.assertNotIn("Acme", value)
        self.assertNotIn("\u00a0", C.scrub("soft\u00a0light"))

    def test_unicode_quotes_are_normalized(self):
        self.assertNotIn("hi", C.scrub("banner ‘hi’ text"))
        self.assertNotIn("hi", C.scrub("banner „hi″ text"))


class ProductWarningTests(unittest.TestCase):
    def test_present_without_a_name_warns(self):
        card, warnings = C.validate_image_card(
            {"what_it_is": {"medium": "photo"}, "layout": {"structure": "grid"},
             "product": {"present": True, "what": ""}})
        self.assertTrue(card["product"]["present"])
        self.assertEqual(card["product"]["what"], "")
        self.assertIn("product.what empty", warnings)

    def test_present_with_a_name_does_not_warn(self):
        _, warnings = C.validate_image_card(
            {"what_it_is": {"medium": "photo"}, "layout": {"structure": "grid"},
             "product": {"present": True, "what": "shampoo bottles"}})
        self.assertNotIn("product.what empty", warnings)

    def test_absent_without_a_name_does_not_warn(self):
        _, warnings = C.validate_image_card(
            {"what_it_is": {"medium": "photo"}, "layout": {"structure": "grid"},
             "product": {"present": False, "what": ""}})
        self.assertNotIn("product.what empty", warnings)


class VisualFormatsTests(unittest.TestCase):
    def test_tokens_kept_and_junk_dropped(self):
        card, warnings = C.validate_image_card(
            {"what_it_is": {"medium": "photo", "visual_formats": ["Post-It", "Bad_Token", "second-token", "third"]},
             "layout": {"structure": "grid"}})
        self.assertEqual(card["what_it_is"]["visual_formats"], ["post-it", "second-token"])
        self.assertTrue(warnings)

    def test_missing_is_empty(self):
        card, _ = C.validate_image_card({"what_it_is": {"medium": "photo"}, "layout": {"structure": "grid"}})
        self.assertEqual(card["what_it_is"]["visual_formats"], [])
        card, _ = C.validate_image_card(
            {"what_it_is": {"medium": "photo", "visual_formats": "post-it"}, "layout": {"structure": "grid"}})
        self.assertEqual(card["what_it_is"]["visual_formats"], [])


class PresetCoverageTests(unittest.TestCase):
    def test_every_enum_value_in_preset(self):
        text = (HERE / "presets" / "reference_card.md").read_text(encoding="utf-8")
        for name in ("MEDIUM", "NATIVE", "STRUCTURE", "ZONE_ROLE", "GAZE", "TIME", "SHOT", "ANGLE", "DOF",
                     "DEVICE", "CONTRAST", "TYPE_ROLE", "WEIGHT", "CASE", "AWARENESS"):
            for value in getattr(C, name):
                with self.subTest(constant=name, value=value):
                    self.assertIn(value, text)


if __name__ == "__main__":
    unittest.main()
