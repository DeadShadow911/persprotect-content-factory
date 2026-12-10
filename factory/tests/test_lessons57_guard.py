"""Страж реестра волны 57 (уроки 13–17): приём не становится готовым без поведенческого теста, причины partial не теряются."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import read_json  # noqa: E402
from lesson_evidence import check  # noqa: E402
from factory.tests import seed_lessons57 as seed  # noqa: E402


def guard(data):
    for n, cfg in seed.LESSONS.items():
        expected = {r['id']: r for r in seed.rows(n)}
        rows = [r for r in data['items'] if r['id'].startswith('L%d.' % n)]
        if len(rows) != cfg['count'] or {r['id'] for r in rows} != set(expected):
            raise ValueError('exact L%d cohort required' % n)
        for row in rows:
            k = int(row['id'].split('.')[1])
            if any(row[key] != expected[row['id']][key] for key in ('title_ru', 'source')):
                raise ValueError('source/title drift')
            if row['status'] not in ('implemented', 'partial'):
                raise ValueError('unknown status')
            if row['status'] == 'implemented' and (check(row) or not row.get('evidence')):
                raise ValueError('behavioral evidence required')
            if k in cfg['reasons'] and (row['status'] != 'partial' or row.get('decision') != cfg['reasons'][k]):
                raise ValueError('unverified requirement promoted or reason missing')
            if row['status'] == 'partial' and not row.get('decision'):
                raise ValueError('reason missing')
    return True


class Lessons57Guard(unittest.TestCase):
    def test_all_atoms_sources_assertions_and_idempotence(self):
        data = read_json(seed.REGISTRY)
        self.assertTrue(guard(data))
        self.assertEqual(seed.mark(deepcopy(data)), data)

    def test_fake_evidence_drift_and_promotions_refused(self):
        data = read_json(seed.REGISTRY)
        for target, change in [('L13.1', {'evidence': []}), ('L13.3', {'status': 'implemented'}),
                               ('L13.12', {'decision': ''}), ('L13.14', {'source': 'wrong:1'})]:
            bad = deepcopy(data)
            next(r for r in bad['items'] if r['id'] == target).update(change)
            with self.assertRaises(ValueError):
                guard(bad)

    def test_reference_generation_stays_partial_until_wired(self):
        rows = {r['id']: r for r in read_json(seed.REGISTRY)['items']}
        for rid in ('L13.3', 'L13.4', 'L13.9', 'L13.12', 'L14.2', 'L14.3', 'L14.4', 'L14.9', 'L14.10', 'L15.4', 'L15.5', 'L15.11', 'L16.10', 'L16.11', 'L17.8', 'L17.10', 'L17.12'):
            self.assertEqual(rows[rid]['status'], 'partial')


if __name__ == '__main__':
    unittest.main()
