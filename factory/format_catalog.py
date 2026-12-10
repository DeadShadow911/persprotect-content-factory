"""Load and present the factory's lesson-format catalog."""

from __future__ import annotations

import argparse
from difflib import SequenceMatcher
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
SCHEMA = "persprotect.lesson-formats/v1"


def _read_json(path: Path) -> Any:
    try:
        with path.open("r", encoding="utf-8") as stream:
            return json.load(stream)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Не удалось прочитать {path}: {exc}") from exc


def load(root: Path | str = ROOT) -> dict:
    data = _read_json(Path(root) / "presets" / "lesson_formats.json")
    validate(data)
    return data


def validate(data: Any) -> None:
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise ValueError(f"Ожидалась схема {SCHEMA}")
    formats = data.get("formats")
    if not isinstance(formats, list):
        raise ValueError("Поле formats должно быть списком")

    seen: set[str] = set()
    required = ("title_ru", "say_ru", "start", "doc", "smoke", "strong")
    for index, fmt in enumerate(formats):
        if not isinstance(fmt, dict):
            raise ValueError(f"Формат #{index + 1}: ожидается объект")
        fmt_id = fmt.get("id")
        label = str(fmt_id) if fmt_id is not None else f"формат #{index + 1}"
        if not isinstance(fmt_id, str) or not fmt_id.strip():
            raise ValueError(f"{label}: поле id должно быть непустой строкой")
        if fmt_id in seen:
            raise ValueError(f"{fmt_id}: дублирующийся id")
        seen.add(fmt_id)
        for field in required:
            value = fmt.get(field)
            if field in ("start", "smoke", "strong"):
                valid = isinstance(value, list) and bool(value)
            elif field == "doc":
                valid = isinstance(value, str) and bool(value.strip())
            else:
                valid = isinstance(value, str) and bool(value.strip())
            if not valid:
                raise ValueError(f"{fmt_id}: поле {field} должно быть непустым")


def _normalize(value: str) -> str:
    return " ".join(value.casefold().replace("ё", "е").split())


# A word right after "не", "без", "not"… (one filler word allowed: "не надо аватар") does not count.
_NEGATION = re.compile(r"(?:^|[^\w])(?:не|нет|без|кроме|not|no|without|non)\s+(?:\w+\s+)?$")
_STATIC_WORDS = ("статичн", "статик", "картинк", "баннер", "static", "image", "picture", "banner")
_VIDEO_WORDS = ("видео", "ролик", "video", "reel", "clip", "клип")


def _found(ask: str, word: str) -> bool:
    """The word occurs at least once without a negation right before it."""
    start = ask.find(word)
    while start >= 0:
        if not _NEGATION.search(ask[:start]):
            return True
        start = ask.find(word, start + 1)
    return False


def _stated_media(ask: str) -> str | None:
    static = any(_found(ask, word) for word in _STATIC_WORDS)
    video = any(_found(ask, word) for word in _VIDEO_WORDS)
    return "static" if static and not video else "video" if video and not static else None


def _fuzzy(tokens: list[str], word: str) -> str | None:
    """A typo in one long word: the typed token, or None. Long words only, so short words never collide."""
    if " " in word or len(word) < 6:
        return None
    for token in tokens:
        if abs(len(token) - len(word)) <= 2 and SequenceMatcher(None, token, word).ratio() >= .82:
            return token
    return None


def route(ask: str, root: Path | str = ROOT) -> dict:
    formats = load(root)["formats"]
    normalized_ask = _normalize(ask)
    stated = _stated_media(normalized_ask)
    tokens = re.findall(r"\w+", normalized_ask)
    # A medium the customer named rules out formats of the other medium.
    usable = [fmt for fmt in formats if not ((stated == "static" and fmt.get("media") == "video") or
                                             (stated == "video" and fmt.get("media") == "static"))]
    ranked: list[tuple[dict, int, list[str], bool]] = []
    for fmt in usable:
        matched: list[str] = []
        strong_matches: list[str] = []
        weak_matches: list[str] = []
        for field, target in (("strong", strong_matches), ("weak", weak_matches)):
            for word in fmt[field]:
                normalized_word = _normalize(word)
                if normalized_word and _found(normalized_ask, normalized_word):
                    target.append(word)
                    matched.append(word)
        score = 10 * len(strong_matches) + len(weak_matches)
        if score:
            ranked.append((fmt, score, matched, bool(strong_matches)))
    typos: dict[str, list[str]] = {}
    if not any(has_strong for *_, has_strong in ranked):
        # No exact strong word anywhere: try typos, and say so in the answer.
        by_id = {item[0]["id"]: item for item in ranked}
        for fmt in usable:
            hits = [(typed, word) for word in fmt["strong"] if (typed := _fuzzy(tokens, _normalize(word)))]
            if hits:
                typos[fmt["id"]] = [f"{typed} → {word}" for typed, word in hits]
                old = by_id.get(fmt["id"])
                score = (old[1] if old else 0) + 6 * len(hits)
                entry = (fmt, score, (old[2] if old else []) + [word for _, word in hits], True)
                by_id[fmt["id"]] = entry
        ranked = list(by_id.values())

    ranked.sort(key=lambda item: -item[1])
    candidates = [
        {"id": fmt["id"], "title_ru": fmt["title_ru"], "score": score, "matched": matched}
        for fmt, score, matched, _ in ranked
    ]
    if not ranked:
        return {"ask": ask, "status": "no_match", "best": None, "score": 0,
                "matched": [], "candidates": [], "typos": []}

    best_fmt, best_score, best_matched, has_strong = ranked[0]
    second_score = ranked[1][1] if len(ranked) > 1 else 0
    if has_strong and best_score > second_score:
        status, best = "match", best_fmt
    else:
        status, best = "ambiguous", None
    return {"ask": ask, "status": status, "best": best, "score": best_score,
            "matched": best_matched, "candidates": candidates, "typos": typos.get(best_fmt["id"], []) if best else []}


