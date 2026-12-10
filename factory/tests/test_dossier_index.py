# -*- coding: utf-8 -*-
"""BRIEF-35 dossier index: the studio cites the dossier, so the parser must read every angle, persona and table row."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import dossier as D  # noqa: E402

MINI = """# Dossier

## 3. Audience map

### Persona 1 — "The Tester" (core)

- **Who they are:** 65–80, has had the same number for years.
- **Main goal:** a quiet phone.
- **Triggers:** a move.
- **Voice of Customer:**
  - "They call every morning." (YouTube) ✅

**Situational moments — P1**
1. 6:30 a.m.: the first call.
2. Lunch: three calls in a row.

## 11. Marketing angles

**A1. Blocking alone is a losing game**
- *Type:* Pain / New mechanism · *Persona:* P1 · *Awareness:* Problem → Solution aware
- *Core message:* Blocking hides callers.
- *Formula:* PAS · *Format:* phone skit (PP_036 pattern)
- *Internal test:* PP_036 sold; PP_31 too.
- ⚠️ *Compliance:* never imply Medicare. **Do NOT copy from PP_036:** the end card.

**A2. Second angle**
- *Type:* Pain · *Persona:* P2 · *Awareness:* Unaware

## 12. Hook bank

## 13. Emotional themes for stories (UGC / long-form)

**1. Liberation — "Trapped → Free"**
- *Arc:* Trapped → Free · *Core trigger:* the morning call.
- *Best persona:* P1 · *Structure:* Hook-Story-Offer.

## 14. Creative implications & framework guide

### Recommended formats by angle

| Angle | Best format |
|---|---|
| A1 Blocking alone | Phone skit |
| A2 Second | Static |

### Visual metaphors / scenes
- A phone face-down at dawn.

## 15. Copy brief
"""


class MiniDossier(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        path = Path(self.tmp.name) / "DOSSIER.md"
        path.write_text(MINI, encoding="utf-8")
        self.env = patch.dict(os.environ, FACTORY_DOSSIER=str(path))
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_angle_fields(self):
        a = D.angle("A1")
        self.assertEqual(a["title"], "Blocking alone is a losing game")
        self.assertEqual(a["personas"], ["P1"])
        self.assertEqual(a["awareness_codes"], ["PA", "SA"])
        self.assertEqual(a["formula"], "PAS")
        self.assertEqual(a["mentions"], ["PP_036", "PP_31"])
        self.assertEqual(a["dont_copy"], "the end card.")
        self.assertEqual(a["recommended_format"], "Phone skit")
        self.assertEqual(D.angle("A2")["awareness_codes"], ["UA"])

    def test_personas_themes_metaphors(self):
        p = D.personas()[0]
        self.assertEqual(p["id"], "P1")
        self.assertEqual(p["moments"], ["6:30 a.m.: the first call.", "Lunch: three calls in a row."])
        self.assertEqual(len(p["voc"]), 1)
        self.assertEqual(D.themes()[0]["personas"], ["P1"])
        self.assertEqual(D.metaphors(), ["A phone face-down at dawn."])


class RealDossier(unittest.TestCase):
    def setUp(self):
        if not D.path().exists():
            self.skipTest(f"dossier not found at {D.path()} (set FACTORY_DOSSIER or FACTORY_PROJECT_ROOT)")

    def test_counts_and_key_rows(self):
        'L0.1'
        angles = D.angles()
        self.assertEqual([a["id"] for a in angles], [f"A{i}" for i in range(1, 25)])
        self.assertEqual(len(D.formats_by_angle()), 24)
        self.assertEqual([p["id"] for p in D.personas()], ["P1", "P2", "P3", "P4"])
        self.assertGreaterEqual(len(D.personas()[0]["moments"]), 5)
        self.assertEqual(len(D.themes()), 5)
        a3 = D.angle("A3")
        self.assertIn("TRY IT FREE RIGHT NOW", a3["dont_copy"])
        self.assertIn("PP_036", a3["mentions"])
        for a in angles:
            self.assertTrue(a.get("core_message"), a["id"])
            self.assertTrue(a["personas"], a["id"])


if __name__ == "__main__":
    unittest.main()
