"""Explicit fixture approvals; no-op outside the isolated runner."""
from contextlib import nullcontext
import os

def register_script(path,role='fake_codex'):
    if os.environ.get('FACTORY_TEST_ROOT'):
        import offline38
        offline38.register_script(path,role)

def allow_command(argv):
    if os.environ.get('FACTORY_TEST_ROOT'):
        import offline38
        return offline38.allow_command(argv)
    return nullcontext()
