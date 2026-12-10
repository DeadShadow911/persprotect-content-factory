from copy import deepcopy
import unittest
from core import read_json
from lesson_evidence import check
from factory.tests import seed_lessons53 as seed, seed_lessons52


def guard(data):
    expected={r['id']:r for r in seed.rows()}
    rows=[r for r in data['items'] if r['id'].startswith('L10.') and int(r['id'].split('.')[1])>=27]
    if len(rows)!=115 or {r['id'] for r in rows}!=set(expected):
        raise ValueError('part B exact cohort required')
    for row in rows:
        n=int(row['id'].split('.')[1])
        if any(row[k]!=expected[row['id']][k] for k in ('source','title_ru')):
            raise ValueError('part B source/title drift')
        if check(row) or row['status'] not in ('implemented','partial'):
            raise ValueError('behavioral evidence required')
        if n not in seed.IMPLEMENTED and (row['status']!='partial' or not row.get('decision')):
            raise ValueError('unverified/live requirement promoted')
    return True


class Lessons53Guard(unittest.TestCase):
    def test_cohort_sources_executable_evidence_and_both_migrations_idempotent(self):
        data=read_json(seed.REGISTRY)
        self.assertTrue(guard(data))
        self.assertEqual(seed.mark(deepcopy(data)),data)
        self.assertEqual(seed_lessons52.mark(deepcopy(data)),data)
        before=[r for r in data['items'] if r['id'] not in {x['id'] for x in seed.rows()}]
        after=seed.mark(deepcopy(data))
        self.assertEqual([r for r in after['items'] if r['id'] not in {x['id'] for x in seed.rows()}],before)

    def test_no_fake_evidence_source_drift_or_live_promotion(self):
        data=read_json(seed.REGISTRY)
        for target,change in [('L10.33',{'evidence':[]}),('L10.57',{'status':'implemented'}),
                              ('L10.27',{'title_ru':'changed'}),('L10.110',{'decision':''}),('L10.141',{'source':'wrong:1'})]:
            bad=deepcopy(data);next(r for r in bad['items'] if r['id']==target).update(change)
            with self.assertRaises(ValueError):guard(bad)


if __name__=='__main__':unittest.main()
