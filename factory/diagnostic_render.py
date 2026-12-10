"""Lesson 7 local route: the diagnostic preview drawn with exact text by the local Chromium engine (0 credits).

Each of the five styles mirrors one example of the lesson page. The document carries only the item's compiled copy (bank headline,
quiz rows, CTA; the selector style adds an empty selection matrix headed by two rows' answers); nothing is selected and the result
area stays empty. Photo and printed-sheet styles place the text on an approved text-free plate from the art registry: beside the
persona's own photographed face, or on the measured blank sheet of a photographed surface (the CTA printed on the same sheet).

QA per still, all on the delivered PNG:
* technical — full PNG decode and exact canvas;
* layout — DOM overflow, overlaps, panel off the face, minimum type size;
* contrast — WCAG ratio of every text element's computed colour against its computed background (both gradient stops when the
  text sits on a gradient), ≥ 7 with `high_contrast`, else ≥ 4.5;
* plate — registry SHA and its text-free record;
* text — (1) full frame: the same multiset of tokens as the copy, nothing missing and nothing extra; (2) every string's glyph box is
  cut from the delivered PNG itself (the other strings inside that crop are covered with the crop's own background colour), the
  crops are stacked on one sheet, and OCR must read exactly the copy's token sequence, string by string, in order. Any different,
  extra or absent reading is FAIL; no OCR engine is BLOCKED (not confirmable); only a few short words the engine skipped (nothing read wrongly or added) is UNVERIFIED, which a
  human may clear by reading every string on that exact PNG (`diagnostic verdict --confirm-text`). FAIL is never cleared by a flag.
Verdicts bind to the PNG SHA-256; export takes only human-approved stills with every check passing (text PASS, or UNVERIFIED with
the human's text confirmation).
"""
from __future__ import annotations

import base64
import html
from pathlib import Path
import re
import shutil

from core import HERE, read_json, write_json, state_lock, now_iso, unattended
from anim_compile import file_hash
from static_ratios import ALL as RATIOS
from lesson_models import digest

FONTS = {'sans': 'Geist-Regular.ttf', 'sansb': 'Geist-Bold.ttf', 'cond': 'BarlowCondensed-Bold.ttf', 'hand': 'Delius-Regular.ttf',
         'serif': 'SourceSerif4-Regular.ttf'}
PALETTES = {
    'plan_grid': dict(ink='#1b1f23', paper='#ffffff', head='#dcefd9', accent='#ffd84d', cta_ink='#1b1f23', line='#b9c1c7', cell='#ffffff', cell_ink='#1b1f23'),
    'selector_matrix': dict(ink='#ffffff', paper='#1d2350', head='#1d2350', accent='#ff5d8f', cta_ink='#1b0b16', line='#ffffff66', cell='#ffffff', cell_ink='#1d2350', bg2='#6e1a52'),
    'handwritten_table': dict(ink='#151515', paper='#ffffff', head='#ffffff', accent='#151515', cta_ink='#ffffff', line='#151515', cell='#ffffff', cell_ink='#151515'),
    'photo_selectors': dict(ink='#2b2622', paper='#f3e8d8', head='#f3e8d8', accent='#9e4626', cta_ink='#ffffff', line='#cdb9a0', cell='#fffaf3', cell_ink='#2b2622'),
    'printed_sheet': dict(ink='#161616', paper='#fbfaf6', head='#fbfaf6', accent='#161616', cta_ink='#ffffff', line='#9a9a9a', cell='#fbfaf6', cell_ink='#161616'),
}
HIGH = dict(ink='#000000', paper='#ffffff', head='#ffffff', cell='#ffffff', cell_ink='#000000', cta_ink='#ffffff', accent='#000000', bg2='#ffffff')
MAX_UNREAD_TOKENS = 3        # UNVERIFIED allows at most this many skipped tokens, each skipped run at most two tokens long


def luminance(colour):
    r, g, b = rgb(colour)
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in (r / 255, g / 255, b / 255)]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def rgb(colour):
    colour = colour.strip()
    if colour.startswith('#'):
        h = colour[1:7]
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    nums = [float(x) for x in re.findall(r'[\d.]+', colour)[:3]]
    return tuple(int(round(x)) for x in nums)


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return round((la + 0.05) / (lb + 0.05), 2)


def palette(d):
    """The layout's surfaces with the chosen palette's colours: with `palette_from` every text/background role comes from the
    other style together, so a role never pairs one style's ink with another style's paper."""
    from diagnostics import catalogue
    cat = catalogue()
    pal = dict(PALETTES[d.get('palette_from') or d['style']])
    pal.setdefault('bg2', pal['paper'])       # the second background role exists in every palette, mixed or not
    if 'high_contrast' in d['constraints']:
        pal.update(HIGH)
    if 'brand_colors' in d['constraints']:
        pal.update(accent=cat['constraints']['brand_colors']['accent'], cta_ink='#071c24')   # white on the teal is 3.4:1
    return pal


