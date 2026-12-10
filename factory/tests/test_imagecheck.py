"""Offline header, lock and output integration checks."""
import io
import os
import struct
import subprocess
import sys
import tempfile
import time
import unittest
import zlib
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from factory.core import state_lock
from factory.imagecheck import check_image, ratio_of, read_dimensions, verify_image
from factory import outputs


def png(width, height):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress((b"\0" + bytes(width * 4)) * height))
            + chunk(b"IEND", b""))


def jpeg(width, height, marker=0xC0):
    frame = struct.pack(">BHHB", 8, height, width, 1) + b"\x01\x11\x00"
    return (b"\xff\xd8\xff\xe0\x00\x04OK\xff" + bytes([marker])
            + struct.pack(">H", len(frame) + 2) + frame + b"\xff\xda\x00\x02\xff\xd9")


class ImageCheckTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "image"

    def test_png_sizes_and_metadata(self):
        for width, height, ratio in [(1024, 1024, "1:1"), (768, 1366, "9:16"), (1024, 1280, "4:5")]:
            with self.subTest(ratio=ratio):
                data = png(width, height)
                self.path.write_bytes(data)
                self.assertEqual(read_dimensions(self.path), (width, height))
                self.assertEqual(check_image(self.path, ratio), dict(width=width, height=height,
                                 ratio=ratio, ratio_ok=True, bytes=len(data)))

    def test_jpeg_markers_and_skipped_segment(self):
        for marker in (0xC0, 0xC1, 0xC2):
            self.path.write_bytes(jpeg(768, 1366, marker))
            self.assertEqual(read_dimensions(self.path), (768, 1366))

    def test_truncated_and_non_images(self):
        for data in (b"", b"hello", png(10, 10)[:30], jpeg(10, 10)[:18],
                     b"\xff\xd8\xff\xe0\x00\x01", png(0, 10), jpeg(10, 0)):
            self.path.write_bytes(data)
            self.assertIsNone(read_dimensions(self.path))
            self.assertIn("error", check_image(self.path, "1:1"))
        self.assertIsNone(read_dimensions(self.root / "missing"))
        self.assertIn("error", check_image(self.root / "missing", "1:1"))

    def test_ratio_tolerance_and_mismatch(self):
        for width, height, expected in [(1, 1, "1:1"), (9, 16, "9:16"), (4, 5, "4:5"),
                                         (3, 4, "3:4"), (16, 9, "16:9"), (103, 100, "1:1"),
                                         (104, 100, "other"), (2, 1, "other"), (0, 0, "other")]:
            self.assertEqual(ratio_of(width, height), expected)
        self.path.write_bytes(png(1024, 1024))
        self.assertFalse(check_image(self.path, "9:16")["ratio_ok"])

    def holder(self, seconds=1):
        code = ("import sys,time; from pathlib import Path; from factory.core import state_lock; "
                "ctx=state_lock(Path(sys.argv[1])); ctx.__enter__(); "
                "print('held',flush=True); time.sleep(float(sys.argv[2])); ctx.__exit__(None,None,None)")
        from factory.tests.offline_support38 import allow_command
        command=[sys.executable, "-c", code, str(self.root), str(seconds)]
        with allow_command(command):
            proc = subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,
                                    cwd=Path(__file__).resolve().parents[2])
        self.addCleanup(lambda: proc.poll() is None and proc.kill())
        self.assertEqual(proc.stdout.readline().strip(), "held")
        return proc

    def test_lock_separate_process_waits(self):
        proc = self.holder()
        start = time.monotonic()
        with state_lock(self.root):
            self.assertGreater(time.monotonic() - start, 0.7)
        self.assertEqual(proc.wait(timeout=5), 0)
        proc.communicate()

    def test_lock_timeout_and_process_death(self):
        proc = self.holder(10)
        with self.assertRaisesRegex(TimeoutError, "state is locked by another factory process"):
            with state_lock(self.root, timeout_s=0.2, stale_s=0):
                self.fail("acquired held lock")
        proc.kill()
        proc.communicate(timeout=5)
        with state_lock(self.root, timeout_s=0.5):
            pass

    def test_lock_exception_releases(self):
        with self.assertRaisesRegex(ValueError, "failure"):
            with state_lock(self.root):
                raise ValueError("failure")
        with state_lock(self.root, timeout_s=0.2):
            pass
        self.assertTrue((self.root / ".lock").exists())

    def test_verify_integrity(self):
        valid = png(2, 2)
        self.path.write_bytes(valid)
        self.assertEqual(verify_image(self.path), {"ok": True, "reason": None, "check": "png-full"})
        corrupt = bytearray(valid)
        corrupt[corrupt.index(b"IDAT") + 4] ^= 1
        for data in (bytes(corrupt), valid[:33], jpeg(2, 2)[:-2],
                     jpeg(2, 2).replace(b"\xff\xda", b"xx")):
            self.path.write_bytes(data)
            result = verify_image(self.path)
            self.assertFalse(result["ok"])
            self.assertTrue(result["reason"])

    def setup_batch(self):
        self.bdir = self.root / "out" / "batch"
        self.bdir.mkdir(parents=True)
        self.state = self.root / "state"
        self.args = SimpleNamespace(batch=str(self.bdir), state=str(self.state), results=None,
                                    file=None, out=str(self.bdir.parent), no_download=False)
        self.item = dict(copy={}, params={}, index=0, id="AIF_001_v1_9x16", concept="AIF_001", est_credits=1, ratio="9:16", risk_flags=["existing"],
                         angle="angle", format="format", persona="", style="style", model="model",
                         hook="hook", prompt="prompt")
        outputs.write_json(self.bdir / "batch.json", dict(batch_id="batch", items=[self.item],
                                                        est_credits=1, created="today"))
        outputs.write_json(self.bdir / "results.json", [dict(index=0, status="completed",
                                                           url="https://example.invalid/image", job_id="JOB")])

    def record(self):
        return outputs.load_registry(self.state)["items"][self.item["id"]]

    def test_ingest_download_existing_gallery_and_recheck(self):
        self.setup_batch()
        with redirect_stdout(io.StringIO()), patch.object(outputs.urllib.request, "urlretrieve",
                side_effect=lambda url, target: target.write_bytes(png(1024, 1024))) as download:
            self.assertEqual(outputs.cmd_ingest(self.args), 0)
            self.args.no_download = True
            self.assertEqual(outputs.cmd_ingest(self.args), 0)
            download.assert_called_once()
            self.assertEqual(self.record()["risk_flags"], ["existing", "ratio_mismatch"])
            outputs.cmd_gallery(self.args)
            page = (self.bdir / "gallery.html").read_text(encoding="utf-8")
            self.assertIn("completed · 1024×1024", page)
            self.assertIn('<span class="tag risk">ratio_mismatch</span>', page)
            (self.bdir / self.record()["local_path"]).write_bytes(png(768, 1366))
            outputs.cmd_ingest(self.args)
            self.assertEqual(self.record()["risk_flags"], ["existing"])
            self.assertTrue(self.record()["image"]["ratio_ok"])

    def test_no_file_skips_check_and_errors_do_not_fail_ingest(self):
        self.setup_batch()
        self.args.no_download = True
        with redirect_stdout(io.StringIO()), patch.object(outputs, "check_image") as check:
            self.assertEqual(outputs.cmd_ingest(self.args), 0)
            check.assert_not_called()
            self.assertNotIn("image", self.record())
        dest = self.bdir / "img" / (self.item["id"] + ".png")
        dest.parent.mkdir()
        dest.write_bytes(png(1024, 1024))
        with redirect_stdout(io.StringIO()), patch.object(outputs, "check_image", side_effect=ValueError("bad check")):
            self.assertEqual(outputs.cmd_ingest(self.args), 0)
        self.assertEqual(self.record()["image"], {"error": "bad check", "verified": True, "check": "png-full"})
        self.assertIsNotNone(self.record()["local_path"])

    def test_commands_lock_registry_and_handle_timeout(self):
        self.setup_batch()
        outputs.write_json(self.bdir / "verdicts.json", {self.item["id"]: "approve"})
        for command in (outputs.cmd_ingest, outputs.cmd_verdicts):
            with patch.object(outputs, "state_lock", side_effect=TimeoutError("state is locked")), redirect_stderr(io.StringIO()) as err:
                self.assertEqual(command(self.args), outputs.EXIT_RESULTS)
                self.assertEqual(len(err.getvalue().splitlines()), 1)
                self.assertFalse((self.state / "registry.json").exists())
            with redirect_stdout(io.StringIO()):
                self.args.no_download = True
                outputs.cmd_ingest(self.args)
            original = outputs.load_registry
            def locked_load(state):
                self.assertTrue((state / ".lock").exists())
                self.assertTrue((self.bdir / ".lock").exists())
                return original(state)
            with patch.object(outputs, "load_registry", side_effect=locked_load), redirect_stdout(io.StringIO()):
                self.args.no_download = True
                self.assertEqual(command(self.args), 0)
            self.assertTrue((self.state / ".lock").exists())
            (self.state / "registry.json").unlink()

    def test_png_depth_palette_adam7_and_filters(self):
        def make(depth, colour, raw, interlace=0, palette=False):
            def chunk(kind, data):
                return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
            return (b"\x89PNG\r\n\x1a\n"
                    + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, depth, colour, 0, 0, interlace))
                    + (chunk(b"PLTE", b"\0\0\0") if palette else b"")
                    + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
        for data, expected in ((make(16, 2, bytes(26)), True),
                               (make(16, 2, bytes(25)), False),
                               (make(8, 3, bytes(6)), False),
                               (make(8, 6, bytes(19), 1), True),
                               (make(8, 6, bytes(18), 1), False),
                               (make(8, 6, bytes(10) + b"\5" + bytes(8), 1), False),
                               (make(8, 6, b"\5" + bytes(17)), False)):
            self.path.write_bytes(data)
            self.assertEqual(verify_image(self.path)["ok"], expected)
            self.assertEqual(verify_image(self.path)["check"], "png-full")
        for colour, depths in {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8),
                               4: (8, 16), 6: (8, 16)}.items():
            for depth in depths:
                size = 2 * (1 + (2 * depth * {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[colour] + 7) // 8)
                for delta in (-1, 0, 1):
                    with self.subTest(colour=colour, depth=depth, delta=delta):
                        self.path.write_bytes(make(depth, colour, bytes(size + delta), palette=True))
                        self.assertEqual(verify_image(self.path)["ok"], delta == 0)
        self.path.write_bytes(jpeg(2, 2))
        self.assertEqual(verify_image(self.path)["check"], "jpeg-markers")

    def test_batch_then_state_lock_order(self):
        from contextlib import contextmanager
        self.setup_batch()
        self.args.no_download = True
        outputs.write_json(self.bdir / "verdicts.json", {self.item["id"]: "approve"})
        events = []
        @contextmanager
        def lock(path):
            events.append(("enter", path))
            yield
            events.append(("exit", path))
        for command in (outputs.cmd_ingest, outputs.cmd_verdicts):
            events.clear()
            with patch.object(outputs, "state_lock", lock), redirect_stdout(io.StringIO()):
                self.assertEqual(command(self.args), 0)
            self.assertEqual(events, [("enter", self.bdir), ("enter", self.state),
                                      ("exit", self.state), ("exit", self.bdir)])

    def test_palette_indices_and_reconstructed_filters(self):
        def make(width, height, depth, colour, raw, palette=None, late=False, interlace=0):
            def chunk(kind, payload):
                return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload))
            pal = chunk(b"PLTE", palette) if palette is not None else b""
            return (bytes.fromhex("89504e470d0a1a0a")
                    + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, depth, colour, 0, 0, interlace))
                    + (b"" if late else pal) + chunk(b"IDAT", zlib.compress(raw))
                    + (pal if late else b"") + chunk(b"IEND", b""))
        cases = [
            (make(1, 1, 8, 3, bytes([0, 1]), bytes(3)), False),
            (make(1, 1, 8, 3, bytes([0, 0]), bytes(3), late=True), False),
            (make(4, 1, 2, 3, bytes([0, 0x1b]), bytes(12)), True),
            (make(2, 1, 8, 2, bytes([1, 10, 20, 30, 5, 6, 7])), True),
            (make(2, 2, 8, 2, bytes([0, 10, 20, 30, 40, 50, 60, 4, 1, 2, 3, 4, 5, 6])), True),
        ]
        # Every filter must reconstruct indices before validating them.
        for filter_type, encoded in [(1, [1, 1]), (2, [0, 1]), (3, [1, 1]), (4, [0, 1])]:
            cases.append((make(2, 2, 8, 3, bytes([0, 1, 1, filter_type, *encoded]), bytes(6)), False))
        # Unused packed padding bits are not pixels; all palette depths work.
        for depth in (1, 2, 4, 8):
            cases.append((make(1, 1, depth, 3, bytes([0, (1 << (8-depth))-1]), bytes(3)), True))
            cases.append((make(1, 1, depth, 3, bytes([0, 1 << (8-depth)]), bytes(3)), False))
        # 2x2 Adam7: three nonempty passes, each starts with a zero previous row.
        cases.append((make(2, 2, 8, 3, bytes([2, 1, 2, 1, 2, 1, 1]), bytes(6), interlace=1), True))
        for i, (data, expected) in enumerate(cases):
            with self.subTest(case=i):
                self.path.write_bytes(data)
                self.assertEqual(verify_image(self.path)["ok"], expected)
