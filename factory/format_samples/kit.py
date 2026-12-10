"""Сборка по образцу: страница в браузере, панели по цвету, текст точный. Размер кадра как у образца."""
import pathlib as _p
FS_ROOT = _p.Path(__file__).resolve().parent
import html, json, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(FS_ROOT.parent / 'vendor'))
from PIL import Image, ImageChops, ImageFilter
ROOT = Path(str(FS_ROOT))
OUT = FS_ROOT / 'out'
OUT.mkdir(parents=True, exist_ok=True)
BASES = ROOT / 'gen/out/BS-20261103-05'
CHROME = r'C:\Program Files\Google\Chrome\Application\chrome.exe'
FONTS = ('Inter:wght@400;500;600;700;800', 'Source+Serif+4:opsz,wght@60,400;60,700', 'Newsreader:opsz,wght@60,400', 'IBM+Plex+Mono:wght@500', 'Barlow+Condensed:wght@500;600;700', 'Anton', 'Permanent+Marker', 'Caveat:wght@700', 'Amatic+SC:wght@700', 'Patrick+Hand', 'Press+Start+2P', 'Silkscreen:wght@700', 'Nunito:wght@700;800', 'Montserrat:wght@500;700')
FONT = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?' + '&'.join('family=' + f for f in FONTS) + '&display=swap">'
e = html.escape


def base(name):
    items = json.loads((BASES / 'batch.json').read_text(encoding='utf-8'))['items']
    it = next(i for i in items if i['scene_source'] == 'base:' + name)
    return BASES / 'img' / (it['id'] + '.png')


def shot(name, body, w, h, css=''):
    f = OUT / f'{name}.html'
    f.write_text(f'<!doctype html><meta charset="utf-8">{FONT}<style>*{{box-sizing:border-box;margin:0;padding:0}}html,body{{width:{w}px;height:{h}px;overflow:hidden}}{css}</style>{body}', encoding='utf-8')
    png = OUT / f'{name}.png'
    subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=1', f'--window-size={w},{h}', '--virtual-time-budget=7000', '--allow-file-access-from-files', f'--screenshot={png}', f.as_uri()], capture_output=True, timeout=120)
    return png


def key_mask(img, color, tol=70):
    """Точная маска панели: все три канала близки к чистому цвету."""
    px = img.convert('RGB')
    r, g, b = ImageChops.difference(px, Image.new('RGB', px.size, color)).split()
    worst = ImageChops.lighter(ImageChops.lighter(r, g), b)
    return worst.point(lambda v: 255 if v < tol else 0)


def component(mask):
    """Самое большое связное пятно на уменьшенной копии: случайные точки цвета не считаются панелью."""
    small = mask.copy()
    small.thumbnail((420, 420), Image.NEAREST)
    w, h = small.size
    data = small.load()
    seen = set()
    best = []
    for y in range(h):
        for x in range(w):
            if data[x, y] > 128 and (x, y) not in seen:
                stack = [(x, y)]
                seen.add((x, y))
                cur = []
                while stack:
                    cx, cy = stack.pop()
                    cur.append((cx, cy))
                    for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                        if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in seen and data[nx, ny] > 128:
                            seen.add((nx, ny))
                            stack.append((nx, ny))
                if len(cur) > len(best):
                    best = cur
    out = Image.new('L', (w, h), 0)
    o = out.load()
    for p in best:
        o[p] = 255
    return best, out, mask.size[0] / w


def convex_hull(points):
    """Выпуклая оболочка: вогнутые места (вырез камеры, палец поверх экрана) в неё не попадают."""
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def half(seq):
        out = []
        for p in seq:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]
    return half(pts) + half(reversed(pts))


