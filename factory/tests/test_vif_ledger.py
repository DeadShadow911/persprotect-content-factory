# -*- coding: utf-8 -*-
"""VIF slice 3: one shared spend ledger with a protected cap. Reserve before submit, fail closed, survive concurrent processes."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "factory"))
import vif_ledger as L  # noqa: E402
import vif_plan  # noqa: E402

VIF = ROOT / "factory" / "vif.py"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8", VIF_HF_CLI="__disabled__")


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state = Path(self.tmp.name) / "state"

    def tearDown(self):
        self.tmp.cleanup()

    def _res(self, key, quote, hint=None, req="REQ-1", budget=None):
        return L.reserve(self.state, key=key, request_id=req, batch_id="B1", index=0, item_id=key, model="m", quote=quote, hint=hint,
                         request_budget=budget)

    def test_no_ledger_fails_closed(self):
        with self.assertRaises(L.BudgetError) as e:
            self._res("k1", 2)
        self.assertIn("no ledger", str(e.exception))

    def test_unknown_or_bad_cost_fails_closed(self):
        L.init(self.state, 100, "night cap")
        for q in (None, "2", float("nan"), -1, 0):
            with self.assertRaises(L.BudgetError, msg=repr(q)):
                self._res(f"k{q}", q)
        self.assertEqual(L.summary(self.state)["held"], 0)

    def test_reserve_uses_upper_of_quote_and_hint_and_respects_cap(self):
        L.init(self.state, 10, "cap")
        e = self._res("a", 2, hint=3)
        self.assertEqual(e["amount"], 3)
        self._res("b", 6)
        with self.assertRaises(L.BudgetError) as x:
            self._res("c", 2)
        self.assertIn("cap", str(x.exception))
        s = L.summary(self.state)
        self.assertEqual((s["held"], s["remaining"]), (9, 1))

    def test_lifecycle_commit_release_unknown(self):
        L.init(self.state, 20, "cap")
        self._res("a", 5); self._res("b", 5); self._res("c", 5)
        L.commit(self.state, "a", "a0000000-0000-4000-8000-000000000000")
        L.release(self.state, "b", "validation error before job creation")
        L.mark_unknown(self.state, "c", "cli crashed after send")
        s = L.summary(self.state)
        self.assertEqual(s["committed"], 5); self.assertEqual(s["released"], 5); self.assertEqual(s["unknown"], 5)
        self.assertEqual(s["held"], 10, "unknown outcomes stay reserved")
        with self.assertRaises(L.BudgetError):
            L.release(self.state, "a", "a created job is never released")
        L.record_actual(self.state, "a", 4.5, "transactions 2026-10-03")
        s = L.summary(self.state)
        self.assertEqual(s["actual_known"], 4.5)
        self.assertEqual(s["actual_unknown_count"], 1)
        log = (self.state / "ledger" / "ledger_log.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertGreaterEqual(len(log), 6)

    def test_duplicate_open_key_refused(self):
        L.init(self.state, 20, "cap")
        self._res("a", 1)
        with self.assertRaises(L.BudgetError):
            self._res("a", 1)

    def test_request_budget(self):
        L.init(self.state, 100, "cap")
        self._res("a", 6, req="R1", budget=10)
        with self.assertRaises(L.BudgetError) as x:
            self._res("b", 6, req="R1", budget=10)
        self.assertIn("request", str(x.exception))
        self._res("c", 6, req="R2", budget=10)

    def test_cap_is_protected(self):
        L.init(self.state, 100, "cap")
        with self.assertRaises(L.BudgetError):
            L.init(self.state, 500, "again")
        L.set_cap(self.state, 80, "lower is always allowed")
        with self.assertRaises(L.BudgetError):
            L.set_cap(self.state, 200, "raise without flag")
        with self.assertRaises(L.BudgetError):
            L.set_cap(self.state, 200, "", allow_raise=True)
        L.set_cap(self.state, 120, "Max approved 120 in chat", allow_raise=True)
        self.assertEqual(L.summary(self.state)["cap"], 120)
        L.init(self.state, 120, "idempotent init with the same cap is fine")

    def test_corrupt_ledger_fails_closed(self):
        L.init(self.state, 100, "cap")
        (self.state / "ledger" / "ledger.json").write_text("{oops", encoding="utf-8")
        with self.assertRaises(L.BudgetError):
            self._res("a", 1)

    def test_concurrent_processes_cannot_overspend(self):
        L.init(self.state, 10, "cap")
        code = ("import sys; sys.path.insert(0, r'%s'); import vif_ledger as L\n"
                "try:\n L.reserve(r'%s', key=sys.argv[1], request_id='R', batch_id='B', index=0, item_id=sys.argv[1], model='m', quote=6, hint=None, request_budget=None); print('OK')\n"
                "except L.BudgetError as e: print('REFUSED')") % (ROOT / "factory", self.state)
        from factory.tests.offline_support38 import allow_command
        procs=[]
        for i in range(4):
            command=[sys.executable, "-c", code, f"p{i}"]
            with allow_command(command):procs.append(subprocess.Popen(command,stdout=subprocess.PIPE,text=True))
        outs = [p.communicate(timeout=60)[0].strip() for p in procs]
        self.assertEqual(outs.count("OK"), 1, outs)
        self.assertEqual(L.summary(self.state)["held"], 6)

    def test_cli_ledger(self):
        r = subprocess.run([sys.executable, str(VIF), "ledger", "init", "--cap", "100", "--note", "night", "--state", str(self.state)],
                           capture_output=True, text=True, env=ENV, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = subprocess.run([sys.executable, str(VIF), "ledger", "show", "--json", "--state", str(self.state)], capture_output=True, text=True, env=ENV, encoding="utf-8")
        self.assertEqual(json.loads(r.stdout)["cap"], 100)


class SpokenText(unittest.TestCase):
    def test_spoken_lines_are_terminated(self):
        self.assertEqual(vif_plan._terminated("Why blocking is pointless"), "Why blocking is pointless.")
        self.assertEqual(vif_plan._terminated("Again?"), "Again?")


if __name__ == "__main__":
    unittest.main()
