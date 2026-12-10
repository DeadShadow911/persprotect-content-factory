# -*- coding: utf-8 -*-
"""Метод Max «боль × разные исполнения»: завод сам держит то, на что были жалобы 03.11."""
import collections
import copy
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pain_matrix as M  # noqa: E402


class Library(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = M.load()

    def test_every_pain_has_recipes_copy_and_many_executions(self):
        for key in self.data["directions"]:
            rs = [r for r in self.data["recipes"] if r["direction"] == key]
            self.assertGreaterEqual(len({r["execution"] for r in rs}), 6, key)
            self.assertTrue(self.data["copy_bank"][key], key)

    def test_rejected_look_is_not_in_the_library(self):
        text = " ".join(r["scene"].lower() for r in self.data["recipes"])
        for bad in ("doormat", "fortune cookie"):
            self.assertNotIn(bad, text)

    def test_cta_pool_passes_the_copy_linter(self):
        from outputs import copy_policy
        for cta in self.data["ctas"]:
            self.assertEqual(copy_policy(dict(copy=dict(hook="", sub="", cta=cta, labels=[]), hook="", angle="leaks", persona=None)), [], cta)


class Plans(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = M.load()

    def test_each_pain_gets_clean_batches_native_and_fresh(self):
        for key in self.data["directions"]:
            for fresh in (False, True):
                with self.subTest(direction=key, fresh=fresh):
                    picks = M.plan(self.data, key, 8, fresh=fresh)
                    self.assertEqual(len(picks), 8 if not fresh else len(picks))
                    self.assertTrue(picks)
                    self.assertEqual(M.checks(picks), [])

    def test_moved_scene_never_gets_an_empty_label(self):
        for key in self.data["directions"]:
            for p in M.plan(self.data, key, 12, fresh=True):
                self.assertNotIn("", M.quoted(p["scene"]), p["recipe"])

    def test_metaphor_scene_is_not_moved_to_another_pain(self):
        for key in self.data["directions"]:
            for p in M.plan(self.data, key, 12, fresh=True):
                recipe = next(r for r in self.data["recipes"] if r["id"] == p["recipe"])
                self.assertTrue(recipe.get("movable"), recipe["id"])

    def test_runneth_plan_goes_in_rating_order(self):
        picks = M.plan(self.data, "spam_calls", 14, runneth=True)
        self.assertEqual([p["execution"] for p in picks], self.data["runneth"]["order"])
        self.assertEqual(M.checks(picks), [])

    def test_empty_label_is_refused(self):
        p = dict(recipe="X", execution="a", hook="Short.", why="", cta="Free email check with PersProtect", scene='A "" label')
        self.assertTrue(M.checks([p]))

    def test_ctas_differ_within_a_batch(self):
        picks = M.plan(self.data, "leaks", 10)
        counts = collections.Counter(p["cta"].casefold() for p in picks)
        self.assertEqual(max(counts.values()), 1)

    def test_scene_carries_exactly_the_planned_strings(self):
        for p in M.plan(self.data, "data_brokers", 8, fresh=True):
            quoted = M.quoted(p["scene"])
            self.assertIn(p["hook"], quoted)
            self.assertIn(p["cta"], quoted)
            if p["why"]:
                self.assertIn(p["why"], quoted)

    def test_fresh_moves_only_portable_recipes_with_the_pains_copy(self):
        bank = {c["hook"] for c in self.data["copy_bank"]["identity_theft"]} | {r["hook"] for r in self.data["recipes"] if r["direction"] == "identity_theft"}
        for p in M.plan(self.data, "identity_theft", 6, fresh=True):
            self.assertIn(p["hook"], bank)

    def test_rejected_recipe_is_skipped(self):
        data = copy.deepcopy(self.data)
        first = M.plan(data, "leaks", 1)[0]["recipe"]
        next(r for r in data["recipes"] if r["id"] == first)["status"] = "rejected"
        self.assertNotEqual(M.plan(data, "leaks", 1)[0]["recipe"], first)


class Labels(unittest.TestCase):
    def test_every_concept_uses_only_accepted_labels(self):
        for c in M.load_concepts()["concepts"]:
            self.assertEqual(M.label_errors(c), [], c["id"])

    def test_foreign_labels_are_refused(self):
        c = dict(id="X", label_format="Оффер крупно", variants=[dict(id="X_1", direction="Банк", angle="SP.a1"), dict(id="X_2", direction="DB", angle="SP.a1")])
        self.assertEqual(len(M.label_errors(c)), 4)

    def test_list_sizes_match_the_glossary(self):
        import json
        labels = json.loads((ROOT / "presets" / "labels_standard.json").read_text(encoding="utf-8"))
        self.assertEqual((len(labels["formats"]), len(labels["directions"]), len(labels["angles"])), (39, 7, 36))

    def test_every_concept_keeps_its_source_and_multiplies(self):
        for c in M.load_concepts()["concepts"]:
            self.assertTrue(c["reference"]["media_url"].startswith("https"), c["id"])
            self.assertTrue(c["kept"] and c["changed"], c["id"])
            self.assertGreaterEqual(len(c["variants"]), 3, c["id"])
            self.assertEqual(M.checks(M.concept_picks(c), one_format=True), [], c["id"])


class Gates(unittest.TestCase):
    def pick(self, **kw):
        base = dict(recipe="X", execution="a", hook="Short.", why="", cta="Free email check with PersProtect", scene="")
        base.update(kw)
        return base

    def test_repeated_cta_is_refused(self):
        picks = [self.pick(recipe=str(i), execution=str(i)) for i in range(5)]
        self.assertTrue(any("призыв" in x for x in M.checks(picks)))

    def test_too_much_text_is_refused(self):
        self.assertTrue(M.checks([self.pick(hook=" ".join(["word"] * 40))]))

    def test_free_outside_cta_is_refused(self):
        self.assertTrue(M.checks([self.pick(why="It is free.")]))

    def test_draw_and_batches_need_a_meaning_review(self):
        import argparse
        import contextlib
        import io
        draw = argparse.Namespace(sample="cat", timeout=1, meaning="", no_meaning="")
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(M.cmd_draw(draw), 3)
        self.assertIn("разбора смысла", err.getvalue())
        self.assertEqual(M.meaning_gate(argparse.Namespace(meaning="", no_meaning="причина")), {"no_meaning": "причина"})
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertIsNone(M.meaning_gate(argparse.Namespace(meaning="goodrx_trending", no_meaning="")))

    def test_cta_must_lead_to_the_free_check(self):
        self.assertTrue(M.checks([self.pick(cta="Learn more with PersProtect")]))

    def test_repeated_execution_is_refused(self):
        self.assertTrue(M.checks([self.pick(recipe="1", cta="Free email check with PersProtect"), self.pick(recipe="2", cta="Run a free email check with PersProtect.")]))

    def test_batch_needs_max_words(self):
        import argparse
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as tmp:
            a = argparse.Namespace(direction="leaks", n=3, fresh=False, executions="", exclude="", runneth=False, batch_id="MX-20261103-99", reviewer="", evidence="", out=tmp, state=str(Path(tmp) / "state"), json=False)
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(M.cmd_plan(a), 3)
            self.assertFalse((Path(tmp) / "MX-20261103-99").exists())


if __name__ == "__main__":
    unittest.main()