def font_face(name, key):
    data = base64.b64encode((HERE / 'assets/fonts' / FONTS[key]).read_bytes()).decode()
    return f"@font-face{{font-family:{name};src:url(data:font/ttf;base64,{data}) format('truetype')}}"


def attr(text):
    return html.escape(text, quote=True)


def esc(text):
    """HTML-escaped copy; the pronoun "I" is glued to the next word with a no-break space so it never ends a
    line alone (typography only: the string is unchanged once NFKC-normalised, which is how the OCR check compares)."""
    return re.sub(r"(?<![\w’'])I (?=\w)", 'I ', html.escape(text, quote=True))


def rows_html(d, element):
    out = []
    cols = max(len(r['options']) for r in d['rows'])
    for r in d['rows']:
        span = cols - len(r['options'])
        pad = f'<td class="pad" colspan="{span}"></td>' if span else ''
        q = f'data-text="{attr(r["text"])}">{esc(r["text"])}'
        if element in ('grid_cells', 'tick_cells'):
            cells = ''.join(f'<td class="opt" data-text="{attr(o)}">{esc(o)}</td>' for o in r['options']) + pad
            out.append(f'<tr><th class="q" {q}</th>{cells}</tr>')
        elif element == 'table_rows':          # a printed handout: the question on its own line, its answer cells below
            cells = ''.join(f'<td class="opt" data-text="{attr(o)}"><span class="box"></span>{esc(o)}</td>' for o in r['options']) + pad
            out.append(f'<tr><th class="q" colspan="{cols}" {q}</th></tr><tr>{cells}</tr>')
        else:
            opts = ''.join(f'<span class="opt" data-text="{attr(o)}">{esc(o)}</span>' for o in r['options'])
            out.append(f'<div class="row"><div class="q" {q}</div><div class="opts">{opts}</div></div>')
    if element in ('grid_cells', 'tick_cells', 'table_rows'):
        return '<table class="diag">' + ''.join(out) + '</table>'
    return '<div class="diag">' + ''.join(out) + '</div>'


def matrix_html(d):
    from diagnostics import matrix_labels
    labels = matrix_labels(d['style'], d['rows'])
    if not labels:
        return ''
    cols, rows = d['rows'][1]['options'], d['rows'][2]['options']
    head = '<tr><td class="corner"></td>' + ''.join(f'<th class="mh" data-text="{attr(c)}">{esc(c)}</th>' for c in cols) + '</tr>'
    body = ''.join('<tr><th class="mh" data-text="' + attr(r) + '">' + esc(r) + '</th>' + '<td class="cell"></td>' * len(cols) + '</tr>' for r in rows)
    return '<table class="matrix">' + head + body + '</table>'


