# -*- coding: utf-8 -*-
"""BRIEF-56H: копия ролика «текст на видео» без кредитов.

Образец (ClarityCheck, 111 дней, 9 копий): 7 секунд один кадр с лёгким движением и
абзац текста посередине, потом 3 секунды конечная заставка: логотип и кнопка.
Звука по смыслу нет. Делаем такой же ролик локально: кадр рисует подписка, буквы
рисует браузер поверх, кадр медленно приближается, текст стоит на месте.

Внешние шаги (Chrome, ffmpeg, OCR) подставляются параметрами shot/run/frame/ocr/probe,
поэтому без сети и без настоящих ffmpeg/Chrome ролик собирается и проверяется в тестах.
"""
from __future__ import annotations

import html
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from anim_compile import file_hash
from core import read_json, write_json

HERE = Path(__file__).resolve().parent

MAX_TEXT = 320
FONT_MAX = 120
X_FADE = 0.3
SILENCE = 'anullsrc=channel_layout=stereo:sample_rate=48000'   # тишина aac 48 кГц


def _near_int(value):
    return abs(value - round(value)) < 1e-9


def _num(value):
    """Число для ffmpeg: целое без десятичной точки, дробное компактно."""
    value = float(value)
    return str(int(value)) if value.is_integer() else f'{value:.6g}'


# ---------------------------------------------------------------------------
# валидация спецификации
# ---------------------------------------------------------------------------

def validate_spec(spec):
    """Проверки spec.json; пустой список — годится. Ошибки — по-русски."""
    errors = []
    if not isinstance(spec, dict):
        return ['спецификация не объект JSON']

    size = spec.get('size')
    w = h = None
    if not isinstance(size, (list, tuple)) or len(size) != 2:
        errors.append('size: ожидается [ширина, высота]')
    else:
        for label, v in (('ширина', size[0]), ('высота', size[1])):
            if type(v) not in (int, float):
                errors.append(f'size: {label} не число: {v!r}')
                continue
            if not _near_int(v):
                errors.append(f'size: {label} не целая: {v!r}')
                continue
            v = int(v)
            if v % 2:
                errors.append(f'size: {label} нечётная: {v}')
            if not 360 <= v <= 2160:
                errors.append(f'size: {label} вне 360..2160: {v}')
        if type(size[0]) in (int, float) and type(size[1]) in (int, float):
            w, h = int(size[0]), int(size[1])

    fps = spec.get('fps')
    main_seconds = spec.get('main_seconds')
    end_seconds = spec.get('end_seconds')
    for label, v, lo, hi in (('fps', fps, 24, 60),
                             ('main_seconds', main_seconds, 3, 30),
                             ('end_seconds', end_seconds, 0, 6)):
        if type(v) not in (int, float):
            errors.append(f'{label} не число: {v!r}')
        elif not lo <= v <= hi:
            errors.append(f'{label} вне {lo}..{hi}: {v}')
    if type(fps) in (int, float) and type(main_seconds) in (int, float) and not _near_int(fps * main_seconds):
        errors.append(f'fps*main_seconds не целое: {fps}*{main_seconds}={fps * main_seconds}')
    if type(fps) in (int, float) and type(end_seconds) in (int, float) and not _near_int(fps * end_seconds):
        errors.append(f'fps*end_seconds не целое: {fps}*{end_seconds}={fps * end_seconds}')

    zoom = spec.get('zoom_percent')
    if type(zoom) not in (int, float) or not 1 <= zoom <= 8:
        errors.append(f'zoom_percent вне 1..8: {zoom!r}')

    text_y = spec.get('text_y')
    if type(text_y) not in (int, float) or not 0.05 <= text_y <= 0.8:
        errors.append(f'text_y вне 0.05..0.8: {text_y!r}')

    focus = spec.get('focus')
    if not isinstance(focus, (list, tuple)) or len(focus) != 2 or \
            any(type(v) not in (int, float) or not 0 <= v <= 1 for v in focus):
        errors.append(f'focus: ожидается два числа в 0..1: {focus!r}')

    text = spec.get('text')
    if not isinstance(text, str) or not text.strip():
        errors.append('text пустой')
    elif len(text) > MAX_TEXT:
        errors.append(f'text длиннее {MAX_TEXT} знаков: {len(text)}')

    font_px = spec.get('font_px')
    min_font = (w or 360) * 11.0 / 360.0   # читается на телефоне
    if type(font_px) not in (int, float) or not min_font <= font_px <= FONT_MAX:
        errors.append(f'font_px вне {min_font:.2f}..{FONT_MAX}: {font_px!r}')

    base = spec.get('base')
    if not base:
        errors.append('нет base')
    else:
        base_path = Path(str(base))
        if not base_path.is_file():
            errors.append(f'base не найден: {base_path}')
        elif base_path.stat().st_size == 0:
            errors.append(f'base пустой файл: {base_path}')

    if type(end_seconds) in (int, float) and end_seconds > 0:
        end = spec.get('end') if isinstance(spec.get('end'), dict) else {}
        if not str(end.get('brand') or '').strip():
            errors.append('end без brand')
        if not str(end.get('cta') or '').strip():
            errors.append('end без cta')
    return errors


