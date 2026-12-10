"""Small, offline PNG/JPEG header inspection; no image decoding dependencies."""
from pathlib import Path
import io
import struct
try:
    from . import media_cache
except ImportError:
    import media_cache


def webp_dimensions(data):
    """Validate RIFF chunk boundaries and an actual VP8/VP8L image payload.

    This is structural inspection, not a complete entropy-stream decoder.
    Animated WebP is deliberately unsupported for static reference images.
    """
    if len(data) < 20 or data[8:12] != b'WEBP' or int.from_bytes(data[4:8], 'little') + 8 != len(data):
        return None
    pos, canvas, size = 12, None, None
    while pos < len(data):
        if pos + 8 > len(data):
            return None
        kind = data[pos:pos + 4]
        length = int.from_bytes(data[pos + 4:pos + 8], 'little')
        end = pos + 8 + length
        if end + length % 2 > len(data):
            return None
        chunk = data[pos + 8:end]
        if kind == b'VP8X':
            if pos != 12 or length != 10 or chunk[0] & 0xc3 or chunk[1:4] != b'\0' * 3:
                return None
            canvas = (1 + int.from_bytes(chunk[4:7], 'little'), 1 + int.from_bytes(chunk[7:10], 'little'))
        elif kind in (b'ANIM', b'ANMF'):
            return None
        elif kind in (b'VP8 ', b'VP8L'):
            if size is not None:
                return None
            if kind == b'VP8 ':
                if length <= 10 or chunk[0] & 1 or chunk[3:6] != b'\x9d\x01\x2a':
                    return None
                partition = int.from_bytes(chunk[:3], 'little') >> 5
                if not partition or partition > length - 10:
                    return None
                w, h = struct.unpack('<HH', chunk[6:10])
                size = (w & 0x3fff, h & 0x3fff)
                if not all(size):
                    return None
            else:
                if length <= 5 or chunk[0] != 0x2f:
                    return None
                bits = int.from_bytes(chunk[1:5], 'little')
                if bits >> 29:
                    return None
                size = (1 + (bits & 0x3fff), 1 + ((bits >> 14) & 0x3fff))
        pos = end + length % 2
    return size if size and (canvas is None or canvas == size) else None


def read_dimensions(path) -> tuple[int, int] | None:
    """Read a complete PNG IHDR or JPEG SOF0/1/2 segment."""
    try:
        with io.BytesIO(path if isinstance(path, bytes) else media_cache.read(path,media_cache.MAX_IMAGE_BYTES)) as fh:
            head = fh.read(8)
            if head[:4] == b'RIFF':
                data = head + fh.read()
                return webp_dimensions(data)
            if head == b"\x89PNG\r\n\x1a\n":
                chunk = fh.read(25)
                if len(chunk) != 25 or chunk[:8] != b"\x00\x00\x00\x0dIHDR":
                    return None
                width, height = struct.unpack(">II", chunk[8:16])
                return (width, height) if width and height else None
            if head[:2] != b"\xff\xd8":
                return None
            fh.seek(2)
            while True:
                if fh.read(1) != b"\xff":
                    return None
                marker = fh.read(1)
                while marker == b"\xff":
                    marker = fh.read(1)
                if not marker or marker in (b"\x00", b"\xd9", b"\xda"):
                    return None
                if marker == b"\x01" or 0xD0 <= marker[0] <= 0xD7:
                    continue
                length_bytes = fh.read(2)
                if len(length_bytes) != 2:
                    return None
                length = int.from_bytes(length_bytes, "big")
                if length < 2:
                    return None
                segment = fh.read(length - 2)
                if len(segment) != length - 2:
                    return None
                if marker[0] in (0xC0, 0xC1, 0xC2):
                    if len(segment) < 6 or not segment[5] or len(segment) != 6 + 3 * segment[5]:
                        return None
                    height, width = struct.unpack(">HH", segment[1:5])
                    return (width, height) if width and height else None
    except (OSError, ValueError):
        return None


def ratio_of(width, height) -> str:
    if width <= 0 or height <= 0:
        return "other"
    ratios = {"1:1": 1, "9:16": 9 / 16, "4:5": 4 / 5,
              "3:4": 3 / 4, "16:9": 16 / 9, "3:2": 3 / 2,
              "2:3": 2 / 3, "4:3": 4 / 3, "5:4": 5 / 4, "21:9": 21 / 9}
    errors = {name: abs(width / height / value - 1) for name, value in ratios.items()}
    closest = min(errors, key=errors.get)
    return closest if errors[closest] <= 0.03 + 1e-12 else "other"


def check_image(path, expected_ratio) -> dict:
    try:
        size = Path(path).stat().st_size
        dimensions = read_dimensions(path)
        if dimensions is None:
            return {"error": "unreadable, unsupported or truncated image header"}
        width, height = dimensions
        ratio = ratio_of(width, height)
        return {"width": width, "height": height, "ratio": ratio,
                "ratio_ok": ratio == expected_ratio, "bytes": size}
    except (OSError, ValueError) as exc:
        return {"error": str(exc)}


def verify_image(path) -> dict:
    try:
        data=path if isinstance(path,bytes) else media_cache.read(path,media_cache.MAX_IMAGE_BYTES)
        return dict(media_cache.remember('imagecheck',media_cache.digest_bytes(data),lambda:_verify_bytes(data)))
    except (OSError,ValueError) as exc:
        return {'ok':False,'reason':str(exc),'check':None}


