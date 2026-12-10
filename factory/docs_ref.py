"""Generate docs/reference/cli.md from the real argparse trees of factory.py and vif.py.

    python docs_ref.py          # rewrite docs/reference/cli.md
    python docs_ref.py --check  # exit 1 if the file is stale (tests/test_docs.py runs this)

The reference is generated, so it cannot drift from the code: a new command, flag, default or choice
changes the file and the docs test fails until it is regenerated. Meaning and recipes live in the
hand-written docs (docs/*.md); this file is only the exact surface.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
TARGET = HERE / "docs" / "reference" / "cli.md"


def factory_parser():
    import importlib
    package = sys.modules.get("factory")
    # Under the test runner `factory` is the package (factory/__init__.py); run directly it is factory.py.
    module = importlib.import_module("factory.factory") if hasattr(package, "__path__") else importlib.import_module("factory")
    return module.build_parser()


def vif_parser():
    import vif
    return vif.full_parser()


def _sub(parser):
    return next((a for a in parser._actions if isinstance(a, argparse._SubParsersAction)), None)


def command_paths(parser, prefix=()):
    """Every command path with its parser, depth-first in definition order: [(('anim', 'music', 'list'), parser), ...]."""
    out = []
    sub = _sub(parser)
    if sub is None:
        return out
    for name, child in sub.choices.items():
        path = prefix + (name,)
        out.append((path, child))
        out.extend(command_paths(child, path))
    return out


def leaf_paths(parser):
    """Command paths that are runnable (no nested sub-commands)."""
    return [path for path, child in command_paths(parser) if _sub(child) is None]


def _show_default(value) -> str:
    if value in (None, False, [], "", argparse.SUPPRESS):
        return ""
    text = str(value)
    try:  # absolute paths of this machine -> paths relative to factory/
        p = Path(text)
        if p.is_absolute():
            text = "factory/" + p.resolve().relative_to(HERE).as_posix()
    except (ValueError, OSError):
        pass
    return f"`{text}`"


def _cell(text: str) -> str:
    return (text or "").replace("|", "\\|").replace("\n", " ")


def _args_table(parser) -> list[str]:
    rows = []
    for action in parser._actions:
        if isinstance(action, (argparse._HelpAction, argparse._SubParsersAction)):
            continue
        name = ", ".join(action.option_strings) if action.option_strings else f"<{action.dest}>"
        required = "да" if (action.required or not action.option_strings and action.nargs not in ("?", "*")) else ""
        if isinstance(action, (argparse._StoreTrueAction, argparse._StoreFalseAction)):
            kind = "флаг"
        elif action.nargs in ("+", "*") or isinstance(action, (argparse._AppendAction, argparse._ExtendAction)):
            kind = "список"
        else:
            kind = getattr(action.type, "__name__", "") or "строка"
            kind = {"str": "строка", "int": "целое", "float": "число"}.get(kind, kind)
        choices = ", ".join(f"`{c}`" for c in action.choices) if action.choices else ""
        rows.append(f"| `{name}` | {kind} | {required} | {_show_default(action.default)} | {choices} | {_cell(action.help or '')} |")
    if not rows:
        return ["Без аргументов."]
    return ["| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |",
            "|---|---|---|---|---|---|", *rows]


def render() -> str:
    lines = ["# Справочник CLI (сгенерирован из кода)", "",
             "> Не править руками: файл пишет `python docs_ref.py` из парсеров `factory.py` и `vif.py`.",
             "> Тест `tests/test_docs.py` падает, если файл отстал от кода. Смысл команд и рецепты — в [docs/README.md](../README.md).",
             "> Запуск: из папки `factory/` — `python factory.py <команда>` и `python vif.py <команда>`.", ""]
    for prog, parser in (("factory.py", factory_parser()), ("vif.py", vif_parser())):
        paths = command_paths(parser)
        lines += [f"## {prog}", "", "Команды: " + ", ".join(f"`{' '.join(p)}`" for p, _ in paths), ""]
        for path, child in paths:
            lines.append(f"### `{prog} {' '.join(path)}`")
            lines.append("")
            if child.description or child.description is None and getattr(child, "help", None):
                lines += [child.description, ""]
            nested = _sub(child)
            if nested is not None:
                lines += ["Подкоманды: " + ", ".join(f"`{' '.join(path + (n,))}`" for n in nested.choices), ""]
            lines += _args_table(child)
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    check = "--check" in (argv if argv is not None else sys.argv[1:])
    text = render()
    current = TARGET.read_text(encoding="utf-8") if TARGET.exists() else None
    if check:
        if current != text:
            print(f"STALE {TARGET.relative_to(HERE).as_posix()}: run `python docs_ref.py`", file=sys.stderr)
            return 1
        print("OK docs/reference/cli.md is current")
        return 0
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {TARGET.relative_to(HERE).as_posix()} ({text.count(chr(10))} lines)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