FIT = r'''
window.diagMeasure=async()=>{
 await document.fonts.ready;await Promise.all([...document.images].map(i=>i.decode()));
 const cellsFit=e=>[...e.querySelectorAll('td,th,.opt,.q')].every(c=>c.scrollWidth<=c.clientWidth+1);
 const fits=e=>e.scrollWidth<=e.clientWidth+1&&e.scrollHeight<=e.clientHeight+1&&cellsFit(e);
 // two passes: a later box (the CTA on the printed sheet) can take height from an earlier one in the same flex column
 for(let pass=0;pass<2;pass++)for(const e of document.querySelectorAll('[data-max]')){let s=pass?Math.round(parseFloat(e.style.fontSize)||Number(e.dataset.max)):Number(e.dataset.max);for(;s>=Number(e.dataset.min);s--){e.style.fontSize=s+'px';if(fits(e))break}}
 const box=e=>{const r=e.getBoundingClientRect();return [r.x,r.y,r.width,r.height]};
 const parts=[...document.querySelectorAll('[data-part]')].map(e=>({part:e.dataset.part,box:box(e),overflow:!fits(e),font_px:parseFloat(getComputedStyle(e).fontSize),
   outside:(()=>{const r=e.getBoundingClientRect();return r.x<-1||r.y<-1||r.right>innerWidth+1||r.bottom>innerHeight+1})()}));
 const inter=(a,b)=>Math.min(a[0]+a[2],b[0]+b[2])>Math.max(a[0],b[0])+1&&Math.min(a[1]+a[3],b[1]+b[3])>Math.max(a[1],b[1])+1;
 const top=parts.filter(p=>['headline','panel','cta','sheet'].includes(p.part));
 const overlaps=top.some((a,i)=>top.slice(i+1).some(b=>inter(a.box,b.box)&&!(a.part==='sheet'||b.part==='sheet')));
 const face=window.FACE?[FACE[0]*innerWidth,FACE[1]*innerHeight,FACE[2]*innerWidth,FACE[3]*innerHeight]:null;
 const on_face=!!face&&top.some(p=>inter(p.box,face));
 const tiny=[...document.querySelectorAll('[data-text]')].some(e=>parseFloat(getComputedStyle(e).fontSize)<Number(document.body.dataset.minpx));
 const tight=e=>{const w=document.createTreeWalker(e,NodeFilter.SHOW_TEXT);let n,x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;while(n=w.nextNode()){const r=document.createRange();r.selectNodeContents(n);for(const q of r.getClientRects()){if(!q.width)continue;x0=Math.min(x0,q.left);y0=Math.min(y0,q.top);x1=Math.max(x1,q.right);y1=Math.max(y1,q.bottom)}}return [x0,y0,x1-x0,y1-y0]};
 // the computed colour of each string against the first sufficiently opaque background behind it
 const alpha=c=>{const m=c.match(/rgba?\(([^)]+)\)/);if(!m)return 1;const p=m[1].split(',');return p.length>3?parseFloat(p[3]):1};
 const behind=e=>{let x=e,img=false;while(x&&x.nodeType===1){const cs=getComputedStyle(x);if(cs.backgroundImage&&cs.backgroundImage!=='none')img=true;if(alpha(cs.backgroundColor)>=.5)return {bg:cs.backgroundColor,over_image:img};x=x.parentElement}return {bg:'rgb(255, 255, 255)',over_image:img}};
 const texts=[...document.querySelectorAll('[data-text]')].map(e=>({text:e.dataset.text,box:tight(e),color:getComputedStyle(e).color,...behind(e)}));
 return {method:'chromium-dom/diagnostic47',parts,texts,overlaps,on_face,tiny,overflow:overlaps||on_face||tiny||parts.some(p=>p.overflow||p.outside)};
};
'''


