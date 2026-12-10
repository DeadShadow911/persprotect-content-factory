"""Small lossless PNG codec for deterministic panel exports; no image generator."""
import struct
import zlib
from pathlib import Path
from functools import lru_cache


def decode(path):
    return _decode(Path(path).read_bytes())


@lru_cache(maxsize=8)
def _decode(data):
    from imagecheck import verify_image
    if not verify_image(data)['ok']:
        raise ValueError('invalid image')
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('panel extraction requires a PNG source')
    pos, raw, palette, alpha = 8, b'', b'', b''
    while pos < len(data):
        n = struct.unpack('>I', data[pos:pos+4])[0]
        kind, chunk = data[pos+4:pos+8], data[pos+8:pos+8+n]
        if kind == b'IHDR':
            w, h, depth, color, _, _, interlace = struct.unpack('>IIBBBBB', chunk)
        elif kind == b'IDAT': raw += chunk
        elif kind == b'PLTE': palette = chunk
        elif kind == b'tRNS': alpha = chunk
        pos += n+12
    if depth != 8 or interlace or color not in (0, 2, 3, 4, 6):
        raise ValueError('export a non-interlaced 8-bit PNG before panel extraction')
    channels = {0:1, 2:3, 3:1, 4:2, 6:4}[color]
    raw = zlib.decompress(raw)
    stride, previous, rows = w*channels, bytearray(w*channels), []
    for y in range(h):
        start = y*(stride+1)
        filt, row = raw[start], bytearray(raw[start+1:start+stride+1])
        for i in range(stride):
            a = row[i-channels] if i >= channels else 0
            b, c = previous[i], previous[i-channels] if i >= channels else 0
            p = a+b-c
            ds = [abs(p-a), abs(p-b), abs(p-c)]
            predictor = (0, a, b, (a+b)//2, (a,b,c)[ds.index(min(ds))])[filt]
            row[i] = (row[i]+predictor)&255
        rgba = bytearray()
        for x in range(w):
            px = row[x*channels:(x+1)*channels]
            if color == 6: rgba.extend(px)
            elif color == 2: rgba.extend((*px, 255))
            elif color == 0: rgba.extend((px[0],)*3+(255,))
            elif color == 4: rgba.extend((px[0],)*3+(px[1],))
            else:
                k = px[0]
                rgba.extend((*palette[k*3:k*3+3], alpha[k] if k < len(alpha) else 255))
        rows.append(bytes(rgba))
        previous = row
    return w, h, rows


def encode(w, h, rows):
    def chunk(kind, value):
        return struct.pack('>I', len(value))+kind+value+struct.pack('>I', zlib.crc32(kind+value)&0xffffffff)
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR', struct.pack('>IIBBBBB', w,h,8,6,0,0,0))
            +chunk(b'IDAT', zlib.compress(b''.join(b'\0'+row for row in rows)))+chunk(b'IEND', b''))


def crop_bytes(path, box):
    w,h,rows = decode(path)
    if (not isinstance(box, list) or len(box)!=4 or any(type(n) is not int for n in box)
            or not 0 <= box[0] < box[2] <= w or not 0 <= box[1] < box[3] <= h):
        raise ValueError('crop coordinates outside board')
    x,y,r,b = box
    return encode(r-x, b-y, [row[x*4:r*4] for row in rows[y:b]])
