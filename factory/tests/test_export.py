# -*- coding: utf-8 -*-
"""Offline tests for the CP handoff export."""
import csv
import hashlib
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path

from factory.production import visible_policy_version
from factory.textcheck import compare, expected_strings
from factory.prompt_builder import load_presets

ROOT = Path(__file__).resolve().parents[2]
FACTORY = ROOT / "factory" / "factory.py"
ENV = dict(os.environ, FACTORY_NOW="2026-10-02T12:00:00+03:00", PYTHONIOENCODING="utf-8")


def run(*args):
    return subprocess.run([sys.executable, str(FACTORY), *args], capture_output=True, text=True, env=ENV, cwd=ROOT, encoding="utf-8")


def chunk(kind, payload):
    return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)


def png_1x1():
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(b"\x00\x00\x00\x00\xff")) + chunk(b"IEND", b"")


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); t = Path(self.tmp.name)
        self.out, self.state = t / "out", t / "state"
        self.assertEqual(run("plan", "--spread", "--n", "3", "--ratios", "1:1", "--out", str(self.out), "--state", str(self.state)).returncode, 0)
        self.bdir = self.out / "AIF-20261002-001"
        self.batch = json.load(open(self.bdir / "batch.json", encoding="utf-8"))
        (self.bdir / "img").mkdir()
        res = []
        for it in self.batch["items"]:
            (self.bdir / "img" / f"{it['id']}.png").write_bytes(png_1x1())
            res.append({"index": it["index"], "job_id": f"a{it['index']}000000-0000-4000-8000-000000000000", "status": "completed", "url": f"https://cdn.example/{it['index']}.png", "error": None})
        (self.bdir / "results.json").write_text(json.dumps(res), encoding="utf-8")
        self.assertEqual(run("ingest", "--batch", str(self.bdir), "--state", str(self.state), "--no-download").returncode, 0)
        # Explicit OCR double: export fixtures are verified, not missing text evidence.
        path = self.state / 'registry.json'
        registry = json.loads(path.read_text(encoding='utf-8'))
        for item in registry['items'].values():
            item['text_check'] = dict(compare(expected_strings(item), expected_strings(item)),
                                      engine='synthetic OCR fixture',
                                      visible_policy_version=visible_policy_version(load_presets()['guardrails']))
        path.write_text(json.dumps(registry), encoding='utf-8')

    def tearDown(self):
        self.tmp.cleanup()

    def test_ready_only_then_all_verified(self):
        r = run("export", "--batch", str(self.bdir), "--state", str(self.state))
        self.assertEqual(r.returncode, 4, "nothing approved yet → nothing ready")
        ids = [it["id"] for it in self.batch["items"]]
        reg = json.load(open(self.state / "registry.json", encoding="utf-8"))
        viewed_sha=hashlib.sha256((self.bdir/reg['items'][ids[0]]['local_path']).read_bytes()).hexdigest()
        (self.bdir / "verdicts.json").write_text(json.dumps({"batch_id": self.batch["batch_id"], "verdicts": {ids[0]: {"v": "approve", "job": reg["items"][ids[0]]["job_id"],"file_sha256":viewed_sha}}}), encoding="utf-8")
        self.assertEqual(run("verdicts", "--batch", str(self.bdir), "--state", str(self.state)).returncode, 0)
        r = run("export", "--batch", str(self.bdir), "--state", str(self.state), "--zip")
        self.assertEqual(r.returncode, 0, r.stderr)
        exp = self.bdir / "export"
        self.assertEqual(sorted(p.name for p in exp.iterdir()), sorted([f"{ids[0]}.png", "manifest.csv", "manifest.json"]))
        rows = list(csv.DictReader(open(exp / "manifest.csv", encoding="utf-8")))
        self.assertEqual(rows[0]["file"], f"{ids[0]}.png"); self.assertEqual(rows[0]["verdict"], "approve"); self.assertEqual(rows[0]["qa"], "ok")
        with zipfile.ZipFile(self.bdir / f"{self.batch['batch_id']}.zip") as z:
            self.assertIn("manifest.csv", z.namelist()); self.assertIn(f"{ids[0]}.png", z.namelist())
        r = run("export", "--batch", str(self.bdir), "--state", str(self.state), "--all-verified")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len([p for p in (self.bdir / "export").iterdir() if p.suffix == ".png"]), 3)
        m = json.load(open(self.bdir / "export" / "manifest.json", encoding="utf-8"))
        self.assertEqual(m["mode"], "verified"); self.assertEqual(len(m["files"]), 3); self.assertEqual(m["skipped"], [])

    def test_missing_file_is_skipped(self):
        ids = [it["id"] for it in self.batch["items"]]
        (self.bdir / "img" / f"{ids[1]}.png").unlink()
        r = run("export", "--batch", str(self.bdir), "--state", str(self.state), "--all-verified")
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("skipped 1", r.stdout)
        m = json.load(open(self.bdir / "export" / "manifest.json", encoding="utf-8"))
        self.assertEqual([s["id"] for s in m["skipped"]], [ids[1]])


if __name__ == "__main__":
    unittest.main()