def quad_of(points, sx):
    """Углы панели [tl, tr, br, bl]. Стороны берутся по длинным рёбрам выпуклой оболочки, поэтому вырез камеры и пальцы не наклоняют экран относительно корпуса."""
    import math
    hull = convex_hull(points)
    best = None
    for a10 in range(-450, 451, 10):
        c, n = math.cos(math.radians(a10 / 10)), math.sin(math.radians(a10 / 10))
        us = [x * c + y * n for x, y in hull]
        vs = [-x * n + y * c for x, y in hull]
        area = (max(us) - min(us)) * (max(vs) - min(vs))
        if best is None or area < best[0]:
            best = (area, c, n, min(us), max(us), min(vs), max(vs))
    _, c, n, u0, u1, v0, v1 = best
    width, height = max(1, u1 - u0), max(1, v1 - v0)
    sides = dict(t=[], r=[], b=[], l=[])
    for i, (x, y) in enumerate(hull):
        x2, y2 = hull[(i + 1) % len(hull)]
        ua, va = x * c + y * n, -x * n + y * c
        ub, vb = x2 * c + y2 * n, -x2 * n + y2 * c
        du, dv = ub - ua, vb - va
        length = math.hypot(du, dv)
        if not length:
            continue
        mu, mv = (ua + ub) / 2, (va + vb) / 2
        d = dict(t=abs(mv - v0), b=abs(mv - v1), l=abs(mu - u0), r=abs(mu - u1))
        side = min(d, key=d.get)
        run, off, size = (abs(du), abs(dv), width) if side in 'tb' else (abs(dv), abs(du), height)
        # короткие рёбра скруглённого угла и косые срезы стороной не считаются
        if length >= .04 * size and off <= run * .36:
            sides[side].append((x, y, x2, y2, length))

    def line(edges, fallback):
        if not edges:
            return fallback
        w = sum(e[4] for e in edges)
        mx = sum((e[0] + e[2]) / 2 * e[4] for e in edges) / w
        my = sum((e[1] + e[3]) / 2 * e[4] for e in edges) / w
        sxx = syy = sxy = 0.0
        for x, y, x2, y2, length in edges:
            for px, py in ((x, y), (x2, y2)):
                sxx += length * (px - mx) ** 2
                syy += length * (py - my) ** 2
                sxy += length * (px - mx) * (py - my)
        ang = .5 * math.atan2(2 * sxy, sxx - syy)
        nx, ny = -math.sin(ang), math.cos(ang)
        return nx, ny, nx * mx + ny * my

    def cross(a, b):
        det = a[0] * b[1] - a[1] * b[0]
        return ((a[2] * b[1] - a[1] * b[2]) / det, (a[0] * b[2] - a[2] * b[0]) / det)

    L = dict(t=line(sides['t'], (-n, c, v0)), b=line(sides['b'], (-n, c, v1)), l=line(sides['l'], (c, n, u0)), r=line(sides['r'], (c, n, u1)))
    q = [cross(L['t'], L['l']), cross(L['t'], L['r']), cross(L['b'], L['r']), cross(L['b'], L['l'])]
    return [(p[0] * sx, p[1] * sx) for p in q]


def persp(src_size, dst):
    """Коэффициенты PIL: точка результата -> точка панели."""
    W, H = src_size
    srcp = [(0, 0), (W, 0), (W, H), (0, H)]
    a, b = [], []
    for (x, y), (u, v) in zip(dst, srcp):
        a.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.append(u)
        a.append([0, 0, 0, x, y, 1, -v * x, -v * y]); b.append(v)
    m = [r + [c] for r, c in zip(a, b)]
    n = 8
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(m[r][i]))
        m[i], m[p] = m[p], m[i]
        for r in range(n):
            if r != i:
                f = m[r][i] / m[i][i]
                m[r] = [x - f * y for x, y in zip(m[r], m[i])]
    return [m[i][n] / m[i][i] for i in range(n)]


def quad_metrics(q):
    """q = 4 угла [tl, tr, br, bl]. Возвращает dict(rotation=<средний наклон в градусах со знаком>, worst_edge=<наибольший по модулю наклон одной стороны>, keystone=<max(верх/низ, низ/верх, лево/право, право/лево)>)."""
    import math

    def length(p1, p2):
        return math.hypot(p2[0] - p1[0], p2[1] - p1[1])

    # Все углы — от горизонтали. Левую/правую сторону переводим в отклонения от вертикали.
    top_h = math.degrees(math.atan2(q[1][1] - q[0][1], q[1][0] - q[0][0]))
    bottom_h = math.degrees(math.atan2(q[2][1] - q[3][1], q[2][0] - q[3][0]))
    left_h = math.degrees(math.atan2(q[3][1] - q[0][1], q[3][0] - q[0][0]))
    right_h = math.degrees(math.atan2(q[2][1] - q[1][1], q[2][0] - q[1][0]))
    # Отклонение от вертикали: отнять 90°
    left_from_vert = left_h - 90.0
    right_from_vert = right_h - 90.0
    rotation = (top_h + bottom_h + left_from_vert + right_from_vert) / 4.0
    worst_edge = max(abs(top_h), abs(bottom_h), abs(left_from_vert), abs(right_from_vert))
    top_len = length(q[0], q[1])
    bottom_len = length(q[3], q[2])
    left_len = length(q[0], q[3])
    right_len = length(q[1], q[2])
    keystone = 1.0
    if min(top_len, bottom_len, left_len, right_len) > 0:
        keystone = max(top_len / bottom_len, bottom_len / top_len,
                       left_len / right_len, right_len / left_len)
    return dict(rotation=round(rotation, 2), worst_edge=round(worst_edge, 2),
                keystone=round(keystone, 3))


def panel_quad(base_img, color):
    """Те же шаги, что в начале panel(): key_mask -> component -> quad_of. Возвращает q."""
    im = base_img.convert('RGB')
    strict = key_mask(im, color)
    pts, comp, sx = component(strict)
    q = quad_of(pts, sx)
    return q


