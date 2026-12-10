"""Банк форматов Runneth: сохранённые страницы библиотеки форматов складываем в один JSON.

`parse_page` разбирает одну сохранённую страницу (определение, среда, воронка, когда брать, механики и живые
примеры с разбором), `build` собирает папку страниц в `presets/runneth_formats.json`. Только чтение файлов,
сеть не нужна: страницы сохраняет человек.
"""
from __future__ import annotations

import argparse
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCHEMA = "persprotect.runneth-formats/v1"
OUT = ROOT / "presets" / "runneth_formats.json"
TAG = re.compile(r"<[^>]+>")


def text(fragment):
    """Теги вон, сущности обратно, пробелы в один."""
    return " ".join(html.unescape(TAG.sub(" ", fragment or "")).split())


def _first(fragment, pattern):
    m = re.search(pattern, fragment or "", re.S)
    return text(m.group(1)) if m else ""


def _fact(page, name):
    """Плитка фактов: подпись и значение, между тегами может стоять перевод строки."""
    return _first(page, r'<p class="fact-tile-label">\s*' + re.escape(name) + r'\s*</p>\s*<p class="fact-tile-value">(.*?)</p>')


def _section(page, label):
    m = re.search(r'<section[^>]*aria-label="' + re.escape(label) + r'"[^>]*>(.*?)</section>', page or "", re.S)
    return m.group(1) if m else ""


def _heading(chunk, name):
    """Текст после `# name` до следующего заголовка разбора; заголовки в HTML — span.md-h."""
    m = re.search(r'<span class="md-h"># ' + re.escape(name) + r'</span>(.*?)(?=<span class="md-h">#|\Z)', chunk, re.S)
    return text(m.group(1)) if m else ""


def _example(chunk):
    """Один пример галереи: бренд, категория, живой ли, картинка или видео, теги и разбор."""
    m = re.search(r'<div class="gallery-media">(.*?)</div>', chunk, re.S)
    media = m.group(1) if m else ""
    video, body = chunk.find("<video"), chunk.find("gallery-body")
    kind = "video" if video != -1 and (body == -1 or video < body) else "image"
    if kind == "video":
        src = re.search(r'<source[^>]*src="([^"]+)"', media or chunk, re.S)
    else:
        src = re.search(r'<img[^>]*src="([^"]+)"', media, re.S)
    tags = []
    for inner in re.findall(r'<a class="tag-pill vf[^"]*"[^>]*>(.*?)</a>', chunk, re.S):
        tags.append(text(re.sub(r'<span class="tag-pill-arrow".*?</span>', " ", inner, flags=re.S)))
    return dict(brand=_first(chunk, r'<span class="gallery-brand-name">(.*?)</span>'),
                category=_first(chunk, r'class="gallery-brand-cat[^"]*"[^>]*>(.*?)</(?:span|a)>'),
                active="gallery-active-badge" in chunk,
                kind=kind, media_url=html.unescape(src.group(1)) if src else "",
                tags=[t for t in tags if t],
                summary=_heading(chunk, "Ad summary"), visual_style=_heading(chunk, "Visual style"), hooks=_heading(chunk, "Hooks"))


def parse_page(page, slug):
    """Одна страница формата: slug из файла, имя из заголовка раздела, дальше плитки, механики и галерея."""
    page = page or ""
    lead = page.split("site-fact-tiles", 1)[0]
    definition = _first(lead, r'<p class="site-fmt-intro"[^>]*>(.*?)</p>') or _first(lead, r"<p[^>]*>(.*?)</p>")
    medium, funnel = _fact(page, "Medium"), _fact(page, "Funnel fit")
    when = _section(page, "When to use")
    return dict(slug=slug,
                name=_first(page, r"<h2>\s*When to use the (.+?) format\s*</h2>") or _first(page, r"What is the (.+?) ad format") or slug,
                definition=definition,
                medium=medium, funnel=funnel, static_possible="Static" in medium,
                when_to_use=_first(when, r"<p[^>]*>(.*?)</p>"),
                mechanics=[text(x) for x in re.findall(r'<span class="chip chip-mech">(.*?)</span>', page, re.S)],
                refreshed=_first(page, r'<p class="site-gallery-caption">(.*?)</p>'),
                examples=[_example(chunk) for chunk in re.split(r'<article[^>]*class="gallery-item[^"]*"[^>]*>', page)[1:]])


def build(src_dir, out_path=OUT):
    """Все страницы папки, кроме index.html, — в один банк. Форматы сортируются по slug."""
    formats = []
    for path in sorted(Path(src_dir).glob("*.html")):
        if path.name == "index.html":
            continue
        page = parse_page(path.read_text(encoding="utf-8"), path.stem)
        if page["name"]:
            formats.append(page)
    formats.sort(key=lambda f: f["slug"])
    data = {"schema": SCHEMA, "formats": formats}
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return data


def cmd_build(a):
    data = build(a.src, a.out)
    print(f'Форматов в банке: {len(data["formats"])}. Записано: {a.out}')
    return 0


def register(sp):
    p = sp.add_parser("build", help="собрать банк форматов из папки с сохранёнными страницами")
    p.add_argument("--from", dest="src", required=True, help="папка с сохранёнными страницами *.html")
    p.add_argument("--out", default=str(OUT), help="куда писать банк, по умолчанию presets/runneth_formats.json")
    p.set_defaults(fn=cmd_build)
    return sp


def main(argv=None):
    p = argparse.ArgumentParser(prog="runneth_bank.py", description="Банк форматов Runneth для завода: сохранённые страницы библиотеки в один JSON")
    register(p.add_subparsers(dest="action", required=True))
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
