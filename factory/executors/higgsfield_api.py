# -*- coding: utf-8 -*-
"""Public Higgsfield API executor (stub).

The factory today runs through an MCP-enabled agent (see ../EXECUTOR.md). When the team gets
API credentials, set HF_API_KEY / HF_API_SECRET and implement `submit(batch) -> results` here;
the CLI contract (batch.json in, results.json out) stays the same.
"""
import os


def submit(batch: dict) -> list:
    if not (os.environ.get("HF_API_KEY") and os.environ.get("HF_API_SECRET")):
        raise NotImplementedError("Public API executor not wired; use MCP executor (EXECUTOR.md).")
    raise NotImplementedError("Public API executor not wired; use MCP executor (EXECUTOR.md).")