# ---------------------------------------------------------------------------
# HTML-слои: текст поверх кадра и конечная заставка
# ---------------------------------------------------------------------------

def text_html(spec):
    """Прозрачный фон, белый жирный текст по центру с тёмной тенью.

    Абзац стоит на text_y (доля высоты сверху), экранирование html обязательно,
    переводы строк превращаются в <br>.
    """
    w, h = int(spec['size'][0]), int(spec['size'][1])
    font_px = int(spec['font_px'])
    text_y = float(spec['text_y']) * 100.0
    body = html.escape(spec['text']).replace('\n', '<br>')
    return f'''<!doctype html><html lang="ru"><head><meta charset="utf-8"><style>
html,body{{margin:0;width:{w}px;height:{h}px;background:transparent;overflow:hidden}}
#text{{position:absolute;left:0;right:0;top:{_num(text_y)}%;transform:translateY(-50%);
      text-align:center;color:#fff;font-weight:700;font-size:{font_px}px;line-height:1.15;
      padding:0 44px;box-sizing:border-box;overflow-wrap:break-word;
      text-shadow:0 2px 4px rgba(0,0,0,.9),0 4px 14px rgba(0,0,0,.75);
      font-family:Arial,Helvetica,sans-serif}}
</style></head><body><div id="text">{body}</div></body></html>'''


def end_html(spec):
    """Светлая заставка 720x1280: щит-значок (svg), brand крупно, зелёная кнопка с cta."""
    w, h = int(spec['size'][0]), int(spec['size'][1])
    end = spec.get('end') if isinstance(spec.get('end'), dict) else {}
    brand = html.escape(str(end.get('brand') or 'PersProtect'))
    cta = html.escape(str(end.get('cta') or 'Start the free check'))
    shield = ('<svg viewBox="0 0 120 140" width="170" height="198" aria-hidden="true">'
              '<path d="M60 8 L114 30 v48 c0 38 -22 54 -54 66 c-32 -12 -54 -28 -54 -66 V30 z" '
              'fill="#22c55e"/>'
              '<path d="M42 70 l13 14 l24 -28" stroke="#fff" stroke-width="12" '
              'fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>')
    return (f'<!doctype html><html lang="ru"><head><meta charset="utf-8"><style>'
            f'html,body{{margin:0;width:{w}px;height:{h}px;background:#f3f6f8;overflow:hidden}}'
            f'#end{{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;'
            f'justify-content:center;gap:34px;text-align:center;padding:0 48px;box-sizing:border-box}}'
            f'#brand{{font-size:86px;font-weight:800;color:#0b1220;letter-spacing:-1px;'
            f'font-family:Arial,Helvetica,sans-serif}}'
            f'#cta{{display:inline-block;padding:30px 44px;border-radius:999px;background:#22c55e;white-space:nowrap;'
            f'color:#06240f;font-size:38px;font-weight:700;box-shadow:0 10px 24px rgba(34,197,94,.35);'
            f'font-family:Arial,Helvetica,sans-serif}}'
            f'</style></head><body><div id="end">{shield}<div id="brand">{brand}</div>'
            f'<div id="cta">{cta}</div></div></body></html>')


# ---------------------------------------------------------------------------
# ffmpeg: плавное приближение и команды сборки
# ---------------------------------------------------------------------------

