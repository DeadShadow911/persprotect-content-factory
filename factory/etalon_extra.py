# -*- coding: utf-8 -*-
"""BRIEF-56G: свежие образцы для копии и оживление готовой статики.

Папка — копия `factory/`. Никакого PIL на верхнем уровне; картинки читаются через struct/zlib.
"""
from __future__ import annotations

import hashlib
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


# ---------------------------------------------------------------------------
# helpers — PNG без PIL
# ---------------------------------------------------------------------------

def _png_ihdr(path):
    """Возвращает (width, height) из IHDR PNG-файла без PIL."""
    data = Path(path).read_bytes()
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('Not a PNG file')
    pos = 8
    while pos + 8 <= len(data):
        length = struct.unpack('>I', data[pos:pos + 4])[0]
        tag = data[pos + 4:pos + 8]
        if tag == b'IHDR':
            if length < 8:
                raise ValueError('Corrupted IHDR')
            w, h = struct.unpack('>II', data[pos + 8:pos + 16])
            return w, h
        pos += 12 + length
    raise ValueError('No IHDR chunk found')


def _sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ---------------------------------------------------------------------------
# 1.  Какие образцы ещё не копировали
# ---------------------------------------------------------------------------

def used_samples(state) -> dict:
    """Читает state/etalon/*/etalon.json и state/vcopy/*/plan.json.

    Возвращает dict(ids=set(...), sources=[...]).
    В ids попадают: значение после 'adradar:' в поле source у etalon.json
    (до первого пробела), а также card/asset id у плана vcopy (поля 'card', 'asset_id').
    """
    state = Path(state)
    ids = set()
    sources = []

    # etalon
    etalon_dir = state / 'etalon'
    if etalon_dir.is_dir():
        for folder in sorted(etalon_dir.iterdir()):
            if not folder.is_dir():
                continue
            ej = folder / 'etalon.json'
            if not ej.is_file():
                continue
            try:
                data = json.loads(ej.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                continue
            src = str(data.get('source', ''))
            sources.append(src)
            m = re.search(r'adradar:(\S+)', src)
            if m:
                ids.add(m.group(1))

    # vcopy
    vcopy_dir = state / 'vcopy'
    if vcopy_dir.is_dir():
        for folder in sorted(vcopy_dir.iterdir()):
            if not folder.is_dir():
                continue
            pj = folder / 'plan.json'
            if not pj.is_file():
                continue
            try:
                plan = json.loads(pj.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                continue
            card = plan.get('card')
            if card is not None:
                ids.add(str(card))
            asset_id = plan.get('asset_id')
            if asset_id is not None:
                ids.add(str(asset_id))

    return dict(ids=ids, sources=sources)


def fresh_rows(rows, used, *, min_days=14) -> list:
    """Строки базы, которых ещё не брали.

    id не в used['ids'], days >= min_days (None не проходит),
    есть файл still (для видео — файл video).
    """
    if not isinstance(used, dict):
        used = dict(ids=set())
    used_ids = used.get('ids', set())

    out = []
    for row in rows:
        rid = str(row.get('id', ''))
        if rid in used_ids:
            continue
        days = row.get('days')
        if days is None or days < min_days:
            continue
        media = row.get('media', 'image')
        still = row.get('still')
        video = row.get('video')
        if media == 'video':
            if not (video and Path(str(video)).is_file()):
                continue
        else:
            if not (still and Path(str(still)).is_file()):
                continue
        out.append(row)
    return out


def trends(state, *, media='image', limit=12, min_days=14,
           direction=None, niches='all', per_brand=1, per_format=2,
           rows=None, root=None) -> list:
    """Свежие образцы для копии с ранжированием.

    rows по умолчанию reference_find.adradar_rows(root=root).
    Дальше apply_filters, потом fresh_rows, потом pick.
    Живые выше.
    """
    if rows is None:
        from reference_find import adradar_rows
        rows = adradar_rows(root=root)

    from reference_find import apply_filters, pick

    # apply_filters бросает ValueError на неизвестные значения — пропускаем наверх
    rows = apply_filters(rows, media=media, direction=direction, niches=niches)
    used = used_samples(state)
    rows = fresh_rows(rows, used, min_days=min_days)

    # Живые выше, и разнообразие обязательно: без него список забивает один бренд.
    chosen = pick([r for r in rows if r.get('live')], limit=limit, per_brand=per_brand, per_format=per_format)
    if len(chosen) >= limit:
        return chosen
    fill = pick([r for r in rows if not r.get('live')], limit=limit - len(chosen),
                per_brand=per_brand, per_format=per_format)
    return chosen + fill


# ---------------------------------------------------------------------------
# 2.  Взять образец в работу
# ---------------------------------------------------------------------------

def take(state, row_id, new_id, *, rows=None, root=None, ocr=None) -> dict:
    """Находит строку по id среди rows (или adradar_rows).

    Нет строки или нет still -> ValueError.
    Вызывает etalon.new(new_id, state, row['still'], source_line, ocr=ocr).
    """
    if rows is None:
        from reference_find import adradar_rows
        rows = adradar_rows(root=root)

    found = None
    for r in rows:
        if str(r.get('id')) == str(row_id):
            found = r
            break
    if found is None:
        raise ValueError(f'строка с id {row_id!r} не найдена')

    still = found.get('still')
    if not still or not Path(still).is_file():
        raise ValueError(f'нет файла still для {row_id!r}')

    source_line = (
        f"adradar:{found['id']} {found.get('brand')} {found.get('days')} дн."
    )
    import etalon
    return etalon.new(new_id, state, still, source_line, ocr=ocr)


# ---------------------------------------------------------------------------
# 3.  Оживить готовую статику
# ---------------------------------------------------------------------------

def animate_spec(png, *, profile='push', amount=4, seconds=15,
                 fps=30, anchor=(0.5, 0.5), evidence, approved_by) -> dict:
    """Готовый spec для tixu_zoom.

    png — файл статики. Размеры читаются из PNG (IHDR, без PIL);
    нечётный размер -> ValueError.
    """
    png = Path(png)
    if not png.is_file():
        raise ValueError(f'нет файла: {png}')
    w, h = _png_ihdr(png)
    if w % 2 or h % 2:
        raise ValueError(f'нечётный размер: {w}x{h}')

    prototype = approved_by not in ('max', 'human')
    abs_path = str(png.resolve())
    sha = _sha256(png)

    from creative_control import tixu_zoom

    spec = {
        'media_type': 'living_static',
        'creative_family': 'static_zoom_music',
        'rendering_route': tixu_zoom.ROUTE,
        'image_source': 'import_approved_static',
        'local_route_approval': evidence,
        'prototype_fixture': prototype,
        'static_source': {
            'path': abs_path,
            'sha256': sha,
            'approved': True,
            'approval_evidence': evidence,
            'copy_review_evidence': evidence,
            'crop_review_evidence': 'кадр не обрезается: зум по всей картинке',
        },
        'zoom': {
            'profile': profile,
            'amount_percent': amount,
            'anchor_x': anchor[0],
            'anchor_y': anchor[1],
            'whole_frame': True,
            'fps': fps,
            'width': w,
            'height': h,
            'duration_s': seconds,
            'approved': True,
            'approval_evidence': evidence,
        },
        'music': {
            'mode': 'none',
            'approved': True,
            'approval_evidence': evidence,
        },
    }
    return spec


def animate(state, id_, direction, *, profile='push', amount=4,
            seconds=15, evidence, approved_by='claude',
            renderer=None) -> dict:
    """Оживление готовой статики.

    Файл state/etalon/<id>/out/<direction>.png должен быть, рядом
    <direction>.json с ok=True (иначе ValueError).
    Папка state/etalon/<id>/anim/<direction>-<NN>: следующий свободный номер 01, 02...
    """
    state = Path(state)
    folder = state / 'etalon' / id_
    out_dir = folder / 'out'
    png = out_dir / f'{direction}.png'
    meta_path = out_dir / f'{direction}.json'

    if not png.is_file():
        raise ValueError(f'нет файла {png}')
    if not meta_path.is_file():
        raise ValueError(
            'сначала etalon render: проверки не зелёные'
        )
    try:
        meta = json.loads(meta_path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        meta = {}
    if not meta.get('ok'):
        raise ValueError('сначала etalon render: проверки не зелёные')

    # следующий свободный номер
    anim_dir = folder / 'anim'
    anim_dir.mkdir(parents=True, exist_ok=True)
    n = 1
    while True:
        out_name = f'{direction}-{n:02d}'
        out_path = anim_dir / out_name
        if not out_path.exists():
            break
        n += 1
    out_path.mkdir(parents=True, exist_ok=True)

    spec = animate_spec(
        str(png), profile=profile, amount=amount,
        seconds=seconds, evidence=evidence, approved_by=approved_by,
    )

    prototype = approved_by not in ('max', 'human')

    if renderer is None:
        from creative_control import tixu_zoom
        renderer = tixu_zoom.render

    manifest = renderer(
        spec, out_path, confirm_local=True, prototype=prototype,
    )
    ad_ready = not prototype

    return dict(out=str(out_path), manifest=manifest, ad_ready=ad_ready)


# ---------------------------------------------------------------------------
# 4.  Команды (CLI-обработчики для register_extra)
# ---------------------------------------------------------------------------

def base_cut(state, id_, name, *, threshold=238) -> dict:
    """Вырез белого фона основы: заливка от краёв, белая рубашка внутри человека цела."""
    from collections import deque

    import etalon
    from PIL import Image, ImageChops, ImageFilter
    folder = etalon._folder(state, id_)
    bases = etalon._load_json(folder / 'bases.json', {}) or {}
    rec = bases.get(name)
    if not rec or not rec.get('file'):
        raise ValueError(f'у основы {name} нет картинки: etalon base-link')
    src = Path(rec.get('source_file') or rec['file'])
    if not src.is_absolute():
        src = folder / src
    img = Image.open(src).convert('RGB')
    w, h = img.size
    pixels = img.convert('L').point(lambda v: 255 if v >= threshold else 0).load()
    seen = bytearray(w * h)
    queue = deque()
    for x in range(w):
        for y in (0, h - 1):
            if pixels[x, y] and not seen[y * w + x]:
                seen[y * w + x] = 1
                queue.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if pixels[x, y] and not seen[y * w + x]:
                seen[y * w + x] = 1
                queue.append((x, y))
    while queue:
        x, y = queue.popleft()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h and pixels[nx, ny] and not seen[ny * w + nx]:
                seen[ny * w + nx] = 1
                queue.append((nx, ny))
    if not any(seen):
        raise ValueError('у краёв основы нет белого фона: вырезать нечего')
    background = Image.frombytes('L', (w, h), bytes(255 if v else 0 for v in seen))
    alpha = ImageChops.invert(background.filter(ImageFilter.MaxFilter(3))).filter(ImageFilter.GaussianBlur(1.2))
    out = img.convert('RGBA')
    out.putalpha(alpha)
    dest = folder / f'base_cut_{name}.png'
    out.save(dest)
    rec['source_file'] = str(src)
    rec['file'] = str(dest.resolve())
    etalon._write_json(folder / 'bases.json', bases)
    return dict(file=str(dest), size=[w, h])


def cmd_base_cut(a):
    try:
        res = base_cut(_state(a), a.id, a.name)
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 3
    print(f"Вырезан фон: {res['file']}")
    return 0


def _state(a):
    """Из argparse.Namespace получает Path state."""
    from etalon import _state as etalon_state
    return etalon_state(a)


def cmd_trends(a):
    state = str(_state(a))
    kwargs = dict(
        media=getattr(a, 'media', 'image'),
        limit=getattr(a, 'limit', 12),
        min_days=getattr(a, 'min_days', 14),
        direction=getattr(a, 'direction', None),
        niches=getattr(a, 'niches', 'all'),
    )
    try:
        result = trends(state, **kwargs)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 3

    if getattr(a, 'json', False):
        rows_out = []
        for r in result:
            rows_out.append(dict(
                id=r.get('id'), brand=r.get('brand'),
                days=r.get('days'), copies=r.get('copies'),
                formats=r.get('formats'), still=r.get('still'),
            ))
        print(json.dumps(rows_out, ensure_ascii=False, indent=1))
        return 0

    for r in result:
        fmts = ', '.join(r.get('formats_ru') or [])
        print(f"{r.get('id')}  {r.get('brand')}  "
              f"{r.get('days')} дн.  копий: {r.get('copies')}  "
              f"форматы: {fmts}")

    sheet = getattr(a, 'sheet', None)
    if sheet:
        from reference_find import sheet_html
        html = sheet_html(result, title='Свежие образцы для копии')
        Path(sheet).write_text(html, encoding='utf-8')
        print(f'HTML: {sheet}')
    return 0


def cmd_take(a):
    state = str(_state(a))
    try:
        result = take(
            state, a.row_id, a.new_id,
            root=getattr(a, 'root', None),
            ocr=getattr(a, 'ocr', None),
        )
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 3
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


def cmd_animate(a):
    state = str(_state(a))
    try:
        result = animate(
            state, a.id, a.direction,
            profile=getattr(a, 'profile', 'push'),
            amount=getattr(a, 'amount', 4),
            seconds=getattr(a, 'seconds', 15),
            evidence=a.evidence,
            approved_by=getattr(a, 'by', 'claude'),
        )
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 3
    print(f"out: {result['out']}")
    print(f"ad_ready: {result['ad_ready']}")
    print(json.dumps(result['manifest'], ensure_ascii=False, indent=1))
    return 0


def register_extra(actions, add_state):
    """Добавляет к подпарсеру etalon действия trends, take, animate.

    Форма: actions.add_parser('trends', help=...), set_defaults(fn=...).
    Смотри, как устроен etalon.register.
    """
    q = actions.add_parser('base-cut', help='вырезать белый фон основы, например человека для двух половин кадра')
    q.add_argument('id', help='имя образца')
    q.add_argument('--name', required=True, help='имя основы')
    add_state(q)
    q.set_defaults(fn=cmd_base_cut)

    q = actions.add_parser('trends', help='свежие образцы для копии')
    q.add_argument('--media', default='image', choices=['image', 'video'], help='картинки или ролики')
    q.add_argument('--limit', type=int, default=12, help='сколько образцов показать')
    q.add_argument('--min-days', type=int, default=14, dest='min_days', help='держится в показах не меньше стольких дней')
    q.add_argument('--direction', default=None, help='только это Направление')
    q.add_argument('--niches', default='all', choices=['ours', 'other', 'all'], help='наша ниша, другие или все')
    q.add_argument('--sheet', default=None, help='путь к HTML-файлу')
    q.add_argument('--json', action='store_true', help='вывод JSON')
    add_state(q)
    q.set_defaults(fn=cmd_trends)

    q = actions.add_parser('take', help='взять образец в работу')
    q.add_argument('row_id', help='id строки в базе')
    q.add_argument('--as', dest='new_id', required=True,
                   help='идентификатор эталона')
    add_state(q)
    q.set_defaults(fn=cmd_take)

    q = actions.add_parser(
        'animate',
        help='оживить готовую статику: плавный зум по всей картинке',
    )
    q.add_argument('id', help='имя образца')
    q.add_argument('--direction', required=True, help='код направления')
    q.add_argument('--evidence', required=True, help='основание')
    q.add_argument('--by', default='claude',
                   choices=['claude', 'max', 'human'], help='кто одобрил: claude даёт пробный файл, max или human рабочий')
    q.add_argument('--profile', default='push', choices=['push', 'breathe'], help='наезд или дыхание')
    q.add_argument('--amount', type=int, default=4, help='сила зума в процентах, от 1 до 8')
    q.add_argument('--seconds', type=float, default=15, help='длина ролика в секундах')
    add_state(q)
    q.set_defaults(fn=cmd_animate)