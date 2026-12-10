# -*- coding: utf-8 -*-
"""VIF slice 2: product request (static + video) -> plan -> batches -> persisted queue. Offline, no service calls."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VIF = ROOT / "factory" / "vif.py"
ENV = dict(os.environ, FACTORY_NOW="2026-10-03T02:00:00+03:00", PYTHONIOENCODING="utf-8", VIF_HF_CLI="__disabled__")
sys.path.insert(0, str(ROOT / "factory"))
import core  # noqa: E402
import vif_plan  # noqa: E402


def vif(*args):
    return subprocess.run([sys.executable, str(VIF), *args], capture_output=True, text=True, env=ENV, cwd=ROOT, encoding="utf-8")


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.out, self.state = t / "out", t / "state"
        self.req = t / "req.json"

    def tearDown(self):
        self.tmp.cleanup()

    def _plan(self, request, *extra):
        self.req.write_text(json.dumps(request), encoding="utf-8")
        return vif("plan", "--request", str(self.req), "--out", str(self.out), "--state", str(self.state), *extra)

    def _plan_json(self, r):
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        path = next(line.split("-> ")[1].strip() for line in r.stdout.splitlines() if "plan.json" in line)
        return json.loads(Path(path).read_text(encoding="utf-8")), Path(path).parent

    def test_mixed_request_plans_static_and_video_batches(self):
        r = self._plan({"title": "mixed", "budget_credits": 60, "outputs": [
            {"media": "static", "count": 3, "angle": "spam_calls", "awareness": "UA", "ratios": ["1:1", "9:16"]},
            {"media": "video", "count": 1, "recipe": "ugc_talking_presenter", "angle": "spam_calls", "awareness": "PA", "duration_s": 15},
            {"media": "video", "count": 1, "recipe": "faceless_voiced_montage", "angle": "spam_calls", "awareness": "SA", "duration_s": 20,
             "reference_ids": ["guardio:winner:1"]}]})
        plan, pdir = self._plan_json(r)
        self.assertEqual(plan["totals"]["outputs"], 5)
        self.assertEqual(plan["totals"]["static"], 3)
        self.assertEqual(plan["totals"]["video"], 2)
        static = [b for b in plan["batches"] if b["kind"] == "static"]
        video = [b for b in plan["batches"] if b["kind"] == "video"]
        self.assertEqual(len(static), 1)
        sb = core.validate_batch(json.loads((Path(static[0]["dir"]) / "batch.json").read_text(encoding="utf-8")))
        self.assertTrue(all(it["id"].startswith("AIF_") for it in sb["items"]))
        self.assertEqual(len(sb["items"]), 3)
        vb = json.loads((Path(video[0]["dir"]) / "batch.json").read_text(encoding="utf-8"))
        self.assertEqual(vb["kind"], "vif_gen")
        stages = {(it["output_id"], it["stage"]) for it in vb["items"]}
        talking = [o for o in plan["outputs"] if o.get("recipe") == "ugc_talking_presenter"][0]
        for st in ("character", "voice", "lipsync"):
            self.assertIn((talking["id"], st), stages)
        lip = next(it for it in vb["items"] if it["output_id"] == talking["id"] and it["stage"] == "lipsync")
        self.assertEqual(sorted(lip["depends_on"]), sorted(it["index"] for it in vb["items"] if it["output_id"] == talking["id"] and it["stage"] in ("character", "voice")))
        self.assertEqual(lip["media"]["start_image"], "@character")
        for o in plan["outputs"]:
            if o["media"] == "video":
                self.assertEqual(o["lint"], [], o["script"])
                self.assertTrue(o["script"]["lines"][0]["beat"] == "hook")
                self.assertIn("reference_ids", o)
        montage = [o for o in plan["outputs"] if o.get("recipe") == "faceless_voiced_montage"][0]
        self.assertEqual(montage["reference_ids"], ["guardio:winner:1"])
        self.assertGreater(plan["totals"]["est_credits"], 0)
        q = json.loads((self.state / "queue.json").read_text(encoding="utf-8"))
        self.assertEqual({b["batch_id"] for b in q["batches"]}, {b["batch_id"] for b in plan["batches"]})
        self.assertTrue(all(b["status"] == "planned" for b in q["batches"]))

    def test_dry_plan_100_outputs_offline(self):
        t0 = time.monotonic()
        r = self._plan({"title": "hundred", "batch_size": 12, "outputs": [
            {"media": "static", "count": 60},
            {"media": "video", "count": 10, "recipe": "ugc_talking_presenter", "variation_axes": ["hook", "persona"]},
            {"media": "video", "count": 10, "recipe": "faceless_voiced_montage", "variation_axes": ["hook", "awareness"]},
            {"media": "video", "count": 10, "recipe": "chat_sms_reenactment", "variation_axes": ["angle"]},
            {"media": "video", "count": 10, "recipe": "text_motion_graphic", "variation_axes": ["hook", "angle"]}]}, "--dry")
        plan, pdir = self._plan_json(r)
        self.assertLess(time.monotonic() - t0, 180)
        self.assertEqual(plan["totals"]["outputs"], 100)
        self.assertTrue(plan["dry"])
        ids = [o["id"] for o in plan["outputs"]]
        self.assertEqual(len(ids), len(set(ids)))
        for b in plan["batches"]:
            self.assertLessEqual(len(b["outputs"]), 12)
        self.assertFalse((self.state / "queue.json").exists(), "a dry plan never enqueues")
        hooks = {o["hook"] for o in plan["outputs"] if o.get("recipe") == "ugc_talking_presenter"}
        self.assertGreater(len(hooks), 3)
        self.assertTrue(all(o["lint"] == [] for o in plan["outputs"] if o["media"] == "video"))

    def test_budget_queues_only_batches_that_fit(self):
        r = self._plan({"budget_credits": 10, "batch_size": 4, "outputs": [{"media": "static", "count": 12, "model": "default"}]})
        plan, _ = self._plan_json(r)
        statuses = [b["queue_status"] for b in plan["batches"]]
        self.assertEqual(len(statuses), 3)
        self.assertIn("over_budget", statuses)
        self.assertEqual(statuses[0], "planned")
        running = 0
        for b in plan["batches"]:
            if b["queue_status"] == "planned":
                running += b["est_credits"]
        self.assertLessEqual(running, 10)

    def test_same_request_id_is_not_planned_twice(self):
        req = {"request_id": "REQ-TEST-1", "outputs": [{"media": "static", "count": 1}]}
        self.assertEqual(self._plan(req).returncode, 0)
        r = self._plan(req)
        self.assertEqual(r.returncode, 3)
        self.assertIn("already planned", r.stderr)

    def test_invalid_requests_exit_3_with_reason(self):
        cases = [({"outputs": [{"media": "video", "count": 1, "recipe": "nope"}]}, "unknown recipe"),
                 ({"outputs": [{"media": "video", "count": 1, "recipe": "staged_dialogue_story"}]}, "blocked"),
                 ({"outputs": [{"media": "video", "count": 1, "recipe": "ugc_talking_presenter", "duration_s": 45}]}, "duration"),
                 ({"outputs": [{"media": "video", "count": 0, "recipe": "text_motion_graphic"}]}, "count"),
                 ({"outputs": [{"media": "gif", "count": 1}]}, "media"),
                 ({"outputs": []}, "outputs")]
        for req, why in cases:
            r = self._plan(req)
            self.assertEqual(r.returncode, 3, (req, r.stdout))
            self.assertIn(why, r.stderr.lower())

    def test_refused_plan_keeps_request_id_usable(self):
        # integration 03.10: a static planner refusal (here an invalid model choice) used to leave an empty request dir behind,
        # so the corrected request with the same id was refused as "already planned"
        bad = {"request_id": "REQ-RETRY-1", "outputs": [{"media": "video", "count": 1, "recipe": "text_motion_graphic", "duration_s": 10},
                                                        {"media": "static", "count": 1, "angle": "spam_calls", "model": "no_such_model"}]}
        r = self._plan(bad)
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertFalse((self.out / "requests" / "REQ-RETRY-1").exists())
        self.assertEqual([p.name for p in (self.out / "video").glob("VIV-*")] if (self.out / "video").exists() else [], [])
        bad["outputs"][1]["model"] = "alt"
        plan, _ = self._plan_json(self._plan(bad))
        self.assertEqual(plan["request_id"], "REQ-RETRY-1")

    def test_variation_axes(self):
        'L2.5 L2.7'
        lib_req = {"outputs": [{"media": "video", "count": 3, "recipe": "text_motion_graphic", "angle": "spam_calls", "variation_axes": ["hook"]},
                               {"media": "video", "count": 2, "recipe": "text_motion_graphic", "angle": "spam_calls", "variation_axes": []}]}
        plan, _ = self._plan_json(self._plan(lib_req, "--dry"))
        first = [o for o in plan["outputs"] if o["spec_index"] == 0]
        second = [o for o in plan["outputs"] if o["spec_index"] == 1]
        self.assertEqual(len({o["hook"] for o in first}), 3)
        self.assertEqual(len({o["hook"] for o in second}), 1)
        self.assertEqual([o["variant"] for o in second], [1, 2])

    def test_order_text_for_chat(self):
        req = vif_plan.parse_order("static 6 angle=spam_calls awareness=UA ratios=1:1,9:16; video 2 recipe=faceless_voiced_montage duration=15 axes=hook,persona; budget=40")
        self.assertEqual(req["budget_credits"], 40)
        self.assertEqual(req["outputs"][0], {"media": "static", "count": 6, "angle": "spam_calls", "awareness": "UA", "ratios": ["1:1", "9:16"]})
        self.assertEqual(req["outputs"][1]["recipe"], "faceless_voiced_montage")
        self.assertEqual(req["outputs"][1]["duration_s"], 15)
        self.assertEqual(req["outputs"][1]["variation_axes"], ["hook", "persona"])
        r = vif("order", "video 1 recipe=text_motion_graphic angle=leaks", "--out", str(self.out), "--state", str(self.state), "--dry")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("1 outputs", r.stdout)

    def test_static_cli_untouched_by_vif_namespace(self):
        r = self._plan({"outputs": [{"media": "static", "count": 2}]})
        plan, _ = self._plan_json(r)
        sdir = Path(plan["batches"][0]["dir"])
        self.assertTrue(str(sdir).startswith(str(self.out)))
        s = subprocess.run([sys.executable, str(ROOT / "factory" / "factory.py"), "show", "--batch", str(sdir)], capture_output=True, text=True,
                           env=ENV, cwd=ROOT, encoding="utf-8")
        self.assertEqual(s.returncode, 0, s.stderr)
        self.assertIn("AIF_", s.stdout)


if __name__ == "__main__":
    unittest.main()
