"""Страж реестра урока 12: приём не становится готовым без поведенческого теста, причины partial не теряются."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import read_json  # noqa: E402
from lesson_evidence import check  # noqa: E402
from factory.tests import seed_lessons56 as seed  # noqa: E402


def guard(data):
    expected = {r['id']: r for r in seed.rows()}
    rows = [r for r in data['items'] if r['id'].startswith('L12.')]
    if len(rows) != 33 or {r['id'] for r in rows} != set(expected):
        raise ValueError('exact L12 cohort required')
    for row in rows:
        n = int(row['id'].split('.')[1])
        if any(row[k] != expected[row['id']][k] for k in ('title_ru', 'source')):
            raise ValueError('source/title drift')
        if row['status'] not in ('implemented', 'partial'):
            raise ValueError('unknown status')
        if row['status'] == 'implemented' and (check(row) or not row.get('evidence')):
            raise ValueError('behavioral evidence required')
        if n in seed.REASONS and (row['status'] != 'partial' or row.get('decision') != seed.REASONS[n]):
            raise ValueError('unverified requirement promoted or reason missing')
        if row['status'] == 'partial' and not row.get('decision'):
            raise ValueError('reason missing')
    return True


class Lessons56Guard(unittest.TestCase):
    def test_all_atoms_sources_assertions_and_idempotence(self):
        data = read_json(seed.REGISTRY)
        self.assertTrue(guard(data))
        self.assertEqual(seed.mark(deepcopy(data)), data)

    def test_fake_evidence_drift_and_live_promotions_refused(self):
        data = read_json(seed.REGISTRY)
        for target, change in [('L12.1', {'evidence': []}), ('L12.26', {'status': 'implemented'}),
                               ('L12.33', {'decision': ''}), ('L12.14', {'source': 'wrong:1'})]:
            bad = deepcopy(data)
            next(r for r in bad['items'] if r['id'] == target).update(change)
            with self.assertRaises(ValueError):
                guard(bad)

    def test_live_formats_stay_partial_until_a_real_clip_exists(self):
        data = read_json(seed.REGISTRY)
        rows = {r['id']: r for r in data['items']}
        for n in (26, 27, 33):
            self.assertEqual(rows['L12.%d' % n]['status'], 'partial')


if __name__ == '__main__':
    unittest.main()
