# -*- coding: utf-8 -*-
"""Lesson 13 local route: an infographic / chart / diagram drawn by the local Chromium engine with exact text (0 credits).

Eight skeletons taken from the lesson's reference posters (`presets/infographics.json → skeletons`). Every visible string is an
element with `data-text` sitting on an element whose own computed background is the colour really behind it (bands, layers, tiles,
chips), so the contrast check reads true colours. Shapes that carry numbers are drawn from those numbers (ring share, bar height);
shapes without numbers (ridges, blobs, icons) are decoration and show no values.

QA on the delivered PNG, as in lesson 7 (`diagnostic_render`): technical, layout (DOM overflow, overlaps, minimum type size),
contrast (≥ 4.5 for every string), provenance (the idea's gate: quiz / hook / dossier / product-truth origin of every string, lint),
text (full-frame OCR token set + ordered OCR of every string's crop cut from the PNG).
Verdicts bind to the PNG SHA-256 and come only from a human.
"""
from __future__ import annotations

import base64
import html
import math
from pathlib import Path
import shutil

from core import HERE, read_json, write_json, state_lock, now_iso, unattended
from anim_compile import file_hash
from static_ratios import ALL as RATIOS
from diagnostic_render import contrast, crop_png, proof_sheet, aggregate
from lesson_models import digest

FONTS = {'Sans': 'Geist-Regular.ttf', 'SansB': 'Geist-Bold.ttf', 'Cond': 'BarlowCondensed-Bold.ttf',
         'Serif': 'SourceSerif4-Regular.ttf', 'Slab': 'ZillaSlab-SemiBold.ttf'}
MIN_TEXT = 0.024            # smallest type as a share of the width (26 px at 1080): Windows OCR reads it reliably

IFIT = r'''
window.diagMeasure=async()=>{
 await document.fonts.ready;
 const fits=e=>e.scrollWidth<=e.clientWidth+1&&e.scrollHeight<=e.clientHeight+1;
 for(let pass=0;pass<2;pass++)for(const e of document.querySelectorAll('[data-max]')){let s=pass?Math.round(parseFloat(e.style.fontSize)||Number(e.dataset.max)):Number(e.dataset.max);for(;s>=Number(e.dataset.min);s--){e.style.fontSize=s+'px';if(fits(e))break}}
 const box=e=>{const r=e.getBoundingClientRect();return [r.x,r.y,r.width,r.height]};
 const parts=[...document.querySelectorAll('[data-part]')].map(e=>({part:e.dataset.part,box:box(e),overflow:!fits(e),font_px:parseFloat(getComputedStyle(e).fontSize),
   outside:(()=>{const r=e.getBoundingClientRect();return r.x<-1||r.y<-1||r.right>innerWidth+1||r.bottom>innerHeight+1})()}));
 const inter=(a,b)=>Math.min(a[0]+a[2],b[0]+b[2])>Math.max(a[0],b[0])+1&&Math.min(a[1]+a[3],b[1]+b[3])>Math.max(a[1],b[1])+1;
 const top=parts.filter(p=>['headline','subtitle','chart','source','cta'].includes(p.part));
 const overlaps=top.some((a,i)=>top.slice(i+1).some(b=>inter(a.box,b.box)));
 const tiny=[...document.querySelectorAll('[data-text]')].some(e=>parseFloat(getComputedStyle(e).fontSize)<Number(document.body.dataset.minpx));
 const tight=e=>{const w=document.createTreeWalker(e,NodeFilter.SHOW_TEXT);let n,x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;while(n=w.nextNode()){const r=document.createRange();r.selectNodeContents(n);for(const q of r.getClientRects()){if(!q.width)continue;x0=Math.min(x0,q.left);y0=Math.min(y0,q.top);x1=Math.max(x1,q.right);y1=Math.max(y1,q.bottom)}}return [x0,y0,x1-x0,y1-y0]};
 const texts=[...document.querySelectorAll('[data-text]')].map(e=>({text:e.dataset.text,box:tight(e),overflow:!fits(e),ebox:box(e),html:e.outerHTML}));
 // every visible character must belong to a copy element: no stray HTML text, no SVG <text>
 const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let stray=0,node;
 while(node=walker.nextNode()){if(!node.textContent.trim())continue;const host=node.parentElement;if(host.closest('script,style'))continue;if(!host.closest('[data-text]'))stray++}
 stray+=document.querySelectorAll('svg text').length;
 // strings must not touch each other: an overlap would make two strings one OCR line
 const clash=texts.some((a,i)=>texts.slice(i+1).some(b=>inter(a.box,b.box)));
 // a string drawn later must not lie over an earlier string's glyphs with its own box (an opaque chip hides text)
 const covered=texts.some((a,i)=>texts.slice(i+1).some(b=>inter(a.box,b.ebox)));
 const alpha=c=>{const m=c.match(/rgba?\(([^)]+)\)/);if(!m)return 1;const p=m[1].split(',');return p.length>3?parseFloat(p[3]):1};
 const behind=e=>{let x=e;while(x&&x.nodeType===1){const cs=getComputedStyle(x);if(alpha(cs.backgroundColor)>=.5)return cs.backgroundColor;x=x.parentElement}return 'rgb(255, 255, 255)'};
 const shown=[...document.querySelectorAll('[data-text]')].map((e,i)=>({...texts[i],color:getComputedStyle(e).color,bg:behind(e),own_bg:alpha(getComputedStyle(e).backgroundColor)>=.5}));
 const textOverflow=shown.some(t=>t.overflow);
 return {method:'chromium-dom/infographic57',parts,texts:shown,overlaps,clash,covered,tiny,text_overflow:textOverflow,stray,
   overflow:overlaps||clash||covered||tiny||textOverflow||stray>0||parts.some(p=>p.overflow||p.outside)};
};
'''


def font_face(name):
    data = base64.b64encode((HERE / 'assets/fonts' / FONTS[name]).read_bytes()).decode()
    return f"@font-face{{font-family:{name};src:url(data:font/ttf;base64,{data}) format('truetype')}}"


def ink_on(colour):
    """Near-black or white, whichever reads better on this background."""
    return '#111111' if contrast('#111111', colour) >= contrast('#ffffff', colour) else '#ffffff'


