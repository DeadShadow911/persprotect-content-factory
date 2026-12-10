"""Local image measuring through ffmpeg: palette, luma stats, dhash, ratio and JPEG prep."""
from __future__ import annotations

import math
import subprocess
from pathlib import Path

try:
    from . import imagecheck
except ImportError:
    import imagecheck


def _ffmpeg():
    from anim import ensure_ffmpeg
    ensure_ffmpeg()
    return 'ffmpeg'


def _run(args):
    result = subprocess.run(args, capture_output=True)
    if result.returncode:
        raise ValueError('ffmpeg failed: ' + result.stderr.decode('utf-8', 'replace')[:300])
    return result.stdout


def rgb_thumb(path, w, h):
    data = _run([_ffmpeg(), '-v', 'error', '-i', str(path), '-frames:v', '1',
                 '-vf', f'scale={w}:{h}:flags=area', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'])
    if len(data) != w * h * 3:
        raise ValueError(f'ffmpeg returned {len(data)} bytes, expected {w * h * 3}')
    return data


def palette(path, k=5):
    data = rgb_thumb(path, 64, 64)
    hist = {}
    total = 64 * 64
    for i in range(0, len(data), 3):
        r, g, b = data[i], data[i + 1], data[i + 2]
        key = (r >> 4, g >> 4, b >> 4)
        count, sr, sg, sb = hist.get(key, (0, 0, 0, 0))
        hist[key] = (count + 1, sr + r, sg + g, sb + b)
    accepted = []
    for key, (count, sr, sg, sb) in sorted(hist.items(), key=lambda kv: (-kv[1][0], kv[0])):
        center = (key[0] << 4 | 8, key[1] << 4 | 8, key[2] << 4 | 8)
        target = next((a for a in accepted if math.dist(center, a['center']) < 48), None)
        if target is None:
            accepted.append({'center': center, 'count': count, 'sr': sr, 'sg': sg, 'sb': sb})
        else:
            target['count'] += count
            target['sr'] += sr
            target['sg'] += sg
            target['sb'] += sb
    accepted.sort(key=lambda a: (-a['count'], a['center']))
    return [{'hex': '#%02x%02x%02x' % (round(a['sr'] / a['count']), round(a['sg'] / a['count']),
                                       round(a['sb'] / a['count'])),
             'share': round(a['count'] / total, 3)} for a in accepted[:k]]


def stats(path):
    data = rgb_thumb(path, 64, 64)
    lumas, sats = [], []
    for i in range(0, len(data), 3):
        r, g, b = data[i], data[i + 1], data[i + 2]
        lumas.append(0.299 * r + 0.587 * g + 0.114 * b)
        high, low = max(r, g, b), min(r, g, b)
        sats.append((high - low) / high if high else 0.0)
    mean = sum(lumas) / len(lumas)
    variance = sum((v - mean) ** 2 for v in lumas) / len(lumas)
    return {'luma': round(mean, 3), 'contrast': round(math.sqrt(variance), 3),
            'saturation': round(sum(sats) / len(sats), 3)}


def dhash(path):
    gray = _run([_ffmpeg(), '-v', 'error', '-i', str(path), '-frames:v', '1',
                 '-vf', 'scale=9:8:flags=area', '-pix_fmt', 'gray', '-f', 'rawvideo', '-'])
    if len(gray) != 9 * 8:
        raise ValueError('ffmpeg returned an unexpected gray thumb')
    bits = 0
    for row in range(8):
        for col in range(8):
            bits <<= 1
            if gray[row * 9 + col] > gray[row * 9 + col + 1]:
                bits |= 1
    return f'{bits:016x}'


def hamming(a, b):
    return bin(int(a, 16) ^ int(b, 16)).count('1')


def nearest_ratio(w, h):
    standard = {'1:1': 1.0, '4:5': 4 / 5, '9:16': 9 / 16, '16:9': 16 / 9}
    value = w / h
    name = min(standard, key=lambda key: abs(value - standard[key]))
    if abs(value - standard[name]) > 0.06:
        divisor = math.gcd(w, h)
        return f'{w // divisor}:{h // divisor}'
    return name


def measure(path):
    dimensions = imagecheck.read_dimensions(path)
    if dimensions is None:
        raise ValueError('unreadable or unsupported image')
    width, height = dimensions
    return {'width': width, 'height': height, 'ratio': nearest_ratio(width, height),
            'palette': palette(path), 'stats': stats(path), 'dhash': dhash(path)}


def _mime(data):
    if data[:8] == b'\x89PNG\r\n\x1a\n':
        return 'image/png'
    if data[:2] == b'\xff\xd8':
        return 'image/jpeg'
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        return 'image/webp'
    return None


def prepare_image(path, max_side):
    path = Path(path)
    data = path.read_bytes()
    mime = _mime(data)
    if mime is None:
        raise ValueError('unsupported image signature')
    dimensions = imagecheck.read_dimensions(data)
    if dimensions is None:
        raise ValueError('unreadable image')
    width, height = dimensions
    if max(width, height) <= max_side and mime in ('image/png', 'image/jpeg'):
        return data, mime
    scale = f'scale={max_side}:-1' if width >= height else f'scale=-1:{max_side}'
    jpeg = _run([_ffmpeg(), '-v', 'error', '-i', str(path), '-frames:v', '1', '-vf', scale,
                 '-q:v', '3', '-f', 'image2pipe', '-vcodec', 'mjpeg', '-'])
    return jpeg, 'image/jpeg'
