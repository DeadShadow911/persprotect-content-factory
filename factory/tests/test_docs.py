# -*- coding: utf-8 -*-
"""Guard: the factory's own documentation (factory/AGENTS.md + factory/docs/) must cover what the code can do.

Max, 04.10.2026: «у модуля креативного завода должна быть своя документация, чтобы любой агент типа Claude, Codex
или Hermes мог без проблем разобраться, как что работает, и дать пользователю использовать весь функционал».
A new command, axis, template or preset file without a docs entry fails here, so the docs cannot silently lag behind.
"""
import argparse
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from factory import docs_ref  # noqa: E402

DOCS = HERE / "docs"
ENTRY = HERE / "AGENTS.md"
LINK = re.compile(r"\[[^\]]*\]\(([^)#\s]+)(?:#[^)]*)?\)")


def narrative() -> str:
    """All hand-written docs: AGENTS.md and docs/**/*.md except the generated reference."""
    parts = [ENTRY.read_text(encoding="utf-8")] if ENTRY.exists() else []
    for path in sorted(DOCS.rglob("*.md")):
        if path.parent.name != "reference":
            parts.append(path.read_text(encoding="utf-8"))
    return "\n".join(parts)


def read(name: str) -> str:
    path = DOCS / name
    return path.read_text(encoding="utf-8") if path.exists() else ""


class DocsTests(unittest.TestCase):
    def test_every_runnable_argument_has_help(self):
        exceptions = set()  # No undocumented user-facing arguments are allowed.
        missing = []
        for prog, parser in (("factory", docs_ref.factory_parser()), ("vif", docs_ref.vif_parser())):
            for path, child in docs_ref.command_paths(parser):
                for action in child._actions:
                    if isinstance(action, (argparse._HelpAction, argparse._SubParsersAction)):
                        continue
                    key = (prog, path, action.dest)
                    if not action.help and key not in exceptions:
                        missing.append(key)
        self.assertEqual(missing, [])

    def test_paid_command_help_requires_explicit_consent(self):
        for parser, command in ((docs_ref.factory_parser(), "gen"), (docs_ref.vif_parser(), "submit")):
            child = next(child for path, child in docs_ref.command_paths(parser) if path == (command,))
            self.assertIn("spends credits", child.format_help())
            self.assertIn("only after explicit user consent", child.format_help())

    def test_cli_reference_is_generated_from_current_code(self):
        self.assertEqual(docs_ref.main(["--check"]), 0, "run `python docs_ref.py` in factory/ and commit the new cli.md")

    def test_every_runnable_command_has_an_example_in_the_docs(self):
        text = narrative()
        missing = [f"factory.py {' '.join(p)}" for p in docs_ref.leaf_paths(docs_ref.factory_parser())
                   if f"factory.py {' '.join(p)}" not in text]
        missing += [f"vif.py {' '.join(p)}" for p in docs_ref.leaf_paths(docs_ref.vif_parser())
                    if f"vif.py {' '.join(p)}" not in text]
        self.assertEqual(missing, [], "add a real example invocation of these commands to factory/docs/*.md")

    def test_planning_axes_are_documented(self):
        from concepts import PLANNING_AXES
        text = read("concepts-packs.md")
        self.assertEqual([x for x in PLANNING_AXES if f"`{x}`" not in text], [], "docs/concepts-packs.md")

    def test_anim_axes_and_templates_are_documented(self):
        from anim_compile import AXES, TEMPLATES
        text = read("anim.md")
        missing = [f"axis:{x}" for x in AXES if f"`{x}`" not in text]
        missing += [f"template:{t}" for t in (*TEMPLATES, "L0") if f"`{t}`" not in text]
        self.assertEqual(missing, [], "docs/anim.md")

    def test_every_preset_file_is_described(self):
        text = read("presets.md")
        names = [p.name for p in sorted((HERE / "presets").iterdir()) if not p.name.startswith((".", "__"))]
        self.assertEqual([n for n in names if n not in text], [], "docs/presets.md")

    def test_relative_links_resolve(self):
        broken = []
        files = [ENTRY, HERE / "CLAUDE.md", HERE / "HERMES.md", *sorted(DOCS.rglob("*.md"))]
        for path in files:
            if not path.exists():
                continue
            for target in LINK.findall(path.read_text(encoding="utf-8")):
                if re.match(r"^[a-z]+:", target):  # http:, https:, mailto:
                    continue
                if not (path.parent / target).resolve().exists():
                    broken.append(f"{path.relative_to(HERE).as_posix()} -> {target}")
        self.assertEqual(broken, [])

    def test_entry_points_link_every_doc(self):
        self.assertTrue(ENTRY.exists(), "factory/AGENTS.md is the entry point for every agent")
        index = read("README.md")
        entry = ENTRY.read_text(encoding="utf-8")
        self.assertIn("docs/README.md", entry)
        unlinked = [p.relative_to(DOCS).as_posix() for p in sorted(DOCS.rglob("*.md"))
                    if p.name != "README.md" and p.relative_to(DOCS).as_posix() not in index]
        self.assertEqual(unlinked, [], "link these from docs/README.md")
        claude = (HERE / "CLAUDE.md").read_text(encoding="utf-8") if (HERE / "CLAUDE.md").exists() else ""
        self.assertIn("@AGENTS.md", claude, "factory/CLAUDE.md must import AGENTS.md for Claude Code")
        self.assertIn("docs/README.md", (HERE / "HERMES.md").read_text(encoding="utf-8"), "HERMES.md must point to the docs")

    def test_leaf_detection_sees_nested_and_registered_commands(self):
        factory_leaves = {" ".join(p) for p in docs_ref.leaf_paths(docs_ref.factory_parser())}
        vif_leaves = {" ".join(p) for p in docs_ref.leaf_paths(docs_ref.vif_parser())}
        self.assertIn("anim music approve", factory_leaves)
        self.assertNotIn("anim", factory_leaves)
        self.assertIn("submit", vif_leaves)  # registered by vif_exec, not build_parser
        self.assertIn("assemble", vif_leaves)


if __name__ == "__main__":
    unittest.main()
