# -*- coding: utf-8 -*-
"""ChromiumStates points TEMP/TMP at the batch scratch while Playwright starts. Playwright's Python side calls tempfile.gettempdir(),
which caches the scratch path in tempfile.tempdir; after the scratch dir is deleted every later tempfile call in the same process
failed with WinError 3 (found 04.10.2026 when the live still test ran before other tests). The cache must be restored."""
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import anim_render  # noqa: E402


class FakeBrowser:
    def route(self, *a, **k):
        pass

    def close(self):
        pass


class FakePW:
    chromium = object()

    def stop(self):
        pass


class FakeStarter:
    def start(self):
        tempfile.tempdir = None
        tempfile.gettempdir()  # what Playwright does: caches the current TEMP (the scratch dir)
        return FakePW()


class TempdirRestoreTests(unittest.TestCase):
    def test_tempfile_cache_is_restored_after_playwright_start(self):
        before = tempfile.gettempdir()
        sync_api = types.ModuleType("playwright.sync_api")
        sync_api.sync_playwright = lambda: FakeStarter()
        browser_mod = types.ModuleType("competitors.browser")
        browser_mod.launch_chromium = lambda *a, **k: FakeBrowser()
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.dict(sys.modules, {"playwright": types.ModuleType("playwright"), "playwright.sync_api": sync_api,
                                              "competitors": types.ModuleType("competitors"), "competitors.browser": browser_mod}):
            states = anim_render.ChromiumStates(Path(tmp))
            states.__enter__()
            scratch = Path(tmp) / "scratch"
            self.assertFalse(Path(tempfile.gettempdir()).resolve().is_relative_to(scratch.resolve()),
                             "tempfile.tempdir still points into the batch scratch")
        self.assertEqual(tempfile.gettempdir(), before)
        with tempfile.TemporaryDirectory():  # later temp work in the same process keeps working
            pass


if __name__ == "__main__":
    unittest.main()