def html_document(item, plate_path=None):
    from diagnostics import catalogue
    cat = catalogue()
    s = item['effective_snapshot']
    d = s['diagnostic']
    st = cat['styles'][d['style']]
    w, h = RATIOS[s['ratio']]
    pal = palette(d)
    copy = item['copy']
    minpx = round(w * (0.03 if 'high_contrast' in d['constraints'] else 0.022))
    if d['style'] == 'printed_sheet':
        minpx = round(w * .015)                # a photographed page: its type is smaller than a flat card's
    fonts = ''.join(font_face(n, k) for n, k in (('Sans', 'sans'), ('SansB', 'sansb'), ('Cond', 'cond'), ('Hand', 'hand'), ('Serif', 'serif')))
    head_font = {'plan_grid': 'Cond', 'selector_matrix': 'SansB', 'handwritten_table': 'Hand', 'photo_selectors': 'SansB', 'printed_sheet': 'Serif'}[d['style']]
    body_font = {'handwritten_table': 'Hand'}.get(d['style'], 'Sans')
    css = fonts + f'''
*{{box-sizing:border-box}}html,body{{margin:0;width:{w}px;height:{h}px;overflow:hidden}}
body{{background-color:{pal['paper']};color:{pal['ink']};font-family:{body_font};position:relative}}
.plate{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}}
.headline{{position:absolute;font-family:{head_font};line-height:1.08;margin:0;color:{pal['ink']}}}
.panel{{position:absolute;display:flex;flex-direction:column;gap:.5em}}
.diag{{width:100%;border-collapse:collapse;table-layout:fixed}} .pad{{border:none!important;background:transparent!important}} .row{{margin-bottom:.45em}}
.q{{text-align:left;font-weight:700;line-height:1.15}}
.opt{{line-height:1.12;color:{pal['cell_ink']}}}
.result{{border:3px dashed {pal['line']};border-radius:14px;min-height:2.2em;flex-shrink:0}}
.matrix{{border-collapse:collapse;width:100%;table-layout:fixed;font-size:.8em}} .matrix th,.matrix td{{border:2px solid {pal['line']};padding:.25em .3em;text-align:center}}
.matrix .mh{{background:{pal['cell']};color:{pal['cell_ink']};font-weight:600}} .matrix .cell{{height:1.4em}} .matrix .corner{{border:none}}
.cta{{position:absolute;display:flex;align-items:center;justify-content:center;text-align:center;background:{pal['accent']};color:{pal['cta_ink']};font-family:SansB;line-height:1.1}}
'''
    if d['style'] == 'plan_grid':
        css += f'''.headline{{left:4%;top:3%;width:92%;height:17%;background:{pal['head']};padding:2% 3%;text-transform:uppercase;letter-spacing:.03em;display:flex;align-items:center}}
.panel{{left:4%;top:22%;width:92%;height:62%}} .diag td,.diag th{{border:2px solid {pal['line']};padding:.35em .7em;background:{pal['cell']};vertical-align:middle}}
.diag th{{width:30%;background:{pal['head']}}} .opt{{text-align:center}} .cta{{left:4%;top:87%;width:92%;height:10%;text-transform:uppercase;border-radius:0}}'''
    elif d['style'] == 'selector_matrix':
        css += f'''body{{background-image:linear-gradient(160deg,{pal['paper']} 0%,{pal['paper']} 45%,{pal['bg2']} 100%)}}
.headline{{left:6%;top:4%;width:88%;height:14%;text-align:center;display:flex;align-items:center;justify-content:center}}
.panel{{left:6%;top:20%;width:88%;height:64%;border:2px solid {pal['line']};border-radius:28px;padding:3% 4%}}
.row{{display:flex;flex-direction:column;gap:.3em}} .opts{{display:flex;flex-wrap:wrap;gap:.35em}}
.opt{{background:{pal['cell']};border-radius:999px;padding:.32em .8em}}
.cta{{left:18%;top:87%;width:64%;height:9%;border-radius:999px}}'''
    elif d['style'] == 'handwritten_table':
        css += f'''.headline{{left:6%;top:4%;width:88%;height:15%;text-align:center;display:flex;align-items:center;justify-content:center;transform:rotate(-1deg)}}
.panel{{left:5%;top:21%;width:90%;height:63%}} .diag td,.diag th{{border:3px solid {pal['line']};padding:.35em .4em;border-radius:6px;background:{pal['cell']}}}
.diag{{transform:rotate(-.3deg)}} .diag th{{width:30%}}
.cta{{left:20%;top:87%;width:60%;height:9%;border-radius:10px;font-family:Hand}}'''
    elif d['style'] == 'photo_selectors':
        css += f'''.headline{{background:{pal['head']};padding:2% 3%;border-radius:20px;display:flex;align-items:center}}
.panel{{background:{pal['paper']};border-radius:24px;padding:3%}} .row{{display:flex;flex-direction:column;gap:.25em}} .opts{{display:flex;flex-wrap:wrap;gap:.3em}}
.opt{{background:{pal['cell']};border:2px solid {pal['line']};border-radius:10px;padding:.25em .6em}} .cta{{border-radius:16px}}'''
    else:
        css += f'''.sheet{{position:absolute;background:{pal['paper']};box-shadow:0 2px 8px #0003;padding:3%;display:flex;flex-direction:column;gap:.4em}}
.sheet .headline{{position:static;text-align:left}} .sheet .panel{{position:static;flex:1;min-height:0}} .diag td,.diag th{{border:1px solid {pal['line']};padding:.25em .3em;background:{pal['cell']}}}
.box{{display:inline-block;width:.65em;height:.65em;border:1.5px solid {pal['line']};margin-right:.7em;vertical-align:-.05em}}
.sheet .cta{{position:static;border-radius:8px;padding:.35em .6em;flex-shrink:0}}'''
    plate, face, art = '', 'null', None
    if d.get('plate'):
        import anim_art as A
        art = next(i for i in A.load()['items'] if i['art_id'] == d['plate']['art_id'])
        src = Path(plate_path) if plate_path else HERE / art['file']
        plate = '<img class="plate" alt="" src="data:image/png;base64,' + base64.b64encode(src.read_bytes()).decode() + '">'
        if art.get('face_roi'):
            face = str(art['face_roi'])
    head = f'<h1 class="headline" data-part="headline" data-text="{attr(copy["hook"])}" data-max="{round(w * .075)}" data-min="{round(w * .04)}">{esc(copy["hook"])}</h1>'
    panel = (f'<section class="panel" data-part="panel" data-max="{round(w * .04)}" data-min="{minpx}">{rows_html(d, st["element"])}{matrix_html(d)}'
             f'<div class="result" aria-hidden="true"></div></section>')
    cta = f'<div class="cta" data-part="cta" data-text="{attr(copy["cta"])}" data-max="{round(w * .05)}" data-min="{minpx}">{esc(copy["cta"])}</div>'
    if d['style'] == 'photo_selectors':
        # Two-part composition as in the lesson's example 4: the persona's own photo keeps its face side of the frame; the headline,
        # selector panel and CTA take the column beside the face; the DOM check refuses any overlap with face_roi.
        fx, fy, fw, fh = art['face_roi']
        left_side = fx + fw / 2 >= 0.5
        col_l, col_w = (3.0, fx * 100 - 5) if left_side else ((fx + fw) * 100 + 2, 97 - (fx + fw) * 100)
        if col_w < 38:
            col_l, col_w = 4.0, 92.0
        body = (plate + head.replace('class="headline"', f'class="headline" style="left:{col_l:.1f}%;top:3%;width:{col_w:.1f}%;height:19%"')
                + panel.replace('class="panel"', f'class="panel" style="left:{col_l:.1f}%;top:24%;width:{col_w:.1f}%;height:61%"')
                + cta.replace('class="cta"', f'class="cta" style="left:{col_l:.1f}%;top:88%;width:{col_w:.1f}%;height:9%"'))
    elif d['style'] == 'printed_sheet':
        x, y, bw, bh = art['surface_norm']
        sheet = (f'<div class="sheet" data-part="sheet" style="left:{x * 100:.2f}%;top:{y * 100:.2f}%;width:{bw * 100:.2f}%;height:{bh * 100:.2f}%">'
                 + head.replace(f'data-max="{round(w * .075)}" data-min="{round(w * .04)}"', f'data-max="{round(w * .05)}" data-min="{minpx}"')
                 + panel + cta.replace(f'data-max="{round(w * .05)}"', f'data-max="{round(w * .035)}"') + '</div>')
        body = plate + sheet
    else:
        body = head + panel + cta
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><style>{css}</style>'
            f'<script>window.FACE={face};{FIT}</script></head><body data-style="{d["style"]}" data-minpx="{minpx}" data-bg2="{pal.get("bg2", pal["paper"])}">{body}</body></html>')


