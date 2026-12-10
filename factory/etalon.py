# -*- coding: utf-8 -*-
"""Копия образца статики по эталону Max (04.11.2026).

Claude смотрит образец в полном размере и замеряет его, сам пишет подробный промпт на
основу без текста, рисует `gen` по подписке, буквы ставит браузер по шаблону образца,
тексты на словах сайта и Notion, сверяет рядом с образцом и только потом шесть направлений.

Здесь — только механическое: замер (measure), guide.png, стартовый шаблон, промпты основ,
партии подписки (base-batch), рендер с проверками, сверка, одобрение, доска, статусы.
Модели зрения и дешёвые модели не участвуют.
"""
from __future__ import annotations

import hashlib
import html
import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'vendor'))


def _import_pil():
    """PIL: предпочтительно vendor/PIL; если в нём нет собранного _imaging (песочница),
    убрать vendor из sys.path и взять системный Pillow."""
    try:
        from PIL import Image, ImageColor, ImageDraw  # noqa: F401
        return Image, ImageColor, ImageDraw
    except ImportError:
        vendor = (ROOT / 'vendor').resolve()
        sys.path[:] = [p for p in sys.path
                       if Path(str(p)).resolve() != vendor]
        from PIL import Image, ImageColor, ImageDraw
        return Image, ImageColor, ImageDraw


Image, ImageColor, ImageDraw = _import_pil()

try:
    from textcheck import similarity, tokens
except ImportError:  # pragma: no cover - пакетный режим factory.tests
    from .textcheck import similarity, tokens

DEFAULT_STATE = ROOT / 'state'
STAGES = ('sample', 'template', 'base', 'render', 'compare', 'approved', 'all')
DIRECTIONS = ('SP', 'SC', 'LK', 'DB', 'FS', 'ID')
DRAWABLE = frozenset({'9:16', '4:5', '1:1', '2:3', '3:2'})  # executors/chatgpt_codex.RATIO_WORDS
ANGLES = {'SP': 'spam_calls', 'SC': 'scammers', 'LK': 'leaks', 'DB': 'data_brokers',
          'FS': 'fake_sites', 'ID': 'identity_theft'}
RATIOS = {'9:16': 9 / 16, '2:3': 2 / 3, '4:5': 4 / 5, '1:1': 1.0, '3:2': 3 / 2}
FRAME_PHRASES = {
    '9:16': 'Vertical 9:16 image, tall portrait frame.',
    '2:3': 'Vertical 2:3 image, portrait frame.',
    '3:4': 'Vertical 3:4 image, portrait frame.',
    '4:5': 'Vertical 4:5 image, portrait frame.',
    '1:1': 'Square 1:1 image.',
    '3:2': 'Horizontal 3:2 image.',
    '16:9': 'Horizontal 16:9 image.',
}
NO_TEXT_SUFFIX = (' No words, letters, numbers, logos, watermarks or signs anywhere in the '
                  'image. No text of any kind.')
CLEAN_WORDS = ('empty', 'clean', 'calm', 'plain', 'uniform', 'solid')
NEXT_RU = {
    'sample': ('Образец измерен. Дальше Claude смотрит образец и guide.png и правит '
               'template.html: под каждым блоком место под текст, текст образца не показывать.'),
    'template': 'Шаблон готов. Дальше: тексты в copy.json и промпты основ '
                '`etalon base <id> --name SP --file prompt.txt` (и другие направления).',
    'base': 'Промпты основ готовы. Дальше: `etalon base-batch <id> --batch-id BS-ГГГГММДД-NN '
            '--reviewer max --evidence "..."`, потом gen по подписке и `etalon base-link`.',
    'render': 'Направление собрано. Дальше: `etalon compare <id> --direction SP` — сверка рядом с образцом.',
    'compare': 'Сверка готова. Дальше: одобрить одно направление '
               '`etalon approve <id> --by claude --evidence "..."`, потом `etalon render <id> --direction all`.',
    'approved': 'Одобрено. Дальше: `etalon render <id> --direction all` — все шесть направлений.',
    'all': 'Все направления готовы. Дальше: `etalon board <id>` — лист рядом с образцом.',
}
GUIDE_COLOR = '#d9272e'
BATCH_RE = re.compile(r'BS-\d{8}-\d{2}')
SLOT_RE = re.compile(r'\{\{\s*([A-Za-z0-9_]+)\s*\}\}')
FILL_MODEL = 'anthropic/claude-sonnet-5.5'
SCENE_MODEL = 'deepseek/deepseek-v4-flash'
LABEL_SLOTS = frozenset({'tag', 'cta', 'card_btn', 'base', 'btn', 'label', 'who', 'brand', 'sender', '_ini', 'source', 'qwho', 'awho'})
_STOP = frozenset({'that', 'this', 'with', 'from', 'have', 'your', 'what', 'when', 'they', 'them', 'their', 'then', 'than', 'were',
                   'will', 'just', 'into', 'about', 'been', 'also', 'only', 'over', 'some', 'very', 'which', 'there', 'here',
                   'because', 'after', 'before', 'every', 'again', 'still', 'never', 'mine', 'myself'})

# ---------------------------------------------------------------- проверка панели
PANEL_MAX_ROTATION = 3.0
PANEL_MAX_EDGE = 5.0
PANEL_MAX_KEYSTONE = 1.08
FLAT_SURFACES = frozenset({'phone', 'screen', 'laptop', 'tablet'})


# ---------------------------------------------------------------- утилиты

def _now_iso():
    return datetime.now().astimezone().isoformat(timespec='seconds')


def _load_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return default


def _write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')


def _state(a):
    value = getattr(a, 'state', None) or ''
    return Path(value) if value else DEFAULT_STATE


def _folder(state, id_):
    return Path(state) / 'etalon' / str(id_)


def _sample_path(folder):
    for path in sorted(folder.glob('sample.*')):
        if path.suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp'):
            return path
    return None


def _hex(rgb):
    return '#%02x%02x%02x' % tuple(max(0, min(255, int(round(v)))) for v in rgb)


def _rgb(value):
    text = str(value or '').strip().lstrip('#')
    if len(text) == 3:
        text = ''.join(c * 2 for c in text)
    try:
        return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return (0, 0, 0)


def _dist(a, b):
    return math.dist(_rgb(a), _rgb(b))


def _relative_luminance(rgb):
    def f(v):
        v /= 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = _rgb(rgb) if not isinstance(rgb, tuple) else rgb
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _wcag(a, b):
    la, lb = _relative_luminance(a), _relative_luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def nearest_ratio(w, h):
    """Ближайшая из 9:16, 2:3, 3:4, 4:5, 1:1, 16:9 по отношению сторон."""
    value = float(w) / float(h)
    return min(RATIOS, key=lambda key: abs(value - RATIOS[key]))


def _reduced_ratio(w, h):
    g = math.gcd(w, h)
    return f'{w // g}:{h // g}'


def _quantized(im, limit=400000):
    """Цвета в боксе: квантованные по 16, с количеством и суммой каналов."""
    im = im.convert('RGB')
    w, h = im.size
    if w * h > limit:
        s = math.sqrt(limit / (w * h))
        im = im.resize((max(1, int(w * s)), max(1, int(h * s))), Image.BILINEAR)
    counts = {}
    for r, g, b in im.getdata():
        key = (r >> 4, g >> 4, b >> 4)
        c, sr, sg, sb = counts.get(key, (0, 0, 0, 0))
        counts[key] = (c + 1, sr + r, sg + g, sb + b)
    total = sum(row[0] for row in counts.values()) or 1
    out = []
    for key, (c, sr, sg, sb) in counts.items():
        out.append((round(sr / c), round(sg / c), round(sb / c), c, c / total))
    out.sort(key=lambda r: (-r[3], r[0], r[1], r[2]))
    return out


def letters_vs_bg(im):
    """(bg, fg): самый частый цвет бокса и самый далёкий от него заметный цвет."""
    rows = _quantized(im)
    if not rows:
        return (255, 255, 255), (0, 0, 0)
    bg = rows[0][:3]
    total = sum(r[3] for r in rows) or 1
    noticeable = [r for r in rows if r[4] >= max(0.003, 2 / total)]
    pool = noticeable or rows
    fg = max(pool, key=lambda r: math.dist(r[:3], bg))
    return bg, fg[:3]


def _palette_pil(img, k=5):
    rows = _quantized(img, limit=4096)
    accepted = []
    for r in rows:
        center = r[:3]
        target = next((a for a in accepted if math.dist(center, a['center']) < 48), None)
        if target is None:
            accepted.append({'center': center, 'count': r[3]})
        else:
            target['count'] += r[3]
    accepted.sort(key=lambda a: (-a['count'], a['center']))
    total = sum(a['count'] for a in accepted) or 1
    return [{'hex': _hex(a['center']), 'share': round(a['count'] / total, 3)} for a in accepted[:k]]


def _palette(path_or_img, k=5):
    """5 цветов через reference_measure.palette; без ffmpeg — локальный квантованный подсчёт."""
    path = path_or_img if isinstance(path_or_img, (str, Path)) else None
    try:
        if path is not None:
            from reference_measure import palette
            return palette(str(path), k)
    except Exception:  # noqa: BLE001 - ffmpeg недоступен: свой подсчёт
        pass
    img = Image.open(path_or_img).convert('RGB') if path is not None else path_or_img
    return _palette_pil(img, k)


def _dhash_pil(img):
    g = img.convert('L').resize((9, 8), Image.BILINEAR)
    px = g.load()
    bits = 0
    for y in range(8):
        for x in range(8):
            bits <<= 1
            if px[x, y] > px[x + 1, y]:
                bits |= 1
    return f'{bits:016x}'


def _hamming(a, b):
    return bin(int(a, 16) ^ int(b, 16)).count('1')


def _corner_avg(img, cx, cy, s=40):
    W, H = img.size
    x, y = min(cx, max(0, W - s)), min(cy, max(0, H - s))
    crop = img.crop((x, y, x + s, y + s)).convert('RGB')
    n = 0
    r = g = b = 0
    for pr, pg, pb in crop.getdata():
        r += pr
        g += pg
        b += pb
        n += 1
    return _hex((r // n, g // n, b // n))


def _ocr_lines(data):
    """Строки OCR с текстом и боксом в пикселях."""
    out = []
    for line in (data or {}).get('lines') or []:
        words = line.get('words') or []
        if words:
            xs = [wd['bbox'][0] for wd in words]
            ys = [wd['bbox'][1] for wd in words]
            x2s = [wd['bbox'][0] + wd['bbox'][2] for wd in words]
            y2s = [wd['bbox'][1] + wd['bbox'][3] for wd in words]
            box = [min(xs), min(ys), max(x2s) - min(xs), max(y2s) - min(ys)]
        elif line.get('bbox'):
            box = [float(v) for v in line['bbox']]
        else:
            continue
        out.append({'text': str(line.get('text') or ''), 'box': box})
    return out


def _align_of(lines, W):
    if len(lines) == 1:
        return 'left'
    lefts = [ln['box'][0] for ln in lines]
    tops = [ln['box'][1] for ln in lines]
    rights = [ln['box'][0] + ln['box'][2] for ln in lines]
    centers = [ln['box'][0] + ln['box'][2] / 2 for ln in lines]
    if max(tops) - min(tops) < max(2, 0.01 * W):
        return 'left'
    spread = {'left': max(lefts) - min(lefts), 'center': max(centers) - min(centers),
              'right': max(rights) - min(rights)}
    return min(spread, key=spread.get)


def _merge_rects(rects):
    """Объединение пересекающихся прямоугольников [x,y,w,h]."""
    merged = []
    for r in rects:
        if not r:
            continue
        for m in merged:
            if _rects_intersect(m, r):
                x0, y0 = min(m[0], r[0]), min(m[1], r[1])
                x1 = max(m[0] + m[2], r[0] + r[2])
                y1 = max(m[1] + m[3], r[1] + r[3])
                m[0], m[1], m[2], m[3] = x0, y0, x1 - x0, y1 - y0
                break
        else:
            merged.append(list(r))
    return merged


def _rects_intersect(a, b):
    return not (a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0]
                or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1])


def _flat_regions(img):
    """Сетка 12×20: плоские клетки одного цвета собраны в прямоугольники больше 4 % кадра."""
    W, H = img.size
    cols, rows = 12, 20
    cw, ch = W / cols, H / rows
    grid = [[None] * cols for _ in range(rows)]
    for cy in range(rows):
        for cx in range(cols):
            x0, y0 = int(cx * cw), int(cy * ch)
            x1, y1 = int((cx + 1) * cw), int((cy + 1) * ch)
            crop = img.crop((x0, y0, x1, y1))
            data = _quantized(crop, limit=256)
            if not data:
                continue
            total = sum(r[3] for r in data) or 1
            r0, g0, b0 = data[0][:3]
            spread = max(abs(r - r0) + abs(g - g0) + abs(b - b0) for r, g, b, c, _ in data)
            if spread <= 64 and data[0][3] / total >= 0.75:
                grid[cy][cx] = tuple(v >> 4 for v in data[0][:3])
    rects = []
    used = set()
    for cy in range(rows):
        for cx in range(cols):
            key = grid[cy][cx]
            if key is None or (cy, cx) in used:
                continue
            x2 = cx
            while x2 + 1 < cols and grid[cy][x2 + 1] == key:
                x2 += 1
            y2 = cy
            while (y2 + 1 < rows and
                   all(grid[y2 + 1][kk] == key for kk in range(cx, x2 + 1))):
                y2 += 1
            if (x2 - cx + 1) * (y2 - cy + 1) / (cols * rows) > 0.04:
                rects.append([int(cx * cw), int(cy * ch), int((x2 - cx + 1) * cw),
                              int((y2 - cy + 1) * ch),
                              _hex(tuple((v << 4) + 8 for v in key))])
            for yy in range(cy, y2 + 1):
                for xx in range(cx, x2 + 1):
                    used.add((yy, xx))
    return rects


# ---------------------------------------------------------------- замер

