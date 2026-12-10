"""The coverage report must reject stale/partial/skipped runtime evidence."""
import unittest
from copy import deepcopy


class Verification(unittest.TestCase):
    def test_both_runs_need_current_successful_evidence(self):
        from factory.tests.verify39_fix2 import verify_runs
        name='factory.tests.fixture.C.test_observation'
        rows=[dict(id='L1.19',status='implemented',evidence=[{'test':name}])]
        data=dict(tests=1,failures=[],errors=[],unexpected_denied=[],skipped=[])
        log='test_observation (factory.tests.fixture.C.test_observation) ... ok\n'
        sources={'code.py':'current'}
        result=verify_runs(rows,data,data,log,log,sources,sources)
        self.assertEqual(result['executed_evidence_tests'],1)
        with self.assertRaises(ValueError):verify_runs(rows,data,data,log,log,sources,{'code.py':'changed'})
        for key in ('failures','errors','unexpected_denied','skipped'):
            bad=deepcopy(data);bad[key]=[{'test':name}] if key=='skipped' else [name]
            with self.assertRaises(ValueError):verify_runs(rows,bad,data,log,log,sources,sources)
        with self.assertRaises(ValueError):verify_runs(rows,data,data,log,'',sources,sources)
        with self.assertRaises(ValueError):verify_runs(rows,data,data,log.replace('ok','FAIL'),log,sources,sources)