def panel(base_img, color, name, body, css='', W=1000, despill=False, poly=False):
    """Текст ложится на панель чистого цвета. Размер страницы берётся от самой панели, поэтому буквы не тянутся. Что перекрывает цвет (пальцы), остаётся сверху."""
    im = base_img.convert('RGB')
    strict = key_mask(im, color)
    pts, comp, sx = component(strict)
    q = quad_of(pts, sx)
    dist = lambda a, b: ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** .5
    aw = (dist(q[0], q[1]) + dist(q[3], q[2])) / 2
    ah = (dist(q[0], q[3]) + dist(q[1], q[2])) / 2
    Hp = int(W * ah / aw)
    fitjs = '<script>document.fonts.ready.then(()=>{const w=document.getElementById("w"),H=' + str(Hp) + ',W=' + str(W) + ';const s=Math.min(1,H/w.scrollHeight,W/w.scrollWidth);if(s<1){w.style.transform="scale("+s+")";w.style.transformOrigin="50% 0";}});</script>'
    png = shot(name, '<div id="w" style="width:100%">' + body + '</div>' + fitjs, W, Hp, css + f':root{{--panel-h:{Hp}px}}')
    p = Image.open(png).convert('RGB')
    warped = p.transform(im.size, Image.PERSPECTIVE, persp(p.size, q), Image.BICUBIC, fillcolor=p.getpixel((3, 3)))
    big = comp.resize(im.size, Image.NEAREST).filter(ImageFilter.MaxFilter(25 if poly else 13))
    mask = ImageChops.darker(strict.filter(ImageFilter.MaxFilter(9)), big).filter(ImageFilter.GaussianBlur(1))
    if poly:
        from PIL import ImageDraw
        mask = Image.new('L', im.size, 0)
        cx = sum(p[0] for p in q) / 4; cy = sum(p[1] for p in q) / 4
        ImageDraw.Draw(mask).polygon([(p[0] + (p[0] - cx) * .02, p[1] + (p[1] - cy) * .02) for p in q], fill=255)
        mask = ImageChops.lighter(mask, ImageChops.darker(key_mask(im, color, 175).filter(ImageFilter.MaxFilter(11)), big)).filter(ImageFilter.GaussianBlur(1))
    im.paste(warped, (0, 0), mask)
    if despill:
        r, g, b = im.split()
        spill = ImageChops.darker(ImageChops.subtract(r, g).point(lambda v: 255 if v > 10 else 0), ImageChops.subtract(ImageChops.add(b, Image.new('L', b.size, 6)), g).point(lambda v: 255 if v > 0 else 0)).filter(ImageFilter.GaussianBlur(3))
        gray = Image.merge('RGB', [im.convert('L')] * 3)
        keep = ImageChops.subtract(spill, big)
        im.paste(gray, (0, 0), keep)
    return im


def fit(base_path, w, h, focus=(.5, .5)):
    """Основа в размер кадра образца: обрезка без искажений."""
    a = Image.open(base_path).convert('RGB')
    s = max(w / a.size[0], h / a.size[1])
    a = a.resize((round(a.size[0] * s), round(a.size[1] * s)), Image.LANCZOS)
    x = int((a.size[0] - w) * focus[0]); y = int((a.size[1] - h) * focus[1])
    return a.crop((x, y, x + w, y + h))


def card_html(scale=1.0):
    """Первый экран нашего квиза: тот же Case file, что видит человек."""
    s = scale
    return (f'<div style="background:#fff;border-radius:{18*s}px;padding:{26*s}px {24*s}px;font-family:Inter,sans-serif;color:#111">'
            f'<div style="font:700 {38*s}px/{46*s}px Inter;margin-bottom:{18*s}px">Case file</div>'
            f'<div style="display:flex;justify-content:space-between;align-items:center;border:{2*s}px solid #e6e6e6;border-radius:{12*s}px;padding:{13*s}px {16*s}px;margin-bottom:{12*s}px;font:500 {28*s}px Inter">Email<span style="background:#d9281e;color:#fff;border-radius:{7*s}px;padding:{4*s}px {12*s}px;font:600 {24*s}px Inter">Found</span></div>'
            f'<div style="display:flex;justify-content:space-between;align-items:center;border:{2*s}px solid #e6e6e6;border-radius:{12*s}px;padding:{13*s}px {16*s}px;font:500 {28*s}px Inter">Password<span style="background:#d9281e;color:#fff;border-radius:{7*s}px;padding:{4*s}px {12*s}px;font:600 {24*s}px Inter">Leaked</span></div></div>')


def quiz_html(scale=1.0):
    """Экран как в нашем квизе: карточка и первый вопрос. Экран телефона заполнен, как настоящий."""
    q = scale
    return (card_html(q) + f'<div style="margin-top:{44*q}px;font:700 {46*q}px/{56*q}px Inter,sans-serif;color:#111;text-align:center">Ever get suspicious calls or texts?</div>'
            f'<div style="margin-top:{30*q}px;background:#1786f7;color:#fff;border-radius:{18*q}px;font:600 {40*q}px/{96*q}px Inter,sans-serif;text-align:center">Yes</div>'
            f'<div style="margin-top:{16*q}px;background:#fff;border:{3*q}px solid #cfd4dc;color:#111;border-radius:{18*q}px;font:600 {40*q}px/{92*q}px Inter,sans-serif;text-align:center">No</div>')
