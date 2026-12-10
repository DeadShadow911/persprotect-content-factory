"""Existing dossier only: research enters new plans without rewriting old prompt revisions."""
from copy import deepcopy
import unittest
from factory.tests.test_brief38 import Base
from prompt_builder import load_presets,make_copy,build_concept_prompt
import dossier
import explore


class Research(Base):
    def test_dossier_context_objections_and_journey_are_sourced(self):
        'CALL.11 L0.1 L0.2 L0.3 L0.6 L0.9 L0.12 L0.13 L0.17 CALL.1 CALL.2 CALL.3'
        import lesson_research as R
        context=R.context();self.assertEqual(len(context['angles']),24)
        self.assertTrue(context['source_sha256']);self.assertTrue(context['voc']);self.assertTrue(context['triggers'])
        self.assertGreaterEqual(len(context['objections']),15)
        for obj in context['objections']:
            self.assertIn(obj['acknowledge'],dossier.text());self.assertIn(obj['reframe'],dossier.text())
        bet=R.journey({'id':'fixture','values':[{'angle':'spam_calls','persona':'woman_55'}]})
        self.assertEqual(list(bet['trigger_to_purchase']),['trigger','first_action','comparison','proof','purchase','friction'])
        self.assertTrue(all(v in dossier.text() for v in bet['trigger_to_purchase'].values()))
        p=load_presets();pairs=R.bank_objections(p)
        self.assertTrue(pairs)
        for pair in pairs:
            self.assertIn(pair['acknowledge'],[h['text'] for h in p['hooks']]);self.assertIn(pair['reframe'],p['angles'][pair['angle']].values())

    def test_most_aware_and_research_applied_to_new_explore(self):
        """L0.8 L0.15 L0.19: Most Aware, emotional arcs and visual metaphors reach generation."""
        import lesson_research as R
        p=load_presets();copy=make_copy(p['angles']['spam_calls'],'A bank hook',None,['hook','sub','cta'],awareness='MA')
        self.assertEqual(copy['awareness'],'MA');self.assertEqual(copy['cta'],p['angles']['spam_calls']['ma_cta'])
        plan=explore.plan(24,no_refs=True,out=self.out,state=self.state)
        self.assertEqual(plan['research_context']['source_sha256'],R.context()['source_sha256'])
        self.assertTrue(all(i.get('research') for i in plan['items']))
        stories=[i for i in plan['items'] if i['format']=='story_note' or i.get('text_density')=='story']
        for i in stories:
            self.assertTrue(i['effective_snapshot']['research_direction'].get('emotional_arc'))
            self.assertIn('emotional arc',i['prompt'])
        self.assertTrue(any(i['effective_snapshot'].get('research_direction',{}).get('metaphor') for i in plan['items']))
        for i in plan['items']:self.assertEqual(build_concept_prompt(p,i['effective_snapshot']),i['prompt'])

    def test_4c_so_what_advisory_no_ad_copy_creation(self):
        """L0.3 L0.21: quality bar warns, never turns stylistic opinion into a block."""
        import lesson_research as R
        from lint import lint_item
        copy=dict(hook='Amazing things for everyone',sub='Powerful technology',cta='')
        before=deepcopy(copy);issues=lint_item(copy,{'quality_bar':True},load_presets()['guardrails'])
        quality=[r for r in issues if r['rule'].startswith('quality_')]
        self.assertTrue(quality);self.assertTrue(all(i['level']=='warn' for i in quality));self.assertEqual(copy,before)
        self.assertEqual(set(R.quality(copy)),{'clear','concise','compelling','credible','so_what'})
