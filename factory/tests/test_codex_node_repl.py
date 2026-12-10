"""Hotfix 08.10.2026 (Claude): every factory `codex exec` disables the node_repl MCP server.

A running Codex session spawns node_repl.exe and locks it; the Windows sandbox setup of the next Codex then fails with
"setup refresh had errors" (os error 32, ~/.codex/.sandbox/sandbox.2026-10-08.log). The factory never needs node_repl.
"""
import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class NoNodeRepl(unittest.TestCase):
    def test_flag_value(self):
        from executors.chatgpt_codex import NO_NODE_REPL
        self.assertEqual(NO_NODE_REPL, ['-c', 'mcp_servers.node_repl.enabled=false'])

    def test_every_codex_exec_call_carries_the_flag(self):
        for rel in ('executors/chatgpt_codex.py', 'cp_runtime.py'):
            tree = ast.parse((ROOT/rel).read_text(encoding='utf-8-sig'))
            calls = [n for n in ast.walk(tree) if isinstance(n, ast.List) and n.elts and isinstance(n.elts[0], ast.Constant) and n.elts[0].value == 'exec']
            self.assertTrue(calls, rel)
            for node in calls:
                self.assertTrue(any(isinstance(e, ast.Starred) and getattr(e.value, 'id', '') == 'NO_NODE_REPL' for e in node.elts), rel)


if __name__ == '__main__':
    unittest.main()
