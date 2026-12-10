# -*- coding: utf-8 -*-
"""Банк форматов Runneth и «один формат × разные углы»: завод берёт формат из сохранённой страницы, а не из памяти."""
import argparse
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pain_matrix as M  # noqa: E402
import runneth_bank as R  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures" / "runneth"


def read(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


CONCEPT = {
    "id": "FC01", "runneth_format": "statistic", "label_format": "F17",
    "reference": {"brand": "MenofManual", "text": "1 in 5 men don't realise they're losing hair",
                  "media_url": "https://example.test/menofmanual.jpg", "page": "https://runneth.com/library/formats/statistic"},
    "kept": "число в центре кадра", "changed": "своя боль вместо чужой",
    "scene": ('A plain poster on a kitchen wall. Huge letters: "{hook}" '
              '[[WHY: Under them, small letters: "{why}"]] '
              '[[SOURCE: Bottom line in grey: "{source}"]] '
              'A clean strip across the bottom: "{cta}"'),
    "variants": [
        {"id": "FC01_1", "direction": "DB", "angle": "DB.a1", "hook": "Your email is in a broker's file.", "why": "",
         "cta": "Run a free email check with PersProtect.", "source": ""},
        {"id": "FC01_2", "direction": "LK", "angle": "LK.a1", "hook": "Your inbox is on a list.", "why": "Sites sell it daily.",
         "cta": "Free email check with PersProtect", "source": "MenofManual"},
    ],
}


class StatisticPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = R.parse_page(read("statistic.html"), "statistic")

    def test_header_and_tiles(self):
        self.assertEqual(self.page["slug"], "statistic")
        self.assertEqual(self.page["name"], "Statistic")
        self.assertEqual(self.page["medium"], "Video or Static")
        self.assertTrue(self.page["static_possible"])
        self.assertEqual(self.page["funnel"], "Mid to bottom of funnel")

    def test_definition_is_plain_text(self):
        self.assertTrue(self.page["definition"].startswith("A big, bold number"))
        self.assertNotIn("<", self.page["definition"])
        self.assertNotIn("&#39;", self.page["definition"])

    def test_when_to_use_mechanics_and_refresh(self):
        self.assertIn("clinical", self.page["when_to_use"])
        self.assertEqual(self.page["mechanics"], ["Proof Stack"])
        self.assertTrue(self.page["refreshed"].startswith("Refreshed"))

    def test_twenty_examples_of_both_kinds(self):
        examples = self.page["examples"]
        self.assertEqual(len(examples), 20)
        self.assertEqual({e["kind"] for e in examples}, {"image", "video"})
        for e in examples:
            self.assertTrue(e["brand"], e)
            self.assertTrue(e["media_url"].startswith("https"), e)

    def test_menofmanual_is_a_static_example(self):
        e = next(e for e in self.page["examples"] if e["brand"] == "MenofManual")
        self.assertEqual(e["kind"], "image")
        self.assertEqual(e["category"], "Health & Wellness")
        self.assertTrue(e["active"])
        self.assertEqual(e["tags"], ["Statistic"])
        self.assertIn("hair loss", e["summary"])
        self.assertIn("minimalist", e["visual_style"])
        self.assertIn("1 in 5 men", e["hooks"])

    def test_video_example_takes_the_source(self):
        e = next(e for e in self.page["examples"] if e["kind"] == "video")
        self.assertTrue(e["media_url"].endswith(".mp4"), e["media_url"])

    def test_tags_go_without_the_arrow(self):
        tags = [t for e in self.page["examples"] for t in e["tags"]]
        self.assertTrue(tags)
        self.assertNotIn("↗", " ".join(tags))

    def test_meme_page_parses_too(self):
        meme = R.parse_page(read("meme.html"), "meme")
        self.assertEqual(meme["name"], "Meme")
        self.assertTrue(meme["definition"])
        self.assertTrue(meme["examples"])


class Build(unittest.TestCase):
    def test_build_writes_one_bank_and_skips_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src"
            src.mkdir()
            for name in ("statistic.html", "meme.html"):
                shutil.copy(FIXTURES / name, src / name)
            (src / "index.html").write_text("<!DOCTYPE html><html><body><h1>Formats</h1></body></html>", encoding="utf-8")
            out = Path(tmp) / "presets" / "runneth_formats.json"
            data = R.build(src, out)
            saved = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(saved["schema"], "persprotect.runneth-formats/v1")
            self.assertEqual([f["slug"] for f in saved["formats"]], ["meme", "statistic"])
            self.assertEqual(data["formats"], saved["formats"])
            self.assertEqual(saved["formats"][1]["name"], "Statistic")
            self.assertEqual(len(saved["formats"][1]["examples"]), 20)

    def test_cli_build_with_from(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src"
            src.mkdir()
            shutil.copy(FIXTURES / "meme.html", src / "meme.html")
            out = Path(tmp) / "formats.json"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(R.main(["build", "--from", str(src), "--out", str(out)]), 0)
            self.assertIn("Форматов", buf.getvalue())
            self.assertEqual([f["slug"] for f in json.loads(out.read_text(encoding="utf-8"))["formats"]], ["meme"])


class Multiply(unittest.TestCase):
    def test_picks_look_like_compose_lines(self):
        picks = M.concept_picks(CONCEPT)
        self.assertEqual([p["recipe"] for p in picks], ["FC01_1", "FC01_2"])
        first = picks[0]
        self.assertEqual(first["direction"], "data_brokers")
        self.assertEqual(first["execution"], "statistic")
        self.assertEqual(first["format_code"], "F17")
        self.assertEqual(first["angle"], "DB.a1")
        self.assertEqual(first["source"], "https://runneth.com/library/formats/statistic")

    def test_scene_keeps_only_the_parts_that_have_words(self):
        first, second = M.concept_picks(CONCEPT)
        self.assertNotIn('""', first["scene"])
        self.assertNotIn("Under them", first["scene"])
        self.assertNotIn("Bottom line", first["scene"])
        self.assertIn('"Your email is in a broker\'s file."', first["scene"])
        self.assertIn('"Sites sell it daily."', second["scene"])
        self.assertIn('"MenofManual"', second["scene"])
        self.assertNotIn("[[", first["scene"])
        self.assertNotIn("[[", second["scene"])

    def test_variants_filter(self):
        self.assertEqual([p["recipe"] for p in M.concept_picks(CONCEPT, ["FC01_2"])], ["FC01_2"])

    def test_unknown_direction_raises(self):
        bad = json.loads(json.dumps(CONCEPT))
        bad["variants"][0]["direction"] = "BR"
        with self.assertRaises(ValueError):
            M.concept_picks(bad)

    def test_one_format_allows_the_same_execution_twice(self):
        picks = M.concept_picks(CONCEPT)
        self.assertEqual(M.checks(picks, one_format=True), [])
        self.assertTrue(any("формат повторяется" in x for x in M.checks(picks)))

    def test_preview_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "format_concepts.json"
            path.write_text(json.dumps({"schema": "persprotect.format-concepts/v1", "concepts": [CONCEPT]}, ensure_ascii=False), encoding="utf-8")
            original = M.CONCEPTS
            M.CONCEPTS = path
            try:
                a = argparse.Namespace(concept="FC01", variants="", batch_id="", reviewer="", evidence="",
                                       out=str(Path(tmp) / "out"), state=str(Path(tmp) / "state"), json=False)
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    self.assertEqual(M.cmd_multiply(a), 0)
                self.assertIn("FC01_1 · data_brokers · DB.a1", buf.getvalue())
                self.assertFalse((Path(tmp) / "out").exists())
            finally:
                M.CONCEPTS = original

    def test_unknown_concept_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "format_concepts.json"
            path.write_text(json.dumps({"schema": "persprotect.format-concepts/v1", "concepts": [CONCEPT]}, ensure_ascii=False), encoding="utf-8")
            original = M.CONCEPTS
            M.CONCEPTS = path
            try:
                a = argparse.Namespace(concept="FC99", variants="", batch_id="", reviewer="", evidence="",
                                       out=str(Path(tmp) / "out"), state=str(Path(tmp) / "state"), json=False)
                with contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(M.cmd_multiply(a), 3)
            finally:
                M.CONCEPTS = original


class Coverage(unittest.TestCase):
    LABELS = json.loads((ROOT / "presets" / "labels_standard.json").read_text(encoding="utf-8"))

    def concepts_file(self, tmp):
        path = Path(tmp) / "format_concepts.json"
        path.write_text(json.dumps({"schema": "persprotect.format-concepts/v1", "concepts": [CONCEPT]}, ensure_ascii=False), encoding="utf-8")
        return path

    def test_coverage_counts_and_missing(self):
        rows = M.coverage({"concepts": [CONCEPT]}, self.LABELS)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["concept"], "FC01")
        self.assertEqual(row["brand"], "MenofManual")
        self.assertEqual(list(row["cells"]), list(self.LABELS["directions"]))
        self.assertEqual(row["cells"]["DB"], 1)
        self.assertEqual(row["cells"]["LK"], 1)
        self.assertEqual(row["cells"]["SP"], 0)
        self.assertEqual(row["missing"], ["SP", "SC", "FS", "ID", "BR"])
        text = M.coverage_text(rows, self.LABELS)
        self.assertTrue(text.startswith("FC01 · MenofManual: Спам-звонки 0 · Скам и SMS 0 · Утечки 1 · Брокеры 1 · Фейк-сайты 0 · Identity 0 · Бренд 0 | нет: "), text)
        self.assertIn("Спам-звонки, Скам и SMS", text)

    def test_unknown_concept_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.concepts_file(tmp)
            a = argparse.Namespace(concept="FC99", concepts=str(path), json=False)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(M.cmd_coverage(a), 3)

    def test_next_batch_id_skips_taken_folders(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, today = Path(tmp), date(2026, 11, 3)
            self.assertEqual(M.next_batch_id(out, today), "MX-20261103-01")
            (out / "MX-20261103-01").mkdir()
            self.assertEqual(M.next_batch_id(out, today), "MX-20261103-02")
            (out / "MX-20261103-02").mkdir()
            self.assertEqual(M.next_batch_id(out, today), "MX-20261103-03")

    def test_next_batch_id_gives_up_after_99(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, today = Path(tmp), date(2026, 11, 3)
            for n in range(1, 100):
                (out / f"MX-20261103-{n:02d}").mkdir()
            with self.assertRaises(ValueError):
                M.next_batch_id(out, today)

    def test_drawn_variants_need_both_the_item_and_the_png(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            bdir = out / "MX-20261103-01"
            (bdir / "img").mkdir(parents=True)
            batch = dict(batch_id="MX-20261103-01", items=[
                dict(id="MX_001_v1_1x1", scene_source="format_concept:FC01_1"),
                dict(id="MX_002_v1_1x1", scene_source="format_concept:FC01_2"),
                dict(id="MX_003_v1_1x1", scene_source="pain_matrix:R01")])
            (bdir / "batch.json").write_text(json.dumps(batch, ensure_ascii=False), encoding="utf-8")
            (bdir / "img" / "MX_001_v1_1x1.png").write_bytes(b"png")
            (bdir / "img" / "MX_003_v1_1x1.png").write_bytes(b"png")
            self.assertEqual(M.drawn_variants(out), {"FC01_1"})
            self.assertEqual(M.drawn_variants(out / "no-such-folder"), set())

    def test_directions_filter_keeps_only_those_variants(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.concepts_file(tmp)
            for codes, expected, refused in (("LK", ["FC01_2"], "FC01_1"), ("DB,LK", ["FC01_1", "FC01_2"], None)):
                a = argparse.Namespace(concept="FC01", variants="", directions=codes, not_drawn=False, batch_id="", reviewer="", evidence="",
                                       concepts=str(path), out=str(Path(tmp) / "out"), state=str(Path(tmp) / "state"), json=False)
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    self.assertEqual(M.cmd_multiply(a), 0)
                text = buf.getvalue()
                for variant in expected:
                    self.assertIn(variant, text)
                if refused:
                    self.assertNotIn(refused, text)
            self.assertFalse((Path(tmp) / "out").exists())

    def test_nothing_left_after_not_drawn_is_not_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.concepts_file(tmp)
            out = Path(tmp) / "out"
            bdir = out / "MX-20261103-01"
            (bdir / "img").mkdir(parents=True)
            batch = dict(items=[dict(id="MX_001_v1_1x1", scene_source="format_concept:FC01_1"),
                                dict(id="MX_002_v1_1x1", scene_source="format_concept:FC01_2")])
            (bdir / "batch.json").write_text(json.dumps(batch, ensure_ascii=False), encoding="utf-8")
            for item in ("MX_001_v1_1x1", "MX_002_v1_1x1"):
                (bdir / "img" / f"{item}.png").write_bytes(b"png")
            a = argparse.Namespace(concept="FC01", variants="", directions="", not_drawn=True, batch_id="", reviewer="", evidence="",
                                   concepts=str(path), out=str(out), state=str(Path(tmp) / "state"), json=False)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(M.cmd_multiply(a), 0)
            self.assertIn("нечего рисовать: все варианты уже есть", buf.getvalue())


class BankGates(unittest.TestCase):

    def test_missing_bank_is_refused(self):
        original = M.RUNNETH
        M.RUNNETH = ROOT / "tests" / "fixtures" / "runneth" / "no-such-bank.json"
        try:
            a = argparse.Namespace(static=False, json=False)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(M.cmd_formats(a), 3)
            a = argparse.Namespace(slug="statistic", limit=5, json=False)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(M.cmd_format(a), 3)
        finally:
            M.RUNNETH = original


if __name__ == "__main__":
    unittest.main()
