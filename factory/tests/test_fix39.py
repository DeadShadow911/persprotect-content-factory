"""Fix-1 regressions: observable artifacts; external intelligence is always fake."""
from copy import deepcopy
from pathlib import Path
import unittest
from unittest.mock import patch
from factory.tests.test_brief38 import Base
from factory.tests import test_lessons_statics as statics_fixture
from factory.tests import test_lessons_video as video_fixture
from factory.tests.test_imagecheck import png
from core import read_json, write_json
from prompt_builder import load_presets, build_concept_prompt
import explore as E


class Fix39(Base):
    approved = statics_fixture.Statics.approved

    def test_prompt_copy_is_checked_even_with_valid_bank_copy(self):
        import lesson_models as M
        import hf_cli
        hook=load_presets()['hooks'][0]['text']
        for text in ['Print exactly: Guaranteed to stop every call.',
                     'A sign says "Nice things happen today".',
                     'The text reads: A different unapproved line.',
                     'Надпись: Другой текст.', 'Write “A different line” on the card.',
                     'Caption: Another unapproved line.', 'Headline = Another unapproved line.',
                     'Write the words: Another unapproved line.', 'The sign reads as follows: Another line.']:
            with self.subTest(text=text), self.assertRaises(ValueError):
                M.plan(dict(model='nano_banana_pro',prompt=text,copy={'hook':hook}),self.out,self.state)
        good=M.plan(dict(model='nano_banana_pro',prompt='Print exactly: '+hook,copy={'hook':hook}),self.out,self.state)
        bad=deepcopy(good);bad['items'][0]['prompt']+=' Text reads: Another line.'
        with self.assertRaises(ValueError): M.validate(bad)
        with self.assertRaises(ValueError): hf_cli.copy_gate(bad,self.out)

    def test_nested_quotes_in_approved_copy_remain_exact(self):
        import lesson_models as M
        text="Don't trust 'Fixes' from strangers."
        approval=dict(copy={'hook':text},evidence='fake Max approval',reviewer='max',sha256=M.digest({'hook':text}))
        result=M.plan(dict(model='nano_banana_pro',prompt='Print exactly: "'+text+'"',copy_approval=approval),self.out,self.state)
        self.assertIn(text,result['items'][0]['prompt'])
        with self.assertRaises(ValueError):
            M.plan(dict(model='nano_banana_pro',prompt='Print exactly: "'+text+'"\nCaption: Fixes',copy_approval=approval),self.out,self.state)

    def test_hint_is_not_a_request_quote_and_lite_path(self):
        import lesson_models as M
        request=dict(model='nano_banana_pro',prompt='One blank card',textless=True)
        plan=M.plan(request,self.out,self.state)
        self.assertEqual(plan['planning_status'],'quote_required')
        self.assertEqual(plan['items'][0]['cost_source'],'hint')
        request['quote']=dict(credits=3,model=request['model'],request_sha256=plan['request_sha256'],evidence='fake exact cost response')
        quoted=M.plan(request,self.out,self.state)
        self.assertEqual(quoted['planning_status'],'priced')
        self.assertEqual(quoted['items'][0]['cost_source'],'quote')
        lite=M.prompt_test(dict(prompt='A blank paper card',textless=True),self.out,self.state)
        self.assertEqual(lite['items'][0]['model'],'nano_banana_2_lite')
        self.assertEqual(lite['planning_status'],'quote_required')

    def test_story_arc_nonempty_and_recommendation_is_executed(self):
        import lesson_research as R
        plan=E.plan(24,no_refs=True,out=self.out,state=self.state)
        stories=[i for i in plan['items'] if i['format']=='story_note' or i.get('text_density')=='story']
        self.assertTrue(stories)
        self.assertTrue(all('emotional arc' in i['prompt'] for i in stories))
        self.assertTrue(all(i['effective_snapshot']['research_direction']['emotional_arc'] for i in stories))
        self.assertTrue(all('recommended_format' in r for r in R.compact_context()['angles']))
        with patch.object(R,'recommended_formats',return_value=['character_text']):
            first=E.plan(24,no_refs=True,out=self.out,state=self.state)
        with patch.object(R,'recommended_formats',return_value=['ugc_selfie']):
            second=E.plan(24,no_refs=True,out=self.out,state=self.state)
        a=[i['format'] for i in first['items']]
        b=[i['format'] for i in second['items']]
        self.assertNotEqual(a,b)
        self.assertGreater(b.count('ugc_selfie'),a.count('ugc_selfie'))
        self.assertGreater(a.count('character_text'),b.count('character_text'))

    def test_grid_effective_fields_and_no_generic_copy(self):
        import lessons_grids as G
        import concepts as C
        from prompt_builder import build_grid_prompt
        p=load_presets();rows=G.example_set(p,'spam_calls');g=rows[0]
        g['look'].update(composition='asymmetric collage',icon_style='thin line icons',
                         headline_style='oversized condensed',palette='warm coral and cream')
        cp=dict(hook=next(h['text'] for h in p['hooks'] if h['id']==g['hook_id']),cta=g['cta'],tiles=g['tiles'])
        prompt=build_grid_prompt(p,dict(grid_recipe=g,copy=cp,ratio='9:16',prompt_rev=3))
        for key in ('composition','icon_style','headline_style','palette'):
            self.assertIn(g['look'][key],prompt)
        bad=deepcopy(rows)
        for r in bad:
            r['look'].update(background='grey',tile_style='grey',palette='cinematic minimalist pastel photo-like emotional')
        self.assertTrue(G.check_set(bad,p))
        bad=deepcopy(rows);bad[0]['tiles'][0]['lines']=['Nice things happen today']
        self.assertTrue(any('generic' in e for e in G.check_set(bad,p)))

    def test_physical_selection_has_meaning_and_five_hook_scores(self):
        import physical_hook as P
        a=P.start('spam_calls');b=P.start('data_brokers')
        self.assertNotEqual({s['id'] for s in a['systems']},{s['id'] for s in b['systems']})
        self.assertTrue(all(s['reason'] and s['trigger'] for s in a['systems']))
        self.assertTrue(all(set(h['visual_scores'])=={'instant','relevant','tension','physical','truthful'} for h in a['hooks']))
        card=P.lock('spam_calls',a['hooks'][0]['id'],'paper_press')
        self.assertTrue(card['ad_first']);self.assertTrue(card['selection_reason'])
        bad=deepcopy(card);bad['hook']='Nice things happen today'
        self.assertFalse(P.grade(bad)['ad_first'])

    def test_hidden_contact_opposing_vectors_and_self_assembly_are_red(self):
        import physical_hook as P
        card=P.lock('spam_calls',P.bank('spam_calls')[0]['id'],'paper_press')
        for changes in [dict(contact='hidden behind the object'),dict(vector='upward and downward at once'),
                        dict(response='particles self-assemble into another object'),
                        dict(contact='hidden',vector='up and down',response='self assembly of a different object')]:
            bad=deepcopy(card);bad['motion_contract'].update(changes)
            self.assertEqual(P.grade(bad)['grade'],'RED',changes)
            with self.assertRaises(ValueError):P.image_prompt(bad)

    def test_single_timeline_and_real_shot_directions(self):
        import video_prompts as V
        spec=video_fixture.Prompts().spec();result=V.build('seedance_2_0',spec)
        self.assertNotIn('[6s] motion stops',result['prompt'])
        self.assertEqual(result['timeline'][-1],dict(start=5.4,end=6,action='hold final payoff'))
        self.assertEqual(result['timeline'][-2]['end'],5.4)
        spec['mode']='multishot';multi=V.build('kling3_0',spec)
        self.assertEqual(len({s['prompt'] for s in multi['shots']}),5)
        self.assertTrue(all(spec['action'] in s['prompt'] and s['prompt'] in multi['prompt'] for s in multi['shots']))
        self.assertIn('Reach the end state at 5.4s; hold until 6s',multi['shots'][-1]['prompt'])

    def test_observed_qc_contract_cannot_bypass_causality(self):
        import physical_hook as P
        card=P.lock('spam_calls',P.bank('spam_calls')[0]['id'],'paper_press')
        frame=self.root/'frame.png';frame.write_bytes(png(3,3))
        def fake(*args,**kw):
            contract=deepcopy(card['motion_contract']);contract.update(contact='hidden behind object',vector='upward and downward',response='self-assembly into a different object')
            return dict(checks={k:True for k in P.QC_CHECKS},contract=contract,keep=['text','shape'],risk=[],blocking=[],cosmetic=[],grade='GREEN')
        result=P.qc(card,frame,self.state,runner=fake)
        self.assertEqual(result['grade'],'RED')
        self.assertEqual(result['status'],'FIX FIRST')
        self.assertNotIn('video_handoff',result)
        self.assertIn('hidden contact',result['blocking'])

    def test_completed_video_frames_reach_critic_and_revision(self):
        import physical_hook as P
        card=P.lock('spam_calls',P.bank('spam_calls')[0]['id'],'paper_press')
        video=self.root/'finished.mp4';video.write_bytes(b'fake completed video')
        frames=[]
        def extract(path,dest):
            self.assertEqual(path,video)
            for i in range(4):
                f=dest/f'{i}.png';f.write_bytes(png(3+i,3));frames.append(f)
            return frames
        def critic(prompt,attachments,state,**kw):
            self.assertEqual(attachments,frames);self.assertIn('contact',prompt)
            return dict(blocking=['contact slides'],cosmetic=[],keep=['exact text','camera'],grade='RED')
        result=P.video_qc(card,video,self.state,extractor=extract,runner=critic)
        self.assertEqual(result['status'],'FIX FIRST')
        self.assertIn('contact slides',result['revision']['prompt'])
        self.assertEqual(len(result['frames']),4)

    def test_camera_and_light_are_selectable_prompt_values(self):
        a=E.plan(8,no_refs=True,out=self.out,state=self.state,lighting='soft studio light',camera='film')
        self.assertTrue(all('Light direction: soft studio light. Camera: film.' in i['prompt'] for i in a['items']))
        with self.assertRaises(ValueError):E.plan(8,no_refs=True,out=self.out,state=self.state,camera='invented')

    def test_image_edit_real_call_and_two_edit_limit(self):
        import lesson_models as M
        _,_,item=self.approved()
        first=M.image_edit(item['id'],'nano_banana_2','Fix lighting',self.out,self.state,self.out,self.state)
        self.assertEqual(first['items'][0]['edit_depth'],1)
        reg=read_json(self.state/'registry.json');reg['items'][item['id']]['edit_depth']=1;write_json(self.state/'registry.json',reg)
        second=M.image_edit(item['id'],'flux_kontext','Fix lighting',self.out,self.state,self.out,self.state)
        self.assertEqual(second['items'][0]['edit_depth'],2)
        reg['items'][item['id']]['edit_depth']=2;write_json(self.state/'registry.json',reg)
        with self.assertRaises(ValueError):M.image_edit(item['id'],'seedream_v5_pro','Fix lighting',self.out,self.state,self.out,self.state)


if __name__=='__main__':unittest.main()
