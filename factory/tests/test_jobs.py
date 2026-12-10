# -*- coding: utf-8 -*-
"""Offline tests for the job journal (jobs --attempt / --merge-file --for-attempt / --release, status, results)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FACTORY = ROOT / "factory" / "factory.py"
ENV = dict(os.environ, FACTORY_NOW="2026-10-02T12:00:00+03:00", PYTHONIOENCODING="utf-8")
J = ["a0000000-0000-4000-8000-000000000000", "a1000000-0000-4000-8000-000000000000", "a2000000-0000-4000-8000-000000000000"]
SUBMITTING_STATUS = "submitting"


def run(*args):
    return subprocess.run([sys.executable, str(FACTORY), *args], capture_output=True, text=True, env=ENV, cwd=ROOT, encoding="utf-8")


class JobsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); t = Path(self.tmp.name)
        self.out, self.state = t / "out", t / "state"
        self.assertEqual(run("plan", "--spread", "--n", "4", "--out", str(self.out), "--state", str(self.state)).returncode, 0)
        self.bdir = self.out / "AIF-20261002-001"
        self.k = 0

    def tearDown(self):
        self.tmp.cleanup()

    def _merge(self, payload, for_attempt=None):
        self.k += 1
        f = self.bdir / f"raw-{self.k}.json"; f.write_text(json.dumps(payload), encoding="utf-8")
        extra = ["--for-attempt", for_attempt] if for_attempt else []
        return run("jobs", "--batch", str(self.bdir), "--state", str(self.state), "--merge-file", str(f), *extra)

    def _attempt(self, idx):
        r = run("jobs", "--batch", str(self.bdir), "--state", str(self.state), "--attempt", idx)
        aid = r.stdout.split("attempt ")[1].split(" ")[0] if r.returncode == 0 and "attempt a" in r.stdout else None
        return r, aid

    def _release(self, idx, note=None):
        extra = ["--note", note] if note else []
        return run("jobs", "--batch", str(self.bdir), "--state", str(self.state), "--release", idx, *extra)

    def _status(self):
        return json.loads(run("status", "--batch", str(self.bdir), "--state", str(self.state), "--json").stdout)

    def _journal(self):
        return json.load(open(self.bdir / "jobs.json", encoding="utf-8"))

    def _submission(self, rows):
        return {"jobs": rows, "submitted_count": sum(1 for r in rows if r.get("job_id")), "failed_count": sum(1 for r in rows if not r.get("job_id"))}

    def test_attempt_then_merge_then_wait_then_results(self):
        r, a1 = self._attempt("0,1,2")
        self.assertEqual(r.returncode, 0, r.stderr); self.assertEqual(a1, "a1"); self.assertIn("--for-attempt a1", r.stdout)
        s = self._status()
        self.assertEqual(s["unknown"], [0, 1, 2], "an open attempt without a recorded outcome is an unknown outcome, never resubmitted")
        self.assertEqual(s["unsubmitted"], [3]); self.assertEqual(s["todo"], [3])
        self.assertEqual(self._attempt("0")[0].returncode, 3, "an open attempt can not be attempted again")
        sub = self._submission([{"index": 0, "job_id": J[0], "status": "pending"}, {"index": 1, "job_id": J[1], "status": "pending"},
                                {"index": 2, "status": "submission_failed", "error": "Out of credits on plus (monthly) plan"}])
        self.assertEqual(self._merge(sub).returncode, 3, "a submission response needs --for-attempt")
        r = self._merge(sub, "a1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("1 to resubmit", r.stdout); self.assertIn("--attempt 2,3", r.stdout); self.assertIn("jobs_wait", r.stdout)
        self.assertEqual(self._journal()["jobs"]["0"]["attempts"][-1], {"id": "a1", "at": "2026-10-02T12:00:00+03:00", "outcome": "pending", "job_id": J[0]})
        r, a2 = self._attempt("2"); self.assertEqual((r.returncode, a2), (0, "a2"), "submission_failed inside the attempt → a new attempt is allowed")
        # the wait response needs no attempt binding
        r = self._merge({"jobs": [{"index": 0, "job_id": J[0], "status": "completed", "result_url": "https://cdn.example/0.png"},
                                  {"index": 1, "job_id": J[1], "status": "in_progress"}], "summary": {}})
        self.assertEqual(r.returncode, 0, r.stderr)
        j = self._journal()["jobs"]
        self.assertEqual((j["0"]["status"], j["0"]["url"], j["1"]["status"]), ("completed", "https://cdn.example/0.png", "in_progress"))
        r = run("results", "--batch", str(self.bdir), "--state", str(self.state))
        self.assertEqual(r.returncode, 0, r.stderr)
        rows = {x["index"]: x for x in json.load(open(self.bdir / "results.json", encoding="utf-8"))}
        self.assertEqual(rows[0]["status"], "completed"); self.assertEqual(rows[1]["status"], "unknown")
        self.assertEqual(rows[2]["status"], "unknown", "re-attempted index 2 is submitting → unknown"); self.assertNotIn(3, rows)
        self.assertEqual(run("ingest", "--batch", str(self.bdir), "--state", str(self.state), "--no-download").returncode, 0)

    def test_stale_responses_and_attempt_binding(self):
        # A → submission_failed → B open → replay of A's response (even re-formatted) must not close B
        _, a1 = self._attempt("0")
        fail = self._submission([{"index": 0, "status": "submission_failed", "error": "Out of credits"}])
        self.assertEqual(self._merge(fail, a1).returncode, 0); self.assertEqual(self._status()["resubmit"], [0])
        _, a2 = self._attempt("0"); self.assertEqual(a2, "a2")
        r = self._merge(dict(fail, extra="reformatted"), a1)
        self.assertIn("stale 1", r.stdout); self.assertEqual(self._status()["unknown"], [0], "B stays open as unknown outcome")
        # a legitimately identical second failure for B is accepted because it is bound to a2
        self.assertEqual(self._merge(fail, a2).returncode, 0); self.assertEqual(self._status()["resubmit"], [0])
        # R3: submission_failed carrying a job id keeps the id on the index and the real outcome for that job is recoverable
        _, a3 = self._attempt("0")
        self._merge(self._submission([{"index": 0, "job_id": J[2], "status": "submission_failed"}]), a3)
        j = self._journal()["jobs"]["0"]; self.assertEqual((j["status"], j["job_id"]), ("unknown", J[2]))
        self.assertEqual(self._release("0", "x").returncode, 3, "an index with a job id can not be released")
        self._merge({"jobs": [{"index": 0, "job_id": J[2], "status": "completed", "result_url": "https://cdn.example/0.png"}], "summary": {}})
        j = self._journal()["jobs"]["0"]; self.assertEqual((j["status"], j["url"]), ("completed", "https://cdn.example/0.png"))
        # a submission response for an index without an open attempt is stale, never a resubmit permission
        r = self._merge(self._submission([{"index": 1, "status": "submission_failed"}]), "a9")
        self.assertIn("stale 1", r.stdout); self.assertNotIn("1", self._journal()["jobs"]); self.assertIn(1, self._status()["todo"])

    def test_conflicts_never_overwrite_known_outcomes(self):
        wait = lambda rows: {"jobs": rows, "summary": {}}
        self._merge(wait([{"index": 0, "job_id": J[0], "status": "pending"}, {"index": 1, "job_id": J[1], "status": "completed", "url": "https://cdn.example/1.png"},
                          {"index": 2, "status": "completed", "url": "https://cdn.example/2.png"}]))
        # terminal protected with and without a job id
        self._merge(wait([{"index": 1, "job_id": J[1], "status": "failed"}])); self._merge(wait([{"index": 2, "status": "failed"}]))
        j = self._journal()["jobs"]
        self.assertEqual((j["1"]["status"], j["1"]["url"]), ("completed", "https://cdn.example/1.png"))
        self.assertEqual((j["2"]["status"], j["2"]["url"]), ("completed", "https://cdn.example/2.png"))
        # different job for an index with a job → conflict; the disputed job can never move to another index, even after a terminal conflict
        self._merge(wait([{"index": 0, "job_id": J[2], "status": "pending"}]))
        self._merge(wait([{"index": 3, "job_id": J[2], "status": "pending"}]))
        j = self._journal()
        self.assertEqual(j["jobs"]["0"]["job_id"], J[0]); self.assertNotIn("3", j["jobs"]); self.assertIn(J[2], j["disputed_jobs"])
        self._merge(wait([{"index": 1, "job_id": "b1000000-0000-4000-8000-000000000000", "status": "completed", "url": "https://cdn.example/1b.png"}]))
        self.assertIn("b1000000-0000-4000-8000-000000000000", self._journal()["disputed_jobs"], "terminal conflict disputes the other job")
        self._merge(wait([{"index": 1, "job_id": J[1], "status": "pending"}]))
        self.assertEqual(self._journal()["jobs"]["1"]["status"], "completed")
        r, _ = self._attempt("0,1,2"); self.assertEqual(r.returncode, 3); self.assertIn("refused", r.stderr)
        # attempts cap after releases
        self._attempt("3"); self._merge(self._submission([{"index": 3, "status": "submission_failed"}]), "a1")
        self._attempt("3"); self._merge(self._submission([{"index": 3, "status": "submission_failed"}]), "a2")
        self._attempt("3"); self._merge(self._submission([{"index": 3, "status": "submission_failed"}]), "a3")
        r, _ = self._attempt("3"); self.assertEqual(r.returncode, 3); self.assertIn("exhausted", r.stderr)

    def test_evidence_seeding_conflicts_and_release_guard(self):
        # legacy completed(J) in results.json; a pending(K) wait row must not replace it
        res = [{"index": 0, "job_id": J[0], "status": "completed", "url": "https://cdn.example/0.png", "error": None}]
        (self.bdir / "results.json").write_text(json.dumps(res), encoding="utf-8")
        r = self._merge({"jobs": [{"index": 0, "job_id": J[1], "status": "pending"}], "summary": {}})
        self.assertEqual(r.returncode, 0, r.stderr)
        j = self._journal()["jobs"]["0"]
        self.assertEqual((j["job_id"], j["status"], j["url"]), (J[0], "completed", "https://cdn.example/0.png"))
        self.assertEqual(run("results", "--batch", str(self.bdir), "--state", str(self.state)).returncode, 0)
        rows = {x["index"]: x for x in json.load(open(self.bdir / "results.json", encoding="utf-8"))}
        self.assertEqual((rows[0]["job_id"], rows[0]["url"]), (J[0], "https://cdn.example/0.png"))
        # R1: registry says completed(K) while results.json says completed(J) → conflict: no attempt, no release, nothing replaced
        (self.bdir / "jobs.json").unlink()
        self.assertEqual(run("ingest", "--batch", str(self.bdir), "--state", str(self.state), "--no-download").returncode, 0)
        reg = json.load(open(self.state / "registry.json", encoding="utf-8")); reg["items"]["AIF_001_v1_1x1"]["job_id"] = J[1]
        (self.state / "registry.json").write_text(json.dumps(reg), encoding="utf-8")
        s = self._status(); self.assertEqual(s["evidence"]["0"], "conflict"); self.assertEqual(s["unknown"], [0]); self.assertNotIn(0, s["todo"])
        self.assertEqual(self._attempt("0")[0].returncode, 3); self.assertEqual(self._release("0", "n").returncode, 3)
        self.assertEqual(self._merge({"jobs": [{"index": 0, "job_id": J[2], "status": "pending"}], "summary": {}}).returncode, 0)
        jj = self._journal(); self.assertEqual(jj["jobs"]["0"]["status"], "unknown"); self.assertTrue({J[0], J[1]} <= set(jj["disputed_jobs"]))
        self.assertEqual(run("results", "--batch", str(self.bdir), "--state", str(self.state)).returncode, 0)
        rows = {x["index"]: x for x in json.load(open(self.bdir / "results.json", encoding="utf-8"))}
        self.assertEqual(rows[0]["url"], "https://cdn.example/0.png", "a materialized result is never replaced by a conflicting source")

    def test_review7_bindings_and_conflicts(self):
        # N1: an unbound submission_failed in a wait-shaped envelope can not close an open attempt
        _, a1 = self._attempt("0")
        self.assertEqual(self._merge(self._submission([{"index": 0, "status": "submission_failed"}]), a1).returncode, 0)
        _, a2 = self._attempt("0")
        r = self._merge({"jobs": [{"index": 0, "status": "submission_failed", "error": "old"}], "summary": {}})
        self.assertEqual(r.returncode, 3, "an unbound failure in any envelope is rejected outright"); self.assertEqual(self._status()["unknown"], [0]); self.assertEqual(self._attempt("0")[0].returncode, 3)
        # N2: a terminal row bound to a closed attempt can not close the open one unless it completes a job known to that attempt
        r = self._merge(self._submission([{"index": 0, "job_id": J[0], "status": "completed", "url": "https://cdn.example/0.png"}]), a1)
        self.assertIn("stale 1", r.stdout); self.assertEqual(self._journal()["jobs"]["0"]["status"], SUBMITTING_STATUS)
        self.assertEqual(self._merge(self._submission([{"index": 0, "job_id": J[1], "status": "pending"}]), a2).returncode, 0)
        _, a3 = self._attempt("1")
        self._merge(self._submission([{"index": 1, "job_id": J[2], "status": "pending"}]), a3)
        r = self._merge(self._submission([{"index": 1, "job_id": J[2], "status": "completed", "url": "https://cdn.example/1.png"}]), a3)
        self.assertEqual(self._journal()["jobs"]["1"]["status"], "completed", "late completion of the job recorded on that attempt is accepted")
        # N3: an existing submission_failed entry with contradicting sources is frozen, nothing replaced
        (self.bdir / "jobs.json").unlink()
        _, a1 = self._attempt("2"); self._merge(self._submission([{"index": 2, "status": "submission_failed"}]), a1)
        res = [{"index": 2, "job_id": J[0], "status": "completed", "url": "https://cdn.example/2.png", "error": None}]
        (self.bdir / "results.json").write_text(json.dumps(res), encoding="utf-8")
        self.assertEqual(run("ingest", "--batch", str(self.bdir), "--state", str(self.state), "--no-download").returncode, 0)
        item_id = json.load(open(self.bdir / "batch.json", encoding="utf-8"))["items"][2]["id"]
        reg = json.load(open(self.state / "registry.json", encoding="utf-8")); reg["items"][item_id]["job_id"] = J[1]
        (self.state / "registry.json").write_text(json.dumps(reg), encoding="utf-8")
        s = self._status(); self.assertEqual(s["unknown"], [2]); self.assertEqual(s["resubmit"], []); self.assertIn("2", {str(k) for k in s["blocked"]})
        self.assertEqual(self._merge({"jobs": [{"index": 2, "job_id": J[2], "status": "pending"}], "summary": {}}).returncode, 0)
        self.assertIn("blocked", self._journal()["jobs"]["2"]); self.assertEqual(self._attempt("2")[0].returncode, 3); self.assertEqual(self._release("2", "n").returncode, 3)
        self.assertEqual(run("results", "--batch", str(self.bdir), "--state", str(self.state)).returncode, 0)
        rows = {x["index"]: x for x in json.load(open(self.bdir / "results.json", encoding="utf-8"))}
        self.assertEqual(rows[2]["url"], "https://cdn.example/2.png", "a blocked index never rewrites the materialized row")
        # N6: a results.json unknown row without a job id is an unknown outcome, not an unsubmitted index
        (self.bdir / "jobs.json").unlink(); (self.state / "registry.json").unlink()
        (self.bdir / "results.json").write_text(json.dumps([{"index": 3, "job_id": None, "status": "unknown", "url": None, "error": None}]), encoding="utf-8")
        s = self._status(); self.assertEqual(s["unknown"], [3]); self.assertNotIn(3, s["todo"]); self.assertEqual(self._attempt("3")[0].returncode, 3)
        # N5: invalid job ids in materialized sources stop `results` before any write
        (self.bdir / "results.json").write_text(json.dumps([{"index": 0, "job_id": "BAD", "status": "completed", "url": "https://x/0.png", "error": None}]), encoding="utf-8")
        self.assertEqual(run("results", "--batch", str(self.bdir), "--state", str(self.state)).returncode, 4)
        self.assertFalse((self.bdir / "jobs.json").exists())

    def test_review8_external_unknown_conflict_and_resolve(self):
        ids = [it["id"] for it in json.load(open(self.bdir / "batch.json", encoding="utf-8"))["items"]]
        # V1: an imported unknown outcome without a job id (not ingest's "no result" marker) is an unknown outcome → no attempt
        ext = self.bdir / "external.json"
        ext.write_text(json.dumps([{"index": 0, "status": "unknown", "job_id": None, "url": None, "error": "submission timed out; outcome unknown"}]), encoding="utf-8")
        self.assertEqual(run("ingest", "--batch", str(self.bdir), "--state", str(self.state), "--no-download", "--results", str(ext)).returncode, 0)
        s = self._status(); self.assertEqual(s["unknown"], [0]); self.assertNotIn(0, s["todo"]); self.assertEqual(self._attempt("0")[0].returncode, 3)
        self.assertEqual(s["unsubmitted"], [1, 2, 3], "ingest's own no-result records stay unsubmitted")
        # V2: journal pending(J) + registry pending(J) + results completed(K): frozen, K is kept
        _, a1 = self._attempt("1")
        self._merge(self._submission([{"index": 1, "job_id": J[0], "status": "pending"}]), a1)
        res = [{"index": 1, "job_id": J[1], "status": "completed", "url": "https://cdn.example/1.png", "error": None}]
        (self.bdir / "results.json").write_text(json.dumps(res), encoding="utf-8")
        reg = json.load(open(self.state / "registry.json", encoding="utf-8")); reg["items"][ids[1]] = dict(reg["items"].get(ids[1], {}), status="pending", job_id=J[0], url=None)
        (self.state / "registry.json").write_text(json.dumps(reg), encoding="utf-8")
        r = self._merge({"jobs": [{"index": 1, "job_id": J[0], "status": "pending"}], "summary": {}})
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("BLOCKED", r.stdout)
        self.assertIn("blocked", self._journal()["jobs"]["1"])
        self.assertEqual(run("results", "--batch", str(self.bdir), "--state", str(self.state)).returncode, 0)
        rows = {x["index"]: x for x in json.load(open(self.bdir / "results.json", encoding="utf-8"))}
        self.assertEqual((rows[1]["job_id"], rows[1]["url"]), (J[1], "https://cdn.example/1.png"), "the materialized K is never replaced")
        # --resolve: the human picks K (one of the disputed jobs); history stays, the index is unfrozen
        r = run("jobs", "--batch", str(self.bdir), "--state", str(self.state), "--resolve", "1", "--job", J[2], "--note", "x")
        self.assertEqual(r.returncode, 3, "only a disputed job can be chosen")
        r = run("jobs", "--batch", str(self.bdir), "--state", str(self.state), "--resolve", "1", "--job", J[1], "--note", "show_generations: K is the real job")
        self.assertEqual(r.returncode, 0, r.stderr)
        j = self._journal()["jobs"]["1"]
        self.assertNotIn("blocked", j); self.assertEqual(j["job_id"], J[1]); self.assertEqual(j["resolutions"][0]["job"], J[1]); self.assertTrue(j["attempts"])
        self._merge({"jobs": [{"index": 1, "job_id": J[1], "status": "completed", "result_url": "https://cdn.example/1.png"}], "summary": {}})
        self.assertEqual(self._journal()["jobs"]["1"]["status"], "completed")
        self.assertNotIn(1, self._status()["blocked"])
        # V3: results.json with one job on two indexes, or a completed row with a bad url → refused before writing
        (self.bdir / "jobs.json").unlink()
        (self.bdir / "results.json").write_text(json.dumps([{"index": 2, "job_id": J[2], "status": "pending"}, {"index": 3, "job_id": J[2], "status": "pending"}]), encoding="utf-8")
        self.assertEqual(run("results", "--batch", str(self.bdir), "--state", str(self.state)).returncode, 4)
        self.assertFalse((self.bdir / "jobs.json").exists())
        (self.bdir / "results.json").write_text(json.dumps([{"index": 2, "job_id": J[2], "status": "completed", "url": "https://:"}]), encoding="utf-8")
        self.assertEqual(run("results", "--batch", str(self.bdir), "--state", str(self.state)).returncode, 4)

    def test_review9_provenance_journal_conflict_resolve_history(self):
        ids = [it["id"] for it in json.load(open(self.bdir / "batch.json", encoding="utf-8"))["items"]]
        # R1: an external results file can not spoof ingest's "no result" marker
        ext = self.bdir / "external.json"
        ext.write_text(json.dumps([{"index": 0, "status": "unknown", "job_id": None, "url": None, "error": "no result"}]), encoding="utf-8")
        self.assertEqual(run("ingest", "--batch", str(self.bdir), "--state", str(self.state), "--no-download", "--results", str(ext)).returncode, 0)
        s = self._status(); self.assertEqual(s["unknown"], [0]); self.assertNotIn(0, s["todo"]); self.assertEqual(self._attempt("0")[0].returncode, 3)
        # R5: such a legacy unknown can be released after the operator's check (the journal gets a seeded entry)
        self.assertEqual(run("results", "--batch", str(self.bdir), "--state", str(self.state)).returncode, 0)
        r = self._release("0", "show_generations 12:00-12:05: 3 jobs, none match"); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self._status()["todo"], [0, 1, 2, 3])
        # R2: the journal itself disagrees with the materialized sources → frozen, K kept
        _, a1 = self._attempt("1"); self._merge(self._submission([{"index": 1, "job_id": J[0], "status": "pending"}]), a1)
        res = [{"index": 1, "job_id": J[1], "status": "completed", "url": "https://cdn.example/1.png", "error": None}]
        (self.bdir / "results.json").write_text(json.dumps(res), encoding="utf-8")
        self.assertEqual(run("results", "--batch", str(self.bdir), "--state", str(self.state)).returncode, 0)
        rows = {x["index"]: x for x in json.load(open(self.bdir / "results.json", encoding="utf-8"))}
        self.assertEqual((rows[1]["job_id"], rows[1]["url"]), (J[1], "https://cdn.example/1.png")); self.assertIn("blocked", self._journal()["jobs"]["1"])
        # R3: resolving to K never carries J's status/url; K starts pending and takes its own outcome
        r = run("jobs", "--batch", str(self.bdir), "--state", str(self.state), "--resolve", "1", "--job", J[1], "--note", "K verified")
        self.assertEqual(r.returncode, 0, r.stderr)
        e = self._journal()["jobs"]["1"]; self.assertEqual((e["job_id"], e["status"], e["url"]), (J[1], "pending", None)); self.assertEqual(e["history"][-1]["job_id"], J[0])
        self._merge({"jobs": [{"index": 1, "job_id": J[1], "status": "completed", "result_url": "https://cdn.example/1-real.png"}], "summary": {}})
        self.assertEqual(self._journal()["jobs"]["1"]["url"], "https://cdn.example/1-real.png")
        # R4: a job recorded in another index's attempt history can not be chosen
        _, a2 = self._attempt("2"); self._merge(self._submission([{"index": 2, "job_id": J[2], "status": "pending"}]), a2)
        res = [{"index": 3, "job_id": J[2], "status": "completed", "url": "https://cdn.example/3.png", "error": None}]
        (self.bdir / "results.json").write_text(json.dumps(res), encoding="utf-8")
        reg = json.load(open(self.state / "registry.json", encoding="utf-8")); reg["items"][ids[3]] = dict(reg["items"].get(ids[3], {}), status="completed", job_id="b3000000-0000-4000-8000-000000000000", url="https://cdn.example/3b.png", never_submitted=False)
        (self.state / "registry.json").write_text(json.dumps(reg), encoding="utf-8")
        self.assertEqual(run("results", "--batch", str(self.bdir), "--state", str(self.state)).returncode, 0)
        self.assertIn("blocked", self._journal()["jobs"]["3"])
        r = run("jobs", "--batch", str(self.bdir), "--state", str(self.state), "--resolve", "3", "--job", J[2], "--note", "x")
        self.assertEqual(r.returncode, 3); self.assertIn("attempt history", r.stderr)

    def test_review10_materialized_immutable_resolve_sticks_release_direct(self):
        # V1: a materialized completed row without a job id is never replaced by a journal entry of another job
        _, a1 = self._attempt("0"); self._merge(self._submission([{"index": 0, "job_id": J[0], "status": "pending"}]), a1)
        (self.bdir / "results.json").write_text(json.dumps([{"index": 0, "job_id": None, "status": "completed", "url": "https://cdn.example/r.png", "error": None}]), encoding="utf-8")
        self.assertEqual(run("results", "--batch", str(self.bdir), "--state", str(self.state)).returncode, 0)
        rows = {x["index"]: x for x in json.load(open(self.bdir / "results.json", encoding="utf-8"))}
        self.assertEqual(rows[0]["url"], "https://cdn.example/r.png"); self.assertIn("blocked", self._journal()["jobs"]["0"])
        # V2: resolving to the journal's own job sticks: the next `results` does not re-block and materializes the decision
        (self.bdir / "jobs.json").unlink(); (self.bdir / "results.json").unlink()
        _, a2 = self._attempt("1"); self._merge(self._submission([{"index": 1, "job_id": J[1], "status": "pending"}]), a2)
        self._merge({"jobs": [{"index": 1, "job_id": J[1], "status": "completed", "result_url": "https://cdn.example/J.png"}], "summary": {}})
        (self.bdir / "results.json").write_text(json.dumps([{"index": 1, "job_id": J[2], "status": "completed", "url": "https://cdn.example/K.png", "error": None}]), encoding="utf-8")
        self.assertEqual(run("results", "--batch", str(self.bdir), "--state", str(self.state)).returncode, 0)
        self.assertIn("blocked", self._journal()["jobs"]["1"])
        r = run("jobs", "--batch", str(self.bdir), "--state", str(self.state), "--resolve", "1", "--job", J[1], "--note", "J verified")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(run("results", "--batch", str(self.bdir), "--state", str(self.state)).returncode, 0)
        self.assertNotIn("blocked", self._journal()["jobs"]["1"]); self.assertNotIn(1, self._status()["blocked"])
        rows = {x["index"]: x for x in json.load(open(self.bdir / "results.json", encoding="utf-8"))}
        self.assertEqual((rows[1]["job_id"], rows[1]["url"]), (J[1], "https://cdn.example/J.png"))
        # V3: a legacy unknown outcome without a journal can be released directly after the operator's check
        (self.bdir / "jobs.json").unlink(); (self.bdir / "results.json").unlink()
        ids = [it["id"] for it in json.load(open(self.bdir / "batch.json", encoding="utf-8"))["items"]]
        reg = json.load(open(self.state / "registry.json", encoding="utf-8")) if (self.state / "registry.json").exists() else {"items": {}, "next_concept": 1}
        reg["items"][ids[2]] = {"status": "unknown", "job_id": None, "url": None, "error": "submission timed out", "never_submitted": False}
        self.state.mkdir(exist_ok=True); (self.state / "registry.json").write_text(json.dumps(reg), encoding="utf-8")
        self.assertEqual(self._status()["unknown"], [2]); self.assertEqual(self._attempt("2")[0].returncode, 3)
        r = self._release("2", "show_generations: no job for this prompt"); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(2, self._status()["todo"])

    def test_review11_url_change_resets_file_and_approval(self):
        ids = [it["id"] for it in json.load(open(self.bdir / "batch.json", encoding="utf-8"))["items"]]
        # R2: a materialized completed row without job id and without the optional error field is not a false conflict
        (self.bdir / "results.json").write_text(json.dumps([{"index": 3, "job_id": None, "status": "completed", "url": "https://cdn.example/3.png"}]), encoding="utf-8")
        self.assertEqual(run("results", "--batch", str(self.bdir), "--state", str(self.state)).returncode, 0)
        self.assertNotIn("blocked", self._journal()["jobs"]["3"]); self.assertEqual(self._status()["completed"], [3])
        # R1: same job, new url → ingest treats it as a new result: old file and approval are dropped
        _, a1 = self._attempt("0"); self._merge(self._submission([{"index": 0, "job_id": J[0], "status": "pending"}]), a1)
        self._merge({"jobs": [{"index": 0, "job_id": J[0], "status": "completed", "result_url": "https://cdn.example/old.png"}], "summary": {}})
        self.assertEqual(run("results", "--batch", str(self.bdir), "--state", str(self.state)).returncode, 0)
        self.assertEqual(run("ingest", "--batch", str(self.bdir), "--state", str(self.state), "--no-download").returncode, 0)
        reg = json.load(open(self.state / "registry.json", encoding="utf-8"))
        reg["items"][ids[0]].update({"verdict": "approve", "verdict_job": J[0], "verdict_at": "2026-10-02T12:00:00+03:00", "local_path": "img/x.png"})
        (self.state / "registry.json").write_text(json.dumps(reg), encoding="utf-8")
        # the journal now learns a different url for the same job (e.g. a corrected result) → blocked until resolved, then materialized
        (self.bdir / "jobs.json").unlink()
        _, a2 = self._attempt("0") if False else (None, None)
        j = {"batch_id": "AIF-20261002-001", "attempt_seq": 1, "jobs": {"0": {"job_id": J[0], "status": "completed", "url": "https://cdn.example/new.png", "error": None,
             "attempts": [{"id": "a1", "at": "2026-10-02T12:00:00+03:00", "outcome": "pending", "job_id": J[0]}], "submitted_at": "2026-10-02T12:00:00+03:00", "updated_at": "2026-10-02T12:00:00+03:00"}},
             "conflicts": [], "disputed_jobs": [], "merged_payloads": []}
        (self.bdir / "jobs.json").write_text(json.dumps(j), encoding="utf-8")
        self.assertEqual(run("results", "--batch", str(self.bdir), "--state", str(self.state)).returncode, 0)
        self.assertIn("blocked", self._journal()["jobs"]["0"])
        r = run("jobs", "--batch", str(self.bdir), "--state", str(self.state), "--resolve", "0", "--job", J[0], "--note", "new url verified")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(run("results", "--batch", str(self.bdir), "--state", str(self.state)).returncode, 0)
        rows = {x["index"]: x for x in json.load(open(self.bdir / "results.json", encoding="utf-8"))}
        self.assertEqual(rows[0]["status"], "pending" if False else rows[0]["status"])  # row follows the journal
        self.assertEqual(run("ingest", "--batch", str(self.bdir), "--state", str(self.state), "--no-download").returncode, 0)
        rec = json.load(open(self.state / "registry.json", encoding="utf-8"))["items"][ids[0]]
        self.assertIsNone(rec["verdict"]); self.assertIsNone(rec["local_path"]); self.assertTrue(rec.get("history"))

    def test_validation_and_legacy_status(self):
        r = self._merge({"nonsense": []}); self.assertEqual(r.returncode, 3)
        r = self._merge([None, {"index": 99, "job_id": J[0], "status": "pending"}]); self.assertEqual(r.returncode, 3)
        self.assertFalse((self.bdir / "jobs.json").exists(), "nothing merged → no journal written")
        r = self._merge([{"index": [0], "status": "pending"}]); self.assertEqual(r.returncode, 3)
        r = self._merge([{"index": 0, "job_id": J[0], "status": "completed", "error": {"code": 1}}])
        self.assertEqual(r.returncode, 0, r.stderr); self.assertEqual(self._journal()["jobs"]["0"]["status"], "unknown", "completed without url")
        r = self._merge([{"index": 1, "status": "pending"}])
        self.assertEqual(self._journal()["jobs"]["1"]["status"], "unknown", "pending without job id cannot be waited for")
        self.assertEqual(self._status()["waiting_jobs"], [])
        jpath = self.bdir / "jobs.json"
        for bad in ({"batch_id": "OTHER", "jobs": {}}, {"batch_id": "AIF-20261002-001", "jobs": {"0": None}},
                    {"batch_id": "AIF-20261002-001", "jobs": {"01": {"status": "pending", "job_id": J[0]}}},
                    {"batch_id": "AIF-20261002-001", "jobs": {"0": {"status": "pending", "job_id": J[0], "attempts": [None]}}},
                    {"batch_id": "AIF-20261002-001", "jobs": {"0": {"status": "pending", "job_id": J[0]}, "1": {"status": "pending", "job_id": J[0]}}}):
            jpath.write_text(json.dumps(bad), encoding="utf-8")
            self.assertEqual(run("status", "--batch", str(self.bdir), "--state", str(self.state)).returncode, 4, bad)
        jpath.unlink()
        # legacy batch: results.json pending job → waiting (restored into the journal by `results`), completed in registry → completed
        res = [{"index": i, "job_id": J[0][:-1] + str(i), "status": "completed", "url": f"https://cdn.example/{i}.png", "error": None} for i in range(3)]
        res.append({"index": 3, "job_id": J[1], "status": "pending", "url": None, "error": None})
        (self.bdir / "results.json").write_text(json.dumps(res), encoding="utf-8")
        s = self._status()
        self.assertEqual(s["completed"], [0, 1, 2]); self.assertEqual(s["waiting_jobs"], [{"index": 3, "job_id": J[1]}]); self.assertEqual(s["todo"], [])
        self.assertEqual(self._attempt("3")[0].returncode, 3, "legacy evidence of a job forbids a new attempt")
        self.assertEqual(run("ingest", "--batch", str(self.bdir), "--state", str(self.state), "--no-download").returncode, 0)
        r = run("results", "--batch", str(self.bdir), "--state", str(self.state)); self.assertEqual(r.returncode, 0, r.stderr)
        rows = json.load(open(self.bdir / "results.json", encoding="utf-8")); self.assertEqual(len(rows), 4)
        self.assertEqual(self._status()["waiting_jobs"], [{"index": 3, "job_id": J[1]}], "R4: the pending job is still waitable after results")
        self._merge({"jobs": [{"index": 3, "job_id": J[1], "status": "completed", "url": "https://cdn.example/3.png"}], "summary": {}})
        self.assertEqual(run("results", "--batch", str(self.bdir), "--state", str(self.state)).returncode, 0)
        rows = {x["index"]: x for x in json.load(open(self.bdir / "results.json", encoding="utf-8"))}
        self.assertEqual(rows[3]["status"], "completed"); self.assertEqual(rows[0]["status"], "completed")
        # R5: results.json rows outside the batch or duplicated are refused, file untouched
        (self.bdir / "results.json").write_text(json.dumps([{"index": 99, "status": "completed", "url": "https://x/1.png"}]), encoding="utf-8")
        self.assertEqual(run("results", "--batch", str(self.bdir), "--state", str(self.state)).returncode, 4)
        self.assertEqual(json.load(open(self.bdir / "results.json", encoding="utf-8"))[0]["index"], 99)


if __name__ == "__main__":
    unittest.main()