def zoom_filter(spec):
    """Кадр во весь размер с обрезкой, затем плавный зум завода (perspective_v2): zoompan дрожит на медленном зуме."""
    from creative_control import tixu_zoom
    w, h = int(spec['size'][0]), int(spec['size'][1])
    zoom = dict(width=w, height=h, fps=int(round(float(spec['fps']))), duration_s=float(spec['main_seconds']),
                amount_percent=float(spec['zoom_percent']), anchor_x=float(spec['focus'][0]),
                anchor_y=float(spec['focus'][1]), profile='push')
    return (f'scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,'
            + tixu_zoom.video_filter(zoom, 'perspective_v2'))


def _main_command(spec, overlay_png, main_mp4):
    fps = int(round(float(spec['fps'])))
    zf = zoom_filter(spec)
    return ['ffmpeg', '-hide_banner', '-v', 'error', '-y',
            '-framerate', str(fps), '-i', str(spec['base']),
            '-loop', '1', '-framerate', str(fps), '-i', str(overlay_png),
            '-filter_complex',
            f'[0:v]{zf}[bg];[bg][1:v]overlay=0:0:shortest=1,setsar=1[v]',
            '-map', '[v]', '-t', _num(spec['main_seconds']), '-r', str(fps),
            '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18',
            '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(main_mp4)]


def _end_command(spec, end_png, end_mp4):
    fps = int(round(float(spec['fps'])))
    return ['ffmpeg', '-hide_banner', '-v', 'error', '-y',
            '-loop', '1', '-framerate', str(fps), '-i', str(end_png),
            '-t', _num(float(spec['end_seconds']) + X_FADE), '-r', str(fps),
            '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18',
            '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(end_mp4)]


def _silence_command(*inputs, out_path, total, fps):
    """Склейка всех входов + тишина aac 48 кГц; без xfade (нет заставки)."""
    cmd = ['ffmpeg', '-hide_banner', '-v', 'error', '-y']
    for path in inputs:
        cmd += ['-i', str(path)]
    cmd += ['-f', 'lavfi', '-i', SILENCE]
    for i in range(len(inputs)):
        cmd += ['-map', f'{i}:v']
    cmd += ['-map', f'{len(inputs)}:a']
    cmd += ['-t', _num(total), '-r', str(fps),
            '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18',
            '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k',
            '-movflags', '+faststart', str(out_path)]
    return cmd


def plan_commands(spec, overlay_png, end_png, out_mp4):
    """Команды ffmpeg:

    1) main.mp4: base + zoom_filter + overlay_png поверх;
    2) end.mp4: end_png на end_seconds (если end_seconds > 0);
    3) склейка с плавным переходом 0.3 с (xfade) и тишиной aac 48 кГц в out_mp4
       (yuv420p, faststart). Длина итогового ролика = main_seconds + end_seconds.
    Без заставки — две команды: main.mp4 и переклейка с тишиной.
    """
    out_dir = Path(out_mp4).parent
    main_mp4 = out_dir / 'main.mp4'
    end_mp4 = out_dir / 'end.mp4'
    fps = int(round(float(spec['fps'])))
    total = float(spec['main_seconds']) + float(spec['end_seconds'])

    commands = [_main_command(spec, overlay_png, main_mp4)]
    if float(spec['end_seconds']) > 0:
        commands.append(_end_command(spec, end_png, end_mp4))
        offset = float(spec['main_seconds']) - X_FADE
        commands.append(['ffmpeg', '-hide_banner', '-v', 'error', '-y',
                         '-i', str(main_mp4), '-i', str(end_mp4),
                         '-f', 'lavfi', '-i', SILENCE,
                         '-filter_complex',
                         f'[0:v][1:v]xfade=transition=fade:duration={_num(X_FADE)}:offset={_num(offset)}[v];[2:a]anull[a]',
                         '-map', '[v]', '-map', '[a]', '-t', _num(total), '-r', str(fps),
                         '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18',
                         '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k',
                         '-movflags', '+faststart', str(out_mp4)])
    else:
        commands.append(_silence_command(main_mp4, out_path=out_mp4, total=total, fps=fps))
    return commands


# ---------------------------------------------------------------------------
# внешние шаги по умолчанию (Chrome и ffmpeg)
# ---------------------------------------------------------------------------

def _default_shot(html_text, w, h, png, transparent):
    """Headless Chrome как etalon._chrome_runner; прозрачный фон — флаг
    --default-background-color=00000000."""
    png = Path(png).resolve()
    png.parent.mkdir(parents=True, exist_ok=True)
    page = png.with_name(png.stem + '.html')
    page.write_text(html_text, encoding='utf-8')
    try:
        from format_samples import kit
        chrome = kit.CHROME
    except Exception:  # формат-кит может отсутствовать в копии
        chrome = os.environ.get('CHROME') or shutil.which('chrome') or 'chrome'
    args = [chrome, '--headless=new', '--disable-gpu', '--hide-scrollbars',
            '--force-device-scale-factor=1', f'--window-size={int(w)},{int(h)}',
            '--virtual-time-budget=7000', '--allow-file-access-from-files']
    if transparent:
        args.append('--default-background-color=00000000')
    subprocess.run(args + [f'--screenshot={png}', page.as_uri()], capture_output=True, timeout=120)
    return png


def _default_run(cmd):
    from anim import ensure_ffmpeg
    ensure_ffmpeg()
    subprocess.run(cmd, check=True)


def _default_frame(mp4, t, png):
    from anim import ensure_ffmpeg
    ensure_ffmpeg()
    png = Path(png).resolve()
    png.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(t), '-i', str(mp4),
                    '-frames:v', '1', str(png)], capture_output=True, timeout=60)
    return png


