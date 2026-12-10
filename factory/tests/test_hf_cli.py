# -*- coding: utf-8 -*-
"""VIF slice 4: the Higgsfield CLI bridge (submit / wait / recover / fetch) against a fake CLI (tests/fake_higgsfield.py).
Money rules under test: ledger reservation and journal attempt exist BEFORE the create call, job ids are journaled right after the
response, unknown outcomes are never resubmitted, a wait timeout is not a failure, cap / unknown cost refuse before any call."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VIF = ROOT / "factory" / "vif.py"
FAKE = ROOT / "factory" / "tests" / "fake_higgsfield.py"
sys.path.insert(0, str(ROOT / "factory"))
import hf_cli  # noqa: E402
import vif_ledger as L  # noqa: E402


def _ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.out, self.state, self.fake = t / "out", t / "state", t / "fake"
        self.fake.mkdir()
        self.env = dict(os.environ, PYTHONIOENCODING="utf-8", FACTORY_NOW="2026-10-03T02:00:00+03:00", FAKE_HF_DIR=str(self.fake),
                        VIF_HF_CLI=json.dumps([sys.executable, str(FAKE)]))

    def tearDown(self):
        self.tmp.cleanup()

    def vif(self, *args, env=None):
        return subprocess.run([sys.executable, str(VIF), *args, "--out", str(self.out), "--state", str(self.state)], capture_output=True, text=True,
                              env=env or self.env, cwd=ROOT, encoding="utf-8")

    def scenario(self, **kw):
        (self.fake / "scenario.json").write_text(json.dumps(kw), encoding="utf-8")

    def calls(self):
        p = self.fake / "calls.jsonl"
        return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()] if p.exists() else []

    def creates(self):
        return [c for c in self.calls() if c.get("argv", [None, None])[:2] == ["generate", "create"]]

    def plan(self, order):
        # This suite tests Higgsfield, including static orders.
        order = ";".join(part + " model=default" if part.strip().startswith("static ") and "model=" not in part else part for part in order.split(";"))
        r = self.vif("order", order)
        self.assertEqual(r.returncode, 0, r.stderr)
        plan = json.loads(Path(r.stdout.split("-> ")[-1].strip()).read_text(encoding="utf-8"))
        return [Path(b["dir"]) for b in plan["batches"]]

    def journal(self, bdir):
        return json.loads((bdir / "jobs.json").read_text(encoding="utf-8"))


class SubmitTests(Base):
    def test_attempt_and_reservation_exist_before_create_then_job_ids_journaled(self):
        bdir = self.plan("static 2 angle=spam_calls")[0]
        self.assertEqual(self.vif("ledger", "init", "--cap", "100", "--note", "t").returncode, 0)
        self.scenario(check={"bdir": str(bdir), "state": str(self.state)})
        r = self.vif("submit", "--batch", str(bdir))
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        seen = [c["seen_at_create"] for c in self.calls() if "seen_at_create" in c]
        self.assertEqual(len(seen), 2)
        for s in seen:
            self.assertEqual(len(s["submitting"]), 1, "the index is journaled as submitting before the call")
            self.assertEqual(len(s["reserved"]), 1, "the credits are reserved before the call")
        j = self.journal(bdir)
        self.assertTrue(all(rec["job_id"] and rec["status"] == "queued" for rec in j["jobs"].values()))
        raws = list((bdir / "raw-cli").glob("*.json"))
        self.assertEqual(len(raws), 2)
        s = L.summary(self.state)
        self.assertEqual(s["committed"], s["held"])
        self.assertGreater(s["committed"], 0)
        create = self.creates()[0]["argv"]
        self.assertIn("--json", create)
        self.assertNotIn("--wait", create)
        self.assertIn("--aspect_ratio", create)

    def test_unparseable_response_is_unknown_and_never_resubmitted(self):
        bdir = self.plan("static 1 angle=spam_calls")[0]
        self.vif("ledger", "init", "--cap", "100", "--note", "t")
        self.scenario(create="garbage")
        r = self.vif("submit", "--batch", str(bdir))
        self.assertIn("unknown", r.stdout + r.stderr)
        self.assertEqual(self.journal(bdir)["jobs"]["0"]["status"], "unknown")
        self.assertEqual(L.summary(self.state)["unknown"], L.summary(self.state)["held"])
        self.scenario()
        self.vif("submit", "--batch", str(bdir))
        self.assertEqual(len(self.creates()), 1, "an unknown outcome is not sent again")

    def test_validation_error_releases_reservation_and_allows_retry(self):
        bdir = self.plan("static 1 angle=spam_calls")[0]
        self.vif("ledger", "init", "--cap", "100", "--note", "t")
        self.scenario(create="validation")
        self.vif("submit", "--batch", str(bdir))
        j = self.journal(bdir)["jobs"]["0"]
        self.assertEqual(j["status"], "submission_failed")
        s = L.summary(self.state)
        self.assertEqual(s["held"], 0)
        self.assertGreater(s["released"], 0)
        self.scenario()
        self.vif("submit", "--batch", str(bdir))
        self.assertEqual(self.journal(bdir)["jobs"]["0"]["status"], "queued")
        self.assertEqual(len(self.creates()), 2)

    def test_cost_unknown_and_cap_refuse_before_any_create(self):
        bdir = self.plan("static 2 angle=spam_calls")[0]
        r = self.vif("submit", "--batch", str(bdir))
        self.assertEqual(r.returncode, 6, "no ledger = fail closed")
        self.vif("ledger", "init", "--cap", "100", "--note", "t")
        self.scenario(cost="error")
        r = self.vif("submit", "--batch", str(bdir))
        self.assertEqual(r.returncode, 6)
        self.assertEqual(self.creates(), [])
        self.assertFalse((bdir / "jobs.json").exists() and any(x["status"] == "submitting" for x in self.journal(bdir)["jobs"].values()))
        self.vif("ledger", "set-cap", "--cap", "1", "--note", "tiny")
        self.scenario()
        r = self.vif("submit", "--batch", str(bdir))
        self.assertEqual(r.returncode, 6)
        self.assertIn("cap", r.stderr)
        self.assertEqual(self.creates(), [])

    def test_busy_batch_lock_releases_the_fresh_reservation(self):
        # review 03.10: another process holds the batch lock (it is inside a create call, up to 180 s); the 10 s lock wait used to
        # raise after L.reserve and leave an orphan `reserved` entry that no command could release (cap silently shrank)
        from unittest import mock
        bdir = self.plan("static 1 angle=spam_calls")[0]
        self.vif("ledger", "init", "--cap", "100", "--note", "t")
        real = hf_cli.state_lock

        def busy(path, *a, **kw):
            if Path(path) == bdir:
                raise TimeoutError(f"state is locked by another factory process ({path})")
            return real(path, *a, **kw)
        keys = {k: self.env[k] for k in ("FAKE_HF_DIR", "VIF_HF_CLI", "FACTORY_NOW")}
        with mock.patch.dict(os.environ, keys), mock.patch.object(hf_cli, "state_lock", busy):
            rep = hf_cli.submit_batch(bdir, self.state, log=lambda *_: None)
        self.assertEqual([i for i, _ in rep["refused"]], [0])
        self.assertEqual(self.creates(), [])
        s = L.summary(self.state)
        self.assertEqual(s["held"], 0, "a reservation whose call never happened must not stay held")
        self.assertGreater(s["released"], 0)
        r = self.vif("submit", "--batch", str(bdir))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(self.creates()), 1)

    def test_over_budget_queue_batch_is_refused(self):
        r = self.vif("order", "static 4 angle=spam_calls model=default; budget=3; batch=2")
        plan = json.loads(Path(r.stdout.split("-> ")[-1].strip()).read_text(encoding="utf-8"))
        over = [b for b in plan["batches"] if b["queue_status"] == "over_budget"][0]
        self.vif("ledger", "init", "--cap", "100", "--note", "t")
        r = self.vif("submit", "--batch", over["dir"])
        self.assertEqual(r.returncode, 6)
        self.assertIn("over_budget", r.stderr)
        self.assertEqual(self.creates(), [])

    def test_unknown_param_refused_before_reservation(self):
        bdir = self.plan("static 1 angle=spam_calls")[0]
        b = json.loads((bdir / "batch.json").read_text(encoding="utf-8"))
        b["items"][0]["params"]["sharpness"] = "max"
        (bdir / "batch.json").write_text(json.dumps(b), encoding="utf-8")
        self.vif("ledger", "init", "--cap", "100", "--note", "t")
        r = self.vif("submit", "--batch", str(bdir))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("sharpness", r.stderr)
        self.assertEqual(L.summary(self.state)["entries"], 0)
        self.assertEqual(self.creates(), [])

    def test_video_stage_dependencies_and_media_flags(self):
        bdir = self.plan("video 1 recipe=ugc_talking_presenter duration=10")[0]
        self.vif("ledger", "init", "--cap", "100", "--note", "t")
        self.scenario(finish_after=1)
        r = self.vif("submit", "--batch", str(bdir))
        self.assertEqual(r.returncode, 0, r.stderr)
        models = [c["argv"][2] for c in self.creates()]
        self.assertEqual(sorted(models), ["elevenlabs_v4", "nano_banana_pro"], "lipsync waits for its inputs")
        voice = next(c["argv"] for c in self.creates() if c["argv"][2] == "elevenlabs_v4")
        dlg = voice[voice.index("--dialogue") + 1]
        self.assertTrue(dlg.startswith("@"))
        self.assertIn("voice_id", Path(dlg[1:]).read_text(encoding="utf-8"))
        r = self.vif("wait", "--batch", str(bdir), "--timeout", "10", "--interval", "0")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.vif("submit", "--batch", str(bdir))
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn('local provenance', r.stderr)
        self.assertEqual(len(self.creates()), 2, 'completed ids alone never authorize unverified media')
        # Now supply fetched local lineage and explicit own identity decisions.
        from unittest.mock import patch
        from factory.tests.test_imagecheck import png
        from core import write_json
        import refs
        b = json.loads((bdir / 'batch.json').read_text(encoding='utf-8'))
        j = self.journal(bdir)['jobs'];media={};records=[]
        for item in b['items']:
            rec=j.get(str(item['index'])) or {}
            if item['stage'] not in ('character','voice'):continue
            file=bdir/(item['stage']+'.dat')
            file.write_bytes(png(9,16) if item['stage']=='character' else b'fixture decoded audio')
            sha=hashlib.sha256(file.read_bytes()).hexdigest()
            probe={'video':{}} if item['stage']=='character' else {'audio':{'duration':10}}
            media[str(item['index'])]=dict(path=file.name,job_id=rec['job_id'],rights='own_generated',
                sha256=sha,bytes=file.stat().st_size,probe=probe,input_sha256=item.get('input_sha256'))
            records.append(dict(sha256=sha,source='own:fixture',roles_by='human',allowed_roles=['identity']))
        write_json(bdir/'media.json',media)
        keys={k:self.env[k] for k in ('FAKE_HF_DIR','VIF_HF_CLI','FACTORY_NOW')}
        with patch.dict(os.environ,keys),patch.object(refs,'registry',return_value={'items':records}),patch('video_prompts.validate_media',return_value=True),patch.object(hf_cli,'ffprobe',return_value={'audio':{'duration':10}}):
            report=hf_cli.submit_batch(bdir,self.state,log=lambda *a:None)
        self.assertEqual(len(report['submitted']),1)
        lip = next(c["argv"] for c in self.creates() if c["argv"][2] == "wan2_7")
        j = self.journal(bdir)["jobs"]
        b = json.loads((bdir / "batch.json").read_text(encoding="utf-8"))
        ids = {it["stage"]: j[str(it["index"])].get("job_id") for it in b["items"]}
        self.assertEqual(lip[lip.index("--start-image") + 1], ids["character"])
        self.assertEqual(lip[lip.index("--audio-references") + 1], ids["voice"])

    def test_wait_timeout_is_not_failure(self):
        bdir = self.plan("static 1 angle=spam_calls")[0]
        self.vif("ledger", "init", "--cap", "100", "--note", "t")
        self.scenario(never_finish=True)
        self.vif("submit", "--batch", str(bdir))
        held_before = L.summary(self.state)
        r = self.vif("wait", "--batch", str(bdir), "--timeout", "1", "--interval", "0.2")
        self.assertEqual(r.returncode, 11, r.stderr)
        self.assertIn("still waiting", r.stdout)
        self.assertIn(self.journal(bdir)["jobs"]["0"]["status"], ("in_progress", "queued", "pending"))
        self.assertNotIn(self.journal(bdir)['jobs']['0']['status'], ('failed', 'submission_failed', 'unknown'))
        self.assertFalse(self.journal(bdir)['jobs']['0'].get('error'))
        self.assertEqual(L.summary(self.state), held_before, 'timeout keeps every hold unchanged')
        status = self.vif('status', '--batch', str(bdir), '--json')
        self.assertEqual(status.returncode, 0, status.stderr)
        self.assertIn(json.loads(status.stdout)['items'][0]['status'], ('in_progress', 'queued', 'pending'))
        self.scenario(finish_after=1)
        r = self.vif("wait", "--batch", str(bdir), "--timeout", "5", "--interval", "0")
        self.assertEqual(self.journal(bdir)["jobs"]["0"]["status"], "completed")
        self.assertTrue(self.journal(bdir)["jobs"]["0"]["url"].startswith("https://"))

    def test_recover_from_crash_after_call_with_saved_raw(self):
        bdir = self.plan("static 1 angle=spam_calls")[0]
        self.vif("ledger", "init", "--cap", "100", "--note", "t")
        # simulate a process killed after the CLI answered and the raw file was written, before the journal merge
        self.scenario(crash_after_raw=True)
        env = dict(self.env, VIF_TEST_CRASH_AFTER_RAW="1")
        r = self.vif("submit", "--batch", str(bdir), env=env)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.journal(bdir)["jobs"]["0"]["status"], "submitting")
        r = self.vif("recover", "--batch", str(bdir))
        self.assertEqual(r.returncode, 0, r.stderr)
        rec = self.journal(bdir)["jobs"]["0"]
        self.assertEqual(rec["status"], "queued")
        self.assertTrue(rec["job_id"])
        self.assertEqual(L.summary(self.state)["committed"], L.summary(self.state)["held"])
        self.assertEqual(len(self.creates()), 1)

    def test_recover_crash_before_raw_marks_unknown_and_adopts_exact_match(self):
        bdir = self.plan("static 1 angle=spam_calls")[0]
        self.vif("ledger", "init", "--cap", "100", "--note", "t")
        self.scenario(create="crash", created_at="2026-10-02T23:00:30Z")
        self.vif("submit", "--batch", str(bdir))
        self.assertEqual(self.journal(bdir)["jobs"]["0"]["status"], "unknown")
        r = self.vif("recover", "--batch", str(bdir))
        self.assertIn("candidate", r.stdout)
        self.assertEqual(self.journal(bdir)["jobs"]["0"]["status"], "unknown", "no adoption without --adopt")
        # The shared fake CLI drops all params except prompt. Its unaugmented
        # payload must remain a candidate, never proof of a full request match.
        r = self.vif("recover", "--batch", str(bdir), "--adopt")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(self.journal(bdir)['jobs']['0']['job_id'])
        self.assertGreater(L.summary(self.state)['unknown'], 0)
        # Complete only this fixture with the actual sent flags from calls.jsonl,
        # independently of the recorded fingerprint used by the adoption code.
        argv = self.creates()[0]['argv'][3:]
        params = {}
        for n in range(0, len(argv) - 1, 2):
            flag, value = argv[n:n + 2]
            params[flag[2:].replace('-', '_')] = value
        database = json.loads((self.fake / 'jobs.json').read_text(encoding='utf-8'))
        jid = next(iter(database))
        database[jid]['params'] = params
        (self.fake / 'jobs.json').write_text(json.dumps(database), encoding='utf-8')
        r = self.vif("recover", "--batch", str(bdir), "--adopt")
        self.assertEqual(r.returncode, 0, r.stderr)
        rec = self.journal(bdir)["jobs"]["0"]
        self.assertTrue(rec["job_id"])
        self.assertEqual(L.summary(self.state)["unknown"], 0)
        self.assertEqual(len(self.creates()), 1)


class FetchTests(Base):
    def test_fetch_verifies_media_and_rejects_corrupt(self):
        bdir = self.plan("video 1 recipe=ugc_talking_presenter duration=10")[0]
        self.vif("ledger", "init", "--cap", "100", "--note", "t")
        self.scenario(finish_after=1)
        fx = Path(self.tmp.name) / "fx"
        fx.mkdir()
        _ffmpeg("-f", "lavfi", "-i", "color=c=gray:s=64x112:d=1", "-frames:v", "1", str(fx / "img.png"))
        _ffmpeg("-f", "lavfi", "-i", "sine=f=440:d=1", "-c:a", "libmp3lame", str(fx / "a.mp3"))
        _ffmpeg("-f", "lavfi", "-i", "testsrc=s=64x112:d=1", "-f", "lavfi", "-i", "sine=d=1", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(fx / "v.mp4"))
        good = {"png": fx / "img.png", "mp3": fx / "a.mp3", "mp4": fx / "v.mp4"}

        def download(url, dest):
            shutil.copyfile(good[url.rsplit(".", 1)[1]], dest)
        self.vif("submit", "--batch", str(bdir)); self.vif("wait", "--batch", str(bdir), "--timeout", "10", "--interval", "0")
        # Wave 40b final gate: a job-id dependency needs fetched, verified media first (docs/video.md, "fetch before the second wave").
        self.assertEqual(hf_cli.fetch_batch(bdir, download=download)["fetched"], 2)
        review=self.vif('review-media','--batch',str(bdir),'--index','0,1','--reviewer','max','--evidence','Fixture Max reviewed generated image and voice')
        self.assertEqual(review.returncode,0,review.stdout+review.stderr)
        self.vif("submit", "--batch", str(bdir)); self.vif("wait", "--batch", str(bdir), "--timeout", "10", "--interval", "0")
        (bdir / "media.json").unlink()
        for p in (bdir / "media").iterdir():
            p.unlink()
        rep = hf_cli.fetch_batch(bdir, download=download)
        self.assertEqual(rep["fetched"], 3, rep)
        media = json.loads((bdir / "media.json").read_text(encoding="utf-8"))
        for rec in media.values():
            p = bdir / rec["path"]
            self.assertTrue(p.exists())
            self.assertEqual(rec["sha256"], hashlib.sha256(p.read_bytes()).hexdigest())
            self.assertNotIn("url", rec, "signed result URLs stay in jobs.json only")
        lip = next(r for r in media.values() if r["stage"] == "lipsync")
        self.assertEqual(lip["probe"]["video"]["codec"], "h264")
        (bdir / "media.json").unlink()
        for p in (bdir / "media").iterdir():
            p.unlink()

        def corrupt(url, dest):
            Path(dest).write_bytes(b"not media")
        rep = hf_cli.fetch_batch(bdir, download=corrupt)
        self.assertEqual(rep["fetched"], 0)
        self.assertEqual(len(rep["rejected"]), 3)
        self.assertFalse(list((bdir / "media").glob("*.part")))


if __name__ == "__main__":
    unittest.main()
