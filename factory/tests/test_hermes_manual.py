# -*- coding: utf-8 -*-
"""Guard: the chat manual for Hermes (factory/HERMES.md) must document every CLI command and every planning axis.
A new command or axis without a manual entry fails here, so Hermes never silently lags behind the factory (Max, 03.10.2026)."""
import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from factory import factory as f  # noqa: E402


class HermesManualTests(unittest.TestCase):
    def test_manual_documents_every_command_and_axis(self):
        self.assertEqual(f.manual_gaps(), [], "Update factory/HERMES.md: Hermes would not know these")

    def test_capabilities_json_is_complete_and_parseable(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = f.main(["capabilities", "--json"])
        data = json.loads(buf.getvalue())
        self.assertEqual(code, 0)
        self.assertTrue(data["manual_complete"])
        for cmd in ("pack", "gen", "album", "verdict", "redo", "capabilities"):
            self.assertIn(cmd, data["commands"])
        self.assertIn("formula", data["planning_axes"])
        self.assertTrue(any(c["id"] == "C01" for c in data["concepts"]))

    def test_gap_detection_works(self):
        original = f.MANUAL
        try:
            f.MANUAL = HERE / "does-not-exist.md"
            self.assertIn("command:pack", f.manual_gaps())
        finally:
            f.MANUAL = original


if __name__ == "__main__":
    unittest.main()
