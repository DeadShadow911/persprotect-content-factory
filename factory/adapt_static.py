# -*- coding: utf-8 -*-
"""Адаптация чужой статики: объявление из поисков AdHeart -> такая же картинка с нашими словами.

Разбор сохранённых поисков, разметка образца моделью зрения, переписывание текста текстовой
моделью, сборка HTML кадра и команды factory (adheart-top, adapt). Только stdlib и vendor/PIL.
"""
from __future__ import annotations

import html
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'vendor'))

DIRECTIONS = ('SP', 'SC', 'LK', 'DB', 'FS', 'ID')
DIRECTION_NAMES = {
    'SP': 'spam calls',
    'SC': 'scam calls and texts',
    'LK': 'data leaks and leaked passwords',
    'DB': 'people-search sites that sell personal details',
    'FS': 'fake websites and scam links',
    'ID': 'identity theft',
}
ROLES = {'eyebrow', 'headline', 'sub', 'list', 'cta', 'note', 'logo'}
FONTS = {'serif', 'sans', 'condensed', 'mono', 'script'}
ALIGNS = {'left', 'center', 'right'}
HEX_RE = re.compile(r'^#[0-9a-fA-F]{3}([0-9a-fA-F]{3})?$')
KINDS = {'solid', 'gradient', 'photo'}
SHAPES = {'rect', 'circle', 'line', 'arrow'}
STANDALONE = {'cta', 'logo', 'note'}
SENTENCE_END = '.!?…:;'
MIN_LIMIT = 12
LIMIT_SHARE = 1.2
FONT_FAMILIES = {
    'serif': "'Source Serif 4', serif",
    'sans': "'Inter', sans-serif",
    'condensed': "'Barlow Condensed', sans-serif",
    'mono': "'IBM Plex Mono', monospace",
    'script': "'Newsreader', serif",
}


# ---------------- данные ----------------

def ads_from(folder):
    """Читает файлы *__*.json из папки поисков AdHeart и возвращает список объявлений.

    Пропускает неактивные объявления и те, у которых нет оценки adheart.badges.general.
    kind = 'video' если video_url непустой, иначе 'static'.
    """
    out = []
    for path in sorted(Path(folder).glob('*__*.json')):
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        for raw in data.get('ads') or []:
            if not isinstance(raw, dict) or not raw.get('is_active'):
                continue
            heart = raw.get('adheart') or {}
            badges = heart.get('badges') or {}
            if badges.get('general') is None:
                continue
            out.append(dict(
                id=raw.get('ad_id'),
                niche=data.get('niche'),
                domain=data.get('domain'),
                brand=raw.get('page_name'),
                score=float(badges['general']),
                days=heart.get('active_days') or 0,
                hooks=heart.get('hooks') or [],
                kind='video' if raw.get('video_url') else 'static',
                img=raw.get('preview_url'),
                body=raw.get('body'),
                countries=raw.get('countries') or [],
            ))
    return out


def top(ads, *, kind='static', niche=None, per_domain=2, limit=30):
    """Отбирает объявления: сортировка по score по убыванию, не больше per_domain на домен."""
    rows = [a for a in ads if a.get('kind') == kind and (niche is None or a.get('niche') == niche)]
    rows.sort(key=lambda a: (-a['score'], str(a.get('id'))))
    seen = {}
    out = []
    for a in rows:
        if seen.get(a.get('domain'), 0) >= per_domain:
            continue
        seen[a.get('domain')] = seen.get(a.get('domain'), 0) + 1
        out.append(a)
        if len(out) >= limit:
            break
    return out


# ---------------- разметка образца ----------------

def layout_prompt():
    """Запрос к модели зрения: разметить раскладку объявления, ответ только JSON."""
    return """You analyze a static ad image and describe its layout so it can be rebuilt with different words.
Answer with JSON only, exactly in this shape:
{"ratio_w": int, "ratio_h": int,
 "background": {"kind": "solid"|"gradient"|"photo", "colors": ["#hex", ...]},
 "needs_photo": true/false (true when the frame shows a photo, object or scene that has to be generated, not just a flat background),
 "scene": "what is on the photo, no text and no brands",
 "blocks": [{"role": "eyebrow"|"headline"|"sub"|"list"|"cta"|"note"|"logo",
   "x": 0-100, "y": 0-100, "w": 0-100, "h": 0-100, "font": "serif"|"sans"|"condensed"|"mono"|"script",
   "weight": 400-900, "color": "#hex", "bg": "#hex or empty", "align": "left"|"center"|"right",
   "upper": true/false, "text": "what is written"}],
 "shapes": [{"kind": "rect"|"circle"|"line"|"arrow", "x": 0-100, "y": 0-100, "w": 0-100, "h": 0-100,
   "color": "#hex", "radius": 0-50}]}
Coordinates are percents of the frame; x+w and y+h must not exceed 100. Mark the brand logo and small legal
footnotes with the roles "logo" and "note". "shapes" is optional: plates behind text, underlines, circles and
arrows without any text of their own. "radius" is the corner rounding of a rect in percents of its short side."""


def _valid_color(value):
    return isinstance(value, str) and bool(HEX_RE.match(value))


def _percent(value):
    try:
        v = float(value)
    except (TypeError, ValueError):
        return 0.0
    return min(100.0, max(0.0, v))


def _weight(value):
    try:
        return min(900, max(400, int(float(value))))
    except (TypeError, ValueError):
        return 400


def _radius(value):
    try:
        return int(min(50, max(0, float(value))))
    except (TypeError, ValueError):
        return 0


def _boxes(raw):
    """x, y, w, h в процентах: числа зажаты в 0-100, x+w и y+h не больше 100."""
    x, y = _percent(raw.get('x')), _percent(raw.get('y'))
    w, h = _percent(raw.get('w')), _percent(raw.get('h'))
    if x + w > 100:
        w = max(0.0, 100.0 - x)
    if y + h > 100:
        h = max(0.0, 100.0 - y)
    return x, y, w, h


def parse_shapes(data):
    """Плашки, подчёркивания, круги и стрелки без текста; неизвестный kind отбрасывается."""
    shapes = []
    for raw in data.get('shapes') or []:
        if not isinstance(raw, dict) or raw.get('kind') not in SHAPES:
            continue
        x, y, w, h = _boxes(raw)
        shapes.append(dict(kind=raw['kind'], x=x, y=y, w=w, h=h,
                           color=raw.get('color') if _valid_color(raw.get('color')) else '#000000',
                           radius=_radius(raw.get('radius'))))
    return shapes