def safe(colour, need=4.6):
    """The same hue darkened just enough for black or white text to reach the contrast threshold."""
    c = colour
    for _ in range(30):
        if max(contrast('#111111', c), contrast('#ffffff', c)) >= need:
            return c
        c = darker(c, 0.93)
    return c


def esc(text):
    return html.escape(str(text), quote=True)


class Page:
    """Absolute-positioned HTML pieces in pixels; every string is one fitted element."""

    def __init__(self, W, H, pal):
        self.W, self.H, self.pal = W, H, pal
        self.minpx = round(W * MIN_TEXT)
        self.parts, self.svg, self.under = [], [], []

    def text(self, value, x, y, w, h, size, *, font='Sans', colour=None, bg=None, align='center', valign='center',
             part=None, upper=False, weight=None, radius=0, border=None, pad=0.0, lh=1.08, minsize=None):
        core = [ch for ch in str(value) if not ch.isspace()]
        if font == 'Cond' and core and sum(ch.isdigit() or ch in '%$+.,' for ch in core) / len(core) >= 0.5:
            font = 'SansB'                     # Windows OCR misreads condensed digits and % (10+ → io, 95% → 390)
        colour = colour or (ink_on(bg) if bg else self.pal['ink'])
        x, y, w, h = round(x), round(y), round(w), round(h)
        style = (f"left:{x}px;top:{y}px;width:{w}px;height:{h}px;font-family:{font};color:{colour};"
                 f"justify-content:{ {'left': 'flex-start', 'center': 'center', 'right': 'flex-end'}[align]};text-align:{align};"
                 f"align-items:{ {'top': 'flex-start', 'center': 'center', 'bottom': 'flex-end'}[valign]};line-height:{lh};"
                 f"padding:{pad * size:.1f}px {pad * size * 1.4:.1f}px;border-radius:{radius}px;")
        if bg:
            style += f'background:{bg};'
        if border:
            style += f'border:{border};'
        if upper:
            style += 'text-transform:uppercase;letter-spacing:.01em;'
        if weight:
            style += f'font-weight:{weight};'
        attrs = f' data-part="{part}"' if part else ''
        low = max(self.minpx, round(minsize)) if minsize else self.minpx
        self.parts.append(('t', f'<div class="t"{attrs} style="{style}" data-text="{esc(value)}" data-max="{max(round(size), low)}" '
                                f'data-min="{low}">{esc(value)}</div>'))

    def box(self, x, y, w, h, bg, *, radius=0, extra='', part=None):
        attrs = f' data-part="{part}"' if part else ''
        self.parts.append(('b', f'<div class="b"{attrs} style="left:{x:.1f}px;top:{y:.1f}px;width:{w:.1f}px;height:{h:.1f}px;'
                                f'background:{bg};border-radius:{radius}px;{extra}"></div>'))

    def image(self, path, x=0, y=0, w=None, h=None):
        """A photographic plate under everything (object-fit cover), embedded so the page has no outside reference."""
        data = base64.b64encode(Path(path).read_bytes()).decode()
        w, h = w or self.W, h or self.H
        self.under.append(f'<img class="plate" alt="" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px" '
                          f'src="data:image/png;base64,{data}">')

    def shape(self, svg):
        self.svg.append(svg)

    def html(self, extra_css='', only=None):
        """The whole page; only=n keeps the n-th string alone on the full backdrop, only=-1 drops every string."""
        fonts = ''.join(font_face(n) for n in FONTS)
        css = (fonts + f"*{{box-sizing:border-box}}html,body{{margin:0;width:{self.W}px;height:{self.H}px;overflow:hidden}}"
               f"body{{background:{self.pal['paper']};position:relative;font-family:Sans}}"
               ".t{position:absolute;display:flex;overflow:hidden;word-break:normal;overflow-wrap:normal;hyphens:none}"
               ".b{position:absolute}svg.layer{position:absolute;left:0;top:0}.plate{position:absolute;object-fit:cover}" + extra_css)
        svg = (f'<svg class="layer" width="{self.W}" height="{self.H}" viewBox="0 0 {self.W} {self.H}" '
               f'xmlns="http://www.w3.org/2000/svg">{"".join(self.svg)}</svg>')
        return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><style>{css}</style><script>{IFIT}</script></head>'
                f'<body data-minpx="{self.minpx}">{"".join(self.under)}{svg}{"".join(self.layers(only))}</body></html>')

    def layers(self, only=None):
        out, n = [], -1
        for kind, piece in self.parts:
            if kind == 't':
                n += 1
                if only is not None and only != n:
                    continue
            out.append(piece)
        return out


# ---------------------------------------------------------------- small drawing helpers


def phone_icon(cx, cy, s, colour, opacity=1.0):
    """A handset glyph centred at (cx, cy), height s."""
    k = s / 24
    return (f'<g transform="translate({cx - 12 * k:.1f},{cy - 12 * k:.1f}) scale({k:.3f})" fill="{colour}" opacity="{opacity}">'
            '<path d="M6.6 10.8c1.4 2.8 3.8 5.1 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.1.4 2.3.6 3.6.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1'
            'C10.6 21 3 13.4 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.5.6 3.6.1.3 0 .7-.2 1L6.6 10.8z"/></g>')


def waves(cx, cy, s, n, colour):
    """n call-wave arcs to the upper right of a phone at (cx, cy)."""
    out = []
    for i in range(n):
        r = s * (0.55 + 0.28 * i)
        a0, a1 = math.radians(-80), math.radians(-10)
        x0, y0 = cx + r * math.cos(a0), cy + r * math.sin(a0)
        x1, y1 = cx + r * math.cos(a1), cy + r * math.sin(a1)
        out.append(f'<path d="M{x0:.1f},{y0:.1f} A{r:.1f},{r:.1f} 0 0 1 {x1:.1f},{y1:.1f}" fill="none" stroke="{colour}" '
                   f'stroke-width="{max(3, s * 0.09):.1f}" stroke-linecap="round"/>')
    return ''.join(out)