def _default_ocr(png):
    from textcheck import ocr
    return ocr(png)


def _default_probe(mp4):
    from anim import ensure_ffmpeg
    ensure_ffmpeg()
    try:
        r = subprocess.run(['ffprobe', '-v', 'error',
                            '-show_entries', 'format=duration:stream=codec_type,width,height',
                            '-of', 'json', str(mp4)], capture_output=True, text=True, timeout=120)
        data = json.loads(r.stdout or '{}') if r.returncode == 0 else {}
    except (OSError, ValueError):
        return {'duration': 0.0, 'width': 0, 'height': 0}
    duration = 0.0
    fmt = data.get('format') or {}
    try:
        duration = float(fmt.get('duration') or 0.0)
    except (TypeError, ValueError):
        duration = 0.0
    width = height = 0
    for stream in data.get('streams') or []:
        if stream.get('codec_type') == 'video':
            try:
                width, height = int(stream.get('width') or 0), int(stream.get('height') or 0)
            except (TypeError, ValueError):
                pass
            break
    return {'duration': duration, 'width': width, 'height': height}


# ---------------------------------------------------------------------------
# рендер
# ---------------------------------------------------------------------------

def copy_findings(spec, policy=None):
    """Линтер рекламного текста завода: абзац и призыв. Пусто, если чисто. Направление — поле direction."""
    from etalon import check_copy_policy
    end = spec.get('end') if isinstance(spec.get('end'), dict) else {}
    texts = dict(hook=spec.get('text', ''), cta=end.get('cta', ''))
    got = check_copy_policy(texts, spec.get('direction') or 'SP', policy)
    return '' if got.get('ok') is not False else str(got.get('detail'))


def render(spec, out_dir, *, shot=None, run=None):
    """Собирает ролик: браузер рисует overlay.png и end.png, ffmpeg склеивает.

    Пишет в out_dir: overlay.png, end.png, spec.json (копия), <id>.mp4 и result.json
    = dict(id, seconds, size, file, sha256, text, base_sha256). Непустая out_dir
    с готовым <id>.mp4 — ValueError (без перезаписи).
    """
    errors = validate_spec(spec)
    if errors:
        raise ValueError('неверная спецификация: ' + '; '.join(errors))
    if not str(spec.get('id') or '').strip():
        raise ValueError('в спецификации нет id')
    bad = copy_findings(spec)
    if bad:
        raise ValueError('текст не прошёл проверку: ' + bad)
    spec = dict(spec)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    vid = out_dir / f"{spec['id']}.mp4"
    if vid.is_file():
        raise ValueError(f'папка уже содержит готовый ролик {vid.name}: перезапись запрещена ({out_dir})')

    shot = shot or _default_shot
    run = run or _default_run

    w, h = int(spec['size'][0]), int(spec['size'][1])
    overlay_png = out_dir / 'overlay.png'
    end_png = out_dir / 'end.png'
    write_json(out_dir / 'spec.json', spec)
    shot(text_html(spec), w, h, overlay_png, True)
    shot(end_html(spec), w, h, end_png, False)
    for cmd in plan_commands(spec, overlay_png, end_png, vid):
        run(cmd)
    if not vid.is_file():
        raise ValueError(f'ffmpeg не создал ролик: {vid}')

    result = {
        'id': spec['id'],
        'seconds': float(spec['main_seconds']) + float(spec['end_seconds']),
        'size': [int(x) for x in spec['size']],
        'file': str(vid),
        'sha256': file_hash(vid),
        'text': spec['text'],
        'base_sha256': file_hash(spec['base']),
    }
    write_json(out_dir / 'result.json', result)
    return result