def contrast_check(d, evidence):
    """WCAG ratio for every string from its computed colours; on a gradient, against both stops."""
    need = 7 if 'high_contrast' in d['constraints'] else 4.5
    pal = palette(d)
    rows = []
    for t in evidence.get('texts', []):
        bgs = [t['bg']] + ([pal['bg2']] if t.get('over_image') and d['style'] == 'selector_matrix' and not d.get('plate') else [])
        ratio = min(contrast(t['color'], b) for b in bgs)
        rows.append(dict(text=t['text'], color=t['color'], bg=bgs, ratio=ratio))
    bad = [r for r in rows if r['ratio'] < need]
    return dict(status='PASS' if rows and not bad else 'FAIL', need=need, worst=min((r['ratio'] for r in rows), default=None), failing=bad)


CROP_JS = r'''
async ({src, crops}) => {
  const img = new Image(); img.src = src; await img.decode();
  const canvas = document.createElement('canvas'); canvas.width = img.naturalWidth; canvas.height = img.naturalHeight;
  const ctx = canvas.getContext('2d'); ctx.drawImage(img, 0, 0);
  const pixel = (x, y) => { const p = ctx.getImageData(Math.max(0, Math.min(canvas.width - 1, Math.round(x))), Math.max(0, Math.min(canvas.height - 1, Math.round(y))), 1, 1).data; return `rgb(${p[0]},${p[1]},${p[2]})`; };
  document.body.style.margin = 0; document.body.innerHTML = ''; document.body.appendChild(img); img.style.display = 'block';
  const layer = document.createElement('div'); layer.style.position = 'absolute'; layer.style.left = 0; layer.style.top = 0; document.body.appendChild(layer);
  window.__mask = (boxes) => { layer.innerHTML = ''; for (const b of boxes) { const m = document.createElement('div'); Object.assign(m.style, {position: 'absolute', left: b[0] + 'px', top: b[1] + 'px', width: b[2] + 'px', height: b[3] + 'px', background: pixel(b[0] - 3, b[1] - 3)}); layer.appendChild(m); } };
  return true;
}
'''


def crop_png(browser, media, texts, folder, margin=24):
    """Every string's region cut from the delivered PNG: the PNG is shown 1:1, other strings inside the crop are covered with the
    PNG's own background colour next to them, and the crop is captured. The string's own pixels are the delivered ones."""
    folder.mkdir(parents=True, exist_ok=True)
    from imagecheck import read_dimensions
    W, H = read_dimensions(media)
    page = browser.browser.new_page()
    out = []
    try:
        page.set_viewport_size(dict(width=W, height=H))
        page.set_content('<!doctype html><html><body></body></html>')
        src = 'data:image/png;base64,' + base64.b64encode(Path(media).read_bytes()).decode()
        page.evaluate(CROP_JS, dict(src=src, crops=[]))
        for n, t in enumerate(texts):
            x, y, w, h = t['box']
            x0, y0 = max(0, x - margin), max(0, y - margin)
            region = (x0, y0, min(W, x + w + margin) - x0, min(H, y + h + margin) - y0)
            covers = [[o['box'][0] - 3, o['box'][1] - 3, o['box'][2] + 6, o['box'][3] + 6] for k, o in enumerate(texts)
                      if k != n and intersects(o['box'], region)]
            page.evaluate('b => window.__mask(b)', covers)
            path = folder / f'{n:02d}.png'
            page.screenshot(path=str(path), clip=dict(x=region[0], y=region[1], width=region[2], height=region[3]))
            out.append(dict(text=t['text'], path=str(path), sha256=file_hash(path), region=list(region), covered=len(covers)))
    finally:
        page.close()
    return out