def sheets(cx, cy, s, n, colour, paper):
    """n stacked list sheets (a listing page) behind a point."""
    out = []
    for i in range(n):
        x, y = cx - s * 0.5 + i * s * 0.16, cy - s * 0.62 + i * s * 0.12
        out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{s * 0.78:.1f}" height="{s:.1f}" rx="{s * 0.06:.1f}" fill="{paper}" '
                   f'stroke="{colour}" stroke-width="3"/>')
        for j in range(4):
            ly = y + s * (0.2 + 0.18 * j)
            out.append(f'<line x1="{x + s * 0.12:.1f}" y1="{ly:.1f}" x2="{x + s * 0.62:.1f}" y2="{ly:.1f}" stroke="{colour}" '
                       f'stroke-width="3" stroke-linecap="round" opacity=".7"/>')
    return ''.join(out)


def blob(cx, cy, r, seed, colour, opacity):
    """A soft irregular closed shape (decoration, no values)."""
    pts = []
    for k in range(10):
        a = 2 * math.pi * k / 10
        rr = r * (0.82 + 0.18 * math.sin(seed * 1.7 + k * 2.3) * math.cos(seed + k * 0.9))
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d = f'M{(pts[0][0] + pts[1][0]) / 2:.1f},{(pts[0][1] + pts[1][1]) / 2:.1f}'
    for i in range(10):
        p1, p2 = pts[(i + 1) % 10], pts[(i + 2) % 10]
        d += f' Q{p1[0]:.1f},{p1[1]:.1f} {(p1[0] + p2[0]) / 2:.1f},{(p1[1] + p2[1]) / 2:.1f}'
    return f'<path d="{d} Z" fill="{colour}" opacity="{opacity}"/>'


def ridge_path(x, base, w, h, seed):
    """A smooth multi-peak ridge between x and x+w on the baseline `base`, peak height up to h (decoration, no values)."""
    centres = [0.22 + 0.5 * ((seed * 0.37) % 1), 0.15 + 0.7 * ((seed * 0.61 + 0.3) % 1), 0.5 + 0.35 * math.sin(seed * 1.3)]
    amps = [1.0, 0.55 + 0.3 * ((seed * 0.29) % 1), 0.35 + 0.25 * ((seed * 0.53) % 1)]
    widths = [0.09 + 0.04 * ((seed * 0.41) % 1), 0.07, 0.12]
    pts = []
    for i in range(61):
        t = i / 60
        v = sum(a * math.exp(-((t - c) ** 2) / (2 * s ** 2)) for c, a, s in zip(centres, amps, widths))
        pts.append((x + t * w, base - min(1.0, v) * h))
    d = f'M{x:.1f},{base:.1f} ' + ' '.join(f'L{px:.1f},{py:.1f}' for px, py in pts) + f' L{x + w:.1f},{base:.1f} Z'
    return d


def darker(colour, k=0.72):
    r, g, b = (int(colour[i:i + 2], 16) for i in (1, 3, 5))
    return '#%02x%02x%02x' % (int(r * k), int(g * k), int(b * k))


# ---------------------------------------------------------------- skeletons


def layout(page, inf, texts_by_role):
    """Headline, optional subtitle, source line and CTA; returns the chart box (x, y, w, h)."""
    W, H, pal = page.W, page.H, page.pal
    pad = W * 0.06
    head_font = pal.get('head_font', 'SansB')
    upper = head_font == 'Cond'
    title = texts_by_role['title'][0]
    page.text(title, pad, H * 0.04, W - 2 * pad, H * 0.15, W * (0.08 if upper else 0.07), font=head_font, part='headline',
              upper=upper, lh=1.02, minsize=W * 0.04)
    top = H * 0.205
    if texts_by_role.get('subtitle'):
        page.text(texts_by_role['subtitle'][0], pad, H * 0.195, W - 2 * pad, H * 0.05, W * 0.04, font='SansB', colour=pal['muted'],
                  part='subtitle')
        top = H * 0.255
    bottom = H * 0.82
    if texts_by_role.get('source'):
        page.text(texts_by_role['source'][0], pad, H * 0.828, W - 2 * pad, H * 0.045, W * 0.027, colour=pal['muted'], part='source',
                  lh=1.15)
    cta = texts_by_role['cta'][0]
    cta_bg = safe(pal['cta'])
    page.text(cta, W * 0.2, H * 0.888, W * 0.6, H * 0.07, W * 0.045, font='SansB', bg=cta_bg, colour=ink_on(cta_bg),
              part='cta', radius=999, upper=upper)
    if pal.get('frame'):
        page.shape(f'<rect x="{W * 0.025:.1f}" y="{W * 0.025:.1f}" width="{W * 0.95:.1f}" height="{H - W * 0.05:.1f}" fill="none" '
                   f'stroke="{pal["line"]}" stroke-width="2"/>')
    return pad, top, W - 2 * pad, bottom - top


def draw_level_ladder(page, inf, t, box):
    """Rows bottom → top as full-width level bands with an arrow end; more call glyphs on higher levels (decoration);
    a fact as a stat strip above the ladder."""
    x0, y0, cw, ch = box
    pal, W = page.pal, page.W
    rows = t.get('row', [])
    n = len(rows)
    if t.get('fact_value'):
        sh = min(ch * 0.2, W * 0.15)
        page.box(x0, y0, cw, sh, pal['paper'], radius=18, extra=f'border:3px solid {pal["ink"]}')
        page.text(t['fact_value'][0], x0 + 12, y0 + 8, cw * 0.32, sh - 16, W * 0.1, font='Cond', bg=pal['paper'])
        page.text(t['fact_label'][0], x0 + cw * 0.34, y0 + 8, cw * 0.64 - 12, sh - 16, W * 0.045, font='SansB', bg=pal['paper'],
                  align='left')
        y0, ch = y0 + sh + ch * 0.04, ch - sh - ch * 0.04
    gap = ch * 0.025
    rh = min((ch - gap * (n - 1)) / n, W * 0.16)
    total = n * rh + (n - 1) * gap
    start = y0 + (ch - total) / 2
    for i, label in enumerate(rows):           # i = 0 is the lowest level, drawn at the bottom
        y = start + total - (i + 1) * rh - i * gap
        indent = cw * 0.05 * (n - 1 - i)
        colour = safe(pal['series'][i % len(pal['series'])])
        w = cw - indent
        page.shape(f'<path d="M{x0 + indent:.1f},{y:.1f} L{x0 + w + indent - rh * 0.35:.1f},{y:.1f} L{x0 + w + indent:.1f},{y + rh / 2:.1f} '
                   f'L{x0 + w + indent - rh * 0.35:.1f},{y + rh:.1f} L{x0 + indent:.1f},{y + rh:.1f} Z" fill="{colour}"/>')
        page.box(x0 + indent + rh * 0.12, y + rh * 0.14, w * 0.42, rh * 0.72, colour, radius=10)
        page.text(label, x0 + indent + rh * 0.12, y + rh * 0.14, w * 0.42, rh * 0.72, W * 0.065, font='Cond', bg=colour,
                  align='left', upper=True)
        count = round(9 * (i / (n - 1)) ** 1.3) if n > 1 else 0
        size = rh * 0.42
        for k in range(count):
            cx = x0 + indent + w - rh * 0.55 - k * size * 1.15
            page.shape(phone_icon(cx, y + rh / 2, size, ink_on(colour), 0.85))


