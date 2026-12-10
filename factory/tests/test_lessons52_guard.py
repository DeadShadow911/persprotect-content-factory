from copy import deepcopy
import unittest
from core import read_json
import lessons
from lesson_evidence import check
from factory.tests import seed_lessons52 as seed


def guard(data):
    expected={r['id']:r for r in seed.rows()}
    rows=[r for r in data['items'] if r['id'] in expected]
    if {r['id'] for r in rows}!=set(expected) or len(rows)!=32:
        raise ValueError('L10 exact cohort required')
    for r in rows:
        n=int(r['id'].split('.')[1]);base=expected[r['id']]
        if r['source']!=base['source'] or r['title_ru']!=base['title_ru']:
            raise ValueError('review source/title drift')
        if n>26:
            continue  # metadata stays frozen; status/evidence are guarded by part B
        if r['status'] not in ('implemented','partial') or check(r):
            raise ValueError('behavioral evidence missing')
        elif n not in seed.IMPLEMENTED and (r['status']!='partial' or not r.get('decision')):
            raise ValueError('unverified requirement promoted')
    return True


class Lessons52Guard(unittest.TestCase):
    def test_exact_cohort_behavior_evidence_sources_and_idempotence(self):
        data=read_json(seed.REGISTRY)
        self.assertTrue(guard(data))
        self.assertEqual(seed.mark(deepcopy(data)),data)
        self.assertEqual(lessons.validate(data['items']),[])
        self.assertGreaterEqual(lessons.coverage(data['items'],10)['total'],32)

    def test_no_missing_exemption_or_live_promotion(self):
        data=read_json(seed.REGISTRY)
        for target,change in [('L10.9',dict(evidence=[])),('L10.4',dict(status='implemented')),
                              ('L10.27',dict(source='wrong:2')),('L10.9',dict(source='wrong:2'))]:
            bad=deepcopy(data);next(r for r in bad['items'] if r['id']==target).update(change)
            with self.assertRaises(ValueError):guard(bad)


if __name__=='__main__':unittest.main()