# ---------------------------------------------------------------------------
# моменты для проверки и qa
# ---------------------------------------------------------------------------

def sheet_times(spec):
    """Доли для проверки: 0.5 с, середина основной части, конец основной части
    минус 0.2, середина заставки."""
    main = float(spec['main_seconds'])
    end = float(spec.get('end_seconds') or 0)
    times = [0.5, main / 2.0, max(0.0, main - 0.2)]
    if end > 0:
        times.append(main + end / 2.0)
    return times


def _ocr_words(lines):
    from textcheck import tokens
    return set(t for line in (lines or []) for t in tokens(str(line)))


def _length_check(result, probe):
    info = probe(result['file']) or {}
    got = float(info.get('duration') or 0)
    want = float(result.get('seconds') or 0)
    ok = abs(got - want) <= 0.2
    return {'name': 'length', 'ok': ok,
            'detail': f'длина {got:.2f}с, ожидалось {want:.2f}с (±0.2)'}


def _size_check(result, spec, probe):
    info = probe(result['file']) or {}
    got = [int(info.get('width') or 0), int(info.get('height') or 0)]
    want = list(spec.get('size') or result.get('size') or [])
    ok = got == want
    return {'name': 'size', 'ok': ok,
            'detail': f'размер {got}, ожидалось {want}'}


def _paragraph_check(result, spec, frame, ocr, times):
    from textcheck import tokens
    text = str(result.get('text') or spec.get('text') or '')
    want = set(tokens(text))
    got = set()
    for i, t in enumerate(times):
        png = Path(result['file']).parent / f'qa_main_{i}.png'
        png.parent.mkdir(parents=True, exist_ok=True)
        lines = ocr(frame(result['file'], t, png))
        if not lines:
            return {'name': 'paragraph_ocr', 'ok': None,
                    'detail': 'OCR недоступен — текст не проверен'}
        got |= _ocr_words(lines)
    if not want:
        return {'name': 'paragraph_ocr', 'ok': None, 'detail': 'нет слов абзаца для проверки'}
    ratio = len(want & got) / len(want)
    ok = ratio >= 0.8
    return {'name': 'paragraph_ocr', 'ok': ok,
            'detail': f'абзац прочитан на {ratio:.0%} слов ({len(want & got)}/{len(want)})'}


def _cta_check(result, spec, frame, ocr):
    from textcheck import tokens
    end = spec.get('end') if isinstance(spec.get('end'), dict) else {}
    cta = str(end.get('cta') or '').strip()
    main = float(spec.get('main_seconds') or 0)
    end_sec = float(spec.get('end_seconds') or 0)
    if not cta or end_sec <= 0:
        return {'name': 'cta_ocr', 'ok': None, 'detail': 'заставки/cta нет — нечего проверять'}
    png = Path(result['file']).parent / 'qa_cta.png'
    png.parent.mkdir(parents=True, exist_ok=True)
    lines = ocr(frame(result['file'], main + end_sec / 2.0, png))
    if not lines:
        return {'name': 'cta_ocr', 'ok': None, 'detail': 'OCR недоступен — cta не проверен'}
    want = set(tokens(cta))
    got = _ocr_words(lines)
    if not want:
        return {'name': 'cta_ocr', 'ok': None, 'detail': 'нет слов cta для проверки'}
    ratio = len(want & got) / len(want)
    ok = ratio >= 0.8
    return {'name': 'cta_ocr', 'ok': ok,
            'detail': f'cta «{cta}» прочитан на {ratio:.0%} ({len(want & got)}/{len(want)})'}