def draw_ridgeline(page, inf, t, box):
    x0, y0, cw, ch = box
    pal, W = page.pal, page.W
    rows = t.get('row', [])
    n = len(rows)
    pitch = min(ch / (n + 0.4), W * 0.19)
    total = pitch * n
    start = y0 + (ch - total) / 2 + pitch * 0.2
    lx, lw = x0, cw * 0.36
    rx, rw = x0 + cw * 0.38, cw * 0.62
    page.shape(f'<rect x="{rx - 6:.1f}" y="{start - pitch * 0.4:.1f}" width="{rw + 12:.1f}" height="{total + pitch * 0.45:.1f}" rx="16" '
               f'fill="#ffffff" stroke="{pal["line"]}" stroke-width="2"/>')
    for k in range(1, 5):
        gx = rx + rw * k / 5
        page.shape(f'<line x1="{gx:.1f}" y1="{start - pitch * 0.3:.1f}" x2="{gx:.1f}" y2="{start + total:.1f}" '
                   f'stroke="{pal["line"]}" stroke-width="2" stroke-dasharray="4 8"/>')
    for i, label in enumerate(rows):
        base = start + (i + 1) * pitch - pitch * 0.12
        colour = pal['series'][i % len(pal['series'])]
        page.shape(f'<path d="{ridge_path(rx + 8, base, rw - 16, pitch * 1.25, i + 1)}" fill="{colour}" fill-opacity=".85" '
                   f'stroke="{darker(colour)}" stroke-width="3"/>')
        page.shape(f'<line x1="{rx + 8:.1f}" y1="{base:.1f}" x2="{rx + rw - 8:.1f}" y2="{base:.1f}" stroke="{darker(colour)}" stroke-width="2"/>')
        page.text(label, lx, base - pitch * 0.78, lw, pitch * 0.7, W * 0.042, font='SansB', bg=pal['paper'], align='right')


