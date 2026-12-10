"""Studio orders keep the prompt revision they were agreed under (Claude, install of BRIEF-36, 06.10.2026).

Orders created before prompt revision 2 have no `prompt_rev` field: their card, plan fingerprint and generated sample must stay valid,
so they plan with revision 1. New orders record prompt_rev=2 at creation.
"""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from factory import studio
from factory import factory as F


class StudioPromptRevision(unittest.TestCase):
    def test_legacy_order_without_field_plans_with_revision_1(self):
        self.assertEqual(studio.prompt_rev_of(SimpleNamespace(order={"id": "STU-1", "answers": {}})), 1)

    def test_recorded_revision_is_used(self):
        self.assertEqual(studio.prompt_rev_of(SimpleNamespace(order={"id": "STU-2", "prompt_rev": 2})), 2)

    def test_new_order_records_revision_2(self):
        root = Path(tempfile.mkdtemp())
        orders = root / "orders"
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            F.main(["studio", "new", "--media", "static", "--orders", str(orders), "--state", str(root / "state"),
                    "--out", str(root / "out"), "--json"])
        made = list(orders.glob("*/order.json"))
        self.assertEqual(len(made), 1, list(orders.rglob("*")))
        self.assertEqual(json.loads(made[0].read_text(encoding="utf-8")).get("prompt_rev"), 2)


if __name__ == "__main__":
    unittest.main()