def coverage(fmt: dict, root: Path | str = ROOT) -> dict | None:
    registry = fmt.get("registry", [])
    if not registry:
        return None
    path = Path(root) / "presets" / "lessons.json"
    try:
        data = _read_json(path)
    except ValueError as exc:
        if not path.exists():
            return None
        raise exc
    items = [item for item in data.get("items", [])
             if str(item.get("id", "")).split(".", 1)[0] in registry]
    total = len(items)
    implemented = sum(item.get("status") == "implemented" for item in items)
    partial = sum(item.get("status") == "partial" for item in items)
    missing = sum(item.get("status") == "missing" for item in items)
    score = round(100 * (implemented + 0.5 * partial) / total, 1) if total else 0.0
    return {"items": total, "implemented": implemented, "partial": partial,
            "missing": missing, "score_pct": score}


def _format_with_coverage(fmt: dict, root: Path | str) -> dict:
    result = dict(fmt)
    result["coverage"] = coverage(fmt, root)
    return result


def samples_doc(root: Path | str = ROOT) -> dict:
    """Live sample of each format from presets/format_samples.json; no file -> empty doc."""
    path = Path(root) / "presets" / "format_samples.json"
    if not path.exists():
        return {"samples": {}}
    samples = _read_json(path).get("samples", {})
    if not isinstance(samples, dict):
        raise ValueError("Поле samples пресета образцов должно быть объектом")
    return {"samples": samples}


def _sample_status(sample: dict, root: Path | str) -> str:
    """Who watched the sample; a row whose file is gone is a lost file first of all."""
    file = str(sample.get("file", ""))
    if not file or not (Path(root) / file).exists():
        return "файл потерян"
    reviewer = str(sample.get("reviewed_by", "")).casefold()
    if reviewer == "max":
        return "смотрел Max"
    if reviewer == "claude":
        return "смотрел Claude"
    if reviewer == "human":
        return "смотрел человек"
    return "просмотр не записан"


def sample_rows(root: Path | str = ROOT) -> list[dict]:
    """One row per catalogue format, in catalogue order: id, title_ru, file, date, reviewed_by, credits, note, status."""
    formats = load(root)["formats"]
    samples = samples_doc(root)["samples"]
    rows: list[dict] = []
    for fmt in formats:
        row = {"id": fmt["id"], "title_ru": fmt.get("title_ru", ""), "file": "", "date": "",
               "reviewed_by": "", "credits": None, "note": "", "status": "нет образца"}
        sample = samples.get(row["id"])
        if isinstance(sample, dict):
            row.update({"file": str(sample.get("file", "")), "date": str(sample.get("date", "")),
                        "reviewed_by": str(sample.get("reviewed_by", "")),
                        "credits": sample.get("credits"), "note": str(sample.get("note", "")),
                        "status": _sample_status(sample, root)})
        rows.append(row)
    return rows


def _print_json(value: Any) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=1))


def _display_coverage(value: dict | None) -> str:
    return f"{value['score_pct']}%" if value is not None else "—"


def _catalog_line(fmt: dict, root: Path | str) -> str:
    cov = coverage(fmt, root)
    return f"{fmt['id']} · {fmt.get('lesson', '')} · {fmt['title_ru']} · деньги ({fmt.get('money_ru', '')}) · покрытие {_display_coverage(cov)}"