def intersects(a, b):
    return min(a[0] + a[2], b[0] + b[2]) > max(a[0], b[0]) and min(a[1] + a[3], b[1] + b[3]) > max(a[1], b[1])


def proof_sheet(browser, clips, path):
    """All crops at their delivered size, stacked in one column with white gaps: OCR reads every string with line context (an
    isolated "A few" or "10+" is often dropped alone) and in a known order. Measured 19.10.2026: at 1x every string reads;
    upscaled crops (2–3x) lose the short ones."""
    rows = ''.join('<div class="r"><img alt="" src="data:image/png;base64,' + base64.b64encode(Path(c['path']).read_bytes()).decode() + '"></div>'
                   for c in clips)
    doc = ('<!doctype html><html><head><style>html,body{margin:0;background:#fff}.r{padding:40px 40px 0}.r:last-child{padding-bottom:40px}'
           'img{display:block;max-width:2400px}</style></head><body>' + rows + '</body></html>')
    page = browser.browser.new_page()
    try:
        page.set_viewport_size(dict(width=2500, height=1000))
        page.set_content(doc)
        page.evaluate('()=>Promise.all([...document.images].map(i=>i.decode()))')
        page.screenshot(path=str(path), full_page=True)
    finally:
        page.close()
    return dict(path=str(path), sha256=file_hash(path), order=[c['text'] for c in clips], crops=[c['sha256'] for c in clips])


def tokens(text):
    import unicodedata
    normalized = unicodedata.normalize('NFKC', text).casefold().translate(str.maketrans({'’': "'", '‘': "'", '“': '"', '”': '"', '–': '-', '—': '-'}))
    return re.findall(r"\w+(?:'\w+)*|[^\w\s]", normalized)


def text_check(item, media, evidence, engine):
    from collections import Counter
    from textcheck import expected_strings
    import difflib
    wanted = expected_strings(item)
    lines = engine(media) if engine else None
    if lines is None:                         # nothing was read: not confirmable by a human click, the still waits for an OCR run
        return dict(status='BLOCKED', reason='OCR engine unavailable: run the render again where Windows OCR works', ocr_lines=None)
    want = Counter(t for x in wanted for t in tokens(x))
    got = Counter(t for x in lines for t in tokens(x))
    frame = dict(missing=list((want - got).elements()), extra=list((got - want).elements()))
    if frame['extra']:                        # a contradiction in any reading fails first: text on the still that is not the copy
        return dict(status='FAIL', reason='OCR read extra text on the frame', ocr_lines=lines, **frame)
    clips = evidence.get('clips') or []
    proof = evidence.get('proof')
    if sorted(c['text'] for c in clips) != sorted(wanted):
        return dict(status='FAIL', reason='rendered strings differ from the copy', ocr_lines=lines, **frame)
    if (not proof or proof.get('order') != [c['text'] for c in clips] or proof.get('crops') != [c['sha256'] for c in clips]
            or file_hash(Path(proof['path'])) != proof['sha256'] or any(file_hash(Path(c['path'])) != c['sha256'] for c in clips)):
        return dict(status='FAIL', reason='crops or proof sheet missing or changed', ocr_lines=lines, **frame)
    read = engine(Path(proof['path']))
    if read is None:
        return dict(status='BLOCKED', reason='OCR engine unavailable for the proof sheet', ocr_lines=lines, **frame)
    want_seq = [t for c in clips for t in tokens(c['text'])]
    got_seq = [t for x in read for t in tokens(x)]
    method = 'full-frame token multiset + ordered token sequence of crops cut from the delivered PNG'
    base = dict(proof_lines=read, ocr_lines=lines, method=method, **frame)
    if not got or not got_seq:
        return dict(base, status='FAIL', reason='OCR read no text at all')
    if got_seq == want_seq and not frame['missing'] and not frame['extra']:
        return dict(base, status='PASS', ordered=True)
    ops = difflib.SequenceMatcher(a=want_seq, b=got_seq, autojunk=False).get_opcodes()
    wrong = [dict(want=want_seq[i1:i2], read=got_seq[j1:j2]) for tag, i1, i2, j1, j2 in ops if tag in ('replace', 'insert')]
    unread = [want_seq[i1:i2] for tag, i1, i2, j1, j2 in ops if tag == 'delete']
    if wrong or frame['extra']:
        return dict(base, status='FAIL', reason='OCR read different or extra text', wrong=wrong, unread=unread)
    skipped = [t for run in unread for t in run]
    if (sum(len(r) for r in unread) > MAX_UNREAD_TOKENS or any(len(r) > 2 for r in unread)
            or Counter(frame['missing']) - Counter(skipped)):
        return dict(base, status='FAIL', reason='too much text unread to treat as an OCR skip', wrong=[], unread=unread)
    return dict(base, status='UNVERIFIED', reason=f'OCR skipped {len(skipped)} short token(s); nothing read wrongly or added', wrong=[], unread=unread)


