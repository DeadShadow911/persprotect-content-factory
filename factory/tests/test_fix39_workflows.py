"""Second failing-first group: quiz, script, actual assembly and after-generation critique."""
from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from factory import factory as F
from factory.tests.test_brief38 import Base
from factory.tests import test_lessons_statics as fixture
from core import read_json,write_json
from prompt_builder import load_presets


def avatar_answer():
    return dict(lines=['Well, I checked my phone.','I mean, I checked the number.','Then I took a look.'],
        ctas=['Take the free check','See how it works','Check your phone now'],captions=['I checked my phone'],
        room_acoustics='quiet kitchen, close mic',self_correction=1,
        sections=[dict(role=r,text=t) for r,t in zip(['HOOK','PAIN','SOLUTION','PROOF','CTA'],
            ['Well, I checked my phone.','I mean, I checked the number.','We send removal requests for you.',
             'Re-checked every 30 days','See how it works'])])


class Workflows(Base):
    approved=fixture.Statics.approved

    def test_studio_eight_questions_end_in_real_prompt(self):
        import lesson_quiz as Q
        answers=dict(layout='no',product='identity_theft',persona='woman_55',promise='H005',
                     style='home_ugc',format='9:16',disclaimer='no',language='English')
        file=self.root/'quiz.json';seen=[]
        result=Q.static_step(file)
        for key,value in answers.items():
            self.assertEqual(result['questions'][0]['key'],key);seen.append(key)
            self.assertEqual(len(result['questions']),1)
            result=Q.static_step(file,key,value)
        self.assertEqual(len(seen),8)
        self.assertTrue(result['done'])
        for section in ('HERO','ENVIRONMENT','LIGHTING','COMPOSITION','TEXT OVERLAY','TYPOGRAPHY','NEGATIVES'):
            self.assertIn(section,result['item']['prompt'])
        self.assertIn('Was this you?',result['item']['prompt'])
        self.assertEqual(read_json(file)['answers'],answers)

    def test_avatar_nine_question_brief_and_script_structure(self):
        import lesson_avatar as A
        result=A.quiz({})
        self.assertEqual(len(result['questions']),9)
        answers={q['key']:'fixture answer' for q in result['questions']};answers['speaker']='not sure'
        seen=[]
        def fake(prompt,*args,**kw):seen.append(prompt);return avatar_answer()
        options=A.draft('spam_calls','not sure',self.state,runner=fake,brief=answers)
        self.assertEqual(seen,[])
        draft=A.select_speaker(options,0,self.state,runner=fake)
        self.assertEqual([s['role'] for s in draft['sections']],['HOOK','PAIN','SOLUTION','PROOF','CTA'])
        self.assertIn('fixture answer',seen[0]);self.assertIn('neighbor',draft['brief']['speaker'])
        broken=deepcopy(draft);broken['sections'][1]['role']='CTA'
        with self.assertRaises(ValueError):A.validate(broken)
        self.assertEqual(draft['lines'],[s['text'] for s in draft['sections'][:-1]])

    def test_pip_calls_actual_assembly_with_approved_captions(self):
        import lesson_avatar as A
        import lesson_local as Z
        draft=A.draft('spam_calls','neighbor',self.state,runner=lambda *a,**kw:avatar_answer())
        approved=A.approve(draft,'Max fixture approval')
        avatar=self.root/'avatar.mp4';avatar.write_bytes(b'fake video');broll=self.root/'broll.mp4';broll.write_bytes(b'fake broll')
        seen=[]
        def render(it,dest):seen.append(it);dest.write_bytes(b'fake rendered pip');return dict(technical='PASS')
        batch=Z.pip(approved,avatar,broll,self.out,self.state,renderer=render)
        self.assertEqual(batch['items'][0]['operation'],'pip')
        self.assertEqual(seen[0]['captions'],approved['captions'])
        self.assertEqual(batch['items'][0]['captions'],['I checked my phone'])
        self.assertEqual(len(batch['items'][0]['inputs']),2)

    def test_revision_set_contains_image_video_voice_and_same_source_hashes(self):
        import lesson_models as M
        _,_,item=self.approved();video=self.root/'video.mp4';video.write_bytes(b'fake video');voice=self.root/'voice.wav';voice.write_bytes(b'fake wave')
        result=M.revision_set(item['id'],video,voice,'Fix lighting','Reduce camera motion','Quieter room',self.out,self.state,self.out,self.state)
        self.assertEqual([p['items'][0]['model'] for p in result['plans']],['nano_banana_2','kling_video_edit','voice_change'])
        self.assertTrue(all(p['requires_amount_consent'] and p['planning_status']=='quote_required' for p in result['plans']))
        self.assertEqual(result['plans'][1]['items'][0]['bound_media'][0]['sha256'],M.sha(video))
        self.assertEqual(result['plans'][2]['items'][0]['bound_media'][0]['sha256'],M.sha(voice))

    def test_explore_gen_automatically_critiques_completed_images(self):
        import explore as E
        import static_exec as X
        import lessons_static as S
        from argparse import Namespace
        plan=E.save_plan(E.plan(4,no_refs=True,out=self.out,state=self.state),self.out,self.state)
        self.assertEqual(plan['critic'],'on');bdir=self.out/plan['batch_id'];self.delivered(bdir,plan)
        calls=[]
        def fake(prompt,attachments,*args,**kw):calls.append(attachments);return dict(warnings=['small hook'],fix_ru='Укрупнить хук',lesson_checks={'L1.6':False},defects=[dict(criterion='L1.6',defect='small hook',observation='headline occupies only the tiny upper corner')])
        args=Namespace(batch=str(bdir),state=str(self.state),timeout=0,interval=0,confirm_images=4,confirm_credits=None)
        with patch('executors.chatgpt_codex.submit_batch',return_value=dict(submitted=[])),patch('jobs.cmd_results',return_value=0),patch('outputs.cmd_ingest',return_value=0),patch('pack.album',return_value=dict(items=[],blocked=[])),patch('cp_runtime.codex_json',side_effect=fake):
            self.assertEqual(X.cmd_gen(args),0)
        records=read_json(self.state/'registry.json')['items']
        self.assertEqual(len(calls),4)
        self.assertTrue(all(r['visual_warnings']['critic']['warnings']==['small hook'] for r in records.values()))
        self.assertTrue(all(r.get('verdict')!='approve' for r in records.values()))


if __name__=='__main__':unittest.main()
