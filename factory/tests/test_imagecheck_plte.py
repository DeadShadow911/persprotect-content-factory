# -*- coding: utf-8 -*-
"""Regression for REVIEW-7 N8: a second or late PLTE must not rescue an out-of-range palette index."""
import struct
import sys
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from imagecheck import verify_image  # noqa: E402


def chunk(kind: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)


def palette_png(chunks_after_ihdr: list) -> bytes:
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 3, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + b"".join(chunks_after_ihdr) + chunk(b"IEND", b"")


class PlteOrderTests(unittest.TestCase):
    def setUp(self):
        self.idat_index1 = chunk(b"IDAT", zlib.compress(b"\x00\x01"))   # one scanline: filter 0, palette index 1
        self.idat_index0 = chunk(b"IDAT", zlib.compress(b"\x00\x00"))

    def _write(self, data):
        import tempfile
        f = tempfile.NamedTemporaryFile(suffix=".png", delete=False); f.write(data); f.close()
        self.addCleanup(lambda: Path(f.name).unlink(missing_ok=True))
        return f.name

    def test_second_plte_after_idat_is_rejected(self):
        data = palette_png([chunk(b"PLTE", b"\x00\x00\x00"), self.idat_index1, chunk(b"PLTE", b"\x00\x00\x00\xff\xff\xff")])
        r = verify_image(self._write(data))
        self.assertFalse(r["ok"]); self.assertIn("PLTE", r["reason"])

    def test_single_plte_index_in_range_passes(self):
        data = palette_png([chunk(b"PLTE", b"\x00\x00\x00\xff\xff\xff"), self.idat_index1])
        self.assertTrue(verify_image(self._write(data))["ok"])

    def test_single_plte_index_out_of_range_fails(self):
        data = palette_png([chunk(b"PLTE", b"\x00\x00\x00"), self.idat_index1])
        self.assertFalse(verify_image(self._write(data))["ok"])

    def test_plte_after_idat_fails_even_when_only_one(self):
        data = palette_png([self.idat_index0, chunk(b"PLTE", b"\x00\x00\x00")])
        self.assertFalse(verify_image(self._write(data))["ok"])


if __name__ == "__main__":
    unittest.main()
