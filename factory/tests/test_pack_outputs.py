# -*- coding: utf-8 -*-
import json
import shlex
from pathlib import Path
from unittest.mock import patch

from factory.tests.test_pack_planning import PackBase
from factory.tests.test_imagecheck import png
from core import read_json, write_json
import jobs as J
import outputs as O
import pack as P
import textcheck as T
from production import visible_policy_version


class PackOutputTests(PackBase):
    def setUp(self):
        super().setUp()
        self.bdir, self.batch = self.plan("--mix", "hook,scene,formula")
        journal = J.load_jobs(self.bdir, self.batch)
        valid = set(range(4))
        _, aid = J.register_attempt(journal, list(valid), J.evidence_map(self.batch, {}, None))
        merged = J.merge_rows(journal, [dict(index=i, job_id=f"a{i}000000-0000-4000-8000-000000000000", status="completed", url=f"https://example.test/{i}.png") for i in range(4)], valid, for_attempt=aid)
        self.assertEqual(merged["merged"], 4, merged)
        J.save_jobs(self.bdir, journal, valid)
        self.assertEqual(self.cli("results", "--batch", str(self.bdir))[0], 0)
        def download(url, dest):
            dest.write_bytes(png(2, 2))
        with patch.object(O.urllib.request, "urlretrieve", side_effect=download), \
                patch.object(O, "check_item", side_effect=lambda item, path: dict(
                    T.compare(T.expected_strings(item), T.expected_strings(item)),
                    engine='synthetic OCR fixture', visible_policy_version=visible_policy_version())):
            self.assertEqual(self.cli("ingest", "--batch", str(self.bdir))[0], 0)

    def test_album_json_order_captions_paths_and_textcheck(self):
        code, out, err = self.cli("album", "--batch", str(self.bdir), "--json")
        self.assertEqual(code, 0, err)
        data = json.loads(out)
        self.assertEqual([r["id"] for r in data["items"]], [i["id"] for i in self.batch["items"]])
        self.assertEqual(data["blocked"], [])
        self.assertEqual(data["items"][0]["caption_ru"], "база")
        self.assertTrue(data["items"][1]["caption_ru"].startswith("хук: "))
        for row in data["items"]:
            self.assertTrue(len(row["caption_ru"]) <= 120)
            self.assertEqual(row["text_check"], "pass")
            self.assertIsNone(row["blocked_reason"])
            self.assertTrue(Path(row["path"]).is_absolute())

    def test_album_failed_blocked_text_fail_and_unsafe_paths(self):
        registry = read_json(self.state / "registry.json")
        records = [registry["items"][it["id"]] for it in self.batch["items"]]
        records[0]["text_check"] = {"status": "fail", "issues": []}
        records[1]["local_path"] = "../../escape.png"
        records[2]["status"] = "failed"
        journal = J.load_jobs(self.bdir, self.batch)
        journal["jobs"]["3"]["blocked"] = "test conflict"
        J.save_jobs(self.bdir, journal, set(range(4)))
        write_json(self.state / "registry.json", registry)
        data = P.album(self.bdir, self.state)
        self.assertEqual(data["items"], [])
        self.assertEqual(len(data["blocked"]), 4)
        self.assertTrue(all(row["blocked_reason"] and row["path"] is None for row in data["blocked"]))
        self.assertEqual(data["blocked"][2]["blocked_reason"], "failed")

    def test_verdict_same_structure_binding_metadata_and_regenerate(self):
        iid = self.batch["items"][0]["id"]
        code, out, err = self.cli("verdict", "--batch", str(self.bdir), "--id", iid, "--v", "approve", "--reason", "хорошо", "--reviewer", "max")
        self.assertEqual(code, 0, out + err)
        payload = read_json(self.bdir / "verdicts.json")
        self.assertEqual(payload["batch_id"], self.batch["batch_id"])
        self.assertEqual(payload["verdicts"][iid]["job"], "a0000000-0000-4000-8000-000000000000")
        self.assertEqual(payload["verdicts"][iid]["v"], "approve")
        self.assertEqual(payload["verdicts"][iid]["reason"], "хорошо")
        rec = read_json(self.state / "registry.json")["items"][iid]
        self.assertEqual(rec["verdict_job"], rec["job_id"])
        self.assertIn(iid, (self.bdir / "approved.txt").read_text())
        self.assertIn("approve", (self.bdir / "gallery.html").read_text(encoding="utf-8"))
        self.assertEqual(self.cli("verdicts", "--batch", str(self.bdir))[0], 0)

    def test_verdict_refuses_stale_current_job_and_more_only_on_rework(self):
        iid = self.batch["items"][0]["id"]
        self.assertNotEqual(self.cli("verdict", "--batch", str(self.bdir), "--id", iid, "--v", "approve", "--more", "emotion=calm")[0], 0)
        journal = J.load_jobs(self.bdir, self.batch)
        journal["jobs"]["0"]["job_id"] = "b0000000-0000-4000-8000-000000000000"
        J.save_jobs(self.bdir, journal, set(range(4)))
        self.assertNotEqual(self.cli("verdict", "--batch", str(self.bdir), "--id", iid, "--v", "approve")[0], 0)
        self.assertFalse((self.bdir / "verdicts.json").exists())

    def test_rework_more_prints_command_only(self):
        iid = self.batch["items"][0]["id"]
        before = list(self.out.glob("*/batch.json"))
        code, out, err = self.cli("verdict", "--batch", str(self.bdir), "--id", iid, "--v", "rework", "--more", "emotion=calm")
        self.assertEqual(code, 0, out + err)
        self.assertIn("follow-up: python factory/factory.py pack like " + iid, out)
        self.assertIn("emotion=calm", out)
        self.assertEqual(before, list(self.out.glob("*/batch.json")))
        # Explicitly execute the printed command as a separate simulated user
        # action, proving its base controls and repair are usable.
        argv = shlex.split(out.split("follow-up: ", 1)[1].strip())[2:]
        code, followup, err = self.cli(*argv)
        self.assertEqual(code, 0, followup + err)
        self.assertIn("scene=S02", err)  # pack like resolves the same companion repair.
        self.assertEqual(len(list(self.out.glob("*/batch.json"))), 2)