def measure(path, ocr=None):
    """Замер образца: размер, палитра, блоки OCR, плоские области, зоны под текст."""
    if ocr is None:
        from textcheck import ocr_structured
        ocr = ocr_structured
    path = Path(path)
    img = Image.open(path).convert('RGB')
    W, H = img.size
    sha256 = hashlib.sha256(path.read_bytes()).hexdigest()

    # маленькую картинку увеличиваем в 2 раза перед OCR, координаты возвращаем в исходных px
    ocr_path, scale = path, 1
    tmp = None
    if max(W, H) < 900:
        tmp = path.parent / (path.stem + '.etalon_x2.png')
        img.resize((W * 2, H * 2), Image.LANCZOS).save(tmp)
        ocr_path, scale = tmp, 2
    data = None
    try:
        if ocr is not None:
            try:
                data = ocr(str(ocr_path))
            except Exception:  # noqa: BLE001 - сбой OCR не роняет замер
                data = None
    finally:
        if tmp is not None and tmp.exists():
            tmp.unlink()

    lines = []
    if data:
        for ln in _ocr_lines(data):
            box = [v / scale for v in ln['box']]
            lines.append({'text': ln['text'], 'box': box})
    lines.sort(key=lambda ln: (ln['box'][1], ln['box'][0]))

    blocks = []
    block = []
    for ln in lines:
        if block and not _merge_line(block[-1], ln, W):
            blocks.append(_make_block(block, img, W, H))
            block = []
        block.append(ln)
    if block:
        blocks.append(_make_block(block, img, W, H))

    pal = _palette(path, 5)
    corners = [_corner_avg(img, 0, 0), _corner_avg(img, W - 40, 0),
               _corner_avg(img, 0, H - 40), _corner_avg(img, W - 40, H - 40)]
    bg_guess = _bg_guess(corners, pal)

    rects = []
    for b in blocks:
        x, y, bw, bh = b['box']
        rects.append([x - 0.02 * W, y - 0.02 * H, bw + 0.04 * W, bh + 0.04 * H])
    clean_zones_pct = []
    for x, y, bw, bh in _merge_rects(rects):
        clean_zones_pct.append([round(x / W * 100, 1), round(y / H * 100, 1),
                                round(bw / W * 100, 1), round(bh / H * 100, 1)])

    return {
        'size': [W, H],
        'ratio': _reduced_ratio(W, H),
        'sha256': sha256,
        'palette': pal,
        'corners': corners,
        'bg_guess': bg_guess,
        'blocks': blocks,
        'flat_regions': _flat_regions(img),
        'clean_zones_pct': clean_zones_pct,
    }


def _merge_line(prev, ln, W):
    gap = ln['box'][1] - (prev['box'][1] + prev['box'][3])
    lh = max(1.0, prev['box'][3])
    same_x = (abs(prev['box'][0] - ln['box'][0]) < 0.03 * W or
              abs((prev['box'][0] + prev['box'][2] / 2) - (ln['box'][0] + ln['box'][2] / 2)) < 0.03 * W)
    return gap < 0.9 * lh and same_x


def _make_block(lines, img, W, H):
    x = min(ln['box'][0] for ln in lines)
    y = min(ln['box'][1] for ln in lines)
    x2 = max(ln['box'][0] + ln['box'][2] for ln in lines)
    y2 = max(ln['box'][1] + ln['box'][3] for ln in lines)
    box = [int(round(x)), int(round(y)), int(round(x2 - x)), int(round(y2 - y))]
    lh = sum(ln['box'][3] for ln in lines) / len(lines)
    bg, fg = _box_colors(img, box)
    return {
        'text': '\n'.join(ln['text'] for ln in lines),
        'box': box,
        'box_pct': [round(box[0] / W * 100, 1), round(box[1] / H * 100, 1),
                    round(box[2] / W * 100, 1), round(box[3] / H * 100, 1)],
        'line_height': round(lh, 1),
        'lines': len(lines),
        'align': _align_of(lines, W),
        'color': _hex(fg),
        'bg': _hex(bg),
        'size_guess': int(round(lh * 0.92)),
    }


def _box_colors(img, box):
    x, y, w, h = box
    W, H = img.size
    x = max(0, min(int(x), W - 1))
    y = max(0, min(int(y), H - 1))
    w = max(1, min(int(w), W - x))
    h = max(1, min(int(h), H - y))
    return letters_vs_bg(img.crop((x, y, x + w, y + h)))


def _bg_guess(corners, pal):
    cols = [_rgb(c) for c in corners]
    mx = max((_dist(a, b) for a in cols for b in cols), default=0.0)
    if mx < 40:
        avg = tuple(round(sum(c[i] for c in cols) / len(cols)) for i in range(3))
        return _hex(avg)
    return (pal or [{'hex': '#ffffff'}])[0]['hex']


# ---------------------------------------------------------------- guide и шаблон