def draw_quadrant_map(page, inf, t, box):
    x0, y0, cw, ch = box
    pal, W = page.pal, page.W
    cap_h, chip_h, side = W * 0.05, W * 0.075, cw * 0.19
    s = min(cw - 2 * side - 20, ch - 2 * cap_h - 2 * chip_h - 30)
    sx, sy = x0 + (cw - s) / 2, y0 + cap_h + chip_h + 12 + (ch - (s + 2 * cap_h + 2 * chip_h + 24)) / 2
    cx, cy = sx + s / 2, sy + s / 2
    page.text(t['axis_caption_y'][0], x0, sy - chip_h - cap_h - 10, cw, cap_h, W * 0.032, font='SansB', colour=pal['muted'],
              bg=pal['paper'])
    page.text(t['axis_caption_x'][0], x0, sy + s + chip_h + 12, cw, cap_h, W * 0.032, font='SansB', colour=pal['muted'],
              bg=pal['paper'])
    for q, (qx, qy) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
        page.shape(blob(cx + qx * s * 0.25, cy + qy * s * 0.25, s * 0.22, q + 2, pal['series'][q], 0.62))
    page.shape(f'<line x1="{sx:.1f}" y1="{cy:.1f}" x2="{sx + s:.1f}" y2="{cy:.1f}" stroke="{pal["ink"]}" stroke-width="3" stroke-dasharray="12 9"/>'
               f'<line x1="{cx:.1f}" y1="{sy:.1f}" x2="{cx:.1f}" y2="{sy + s:.1f}" stroke="{pal["ink"]}" stroke-width="3" stroke-dasharray="12 9"/>')
    a = s * 0.025
    page.shape(f'<path d="M{sx + s:.1f},{cy:.1f} l{-2 * a:.1f},{-a:.1f} v{2 * a:.1f} Z M{sx:.1f},{cy:.1f} l{2 * a:.1f},{-a:.1f} v{2 * a:.1f} Z '
               f'M{cx:.1f},{sy:.1f} l{-a:.1f},{2 * a:.1f} h{2 * a:.1f} Z M{cx:.1f},{sy + s:.1f} l{-a:.1f},{-2 * a:.1f} h{2 * a:.1f} Z" fill="{pal["ink"]}"/>')
    if inf.get('figures', True):
        icon = s * 0.13
        for qx in (-1, 1):
            for qy in (-1, 1):
                px, py = cx + qx * s * 0.25, cy + qy * s * 0.25
                if qx > 0:
                    page.shape(sheets(px - icon * 0.15, py + icon * 0.1, icon * 1.15, 3, pal['ink'], pal['paper']))
                page.shape(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{icon * 0.62:.1f}" fill="{pal["paper"]}" stroke="{pal["ink"]}" stroke-width="3"/>')
                page.shape(phone_icon(px, py, icon * 0.78, pal['ink']))
                if qy < 0:
                    page.shape(waves(px + icon * 0.1, py - icon * 0.1, icon * 0.75, 3, pal['ink']))
    page.text(t['axis_high_y'][0], cx - cw * 0.3, sy - chip_h - 6, cw * 0.6, chip_h, W * 0.04, font='SansB', bg=pal['paper'],
              radius=12, border=f'2px solid {pal["ink"]}')
    page.text(t['axis_low_y'][0], cx - cw * 0.3, sy + s + 6, cw * 0.6, chip_h, W * 0.04, font='SansB', bg=pal['paper'],
              radius=12, border=f'2px solid {pal["ink"]}')
    page.text(t['axis_low_x'][0], x0, cy - chip_h, side, chip_h * 2, W * 0.036, font='SansB', bg=pal['paper'], radius=12,
              border=f'2px solid {pal["ink"]}')
    page.text(t['axis_high_x'][0], x0 + cw - side, cy - chip_h, side, chip_h * 2, W * 0.036, font='SansB', bg=pal['paper'],
              radius=12, border=f'2px solid {pal["ink"]}')


def draw_pyramid(page, inf, t, box):
    x0, y0, cw, ch = box
    pal, W = page.pal, page.W
    rows = t.get('row', [])
    n = len(rows)
    gap = ch * 0.018
    lh = min((ch - gap * (n - 1)) / n, W * 0.15)
    total = n * lh + (n - 1) * gap
    start = y0 + (ch - total) / 2
    top_w, bot_w = cw * 0.4, cw
    for i, label in enumerate(rows):           # i = 0 is the bottom layer
        yb = start + total - i * (lh + gap)
        yt = yb - lh
        f_b = (i * (lh + gap)) / total
        f_t = (i * (lh + gap) + lh) / total
        wb = bot_w - (bot_w - top_w) * f_b
        wt = bot_w - (bot_w - top_w) * f_t
        cx = x0 + cw / 2
        colour = safe(pal['series'][i % len(pal['series'])])
        page.shape(f'<path d="M{cx - wb / 2:.1f},{yb:.1f} L{cx + wb / 2:.1f},{yb:.1f} L{cx + wt / 2:.1f},{yt:.1f} L{cx - wt / 2:.1f},{yt:.1f} Z" '
                   f'fill="{colour}"/>')
        inner = wt * 0.86
        page.box(cx - inner / 2, yt + lh * 0.14, inner, lh * 0.72, colour)
        page.text(label, cx - inner / 2, yt + lh * 0.14, inner, lh * 0.72, W * 0.05, font='SansB', bg=colour, upper=True)


def draw_venn(page, inf, t, box):
    x0, y0, cw, ch = box
    pal, W = page.pal, page.W
    rows = t.get('row', [])
    n = len(rows)
    s = min(cw, ch)
    cx, cy = x0 + cw / 2, y0 + ch / 2
    if n == 4:
        d, r = s * 0.2, s * 0.3
        centres = [(cx - d, cy - d), (cx + d, cy - d), (cx - d, cy + d), (cx + d, cy + d)]
        outer = [(-1, -1), (1, -1), (-1, 1), (1, 1)]
    else:
        d, r = s * 0.2, s * 0.31
        centres = [(cx + d * math.cos(math.radians(a)), cy + d * math.sin(math.radians(a))) for a in (-90, 30, 150)]
        outer = [(0, -1), (0.87, 0.5), (-0.87, 0.5)]
    for i, (px, py) in enumerate(centres):
        colour = pal['series'][i % len(pal['series'])]
        page.shape(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{r:.1f}" fill="{colour}" fill-opacity=".55" stroke="{pal["line"]}" stroke-width="4"/>')
    cw_chip, ch_chip = s * 0.4, W * 0.08
    for i, label in enumerate(rows):
        px, py = centres[i]
        ox, oy = outer[i]
        lx, ly = px + ox * r * 0.42, py + oy * r * 0.5
        page.text(label, lx - cw_chip / 2, ly - ch_chip / 2, cw_chip, ch_chip, W * 0.038, font='SansB', bg='#ffffff', radius=16,
                  border=f'3px solid {pal["line"]}', pad=0.2)
    if t.get('center'):
        page.text(t['center'][0], cx - s * 0.2, cy - W * 0.05, s * 0.4, W * 0.1, W * 0.04, font='SansB', bg=pal['line'],
                  colour='#ffffff' if contrast('#ffffff', pal['line']) >= 4.5 else '#111111', radius=18, upper=True, lh=1.0)


def draw_donut_stat(page, inf, t, box, facts):
    x0, y0, cw, ch = box
    pal, W = page.pal, page.W
    n = len(facts)
    vertical = page.H / page.W > 1.5 and n > 1
    cols = 1 if vertical or n == 1 else n
    slot_w = cw / cols
    label_h = W * 0.13
    rows_n = n if vertical else 1
    d = min(slot_w * 0.82, (ch - rows_n * (label_h + 34)) / rows_n)
    for i, f in enumerate(facts):
        col, row = (0, i) if vertical else (i, 0)
        block_h = d + label_h + 34
        top = y0 + (ch - rows_n * block_h) / 2 + row * block_h
        cx, cy = x0 + slot_w * (col + 0.5), top + d / 2
        r, sw = d / 2 - d * 0.07, d * 0.13
        circ = 2 * math.pi * r
        colour = pal['series'][(i * 2) % len(pal['series'])]
        share = max(0.0, min(100.0, float(f['percent']))) / 100
        page.shape(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="none" stroke="{pal["line"]}" stroke-opacity=".45" stroke-width="{sw:.1f}"/>'
                   f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="none" stroke="{darker(colour, 0.85)}" stroke-width="{sw:.1f}" '
                   f'stroke-dasharray="{circ * share:.2f} {circ:.2f}" transform="rotate(-90 {cx:.1f} {cy:.1f})" stroke-linecap="butt"/>')
        vw = (r - sw / 2) * 1.5
        page.text(f['value'], cx - vw / 2, cy - vw * 0.3, vw, vw * 0.6, d * 0.28, font='Cond', bg=pal['paper'])
        page.text(f['label'], cx - slot_w * 0.47, top + d + 14, slot_w * 0.94, label_h, W * 0.04, font='SansB', bg=pal['paper'], lh=1.12)


def draw_bar_compare(page, inf, t, box, facts):
    x0, y0, cw, ch = box
    pal, W = page.pal, page.W
    n = len(facts)
    val_h, lab_h = W * 0.09, W * 0.12
    area_top, area_bottom = y0 + val_h + 10, y0 + ch - lab_h - 14
    area_h = area_bottom - area_top
    slot = cw / n
    bw = min(slot * 0.55, W * 0.24)
    top_amount = max(float(f['amount']) for f in facts)
    for k in range(5):
        gy = area_bottom - area_h * k / 4
        page.shape(f'<line x1="{x0:.1f}" y1="{gy:.1f}" x2="{x0 + cw:.1f}" y2="{gy:.1f}" stroke="{pal["line"]}" stroke-width="2" '
                   f'stroke-dasharray="{"0" if k == 0 else "4 8"}"/>')
    for i, f in enumerate(facts):
        h = area_h * float(f['amount']) / top_amount
        cx = x0 + slot * (i + 0.5)
        colour = pal['series'][i % len(pal['series'])]
        page.shape(f'<rect x="{cx - bw / 2:.1f}" y="{area_bottom - h:.1f}" width="{bw:.1f}" height="{h:.1f}" rx="10" fill="{darker(colour, 0.9)}"/>')
        page.text(f['value'], cx - slot * 0.46, area_bottom - h - val_h - 6, slot * 0.92, val_h, W * 0.085, font='Cond', bg=pal['paper'])
        page.text(f['label'], cx - slot * 0.47, area_bottom + 12, slot * 0.94, lab_h, W * 0.04, font='SansB', bg=pal['paper'], lh=1.12)


def draw_big_numbers(page, inf, t, box, facts):
    x0, y0, cw, ch = box
    pal, W = page.pal, page.W
    n = len(facts)
    gap = ch * 0.04
    th = min((ch - gap * (n - 1)) / n, W * 0.2)
    total = n * th + (n - 1) * gap
    start = y0 + (ch - total) / 2
    for i, f in enumerate(facts):
        y = start + i * (th + gap)
        colour = safe(pal['series'][(i * 2 + 1) % len(pal['series'])])
        page.box(x0, y, cw, th, colour, radius=22)
        page.text(f['value'], x0 + cw * 0.03, y + th * 0.1, cw * 0.47, th * 0.8, W * 0.12, font='Cond', bg=colour, align='left')
        page.text(f['label'], x0 + cw * 0.52, y + th * 0.12, cw * 0.45, th * 0.76, W * 0.05, font='SansB', bg=colour, align='left')


DRAW = {'level_ladder': draw_level_ladder, 'ridgeline': draw_ridgeline, 'quadrant_map': draw_quadrant_map, 'pyramid': draw_pyramid,
        'venn': draw_venn, 'donut_stat': draw_donut_stat, 'bar_compare': draw_bar_compare, 'big_numbers': draw_big_numbers}
DATA = ('donut_stat', 'bar_compare', 'big_numbers')


def html_document(item):
    from infographic import catalogue
    cat = catalogue()
    inf = (item.get('effective_snapshot') or {}).get('infographic') or {}
    if not inf:
        raise ValueError('item missing effective_snapshot.infographic')
    pal = dict(cat['palettes'][inf['palette']])
    ratio = inf.get('ratio') or item['ratio']
    W, H = RATIOS[ratio]
    page = Page(W, H, pal)
    by_role = {}
    for row in inf['texts']:
        by_role.setdefault(row['role'], []).append(row['text'])
    box = layout(page, inf, by_role)
    skeleton = inf['skeleton']
    if skeleton not in DRAW:
        raise ValueError('no renderer for skeleton ' + str(skeleton))
    if skeleton in DATA:
        facts = [dict(cat['facts'][fid], id=fid) for fid in inf.get('facts', [])]
        DRAW[skeleton](page, inf, by_role, box, facts)
    else:
        DRAW[skeleton](page, inf, by_role, box)
    return page.html()


def contrast_check(evidence):
    rows = [dict(text=t['text'], color=t['color'], bg=t['bg'], ratio=contrast(t['color'], t['bg'])) for t in evidence.get('texts', [])]
    bad = [r for r in rows if r['ratio'] < 4.5]
    return dict(status='PASS' if rows and not bad else 'FAIL', need=4.5, worst=min((r['ratio'] for r in rows), default=None), failing=bad)


GLYPH_JS = r"""
async ({full, alone, box}) => {
  const load = s => new Promise((ok, bad) => { const i = new Image(); i.onload = () => ok(i); i.onerror = bad; i.src = s; });
  const [a, b] = await Promise.all([load(full), load(alone)]);
  const [x, y, w, h] = box;
  if (b.naturalWidth !== w || b.naturalHeight !== h) return {same_size: false};
  const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d', {willReadFrequently: true});
  g.drawImage(a, x, y, w, h, 0, 0, w, h); const da = g.getImageData(0, 0, w, h).data;
  g.clearRect(0, 0, w, h); g.drawImage(b, 0, 0); const db = g.getImageData(0, 0, w, h).data;
  let sum = 0, big = 0;
  for (let i = 0; i < da.length; i += 4) {
    const d = (Math.abs(da[i] - db[i]) + Math.abs(da[i + 1] - db[i + 1]) + Math.abs(da[i + 2] - db[i + 2])) / 3;
    sum += d; if (d > 40) big++;
  }
  const n = da.length / 4;
  return {same_size: true, mean: sum / n, big_share: big / n};
}
"""
GLYPH_MEAN, GLYPH_BIG = 1.5, 0.002     # the same string drawn alone must give (almost) the same pixels


def glyph_check(browser, media, texts, doc, folder, alone_docs=None):
    """Every string drawn alone with its own computed element (same fonts, box, size, colour, background) must give the same pixels as
    its box on the delivered PNG: the poster shows exactly that string, unobstructed. Catches a covering shape, a missing font, a
    different string; DOM overflow is checked separately (a clipped string is clipped alike in both)."""
    import re
    folder.mkdir(parents=True, exist_ok=True)
    css = None if alone_docs else re.search(r'<style>(.*?)</style>', doc, re.S).group(1)
    from imagecheck import read_dimensions
    W, H = read_dimensions(media)
    full = 'data:image/png;base64,' + base64.b64encode(Path(media).read_bytes()).decode()
    page = browser.browser.new_page()
    out = []
    try:
        page.set_viewport_size(dict(width=W, height=H))
        for n, t in enumerate(texts):
            x, y, w, h = (round(v) for v in t['ebox'])
            alone = alone_docs[n] if alone_docs else (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><style>{css}</style></head>'
                                                      f'<body>{t["html"]}</body></html>')      # the page's own paper shows round chip corners alike
            page.set_content(alone)
            page.evaluate('() => document.fonts.ready.then(() => true)')
            path = folder / f'{n:02d}.alone.png'
            page.screenshot(path=str(path), clip=dict(x=x, y=y, width=w, height=h))
            stats = page.evaluate(GLYPH_JS, dict(full=full, alone='data:image/png;base64,' + base64.b64encode(path.read_bytes()).decode(),
                                                 box=[x, y, w, h]))
            ok = bool(stats.get('same_size')) and stats['mean'] <= GLYPH_MEAN and stats['big_share'] <= GLYPH_BIG
            out.append(dict(text=t['text'], box=[x, y, w, h], alone=str(path), alone_sha256=file_hash(path), status='PASS' if ok else 'FAIL',
                            **stats))
    finally:
        page.close()
    return out


PIXEL_JS = r"""
async ({backdrop, boxes}) => {
  const img = new Image(); img.src = backdrop; await img.decode();
  const c = document.createElement('canvas'); c.width = img.naturalWidth; c.height = img.naturalHeight;
  const g = c.getContext('2d', {willReadFrequently: true}); g.drawImage(img, 0, 0);
  const lin = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
  return boxes.map(([x, y, w, h]) => {
    x = Math.max(0, Math.floor(x)); y = Math.max(0, Math.floor(y)); w = Math.max(1, Math.ceil(w)); h = Math.max(1, Math.ceil(h));
    const d = g.getImageData(x, y, Math.min(w, c.width - x), Math.min(h, c.height - y)).data; const L = [];
    for (let i = 0; i < d.length; i += 4) L.push(0.2126 * lin(d[i]) + 0.7152 * lin(d[i + 1]) + 0.0722 * lin(d[i + 2]));
    L.sort((a, b) => a - b);
    return {dark: L[Math.floor(L.length * 0.05)], light: L[Math.floor(L.length * 0.95)]};
  });
}
"""


def pixel_contrast(browser, page_obj, evidence, folder, need=4.5):
    """Contrast of every string against the pixels really behind it: the page without strings is rendered, and the darkest and the
    lightest 5 % of the backdrop under each string's glyph box are compared with the string's colour (text over a photograph has no
    single background colour)."""
    folder.mkdir(parents=True, exist_ok=True)
    pw = browser.browser.new_page()
    try:
        pw.set_viewport_size(dict(width=page_obj.W, height=page_obj.H))
        pw.set_content(page_obj.html(only=-1))
        pw.evaluate('() => document.fonts.ready.then(() => true)')
        path = folder / 'backdrop.png'
        pw.screenshot(path=str(path))
        levels = pw.evaluate(PIXEL_JS, dict(backdrop='data:image/png;base64,' + base64.b64encode(path.read_bytes()).decode(),
                                            boxes=[t['box'] for t in evidence['texts']]))
    finally:
        pw.close()
    from diagnostic_render import luminance
    rows = []
    for t, lv in zip(evidence['texts'], levels):
        if t.get('own_bg'):                  # a button or chip: the string sits on its own opaque fill
            rows.append(dict(text=t['text'], color=t['color'], bg=t['bg'], ratio=contrast(t['color'], t['bg']), behind='own fill'))
            continue
        lt = luminance(t['color'])
        ratios = [(max(lt, b) + 0.05) / (min(lt, b) + 0.05) for b in (lv['dark'], lv['light'])]
        rows.append(dict(text=t['text'], color=t['color'], ratio=round(min(ratios), 2), behind='photo pixels'))
    bad = [r for r in rows if r['ratio'] < need]
    return dict(status='PASS' if rows and not bad else 'FAIL', need=need, method='pixels behind each string (5th and 95th percentile)',
                backdrop=str(path), backdrop_sha256=file_hash(path), worst=min((r['ratio'] for r in rows), default=None), failing=bad)


def text_qa(item, media, evidence, engine, glyphs=None):
    """Text on a fully local poster: (1) the drawn strings are exactly the copy and the DOM holds no other text; (2) full-frame OCR
    reads no word that is not in the copy; (3) every string is confirmed on the delivered PNG: read exactly by OCR from its own
    crop, or (short numbers that Windows OCR cannot read alone: 95%, 9.9) its pixels equal the same string drawn alone."""
    from diagnostic_render import tokens
    from textcheck import expected_strings
    wanted = expected_strings(item)
    shown = [t['text'] for t in evidence.get('texts', [])]
    base = dict(method='dom copy + no stray text + full-frame foreign words + per-string OCR or glyph match')
    if sorted(shown) != sorted(wanted):
        return dict(base, status='FAIL', reason='drawn strings differ from the copy', drawn=shown, copy=wanted)
    if evidence.get('stray'):
        return dict(base, status='FAIL', reason='text outside the copy elements', stray=evidence['stray'])
    full = engine(media)
    if full is None:
        return dict(base, status='BLOCKED', reason='OCR engine unavailable: run the render again where Windows OCR works')
    known = {tok for line in wanted for tok in tokens(line)}
    foreign = [tok for line in full for tok in tokens(line) if tok.isalpha() and len(tok) >= 3 and tok not in known]
    if foreign:
        return dict(base, status='FAIL', reason='OCR read words that are not in the copy', foreign=foreign, ocr_lines=full)
    clips = evidence.get('clips') or []
    glyphs = glyphs or []
    rows = []
    for n, clip in enumerate(clips):
        read = engine(Path(clip['path']))
        by_ocr = read is not None and [tok for line in read for tok in tokens(line)] == tokens(clip['text'])
        g = glyphs[n] if n < len(glyphs) else None
        by_glyph = bool(g and g.get('text') == clip['text'] and g.get('status') == 'PASS')
        rows.append(dict(text=clip['text'], ocr=read, by_ocr=by_ocr, by_glyph=by_glyph, verified=by_ocr or by_glyph))
    if sorted(r['text'] for r in rows) != sorted(wanted):
        return dict(base, status='FAIL', reason='crops missing or differ from the copy', strings=rows, ocr_lines=full)
    bad = [r['text'] for r in rows if not r['verified']]
    return dict(base, status='FAIL' if bad else 'PASS', reason=('not confirmed on the PNG: ' + '; '.join(bad)) if bad else None,
                strings=rows, ocr_lines=full, read_by_ocr=sum(r['by_ocr'] for r in rows),
                matched_by_glyph=sum(r['by_glyph'] and not r['by_ocr'] for r in rows))


def render_batch(batch, rasterizer=None, engine=None):
    """Render a local infographic batch: HTML → PNG, crops and proof sheet, then the checks."""
    from infographic import gate
    from imagecheck import verify_image, read_dimensions
    from textcheck import ocr
    bdir = Path(batch)
    manifest = read_json(bdir / 'batch.json')
    if manifest.get('mode') != 'infographic' or manifest.get('route') != 'local':
        raise ValueError('infographic render applies to local infographic batches')
    engine = engine or ocr
    dest = bdir / 'stills'
    dest.mkdir(parents=True, exist_ok=True)

    def run(browser):
        result = read_json(dest / 'qa.json', {})
        for item in manifest['items']:
            inf = item['effective_snapshot']['infographic']
            problems = gate(inf, inf.get('cta', ''))
            if problems:
                raise ValueError(item['id'] + ': item fails gate: ' + '; '.join(problems))
            doc = html_document(item)
            (dest / (item['id'] + '.html')).write_text(doc, encoding='utf-8')
            media = dest / (item['id'] + '.png')
            w, h = RATIOS[item['ratio']]
            if rasterizer:
                evidence = rasterizer(item, media, doc)
            else:
                page = browser.browser.new_page()
                try:
                    page.set_viewport_size(dict(width=w, height=h))
                    page.set_content(doc)
                    evidence = page.evaluate('()=>window.diagMeasure()')
                    page.screenshot(path=str(media))
                finally:
                    page.close()
                evidence['clips'] = crop_png(browser, media, evidence['texts'], dest / (item['id'] + '.crops'))
                evidence['proof'] = proof_sheet(browser, evidence['clips'], dest / (item['id'] + '.proof.png'))
                evidence['glyphs'] = glyph_check(browser, media, evidence['texts'], doc, dest / (item['id'] + '.glyphs'))
            technical = bool(verify_image(media).get('ok')) and read_dimensions(media) == (w, h)
            checks = dict(technical=dict(status='PASS' if technical else 'FAIL'),
                          layout=dict(status='FAIL' if evidence.get('overflow', True) else 'PASS', evidence=evidence),
                          contrast=contrast_check(evidence),
                          provenance=dict(status='PASS', gate=[]),
                          text=text_qa(item, media, evidence, engine, evidence.get('glyphs')) if technical
                          else dict(status='FAIL', reason='no decodable PNG'))
            result[item['id']] = dict(checks, status=aggregate(checks), spec_sha256=digest(item), media_sha256=file_hash(media),
                                      credits=0, visual_review='pending')
            write_json(dest / (item['id'] + '.layout.json'), evidence)
        write_json(dest / 'qa.json', result)
        return result

    with state_lock(bdir):
        if rasterizer:
            return run(None)
        from anim_render import ChromiumStates
        with ChromiumStates(bdir, check_music=False) as browser:
            return run(browser)


def album(batch):
    """Rendered PNGs with their QA and one local HTML page, for showing in chat."""
    bdir = Path(batch)
    manifest = read_json(bdir / 'batch.json')
    qa = read_json(bdir / 'stills/qa.json', {})
    rows = []
    for item in manifest['items']:
        media = bdir / 'stills' / (item['id'] + '.png')
        q = qa.get(item['id'], {})
        inf = item['effective_snapshot']['infographic']
        rows.append(dict(id=item['id'], png=str(media) if media.is_file() else None, status=q.get('status', 'not rendered'),
                         checks={k: q[k]['status'] for k in ('technical', 'layout', 'contrast', 'provenance', 'text') if k in q},
                         text_reason=(q.get('text') or {}).get('reason'), idea=inf.get('id'), skeleton=inf.get('skeleton'),
                         palette=inf.get('palette'), funnel=item.get('funnel')))
    page = ''.join(f'<figure><img src="stills/{esc(r["id"])}.png" width="360"><figcaption>{esc(r["id"])} · {esc(r["idea"])} · '
                   f'{esc(r["skeleton"])} · {esc(r["status"])}</figcaption></figure>' for r in rows if r['png'])
    (bdir / 'album.html').write_text('<!doctype html><meta charset="utf-8"><body style="font-family:sans-serif;display:flex;flex-wrap:wrap;gap:16px">'
                                     + page + '</body>', encoding='utf-8')
    return dict(batch_id=manifest['batch_id'], album=str(bdir / 'album.html'), items=rows)


def verdict(batch, iid, value, reviewer, reason, confirm_text=False):
    """A human verdict bound to the PNG SHA-256 (agents and unattended runs cannot judge)."""
    from diagnostics import AGENT
    from textcheck import expected_strings
    if unattended() or not str(reviewer).strip() or AGENT.search(str(reviewer)) or value not in ('approve', 'reject', 'rework'):
        raise ValueError('human verdict required (agents and unattended runs cannot judge)')
    bdir = Path(batch)
    manifest = read_json(bdir / 'batch.json')
    item = next((i for i in manifest['items'] if i['id'] == iid), None)
    if item is None:
        raise ValueError('unknown item ' + str(iid))
    media = bdir / 'stills' / (iid + '.png')
    if not media.is_file():
        raise ValueError('render the infographic first (infographic render)')
    q = read_json(bdir / 'stills/qa.json', {}).get(iid, {})
    if confirm_text and (q.get('text') or {}).get('status') != 'UNVERIFIED':
        raise ValueError('--confirm-text clears only an UNVERIFIED text check; a FAIL needs a new render')
    with state_lock(bdir):
        path = bdir / 'stills/verdicts.json'
        data = read_json(path, {})
        data[iid] = dict(v=value, reviewer=str(reviewer).strip(), reason=reason, at=now_iso(), media_sha256=file_hash(media),
                         spec_sha256=digest(item))
        if confirm_text:
            data[iid]['text_confirmed'] = expected_strings(item)
            data[iid]['text_qa_sha256'] = digest(q.get('text'))
        write_json(path, data)
    return data[iid]
