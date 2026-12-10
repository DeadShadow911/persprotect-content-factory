import argparse
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from factory import format_catalog as C


class RouteTests(unittest.TestCase):
    def test_examples(self):
        examples = [
            ("сделай статику до и после про брокеров", "match", "comparison"),
            ("Before/After для спам-звонков", "match", "comparison"),
            ("мы и они, таблица против конкурентов", "match", "comparison"),
            ("хочу текст на стикере", "match", "surface"),
            ("нужен асмр ролик", "match", "physical_hook"),
            ("UGC ролик про мошенников, несколько сцен", "match", "ugc_story"),
            ("ai аватар читает сценарий", "match", "avatar"),
            ("стена текста на 30 секунд", "match", "wall_text"),
            ("подложка для ролика", "match", "broll"),
            ("переведи эту статику на испанский", "match", "static_edit"),
            ("поменяй текст на картинке", "match", "static_edit"),
            ("коллаж из шести плиток", "match", "grid"),
            ("калькулятор риска", "match", "diagnostic"),
            ("эмоциональный хук, человек плачет", "match", "emotion_hook"),
            ("анимированная статика с музыкой", "match", "animated_static"),
            ("ролик для посадки", "match", "explainer"),
            ("сделай статику", "ambiguous", None),
            ("нужно видео", "ambiguous", None),
            ("купи молока", "no_match", None),
            ("Create a before and after static ad", "match", "comparison"),
            ("Create an animated static image", "match", "animated_static"),
            ("Edit the headline in this image", "match", "static_edit"),
            ("Статичная картинка: переписка в SMS", "match", "static_library"),
            ("Видео: переписка в SMS", "match", "text_video"),
            ("переписка в смс", "ambiguous", None),
            ("Не UGC, не несколько сцен, нужен один фоновый ролик без людей", "match", "broll"),
            ("Не надо аватар, нужна статика до и после", "match", "comparison"),
            ("Нужен моушн", "match", "text_video"),
            ("Сделай сравненеи", "match", "comparison"),
            ("Нужен эмоцыональный хук", "match", "emotion_hook"),
            ("Сделай анимированую статику", "match", "animated_static"),
        ]
        for ask, status, format_id in examples:
            with self.subTest(ask=ask):
                result = C.route(ask)
                self.assertEqual(result["status"], status)
                self.assertEqual(result["best"]["id"] if result["best"] else None, format_id)
                self.assertEqual(result["ask"], ask)

    def test_typo_is_named_in_the_answer(self):
        result = C.route("Сделай сравненеи")
        self.assertEqual(result["typos"], ["сравненеи → сравнение"])
        self.assertIn("опечатка", C._route_text(result, C.load()["formats"]))

    def test_casefold_and_yo(self):
        result = C.route("СЛЁЗЫ")
        self.assertEqual(result["status"], "match")
        self.assertEqual(result["best"]["id"], "emotion_hook")
        self.assertIn("слёзы", result["matched"])


class ValidationAndCoverageTests(unittest.TestCase):
    def test_duplicate_id_and_empty_start(self):
        data = C.load()
        duplicate = json.loads(json.dumps(data))
        duplicate["formats"].append(dict(duplicate["formats"][0]))
        with self.assertRaisesRegex(ValueError, "research.*id"):
            C.validate(duplicate)

        empty_start = json.loads(json.dumps(data))
        empty_start["formats"][0]["start"] = []
        with self.assertRaisesRegex(ValueError, "research.*start"):
            C.validate(empty_start)

    def test_coverage(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            presets = root / "presets"
            presets.mkdir()
            (presets / "lessons.json").write_text(json.dumps({"items": [
                {"id": "L5.1", "status": "implemented"},
                {"id": "L5.2", "status": "implemented"},
                {"id": "L5.3", "status": "partial"},
                {"id": "L6.1", "status": "missing"},
            ]}), encoding="utf-8")
            result = C.coverage({"registry": ["L5"]}, root)
            self.assertEqual(result, {"items": 3, "implemented": 2, "partial": 1,
                                      "missing": 0, "score_pct": 83.3})
            self.assertIsNone(C.coverage({"registry": []}, root))


class CLITests(unittest.TestCase):
    def parser(self):
        parser = argparse.ArgumentParser()
        C.register(parser.add_subparsers(), None)
        return parser

    def invoke(self, *argv):
        args = self.parser().parse_args(argv)
        output = io.StringIO()
        errors = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            code = args.fn(args)
        return code, output.getvalue(), errors.getvalue()

    def test_route_list_show(self):
        code, output, _ = self.invoke("catalog", "route", "нужен асмр ролик")
        self.assertEqual(code, 0)
        self.assertIn("ASMR-хук", output)
        self.assertIn("Что делать:", output)
        self.assertIn("Подробно:", output)

        code, output, _ = self.invoke("catalog", "list", "--json")
        self.assertEqual(code, 0)
        catalog = json.loads(output)
        self.assertTrue(any(fmt["id"] == "comparison" and "coverage" in fmt
                            for fmt in catalog))

        code, output, _ = self.invoke("catalog", "show", "comparison")
        self.assertEqual(code, 0)
        self.assertIn("Статика-сравнение", output)
        self.assertIn("Деньги:", output)

    def test_unknown_show(self):
        code, output, errors = self.invoke("catalog", "show", "nope")
        self.assertEqual(code, 2)
        self.assertEqual(output, "")
        self.assertIn("nope", errors)


if __name__ == "__main__":
    unittest.main()
