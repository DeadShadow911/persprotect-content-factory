"""Downgraded evidence from REVIEW-39-r2 must not pass merely by naming a real test."""
from copy import deepcopy
import unittest
import lessons


class Guard(unittest.TestCase):
    def test_persona_name_alone_is_no_longer_identity_evidence(self):
        row = deepcopy(next(r for r in lessons.registry()['items'] if r['id']=='L1.19'))
        test = 'factory.tests.test_brief37.CPTests.test_persona_new_pack_and_identity_gate'
        row['implementation'].update(functions=['pack.plan_pack'], tests=[test])
        row['evidence'] = [dict(test=test,function='pack.plan_pack',assertion="self.assertEqual(result['batch']['items'][-1]['persona'], 'new')",observes="result['batch']['items']",requirement='Identity reaches generation')]
        self.assertTrue(lessons.validate([row]))
