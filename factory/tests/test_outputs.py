"""Offline regression tests for output validation, merging and exports."""
import csv
import html
import io
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import outputs

from factory.tests.test_imagecheck import png, jpeg

PNG = png(2, 2)
JPEG = jpeg(2, 2)[:-2] + b"\x01" * 64 + b"\xff\xd9"


class OutputsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.batchdir = root / "out" / "batch"
        self.batchdir.mkdir(parents=True)
        self.args = SimpleNamespace(batch=str(self.batchdir), results=None,
                                    state=str(root / "state"), out=str(root / "out"), no_download=True)
        self.item = dict(copy={}, params={}, index=0, id="AIF_001_v1_1x1", concept="AIF_001", hook="Hook",
                         angle="angle", format="format", persona="persona", style="style",
                         model="model", ratio="1:1", risk_flags=[], prompt="Prompt", est_credits=1)
        self.batch = dict(batch_id="batch", created="2026-10-02", est_credits=1, items=[self.item])
        self.save_batch()
        self.regpath = root / "state" / "registry.json"
        self.stdout = redirect_stdout(io.StringIO())
        self.stdout.__enter__()
        self.addCleanup(self.stdout.__exit__, None, None, None)
        self.network = patch.object(outputs.urllib.request, "urlretrieve", side_effect=AssertionError("unexpected network"))
        self.download = self.network.start()
        self.addCleanup(self.network.stop)

    def save_batch(self):
        outputs.write_json(self.batchdir / "batch.json", self.batch)

    def ingest(self, rows):
        outputs.write_json(self.batchdir / "results.json", rows)
        return outputs.cmd_ingest(self.args)

    def registry(self):
        return outputs.read_json(self.regpath)

    def record(self):
        return self.registry()["items"][self.item["id"]]

    def completed(self):
        return [dict(index=0, status="completed", url="https://example.invalid/image")]

    def seed_approved(self, job_id="old-job"):
        row = dict(self.completed()[0], job_id=job_id)
        self.ingest([row])
        reg = self.registry()
        rec = reg["items"][self.item["id"]]
        rec.update(verdict="approve", verdict_at="old-time", verdict_job=job_id, image={"verified": True, "check": "png-full"}, local_path="img/old.png")
        dest = self.batchdir / rec["local_path"]
        dest.parent.mkdir(exist_ok=True)
        dest.write_bytes(PNG)
        outputs.write_json(self.regpath, reg)
        import hashlib
        row.update(native_path=rec['local_path'],native_sha256=hashlib.sha256(dest.read_bytes()).hexdigest())
        self.ingest([row])  # same-job ingest records the authoritative path + SHA
        return row, dest

    def verdicts(self, data):
        self.args.file = None
        outputs.write_json(self.batchdir / "verdicts.json", data)
        return outputs.cmd_verdicts(self.args)

    def test_same_job_keeps_file_and_verdict(self):
        row, dest = self.seed_approved()
        self.args.no_download = False
        row["url"] += "?renewed"
        self.assertEqual(self.ingest([row]), 0)
        self.download.assert_not_called()
        self.assertEqual(dest.read_bytes(), PNG)
        self.assertEqual(self.record()["verdict"], "approve")
        self.assertEqual(self.record()["verdict_at"], "old-time")
        self.assertNotIn("history", self.record())

    def test_new_job_replaces_atomically_and_archives_verdict(self):
        row, dest = self.seed_approved()
        old_url = row["url"]
        row.update(job_id="new-job", url=old_url + "/new")
        self.args.no_download = False
        def retrieve(url, target):
            self.assertEqual(url, row["url"])
            self.assertEqual(target, dest.with_name(dest.name + ".part"))
            self.assertEqual(dest.read_bytes(), PNG)
            target.write_bytes(PNG)
        self.download.side_effect = retrieve
        self.assertEqual(self.ingest([row]), 0)
        self.download.assert_called_once()
        self.assertEqual(dest.read_bytes(), PNG)
        rec = self.record()
        self.assertIsNone(rec["verdict"])
        self.assertIsNone(rec["verdict_at"])
        self.assertEqual(len(rec["history"]), 1)
        previous = rec["history"][0]
        self.assertEqual(previous["url"], old_url)
        self.assertEqual(previous["job_id"], "old-job")
        self.assertEqual(previous["local_path"], "img/old.png")
        self.assertEqual(previous["verdict"], "approve")
        self.assertTrue(previous["replaced_at"])

    def test_url_fallback_and_history_cap(self):
        row, dest = self.seed_approved(job_id=None)
        self.args.no_download = False
        self.ingest([row])
        self.download.assert_not_called()
        self.download.side_effect = lambda url, target: target.write_bytes(PNG)
        for n in range(12):
            row["url"] = f"https://example.invalid/{n}"
            self.ingest([row])
        self.assertEqual(self.download.call_count, 12)
        self.assertEqual(len(self.record()["history"]), 10)
        self.assertEqual(self.record()["history"][0]["url"], "https://example.invalid/1")
        self.assertEqual(dest.read_bytes(), PNG)

    def test_replacement_failure_retries_without_reusing_old_image(self):
        row, dest = self.seed_approved()
        row["job_id"] = "new-job"
        self.args.no_download = False
        self.download.side_effect = lambda url, target: target.write_bytes(b"invalid")
        self.ingest([row])
        self.assertEqual(dest.read_bytes(), PNG)
        self.assertIsNone(self.record()["local_path"])
        self.assertFalse(dest.with_name(dest.name + ".part").exists())
        self.download.side_effect = lambda url, target: target.write_bytes(PNG)
        self.ingest([row])
        self.assertEqual(self.download.call_count, 2)
        self.assertEqual((self.batchdir / self.record()["local_path"]).read_bytes(), PNG)
        self.assertEqual(len(self.record()["history"]), 1)

    def test_no_download_replacement_does_not_claim_old_image(self):
        row, dest = self.seed_approved()
        row["job_id"] = "new-job"
        self.ingest([row])
        self.download.assert_not_called()
        self.assertIsNone(self.record()["local_path"])
        self.assertIsNone(self.record()["verdict"])
        self.assertEqual(dest.read_bytes(), PNG)

    def test_wrapped_verdicts_wrong_batch_leaves_registry_unchanged(self):
        self.seed_approved()
        before = self.regpath.read_bytes()
        approved_before=(self.batchdir/'approved.txt').read_text()
        with redirect_stderr(io.StringIO()):
            self.assertEqual(self.verdicts({"batch_id": "OTHER", "verdicts": {self.item["id"]: None}}), 4)
        self.assertEqual(self.regpath.read_bytes(), before)
        self.assertEqual((self.batchdir / "approved.txt").read_text(), approved_before)

    def test_wrapped_null_clears_verdict_and_approved_file(self):
        self.seed_approved()
        self.assertEqual(self.verdicts({"batch_id": "batch", "verdicts": {self.item["id"]: None}}), 0)
        self.assertIsNone(self.record()["verdict"])
        self.assertIsNone(self.record()["verdict_at"])
        self.assertEqual((self.batchdir / "approved.txt").read_text(encoding="utf-8"), "")

    def test_legacy_verdicts_and_unknown_ids(self):
        self.seed_approved()
        self.assertEqual(self.verdicts({self.item["id"]: "approve"}), 0)
        self.assertEqual(self.record()["verdict"], "approve")
        self.assertIsNone(self.record()['verdict_file_sha256'])
        self.assertEqual((self.batchdir / "approved.txt").read_text(encoding="utf-8"), '')
        before = self.regpath.read_bytes()
        for data in ({"foreign": None}, {"batch_id": "batch", "verdicts": {"foreign": "reject"}}):
            with redirect_stderr(io.StringIO()):
                self.assertEqual(self.verdicts(data), 4)
            self.assertEqual(self.regpath.read_bytes(), before)
        self.assertEqual(self.verdicts({self.item["id"]: None}), 0)
        self.assertIsNone(self.record()["verdict_at"])

    def test_gallery_renders_verdict_and_batch_storage_key(self):
        self.seed_approved()
        self.assertEqual(outputs.cmd_gallery(self.args), 0)
        page = (self.batchdir / "gallery.html").read_text(encoding="utf-8")
        self.assertIn('data-verdict="approve"', page)
        self.assertIn("data-storage-key='factory-verdicts-batch'", page)
        self.assertIn("{batch_id:batch,verdicts:V}", page)
        self.assertLess(page.index("el.dataset.verdict?{v:el.dataset.verdict,job:el.dataset.job,file_sha256:el.dataset.verdictFileSha256||null}:null"), page.index("localStorage.getItem(K)"))
        self.assertNotIn("delete V[id]", page)

    def test_package_import(self):
        from factory.tests.offline_support38 import allow_command
        command=[sys.executable, "-c", "import factory.outputs"]
        with allow_command(command):
            result = subprocess.run(command,cwd=Path(__file__).resolve().parents[2],capture_output=True,text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_index_skips_corrupt_or_incomplete_batches(self):
        other = self.batchdir.parent / "OTHER"
        other.mkdir()
        path = other / "batch.json"
        invalid = ["{", "null"]
        for missing in ("items", "batch_id", "est_credits"):
            invalid.append({key: value for key, value in self.batch.items() if key != missing})
        for data in invalid:
            with self.subTest(data=data):
                if isinstance(data, str):
                    path.write_text(data, encoding="utf-8")
                else:
                    outputs.write_json(path, data)
                with redirect_stderr(io.StringIO()) as err:
                    self.assertEqual(outputs.cmd_gallery(self.args), 0)
                self.assertEqual(len(err.getvalue().splitlines()), 1)
                self.assertIn(str(path), err.getvalue())
                index = (other.parent / "index.html").read_text(encoding="utf-8")
                self.assertIn("1 batches", index)
                self.assertIn("batch/gallery.html", index)
                self.assertNotIn("OTHER/gallery.html", index)

    def test_invalid_results_leave_registry_absent_or_unchanged(self):
        invalid = [{}, [None], [{}], [dict(index=True, status="unknown")],
                   [dict(index="0", status="unknown")], [dict(index=99, status="unknown")],
                   [dict(index=0, status="banana")], [dict(index=0, status=[])],
                   [dict(index=0, status="completed")],
                   [dict(index=0, status="completed", url="http://example.invalid/a")],
                   [dict(index=0, status="completed", url="https://")],
                   [dict(index=0, status="unknown")] * 2,
                   [dict(index=0, status="unknown"), dict(status="failed")]]
        for seeded in (False, True):
            if seeded:
                outputs.write_json(self.regpath, {"items": {}, "next_concept": 47})
            before = self.regpath.read_bytes() if seeded else None
            for rows in invalid:
                with self.subTest(seeded=seeded, rows=rows), redirect_stderr(io.StringIO()) as err:
                    self.assertEqual(self.ingest(rows), 4)
                    self.assertEqual(len(err.getvalue().splitlines()), 1)
                    self.assertEqual(self.regpath.read_bytes() if self.regpath.exists() else None, before)

    def test_malformed_json(self):
        (self.batchdir / "results.json").write_text("{", encoding="utf-8")
        with redirect_stderr(io.StringIO()):
            self.assertEqual(outputs.cmd_ingest(self.args), 4)
        self.assertFalse(self.regpath.exists())

    def test_missing_and_pending_rows(self):
        self.assertEqual(self.ingest([]), 0)
        self.assertEqual(self.record()["status"], "unknown")
        for status in ("pending", "in_progress"):
            self.assertEqual(self.ingest([dict(index=0, status=status)]), 0)
            self.assertEqual(self.record()["status"], "unknown")

    def test_merge_preserves_completed_record_and_verdict(self):
        self.ingest(self.completed())
        reg = self.registry()
        rec = reg["items"][self.item["id"]]
        rec.update(verdict="approve", job_id="job", local_path="img/custom.png")
        path = self.batchdir / rec["local_path"]
        path.parent.mkdir()
        path.write_bytes(PNG)
        outputs.write_json(self.regpath, reg)
        self.ingest([])
        self.assertEqual(self.record(), rec)
        self.ingest([dict(index=0, status="unknown", url=None, job_id=None)])
        for key in ("status", "url", "verdict", "local_path", "job_id"):
            self.assertEqual(self.record()[key], rec[key])
        self.ingest([dict(index=0, status="failed", verdict="reject")])
        self.assertEqual(self.record()["status"], "failed")
        self.assertEqual(self.record()["verdict"], "approve")
        self.assertEqual(self.record()["local_path"], "img/custom.png")
        path.unlink()
        self.ingest([dict(index=0, status="failed")])
        self.assertIsNone(self.record()["local_path"])

    def test_download_retries_invalid_destination_and_cleans_stale_part(self):
        self.args.no_download = False
        dest = self.batchdir / "img" / (self.item["id"] + ".png")
        dest.parent.mkdir()
        part = dest.with_name(dest.name + ".part")
        for old in (b"", b"not an image"):
            dest.write_bytes(old)
            part.write_bytes(b"stale")
            def retrieve(url, target):
                self.assertEqual(target, part)
                self.assertFalse(part.exists())
                target.write_bytes(PNG)
                self.assertEqual(dest.read_bytes(), old)
            self.download.side_effect = retrieve
            self.assertEqual(self.ingest(self.completed()), 0)
            self.assertEqual(dest.read_bytes(), PNG)
            self.assertFalse(part.exists())
            self.assertEqual(self.record()["local_path"], "img/" + dest.name)
        self.assertEqual(self.download.call_count, 2)

    def test_failed_download_cleanup_and_success_clears_error(self):
        self.args.no_download = False
        dest = self.batchdir / "img" / (self.item["id"] + ".png")
        part = dest.with_name(dest.name + ".part")
        def broken(url, target):
            target.write_bytes(PNG)
            raise OSError("interrupted")
        for effect in (broken, lambda url, target: target.write_bytes(b""),
                       lambda url, target: target.write_bytes(b"<html>error</html>")):
            self.download.side_effect = effect
            self.ingest(self.completed())
            self.assertIsNone(self.record()["local_path"])
            self.assertIsInstance(self.record()["download_error"], str)
            self.assertFalse(part.exists())
            self.assertFalse(dest.exists())
        self.download.side_effect = lambda url, target: target.write_bytes(PNG)
        self.ingest(self.completed())
        self.assertNotIn("download_error", self.record())
        self.assertEqual(dest.read_bytes(), PNG)
        self.download.reset_mock()
        part.write_bytes(b"stale")
        self.ingest(self.completed())
        self.download.assert_not_called()
        self.assertFalse(part.exists())

    def test_html_escapes_all_metadata_and_attributes(self):
        attack = "<script>alert(1)</script>\"'&"
        for key in ("hook", "angle", "format", "persona", "style", "model", "ratio", "prompt"):
            self.item[key] = attack
        self.item["risk_flags"] = [attack]
        self.batch.update(batch_id=attack, created=attack)
        self.save_batch()
        outputs.write_json(self.regpath, {"items": {self.item["id"]: {"status": attack, "url": attack}}})
        outputs.cmd_gallery(self.args)
        page = (self.batchdir / "gallery.html").read_text(encoding="utf-8")
        self.assertNotIn(attack, page)
        escaped = html.escape(attack, quote=True)
        self.assertIn('data-id="' + self.item["id"] + '"', page)
        self.assertIn('src="' + escaped + '"', page)
        self.assertGreaterEqual(page.count(escaped), 18)
        renamed = self.batchdir.with_name("batch'&")
        self.batchdir.rename(renamed)
        outputs.write_index(renamed.parent, {"items": {}})
        index = (renamed.parent / "index.html").read_text(encoding="utf-8")
        self.assertNotIn(attack, index)
        self.assertIn(escaped, index)
        self.assertIn("batch&#x27;&amp;/gallery.html", index)

    def test_csv_guards_every_cell_and_uses_lf(self):
        for key, value in dict(concept="=concept", hook="=1+1", angle="+angle", format="-format",
                               persona="@persona", style="=style").items():
            self.item[key] = value
        self.save_batch()
        outputs.write_json(self.regpath, {"items": {self.item["id"]: {"status": "@status"}}})
        outputs.cmd_csv(self.args)
        data = (self.batchdir / "concepts.csv").read_bytes()
        self.assertNotIn(b"\r", data)
        self.assertTrue(data.endswith(b"\n"))
        rows = list(csv.reader(io.StringIO(data.decode("utf-8"))))
        self.assertEqual(rows[0], ["concept", "hook", "angle", "format", "persona", "style", "files", "status", "drive_folder", "author", "qa", "verdict", "concept_ref", "formula", "scene", "emotion", "parent_id"])
        self.assertEqual(len(rows[1]), 17)
        self.assertEqual(rows[1][1], "'=1+1")
        self.assertTrue(all(cell.startswith("'") for cell in rows[1][:6] + rows[1][7:8]))
        self.assertEqual(rows[1][8:12], ["", "AI Factory", "no_file", ""])
        self.assertEqual(rows[1][12:], [""] * 5)

    def test_counter_accepts_long_numbers_and_never_decreases(self):
        outputs.write_json(self.regpath, {"items": {"AIF_1000_v1_1x1": {}}, "next_concept": 1})
        self.ingest([])
        self.assertEqual(self.registry()["next_concept"], 1001)
        reg = self.registry()
        del reg["items"]["AIF_1000_v1_1x1"]
        outputs.write_json(self.regpath, reg)
        self.ingest([])
        self.assertEqual(self.registry()["next_concept"], 1001)
        reg = self.registry()
        reg["items"]["AI2_2000_v1_1x1"] = {}
        outputs.write_json(self.regpath, reg)
        self.ingest([])
        self.assertEqual(self.registry()["next_concept"], 2001)

    def test_old_export_is_stale_after_new_job(self):
        row, _ = self.seed_approved("OLD")
        export = {"batch_id": "batch", "verdicts": {self.item["id"]: {"v": "approve", "job": "OLD"}}}
        self.assertEqual(self.verdicts(export), 0)
        row["job_id"] = "NEW"
        self.ingest([row])
        with redirect_stderr(io.StringIO()) as err:
            self.assertEqual(self.verdicts(export), 4)
        self.assertIn("stale (1)", err.getvalue())
        self.assertIsNone(self.record()["verdict"])
        outputs.cmd_gallery(self.args)
        page = (self.batchdir / "gallery.html").read_text(encoding="utf-8")
        self.assertIn('data-job="NEW" data-verdict=""', page)
        self.assertNotIn('data-verdict="approve"', page)
        self.assertIn("x.job===el.dataset.job", page)
        self.assertIn("delete stored[id]", page)

    def test_mixed_stale_and_current_verdicts(self):
        self.seed_approved("NEW")
        second = dict(self.item, index=1, id="AIF_001_v2_1x1")
        self.batch["items"].append(second)
        self.save_batch()
        self.ingest([dict(index=1, status="failed", job_id="SECOND")])
        with redirect_stderr(io.StringIO()):
            self.assertEqual(self.verdicts({"batch_id": "batch", "verdicts": {
                self.item["id"]: {"v": "reject", "job": "OLD"},
                second["id"]: {"v": "rework", "job": "SECOND"}}}), 0)
        self.assertEqual(self.record()["verdict"], "approve")
        self.assertEqual(self.registry()["items"][second["id"]]["verdict"], "rework")

    def test_flat_legacy_verdict_is_stale_after_job_replacement(self):
        row, _ = self.seed_approved("OLD")
        row["job_id"] = "NEW"
        self.args.no_download = False
        self.download.side_effect = lambda url, target: target.write_bytes(PNG)
        self.assertEqual(self.ingest([row]), 0)
        self.assertTrue(self.record()["history"])
        self.assertEqual(outputs._qa(self.record(), self.batchdir), ["ok"])
        before = self.record()
        with redirect_stderr(io.StringIO()) as err:
            self.assertEqual(self.verdicts({self.item["id"]: "approve"}), 4)
        self.assertIn("stale (1): " + self.item["id"], err.getvalue())
        self.assertEqual(self.record(), before)
        for key in ("verdict", "verdict_job", "verdict_at"):
            self.assertIsNone(self.record()[key])
        self.assertEqual((self.batchdir / "approved.txt").read_text(), "")

    def test_integrity_failure_is_flagged_and_retried(self):
        self.args.no_download = False
        corrupt = bytearray(PNG)
        corrupt[corrupt.index(b"IDAT") + 4] ^= 1
        self.download.side_effect = lambda url, target: target.write_bytes(corrupt)
        self.ingest(self.completed())
        rec = self.record()
        self.assertIsNone(rec["local_path"])
        self.assertFalse(rec["image"]["verified"])
        self.assertIn("image_error", rec["risk_flags"])
        self.assertIn("CRC", rec["download_error"])
        outputs.cmd_gallery(self.args)
        page = (self.batchdir / "gallery.html").read_text(encoding="utf-8")
        self.assertIn("image_error", page)
        self.assertIn("CRC", page)
        self.download.side_effect = lambda url, target: target.write_bytes(PNG)
        self.ingest(self.completed())
        self.assertEqual(self.download.call_count, 2)
        self.assertTrue(self.record()["image"]["verified"])
        self.assertNotIn("image_error", self.record()["risk_flags"])
        dest = self.batchdir / self.record()["local_path"]
        dest.write_bytes(PNG[:33])
        self.args.no_download = True
        self.ingest(self.completed())
        self.assertIsNone(self.record()["local_path"])
        self.assertIn("download_error", self.record())

    def test_qa_csv_and_approved_blocked(self):
        self.seed_approved()
        second = dict(self.item, index=1, id="AIF_001_v2_1x1")
        self.batch["items"].append(second)
        self.save_batch()
        reg = self.registry()
        reg["items"][self.item["id"]]["risk_flags"] = ["ratio_mismatch", "image_error"]
        reg["items"][second["id"]] = dict(second, verdict="reject", local_path=None)
        outputs.write_json(self.regpath, reg)
        self.verdicts({self.item["id"]: "approve"})
        self.assertEqual((self.batchdir / "approved.txt").read_text(), "")
        blocked = (self.batchdir / "approved-blocked.txt").read_text()
        self.assertIn(self.item["id"] + ": ratio_mismatch,image_error", blocked)
        outputs.cmd_csv(self.args)
        with (self.batchdir / "concepts.csv").open(encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(rows[0]["qa"], "ratio_mismatch,image_error,no_file")
        self.assertEqual(rows[0]["verdict"], "mixed")

    def test_registry_paths_and_invalid_ids_all_commands(self):
        row, _ = self.seed_approved()
        reg = self.registry()
        reg["items"][self.item["id"]]["local_path"] = "../../escape.png"
        reg["items"]["../../bad"] = {"id": "../../bad"}
        for command in (outputs.cmd_ingest, outputs.cmd_gallery, outputs.cmd_csv, outputs.cmd_verdicts):
            outputs.write_json(self.regpath, reg)
            outputs.write_json(self.batchdir / "verdicts.json", {self.item["id"]: "approve"})
            self.args.file = None
            with redirect_stderr(io.StringIO()) as err:
                self.assertEqual(command(self.args), 0)
            self.assertEqual(len(err.getvalue().splitlines()), 1)
            self.assertIn("Skipped invalid registry ids", err.getvalue())
            if command in (outputs.cmd_ingest, outputs.cmd_verdicts):
                self.assertIsNone(self.record()["local_path"])
                self.assertEqual(self.record()["download_error"], "path escapes batch dir")
            if command == outputs.cmd_gallery:
                page = (self.batchdir / "gallery.html").read_text(encoding="utf-8")
                self.assertNotIn("../../escape.png", page)
                self.assertIn("path escapes batch dir", page)
        self.download.assert_not_called()

    def test_download_error_is_escaped(self):
        self.seed_approved()
        reg = self.registry()
        reg["items"][self.item["id"]]["download_error"] = '<script>"bad"</script>'
        outputs.write_json(self.regpath, reg)
        outputs.cmd_gallery(self.args)
        page = (self.batchdir / "gallery.html").read_text(encoding="utf-8")
        self.assertIn("&lt;script&gt;&quot;bad&quot;&lt;/script&gt;", page)
        self.assertNotIn('<script>"bad"</script>', page)

    def test_premature_verdicts_and_first_result_reset(self):
        for value in ("approve", {"v": "approve", "job": ""}, "reject", None):
            with redirect_stderr(io.StringIO()) as err:
                self.assertEqual(self.verdicts({self.item["id"]: value}), 4)
            self.assertIn("premature (1)", err.getvalue())
        reg = self.registry()
        reg["items"][self.item["id"]].update(verdict="approve", verdict_job="old", verdict_at="old")
        outputs.write_json(self.regpath, reg)
        self.ingest([dict(self.completed()[0], job_id="FIRST")])
        for key in ("verdict", "verdict_job", "verdict_at"):
            self.assertIsNone(self.record()[key])
        self.assertEqual((self.batchdir / "approved.txt").read_text(), "")

    def test_ready_exports_and_replacement(self):
        row, dest = self.seed_approved()
        import hashlib
        self.verdicts({self.item["id"]: dict(v='approve',job=row['job_id'],file_sha256=hashlib.sha256(dest.read_bytes()).hexdigest())})
        self.assertEqual(self.record()["verdict_job"], row["job_id"])
        self.assertEqual(outputs.ready(self.record(), self.batchdir), (True, None))
        outputs.cmd_gallery(self.args)
        page = (self.batchdir / "gallery.html").read_text(encoding="utf-8")
        self.assertIn('data-ready="1"', page)
        self.assertIn(".card[data-ready=", page)
        for changes, reason in (({"local_path": "missing.png"}, "no_file"),
                                ({"image": {}}, "not_verified"),
                                ({"risk_flags": ["ratio_mismatch"]}, "ratio_mismatch"),
                                ({"risk_flags": ["image_error"]}, "image_error"),
                                ({"verdict_job": "other"}, "stale_verdict"),
                                ({"status": "failed"}, "not_completed")):
            with self.subTest(reason=reason):
                reg = self.registry()
                rec = dict(self.record(), **changes)
                self.assertEqual(outputs.ready(rec, self.batchdir), (False, reason))
                reg["items"][self.item["id"]] = rec
                outputs._write_approved(self.batch, self.batchdir, reg)
                self.assertEqual((self.batchdir / "approved.txt").read_text(), "")
                self.assertIn(reason, (self.batchdir / "approved-blocked.txt").read_text())
        row["job_id"] = "NEW"
        self.ingest([row])
        self.assertIsNone(self.record()["verdict_job"])
        self.assertEqual((self.batchdir / "approved.txt").read_text(), "")
        self.assertEqual((self.batchdir / "approved-blocked.txt").read_text(), "")

    def test_failed_replacement_clears_verdict(self):
        self.seed_approved()
        self.ingest([dict(index=0, status="failed", job_id="NEW")])
        self.assertIsNone(self.record()["verdict"])
        self.assertEqual(outputs._qa(self.record(), self.batchdir), ["failed"])

    def test_qa_requires_file_and_verification(self):
        _, dest = self.seed_approved()
        self.assertEqual(outputs._qa(self.record(), self.batchdir), ["ok"])
        self.assertEqual(outputs._qa(dict(self.record(), image={}), self.batchdir), ["not_verified"])
        dest.write_bytes(JPEG)
        image = outputs.verify_image(dest)
        self.assertTrue(image["ok"])
        self.assertEqual(image["check"], "jpeg-markers")
        rec = dict(self.record(), image={"verified": image["ok"], "check": image["check"]})
        self.assertEqual(outputs._qa(rec, self.batchdir), ["jpeg_not_verified"])
        self.assertEqual(outputs.ready(rec, self.batchdir), (False, "jpeg_not_verified"))
        dest.unlink()
        self.assertEqual(outputs._qa(self.record(), self.batchdir), ["no_file"])

    def test_first_terminal_result_resets_pending_job_verdict(self):
        self.ingest([dict(index=0, status="unknown", job_id="FIRST")])
        reg = self.registry()
        reg["items"][self.item["id"]].update(verdict="approve", verdict_job="FIRST", verdict_at="old")
        outputs.write_json(self.regpath, reg)
        self.ingest([dict(self.completed()[0], job_id="FIRST")])
        self.assertIsNone(self.record()["verdict"])
        self.assertIsNone(self.record()["verdict_job"])

    def test_failed_new_job_never_reuses_old_image(self):
        self.seed_approved()
        self.ingest([dict(index=0, status="failed", job_id="NEW")])
        self.assertIsNone(self.record()["local_path"])
        self.ingest([dict(self.completed()[0], job_id="NEW")])
        self.assertIsNone(self.record()["local_path"])

    def test_regenerate_preserves_explicit_out_and_caller(self):
        explicit = self.batchdir.parent.parent / "exports"
        self.args.out = str(explicit)
        before = vars(self.args).copy()
        self.assertEqual(self.ingest([]), 0)
        self.assertTrue((explicit / "index.html").is_file())
        self.assertEqual(vars(self.args), before)

    def test_regenerate_defaults_to_batch_parent_without_mutating_caller(self):
        from core import HERE
        for value in (None, str(HERE / "out")):
            self.args.out = value
            before = vars(self.args).copy()
            outputs._regenerate(self.args, self.batchdir)
            self.assertTrue((self.batchdir.parent / "index.html").is_file())
            self.assertEqual(vars(self.args), before)
        del self.args.out
        outputs._regenerate(self.args, self.batchdir)
        self.assertFalse(hasattr(self.args, "out"))