def qa(result, *, frame=None, ocr=None, probe=None):
    """frame(mp4, t, png) вытаскивает кадр (ffmpeg), ocr(png) -> список строк
    (textcheck.ocr), probe(mp4) -> dict(duration, width, height).

    Проверки: длина ±0.2 с, размер как в spec, абзац прочитан минимум на 80 % слов
    в кадрах основной части, cta прочитан на заставке; без ocr эти две проверки
    возвращают ok=None, и итог не становится False.
    """
    frame = frame or _default_frame
    ocr = ocr if ocr is not None else _default_ocr
    probe = probe or _default_probe

    spec = result.get('spec')
    if not isinstance(spec, dict):
        near = Path(str(result.get('file') or '')).parent / 'spec.json'
        spec = read_json(near, {}) if near.is_file() else {}
    if isinstance(spec, dict) and spec.get('main_seconds') is not None:
        times = sheet_times(spec)[:3]
    else:
        times = [0.5]

    checks = [
        _length_check(result, probe),
        _size_check(result, spec, probe),
        _paragraph_check(result, spec, frame, ocr, times),
        _cta_check(result, spec, frame, ocr),
    ]
    ok = all(c['ok'] is not False for c in checks)
    return {'ok': ok, 'checks': checks}


# ---------------------------------------------------------------------------
# партия и CLI
# ---------------------------------------------------------------------------

def batch(id_prefix, base, texts, out_root, **common):
    """Партия по направлениям: texts = {'SP': 'абзац', ...}.

    Для каждого направления собирается spec (id = id_prefix_направление) и
    вызывается render в подпапку out_root/<направление>. Здесь же параметры end
    и focus (и любые остальные поля spec) передаются именованными аргументами.
    """
    out_root = Path(out_root)
    results = []
    for name, text in texts.items():
        spec = {
            'id': f'{id_prefix}_{name}',
            'size': list(common.get('size', [720, 1280])),
            'fps': common.get('fps', 30),
            'base': base,
            'focus': list(common.get('focus', [0.5, 0.45])),
            'zoom_percent': common.get('zoom_percent', 5),
            'main_seconds': common.get('main_seconds', 7),
            'end_seconds': common.get('end_seconds', 3),
            'text': text,
            'text_y': common.get('text_y', 0.22),
            'font_px': common.get('font_px', 46),
            'end': common.get('end') or {'brand': 'PersProtect', 'cta': 'Start the free check'},
        }
        results.append(render(spec, out_root / name))
    return results


def cmd_text_render(args):
    path = Path(getattr(args, 'spec', '') or '')
    if not path.is_file():
        print(f'vcopy text render: нет файла спецификации: {path}', file=sys.stderr)
        return 3
    spec = read_json(path, None)
    if not isinstance(spec, dict):
        print(f'vcopy text render: {path} не объект JSON', file=sys.stderr)
        return 3
    try:
        result = render(spec, Path(getattr(args, 'out', 'out')))
    except (ValueError, OSError) as exc:
        print(f'vcopy text render: {exc}', file=sys.stderr)
        return 3
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


def cmd_text_qa(args):
    path = Path(getattr(args, 'file', '') or '')
    if not path.is_file():
        print(f'vcopy text qa: нет result.json: {path}', file=sys.stderr)
        return 3
    result = read_json(path, None)
    if not isinstance(result, dict):
        print(f'vcopy text qa: {path} не объект JSON', file=sys.stderr)
        return 3
    try:
        out = qa(result)
    except (ValueError, OSError) as exc:
        print(f'vcopy text qa: {exc}', file=sys.stderr)
        return 3
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if out.get('ok') else 4


def register(sub, common=None):
    """Подкоманда к vif.py vcopy (форма как в video_copy.register):

    vcopy text render --spec spec.json --out папка
    vcopy text qa --file result.json
    """
    if sub is None:
        return
    p = sub.add_parser('text', help='BRIEF-56H: ролик «текст на видео» без кредитов')
    actions = p.add_subparsers(dest='text_action', required=True)

    r = actions.add_parser('render', help='собрать ролик по spec.json')
    if common:
        common(r)
    else:
        r.add_argument('--out', default='out', help='папка для ролика и result.json')
    r.add_argument('--spec', required=True, help='путь к spec.json')
    r.set_defaults(fn=cmd_text_render)

    q = actions.add_parser('qa', help='проверить собранный ролик по result.json')
    if common:
        common(q)
    q.add_argument('--file', required=True, help='путь к result.json')
    q.set_defaults(fn=cmd_text_qa)