def _route_text(result: dict, formats: list[dict]) -> str:
    if result["status"] == "match":
        fmt = result["best"]
        needs = ", ".join(fmt.get("needs_max_ru", [])) or "ничего до вердикта"
        lines = ([f"Похоже, речь про это (опечатка: {', '.join(result['typos'])})."] if result.get("typos") else []) + [fmt["title_ru"], fmt["say_ru"], "Что делать:"]
        lines.extend(fmt["start"])
        if fmt.get("then_ru"):
            lines.append(fmt["then_ru"])
        lines.extend([f"Деньги: {fmt.get('money_ru', '')}", f"Нужно от Max: {needs}",
                      f"Подробно: {fmt['doc']}"])
        return "\n".join(lines)
    if result["status"] == "ambiguous":
        candidates = result["candidates"][:5]
        if not candidates:
            candidates = [{"id": fmt["id"]} for fmt in formats]
        by_id = {fmt["id"]: fmt for fmt in formats}
        lines = ["Уточните, какой формат:"]
        lines.extend(f"{by_id[item['id']]['title_ru']} — {by_id[item['id']]['say_ru']}"
                     for item in candidates)
        return "\n".join(lines)
    return "\n".join(["Такого формата нет в каталоге. Что есть:",
                      *(f"{fmt['title_ru']} — {fmt['say_ru']}" for fmt in formats)])


def register(sp, common) -> None:
    catalog_parser = sp.add_parser("catalog", help="read-only format catalogue: a request in plain words → format, commands, money, what Max decides")
    actions = catalog_parser.add_subparsers(dest="catalog_action", required=True)
    root = ROOT

    def add_common(parser: argparse.ArgumentParser) -> None:
        if common is not None:
            common(parser)
        parser.add_argument("--json", action="store_true", help="print JSON")

    list_parser = actions.add_parser("list", help="all formats with money and lesson coverage")
    add_common(list_parser)
    list_parser.set_defaults(fn=lambda args: _catalog_list(args, root))

    route_parser = actions.add_parser("route", help="pick a format from a request in plain words")
    route_parser.add_argument("ask", help="the request in plain words")
    add_common(route_parser)
    route_parser.set_defaults(fn=lambda args: _catalog_route(args, root))

    show_parser = actions.add_parser("show", help="everything about one format")
    show_parser.add_argument("id", help="format id from catalog list")
    add_common(show_parser)
    show_parser.set_defaults(fn=lambda args: _catalog_show(args, root))

    samples_parser = actions.add_parser("samples", help="live sample of each format: file, date, who watched it")
    add_common(samples_parser)
    samples_parser.add_argument("--missing", action="store_true",
                                help="show only formats with no sample or a lost file")
    samples_parser.set_defaults(fn=lambda args: _catalog_samples(args, root))


def _catalog_list(args, root: Path | str) -> int:
    formats = load(root)["formats"]
    if args.json:
        _print_json([_format_with_coverage(fmt, root) for fmt in formats])
    else:
        for fmt in formats:
            print(_catalog_line(fmt, root))
    return 0


def _catalog_route(args, root: Path | str) -> int:
    result = route(args.ask, root)
    if args.json:
        _print_json(result)
    else:
        print(_route_text(result, load(root)["formats"]))
    return 0


def _catalog_show(args, root: Path | str) -> int:
    formats = load(root)["formats"]
    fmt = next((item for item in formats if item["id"] == args.id), None)
    if fmt is None:
        print(f"Неизвестный формат: {args.id}", file=sys.stderr)
        return 2
    if args.json:
        _print_json(_format_with_coverage(fmt, root))
    else:
        print(_catalog_line(fmt, root))
        print(f"Предложение: {fmt['say_ru']}")
        print(f"Носитель: {fmt.get('media', '')}")
        print(f"Реестр: {', '.join(fmt.get('registry', [])) or '—'}")
        print(f"Сильные слова: {', '.join(fmt['strong'])}")
        print(f"Слабые слова: {', '.join(fmt.get('weak', []))}")
        print("Что делать:")
        for command in fmt["start"]:
            print(command)
        if fmt.get("then_ru"):
            print(fmt["then_ru"])
        print(f"Деньги: {fmt.get('money_ru', '')}")
        needs = ", ".join(fmt.get("needs_max_ru", [])) or "ничего до вердикта"
        print(f"Нужно от Max: {needs}")
        print(f"Подробно: {fmt['doc']}")
        print(f"Проверки: {json.dumps(fmt['smoke'], ensure_ascii=False)}")
        cov = coverage(fmt, root)
        print(f"Покрытие: {_display_coverage(cov)}")
        if cov is not None:
            print(f"Уроков: {cov['items']} (готово {cov['implemented']}, частично {cov['partial']}, не готово {cov['missing']})")
    return 0


def _catalog_samples(args, root: Path | str) -> int:
    rows = sample_rows(root)
    if getattr(args, "missing", False):
        rows = [row for row in rows if row["status"] in ("нет образца", "файл потерян")]
    if args.json:
        _print_json(rows)
    else:
        for row in rows:
            print(f"{row['id']} · {row['status']} · {row['date'] or '—'} · {row['file'] or '—'}")
    return 0