def parse_layout(data):
    """Проверяет и приводит сырой ответ модели зрения к нормальному виду разметки.

    Числа зажимаются в 0-100, x+w и y+h не больше 100; неизвестный font -> sans, неизвестная
    role -> sub; цвета только #rgb/#rrggbb, иначе чёрный или пусто. Без blocks или без блока
    headline -> ValueError. Блоки сортируются сверху вниз. Поле shapes необязательно: его
    отсутствие даёт пустой список, неизвестный kind отбрасывается.
    """
    if not isinstance(data, dict):
        raise ValueError('layout is not an object')
    try:
        rw = max(1, int(float(data.get('ratio_w') or 1)))
        rh = max(1, int(float(data.get('ratio_h') or 1)))
    except (TypeError, ValueError):
        rw = rh = 1
    bkg = data.get('background') if isinstance(data.get('background'), dict) else {}
    kind = bkg.get('kind') if bkg.get('kind') in KINDS else 'solid'
    colors = []
    for c in bkg.get('colors') or []:
        if _valid_color(c) and c not in colors:
            colors.append(c)
    if not colors:
        colors.append('#000000')
    blocks = []
    for raw in data.get('blocks') or []:
        if not isinstance(raw, dict):
            continue
        x, y, w, h = _boxes(raw)
        color = raw.get('color') if _valid_color(raw.get('color')) else '#000000'
        bg = raw.get('bg') if _valid_color(raw.get('bg')) else ''
        blocks.append(dict(
            role=raw.get('role') if raw.get('role') in ROLES else 'sub',
            x=x, y=y, w=w, h=h,
            font=raw.get('font') if raw.get('font') in FONTS else 'sans',
            weight=_weight(raw.get('weight')),
            color=color,
            bg=bg,
            align=raw.get('align') if raw.get('align') in ALIGNS else 'left',
            upper=bool(raw.get('upper')),
            text=str(raw.get('text') or ''),
        ))
    if not blocks:
        raise ValueError('layout has no blocks')
    if not any(b['role'] == 'headline' for b in blocks):
        raise ValueError('layout has no headline block')
    blocks.sort(key=lambda b: (b['y'], b['x']))
    return dict(ratio_w=rw, ratio_h=rh,
                background=dict(kind=kind, colors=colors),
                needs_photo=bool(data.get('needs_photo')),
                scene=str(data.get('scene') or ''),
                blocks=blocks,
                shapes=parse_shapes(data))


# ---------------- текст ----------------

def length_limit(original):
    """Разрешённая длина блока: исходная плюс 20 %, но не меньше 12 символов."""
    return max(MIN_LIMIT, int(math.ceil(len(str(original or '')) * LIMIT_SHARE)))


def _near(a, b):
    """Блоки стоят вплотную: рядом на одной строке или друг под другом, зазор меньше половины блока."""
    gap_x = b['x'] - (a['x'] + a['w'])
    gap_y = b['y'] - (a['y'] + a['h'])
    overlap_x = min(a['x'] + a['w'], b['x'] + b['w']) - max(a['x'], b['x'])
    overlap_y = min(a['y'] + a['h'], b['y'] + b['h']) - max(a['y'], b['y'])
    if overlap_y >= 0.5 * min(a['h'], b['h']) and gap_x <= max(2.0, 0.5 * min(a['w'], b['w'])):
        return True
    return overlap_x >= 0.5 * min(a['w'], b['w']) and gap_y <= max(2.0, 0.5 * min(a['h'], b['h']))


def phrase_groups(layout):
    """Номера блоков, которые в образце читаются как одна фраза.

    Блок продолжает предыдущий, если тот не кончается точкой, вопросом или двоеточием, блоки
    стоят вплотную и оба не кнопка и не ярлык: кнопка и подпись всегда начинают свою мысль.
    """
    blocks = layout.get('blocks') or []
    groups = []
    for i, b in enumerate(blocks):
        prev = blocks[groups[-1][-1]] if groups else None
        if prev is not None and not str(prev.get('text') or '').rstrip().endswith(tuple(SENTENCE_END)) \
                and b.get('role') not in STANDALONE and prev.get('role') not in STANDALONE and _near(prev, b):
            groups[-1].append(i)
        else:
            groups.append([i])
    return groups


def over_length(layout, texts):
    """Номера блоков, где текст длиннее разрешённого: исходная длина плюс 20 %, минимум 12."""
    out = []
    for i, b in enumerate(layout.get('blocks') or []):
        text = texts[i] if i < len(texts) else ''
        if isinstance(text, str) and len(text) > length_limit(b.get('text')):
            out.append(i)
    return out


def shorten_note(layout, texts, indexes):
    """Приписка к запросу: какие блоки сократить и до скольких символов."""
    lines = []
    for i in indexes:
        b = layout['blocks'][i]
        text = texts[i] if i < len(texts) else ''
        lines.append('- i=%d role=%s: now %d characters, the limit is %d'
                     % (i, b['role'], len(text if isinstance(text, str) else ''), length_limit(b.get('text'))))
    return ('\n\nFIX NEEDED: these blocks are longer than allowed. Answer again with the whole JSON and '
            'shorten them, keeping the same form, the same meaning and one sentence at most:\n'
            + '\n'.join(lines))


