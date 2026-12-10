"""Wave-scoped coverage: exact source cohort and evidence, no global missing exemption."""
from copy import deepcopy
import unittest
from core import read_json
from factory.tests import seed_lessons51 as seed
from factory.tests import seed_lessons51_l8b as b
from lesson_evidence import check

# Merged wave 51 (27.10.2026): lesson 9 rows carry their own statuses (seed_lessons51_l9.py); no L9 exemption remains.
L9_MISSING=set()
L8_MISSING={}  # No unexplained L8 omissions are allowed in part B.


def guard(data,previous=None):
    rows=[r for r in data['items'] if r['id'].startswith(('L8.','L9.'))]
    expected={iid:f'{source}:{line}' for iid,source,line,_ in seed.ROWS}
    if len(rows)!=61 or {r['id'] for r in rows}!=set(expected):raise ValueError('wave 51 exact ID cohort changed')
    prior={r['id']:r for r in (previous or {}).get('items',[])}
    rank={'missing':0,'partial':1,'implemented':2}
    for r in rows:
        if r['source']!=expected[r['id']]:raise ValueError('seed source changed')
        if r['status']=='missing':
            if r['id'] not in L9_MISSING and (r['id'] not in L8_MISSING or r.get('decision')!=L8_MISSING[r['id']]):
                raise ValueError('unlisted missing requirement')
        elif r['status'] not in ('partial','implemented') or check(r):raise ValueError('missing executable evidence')
        if r['status']=='partial' and not r.get('decision'):raise ValueError('partial without reason')
        old=prior.get(r['id'])
        if old and rank.get(r['status'],-1)<rank.get(old['status'],-1) and not r.get('decision'):
            raise ValueError('status rollback without reason')
    return True


class Lessons51Guard(unittest.TestCase):
    def test_full_cohort_sources_evidence_and_idempotence(self):
        current=read_json(seed.REGISTRY)
        self.assertTrue(guard(current))
        updated=b.mark(current)
        self.assertEqual(b.mark(updated),updated)
        self.assertEqual([r for r in updated['items'] if r['id'].startswith('L9.')],[r for r in current['items'] if r['id'].startswith('L9.')])
        baseline=dict(items=[seed.row(*r) for r in seed.ROWS])
        self.assertTrue(guard(current,baseline))

    def test_no_broad_missing_exemption_or_source_and_evidence_drift(self):
        current=read_json(seed.REGISTRY)
        for mutate in (lambda r:r.update(status='missing'),lambda r:r.update(source='wrong:1'),lambda r:r.update(evidence=[]),lambda r:r.update(id='L8.50')):
            bad=deepcopy(current); row=next(r for r in bad['items'] if r['id']=='L8.24'); mutate(row)
            with self.assertRaises(ValueError):guard(bad)
        rollback=deepcopy(current); row=next(r for r in rollback['items'] if r['id']=='L8.24'); row.update(status='partial'); row.pop('decision',None)
        with self.assertRaises(ValueError):guard(rollback,current)
        row['decision']='Explicit regression reason; waiting for corrected evidence.'
        self.assertTrue(guard(rollback,current))
