# -*- coding: utf-8 -*-
"""Образцы от формата: метки из принятых списков, тексты проходят линтер, путей машины нет. Без браузера и картинок."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'format_samples'))
import pain_matrix as M  # noqa: E402
import copy_20  # noqa: E402
import copy_25b  # noqa: E402
import bridges  # noqa: E402

LABELS = json.loads((ROOT / 'presets/labels_standard.json').read_text(encoding='utf-8'))
DIRS = ['SP', 'SC', 'LK', 'DB', 'FS', 'ID']


class Samples(unittest.TestCase):
    def test_fifty_samples_all_have_a_command(self):
        keys = M.GROUP_A + M.GROUP_B + M.GROUP_C
        self.assertEqual(len(set(keys)), 50)
        self.assertTrue(all(M.sample_command(k) for k in keys))
        self.assertIsNone(M.sample_command('nope'))

    def test_every_angle_belongs_to_its_direction(self):
        for k, v in copy_20.C.items():
            for a, d in zip(v['angles'], DIRS):
                self.assertEqual(LABELS['angles'][a]['direction'], d, k)
        for k, angles in copy_25b.ANG.items():
            for a, d in zip(angles, DIRS):
                self.assertEqual(LABELS['angles'][a]['direction'], d, k)

    def test_each_sample_has_six_rows(self):
        for v in copy_20.C.values():
            self.assertEqual(len(v['rows']), 6)
        for v in copy_25b.C.values():
            self.assertEqual(len(v), 6)

    def test_every_cta_passes_the_copy_linter_and_names_the_free_check(self):
        from outputs import copy_policy
        for table in (bridges.LONG, bridges.SHORT):
            for rows in table.values():
                for cta in rows:
                    self.assertEqual(copy_policy(dict(copy=dict(hook='', sub='', cta=cta, labels=[]), hook='', angle='leaks', persona=None)), [], cta)
                    self.assertIn('free', cta.lower())
                    self.assertIn('email', cta.lower())

    def test_code_has_no_machine_paths(self):
        for f in (ROOT / 'format_samples').glob('*.py'):
            self.assertNotIn('C:/Users', f.read_text(encoding='utf-8'), f.name)

    def test_product_truth_has_every_direction_bridge(self):
        t = json.loads((ROOT / 'presets/product_truth.json').read_text(encoding='utf-8'))
        self.assertEqual(set(t['bridges']), set(DIRS))


if __name__ == '__main__':
    unittest.main()