def plate_qa(d):
    if not d.get('plate'):
        return dict(status='PASS', reason='no plate: fully local geometry')
    import anim_art as A
    art = next((i for i in A.load()['items'] if i['art_id'] == d['plate']['art_id']), None)
    if art is None or art['sha256'] != d['plate']['sha256'] or file_hash(HERE / art['file']) != art['sha256']:
        return dict(status='FAIL', reason='plate missing from the art registry or its SHA changed')
    tf = art.get('text_free') or {}
    if tf.get('ocr_lines') not in ([], None) or not (tf.get('visual_checked') or tf.get('visual')):
        return dict(status='FAIL', reason='plate has no text-free record (OCR + visual)')
    return dict(status='PASS', art_id=art['art_id'], sha256=art['sha256'])


def aggregate(checks):
    states = [c['status'] for c in checks.values()]
    return 'FAIL' if 'FAIL' in states else 'BLOCKED' if 'BLOCKED' in states else 'UNVERIFIED' if 'UNVERIFIED' in states else 'PASS'


def render_batch(batch, rasterizer=None, engine=None):
    from prompt_builder import load_presets
    from diagnostics import flags
    from imagecheck import verify_image, read_dimensions
    from textcheck import ocr
    bdir = Path(batch)
    manifest = read_json(bdir / 'batch.json')
    if manifest.get('mode') != 'diagnostic_preview' or manifest.get('route') != 'local':
        raise ValueError('diagnostic render applies to local diagnostic_preview batches')
    presets = load_presets()
    engine = engine or ocr
    dest = bdir / 'stills'
    dest.mkdir(parents=True, exist_ok=True)

    def run(browser):
        result = read_json(dest / 'qa.json', {})
        for item in manifest['items']:
            bad = flags(presets, item)
            if bad:
                raise ValueError(item['id'] + ': item fails its gate: ' + ', '.join(bad))
            d = item['effective_snapshot']['diagnostic']
            pq = plate_qa(d)
            if pq['status'] != 'PASS':
                result[item['id']] = dict(status='FAIL', plate=pq, credits=0, visual_review='pending')
                continue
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
            technical = bool(verify_image(media).get('ok')) and read_dimensions(media) == (w, h)
            checks = dict(technical=dict(status='PASS' if technical else 'FAIL'),
                          layout=dict(status='FAIL' if evidence.get('overflow', True) else 'PASS', evidence=evidence),
                          contrast=contrast_check(d, evidence), plate=pq,
                          text=text_check(item, media, evidence, engine) if technical else dict(status='FAIL', reason='no decodable PNG'))
            result[item['id']] = dict(checks, status=aggregate(checks), spec_sha256=digest(item), media_sha256=file_hash(media), credits=0,
                                      visual_review='pending')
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
    """What a chat operator shows Max: each rendered PNG with its QA, plus one local HTML page with all of them."""
    bdir = Path(batch)
    manifest = read_json(bdir / 'batch.json')
    qa = read_json(bdir / 'stills/qa.json', {})
    rows = []
    for item in manifest['items']:
        media = bdir / 'stills' / (item['id'] + '.png')
        q = qa.get(item['id'], {})
        rows.append(dict(id=item['id'], png=str(media) if media.is_file() else None, status=q.get('status', 'not rendered'),
                         checks={k: q[k]['status'] for k in ('technical', 'layout', 'contrast', 'plate', 'text') if k in q},
                         text_reason=(q.get('text') or {}).get('reason'), style=item['effective_snapshot']['diagnostic']['style'],
                         funnel=item['funnel'], first_screen=item['first_screen']))
    page = ''.join(f'<figure><img src="stills/{html.escape(r["id"])}.png" width="360"><figcaption>{html.escape(r["id"])} · {html.escape(r["style"])} · '
                   f'{html.escape(r["status"])}</figcaption></figure>' for r in rows if r['png'])
    (bdir / 'album.html').write_text('<!doctype html><meta charset="utf-8"><body style="font-family:sans-serif;display:flex;flex-wrap:wrap;gap:16px">'
                                     + page + '</body>', encoding='utf-8')
    return dict(batch_id=manifest['batch_id'], album=str(bdir / 'album.html'), items=rows)


