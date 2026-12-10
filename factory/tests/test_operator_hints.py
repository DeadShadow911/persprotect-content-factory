# -*- coding: utf-8 -*-
"""Operator hints must be executable as printed (found while writing factory/docs, 04.10.2026):
the cap refusal suggests an integer --max-credits (argparse type=int), and FACTORY_UNATTENDED means the same in every module."""
import contextlib
import io
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from factory import factory as f  # noqa: E402
from factory import core  # noqa: E402


class OperatorHintTests(unittest.TestCase):
    def test_cap_refusal_suggests_an_integer_that_argparse_accepts(self):
        with tempfile.TemporaryDirectory() as tmp:
            err = io.StringIO()
            with contextlib.redirect_stderr(err), mock.patch.dict(os.environ, {"FACTORY_NOW": "2026-10-04T10:00:00+03:00"}):
                try:
                    code = f.main(["plan", "--model", "default", "--spread", "--n", "60", "--out", tmp + "/out", "--state", tmp + "/state"])
                except SystemExit as exc:  # the refusal may surface as SystemExit with the project's code
                    code = exc.code
            message = err.getvalue() + str(code)
            hint = re.search(r"--max-credits (\S+) explicitly", message)
            self.assertIsNotNone(hint, message)
            self.assertRegex(hint.group(1), r"^\d+$")
            f.build_parser().parse_args(["plan", "--max-credits", hint.group(1)])  # must not raise

    def test_unattended_has_one_meaning(self):
        cases = {"": False, "0": False, " 0 ": False, "1": True, "true": True, "yes": True}
        for value, expected in cases.items():
            with mock.patch.dict(os.environ, {"FACTORY_UNATTENDED": value}):
                self.assertIs(core.unattended(), expected, repr(value))
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("FACTORY_UNATTENDED", None)
            self.assertFalse(core.unattended())

    def test_capabilities_points_to_the_docs(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            f.main(["capabilities", "--json"])
        import json
        data = json.loads(out.getvalue())
        self.assertTrue(data["docs"].endswith("AGENTS.md"))
        self.assertTrue(Path(data["docs"]).exists())
        self.assertEqual(data["defaults"]["model"], "chatgpt")


if __name__ == "__main__":
    unittest.main()
