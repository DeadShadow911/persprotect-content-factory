"""The guard must reject a title/docstring and assert unrelated to the called code."""
from copy import deepcopy
import unittest
import ast
from unittest.mock import patch
from factory import factory as F
import lessons


class Guard(unittest.TestCase):
    def row(self):
        r=deepcopy(lessons.registry()['items'][0])
        r['implementation'].update(functions=['lesson_research.context'],tests=['factory.tests.test_lessons_research.Research.test_dossier_context_objections_and_journey_are_sourced'])
        r['evidence']=[dict(test=r['implementation']['tests'][0],function='lesson_research.context',
            assertion="self.assertEqual(len(context['angles']),24)",observes="context['angles']",requirement='Dossier angles are available to each generation step')]
        return r

    def test_evidence_call_and_result_are_required(self):
        r=self.row();self.assertEqual(lessons.validate([r]),[])
        bad=deepcopy(r);bad.pop('evidence')
        self.assertTrue(lessons.validate([bad]))
        bad=deepcopy(r);bad['implementation']['functions']=['lesson_models.image_edit']
        self.assertTrue(lessons.validate([bad]))
        bad=deepcopy(r);bad['evidence'][0]['assertion']='self.assertTrue(True)'
        self.assertTrue(lessons.validate([bad]))
        bad=deepcopy(r);bad['evidence'][0]['observes']='unrelated_value'
        self.assertTrue(lessons.validate([bad]))

    def test_existing_unrelated_assert_is_not_accepted(self):
        r=self.row()
        r['evidence'][0].update(assertion="self.assertEqual(list(bet['trigger_to_purchase']),['trigger','first_action','comparison','proof','purchase','friction'])",observes="bet['trigger_to_purchase']")
        self.assertTrue(lessons.validate([r]))

    def test_fake_only_docstring_function_cannot_satisfy_guard(self):
        r=self.row();r['implementation']['functions']=['lesson_research.no_such_function']
        r['evidence'][0]['function']='lesson_research.no_such_function'
        self.assertTrue(lessons.validate([r]))

    def test_overwritten_result_or_mocked_target_is_not_evidence(self):
        import lesson_evidence as G
        row=self.row();name='factory.tests.fixture_guard.Guard.test_result'
        row['implementation']['tests']=[name]
        row['evidence'][0].update(test=name,assertion='self.assertEqual(result, 24)',observes='result')
        original=G.tree_for
        def check(body):
            tree=ast.parse('import lesson_research as R\nfrom unittest.mock import patch\nclass Guard:\n def test_result(self):\n'+body)
            with patch.object(G,'tree_for',side_effect=lambda m:tree if m=='factory.tests.fixture_guard' else original(m)):
                return G.check(row)
        self.assertEqual(check("  result = len(R.context()['angles'])\n  self.assertEqual(result, 24)"),[])
        self.assertTrue(check("  result = len(R.context()['angles'])\n  result = 24\n  self.assertEqual(result, 24)"))
        self.assertTrue(check("  with patch.object(R, 'context', return_value={'angles':list(range(24))}):\n   result = len(R.context()['angles'])\n   self.assertEqual(result, 24)"))


if __name__=='__main__':unittest.main()