def _default_font(size=14):
    """Шрифт подписей с кириллицей: Arial Windows, запасной — встроенный."""
    from PIL import ImageFont
    for name in (r"C:\Windows\Fontsrial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def build_guide(sample_path, measure_data, dest=None):
    """Образец с рамками блоков, номерами, сеткой через 10 % и подписями процентов."""
    img = Image.open(sample_path).convert('RGB')
    W, H = img.size
    overlay = Image.new('RGBA', img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay, 'RGBA')
    for i in range(1, 10):
        x, y = W * i // 10, H * i // 10
        d.line([(x, 0), (x, H)], fill=(140, 140, 160, 110), width=1)
        d.line([(0, y), (W, y)], fill=(140, 140, 160, 110), width=1)
    font = _default_font(max(10, W // 120))
    for i in range(0, 11, 2):
        d.text((W * i // 10 + 2, 2), f'{i * 10}%', fill=(40, 40, 60, 200), font=font)
        d.text((2, H * i // 10 + 2), f'{i * 10}%', fill=(40, 40, 60, 200), font=font)
    for n, b in enumerate((measure_data or {}).get('blocks') or [], 1):
        x, y, w, h = b['box']
        d.rectangle([x, y, x + w, y + h], outline=GUIDE_COLOR + 'cc', width=max(2, W // 400))
        label = f'#{n}'
        lx, ly = max(0, x + 3), max(0, y + 3)
        d.rectangle([lx - 1, ly - 1, lx + len(label) * 9 + 8, ly + 16], fill=GUIDE_COLOR + 'dd')
        d.text((lx + 3, ly), label, fill=(255, 255, 255, 255), font=font)
    img = Image.alpha_composite(img.convert('RGBA'), overlay).convert('RGB')
    if dest is not None:
        dest = Path(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        img.save(dest)
    return img


def starter_template(measure_data, sample_path=None):
    """Стартовый шаблон: страница в размере образца, основа на весь кадр, слот на каждый блок.

    Текст образца — только в комментариях над блоками; в разметке его нет.
    """
    W, H = measure_data['size']
    bg = measure_data.get('bg_guess') or '#ffffff'
    fonts = ('<!--ETALON-FONTS-->\n'
             '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?'
             'family=Inter:wght@400;500;600;700;800&family=Figtree:wght@400;500;600;700;800'
             '&display=swap">')
    css = (f'html,body{{margin:0;padding:0;width:{W}px;height:{H}px;overflow:hidden;'
           f'background:{bg}}}\n'
           f'.base{{position:absolute;left:0;top:0;width:{W}px;height:{H}px;'
           f'object-fit:cover;display:block}}\n'
           '.t{position:absolute;margin:0;box-sizing:border-box;line-height:1.15;'
           'overflow:hidden;white-space:normal;font-family:Inter,Figtree,sans-serif}')
    body = ['<img class="base" src="{{base}}" alt="основа">']
    for n, b in enumerate((measure_data or {}).get('blocks') or [], 1):
        x, y, w, h = b['box']
        body.append(f'<!-- Блок {n} (образец): "{html.escape(b["text"])}" -->')
        body.append(f'<div class="t" data-slot="t{n}" data-w="{w}" '
                    f'style="left:{x}px;top:{y}px;width:{w}px;'
                    f'font-size:{b["size_guess"]}px;color:{b["color"]};'
                    f'text-align:{b["align"]}">{{{{t{n}}}}}</div>')
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">\n{fonts}\n'
            f'<style>{css}</style></head><body>\n' + '\n'.join(body) + '\n</body></html>\n')


# ---------------------------------------------------------------- команда new

def new(id_, state, image, source, note='', ocr=None):
    """Копирует образец, считает SHA, делает measure, пишет guide.png, стартовый шаблон."""
    img_path = Path(image)
    if not img_path.is_file():
        raise ValueError(f'нет файла: {img_path}')
    folder = _folder(state, id_)
    raw = img_path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    if folder.exists():
        old = _load_json(folder / 'measure.json', {}) or {}
        if old.get('sha256') and old['sha256'] != sha:
            raise ValueError(f'папка {folder} уже есть и SHA другой: образец не перезаписан')
        return _load_json(folder / 'etalon.json', {})
    folder.mkdir(parents=True, exist_ok=True)
    ext = img_path.suffix or '.png'
    sample = folder / ('sample' + ext)
    sample.write_bytes(raw)
    m = measure(sample, ocr=ocr)
    _write_json(folder / 'measure.json', m)
    build_guide(sample, m, folder / 'guide.png')
    (folder / 'template.html').write_text(starter_template(m, sample), encoding='utf-8')
    _write_json(folder / 'copy.json', {})
    _write_json(folder / 'bases.json', {})
    etalon = {
        'id': id_, 'source': source, 'sha256': sha, 'stage': 'sample',
        'history': [{'step': 'new', 'source': source, 'note': note, 'at': _now_iso()}],
        'approved': None, 'sample_size': m['size'],
    }
    _write_json(folder / 'etalon.json', etalon)
    return etalon


def cmd_new(a):
    try:
        new(a.id, _state(a), a.image, a.source, getattr(a, 'note', ''), ocr=getattr(a, 'ocr', None))
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 3
    folder = _folder(_state(a), a.id)
    print(f'Образец {a.id} измерен: {folder / "sample"}{Path(a.image).suffix}')
    print(f'Замер:        {folder / "measure.json"}')
    print(f'Гид для глаз: {folder / "guide.png"}')
    print(f'Шаблон:       {folder / "template.html"} (его правит Claude, текст образца не показывать)')
    print(f'Тексты:       {folder / "copy.json"}')
    print(f'Основы:       {folder / "bases.json"}')
    print('Дальше: ' + NEXT_RU['sample'])
    return 0


# ---------------------------------------------------------------- команды base

# Словарь признаков промпта основы: если в кадре устройство, экран должен быть
# пустым и стоять прямо, иначе интерфейс ляжет под наклоном.
_DEVICE_RE = re.compile(
    r'\b(?:phone|smartphone|iphone|tablet|ipad|laptop|monitor|computer screen)s?\b', re.IGNORECASE)
_SCREEN_HIDDEN_RE = re.compile(
    r'back of the (?:phone|laptop|tablet)|(?:phone|laptop|tablet) from behind|screen faces away|'
    r'screen is not visible|screen not visible|face down|laptop lid|closed laptop', re.IGNORECASE)
_EMPTY_SCREEN_RE = re.compile(r'magenta|#ff00ff|blank|solid', re.IGNORECASE)
_STRAIGHT_DEVICE_RE = re.compile(
    r'straight[- ]on|head-on|frontal|facing the camera|flat on', re.IGNORECASE)
_FORBIDDEN_SCREEN_RE = re.compile(
    r'showing a notification|with a notification|notification on|text message on|'
    r'interface on|app on the screen|on the screen it says|the screen shows|'
    r'the screen displays', re.IGNORECASE)


def device_prompt_findings(prompt):
    """Нарушения промпта основы с устройством: пустой экран, прямо к камере, без интерфейса.

    Нет устройства или экран не виден — пусто. Иначе каждая нарушенная строка по-русски.
    """
    low = str(prompt or '')
    if not _DEVICE_RE.search(low):
        return []
    if _SCREEN_HIDDEN_RE.search(low):
        return []
    findings = []
    if not _EMPTY_SCREEN_RE.search(low):
        findings.append('экран устройства должен быть пустым: панель чистого цвета')
    if not _STRAIGHT_DEVICE_RE.search(low):
        findings.append('устройство должно стоять прямо к камере, иначе интерфейс ляжет под наклоном')
    if _FORBIDDEN_SCREEN_RE.search(low):
        findings.append('интерфейс рисует браузер, модель его не рисует')
    return findings


def base(id_, names, file, state=None):
    """Запоминает промпты основ: дописывает форму кадра и запрет текста, предупреждает о зонах."""
    folder = _folder(state, id_)
    if not (folder / 'measure.json').is_file():
        raise ValueError(f'нет образца {id_}: сначала etalon new')
    prompt = Path(file).read_text(encoding='utf-8').strip()
    findings = device_prompt_findings(prompt)
    if findings:
        raise ValueError('; '.join(findings))
    m = _load_json(folder / 'measure.json', {}) or {}
    size = m.get('size') or [1080, 1920]
    ratio = nearest_ratio(size[0], size[1])
    frame = FRAME_PHRASES[ratio]
    matched = next((r for r, phrase in FRAME_PHRASES.items() if prompt.startswith(phrase)), None)
    # Форма основы может отличаться от формы образца: у Hims картинка лежит в горизонтальной карточке.
    used = matched or ratio
    if used not in DRAWABLE:
        raise ValueError(f'подписка не рисует {used}: начни промпт с формы из {sorted(DRAWABLE)}, лишнее обрежет шаблон')
    if matched is None:
        prompt = frame + ' ' + prompt
    if not prompt.rstrip().endswith('No text of any kind.'):
        prompt = prompt.rstrip() + NO_TEXT_SUFFIX
    low = prompt.casefold()
    if not any(word in low for word in CLEAN_WORDS):
        print('ВНИМАНИЕ: в промпте не названы места под текст (нет слов empty, clean, calm, '
              'plain, uniform, solid) — модель нарисует буквы на месте наших слов.', file=sys.stderr)
    bases = _load_json(folder / 'bases.json', {}) or {}
    stored = []
    for name in names:
        rec = bases.get(name) or {}
        if rec.get('prompt') not in (None, prompt):
            # Промпт сменился: старая картинка больше не эта основа.
            rec['file'] = None
            rec['batch'] = None
        rec['prompt'] = prompt
        rec['ratio'] = used
        rec.setdefault('batch', None)
        rec.setdefault('file', None)
        bases[name] = rec
        stored.append(name)
    _write_json(folder / 'bases.json', bases)
    etalon = _load_json(folder / 'etalon.json', {}) or {}
    if etalon.get('stage') in (None, 'sample', 'template'):
        etalon['stage'] = 'base'
        etalon.setdefault('history', []).append({'step': 'base', 'names': stored, 'at': _now_iso()})
        _write_json(folder / 'etalon.json', etalon)
    return {name: bases[name] for name in stored}


def _frame_id(id_, index, ratio):
    """Завод принимает id вида BS_1234_v1_9x16; номер берём от имени образца, чтобы не пересекаться."""
    import zlib
    number = 2000 + (zlib.crc32(str(id_).encode('utf-8')) % 7000) + index
    return f'BS_{number}_v1_' + ratio.replace(':', 'x')


def base_batch(id_, batch_id, reviewer, evidence, state=None):
    """Партия основ по подписке: все основы без картинки, формат завода pain_matrix."""
    import pain_matrix as M
    folder = _folder(state, id_)
    if not (folder / 'measure.json').is_file():
        raise ValueError(f'нет образца {id_}: сначала etalon new')
    if not BATCH_RE.fullmatch(str(batch_id)):
        raise ValueError('--batch-id вида BS-20261104-01')
    bases = _load_json(folder / 'bases.json', {}) or {}
    todo = [(name, rec) for name, rec in bases.items()
            if rec.get('prompt') and not rec.get('file')]
    if not todo:
        raise ValueError('нет основ без картинки: сначала etalon base')
    m = _load_json(folder / 'measure.json', {}) or {}
    size = m.get('size') or [1080, 1920]
    ratio = nearest_ratio(size[0], size[1])
    items = []
    for i, (name, rec) in enumerate(todo):
        prompt = rec['prompt']
        ratio = rec.get('ratio') or ratio
        refs = []
        ref_name = rec.get('ref')
        if ref_name:
            from refs import resolve as resolve_refs
            ref_rec = bases.get(ref_name) or {}
            if not ref_rec.get('file'):
                raise ValueError(f'сначала нарисуй основу {ref_name}: '
                                 f'герой должен быть один на всю серию')
            if not rec.get('ref_id'):
                raise ValueError(f'основа {name}: сначала etalon base-ref, образ героя не в реестре')
            refs = resolve_refs([rec['ref_id'] + ':' + (rec.get('ref_role') or 'style')])
            prompt = ('Use the attached image as the exact same character: '
                      'same face, hair, body and clothes style. ') + prompt
        # Номер от образца, имени и промпта: партии не пересекаются, новый промпт рисуется заново.
        iid = _frame_id(id_ + ':' + name + ':' + prompt, 0, ratio)
        copy = dict(hook='', sub='', cta='', labels=[], story=None, awareness='PA')
        approved = dict(strings=[], **copy)
        items.append(dict(
            index=i, id=iid, concept='BASES', angle='spam_calls', format='base',
            hook='no text', style='pain_matrix', persona=None, model='chatgpt_imagegen',
            ratio=ratio, prompt=prompt, params={}, est_credits=0, risk_flags=[], refs=refs,
            hook_id=None, copy=copy, scene_source='base:' + name,
            copy_approval=dict(reviewer=reviewer, evidence=evidence, copy=approved,
                               sha256=M.digest(approved)),
            request_review=dict(reviewed_by=reviewer, evidence=evidence,
                                request_sha256=M.digest(dict(model='chatgpt_imagegen',
                                                             payload=dict(prompt=prompt,
                                                                          aspect_ratio=ratio))),
                                visible_text=[], spoken_text=[])))
    batch = dict(batch_id=batch_id, created=_now_iso(), prefix='BS', est_credits=0,
                 items=items, mode='pain_matrix', note='etalon ' + id_)
    out_dir = folder / 'out'
    bdir = out_dir / batch_id
    if bdir.exists():
        raise ValueError(f'партия уже есть: {bdir}')
    bad = M.preflight(batch, bdir)
    if bad:
        raise ValueError('preflight: ' + '; '.join(bad))
    bdir.mkdir(parents=True, exist_ok=True)
    (bdir / 'batch.json').write_text(json.dumps(batch, ensure_ascii=False, indent=1),
                                     encoding='utf-8')
    for name, rec in todo:
        bases[name]['batch'] = batch_id
    _write_json(folder / 'bases.json', bases)
    return batch


def _resolve_batch_dir(folder, value):
    value = str(value)
    candidates = []
    if BATCH_RE.fullmatch(value):
        candidates.append(folder / 'out' / value)
        candidates.append(Path(value))
    else:
        candidates.append(Path(value))
        candidates.append(folder / 'out' / value)
        candidates.append(folder / value)
        candidates.append(folder / 'out' / Path(value).name)
    for c in candidates:
        if c.is_dir() and (c / 'batch.json').is_file():
            return c
    raise ValueError(f'нет партии: {value}')


def base_link(id_, batch_arg, state=None):
    """Связывает готовые img/<item>.png с основами по scene_source; пишет file в bases.json."""
    folder = _folder(state, id_)
    bdir = _resolve_batch_dir(folder, batch_arg)
    batch = _load_json(bdir / 'batch.json', {}) or {}
    bases = _load_json(folder / 'bases.json', {}) or {}
    linked = []
    missing = []
    for item in batch.get('items') or []:
        source = str(item.get('scene_source') or '')
        if not source.startswith('base:'):
            continue
        name = source[len('base:'):]
        png = bdir / 'img' / (str(item.get('id')) + '.png')
        if not png.is_file():
            missing.append(name)
            continue
        bases.setdefault(name, {})['file'] = str(png.relative_to(folder))
        bases[name]['batch'] = batch['batch_id']
        linked.append(name)
    if missing and not linked:
        raise ValueError('нет картинки основы ' + ', '.join(missing))
    if missing:
        print('Ещё нет картинок основ: ' + ', '.join(missing))
    if not linked:
        raise ValueError('в партии нет основ scene_source=base:...')
    _write_json(folder / 'bases.json', bases)
    return linked


def cmd_base(a):
    names = [a.name]
    names += list(getattr(a, 'name2', []) or [])
    try:
        stored = base(a.id, names, a.file, _state(a))
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 3
    for name in stored:
        print(f'Основа {name}: промпт сохранён')
    print(f'Дальше: etalon base-batch {a.id} --batch-id BS-ГГГГММДД-NN '
          f'--reviewer max --evidence "..."')
    return 0


def cmd_base_batch(a):
    try:
        batch = base_batch(a.id, a.batch_id, a.reviewer, a.evidence, _state(a))
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 3
    folder = _folder(_state(a), a.id)
    bdir = folder / 'out' / a.batch_id
    n = len(batch['items'])
    print(f'Партия {n} основ: {bdir / "batch.json"}')
    print(f'python factory.py gen --batch {bdir} --confirm-images {n}')
    print('Это подписка ChatGPT: 0 кредитов.')
    return 0


def cmd_base_link(a):
    try:
        linked = base_link(a.id, a.batch, _state(a))
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 3
    print('Связаны основы: ' + ', '.join(linked))
    print('Дальше: etalon render ' + a.id + ' --direction SP')
    return 0


def base_link_ref(id_, name, ref, state=None, *, role='style', reviewer=None, evidence=''):
    """Основа рисуется с образом другой основы, чтобы герой был один на всю серию.

    Образ регистрируется в общем реестре refs. Живой человек как образец: role=identity, только по решению
    человека (reviewer max или human и его слова). Кот, предмет, мультяшка: role=style, решение не нужно.
    """
    folder = _folder(state, id_)
    if not (folder / 'measure.json').is_file():
        raise ValueError(f'нет образца {id_}: сначала etalon new')
    bases = _load_json(folder / 'bases.json', {}) or {}
    if name not in bases:
        raise ValueError(f'нет основы {name}: сначала etalon base')
    if ref not in bases:
        raise ValueError(f'нет основы {ref}: сначала etalon base')
    if name == ref:
        raise ValueError('основа не может ссылаться на себя')
    if role not in ('style', 'layout', 'identity'):
        raise ValueError('роль образа: style, layout или identity')
    if role == 'identity' and (reviewer not in ('max', 'human') or not str(evidence).strip()):
        raise ValueError('человек как образец: нужно решение человека, --reviewer max и его слова в --evidence')
    file = bases[ref].get('file')
    if not file:
        raise ValueError(f'сначала нарисуй основу {ref}: герой должен быть один на всю серию')
    path = Path(file)
    if not path.is_absolute():
        path = folder / path
    from refs import add as add_ref
    item = add_ref(path, [role], f'own:etalon:{id_}:{ref}', note=str(evidence or f'основа {ref} образца {id_}'))
    bases[name]['ref'] = ref
    bases[name]['ref_id'] = item['id']
    bases[name]['ref_role'] = role
    _write_json(folder / 'bases.json', bases)
    return bases[name]


def cmd_base_ref(a):
    try:
        rec = base_link_ref(a.id, a.name, a.ref, _state(a), role=a.role, reviewer=a.reviewer, evidence=a.evidence)
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 3
    print(f'Основа {a.name}: ref → {rec.get("ref")}')
    return 0


# ---------------------------------------------------------------- подстановка и замер в браузере

def _escaped(value):
    # Текст слота: HTML экранируется, перенос строки становится <br>, *слово* выделяется цветом шаблона.
    text = html.escape(str(value), quote=True).replace(chr(10), '<br>')
    return re.sub(r'[*]([^*<>]+)[*]', lambda m: '<em>' + m.group(1) + '</em>', text)


def substitute(template, texts, base_uri=None, warnings=None):
    """Подставляет {{slot}} из texts (HTML-экранирование, \n → <br>) и {{base}} (file URI).

    Незаполненный слот — ValueError с именем слота; лишние слоты в copy — предупреждения.
    """
    texts = dict(texts or {})
    out = template
    for slot, value in texts.items():
        if slot == 'base':
            continue
        out = out.replace('{{' + slot + '}}', _escaped(value))
    if base_uri:
        out = out.replace('{{base}}', html.escape(str(base_uri), quote=True))
    missing = sorted({m.group(1) for m in SLOT_RE.finditer(out)} - {'base'})
    if missing:
        raise ValueError('не заполнены слоты: ' + ', '.join(missing))
    known = set(SLOT_RE.findall(template)) - {'base'}
    if warnings is not None:
        for slot in texts:
            if slot == 'base':
                continue
            if slot not in known:
                warnings.append(f'слот {slot} задан в copy, но в шаблоне его нет')
    return out


MEASURE_JS = r'''<script>
(function(){
  "use strict";
  var SLOTS = Array.prototype.slice.call(document.querySelectorAll("[data-slot]"));
  function run(){
    var report = [];
    SLOTS.forEach(function(el){
      var cs = window.getComputedStyle(el);
      var wT = parseFloat(el.getAttribute("data-w") || "");
      var hT = parseFloat(el.getAttribute("data-h") || "");
      var orig = parseFloat(cs.fontSize) || 12;
      var fs = orig, min = orig * 0.6;
      el.style.fontSize = fs + "px";
      while (fs > min && ((wT && el.scrollWidth > wT) || (hT && el.scrollHeight > hT))) {
        fs -= 0.5; el.style.fontSize = fs + "px";
      }
      var r = el.getBoundingClientRect();
      report.push({
        slot: el.getAttribute("data-slot"),
        small: el.hasAttribute("data-small"),
        x: Math.round(r.left), y: Math.round(r.top),
        w: Math.round(r.width), h: Math.round(r.height),
        orig: Math.round(orig * 100) / 100,
        font_size: Math.round(fs * 100) / 100,
        shrink: Math.round(fs / orig * 100) / 100,
        overflow: !!((wT && el.scrollWidth > wT) || (hT && el.scrollHeight > hT))
      });
    });
    document.title = JSON.stringify({slots: report});
  }
  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(run);
  } else {
    run();
  }
})();
</script>'''


def inject_measure_script(html_text):
    if '</body>' in html_text:
        return html_text.replace('</body>', MEASURE_JS + '\n</body>', 1)
    return html_text + MEASURE_JS


def _parse_measure(dom):
    if not dom:
        return {}
    m = re.search(r'<title[^>]*>(.*?)</title>', dom, re.S)
    if not m:
        return {}
    text = html.unescape(m.group(1)).strip()
    try:
        data = json.loads(text)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _panel_meta(html_text):
    m = re.search(r'<meta\s+name="panel"\s+content=\'([^\']*)\'|'
                  r'<meta\s+name="panel"\s+content="([^"]*)"', html_text)
    if not m:
        return None
    raw = m.group(1) or m.group(2)
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    data = dict(data) if isinstance(data, dict) else None
    if data is not None and 'surface' not in data:
        data['surface'] = 'phone'
    return data


def _chrome_runner(out, name, html_text, w, h, dump_dom=False):
    """Headless Chrome как adapt_static._chrome_shot; возвращает (png, dom)."""
    import subprocess
    from format_samples import kit
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    page = out / f'{name}.html'
    page.write_text(html_text, encoding='utf-8')
    png = out / f'{name}.png'
    base_args = [kit.CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars',
                 '--force-device-scale-factor=1', f'--window-size={w},{h}',
                 '--virtual-time-budget=7000', '--allow-file-access-from-files']
    subprocess.run(base_args + [f'--screenshot={png}', page.as_uri()],
                   capture_output=True, timeout=120)
    dom = None
    if dump_dom:
        r = subprocess.run(base_args + ['--dump-dom', page.as_uri()],
                           capture_output=True, timeout=120)
        dom = r.stdout.decode('utf-8', 'replace')
    return png, dom


def apply_panels(png, folder, meta, out_dir, name, texts):
    """Вставляет страницу панели на плоскую цветную панель кадра через kit.panel.

    Возвращает (dest, metrics): путь к файлу и kit.quad_metrics панели.
    """
    from format_samples import kit
    folder = Path(folder)
    candidates = []
    if meta.get('html'):
        candidates.append(folder / meta['html'])
        candidates.append(folder / Path(meta['html']).name)
    candidates.append(folder / 'panel.html')
    panel_path = next((c for c in candidates if c.is_file()), None)
    if panel_path is None:
        raise ValueError('нет страницы панели: ' + str(meta.get('html') or 'panel.html'))
    body = substitute(panel_path.read_text(encoding='utf-8'), texts)
    color = ImageColor.getrgb(meta.get('color') or '#ff00ff')
    img = Image.open(png).convert('RGB')
    metrics = kit.quad_metrics(kit.panel_quad(img, color))
    imported = kit.panel(img, color, name, body)
    dest = Path(out_dir) / f'{name}.png'
    imported.save(dest)
    return dest, metrics


def _resolve_base(bases, texts, folder, direction):
    name = str(texts.get('base') or '').strip()
    ready = [n for n, rec in bases.items() if rec.get('file')]
    if not name:
        if len(ready) == 1:
            name = ready[0]
        else:
            raise ValueError(f'для направления {direction} укажи основу: '
                             f"copy['{direction}']['base'] или одна основа в bases.json")
    rec = bases.get(name) or {}
    file = rec.get('file')
    if not file:
        raise ValueError(f'у основы {name} нет картинки: etalon base-link')
    path = Path(file)
    if not path.is_absolute():
        path = folder / path
    if not path.is_file():
        raise ValueError(f'нет файла основы {name}: {path}')
    return path.resolve().as_uri(), name


def _base_file(bases, texts, folder, direction):
    """Файл основы направления как Path; та же логика выбора, что у _resolve_base."""
    name = str(texts.get('base') or '').strip()
    ready = [n for n, rec in bases.items() if rec.get('file')]
    if not name:
        if len(ready) == 1:
            name = ready[0]
        else:
            raise ValueError(f'для направления {direction} укажи основу: '
                             f"copy['{direction}']['base'] или одна основа в bases.json")
    rec = bases.get(name) or {}
    file = rec.get('file')
    if not file:
        raise ValueError(f'у основы {name} нет картинки: etalon base-link')
    path = Path(file)
    if not path.is_absolute():
        path = Path(folder) / path
    if not path.is_file():
        raise ValueError(f'нет файла основы {name}: {path}')
    return path.resolve()


# ---------------------------------------------------------------- рендер и проверки

def _overlap_ratio(a, b):
    ax, ay, aw, ah = a.get('x', 0), a.get('y', 0), a.get('w', 0), a.get('h', 0)
    bx, by, bw, bh = b.get('x', 0), b.get('y', 0), b.get('w', 0), b.get('h', 0)
    ox = max(0, min(ax + aw, bx + bw) - max(ax, bx))
    oy = max(0, min(ay + ah, by + bh) - max(ay, by))
    area_a, area_b = aw * ah, bw * bh
    if not area_a and not area_b:
        return 1.0
    return ox * oy / min(area_a or 1, area_b or 1)


def check_size_same(png, sample_size):
    try:
        size = list(Image.open(png).size)
    except (OSError, ValueError):
        return {'name': 'size_same', 'ok': False, 'detail': 'png не открылся'}
    ok = size == list(sample_size)
    return {'name': 'size_same', 'ok': ok,
            'detail': f'{size[0]}×{size[1]}' if ok else
            f'наша {size[0]}×{size[1]}, образец {sample_size[0]}×{sample_size[1]}'}


def check_no_overflow(measure):
    slots = (measure or {}).get('slots') or []
    bad = [s for s in slots
           if s.get('overflow') or (s.get('shrink') is not None and s['shrink'] < 0.6)]
    return {'name': 'no_overflow', 'ok': not bad,
            'detail': 'чисто' if not bad else
            'переполнены/уменьшены: ' + ', '.join(str(s.get('slot')) for s in bad)}


def check_panel_straight(metrics, surface):
    """Экран устройства лежит прямо: поворот, наклон края и сужение в допуске."""
    if metrics is None:
        return {'name': 'panel_straight', 'ok': None, 'detail': 'панели нет'}
    rotation = abs(float(metrics.get('rotation') or 0.0))
    worst_edge = abs(float(metrics.get('worst_edge') or 0.0))
    keystone = float(metrics.get('keystone') or 1.0)
    if str(surface) not in FLAT_SURFACES:
        return {'name': 'panel_straight', 'ok': None,
                'detail': f'бумага и вывески могут лежать под углом: '
                          f'поворот {rotation:.1f}°, сужение {keystone:.2f}'}
    if rotation > PANEL_MAX_ROTATION or worst_edge > PANEL_MAX_EDGE or keystone > PANEL_MAX_KEYSTONE:
        return {'name': 'panel_straight', 'ok': False,
                'detail': f'экран под наклоном: поворот {rotation:.1f}°, '
                          f'сужение {keystone:.2f} — нужна основа с прямым телефоном'}
    return {'name': 'panel_straight', 'ok': True, 'detail': 'панель прямая'}


def check_text_overlap(measure):
    slots = (measure or {}).get('slots') or []
    bad = []
    for i, a in enumerate(slots):
        for b in slots[i + 1:]:
            if _overlap_ratio(a, b) > 0.03:
                bad.append(f'{a.get("slot")}/{b.get("slot")}')
    return {'name': 'text_overlap', 'ok': not bad,
            'detail': 'чисто' if not bad else 'пересекаются: ' + ', '.join(bad)}


def check_readable_on_phone(measure, frame_w):
    slots = (measure or {}).get('slots') or []
    bad = []
    for s in slots:
        if s.get('small'):
            continue
        fs = s.get('font_size') or 0
        px = fs * 360.0 / (frame_w or 1)
        if px < 11:
            bad.append(f'{s.get("slot")} {px:.1f}px')
    return {'name': 'readable_on_phone', 'ok': not bad,
            'detail': 'чисто' if not bad else 'мельче 11px (360/ширина): ' + ', '.join(bad)}


def check_contrast(png, measure):
    try:
        img = Image.open(png).convert('RGB')
    except (OSError, ValueError):
        return {'name': 'contrast', 'ok': False, 'detail': 'png не открылся'}
    slots = (measure or {}).get('slots') or []
    bad = []
    for s in slots:
        x, y, w, h = s.get('x', 0), s.get('y', 0), s.get('w', 0), s.get('h', 0)
        if w <= 0 or h <= 0:
            continue
        crop = img.crop((x, y, x + w, y + h))
        bg, fg = letters_vs_bg(crop)
        ratio = _wcag(fg, bg)
        if ratio < 3:
            bad.append(f'{s.get("slot")} {ratio:.2f}')
    return {'name': 'contrast', 'ok': not bad,
            'detail': 'чисто' if not bad else 'ниже 3:1: ' + ', '.join(bad)}


def _call_copy_policy(rec, fn=None):
    if fn is not None:
        return list(fn(rec))
    from outputs import copy_policy
    return list(copy_policy(rec))


def check_copy_policy(texts, direction, fn=None, sourced=False):
    """Текст через общую проверку. sourced: у цифр этого направления есть источник в одобренной карточке смысла (решение Max D3)."""
    angle = ANGLES.get(direction, str(direction))
    known = ('hook', 'sub', 'cta', 'base', 'brand')
    # Любой свой слот шаблона тоже рекламный текст: линтер обязан его видеть.
    rest = [str(v) for k, v in texts.items() if k not in known and not k.startswith('_') and str(v).strip()]
    body = '\n'.join([str(texts.get('sub', ''))] + rest).strip()
    rec = dict(copy=dict(hook=texts.get('hook', ''), sub=body,
                         cta=texts.get('cta', ''), labels=[]),
               hook=texts.get('hook', ''), angle=angle, persona=None)
    try:
        rules = _call_copy_policy(rec, fn)
    except ImportError:
        return {'name': 'copy_policy', 'ok': None, 'detail': 'не проверено (outputs недоступен)'}
    if sourced:
        rules = [r for r in rules if r != 'lint:number_source' and not str(r).startswith('number:')]
    return {'name': 'copy_policy', 'ok': not rules,
            'detail': 'чисто' if not rules else '; '.join(rules)}


def _flatten_ocr_words(data):
    out = []
    for line in (data or {}).get('lines') or []:
        out.extend(tokens(line.get('text') or ''))
    return out


def check_ocr_reads(png, texts, ocr=None):
    if ocr is None:
        return {'name': 'ocr_reads', 'ok': None, 'detail': 'не проверено (OCR недоступен)'}
    try:
        data = ocr(str(png))
    except Exception:  # noqa: BLE001 - сбой OCR = не проверено
        data = None
    if data is None:
        return {'name': 'ocr_reads', 'ok': None, 'detail': 'не проверено'}
    ocr_words = _flatten_ocr_words(data)

    def unread(words):
        out = []
        for slot, text in texts.items():
            if slot == 'base' or slot.startswith('_') or not str(text).strip():
                continue
            wanted = tokens(text)
            if not wanted:
                continue
            found = [w for w in wanted if any(similarity(w, ow) >= 0.75 for ow in words)]
            if len(found) / len(wanted) < 0.8:
                out.append(f'{slot}: ' + ', '.join(sorted(set(wanted) - set(found))))
        return out

    missing_all = unread(ocr_words)
    # Windows не читает очень крупное и очень мелкое слово на одном масштабе.
    for scale in (0.5, 0.7, 1.5, 2.0):
        if not missing_all:
            break
        ocr_words = ocr_words + _ocr_words_scaled(png, scale, ocr)
        missing_all = unread(ocr_words)
    ok = not missing_all
    return {'name': 'ocr_reads', 'ok': ok,
            'detail': 'чисто' if ok else 'не прочитались: ' + '; '.join(missing_all)}


def _ocr_words_scaled(png, scale, ocr):
    """Слова той же картинки на другом масштабе; при любом сбое пусто."""
    try:
        img = Image.open(png).convert('RGB')
        size = (max(1, round(img.size[0] * scale)), max(1, round(img.size[1] * scale)))
        tmp = Path(png).with_name(Path(png).stem + f'_ocr{int(scale * 100)}.png')
        img.resize(size, Image.LANCZOS).save(tmp)
        try:
            return _flatten_ocr_words(ocr(str(tmp)))
        finally:
            tmp.unlink(missing_ok=True)
    except Exception:  # noqa: BLE001 - запасное чтение, сбой не решает исход
        return []


def _has_trigram(ocr_words, tri):
    n = len(tri)
    return any(ocr_words[j:j + n] == tri for j in range(len(ocr_words) - n + 1))


def check_no_sample_text(png, blocks, ocr=None):
    if ocr is None:
        return {'name': 'no_sample_text', 'ok': None, 'detail': 'не проверено (OCR недоступен)'}
    try:
        data = ocr(str(png))
    except Exception:  # noqa: BLE001
        data = None
    if data is None:
        return {'name': 'no_sample_text', 'ok': None, 'detail': 'не проверено'}
    ocr_words = _flatten_ocr_words(data)
    for block in blocks or []:
        words = tokens(block.get('text') or '')
        for i in range(len(words) - 2):
            tri = words[i:i + 3]
            if _has_trigram(ocr_words, tri):
                return {'name': 'no_sample_text', 'ok': False,
                        'detail': 'слова образца: ' + ' '.join(tri)}
    return {'name': 'no_sample_text', 'ok': True, 'detail': 'чисто'}


def check_base_clean(path, ocr):
    """Основа без букв: не больше одной строки с 3+ подряд буквами по OCR."""
    if ocr is None:
        return {'name': 'base_clean', 'ok': None, 'detail': 'не проверено (OCR недоступен)'}
    try:
        data = ocr(str(path))
    except Exception:  # noqa: BLE001
        data = None
    if data is None:
        return {'name': 'base_clean', 'ok': None, 'detail': 'не проверено'}
    lines = [ln['text'] for ln in _ocr_lines(data)]
    bad = [t for t in lines if re.search(r'[^\W\d_]{3,}', t or '')]
    if len(bad) > 1:
        return {'name': 'base_clean', 'ok': False,
                'detail': 'на основе буквы: «' + '», «'.join(bad) + '»'}
    return {'name': 'base_clean', 'ok': True, 'detail': 'чисто'}


def _guardrails():
    return _load_json(ROOT / 'presets' / 'guardrails.json', {}) or {}


def check_no_foreign_brand(texts, guardrails=None):
    guardrails = guardrails or _guardrails()
    brands = guardrails.get('brands')
    if brands is None:
        brands = guardrails.get('forbidden_brands')
    if not brands:
        return {'name': 'no_foreign_brand', 'ok': True,
                'detail': 'поля brands нет — пропущено'}
    blob = ' '.join(str(v) for k, v in texts.items() if k != 'base').casefold()
    found = [b for b in brands
             if str(b).strip() and str(b).strip() != 'PersProtect'
             and re.search(r'(?<!\w)' + re.escape(str(b).casefold()) + r'(?!\w)', blob)]
    return {'name': 'no_foreign_brand', 'ok': not found,
            'detail': 'чисто' if not found else 'бренды: ' + ', '.join(found)}


def _sourced_directions(etalon):
    """Направления, у цифр которых есть источник в одобренной карточке смысла, связанной с образцом."""
    card_id = str((etalon or {}).get('meaning') or '').strip()
    if not card_id:
        return set()
    import meaning as M
    card = next((c for c in M.load().get('cards') or [] if c.get('id') == card_id), None)
    if card is None or not M.is_approved(card):
        return set()
    return {d for d in DIRECTIONS if M.direction_sourced(card, d)}


def run_checks(*, direction, png, measure, texts, sample_size, blocks, ocr=None,
               copy_policy_fn=None, guardrails=None, handwriting=False,
               panel_check=None, base_check=None, sourced=False):
    """Все проверки рендера; итог ok = все ok не False."""
    checks = [
        check_size_same(png, sample_size),
        check_no_overflow(measure),
        check_text_overlap(measure),
        check_readable_on_phone(measure, sample_size[0]),
        check_contrast(png, measure),
        check_copy_policy(texts, direction, copy_policy_fn, sourced),
        # Рукописный шрифт OCR не читает: шаблон говорит об этом сам, смотрит человек.
        check_ocr_reads(png, texts, None if handwriting else ocr),
        check_no_sample_text(png, blocks, ocr),
        check_no_foreign_brand(texts, guardrails),
    ]
    if panel_check is not None:
        checks.append(panel_check)
    if base_check is not None:
        checks.append(base_check)
    ok = all(c['ok'] is not False for c in checks)
    return checks, ok


def render(id_, direction, runner=None, ocr=None, state=None, dump_dom=False,
           copy_policy_fn=None):
    """Рендер направления (или all после одобрения): подстановка, замер, проверки."""
    folder = _folder(state, id_)
    if not folder.is_dir():
        raise ValueError(f'нет образца {id_}: сначала etalon new')
    etalon = _load_json(folder / 'etalon.json', {}) or {}
    if direction == 'all':
        if not etalon.get('approved'):
            raise ValueError('сначала сверка рядом и одобрение одного направления: '
                             'etalon compare ' + id_ + ' --direction SP, потом approve')
        dirs = [d for d in DIRECTIONS if d not in ((_load_json(folder / 'copy.json', {}) or {}).get('_skip') or {})]
    else:
        if direction not in DIRECTIONS:
            raise ValueError('направление: ' + ', '.join(DIRECTIONS) + ' или all')
        skip = (_load_json(folder / 'copy.json', {}) or {}).get('_skip') or {}
        if direction in skip:
            raise ValueError(f'направление {direction} пропущено: {skip[direction]}')
        dirs = [direction]
    ocr = ocr or _default_ocr()
    measure_data = _load_json(folder / 'measure.json', {}) or {}
    sample_size = measure_data.get('size') or [1080, 1920]
    template_text = (folder / 'template.html').read_text(encoding='utf-8')
    copy_data = _load_json(folder / 'copy.json', {}) or {}
    bases_data = _load_json(folder / 'bases.json', {}) or {}
    runner = runner or _chrome_runner
    out_dir = folder / 'out'
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    sourced_dirs = _sourced_directions(etalon)
    for d in dirs:
        texts = copy_data.get(d)
        if not isinstance(texts, dict):
            raise ValueError(f'нет текстов направления {d} в copy.json')
        base_uri, _base_name = _resolve_base(bases_data, texts, folder, d) if '{{base}}' in template_text else (None, None)
        base_file = _base_file(bases_data, texts, folder, d) if '{{base}}' in template_text else None
        warnings = []
        html_text = substitute(template_text, texts, base_uri, warnings)
        panel_page = folder / 'panel.html'
        if panel_page.is_file():
            used = set(SLOT_RE.findall(panel_page.read_text(encoding='utf-8')))
            warnings = [w for w in warnings if not any(f'слот {s} ' in w for s in used)]
        html_text = inject_measure_script(html_text)
        png, dom = runner(out_dir, d, html_text, sample_size[0], sample_size[1], dump_dom=False)
        if dom is None:
            _, dom = runner(out_dir, d, html_text, sample_size[0], sample_size[1], dump_dom=True)
        png = Path(png) if png else out_dir / f'{d}.png'
        panel_meta = _panel_meta(html_text)
        panel_check = None
        if panel_meta and png.exists():
            _, metrics = apply_panels(png, folder, panel_meta, out_dir, d, texts)
            panel_check = check_panel_straight(metrics, panel_meta.get('surface') or 'phone')
        base_check = check_base_clean(base_file, ocr) if base_file is not None else None
        measure_data2 = _parse_measure(dom)
        checks, ok = run_checks(handwriting='name="etalon-ocr" content="skip"' in template_text, direction=d, png=png, measure=measure_data2, texts=texts,
                                sample_size=sample_size,
                                blocks=measure_data.get('blocks') or [],
                                ocr=ocr, copy_policy_fn=copy_policy_fn,
                                guardrails=_guardrails(),
                                panel_check=panel_check, base_check=base_check, sourced=d in sourced_dirs)
        result = dict(direction=d, stage='render', ok=ok, checks=checks, warnings=warnings,
                      sample_size=sample_size, png=str(png), measure=measure_data2,
                      panel=panel_meta, rendered=_now_iso())
        _write_json(out_dir / f'{d}.json', result)
        results.append(result)
    if etalon.get('stage') in (None, 'sample', 'template', 'base'):
        etalon = _load_json(folder / 'etalon.json', {}) or {}
        etalon['stage'] = 'render'
        etalon.setdefault('history', []).append({'step': 'render', 'directions': dirs,
                                                 'at': _now_iso()})
        _write_json(folder / 'etalon.json', etalon)
    return results


def _print_result(res):
    print(f"{res['direction']} · {'ок' if res['ok'] else 'НАДО ПРАВИТЬ'}")
    for c in res['checks']:
        mark = 'ок' if c['ok'] is True else ('—' if c['ok'] is None else 'НЕТ')
        print(f"  {c['name']:<18} {mark}  {c['detail']}")
    for w in res.get('warnings') or []:
        print(f'  предупреждение: {w}')
    print(f"  файл: {res['png']}")


def skip_not_taken(a, card, state):
    """При --direction all рисуем только направления из карточки смысла, остальным пишем её причину отказа."""
    folder = _folder(state, a.id)
    path = folder / 'copy.json'
    copy_data = _load_json(path, {}) or {}
    taken = {str(d.get('d')) for d in card.get('directions') or []}
    why = {str(n.get('d')): str(n.get('why') or 'нет своей причины') for n in card.get('not_taken') or []}
    skip = dict(copy_data.get('_skip') or {})
    for d in DIRECTIONS:
        if d not in taken:
            skip[d] = why.get(d, 'нет своей причины')
    copy_data['_skip'] = skip
    path.write_text(json.dumps(copy_data, ensure_ascii=False, indent=1), encoding='utf-8')


def meaning_check_link(a, id_, state=None):
    """Одно направление тоже собирается только по карточке смысла со ссылками на досье (Max 06.11.2026): карточка без
    находок block, одобрение человека нужно только для --direction all. Обход: --no-meaning "причина" в журнал образца."""
    import meaning as M
    folder = _folder(state, id_)
    path = folder / 'etalon.json'
    etalon = _load_json(path, {}) or {}
    reason = str(getattr(a, 'no_meaning', '') or '').strip()
    card_id = str(getattr(a, 'meaning', '') or '').strip() or ('' if reason else str(etalon.get('meaning') or '').strip())
    direction = str(getattr(a, 'direction', '') or '')
    copy_rows = (_load_json(folder / 'copy.json', {}) or {}).get(direction) or {}
    texts = [str(v) for k, v in copy_rows.items() if k != 'base' and isinstance(v, str) and v.strip()] if isinstance(copy_rows, dict) else []
    if reason:
        etalon['no_meaning'] = reason
        etalon.pop('meaning', None)
        _promise_check(texts, None, None)
        path.write_text(json.dumps(etalon, ensure_ascii=False, indent=1), encoding='utf-8')
        return None
    if not card_id:
        raise ValueError('Нет разбора смысла со ссылками на досье. Сначала factory.py meaning new ' + id_ + ' ..., ссылки — factory.py dossier refs, '
                         'проверка — factory.py meaning check <карточка>. Потом --meaning <карточка>. Обход только с причиной: --no-meaning "почему".')
    card = next((c for c in M.load().get('cards') or [] if c.get('id') == card_id), None)
    if card is None:
        raise ValueError(f'Нет карточки смысла {card_id}.')
    blocks = [f for f in M.check_card(card) + M.lint_card(card) if f.get('level') == 'block']
    if blocks:
        raise ValueError(f'Карточка смысла {card_id} не проходит проверку: ' + '; '.join(f"{f.get('rule')} ({f.get('where')})" for f in blocks[:8])
                         + f'. factory.py meaning check {card_id}.')
    entry = next((e for e in card.get('directions') or [] if isinstance(e, dict) and str(e.get('d')) == direction), None)
    if direction in DIRECTIONS and entry is None:
        raise ValueError(f'Карточка {card_id} не берёт направление {direction}: сначала причина и строки в карточке.')
    geo = (entry or {}).get('geo') if (entry or {}).get('geo') not in (None, '', []) else card.get('geo')
    _promise_check(texts, geo, card_id)
    bases = _load_json(folder / 'bases.json', {}) or {}
    base_name = copy_rows.get('base') if isinstance(copy_rows, dict) else None
    rec = bases.get(base_name or direction) if isinstance(bases, dict) else None
    warning = base_mood_warning((rec or {}).get('prompt') if isinstance(rec, dict) else '', texts)
    if warning:
        print(warning)
    if isinstance(copy_rows, dict) and isinstance(entry, dict):
        for f in copy_findings(copy_rows, entry):
            print(f"Внимание ({f['rule']}): {f['text']}")
    etalon['meaning'] = card_id
    etalon.pop('no_meaning', None)
    path.write_text(json.dumps(etalon, ensure_ascii=False, indent=1), encoding='utf-8')
    return card


def base_mood_warning(base_prompt, texts):
    """'' or one Russian line: the base picture smiles or is calm while the ad text is about trouble (Max on s4, §27.1)."""
    from meaning import MOOD_RE, PAIN_RE, NO_MOOD_RE
    prompt = str(base_prompt or '')
    joined = ' '.join(str(t) for t in texts or [])
    if not prompt or not joined:
        return ''
    # Find first mood word whose preceding ~14 chars do NOT match NO_MOOD_RE
    for m in MOOD_RE.finditer(prompt):
        before = prompt[max(0, m.start() - 14):m.start()]
        if not NO_MOOD_RE.search(before):
            # Found a positive mood mention
            if PAIN_RE.search(joined):
                return (f'Внимание (base_mood): в основе картинки «{m.group(0)}», а текст про беду'
                        f' — лицо и сцена должны совпадать с моментом (Max: s4 — улыбка над жалобой, визуал 3/10)')
            return ''
    return ''


def _promise_check(texts, geo, card_id):
    """Слова copy.json, которые реально пойдут на картинку, против таблицы обещаний досье §19 и страны аудитории."""
    import dossier as DS
    try:
        found = [f for t in texts for f in DS.promise_findings(t, geo, require_geo=card_id is not None) if f['level'] == 'block']
    except (OSError, ValueError) as exc:
        raise ValueError(f'Досье не читается, сборка остановлена: {exc}') from exc
    if found:
        raise ValueError('Слова в copy.json нарушают таблицу обещаний досье §19: ' + '; '.join(f"{f['rule']} «{f['text']}» ({f['fix']})" for f in found[:6]))


def cmd_render(a):
    try:
        if a.direction == 'all':
            card = meaning_link(a, a.id, _state(a))
            if card is not None:
                skip_not_taken(a, card, _state(a))
            # слова каждого направления в copy.json, а не только карточка (ревью Codex 06.11.2026)
            copy_all = _load_json(_folder(_state(a), a.id) / 'copy.json', {}) or {}
            for entry in (card or {}).get('directions') or [{'d': d} for d in DIRECTIONS]:
                d = str(entry.get('d') or '')
                rows = copy_all.get(d) if isinstance(copy_all.get(d), dict) else {}
                texts = [str(v) for k, v in rows.items() if k != 'base' and isinstance(v, str) and v.strip()]
                geo = entry.get('geo') if entry.get('geo') not in (None, '', []) else (card or {}).get('geo')
                _promise_check(texts, geo, (card or {}).get('id'))
        else:
            meaning_check_link(a, a.id, _state(a))
        results = render(a.id, a.direction, ocr=getattr(a, 'ocr', None),
                         state=_state(a), dump_dom=getattr(a, 'dump_dom', False))
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 3
    for res in results:
        _print_result(res)
        if getattr(a, 'dump_dom', False) and res.get('measure'):
            print('  замер: ' + json.dumps(res['measure'], ensure_ascii=False))
    folder = _folder(_state(a), a.id)
    print(f'Итог: {folder / "out"}')
    return 0


# ---------------------------------------------------------------- сверка и одобрение

def _ocr_boxes(data):
    return [ln['box'] for ln in _ocr_lines(data)]


def _iou(a, b):
    ox = max(0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]))
    oy = max(0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
    inter = ox * oy
    union = a[2] * a[3] + b[2] * b[3] - inter
    return inter / union if union > 0 else 0.0


def _layout_score(blocks, our_boxes):
    usable = [b for b in blocks or [] if b.get('box')]
    if not usable or not our_boxes:
        return None
    total = 0.0
    for b in usable:
        best = max((_iou(b['box'], ob) for ob in our_boxes), default=0.0)
        total += best
    return round(total / len(usable), 3)


def _area_score(blocks, our_boxes, size, n=48):
    """Совпадение площади текста на сетке: где на картинке вообще стоит текст у образца и у нас."""
    usable = [b['box'] for b in blocks or [] if b.get('box')]
    if not usable or not our_boxes or not size:
        return None
    W, H = size

    def cells(boxes):
        out = set()
        for x, y, w, h in boxes:
            for i in range(int(x * n / W), int((x + w) * n / W) + 1):
                for j in range(int(y * n / H), int((y + h) * n / H) + 1):
                    out.add((i, j))
        return out
    a, b = cells(usable), cells(our_boxes)
    return round(len(a & b) / max(1, len(a | b)), 3)


def _palette_similarity(a, b):
    a, b = list(a or []), list(b or [])
    if not a or not b:
        return 0.0
    total = 0.0
    for row in a:
        nearest = min(_dist(row['hex'], other['hex']) for other in b)
        total += max(0.0, 1 - nearest / 255.0) * 100
    return round(total / len(a), 1)


def _compare_png(sample_img, ours_img, dest, pad=16, height=480):
    a = sample_img.convert('RGB')
    b = ours_img.convert('RGB')
    H = min(height, a.size[1], b.size[1])
    a2 = a.resize((max(1, round(a.size[0] * H / a.size[1])), H), Image.LANCZOS)
    b2 = b.resize((max(1, round(b.size[0] * H / b.size[1])), H), Image.LANCZOS)
    W = a2.size[0] + b2.size[0] + pad * 3
    label_h = 30
    canvas = Image.new('RGB', (W, H + label_h + pad), (250, 250, 250))
    d = ImageDraw.Draw(canvas)
    font = _default_font(14)
    d.text((pad, 6), 'образец', fill=(20, 20, 20), font=font)
    d.text((pad * 2 + a2.size[0], 6), 'наша', fill=(20, 20, 20), font=font)
    canvas.paste(a2, (pad, label_h))
    canvas.paste(b2, (pad * 2 + a2.size[0], label_h))
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(dest)
    return dest


def _default_ocr():
    from textcheck import ocr_structured
    return ocr_structured


def compare(id_, direction, ocr=None, state=None):
    """Сверка рядом с образцом: числа и картинка compare_<dir>.png; этап compare."""
    if direction not in DIRECTIONS:
        raise ValueError('направление: ' + ', '.join(DIRECTIONS))
    folder = _folder(state, id_)
    if not folder.is_dir():
        raise ValueError(f'нет образца {id_}: сначала etalon new')
    sample = _sample_path(folder)
    if sample is None:
        raise ValueError(f'нет файла образца в {folder}')
    ours = folder / 'out' / f'{direction}.png'
    if not ours.is_file():
        raise ValueError(f'сначала render: нет {ours}')
    measure_data = _load_json(folder / 'measure.json', {}) or {}
    sample_img = Image.open(sample).convert('RGB')
    ours_img = Image.open(ours).convert('RGB')
    size_same = list(sample_img.size) == list(ours_img.size)
    ocr = ocr or _default_ocr()
    data = None
    if ocr is not None:
        try:
            data = ocr(str(ours))
        except Exception:  # noqa: BLE001 - без OCR layout не считается
            data = None
    layout = _layout_score(measure_data.get('blocks') or [], _ocr_boxes(data))
    area = _area_score(measure_data.get('blocks') or [], _ocr_boxes(data), sample_img.size)
    palette = _palette_similarity(_palette(sample, 5), _palette(ours, 5))
    dhash_distance = _hamming(_dhash_pil(sample_img), _dhash_pil(ours_img))
    too_close = dhash_distance <= 2
    # Подсказка для глаз: текст стоит не там, где у образца. Решает человек рядом с картинкой.
    best = max((v for v in (layout, area) if v is not None), default=None)
    verdict = 'НЕ ПОХОЖЕ' if best is not None and best < 0.25 else 'похоже'
    dest = _compare_png(sample_img, ours_img, folder / 'out' / f'compare_{direction}.png')
    result = _load_json(folder / 'out' / f'{direction}.json', {}) or {}
    result['stage'] = 'compare'
    result['compare'] = dict(size_same=size_same, layout=layout, area=area, palette=palette,
                             dhash_distance=dhash_distance, too_close=too_close,
                             verdict=verdict, compared=_now_iso(), file=str(dest))
    _write_json(folder / 'out' / f'{direction}.json', result)
    etalon = _load_json(folder / 'etalon.json', {}) or {}
    if etalon.get('stage') not in ('compare', 'approved'):
        etalon['stage'] = 'compare'
        etalon.setdefault('history', []).append({'step': 'compare', 'direction': direction,
                                                 'at': _now_iso()})
        _write_json(folder / 'etalon.json', etalon)
    return result


def cmd_compare(a):
    try:
        result = compare(a.id, a.direction, ocr=getattr(a, 'ocr', None), state=_state(a))
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 3
    c = result.get('compare') or {}
    print(f'Сверка {a.id} / {a.direction}:')
    print(f"  size_same: {c.get('size_same')}")
    print(f"  layout (средний IoU блоков): {c.get('layout')}")
    print(f"  area (площадь текста): {c.get('area')}")
    print(f"  palette (0–100): {c.get('palette')}")
    print(f"  dhash_distance: {c.get('dhash_distance')}"
          + (' · ПОЧТИ КОПИЯ' if c.get('too_close') else ''))
    print(f"  verdict: {c.get('verdict')}")
    print(f"  файл: {c.get('file')}")
    return 0


def approve(id_, by, evidence, state=None, note=''):
    """Одобрение одного направления после сверки; evidence не короче 15 символов."""
    if len(str(evidence or '').strip()) < 15:
        raise ValueError('evidence короче 15 символов')
    if by not in ('claude', 'max'):
        raise ValueError('--by: claude или max')
    folder = _folder(state, id_)
    etalon = _load_json(folder / 'etalon.json', {}) or {}
    compares = list((folder / 'out').glob('compare_*.png')) if (folder / 'out').is_dir() else []
    if not compares and etalon.get('stage') not in ('compare', 'approved'):
        raise ValueError('сначала сверка рядом с образцом: etalon compare ' + id_ +
                         ' --direction SP')
    bad = []
    for result_file in sorted((folder / 'out').glob('*.json')) if (folder / 'out').is_dir() else []:
        result = _load_json(result_file, {}) or {}
        if result.get('stage') != 'render':
            continue
        for check in result.get('checks') or []:
            if check.get('name') == 'copy_policy' and check.get('ok') is False:
                bad.append(f"{result.get('direction')}: {check.get('detail')}")
    if bad:
        raise ValueError('текст не прошёл проверку, одобрять нельзя: ' + '; '.join(bad))
    etalon['stage'] = 'approved'
    etalon['approved'] = dict(by=by, evidence=evidence, at=_now_iso())
    etalon.setdefault('history', []).append({
        'step': 'approve', 'by': by, 'evidence': evidence,
        'note': note + ('; слова Max' if by == 'max' else ''), 'at': _now_iso()})
    _write_json(folder / 'etalon.json', etalon)
    return etalon


def meaning_link(a, id_, state):
    """Образец размножается только после разбора смысла, одобренного человеком (Никита и Max 05.11.2026).

    --meaning <карточка>: карточка должна быть одобрена, связь пишется в etalon.json.
    --no-meaning "причина": осознанный обход, причина пишется в журнал образца.
    """
    import meaning as M
    folder = _folder(state, id_)
    path = folder / 'etalon.json'
    etalon = _load_json(path, {}) or {}
    reason = str(getattr(a, 'no_meaning', '') or '').strip()
    card_id = str(getattr(a, 'meaning', '') or '').strip() or ('' if reason else str(etalon.get('meaning') or '').strip())
    if reason:
        etalon['no_meaning'] = reason
        etalon.pop('meaning', None)
        path.write_text(json.dumps(etalon, ensure_ascii=False, indent=1), encoding='utf-8')
        return None
    if not card_id:
        raise ValueError('Нет разбора смысла. Сначала: factory.py meaning new ' + id_ + ' --image ... --text "...", '
                         'ответы на factory.py meaning ask, factory.py meaning approve. Потом --meaning <карточка>. '
                         'Обойти можно только с причиной: --no-meaning "почему".')
    card = next((c for c in M.load().get('cards') or [] if c.get('id') == card_id), None)
    if card is None:
        raise ValueError(f'Нет карточки смысла {card_id}.')
    if not M.is_approved(card):
        raise ValueError(f'Карточка смысла {card_id} не одобрена человеком или менялась после одобрения: factory.py meaning approve {card_id}.')
    # одобрение не подтверждает, что карточка проходит сегодняшние правила (досье могло измениться): проверяем заново
    blocks = [f for f in M.check_card(card) + M.lint_card(card) if f.get('level') == 'block']
    if blocks:
        raise ValueError(f'Одобренная карточка {card_id} не проходит сегодняшнюю проверку: ' +
                         '; '.join(f"{f.get('rule')} ({f.get('where')})" for f in blocks[:8]) + f'. factory.py meaning check {card_id}.')
    etalon['meaning'] = card_id
    etalon.pop('no_meaning', None)
    path.write_text(json.dumps(etalon, ensure_ascii=False, indent=1), encoding='utf-8')
    return card


def cmd_approve(a):
    try:
        meaning_link(a, a.id, _state(a))
        approve(a.id, a.by, a.evidence, _state(a), getattr(a, 'note', ''))
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 3
    print(f'Одобрено: {a.id} --by {a.by}')
    print('Дальше: etalon render ' + a.id + ' --direction all')
    return 0


# ---------------------------------------------------------------- доска, список, статус, показ

def variety(id_, state=None):
    """Попарно dhash по out/<dir>.png: близнецы <= 6 бит; направления по одной основе из copy.json."""
    folder = _folder(state, id_)
    if not folder.is_dir():
        raise ValueError(f'нет образца {id_}: сначала etalon new')
    dirs = [d for d in DIRECTIONS if (folder / 'out' / f'{d}.png').is_file()]
    pairs, twins = [], []
    for i in range(len(dirs)):
        for j in range(i + 1, len(dirs)):
            a = Image.open(folder / 'out' / f'{dirs[i]}.png').convert('RGB')
            b = Image.open(folder / 'out' / f'{dirs[j]}.png').convert('RGB')
            dist = _hamming(_dhash_pil(a), _dhash_pil(b))
            pairs.append({'a': dirs[i], 'b': dirs[j], 'dhash': dist})
            if dist <= 6:
                twins.append((dirs[i], dirs[j]))
    copy_data = _load_json(folder / 'copy.json', {}) or {}
    same_base = {}
    for d in DIRECTIONS:
        texts = copy_data.get(d) or {}
        base_name = str(texts.get('base') or '').strip()
        if base_name:
            same_base.setdefault(base_name, []).append(d)
    return dict(pairs=pairs, twins=twins, same_base=same_base)


def cmd_variety(a):
    try:
        result = variety(a.id, _state(a))
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 3
    print(f'Разнообразие {a.id}:')
    for p in result['pairs']:
        mark = ' · близнецы' if any(p['a'] == t[0] and p['b'] == t[1]
                                    for t in result['twins']) else ''
        print(f"  {p['a']}/{p['b']}: dhash {p['dhash']}{mark}")
    for base_name, dirs in result['same_base'].items():
        print(f'  на основе {base_name}: ' + ', '.join(dirs))
    if result['twins']:
        print('Близнецы: ' + '; '.join('/'.join(t) for t in result['twins']))
        return 3
    print('Близнецов нет.')
    return 0


def board(id_, state=None):
    """Лист всех готовых направлений + образец первым: out/board.png."""
    folder = _folder(state, id_)
    if not folder.is_dir():
        raise ValueError(f'нет образца {id_}: сначала etalon new')
    sample = _sample_path(folder)
    if sample is None:
        raise ValueError(f'нет файла образца в {folder}')
    images = [('образец', Image.open(sample).convert('RGB'))]
    for d in DIRECTIONS:
        path = folder / 'out' / f'{d}.png'
        if path.is_file():
            images.append((d, Image.open(path).convert('RGB')))
    if len(images) == 1:
        raise ValueError('нет готовых направлений: сначала etalon render')
    H = 400
    thumbs = []
    for label, img in images:
        s = max(H / img.size[1], (H * img.size[0] / img.size[1] + 60) / img.size[0])
        w = round(img.size[0] * s)
        h = round(img.size[1] * s)
        thumbs.append((label, img.resize((w, h), Image.LANCZOS)))
    pad, label_h = 12, 26
    W = sum(t[1].size[0] for t in thumbs) + pad * (len(thumbs) + 1)
    canvas = Image.new('RGB', (W, H + label_h + pad), (250, 250, 250))
    d = ImageDraw.Draw(canvas)
    font = _default_font(16)
    x = pad
    for label, img in thumbs:
        d.text((x, 4), label, fill=(20, 20, 20), font=font)
        canvas.paste(img, (x, label_h))
        x += img.size[0] + pad
    dest = folder / 'out' / 'board.png'
    dest.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(dest)
    return dest


def cmd_board(a):
    try:
        dest = board(a.id, _state(a))
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 3
    print(f'Доска: {dest}')
    try:
        v = variety(a.id, _state(a))
    except (ValueError, OSError):
        v = None
    if v and v['twins']:
        print('Близнецы на доске: ' + '; '.join('/'.join(t) for t in v['twins']))
    return 0


def stage_of(folder, etalon=None):
    """Этап по артефактам: sample → template → base → render → compare → approved."""
    etalon = etalon or (_load_json(folder / 'etalon.json', {}) or {})
    if etalon.get('approved'):
        return 'approved'
    out = folder / 'out'
    if out.is_dir() and list(out.glob('compare_*.png')):
        return 'compare'
    if out.is_dir() and list(out.glob('*.json')):
        return 'render'
    bases = _load_json(folder / 'bases.json', {}) or {}
    if any((rec or {}).get('prompt') for rec in bases.values()):
        return 'base'
    if (folder / 'template.html').is_file():
        return 'template'
    return 'sample'


def status_report(folder, etalon=None):
    stage = stage_of(folder, etalon)
    done = []
    if (folder / 'measure.json').is_file():
        done.append('замер и guide.png')
    if (folder / 'template.html').is_file():
        done.append('шаблон template.html')
    bases = _load_json(folder / 'bases.json', {}) or {}
    if any((rec or {}).get('prompt') for rec in bases.values()):
        done.append(str(sum(1 for rec in bases.values() if rec.get('prompt'))) + ' промптов основ')
    out = folder / 'out'
    if out.is_dir():
        rendered = [d for d in DIRECTIONS if (out / f'{d}.json').is_file() and (out / f'{d}.png').is_file()]
        if rendered:
            done.append('собраны: ' + ', '.join(rendered))
        compared = list(out.glob('compare_*.png'))
        if compared:
            done.append('сверка: ' + ', '.join(p.stem.replace('compare_', '') for p in compared))
    if (etalon or {}).get('approved'):
        done.append('одобрено: ' + str((etalon or {}).get('approved', {}).get('by')))
    return {'stage': stage, 'done': done, 'next': NEXT_RU.get(stage, '')}


def cmd_status(a):
    folder = _folder(_state(a), a.id)
    if not folder.is_dir():
        print(f'нет образца {a.id}: сначала etalon new', file=sys.stderr)
        return 3
    etalon = _load_json(folder / 'etalon.json', {}) or {}
    report = status_report(folder, etalon)
    if getattr(a, 'json', False):
        print(json.dumps(report, ensure_ascii=False, indent=1))
        return 0
    print(f'Эталон {a.id} · этап: {report["stage"]}')
    if report['done']:
        print('Готово: ' + '; '.join(report['done']))
    print('Дальше: ' + report['next'])
    return 0


def cmd_list(a):
    state = _state(a)
    root = Path(state) / 'etalon'
    rows = []
    if root.is_dir():
        for folder in sorted(root.glob('*')):
            if not folder.is_dir():
                continue
            etalon = _load_json(folder / 'etalon.json', {}) or {}
            rows.append(dict(id=folder.name, stage=stage_of(folder, etalon),
                             source=etalon.get('source', ''),
                             sample_size=etalon.get('sample_size')))
    if getattr(a, 'json', False):
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return 0
    for row in rows:
        print(f"{row['id']} · {row['stage']} · {row['source']}")
    if not rows:
        print('Нет эталонов в ' + str(root))
    return 0


def cmd_show(a):
    folder = _folder(_state(a), a.id)
    if not (folder / 'measure.json').is_file():
        print(f'нет замера {a.id}: сначала etalon new', file=sys.stderr)
        return 3
    m = _load_json(folder / 'measure.json', {}) or {}
    print(f'Замер {a.id}: {m.get("size")} · ratio {m.get("ratio")} · фон {m.get("bg_guess")}')
    for n, b in enumerate((m.get('blocks') or []), 1):
        pct = b.get('box_pct') or []
        pct_s = '/'.join(str(v) for v in pct)
        print(f'  Блок {n}: {b.get("text")!r} · бокс {pct_s}% · размер {b.get("size_guess")}px · '
              f'цвет {b.get("color")} · выравнивание {b.get("align")}')
    print('Плоские области (панели и плашки):')
    for r in m.get('flat_regions') or []:
        print(f'  [x={r[0]} y={r[1]} w={r[2]} h={r[3]} {r[4]}]')
    print('Зоны под текст (проценты кадра):')
    for z in m.get('clean_zones_pct') or []:
        print('  ' + '/'.join(str(v) for v in z))
    return 0


# ---------------------------------------------------------------- etalon fill

def template_slots(folder) -> list:
    """Slot names of folder/template.html in order of first appearance ({{name}}, name = [A-Za-z0-9_]+), without 'base'.
    No template.html → []."""
    path = Path(folder) / 'template.html'
    if not path.is_file():
        return []
    text = path.read_text(encoding='utf-8')
    seen = []
    for m in SLOT_RE.finditer(text):
        name = m.group(1)
        if name != 'base' and name not in seen:
            seen.append(name)
    return seen


def fill_examples(state, id_, slots, limit=8) -> list:
    """How this template was filled before. Look at every folder in Path(state) / 'etalon' except id_: if template_slots(folder) as a set
    equals set(slots), read its copy.json; every value that is a dict under a key NOT starting with '_' gives one example
    {slot: value for slot in slots if isinstance(value.get(slot), str)} (skip an example that has no slot at all).
    Folders sorted by name; return at most `limit` examples."""
    slot_set = set(slots)
    examples = []
    root = Path(state) / 'etalon'
    if not root.is_dir():
        return []
    for folder in sorted(root.iterdir()):
        if not folder.is_dir() or folder.name == str(id_):
            continue
        if set(template_slots(folder)) != slot_set:
            continue
        copy_data = _load_json(folder / 'copy.json', {}) or {}
        for key, value in copy_data.items():
            if key.startswith('_') or not isinstance(value, dict):
                continue
            example = {s: value.get(s) for s in slots if isinstance(value.get(s), str)}
            if not example:
                continue
            examples.append(example)
            if len(examples) >= limit:
                return examples
    return examples


def fill_prompt(slots, examples, entry) -> str:
    """The task for the model, English, exactly in this order:
    "You place the words of one ad into the slots of a template. The template was filled before like this (one JSON object per earlier ad):"
    then one line per example: json.dumps(example, ensure_ascii=False); if there are no examples, the line "(no earlier ads)".
    then "The ad to place:" and three lines: "story: " + json.dumps(entry.get('story') or {}, ensure_ascii=False),
    "lines: " + json.dumps(entry.get('lines') or {}, ensure_ascii=False), "scene: " + str(entry.get('scene') or '').
    then "Rules:" and these lines as is:
    ..."""
    lines = []
    lines.append("You place the words of one ad into the slots of a template. The template was filled before like this (one JSON object per earlier ad):")
    if examples:
        for ex in examples:
            lines.append(json.dumps(ex, ensure_ascii=False))
    else:
        lines.append("(no earlier ads)")
    lines.append("The ad to place:")
    lines.append("story: " + json.dumps(entry.get('story') or {}, ensure_ascii=False))
    lines.append("lines: " + json.dumps(entry.get('lines') or {}, ensure_ascii=False))
    lines.append("scene: " + str(entry.get('scene') or ''))
    lines.append("Rules:")
    lines.append("- Fill exactly these slots: " + ', '.join(slots) + ". Return JSON {\"slots\": {\"<slot>\": \"<text>\"}} and nothing else.")
    lines.append("- Use the words of the story and the lines. You may cut words, split a sentence between two slots and change upper or lower case like the examples. Never add a new claim, fact, number or feature.")
    lines.append("- Keep three things on the ad: what went wrong in the moment (the harm), PersProtect by name with the one thing it did, and the result for the person.")
    lines.append("- Every slot is about as long as the same slot in the examples; put line breaks (\\n) where the examples have them.")
    lines.append("- A slot that holds a message on a phone (like m1) carries the message from the story moment, written as that sender would write it; the reply slot (like m2) is the person's short reply. Labels (tag, sender, qwho, awho, _ini) are short labels like in the examples, never a claim.")
    lines.append("- The reply slot (like m2) is what the person typed back to the sender: a short question or refusal (\"Do I know you?\", \"Which payment?\"), never the ending of the story.")
    lines.append("- If the harm of the moment does not fit a short slot, put it into the biggest slot; never drop the harm.")
    lines.append("- When the story says the scam used a name, the message slot shows a made-up first and last name (like 'Margaret Collins'), never the words 'full name'.")
    lines.append("- Leave the slots brand and source empty (\"\").")
    return '\n'.join(lines)


def copy_findings(row, entry) -> list:
    """Warnings for the words that will really be on the picture. row: copy.json row {slot: text}; entry: the card direction.
    big text = string values of row whose slot is not 'base', not in LABEL_SLOTS and not starting with '_'.
    card text = all string values of entry['lines'] and of entry['story'] (a dict) joined.
    Returns a list of {'level': 'warn', 'rule': ..., 'text': ...} in this order (only those that apply):
    ..."""
    import meaning as M
    # big text: non-label slots
    big_texts = []
    for k, v in row.items():
        if k == 'base' or k in LABEL_SLOTS or k.startswith('_'):
            continue
        if isinstance(v, str) and v:
            big_texts.append(v)
    big_text = ' '.join(big_texts)

    # card words from lines and story
    card_words = set()
    for d in [entry.get('lines') or {}, entry.get('story') or {}]:
        if isinstance(d, dict):
            for v in d.values():
                if isinstance(v, str):
                    card_words.update(re.findall(r"[a-z][a-z']+", v.lower()))

    findings = []

    # 1. copy_harm_missing
    if big_text and not M.HARM_RE.search(big_text):
        findings.append({
            'level': 'warn',
            'rule': 'copy_harm_missing',
            'text': 'на картинке не сказано, что пошло не так (деньги, аккаунт, мошенник, испуг) — потолок 3 из 10 (§27.1)'
        })

    # 2. copy_brand_missing
    if big_text and not re.search(r'persprotect', big_text, re.I):
        findings.append({
            'level': 'warn',
            'rule': 'copy_brand_missing',
            'text': 'PersProtect не назван крупным текстом на картинке (§27.1)'
        })

    # 3. copy_new_words — подписи формата (tag «Security alert», qwho, sender…) не утверждение, их не считаем (09.11)
    all_row_words = []
    seen_order = set()
    for k, v in row.items():
        if k == 'base' or k in LABEL_SLOTS or k == 'm1':  # m1 — сообщение мошенника, выдумка по замыслу (09.11)
            continue
        if isinstance(v, str):
            for w in re.findall(r"[a-z][a-z']+", v.lower()):
                if w not in seen_order:
                    seen_order.add(w)
                    all_row_words.append(w)
    unknown = []
    for w in all_row_words:
        if len(w) < 4 or w in _STOP:
            continue
        known = False
        for c in card_words:
            if c == w:
                known = True
                break
            if len(c) >= 5 and len(w) >= 5 and c[:5] == w[:5]:
                known = True
                break
        if not known:
            unknown.append(w)
    if unknown:
        findings.append({
            'level': 'warn',
            'rule': 'copy_new_words',
            'text': 'на картинке слова, которых нет в карточке: ' + ', '.join(unknown[:6]) + ' — новое утверждение? сверить с карточкой'
        })

    # 5. copy_reply_contradiction — человек ответил в переписке (m2), а крупный текст говорит «не отвечал» (рецидив: B5 «I DIDN'T REPLY» 3.0, B7 09.11)
    reply = str(row.get('m2') or '').strip()
    if reply and re.search(r"(?<![A-Za-z])did(?:n'?t|n’t|\s+not)\s+(?:reply|answer|respond)(?![A-Za-z])|(?<![A-Za-z])never\s+(?:replied|answered|responded)(?![A-Za-z])", big_text, re.I):
        findings.append({
            'level': 'warn',
            'rule': 'copy_reply_contradiction',
            'text': f'в переписке человек ответил («{reply}»), а крупный текст говорит, что не отвечал — противоречие (B5: 3 из 10)'
        })

    # 4. copy_wordy
    n = len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'’\-]*", big_text))
    if n > 18:
        findings.append({
            'level': 'warn',
            'rule': 'copy_wordy',
            'text': f'крупного текста на картинке {n} слов — цель до 12, не больше 18 (§27)'
        })

    return findings


def slot_long_findings(row, examples, factor=1.15) -> list:
    """Слот длиннее, чем его когда-либо заполняли в прежних копиях шаблона (символов > factor × максимум примеров): текст не влезет
    в плашку и сожмётся или обрежется (B7 09.11: «PERSPROTECT SHOWED ME WHICH LEAKS HAD MY EMAIL» вылез за край переписки)."""
    out = []
    for slot, text in row.items():
        if slot == 'base' or not isinstance(text, str) or not text.strip():
            continue
        lens = [len(str(ex.get(slot) or '')) for ex in examples or [] if str(ex.get(slot) or '').strip()]
        if not lens:
            continue
        limit = max(lens)
        if len(text) > factor * limit:
            out.append({'level': 'warn', 'rule': 'copy_slot_long',
                        'text': f'{slot}: {len(text)} знаков, а в прежних копиях шаблона не больше {limit} — не влезет в плашку, сократи'})
    return out


def _fill_weight(findings) -> int:
    """Weight of retry-relevant findings. Higher = worse."""
    weight = 0
    for f in findings:
        rule = f.get('rule', '')
        if rule in ('copy_harm_missing', 'copy_reply_contradiction'):
            weight += 5
        elif rule in ('copy_brand_missing', 'copy_slot_long'):
            weight += 3
        elif rule in ('copy_wordy',):
            weight += 1
    return weight


def fill_copy(id_, direction, card_id, *, state=None, meaning_root=None, run=None, model=FILL_MODEL, max_cost=0.02, dry=False) -> dict:
    """state: the factory state dir (default DEFAULT_STATE). meaning_root: passed to meaning.load(meaning_root).
    1. card = the card with id card_id from meaning.load(meaning_root)['cards'] (else ValueError(f'Нет карточки смысла {card_id}.'));
       entry = its direction with str(e.get('d')) == direction (else ValueError(f'Карточка {card_id} не берёт направление {direction}.')).
    2. folder = _folder(state, id_); slots = template_slots(folder) (empty → ValueError(f'В шаблоне {id_} нет слотов.')).
    3. examples = fill_examples(state, id_, slots).
    4. call = run or reference_vision.run (import inside the function); result = call(fill_prompt(slots, examples, entry), [], model=model,
       state=Path(state), kind='etalon_fill', ref_id=id_, max_cost=max_cost).
    5. got = (result.get('json') or {}).get('slots') if isinstance(result, dict) else None; not a dict → ValueError('Модель не вернула слоты.').
    6. row = {s: str(got.get(s) or '') for s in slots}; then row['brand'] = '' if 'brand' in slots; row['source'] = '' if 'source' in slots.
    7. Keep the base: old = copy.json[direction] if it is a dict else {}; base = old.get('base'); if not base and direction is a key of
       bases.json (folder/'bases.json', a dict) then base = direction; if base: row['base'] = base.
    8. findings = copy_findings(row, entry).
    9. Retry: if any finding has rule in ('copy_harm_missing', 'copy_brand_missing', 'copy_wordy'), call the model once more with
       fill_prompt(slots, examples, entry) + retry appendix. If it returns slots, build row2 like row and findings2 = copy_findings(row2, entry);
       take row2 when _fill_weight(findings2) < _fill_weight(findings). Record retry as 'kept' (row2 taken), 'rejected' (row2 not better),
       or 'none' (no retry needed).
    10. promise_findings for each text (on the chosen row).
    11. Unless dry: write copy.json.
    12. return {'row': row, 'findings': findings, 'cost': ..., 'examples': ..., 'retry': 'none'|'kept'|'rejected'}."""
    if state is None:
        state = DEFAULT_STATE
    import meaning as M
    card_data = M.load(root=meaning_root)
    card = next((c for c in card_data.get('cards', []) if c.get('id') == card_id), None)
    if card is None:
        raise ValueError(f'Нет карточки смысла {card_id}.')
    entry = next((e for e in (card.get('directions') or []) if isinstance(e, dict) and str(e.get('d')) == direction), None)
    if entry is None:
        raise ValueError(f'Карточка {card_id} не берёт направление {direction}.')
    folder = _folder(state, id_)
    slots = template_slots(folder)
    if not slots:
        raise ValueError(f'В шаблоне {id_} нет слотов.')
    examples = fill_examples(state, id_, slots)
    prompt = fill_prompt(slots, examples, entry)
    if run is None:
        import reference_vision as V
        call = V.run
    else:
        call = run
    result = call(prompt, [], model=model, state=Path(state), kind='etalon_fill', ref_id=id_, max_cost=max_cost)
    got = (result.get('json') or {}).get('slots') if isinstance(result, dict) else None
    if not isinstance(got, dict):
        raise ValueError('Модель не вернула слоты.')
    row = {s: str(got.get(s) or '') for s in slots}
    if 'brand' in slots:
        row['brand'] = ''
    if 'source' in slots:
        row['source'] = ''
    # Keep the base
    old_copy = _load_json(folder / 'copy.json', {}) or {}
    old = old_copy.get(direction) if isinstance(old_copy.get(direction), dict) else {}
    base = old.get('base')
    if not base:
        bases_data = _load_json(folder / 'bases.json', {}) or {}
        if isinstance(bases_data, dict) and direction in bases_data:
            base = direction
    if base:
        row['base'] = base
    findings = copy_findings(row, entry) + slot_long_findings(row, examples)
    retry = 'none'
    total_cost = float(result.get('cost') or 0)

    # Retry round
    retry_rules = ('copy_harm_missing', 'copy_brand_missing', 'copy_wordy', 'copy_reply_contradiction', 'copy_slot_long')
    bad_findings = [f for f in findings if f.get('rule') in retry_rules]
    if bad_findings:
        retry_prompt = (fill_prompt(slots, examples, entry) + "\n\nYour previous placement: "
                        + json.dumps({s: row.get(s, '') for s in slots}, ensure_ascii=False)
                        + "\nIt has these problems: "
                        + '; '.join(f['rule'] + ' — ' + f['text'] for f in bad_findings)
                        + "\nFix them and return the same JSON format.")
        result2 = call(retry_prompt, [], model=model, state=Path(state),
                       kind='etalon_fill_retry', ref_id=id_, max_cost=max_cost)
        total_cost += float(result2.get('cost') or 0)
        got2 = (result2.get('json') or {}).get('slots') if isinstance(result2, dict) else None
        if isinstance(got2, dict):
            row2 = {s: str(got2.get(s) or '') for s in slots}
            if 'brand' in slots:
                row2['brand'] = ''
            if 'source' in slots:
                row2['source'] = ''
            if base:
                row2['base'] = base
            findings2 = copy_findings(row2, entry) + slot_long_findings(row2, examples)
            if _fill_weight(findings2) < _fill_weight(findings):
                row = row2
                findings = findings2
                retry = 'kept'
            else:
                retry = 'rejected'
        else:
            retry = 'rejected'

    # promise_findings for each text (on the chosen row)
    import dossier as DS
    geo = entry.get('geo') or card.get('geo')
    for k, v in row.items():
        if k == 'base' or not isinstance(v, str) or not v:
            continue
        try:
            for f in DS.promise_findings(v, geo):
                if f.get('level') == 'block':
                    findings.append({
                        'level': 'warn',
                        'rule': 'promise_' + str(f['rule']).replace('promise_', ''),
                        'text': f"«{f['text']}» — {f['fix']}"
                    })
        except (OSError, ValueError):
            pass
    if not dry:
        copy = _load_json(folder / 'copy.json', {}) or {}
        copy[direction] = row
        _write_json(folder / 'copy.json', copy)
    return {'row': row, 'findings': findings, 'cost': total_cost, 'examples': len(examples), 'retry': retry}


def cmd_fill(a):
    """Prints `  <slot>: <text with \\n shown as ' / '>` for each slot of the row (except base), then `warn: <rule> — <text>` per finding,
    then `Записано в copy.json: <path>` or `Проба (--dry): copy.json не тронут`, then `Примеров шаблона: N, цена $X.XXX`.
    Returns 0; ValueError or OSError → print the message to stderr and return 3."""
    try:
        result = fill_copy(a.id, a.direction, a.meaning, state=_state(a), model=getattr(a, 'model', FILL_MODEL),
                           max_cost=getattr(a, 'max_cost', 0.02), dry=getattr(a, 'dry', False))
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 3
    row = result['row']
    for slot in row:
        if slot == 'base':
            continue
        text = row[slot].replace('\n', ' / ')
        print(f'  {slot}: {text}')
    for f in result['findings']:
        print(f"warn: {f['rule']} — {f['text']}")
    folder = _folder(_state(a), a.id)
    if getattr(a, 'dry', False):
        print(f'Проба (--dry): copy.json не тронут')
    else:
        print(f'Записано в copy.json: {folder / "copy.json"}')
    print(f'Примеров шаблона: {result["examples"]}, цена ${result["cost"]:.3f}')
    retry = result.get('retry', 'none')
    if retry != 'none':
        msg = {'kept': 'взята вторая попытка', 'rejected': 'вторая попытка не лучше'}.get(retry, retry)
        print(f'Самопроверка раскладки: {msg}')
    return 0


# ---------------------------------------------------------------- base-scene: промпт основы по сцене

def base_examples(state, id_, slots, limit=4) -> list:
    """Base prompts of earlier fills of the same template: every folder in Path(state) / 'etalon' except id_ whose set(template_slots(folder))
    equals set(slots); from its bases.json (a dict) every value that is a dict with a non-empty string 'prompt' gives that prompt.
    Folders sorted by name, prompts in bases.json order; no duplicates; at most `limit`."""
    slot_set = set(slots)
    examples = []
    root = Path(state) / 'etalon'
    if not root.is_dir():
        return []
    for folder in sorted(root.iterdir()):
        if not folder.is_dir() or folder.name == str(id_):
            continue
        if set(template_slots(folder)) != slot_set:
            continue
        bases = _load_json(folder / 'bases.json', {}) or {}
        if not isinstance(bases, dict):
            continue
        for key, value in bases.items():
            if isinstance(value, dict) and isinstance(value.get('prompt'), str) and value['prompt'].strip():
                prompt = value['prompt'].strip()
                if prompt not in examples:
                    examples.append(prompt)
                    if len(examples) >= limit:
                        return examples
    return examples


def base_scene_task(examples, entry) -> str:
    """The task for the model, English, exactly in this order:
    "You write the prompt for a photo that goes under an ad template. The words of the ad are added later by the template, so the photo has no text at all."
    "Earlier photos for this template were made with these prompts (they show the frame: where the person is, which part stays empty for the words, the light):"
    then one line per example: "- " + example; or the line "(none)" when there are no examples.
    "The ad:" then three lines: "story: " + json.dumps(entry.get('story') or {}, ensure_ascii=False), "lines: " + json.dumps(entry.get('lines') or {}, ensure_ascii=False),
    "scene (written by the copywriter, may be in Russian): " + str(entry.get('scene') or '').
    "Rules:" then these lines as is:
    "- Keep the frame of the examples: the same frame shape words at the start, the same place of the person, the same empty area for the words and the same kind of light."
    "- Show the exact moment of the story: who (age, look, clothes), where, what is in their hands, and the feeling on the face from the story: worry, alarm, confusion or fatigue. Never a calm, relaxed or smiling face over trouble."
    "- A phone or laptop screen always faces away from the camera and is not visible. No paper with writing, no signs, no brand names."
    "- End with: No words, letters, numbers, logos, watermarks or signs anywhere in the image. No text of any kind."
    "- English, one paragraph, 80 to 170 words. Return JSON {\"prompt\": \"...\"} and nothing else." """
    lines = []
    lines.append("You write the prompt for a photo that goes under an ad template. The words of the ad are added later by the template, so the photo has no text at all.")
    lines.append("Earlier photos for this template were made with these prompts (they show the frame: where the person is, which part stays empty for the words, the light):")
    if examples:
        for ex in examples:
            lines.append("- " + ex)
    else:
        lines.append("(none)")
    lines.append("The ad:")
    lines.append("story: " + json.dumps(entry.get('story') or {}, ensure_ascii=False))
    lines.append("lines: " + json.dumps(entry.get('lines') or {}, ensure_ascii=False))
    lines.append("scene (written by the copywriter, may be in Russian): " + str(entry.get('scene') or ''))
    lines.append("Rules:")
    lines.append("- Keep the frame of the examples: the same frame shape words at the start, the same place of the person, the same empty area for the words and the same kind of light.")
    lines.append("- Show the exact moment of the story: who (age, look, clothes), where, what is in their hands, and the feeling on the face from the story: worry, alarm, confusion or fatigue. Never a calm, relaxed or smiling face over trouble.")
    lines.append("- A phone or laptop screen always faces away from the camera and is not visible. No paper with writing, no signs, no brand names.")
    lines.append("- End with: No words, letters, numbers, logos, watermarks or signs anywhere in the image. No text of any kind.")
    lines.append("- English, one paragraph, 80 to 170 words. Return JSON {\"prompt\": \"...\"} and nothing else.")
    return '\n'.join(lines)


def base_scene_findings(prompt, texts) -> list:
    """Warnings for a written base prompt; texts: the words of the ad (list of str). Each {'level': 'warn', 'rule', 'text'}, in this order:
    1. 'base_mood' when base_mood_warning(prompt, texts) is not empty (text = that warning).
    2. 'no_text_rule' when not re.search(r'no text', prompt, re.I): 'в промпте нет запрета текста — модель нарисует буквы'
    3. 'screen_visible' when re.search(r'\b(?:screen|display|monitor)\b', prompt, re.I) and not re.search(r'not visible|faces away|away from the camera|back of the phone', prompt, re.I):
       'экран в кадре, но не сказано, что он отвёрнут — модель нарисует кривые буквы на экране'
    4. 'prompt_length' when the number of words (prompt.split()) < 50 or > 220: f'в промпте {n} слов — нужно 80–170'"""
    findings = []
    # 1. base_mood
    mood_warning = base_mood_warning(prompt, texts)
    if mood_warning:
        findings.append({'level': 'warn', 'rule': 'base_mood', 'text': mood_warning})
    # 2. no_text_rule
    if not re.search(r'no text', prompt, re.I):
        findings.append({'level': 'warn', 'rule': 'no_text_rule', 'text': 'в промпте нет запрета текста — модель нарисует буквы'})
    # 3. screen_visible
    if re.search(r'\b(?:screen|display|monitor)\b', prompt, re.I) and not re.search(r'not visible|faces away|away from the camera|back of the phone', prompt, re.I):
        findings.append({'level': 'warn', 'rule': 'screen_visible', 'text': 'экран в кадре, но не сказано, что он отвёрнут — модель нарисует кривые буквы на экране'})
    # 4. prompt_length
    n = len(prompt.split())
    if n < 50 or n > 220:
        findings.append({'level': 'warn', 'rule': 'prompt_length', 'text': f'в промпте {n} слов — нужно 80–170'})
    return findings


def base_scene(id_, direction, card_id, *, name='', state=None, meaning_root=None, run=None, model=SCENE_MODEL, max_cost=0.02, dry=False) -> dict:
    """state: factory state dir (default DEFAULT_STATE); name: base name (default = direction).
    1. card and entry exactly as in fill_copy (same ValueError messages: 'Нет карточки смысла …', 'Карточка … не берёт направление …').
    2. folder = _folder(state, id_); slots = template_slots(folder); examples = base_examples(state, id_, slots).
    3. call = run or reference_vision.run (import inside); result = call(base_scene_task(examples, entry), [], model=model, state=Path(state),
       kind='etalon_base_scene', ref_id=id_, max_cost=max_cost).
    4. prompt = (result.get('json') or {}).get('prompt') if isinstance(result, dict) else None; not a non-empty str → ValueError('Модель не вернула промпт.').
       prompt = prompt.strip().
    5. texts = string values (except key 'base') of copy.json[direction] when it is a dict with any; else string values of entry['lines'].
    6. findings = base_scene_findings(prompt, texts).
    7. Unless dry: path = folder / f'base_scene_{name or direction}.txt'; write prompt (utf-8); stored = base(id_, [name or direction], path, state).
    8. return {'prompt': prompt, 'findings': findings, 'cost': float(result.get('cost') or 0), 'examples': len(examples), 'name': name or direction}."""
    if state is None:
        state = DEFAULT_STATE
    import meaning as M
    card_data = M.load(root=meaning_root)
    card = next((c for c in card_data.get('cards', []) if c.get('id') == card_id), None)
    if card is None:
        raise ValueError(f'Нет карточки смысла {card_id}.')
    entry = next((e for e in (card.get('directions') or []) if isinstance(e, dict) and str(e.get('d')) == direction), None)
    if entry is None:
        raise ValueError(f'Карточка {card_id} не берёт направление {direction}.')
    folder = _folder(state, id_)
    slots = template_slots(folder)
    examples = base_examples(state, id_, slots)
    if run is None:
        import reference_vision as V
        call = V.run
    else:
        call = run
    result = call(base_scene_task(examples, entry), [], model=model, state=Path(state), kind='etalon_base_scene', ref_id=id_, max_cost=max_cost)
    prompt = (result.get('json') or {}).get('prompt') if isinstance(result, dict) else None
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError('Модель не вернула промпт.')
    prompt = prompt.strip()
    # texts from copy.json or entry lines
    copy_data = _load_json(folder / 'copy.json', {}) or {}
    copy_row = copy_data.get(direction) if isinstance(copy_data, dict) else None
    if isinstance(copy_row, dict):
        texts = [str(v) for k, v in copy_row.items() if k != 'base' and isinstance(v, str) and v.strip()]
    else:
        lines_dict = entry.get('lines') or {}
        texts = [str(v) for v in lines_dict.values() if isinstance(v, str) and v.strip()]
    findings = base_scene_findings(prompt, texts)
    if not dry:
        path = folder / f'base_scene_{name or direction}.txt'
        path.write_text(prompt, encoding='utf-8')
        stored = base(id_, [name or direction], path, state)
    return {'prompt': prompt, 'findings': findings, 'cost': float(result.get('cost') or 0), 'examples': len(examples), 'name': name or direction}


def cmd_base_scene(a):
    """Prints the prompt, then `warn: <rule> — <text>` per finding, then (not dry) `Основа <name>: промпт сохранён` and the next step line
    `Дальше: etalon base-batch <id> --batch-id BS-ГГГГММДД-NN --reviewer max --evidence "..."`, or (dry) `Проба (--dry): основа не тронута`,
    then `Примеров промптов шаблона: N, цена $X.XXX`. Returns 0; ValueError or OSError → message to stderr, return 3."""
    try:
        result = base_scene(
            a.id, a.direction, a.meaning,
            name=getattr(a, 'name', ''),
            state=_state(a),
            model=getattr(a, 'model', SCENE_MODEL),
            max_cost=getattr(a, 'max_cost', 0.02),
            dry=getattr(a, 'dry', False)
        )
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 3
    print(result['prompt'])
    for f in result['findings']:
        print(f"warn: {f['rule']} — {f['text']}")
    if getattr(a, 'dry', False):
        print('Проба (--dry): основа не тронута')
    else:
        print(f"Основа {result['name']}: промпт сохранён")
        folder = _folder(_state(a), a.id)
        print(f'Дальше: etalon base-batch {a.id} --batch-id BS-ГГГГММДД-NN --reviewer max --evidence "..."')
    print(f'Примеров промптов шаблона: {result["examples"]}, цена ${result["cost"]:.3f}')
    return 0


# ---------------------------------------------------------------- регистрация команд factory

def register(sp):
    """Вешает подпарсер `etalon` и его подкоманды (вызывает Claude из factory.py)."""
    p = sp.add_parser('etalon',
                      help='копия образца статики по эталону Max: замер, промпт, основа, '
                           'рендер, сверка, одобрение (без денег, кроме gen)')
    p.add_argument('--state', default='', help='папка состояния (по умолчанию state)')
    actions = p.add_subparsers(dest='etalon_action', required=True)

    def add_state(q):
        q.add_argument('--state', default='', help='папка состояния')

    q = actions.add_parser('new', help='копировать образец, замерить, сделать guide и шаблон')
    q.add_argument('id', help='идентификатор эталона')
    q.add_argument('--image', required=True, help='путь к файлу образца')
    q.add_argument('--source', required=True, help='откуда взят образец')
    q.add_argument('--note', default='', help='человеческая заметка')
    add_state(q)
    q.set_defaults(fn=cmd_new)

    q = actions.add_parser('base', help='запомнить промпт основы (форма кадра и запрет текста дописываются)')
    q.add_argument('id', help='имя образца')
    q.add_argument('--name', required=True, help='имя основы, например SP')
    q.add_argument('--name2', action='append', default=[], help='ещё имя основы с тем же файлом промпта')
    q.add_argument('--file', required=True, help='файл с промптом')
    add_state(q)
    q.set_defaults(fn=cmd_base)

    q = actions.add_parser('base-batch', help='партия основ по подписке: все основы без картинки')
    q.add_argument('id', help='имя образца')
    q.add_argument('--batch-id', required=True, help='вид BS-20261104-01')
    q.add_argument('--reviewer', required=True, help='кто утверждает копирайт (обычно max)')
    q.add_argument('--evidence', required=True, help='основание утверждения')
    add_state(q)
    q.set_defaults(fn=cmd_base_batch)

    q = actions.add_parser('base-link', help='связать готовые картинки партии с основами')
    q.add_argument('id', help='имя образца')
    q.add_argument('--batch', required=True, help='папка партии out/<batch-id> или её id')
    add_state(q)
    q.set_defaults(fn=cmd_base_link)

    q = actions.add_parser('base-ref', help='основа ссылается на другую основу: один герой на серию')
    q.add_argument('id', help='имя образца')
    q.add_argument('--name', required=True, help='имя основы, которую связываем')
    q.add_argument('--ref', required=True, help='имя основы-образца (герой оттуда)')
    add_state(q)
    q.add_argument('--role', default='style', choices=['style', 'layout', 'identity'], help='style для кота и предмета, identity только для человека по решению человека')
    q.add_argument('--reviewer', default=None, help='для identity: max или human')
    q.add_argument('--evidence', default='', help='для identity: слова этого человека')
    q.set_defaults(fn=cmd_base_ref)

    q = actions.add_parser('base-scene', help='промпт основы по сцене карточки смысла: дешёвая модель держит кадр шаблона, завод проверяет и сохраняет (около $0,001)')
    q.add_argument('id', help='имя образца')
    q.add_argument('--direction', required=True, choices=list(DIRECTIONS), help='код направления')
    q.add_argument('--meaning', required=True, help='карточка смысла с этим направлением')
    q.add_argument('--name', default='', help='имя основы (по умолчанию код направления)')
    q.add_argument('--model', default=SCENE_MODEL, help='модель OpenRouter')
    q.add_argument('--max-cost', type=float, default=0.02, help='лимит расхода, $')
    q.add_argument('--dry', action='store_true', help='только показать, основу не сохранять')
    add_state(q)
    q.set_defaults(fn=cmd_base_scene)

    q = actions.add_parser('fill', help='разложить строки карточки смысла по слотам шаблона (дешёвая модель, около $0,001) и проверить, что вред и PersProtect дошли до картинки')
    q.add_argument('id', help='имя образца')
    q.add_argument('--direction', required=True, choices=list(DIRECTIONS), help='код направления')
    q.add_argument('--meaning', required=True, help='карточка смысла с этим направлением')
    q.add_argument('--model', default=FILL_MODEL, help='модель OpenRouter')
    q.add_argument('--max-cost', type=float, default=0.02, help='лимит расхода, $')
    q.add_argument('--dry', action='store_true', help='только показать, copy.json не трогать')
    add_state(q)
    q.set_defaults(fn=cmd_fill)

    q = actions.add_parser('render', help='собрать направление: подстановка, замер в браузере, проверки')
    q.add_argument('id', help='имя образца')
    q.add_argument('--direction', required=True, choices=list(DIRECTIONS) + ['all'],
                   help='код направления или all (только после approve)')
    q.add_argument('--dump-dom', action='store_true', help='напечатать результаты замера (<title>)')
    q.add_argument('--meaning', default='', help='карточка смысла со ссылками на досье; для --direction all ещё и одобренная человеком')
    q.add_argument('--no-meaning', default='', help='обойти разбор смысла: причина, пишется в журнал образца')
    add_state(q)
    q.set_defaults(fn=cmd_render)

    q = actions.add_parser('compare', help='сверка рядом с образцом: числа и картинка')
    q.add_argument('id', help='имя образца')
    q.add_argument('--direction', required=True, choices=list(DIRECTIONS), help='код направления')
    add_state(q)
    q.set_defaults(fn=cmd_compare)

    q = actions.add_parser('approve', help='одобрить одно направление после сверки')
    q.add_argument('id', help='имя образца')
    q.add_argument('--by', required=True, choices=['claude', 'max'], help='кто одобрил: claude или max')
    q.add_argument('--evidence', required=True, help='слова Max/Claude, не короче 15 символов')
    q.add_argument('--note', default='', help='заметка к одобрению')
    q.add_argument('--meaning', default='', help='карточка смысла, одобренная человеком')
    q.add_argument('--no-meaning', default='', help='обойти разбор смысла: причина, пишется в журнал образца')
    add_state(q)
    q.set_defaults(fn=cmd_approve)

    q = actions.add_parser('board', help='лист всех готовых направлений + образец')
    q.add_argument('id', help='имя образца')
    add_state(q)
    q.set_defaults(fn=cmd_board)

    q = actions.add_parser('variety', help='попарно похожесть направлений и близнецы')
    q.add_argument('id', help='имя образца')
    add_state(q)
    q.set_defaults(fn=cmd_variety)

    import etalon_extra
    etalon_extra.register_extra(actions, add_state)

    q = actions.add_parser('status', help='этап эталона и следующий шаг')
    q.add_argument('id', help='имя образца')
    q.add_argument('--json', action='store_true', help='вывод в JSON')
    add_state(q)
    q.set_defaults(fn=cmd_status)

    q = actions.add_parser('show', help='показать замер: блоки, плоские области, зоны под текст')
    q.add_argument('id', help='имя образца')
    add_state(q)
    q.set_defaults(fn=cmd_show)

    q = actions.add_parser('list', help='список эталонов с этапами')
    q.add_argument('--json', action='store_true', help='вывод в JSON')
    add_state(q)
    q.set_defaults(fn=cmd_list)
    return p