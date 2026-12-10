from copy import deepcopy
import unittest
from core import read_json
from lesson_evidence import check
from factory.tests import seed_lessons54 as seed


def guard(data):
    expected={r['id']:r for r in seed.rows()}
    rows=[r for r in data['items'] if r['id'].startswith('L11.')]
    if len(rows)!=45 or {r['id'] for r in rows}!=set(expected):raise ValueError('exact L11 cohort required')
    for row in rows:
        n=int(row['id'].split('.')[1])
        if any(row[k]!=expected[row['id']][k] for k in ('title_ru','source')):raise ValueError('source/title drift')
        if check(row) or row['status'] not in ('implemented','partial'):raise ValueError('behavioral evidence required')
        if n in seed.FIX1_TESTS and row['status']=='implemented':
            expected_test='factory.tests.test_comparison_fix1.Fix1.'+seed.FIX1_TESTS[n]
            if expected_test not in row['implementation']['tests'] or not any(p['test']==expected_test for p in row['evidence']):
                raise ValueError('fix1 review counterexample evidence required')
        if n not in seed.IMPLEMENTED and (row['status']!='partial' or row.get('decision')!=seed.REASONS[n]):
            raise ValueError('unverified requirement promoted or reason missing')
    return True


class Lessons54Guard(unittest.TestCase):
    def test_all_atoms_sources_assertions_and_idempotence(self):
        data=read_json(seed.REGISTRY)
        self.assertTrue(guard(data));self.assertEqual(seed.mark(deepcopy(data)),data)
        # Older lessons keep their own guards; their statuses legitimately change after live runs.
        old=[r for r in data['items'] if not r['id'].startswith('L11.')]
        self.assertGreaterEqual(len(old),403)

    def test_fake_evidence_drift_and_live_promotions_refused(self):
        data=read_json(seed.REGISTRY)
        for target,change in [('L11.1',{'evidence':[]}),('L11.37',{'status':'implemented'}),
                              ('L11.21',{'decision':''}),('L11.44',{'source':'wrong:1'})]:
            bad=deepcopy(data);next(r for r in bad['items'] if r['id']==target).update(change)
            with self.assertRaises(ValueError):guard(bad)

    def test_fix1_statuses_cannot_use_old_shallow_proofs(self):
        data=read_json(seed.REGISTRY)
        for n in seed.FIX1_TESTS:
            bad=deepcopy(data);row=next(r for r in bad['items'] if r['id']==f'L11.{n}')
            row['implementation']['tests']=['factory.tests.test_comparison.Comparison.test_l11_23_headline_none_is_final']
            with self.assertRaises(ValueError):guard(bad)


if __name__=='__main__':unittest.main()