def copy_prompt(layout, direction, language, truth):
    """Запрос к текстовой модели: написать текст на каждый блок, кроме logo и note.

    Для каждого блока даётся исходный текст и его длина, разрешённый потолок и номер фразы:
    блоки с одним номером в образце образуют одну фразу. Правила формы и длины — в самом запросе.
    """
    group_of = {}
    for n, group in enumerate(phrase_groups(layout), 1):
        for i in group:
            group_of[i] = n
    lines = []
    for i, b in enumerate(layout['blocks']):
        lines.append('- i=%d role=%s font=%s weight=%d xywh=(%d,%d,%d,%d) align=%s upper=%s phrase=%d '
                     'max_length=%d original_text=%r (length %d)'
                     % (i, b['role'], b['font'], b['weight'], b['x'], b['y'], b['w'], b['h'],
                        b['align'], bool(b['upper']), group_of.get(i, 0), length_limit(b['text']),
                        b['text'], len(b['text'])))
    by_dir = list((language.get('by_direction') or {}).get(direction) or [])
    functions = list((language.get('functions') or {}).get('site') or []) + list((language.get('functions') or {}).get('notion') or [])
    cta = list(language.get('cta') or [])
    not_true = list(truth.get('not_true') or [])
    return f"""You rewrite ad copy for PersProtect, a US service that removes a person's data from sites that
sell it and checks an email against known data breaches for free.

Below is the layout of a competitor ad. Keep the structure exactly; rewrite only the words, in English.

ORIGINAL LAYOUT (i = block index, coordinates are percents of the frame, phrase = blocks that form one
phrase in the original, max_length = the longest allowed text in characters):
{chr(10).join(lines)}

DIRECTION the headline must be about: {DIRECTION_NAMES.get(direction, direction)}.

RULES:
- Write text for every block except roles "logo" and "note".
- Use the allowed phrases below verbatim or with minimal edits; keep the meaning.
- The headline block is about the direction; the CTA block uses one phrase from the CTA list.
- Blocks with the same phrase number are one phrase in the original: for us they must also read as one
  phrase, broken across the same blocks in the same order.
- One sentence per block at most; only a block with role "list" may hold several short items.
- Keep each block's form: a question stays a question, a list stays a list, a short slogan stays a short
  slogan. Do not glue a headline and a subtitle into one run-on line.
- Keep each block no longer than its max_length (the original length plus 20%, never under 12 characters).
- The CTA button and a small label block (a note like "Now Trending") stay short and fit their meaning:
  a button label, not a fragment of another thought.
- Add no new facts, numbers, prices or claims. Only the product facts below are true.
- Answer with JSON only: {{"blocks":[{{"i":<block index>,"text":"..."}}]}}

PRODUCT FACTS (only these are true):
{truth.get('what_it_is')}
NOT TRUE: {' '.join(not_true)}

ALLOWED PHRASES FROM THE LIVE PRODUCT:
by direction: {' | '.join(by_dir)}
functions: {' | '.join(functions)}
cta: {' | '.join(cta)}"""


def parse_copy(data, layout):
    """Список текстов той же длины, что blocks. logo -> 'PersProtect', note -> пусто.

    Основной заголовок (headline) без текста -> ValueError.
    """
    blocks = layout['blocks']
    by_i = {}
    if isinstance(data, dict):
        for b in data.get('blocks') or []:
            if not isinstance(b, dict):
                continue
            try:
                i = int(b.get('i'))
            except (TypeError, ValueError):
                continue
            if 0 <= i < len(blocks) and i not in by_i:
                by_i[i] = str(b.get('text') or '')
    texts = []
    for i, b in enumerate(blocks):
        if b['role'] == 'logo':
            texts.append('PersProtect')
        elif b['role'] == 'note':
            texts.append('')
        else:
            texts.append(by_i.get(i, ''))
    if any(b['role'] == 'headline' and not t.strip() for b, t in zip(blocks, texts)):
        raise ValueError('headline has no text')
    return texts


def policy_of(texts):
    """Собирает запись для outputs.copy_policy и возвращает её вердикт.

    texts — словарь роль -> текст (или список текстов роли): headline опорная фраза, cta призыв,
    остальное склеивается через пробел в sub.
    """
    def first(key):
        v = texts.get(key)
        if isinstance(v, list):
            return ' '.join(str(x) for x in v if x)
        return str(v or '')

    hook, cta = first('headline'), first('cta')
    rest = []
    for role, value in texts.items():
        if role in ('headline', 'cta'):
            continue
        items = value if isinstance(value, list) else [value]
        rest.extend(str(x) for x in items if x)
    rec = dict(copy=dict(hook=hook, sub=' '.join(rest), cta=cta, labels=[]),
               hook=hook, angle='leaks', persona=None)
    from outputs import copy_policy
    return copy_policy(rec)


# ---------------- сборка ----------------

def size_of(layout, long_side=1920):
    """Размер кадра: длинная сторона long_side, пропорции из ratio, числа чётные."""
    rw = max(1, int(layout.get('ratio_w') or 1))
    rh = max(1, int(layout.get('ratio_h') or 1))
    if rw >= rh:
        w, h = long_side, long_side * rh / rw
    else:
        h, w = long_side, long_side * rw / rh
    return int(round(w / 2) * 2), int(round(h / 2) * 2)


_BASE_RATIOS = (('1:1', 1.0), ('4:5', 4 / 5), ('9:16', 9 / 16), ('16:9', 16 / 9))


def _nearest_ratio(rw, rh):
    """Ближайшая из 1:1, 4:5, 9:16, 16:9 к пропорции образца rw/rh."""
    try:
        sample = float(rw) / float(rh)
    except (TypeError, ValueError, ZeroDivisionError):
        sample = 1.0
    return min(_BASE_RATIOS, key=lambda r: abs(r[1] - sample))[0]


def font_px(text, w_px, h_px, *, upper=False, condensed=False, one_line=False):
    """Наибольший кегль от 12 до 400, при котором текст влезает в h_px по оценке.

    Ширина символа 0.52 кегля (0.42 condensed, 0.6 upper), число строк = потолок(ширина/w_px),
    высота строки 1.15 кегля. Детерминированно, без браузера. При one_line=True берётся ровно
    одна строка: текст обязан влезть целиком по ширине, высота проверяется той же строкой.
    """
    text = str(text)
    factor = 0.6 if upper else (0.42 if condensed else 0.52)
    width = max(1, int(w_px))
    for size in range(400, 11, -1):
        text_w = len(text) * factor * size
        if one_line:
            lines = 1 if text_w <= width else None
        else:
            lines = math.ceil(text_w / width)
        if lines is not None and lines * 1.15 * size <= h_px:
            return size
    return 12


def _fonts_link():
    families = [
        'Inter:wght@400;500;600;700;800;900',
        'Source+Serif+4:opsz,wght@60,400;60,600;60,700;60,800;60,900',
        'Barlow+Condensed:wght@400;500;600;700;800',
        'IBM+Plex+Mono:wght@400;500;600;700',
        'Newsreader:opsz,wght@60,400;60,600',
    ]
    return ('<link rel="stylesheet" href="https://fonts.googleapis.com/css2?'
            + '&'.join('family=' + f for f in families) + '&display=swap">')