def verdict(batch, iid, value, reviewer, reason, confirm_text=False):
    from diagnostics import AGENT
    if unattended() or not str(reviewer).strip() or AGENT.search(str(reviewer)) or value not in ('approve', 'reject', 'rework'):
        raise ValueError('human verdict required (agents and unattended runs cannot judge)')
    bdir = Path(batch)
    manifest = read_json(bdir / 'batch.json')
    item = next((i for i in manifest['items'] if i['id'] == iid), None)
    if item is None:
        raise ValueError('unknown item ' + str(iid))
    media = bdir / 'stills' / (iid + '.png')
    if not media.is_file():
        raise ValueError('render the preview first (diagnostic render)')
    q = read_json(bdir / 'stills/qa.json', {}).get(iid, {})
    if confirm_text and (q.get('text') or {}).get('status') != 'UNVERIFIED':
        raise ValueError('--confirm-text clears only an UNVERIFIED text check (a few OCR-skipped words); a FAIL needs a new render')
    with state_lock(bdir):
        path = bdir / 'stills/verdicts.json'
        data = read_json(path, {})
        from textcheck import expected_strings
        data[iid] = dict(v=value, reviewer=str(reviewer).strip(), reason=reason, at=now_iso(), media_sha256=file_hash(media), spec_sha256=digest(item))
        if confirm_text:                      # the human read every visible string on this exact PNG and it matches this list
            data[iid]['text_confirmed'] = expected_strings(item)
            data[iid]['text_qa_sha256'] = digest(q.get('text'))
        write_json(path, data)
    return data[iid]


def export(batch, state=None):
    from diagnostics import AGENT
    from textcheck import expected_strings
    bdir = Path(batch)
    manifest = read_json(bdir / 'batch.json')
    qa = read_json(bdir / 'stills/qa.json', {})
    verdicts = read_json(bdir / 'stills/verdicts.json', {})
    items = []
    for item in manifest['items']:
        v, q = verdicts.get(item['id'], {}), qa.get(item['id'], {})
        if v.get('v') != 'approve':
            continue
        media = bdir / 'stills' / (item['id'] + '.png')
        text = (q.get('text') or {}).get('status')
        confirmed = (text == 'UNVERIFIED' and v.get('text_confirmed') == expected_strings(item) and v.get('text_qa_sha256') == digest(q.get('text')))
        if (AGENT.search(str(v.get('reviewer', ''))) or not (text == 'PASS' or confirmed)
                or any((q.get(k) or {}).get('status') != 'PASS' for k in ('technical', 'layout', 'contrast', 'plate'))):
            raise ValueError(item['id'] + ': human approval and passing QA required (UNVERIFIED text only with verdict --confirm-text)')
        if (q.get('spec_sha256') != digest(item) or v.get('spec_sha256') != digest(item) or v.get('media_sha256') != file_hash(media)
                or q.get('media_sha256') != file_hash(media)):
            raise ValueError(item['id'] + ': stale QA or verdict (the PNG or the item changed)')
        items.append(dict(item, qa=q, human=v))
    if not items:
        raise ValueError('no human-approved diagnostic previews')
    dest = bdir / 'export-stills'
    dest.mkdir(exist_ok=True)
    for item in items:
        shutil.copyfile(bdir / 'stills' / (item['id'] + '.png'), dest / (item['id'] + '.png'))
    write_json(dest / 'manifest.json', dict(batch_id=manifest['batch_id'], items=items, credits=0, lesson='L7'))
    if state is not None:                      # the ad name = the file name: learn joins results to these factory IDs
        from core import load_registry
        with state_lock(Path(state)):
            reg = load_registry(Path(state))
            for item in items:
                d = item['effective_snapshot']['diagnostic']
                reg['items'][item['id']] = dict(id=item['id'], batch_id=manifest['batch_id'], status='exported_local', lesson='L7', format='diagnostic_preview',
                                                angle=item['angle'], persona=item['persona'], hook_id=item['hook_id'], style=d['style'], funnel=d['funnel'],
                                                ratio=item['ratio'], local_path=str(dest / (item['id'] + '.png')), sha256=file_hash(dest / (item['id'] + '.png')))
            write_json(Path(state) / 'registry.json', reg)
    return dest
