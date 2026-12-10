# -*- coding: utf-8 -*-
"""Живой образец каждого формата: пресет format_samples.json, строки по каталогу, CLI catalog samples."""
import argparse
import contextlib
import io
import json
import tempfile
import types
import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import format_catalog as C  # noqa: E402

MINI_FORMATS = [
    {"id": "podcast", "title_ru": "Видео-подкаст"},
    {"id": "etalon_copy", "title_ru": "Копия образца статики"},
    {"id": "video_copy", "title_ru": "Копия трендового ролика"},
    {"id": "animated_static", "title_ru": "Анимированная статика"},
    {"id": "research", "title_ru": "Исследование продукта"},
]


def mini_catalog():
    """Формат файла presets/lesson_formats.json (смотри load/validate)."""
    rows = []
    for fmt in MINI_FORMATS:
        row = dict(fmt)
        row.setdefault("say_ru", "описание")
        row.setdefault("start", ["python factory.py demo"])
        row.setdefault("doc", "docs/demo.md")
        row.setdefault("smoke", [["factory", "demo"]])
        row.setdefault("strong", [fmt["id"]])
        rows.append(row)
    return {"schema": "persprotect.lesson-formats/v1", "note": "мини-каталог для тестов", "formats": rows}


def write_catalog(root):
    presets = root / "presets"
    presets.mkdir(exist_ok=True)
    (presets / "lesson_formats.json").write_text(json.dumps(mini_catalog()), encoding="utf-8")


def write_samples(root, samples):
    presets = root / "presets"
    presets.mkdir(exist_ok=True)
    (presets / "format_samples.json").write_text(
        json.dumps({"schema": "persprotect.format-samples/v1", "samples": samples}, ensure_ascii=False),
        encoding="utf-8")


def make_file(root, rel):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"sample")
    return path


class SamplesDocTests(unittest.TestCase):
    def test_missing_preset_means_empty_samples(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_catalog(root)
            self.assertEqual(C.samples_doc(root), {"samples": {}})

    def test_preset_is_read(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_catalog(root)
            write_samples(root, {"podcast": {"file": "samples/podcast.mp4", "reviewed_by": "max"}})
            doc = C.samples_doc(root)
            self.assertEqual(doc["samples"]["podcast"]["reviewed_by"], "max")


class SampleRowsTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        write_catalog(self.root)

    def test_no_preset_gives_no_sample_for_every_format_in_catalog_order(self):
        rows = C.sample_rows(self.root)
        self.assertEqual([row["id"] for row in rows], [fmt["id"] for fmt in MINI_FORMATS])
        for row in rows:
            self.assertEqual(list(row), ["id", "title_ru", "file", "date", "reviewed_by", "credits", "note", "status"])
            self.assertEqual(row["status"], "нет образца")
            self.assertEqual(row["file"], "")
            self.assertEqual(row["date"], "")
            self.assertEqual(row["reviewed_by"], "")
            self.assertIsNone(row["credits"])
            self.assertEqual(row["note"], "")

    def test_reviewer_status_and_lost_file(self):
        write_samples(self.root, {
            "podcast": {"file": "samples/podcast.mp4", "date": "2026-11-04", "reviewed_by": "max",
                        "credits": 10, "note": "голос"},
            "etalon_copy": {"file": "samples/board.png", "date": "2026-11-04", "reviewed_by": "claude",
                            "credits": 0, "note": "рядом"},
            "video_copy": {"file": "samples/textvid.mp4", "date": "2026-11-04", "reviewed_by": "human",
                           "credits": 0, "note": "clar"},
            "animated_static": {"file": "missing/anim.mp4", "date": "2026-11-04", "reviewed_by": "claude",
                                "credits": 0, "note": "зум"},
        })
        make_file(self.root, "samples/podcast.mp4")
        make_file(self.root, "samples/board.png")
        make_file(self.root, "samples/textvid.mp4")
        by_id = {row["id"]: row for row in C.sample_rows(self.root)}
        self.assertEqual(by_id["podcast"]["status"], "смотрел Max")
        self.assertEqual(by_id["podcast"]["date"], "2026-11-04")
        self.assertEqual(by_id["podcast"]["credits"], 10)
        self.assertEqual(by_id["podcast"]["file"], "samples/podcast.mp4")
        self.assertEqual(by_id["etalon_copy"]["status"], "смотрел Claude")
        self.assertEqual(by_id["video_copy"]["status"], "смотрел человек")
        self.assertEqual(by_id["animated_static"]["status"], "файл потерян")
        self.assertEqual(by_id["animated_static"]["note"], "зум")
        self.assertEqual(by_id["research"]["status"], "нет образца")


class CatalogSamplesCliTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        write_catalog(self.root)
        write_samples(self.root, {
            "podcast": {"file": "samples/podcast.mp4", "date": "2026-11-04", "reviewed_by": "max", "credits": 10},
            "etalon_copy": {"file": "samples/board.png", "date": "2026-11-04", "reviewed_by": "claude", "credits": 0},
            "video_copy": {"file": "samples/textvid.mp4", "date": "2026-11-04", "reviewed_by": "human", "credits": 0},
            "animated_static": {"file": "missing/anim.mp4", "date": "2026-11-04", "reviewed_by": "claude", "credits": 0},
        })
        make_file(self.root, "samples/podcast.mp4")
        make_file(self.root, "samples/board.png")
        make_file(self.root, "samples/textvid.mp4")

    def invoke(self, json_=False, missing=False):
        args = types.SimpleNamespace(json=json_, missing=missing)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = C._catalog_samples(args, self.root)
        return code, output.getvalue()

    def test_missing_keeps_only_problem_rows(self):
        code, output = self.invoke(missing=True)
        self.assertEqual(code, 0)
        lines = output.splitlines()
        self.assertEqual(len(lines), 2)
        self.assertIn("animated_static · файл потерян", output)
        self.assertIn("research · нет образца", output)
        self.assertNotIn("смотрел", output)
        self.assertNotIn("podcast", output)

    def test_json_is_valid_json_list(self):
        code, output = self.invoke(json_=True)
        self.assertEqual(code, 0)
        rows = json.loads(output)
        self.assertEqual([row["id"] for row in rows], [fmt["id"] for fmt in MINI_FORMATS])
        by_id = {row["id"]: row for row in rows}
        self.assertEqual(by_id["podcast"]["status"], "смотрел Max")
        self.assertEqual(by_id["podcast"]["title_ru"], "Видео-подкаст")
        self.assertEqual(by_id["animated_static"]["status"], "файл потерян")
        self.assertEqual(by_id["research"]["status"], "нет образца")
        self.assertEqual(by_id["podcast"]["credits"], 10)

    def test_json_with_missing_only_problem_rows(self):
        code, output = self.invoke(json_=True, missing=True)
        self.assertEqual(code, 0)
        rows = json.loads(output)
        self.assertEqual([row["id"] for row in rows], ["animated_static", "research"])

    def test_parser_accepts_samples_flags(self):
        parser = argparse.ArgumentParser()
        C.register(parser.add_subparsers(), None)
        args = parser.parse_args(["catalog", "samples", "--missing", "--json"])
        self.assertEqual(args.catalog_action, "samples")
        self.assertTrue(args.missing)
        self.assertTrue(args.json)
        args = parser.parse_args(["catalog", "samples"])
        self.assertFalse(args.missing)
        self.assertFalse(args.json)


if __name__ == "__main__":
    unittest.main()