def _verify_bytes(data) -> dict:
    """Check PNG chunk/inflate integrity or required JPEG boundary markers."""
    import zlib

    check = None
    try:
        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            check = "png-full"
            pos, chunks, compressed = 8, [], bytearray()
            header, plte_len = None, None
            while pos < len(data):
                if len(data) - pos < 12:
                    raise ValueError("truncated PNG chunk")
                length = int.from_bytes(data[pos:pos + 4], "big")
                end = pos + 12 + length
                if end > len(data):
                    raise ValueError("truncated PNG chunk")
                kind = data[pos + 4:pos + 8]
                payload = data[pos + 8:end - 4]
                crc = int.from_bytes(data[end - 4:end], "big")
                if zlib.crc32(kind + payload) != crc:
                    raise ValueError("PNG chunk CRC mismatch")
                if kind == b"IHDR":
                    if chunks or length != 13:
                        raise ValueError("invalid PNG IHDR")
                    header = struct.unpack(">IIBBBBB", payload)
                if kind == b"IDAT":
                    if header is not None and header[3] == 3 and plte_len is None:
                        raise ValueError("palette PNG requires PLTE before IDAT")
                    compressed.extend(payload)
                if kind == b"PLTE":
                    if plte_len is not None or b"IDAT" in chunks:
                        raise ValueError("PNG has a second or late PLTE")
                    plte_len = length
                chunks.append(kind)
                pos = end
                if kind == b"IEND":
                    if length or pos != len(data):
                        raise ValueError("invalid PNG IEND")
                    break
            if header is None or b"IDAT" not in chunks or chunks[-1] != b"IEND":
                raise ValueError("PNG requires IHDR, IDAT and IEND")
            width, height, depth, colour, compression, filtering, interlace = header
            if not width or not height or compression or filtering:
                raise ValueError("invalid PNG header")
            inflater = zlib.decompressobj()
            raw = inflater.decompress(bytes(compressed)) + inflater.flush()
            if not inflater.eof or inflater.unused_data or inflater.unconsumed_tail:
                raise ValueError("incomplete or trailing PNG deflate stream")
            allowed = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8),
                       4: (8, 16), 6: (8, 16)}
            if depth not in allowed.get(colour, ()) or interlace not in (0, 1):
                raise ValueError("invalid PNG depth, colour or interlace")
            if colour == 3 and (not plte_len or plte_len % 3 or plte_len > 768):
                raise ValueError("palette PNG requires a non-empty PLTE of RGB triples")
            bpp = depth * {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[colour]
            geometry = ((0, 0, 1, 1),) if not interlace else (
                (0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
                (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2))
            passes = []
            for x, y, dx, dy in geometry:
                pw = max(0, (width - x + dx - 1) // dx)
                ph = max(0, (height - y + dy - 1) // dy)
                if pw and ph:
                    passes.append((pw, ph, 1 + (pw * bpp + 7) // 8))
            if len(raw) != sum(ph * stride for pw, ph, stride in passes):
                raise ValueError("PNG decompressed length mismatch")
            offset = 0
            byte_bpp = max(1, bpp // 8)
            for pw, ph, stride in passes:
                previous = bytearray(stride - 1)
                for _ in range(ph):
                    filter_type = raw[offset]
                    if filter_type > 4:
                        raise ValueError("invalid PNG scanline filter")
                    row = bytearray(raw[offset + 1:offset + stride])
                    for i in range(len(row)):
                        left = row[i - byte_bpp] if i >= byte_bpp else 0
                        up = previous[i]
                        upper_left = previous[i - byte_bpp] if i >= byte_bpp else 0
                        predictor = 0
                        if filter_type == 1:
                            predictor = left
                        elif filter_type == 2:
                            predictor = up
                        elif filter_type == 3:
                            predictor = (left + up) // 2
                        elif filter_type == 4:
                            p = left + up - upper_left
                            pa, pb, pc = abs(p - left), abs(p - up), abs(p - upper_left)
                            predictor = left if pa <= pb and pa <= pc else up if pb <= pc else upper_left
                        row[i] = (row[i] + predictor) & 255
                    if colour == 3:
                        for pixel in range(pw):
                            bit = pixel * depth
                            index = (row[bit // 8] >> (8 - depth - bit % 8)) & ((1 << depth) - 1)
                            if index >= plte_len // 3:
                                raise ValueError("PNG palette index out of range")
                    previous = row
                    offset += stride
        elif data.startswith(b"\xff\xd8"):
            check = "jpeg-markers"
            sos, eoi = data.find(b"\xff\xda"), data.rfind(b"\xff\xd9")
            if sos < 0 or eoi < 0 or eoi < len(data) - 64:
                raise ValueError("JPEG requires SOS and trailing EOI")
            if eoi - sos < 64:
                raise ValueError("JPEG has no scan data between SOS and EOI")
        elif data[:4] == b'RIFF':
            check = 'webp-structure'
            if webp_dimensions(data) is None:
                raise ValueError('invalid WebP chunks or missing image payload')
        else:
            raise ValueError("unsupported image signature")
        return {"ok": True, "reason": None, "check": check}
    except (OSError, ValueError, zlib.error) as exc:
        return {"ok": False, "reason": str(exc), "check": check}