def _light_color(value):
    """True для светлого цвета текста: яркость больше 150 из 255, иначе тень под текстом не нужна."""
    text = str(value or '').strip().lstrip('#')
    if len(text) == 3:
        text = ''.join(c * 2 for c in text)
    if len(text) != 6:
        return False
    try:
        r, g, b = (int(text[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return False
    return 0.299 * r + 0.587 * g + 0.114 * b > 150


# Оценка кегля приблизительная, шрифт в браузере бывает шире: уменьшаем, пока текст не влезет в свой блок.
FIT_JS = ("function fit(){document.querySelectorAll('.fit').forEach(function(e){var s=parseFloat(e.style.fontSize);"
          "while((e.scrollHeight>e.clientHeight+1||e.scrollWidth>e.clientWidth+1)&&s>10){s=s*0.95;e.style.fontSize=s+'px';}});}"
          "fit();if(document.fonts&&document.fonts.ready){document.fonts.ready.then(fit);}")


def _block_html(b, text, w, h, *, shadow=False):
    x = round(b.get('x', 0) / 100 * w, 2)
    y = round(b.get('y', 0) / 100 * h, 2)
    bw = round(b.get('w', 0) / 100 * w, 2)
    bh = round(b.get('h', 0) / 100 * h, 2)
    font = b.get('font') if b.get('font') in FONT_FAMILIES else 'sans'
    upper = bool(b.get('upper'))
    # Подпись (eyebrow, кнопка, логотип) с плашкой и без переноса строк в образце — всегда в одну
    # строку: nowrap, кегль подбирается только по ширине блока.
    one_line = b.get('role') in ('eyebrow', 'cta', 'logo') and bool(b.get('bg')) \
        and ('\n' not in str(b.get('text') or ''))
    px = font_px(text, bw, bh, upper=upper, condensed=(font == 'condensed'), one_line=one_line)
    style = (f'position:absolute;left:{x}px;top:{y}px;width:{bw}px;height:{bh}px;'
             f'font-family:{FONT_FAMILIES[font]};font-weight:{b.get("weight", 400)};'
             f'color:{b.get("color", "#000000")};text-align:{b.get("align", "left")};'
             f'font-size:{px}px;line-height:1.15;box-sizing:border-box;')
    if one_line:
        style += 'white-space:nowrap;'
    if upper:
        style += 'text-transform:uppercase;'
    if font == 'script':
        style += 'font-style:italic;'
    if shadow:
        style += 'text-shadow:0 2px 12px rgba(0,0,0,.45);'
    if b.get('bg'):
        style += f'background:{b["bg"]};border-radius:{min(32, round(bh * 0.08))}px;'
        style += 'display:flex;align-items:center;justify-content:center;'
    return f'<div class="fit" style="{style}">{html.escape(text)}</div>'


def _shape_html(s, w, h):
    """Плашка, круг, подчёркивание или стрелка без текста; стрелка — квадрат у правого нижнего
    угла рамки с кругом цвета и символом → по центру."""
    x = round(s.get('x', 0) / 100 * w, 2)
    y = round(s.get('y', 0) / 100 * h, 2)
    sw = round(s.get('w', 0) / 100 * w, 2)
    sh = round(s.get('h', 0) / 100 * h, 2)
    kind = s.get('kind')
    color = s.get('color') if _valid_color(s.get('color')) else '#000000'
    if kind == 'line':
        sh = max(2.0, sh)  # подчёркивание тонкое, высоту берём с нижней границей в 2px
    style = f'position:absolute;left:{x}px;top:{y}px;width:{sw}px;height:{sh}px;box-sizing:border-box;'
    if kind == 'arrow':
        # Стрелка — квадрат со стороной min(w,h), прижатый к правому нижнему углу рамки,
        # внутри круг цвета color со знаком → по центру.
        side = min(sw, sh)
        if _light_color(color):
            # Светлая стрелка лежит на своём круге: рисуем только знак, иначе белое пятно на чёрном.
            side = max(sw, sh)
            style = (f'position:absolute;left:{x}px;top:{y}px;width:{sw}px;height:{sh}px;color:{color};'
                     f'display:flex;align-items:center;justify-content:center;font-size:{max(8, round(side * 0.8))}px;line-height:1;')
            return f'<div style="{style}">→</div>'
        ax = round(x + sw - side, 2)
        ay = round(y + sh - side, 2)
        style = (f'position:absolute;left:{ax}px;top:{ay}px;width:{side}px;height:{side}px;'
                 f'box-sizing:border-box;background:{color};border-radius:50%;color:#fff;display:flex;'
                 f'align-items:center;justify-content:center;'
                 f'font-size:{max(8, round(side * 0.55))}px;line-height:1;')
        return f'<div style="{style}">→</div>'
    if kind == 'circle':
        # Проценты по осям разные: круг делаем квадратным, иначе выходит овал.
        side = min(sw, sh)
        style = (f'position:absolute;left:{round(x + (sw - side) / 2, 2)}px;top:{round(y + (sh - side) / 2, 2)}px;'
                 f'width:{side}px;height:{side}px;box-sizing:border-box;')
    radius = 50 if kind == 'circle' else (0 if kind == 'line' else int(s.get('radius') or 0))
    style += f'background:{color};border-radius:{radius}%;'
    return f'<div style="{style}"></div>'


def _rgba(value, alpha):
    """Цвет #rgb/#rrggbb как rgba(..., a); битое или пустое значение -> #111111."""
    text = str(value or '').strip().lstrip('#')
    if len(text) == 3:
        text = ''.join(c * 2 for c in text)
    if len(text) != 6:
        text = '111111'
    try:
        r, g, b = (int(text[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        r, g, b = 17, 17, 17
    return f'rgba({r},{g},{b},{alpha})'


def scrim_css(layout):
    """Затемнение для читаемости текста поверх чужого фото.

    Верхняя и нижняя границы — все блоки кроме logo и note в процентах кадра; цвет — первый цвет
    background.colors (нет — #111111). Вертикальный linear-gradient: прозрачно до top-8 %,
    затемнение 0.86 от top до bottom, прозрачно после bottom+8 %.
    """
    blocks = [b for b in layout.get('blocks') or [] if b.get('role') not in ('logo', 'note')]
    top = min((b.get('y', 0) for b in blocks), default=0.0)
    bottom = max((b.get('y', 0) + b.get('h', 0) for b in blocks), default=100.0)
    colors = (layout.get('background') or {}).get('colors') or []
    color = colors[0] if colors else '#111111'
    return (f'linear-gradient(180deg, rgba(0,0,0,0) 0%, rgba(0,0,0,0) {max(0.0, top - 8):.1f}%, '
            f'{_rgba(color, 0.86)} {top:.1f}%, {_rgba(color, 0.86)} {bottom:.1f}%, '
            f'rgba(0,0,0,0) {min(100.0, bottom + 8):.1f}%, rgba(0,0,0,0) 100%)')


def render_html(layout, texts, *, base_uri=None):
    """Страница размером кадра: фон photo/cover из base_uri, иначе solid или linear-gradient.

    На чужом фото сначала кладётся слой затемнения scrim_css (над фоном, под shapes), чтобы
    текст читался. Дальше shapes (плашки, подчёркивания, круги, стрелки), под ними — текст.
    Пустой текст не выводится; текст экранируется через html.escape. На фотографии светлому
    тексту без своей плашки добавляется мягкая тень, чтобы он читался.
    """
    w, h = size_of(layout)
    bkg = layout.get('background') or {}
    if base_uri:
        bg_css = f"background:url('{html.escape(str(base_uri), quote=True)}') center/cover no-repeat;"
    elif bkg.get('kind') == 'gradient' and len(bkg.get('colors') or []) >= 2:
        bg_css = f"background:linear-gradient(180deg, {', '.join(bkg['colors'])});"
    else:
        bg_css = f"background:{(bkg.get('colors') or ['#000000'])[0]};"
    body = []
    if base_uri:
        # Затемнение поверх чужого фото: отдельный слой на весь кадр, над фоном и под shapes.
        body.append(f'<div style="position:absolute;left:0;top:0;width:{w}px;height:{h}px;'
                    f'background:{scrim_css(layout)};"></div>')
    body += [_shape_html(s, w, h) for s in layout.get('shapes') or []]
    for i, b in enumerate(layout.get('blocks') or []):
        t = texts[i] if i < len(texts) else ''
        if not isinstance(t, str) or not t.strip():
            continue
        shadow = bool(base_uri) and not b.get('bg') and _light_color(b.get('color'))
        body.append(_block_html(b, t, w, h, shadow=shadow))
    return (f'<!doctype html><html><head><meta charset="utf-8">{_fonts_link()}'
            f'<style>html,body{{width:{w}px;height:{h}px;margin:0;overflow:hidden}}body{{{bg_css}}}</style>'
            f'</head><body>{"".join(body)}<script>{FIT_JS}</script></body></html>')


def side_by_side(ref_uri, out_uri, title):
    """Простая страница: два изображения рядом одной высоты с подписями «Образец» и «Наша версия»."""
    return (f'<!doctype html><html><head><meta charset="utf-8"><title>{html.escape(title)}</title>'
            '<style>body{font-family:Inter,sans-serif;margin:32px;color:#111}h1{font-size:24px}'
            '.row{display:flex;gap:24px;align-items:flex-start}figure{margin:0}'
            'img{height:76vh;max-width:100%;border:1px solid #ddd;border-radius:6px}'
            'figcaption{text-align:center;margin-top:8px;color:#555}</style></head><body>'
            f'<h1>{html.escape(title)}</h1><div class="row">'
            f'<figure><img src="{html.escape(str(ref_uri), quote=True)}"><figcaption>Образец</figcaption></figure>'
            f'<figure><img src="{html.escape(str(out_uri), quote=True)}"><figcaption>Наша версия</figcaption></figure>'
            '</div></body></html>')


# ---------------- конвейер ----------------

def _default_fetch(url, path):
    import urllib.request
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    data = urllib.request.urlopen(req, timeout=60).read()
    Path(path).write_bytes(data)
    return path


def _base_prompt(layout):
    """Промпт для фото-основы: сцена без букв и брендов, зоны под текст спокойные и чистые.

    Зоны перечисляются словами (сверху, снизу, слева, справа, по центру) по блокам, где лежит
    текст — кроме logo и note. Без этого модель рисует буквы и логотипы на месте наших слов.
    """
    scene = str((layout.get('scene') or '')).strip()
    zones = []
    for b in layout.get('blocks') or []:
        if b.get('role') in ('logo', 'note'):
            continue
        cx = (b.get('x') or 0) + (b.get('w') or 0) / 2
        cy = (b.get('y') or 0) + (b.get('h') or 0) / 2
        place = 'top' if cy < 35 else 'bottom' if cy > 65 else 'middle'
        if cx < 35:
            place += ' left'
        elif cx > 65:
            place += ' right'
        zones.append(place)
    zone_text = ''
    if zones:
        zone_text = (' The zones where the ad words sit are calm, clean and empty: '
                     + '; '.join(zones) + '.')
    no_text = (' No letters, numbers, logos, brand names or watermarks anywhere in the image: '
               'no text, no brands, no logos.')
    return (f'{scene}.' if scene else 'A calm, clean scene.') + zone_text + no_text


def load_layout(out, ad_id, *, vision, ref_path):
    """Разметка образца из кеша out/<id>_layout.json; без файла модель зрения зовётся один раз.

    Разбор образца стоит денег, а шести направлениям нужна одна и та же разметка: поэтому
    готовый файл читается повторно. Битый кеш не мешает работе — разметка запрашивается заново.
    """
    cache = Path(out) / f'{ad_id}_layout.json'
    if cache.exists():
        try:
            return parse_layout(json.loads(cache.read_text(encoding='utf-8')))
        except (OSError, ValueError):
            pass
    layout = parse_layout(vision(layout_prompt(), ref_path))
    cache.write_text(json.dumps(layout, ensure_ascii=False, indent=1), encoding='utf-8')
    return layout


def adapt(ad, direction, *, vision, write, shot, out, language, truth, base=None, fetch=None):
    """Один объявление -> сборка нашей картинки: разметка, текст, политика, статус.

    Разметка берётся из кеша out/<id>_layout.json, иначе у модели зрения, и кешируется.
    Если нужна фотография и base не дан: статус needs_base с base_prompt, сборка на фоне
    для оценки раскладки. Текст длиннее разрешённого просят переписать один раз; что осталось
    длинным, не обрезается, а попадает в result['too_long']. Пишет out/<id>_<direction>.json.
    """
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    fetch = fetch or _default_fetch
    ref_path = out / f"{ad['id']}_ref.jpg"
    if not ref_path.exists():
        fetch(ad['img'], ref_path)
    layout = load_layout(out, ad['id'], vision=vision, ref_path=ref_path)
    prompt = copy_prompt(layout, direction, language, truth)
    texts = parse_copy(write(prompt), layout)
    long_blocks = over_length(layout, texts)
    if long_blocks:
        try:
            texts = parse_copy(write(prompt + shorten_note(layout, texts, long_blocks)), layout)
        except ValueError:
            pass  # второй ответ не разобрался: оставляем первый и честно помечаем длину
        long_blocks = over_length(layout, texts)
    role_map = {}
    for b, t in zip(layout['blocks'], texts):
        if isinstance(t, str) and t.strip():
            role_map.setdefault(b['role'], []).append(t)
    policy = policy_of(role_map)
    needs_base = bool(layout.get('needs_photo')) and not base
    w, h = size_of(layout)
    shot(f"{ad['id']}_{direction}", render_html(layout, texts, base_uri=None if needs_base else base), w, h)
    result = dict(ad=ad, direction=direction, layout=layout, texts=texts, policy=policy, too_long=long_blocks,
                  status='needs_base' if needs_base else ('policy' if policy else 'ok'))
    if needs_base:
        result['base_prompt'] = _base_prompt(layout)
    path = out / f"{ad['id']}_{direction}.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding='utf-8')
    return result


def adapt_set(ad, directions, **same_kwargs):
    """Шесть направлений одного образца: adapt на каждое, разметка одна и берётся из кеша.

    Ошибка одного направления не роняет остальные: для упавшего возвращается
    dict(status='error', error=текст, direction=...), файл <id>_<dir>.json не пишется.
    """
    results = []
    for direction in directions:
        try:
            results.append(adapt(ad, direction, **same_kwargs))
        except Exception as exc:  # noqa: BLE001 - одна ошибка не роняет остальные
            results.append(dict(status='error', error=str(exc), direction=direction))
    return results


# ---------------- страница сверки ----------------

STATUS_RU = {'ok': 'ок', 'needs_base': 'нужна основа', 'policy': 'замечания проверки', 'error': 'ошибка'}


def status_ru(result):
    """Подпись статуса для страницы сверки: ok или needs_base, замечания проверки, слишком длинно."""
    parts = [STATUS_RU.get(result.get('status'), str(result.get('status') or 'ок'))]
    if result.get('status') == 'error' and result.get('error'):
        parts.append(str(result['error']))
    for remark in result.get('policy') or []:
        parts.append('замечание: ' + str(remark))
    if result.get('too_long'):
        parts.append('слишком длинно: блоки ' + ', '.join(str(i) for i in result['too_long']))
    return '; '.join(parts)


def _page_style():
    return ('body{font-family:Inter,sans-serif;margin:12px;color:#111;max-width:100vw;overflow-x:hidden}'
            'h1{font-size:18px;margin:0 0 8px}'
            '.sample{border-top:1px solid #ddd;padding:10px 0}'
            '.sample h2{font-size:14px;font-weight:500;color:#555;margin:0 0 8px;word-break:break-all}'
            '.row{display:flex;flex-direction:column;gap:10px;min-width:0}'
            '.strip{display:flex;gap:10px;overflow-x:auto;padding-bottom:6px;min-width:0}'
            'figure{margin:0;flex:0 0 auto}'
            'img{display:block;height:44vh;max-height:400px;width:auto;max-width:100%;'
            'border:1px solid #ddd;border-radius:6px}'
            '.strip img{height:36vh;max-height:320px;max-width:none}'
            'figcaption{margin-top:6px;font-size:12px;color:#555;max-width:200px}'
            '@media (min-width:760px){.row{flex-direction:row;align-items:flex-start}'
            '.ref{flex:0 0 auto}.strip{flex:1 1 auto}}')


def set_page(results, out):
    """Пишет out/page.html: строка на образец, слева образец, дальше версии с подписью и статусом.

    Подписи по-русски и экранируются; пути относительные, ряд картинок прокручивается внутри
    страницы, поэтому на телефоне нет горизонтальной прокрутки. Возвращает путь страницы.
    """
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    order, by_ad = [], {}
    for result in results:
        ad = result.get('ad') or {}
        ad_id = str(ad.get('id') or '')
        if ad_id not in by_ad:
            by_ad[ad_id] = []
            order.append(ad_id)
        by_ad[ad_id].append(result)
    rows = []
    for ad_id in order:
        figures = []
        for result in by_ad[ad_id]:
            direction = str(result.get('direction') or '')
            caption = (direction + ' · ' if direction else '') + status_ru(result)
            name = f"{ad_id}_{direction}.png" if direction else f"{ad_id}.png"
            figures.append(f'<figure><img src="{html.escape(name, quote=True)}" alt="">'
                           f'<figcaption>{html.escape(caption)}</figcaption></figure>')
        ref = html.escape(f"{ad_id}_ref.jpg", quote=True)
        rows.append(f'<div class="sample"><h2>{html.escape(ad_id)}</h2><div class="row">'
                    f'<figure class="ref"><img src="{ref}" alt="">'
                    f'<figcaption>Образец</figcaption></figure>'
                    f'<div class="strip">{"".join(figures)}</div></div></div>')
    page = (f'<!doctype html><html lang="ru"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<title>Сверка образцов</title><style>' + _page_style() + '</style></head><body>'
            f'<h1>Сверка образцов: {len(order)} шт., версий {len(results)}</h1>{"".join(rows)}'
            '</body></html>')
    path = out / 'page.html'
    path.write_text(page, encoding='utf-8')
    return path


# ---------------- команды ----------------

def _chrome_shot(out, name, html_text, w, h):
    import subprocess
    from format_samples import kit
    page = Path(out) / f'{name}.html'
    page.write_text(html_text, encoding='utf-8')
    png = Path(out) / f'{name}.png'
    subprocess.run([kit.CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars',
                    '--force-device-scale-factor=1', f'--window-size={w},{h}',
                    '--virtual-time-budget=7000', '--allow-file-access-from-files',
                    f'--screenshot={png}', page.as_uri()], capture_output=True, timeout=120)
    return png


def cmd_adheart_top(a):
    ads = ads_from(a.dir)
    rows = top(ads, kind='static', niche=a.niche, per_domain=2, limit=a.top)
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=1, default=str))
        return 0
    for n, x in enumerate(rows, 1):
        first = ' '.join((x.get('body') or '').split())
        print(f'{n:>3}. {x["domain"]} · оценка {x["score"]:.1f} · дней {x["days"]} · {first[:90]}')
    print(f'Показано {len(rows)} объявлений: static, с оценкой AdHeart, не больше 2 на домен.')
    return 0


def _answer(call, prompt, key):
    """Зовёт текстовую модель с двумя повторами при ошибке вызова или пустом ответе.

    Ошибки вызова (в том числе AttributeError из copy_meaning._call при content=None) и ответы,
    из которых не вытащить блоки, повторяются с припиской «ответь JSON ещё раз»; после трёх
    попыток — понятный RuntimeError.
    """
    last = None
    for _ in range(3):
        try:
            data, _cost = call(prompt, key)
        except Exception as exc:  # noqa: BLE001 - сеть и разбор ответа: повтор
            last = exc
        else:
            blocks = data.get('blocks') if isinstance(data, dict) else None
            if isinstance(blocks, list) and blocks:
                return data
            last = ValueError('пустой или неразборчивый ответ модели')
        prompt = prompt + ('\n\nYour previous answer was empty or unparsable. Answer again with JSON only: '
                           '{"blocks":[{"i":<block index>,"text":"..."}]}.')
    raise RuntimeError('текстовая модель не ответила после трёх попыток: %s' % (last,))


def _adapt_env(a):
    """Общая подготовка команд adapt и adapt-set: объявление, пресеты и настоящие vision/write/shot.

    Возвращает (словарь, None) или (None, текст ошибки) для печати в stderr.
    """
    import copy_meaning
    import reference_vision
    ads = ads_from(a.dir)
    ad = next((x for x in ads if str(x.get('id')) == str(a.ad_id)), None)
    if ad is None:
        return None, f'нет объявления {a.ad_id} в {a.dir}'
    key = reference_vision.load_key()
    if not key:
        return None, 'нет ключа OpenRouter'
    language = json.loads((ROOT / 'presets' / 'product_language.json').read_text(encoding='utf-8'))
    truth = json.loads((ROOT / 'presets' / 'product_truth.json').read_text(encoding='utf-8'))
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    state = Path(a.state)

    def vision(prompt, path):
        res = reference_vision.run(prompt, [str(path)], state=state, kind='adapt',
                                   ref_id=ad['id'], max_cost=a.max_cost)
        return res['json']

    def write(prompt):
        return _answer(copy_meaning._call, prompt, key)

    def shot(name, html_text, w, h):
        return _chrome_shot(out, name, html_text, w, h)

    return dict(ad=ad, out=out, language=language, truth=truth, vision=vision, write=write, shot=shot), None


def _print_result(result):
    print(f"Статус: {result['status']}")
    if result['status'] == 'needs_base':
        print('base_prompt: ' + result['base_prompt'])
    if result.get('too_long'):
        print('Слишком длинно, оставлено как есть: блоки ' + ', '.join(str(i) for i in result['too_long']))


def cmd_adapt(a):
    env, error = _adapt_env(a)
    if error:
        print(error, file=sys.stderr)
        return 3
    result = adapt(env['ad'], a.direction, vision=env['vision'], write=env['write'], shot=env['shot'],
                   out=env['out'], language=env['language'], truth=env['truth'], base=a.base)
    _print_result(result)
    print(f'Записано: {env["out"] / (str(env["ad"]["id"]) + "_" + a.direction)}.json')
    return 0


def cmd_adapt_set(a):
    env, error = _adapt_env(a)
    if error:
        print(error, file=sys.stderr)
        return 3
    directions = [d.strip().upper() for d in str(a.directions).split(',') if d.strip()]
    unknown = [d for d in directions if d not in DIRECTIONS]
    if unknown or not directions:
        print('неизвестные направления: ' + ', '.join(unknown or ['(пусто)']), file=sys.stderr)
        return 3
    results = adapt_set(env['ad'], directions, vision=env['vision'], write=env['write'], shot=env['shot'],
                        out=env['out'], language=env['language'], truth=env['truth'], base=a.base)
    failed = 0
    for result in results:
        print(result['direction'] + ':')
        if result.get('status') == 'error':
            failed += 1
            print('Ошибка: ' + str(result.get('error') or 'неизвестно'))
        else:
            _print_result(result)
    if failed:
        print(f'Ошибок {failed} из {len(results)}: файлы не записаны для '
              + ', '.join(str(r.get('direction')) for r in results if r.get('status') == 'error'),
              file=sys.stderr)
        return 1
    print(f'Записано {len(results)} версий в {env["out"]}; разметка одна: '
          f'{env["out"] / (str(env["ad"]["id"]) + "_layout")}.json')
    return 0


def cmd_adapt_page(a):
    out = Path(a.out).resolve()
    results = []
    for path in sorted(out.glob('*_??.json')):
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict) or not data.get('ad'):
            continue
        data.setdefault('direction', path.stem.rsplit('_', 1)[-1])
        results.append(data)
    if not results:
        print(f'нет версий *_??.json в {out}', file=sys.stderr)
        return 3

    def order(r):
        direction = r.get('direction')
        return (str((r.get('ad') or {}).get('id') or ''),
                DIRECTIONS.index(direction) if direction in DIRECTIONS else len(DIRECTIONS))
    results.sort(key=order)
    print(f'Записано: {set_page(results, out)}')
    return 0


def cmd_adapt_bases(a):
    """Заказ фото-основ под подписи: партия pain_matrix из разметок с needs_photo.

    Читает *_layout.json в --out, для каждой с needs_photo собирает item через _base_prompt
    (id BS_<номер>_v1_<ratio>, model chatgpt_imagegen, est_credits=0, scene_source=adapt:<ad_id>),
    прогоняет pain_matrix.preflight, печатает итог и пишет --gen-root/out/<batch-id>/batch.json,
    если папки партии ещё нет. Картинки не заказывает — только печатает строку factory gen.
    Код 2, если партия уже существует (ничего не перезаписывается).
    """
    import pain_matrix as pm
    from datetime import datetime
    out = Path(a.out).resolve()
    bdir = Path(a.gen_root).resolve() / 'out' / a.batch_id
    if bdir.exists():
        print(f'партия {a.batch_id} уже есть: {bdir}', file=sys.stderr)
        return 2
    rows = []
    for path in sorted(out.glob('*_layout.json')):
        try:
            layout = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if isinstance(layout, dict) and layout.get('needs_photo'):
            rows.append((path.name[:-len('_layout.json')], layout))
    if not rows:
        print(f'нет разметок с needs_photo в {out}', file=sys.stderr)
        return 3
    items = []
    for i, (ad_id, layout) in enumerate(rows):
        ratio = _nearest_ratio(layout.get('ratio_w'), layout.get('ratio_h'))
        prompt = _base_prompt(layout)
        copy = dict(hook='', sub='', cta='', labels=[], story=None, awareness='PA')
        approved = dict(strings=[], **copy)
        items.append(dict(
            index=i, id=f'BS_{i + 1:03d}_v1_' + ratio.replace(':', 'x'),
            concept='BASES', angle='identity_theft', format='base', hook='no text',
            style='pain_matrix', persona=None, model='chatgpt_imagegen', ratio=ratio, prompt=prompt,
            params={}, est_credits=0, risk_flags=[], refs=[], hook_id=None, copy=copy,
            scene_source='adapt:' + ad_id,
            copy_approval=dict(reviewer=a.reviewer, evidence=a.evidence, copy=approved,
                               sha256=pm.digest(approved)),
            request_review=dict(reviewed_by=a.reviewer, evidence=a.evidence,
                                request_sha256=pm.digest(dict(model='chatgpt_imagegen',
                                                              payload=dict(prompt=prompt, aspect_ratio=ratio))),
                                visible_text=[], spoken_text=[])))
    batch = dict(batch_id=a.batch_id, created=datetime.now().astimezone().isoformat(timespec='seconds'),
                 prefix='BS', est_credits=0, items=items, mode='pain_matrix', note=a.evidence)
    print('проверки:', pm.preflight(batch, bdir))
    bdir.mkdir(parents=True, exist_ok=True)
    (bdir / 'batch.json').write_text(json.dumps(batch, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'Записано: {bdir / "batch.json"}')
    print(f'python factory.py gen --batch {bdir} --confirm-images N')
    return 0


def register(actions):
    """Команды factory: adheart-top (только чтение), adapt, adapt-set, adapt-page и adapt-bases.

    adapt и adapt-set тратят на зрение и текст; adapt-page только собирает страницу сверки;
    adapt-bases планирует партию фото-основ и денег не тратит.
    """
    p = actions.add_parser('adheart-top', help='top объявлений AdHeart по оценке: номер, домен, оценку, дни, начало текста; денег не тратит')
    p.add_argument('--dir', required=True, help='папка с сохранёнными поисками *__*.json')
    p.add_argument('--niche', help='оставить только эту нишу')
    p.add_argument('--top', type=int, default=30, help='сколько показать (по умолчанию 30)')
    p.add_argument('--json', action='store_true', help='вывести строки как JSON')
    p.set_defaults(fn=cmd_adheart_top)

    q = actions.add_parser('adapt', help='собрать нашу картинку по образцу объявления AdHeart')
    q.add_argument('ad_id', help='идентификатор объявления из adheart-top')
    q.add_argument('--dir', required=True, help='папка с сохранёнными поисками *__*.json')
    q.add_argument('--direction', required=True, choices=list(DIRECTIONS), help='код направления: SP, SC, LK, DB, FS, ID')
    q.add_argument('--out', default=str(ROOT / 'out' / 'adapt'), help='куда писать результат')
    q.add_argument('--state', default=str(ROOT / 'state'), help='папка состояния (журнал трат)')
    q.add_argument('--base', help='готовая фотография-основа для кадра')
    q.add_argument('--max-cost', type=float, default=0.05, help='потолок трат на один запрос к зрению')
    q.set_defaults(fn=cmd_adapt)

    r = actions.add_parser('adapt-set', help='шесть направлений одного образца: разметка одна, из кеша')
    r.add_argument('ad_id', help='идентификатор объявления из adheart-top')
    r.add_argument('--dir', required=True, help='папка с сохранёнными поисками *__*.json')
    r.add_argument('--out', required=True, help='куда писать результат')
    r.add_argument('--directions', default=','.join(DIRECTIONS), help='коды направлений через запятую (по умолчанию все шесть)')
    r.add_argument('--state', default=str(ROOT / 'state'), help='папка состояния (журнал трат)')
    r.add_argument('--base', help='готовая фотография-основа для кадра')
    r.add_argument('--max-cost', type=float, default=0.05, help='потолок трат на один запрос к зрению')
    r.set_defaults(fn=cmd_adapt_set)

    s = actions.add_parser('adapt-page', help='страница сверки из всех версий *_??.json в папке; денег не тратит')
    s.add_argument('--out', required=True, help='папка с образцами и версиями; туда пишется page.html')
    s.set_defaults(fn=cmd_adapt_page)

    t = actions.add_parser('adapt-bases', help='заказ фото-основ под подписи: партия pain_matrix из разметок needs_photo; без картинок')
    t.add_argument('--out', required=True, help='папка с образцами и разметками *_layout.json')
    t.add_argument('--batch-id', required=True, help='идентификатор партии, например BS-20260101-01')
    t.add_argument('--gen-root', required=True, help='корень генерации: туда пишется out/<batch-id>/batch.json')
    t.add_argument('--reviewer', required=True, help='кто утверждает копирайт')
    t.add_argument('--evidence', required=True, help='основание утверждения; без него argparse отказывает')
    t.set_defaults(fn=cmd_adapt_bases)