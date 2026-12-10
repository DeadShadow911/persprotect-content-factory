import json
import tempfile
import unittest
from pathlib import Path

from factory.dossier_import import (AGE_PATTERNS, angle_for, import_dossier,
                                     merge_hooks, normalized, parse_dossier)

FIXTURE = """## 9. Messaging architecture
- **Words to avoid:** revolutionary, digital footprint, dark web (overused, not removable), "you've been hacked", FREE trial (none).
**So yes / so no**
| So yes | So no |
|---|---|
| "May be exposed." | "You've been hacked." |
| "Requests sent." | "Removed forever." |
## 12. Hook bank
### Problem agitation (2)
1. "Your address may be online." [UA][PA][P3] *(exposure rule)*
2. "Fake 'Medicare' calls?" [PA][P1] 🔒 (proof needed)
### Question (2)
3. "Breach or fake toll text?" [SA][P2]
4. "Who called?" (no awareness tag)
### Social proof / credibility (2)
*Grounding:* Verified source on file.
5. "100,000+ people protected." [PrA]
6. "999 people protected." [PA]
## 15. Copy brief
```text
PRODUCT: Test
  Indented line.

```
## 16. Other
"""


class DossierImportTests(unittest.TestCase):
    def test_fixture(self):
        parsed = parse_dossier(FIXTURE)
        hooks = parsed['hooks']
        self.assertEqual(len(hooks), 6)
        self.assertEqual(hooks[0]['awareness'], ['UA', 'PA'])
        self.assertEqual(hooks[0]['personas'], ['P3'])
        self.assertEqual(hooks[0]['angle'], 'data_brokers')
        self.assertEqual(hooks[0]['type'], 'already_happened')
        self.assertTrue(hooks[0]['exposure_rule'])
        self.assertTrue(hooks[1]['medicare'])
        self.assertFalse(hooks[1]['use'])
        self.assertIn('proof', hooks[1]['note'])
        self.assertEqual(hooks[2]['angle'], 'leaks')
        self.assertEqual(hooks[3]['awareness'], ['PA'])
        self.assertTrue(hooks[4]['use'])
        self.assertIn('Verified source', hooks[4]['note'])
        self.assertFalse(hooks[5]['use'])
        self.assertEqual(hooks[4]['source'], 'dossier 2026-10-02 §12 #5 Social proof / credibility')
        self.assertEqual(parsed['forbidden_words'], ['revolutionary', 'digital footprint', 'dark web', "you've been hacked", 'free trial'])
        self.assertEqual(parsed['style_examples'], [{'yes': 'May be exposed.', 'no': "You've been hacked."}, {'yes': 'Requests sent.', 'no': 'Removed forever.'}])
        self.assertEqual(parsed['brief'], 'PRODUCT: Test\n  Indented line.\n\n')

    def test_merge_preserves_existing_decisions(self):
        hooks = parse_dossier(FIXTURE)['hooks']
        original = [{'text': 'YOUR ADDRESS MAY BE ONLINE!', 'use': False, 'signal': 'winner', 'personas': ['P1']},
                    {'text': 'Unrelated hook', 'use': True, 'signal': 'test'}]
        merged, added, updated = merge_hooks(original, hooks)
        self.assertEqual((len(merged), len(added), updated), (7, 5, 1))
        self.assertFalse(merged[0]['use'])
        self.assertEqual(merged[0]['signal'], 'winner')
        self.assertEqual(merged[0]['personas'], ['P1'])
        self.assertNotIn('awareness', original[0])
        self.assertEqual(merge_hooks(merged, hooks), (merged, [], 0))
        self.assertEqual(normalized("WHAT’S OUT THERE?"), normalized("what's out there"))

    def test_write_dry_run_and_idempotency(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dossier = root / 'dossier.md'
            dossier.write_text(FIXTURE, encoding='utf-8')
            (root / 'hooks.json').write_text('[]', encoding='utf-8')
            original_guards = {'forbidden_brands': ['Apple'], 'forbidden_claims': ['100%']}
            (root / 'guardrails.json').write_text(json.dumps(original_guards), encoding='utf-8')
            before = {p.name: p.read_bytes() for p in root.iterdir()}
            dry = import_dossier(dossier, root)
            self.assertIn('hooks.json', dry['diff'])
            self.assertEqual(before, {p.name: p.read_bytes() for p in root.iterdir()})
            result = import_dossier(dossier, root, write=True)
            self.assertEqual((result['parsed'], result['added'], result['skipped_locked']), (6, 6, 1))
            guards = json.loads((root / 'guardrails.json').read_text(encoding='utf-8'))
            self.assertEqual(guards['forbidden_brands'], original_guards['forbidden_brands'])
            self.assertEqual(guards['forbidden_claims'], original_guards['forbidden_claims'])
            self.assertEqual(guards['age_callout_patterns'], AGE_PATTERNS)
            saved = {p.name: p.read_bytes() for p in root.iterdir()}
            self.assertEqual(import_dossier(dossier, root, write=True)['diff'], '')
            self.assertEqual(saved, {p.name: p.read_bytes() for p in root.iterdir()})
            for name in ('hooks.json', 'guardrails.json', 'brief.txt', 'style_examples.json', 'CHANGES-dossier.md'):
                self.assertNotIn(b'\r', saved[name])

    def test_numbers_are_checked_individually(self):
        text = FIXTURE.replace('100,000+ people protected.', '4.8 out of 5 from 2,140 reviews.')
        self.assertTrue(parse_dossier(text)['hooks'][4]['use'], "'out of 5' is part of a confirmed rating, not a new number")
        text = FIXTURE.replace('100,000+ people protected.', '$7.7 billion and 9.9 and Two in three.')
        self.assertTrue(parse_dossier(text)['hooks'][4]['use'])
        text = FIXTURE.replace('100,000+ people protected.', '14.8 million.')
        self.assertFalse(parse_dossier(text)['hooks'][4]['use'])

    def test_angle_precedence(self):
        for text, expected in [('password text', 'leaks'), ('text account', 'fake_sites'),
                               ('account fraud', 'identity_theft'), ('fraud address', 'scammers'),
                               ('look up', 'data_brokers'), ('calls', 'spam_calls')]:
            self.assertEqual(angle_for(text), expected)

    def test_missing_section_rejected(self):
        with self.assertRaises(ValueError):
            parse_dossier('No dossier')
