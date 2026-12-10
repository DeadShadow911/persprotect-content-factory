import shutil
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from factory import reference_measure as M

HERE = Path(__file__).resolve().parents[1]


def half_png(path, size=64):
    def chunk(kind, payload):
        return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', zlib.crc32(kind + payload))
    row = b'\x00' + b'\xff\x00\x00' * (size // 2) + b'\x00\x00\xff' * (size // 2)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0))
                     + chunk(b'IDAT', zlib.compress(row * size)) + chunk(b'IEND', b''))
    return path


def _ffmpeg_ready():
    try:
        from factory import anim
        anim.ensure_ffmpeg()
    except Exception:
        return False
    return bool(shutil.which('ffmpeg'))


class PureTests(unittest.TestCase):
    def test_hamming(self):
        self.assertEqual(M.hamming('0000000000000000', '0000000000000000'), 0)
        self.assertEqual(M.hamming('0000000000000000', '0000000000000001'), 1)
        self.assertEqual(M.hamming('ffffffffffffffff', '0000000000000000'), 64)

    def test_nearest_ratio(self):
        self.assertEqual(M.nearest_ratio(64, 64), '1:1')
        self.assertEqual(M.nearest_ratio(40, 50), '4:5')
        self.assertEqual(M.nearest_ratio(9, 16), '9:16')
        self.assertEqual(M.nearest_ratio(16, 9), '16:9')
        self.assertEqual(M.nearest_ratio(300, 200), '3:2')


@unittest.skipUnless(_ffmpeg_ready(), 'ffmpeg unavailable after anim.ensure_ffmpeg()')
class MeasureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(self.tmp.cleanup)
        self.image = half_png(Path(self.tmp.name) / 'half.png')

    def test_palette_red_blue(self):
        colors = M.palette(self.image, k=2)
        self.assertEqual({c['hex'] for c in colors}, {'#ff0000', '#0000ff'})
        for color in colors:
            self.assertAlmostEqual(color['share'], 0.5, places=2)

    def test_dhash_stable(self):
        first, second = M.dhash(self.image), M.dhash(self.image)
        self.assertEqual(first, second)
        self.assertEqual(len(first), 16)
        self.assertEqual(M.hamming(first, first), 0)

    def test_measure(self):
        measured = M.measure(self.image)
        self.assertEqual((measured['width'], measured['height']), (64, 64))
        self.assertEqual(measured['ratio'], '1:1')
        self.assertIn('stats', measured)
        self.assertEqual(len(measured['palette']), 2)

    def test_prepare_image_keeps_small_png(self):
        data, mime = M.prepare_image(self.image, 100)
        self.assertEqual(mime, 'image/png')
        self.assertTrue(data.startswith(b'\x89PNG'))

    def test_prepare_image_converts_large(self):
        data, mime = M.prepare_image(self.image, 32)
        self.assertEqual(mime, 'image/jpeg')
        self.assertTrue(data.startswith(b'\xff\xd8'))


@unittest.skipUnless(_ffmpeg_ready(), 'ffmpeg unavailable after anim.ensure_ffmpeg()')
class RgbThumbTests(unittest.TestCase):
    def test_length_checked(self):
        with tempfile.TemporaryDirectory(dir=HERE / 'tests') as directory:
            image = half_png(Path(directory) / 'half.png')
            self.assertEqual(len(M.rgb_thumb(image, 8, 8)), 8 * 8 * 3)


if __name__ == '__main__':
    unittest.main()
