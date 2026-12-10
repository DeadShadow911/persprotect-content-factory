"""BRIEF-39 statics: every external call is an injected fake."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from factory import factory as F
from factory.tests.test_brief38 import Base
from factory.tests.test_imagecheck import png
from core import read_json, write_json
from prompt_builder import load_presets, build_concept_prompt
import explore as E
import refs as R


class Statics(Base):
    def approved(self, method=None):
        plan=E.plan(8,no_refs=True,out=self.out,state=self.state,**({'method':method} if method else {}))
        batch=E.save_plan(plan,self.out,self.state)
        bdir=self.out/batch['batch_id'];self.delivered(bdir,batch)
        selected=next(i for i in batch['items'] if i.get('persona'))
        code,_,err=self.cli('verdict','--batch',str(bdir),'--id',selected['id'],'--v','approve')
        self.assertEqual(code,0,err)
        return bdir,batch,selected

    def test_import_examples_dry_idempotent_no_identity(self):
        """L1.4 L1.23 L3.1: lesson images are layout/style sources, never identity."""
        import lessons_static as S
        lessons=self.root/'lessons';p=lessons/'urok-1/images/001.png'
        p.parent.mkdir(parents=True);p.write_bytes(png(3,2))
        q=lessons/'urok-3/files/001.png';q.parent.mkdir(parents=True);q.write_bytes(png(4,2))
        (lessons/'urok-1/lesson.md').write_text('![ad](images/001.png)',encoding='utf-8')
        (lessons/'urok-3/lesson.md').write_text('![grid](files/001.png)',encoding='utf-8')
        before={x.relative_to(lessons):x.read_bytes() for x in lessons.rglob('*') if x.is_file()}
        dry=S.import_lessons(root=self.root,lessons=lessons,dry=True)
        self.assertEqual(len(dry['items']),2);self.assertFalse((self.root/'assets').exists())
        S.import_lessons(root=self.root,lessons=lessons);S.import_lessons(root=self.root,lessons=lessons)
        rows=R.registry(self.root)['items'];self.assertEqual(len(rows),2)
        self.assertTrue(all(r['allowed_roles']==['layout','style'] and r['source'].startswith('lesson:urok-') for r in rows))
        self.assertEqual({r['metadata']['lesson_format'] for r in rows},{'character_text','info_grid'})
        for r in rows:
            with self.assertRaises(ValueError):R.set_roles(r['id'],['identity'],root=self.root)
        self.assertEqual(before,{x.relative_to(lessons):x.read_bytes() for x in lessons.rglob('*') if x.is_file()})

    def test_import_skips_editor_ui_from_lesson_context(self):
        """L1.4 L1.23: editor/generator screenshots are not ad layout references."""
        import lessons_static as S
        lessons=self.root/'lessons';folder=lessons/'urok-1/images';folder.mkdir(parents=True)
        for name in ('ad','canva','hero','ui'):(folder/(name+'.png')).write_bytes(png(4,4))
        (folder.parent/'lesson.md').write_text('**Примеры**\n![ad](images/ad.png)\nЕсли хотим отредактировать текст\n![Canva](images/canva.png)\n**Способ 2**\n![hero](images/hero.png)\n**В чем генерить**\n![UI](images/ui.png)',encoding='utf-8')
        rows=S.import_lessons(root=self.root,lessons=lessons,dry=True)['items']
        self.assertEqual({r['source'].split('/')[-1] for r in rows},{'ad.png','hero.png'})

    def test_profile_controls_and_model_advice_are_free(self):
        'CALL.4 L1.5 L1.8 L1.13 L1.15 L1.16 L1.20 L1.21 L1.24 L1.27'
        p=load_presets()
        self.assertEqual(E.validate_profiles(p),[])
        self.assertIn('natural_daylight',p['styles']);self.assertIn('editorial_magazine',p['styles'])
        plan=E.plan(24,no_refs=True,out=self.out,state=self.state,model_route='auto')
        self.assertEqual(plan['est_credits'],0)
        self.assertGreaterEqual(len({i['wardrobe'] for i in plan['items'] if i.get('wardrobe')}),3)
        self.assertTrue(any(i['effective_snapshot']['text_density']=='explainer' for i in plan['items']))
        for it in plan['items']:
            self.assertEqual(it['model'],'chatgpt_imagegen');self.assertIn('model_advice',it)
            if it.get('wardrobe'):self.assertIn(it['effective_snapshot']['exploration_profile']['wardrobe_prompt'],it['prompt'])
        self.assertTrue(all(i['model_advice']['auto_spend'] is False for i in plan['items']))

    def test_lesson_refs_capped_unique_compatible(self):
        """L1.4 L1.23: lesson references <= half a batch; no identity or duplicates."""
        rows=[]
        for i in range(40):
            rows.append(dict(id=f'R{i+1:03d}',source=f'lesson:urok-1/images/{i}.png',path=f'assets/refs/R{i+1:03d}.png',sha256=str(i),allowed_roles=['layout','style'],metadata=dict(format='Картинка',direction='Урок 1',lesson_format='character_text')))
        with patch.object(R,'checked_path',return_value=self.root/'fake.png'):
            plan=E.plan(24,out=self.out,state=self.state,ref_registry={'items':rows})
        used=[r['id'] for i in plan['items'] for r in i.get('refs',[])]
        self.assertGreater(len(used),0);self.assertLessEqual(len(used),12);self.assertEqual(len(used),len(set(used)))
        self.assertTrue(all('Do not copy its text, logos' in i['prompt'] for i in plan['items'] if i.get('refs')))

    def test_vary_person_hash_bound_only_hero_two_edits(self):
        """L1.19 L1.22 L1.25: only human-approved current PNGs can seed <=2 edits."""
        import lessons_static as S
        bdir,batch,item=self.approved()
        variant=S.vary_person(item['id'],self.out,self.state,root=self.root)
        self.assertEqual(variant['items'][0]['source_sha256'],hashlib.sha256((bdir/'img'/f"{item['id']}.png").read_bytes()).hexdigest())
        self.assertEqual({r['role'] for r in variant['items'][0]['refs']},{'layout','style'})
        self.assertEqual(variant['items'][0]['copy'],item['copy'])
        self.assertEqual(variant['items'][0]['edit_depth'],1)
        self.assertIn('Vary Person',variant['items'][0]['prompt'])
        reg=read_json(self.state/'registry.json');reg['items'][item['id']]['edit_depth']=2;write_json(self.state/'registry.json',reg)
        with self.assertRaises(ValueError):S.vary_person(item['id'],self.out,self.state,root=self.root)
        reg['items'][item['id']]['edit_depth']=0;write_json(self.state/'registry.json',reg)
        (bdir/'img'/f"{item['id']}.png").write_bytes(png(5,5))
        with self.assertRaises(ValueError):S.vary_person(item['id'],self.out,self.state,root=self.root)

    def test_compose_background_is_textless_and_needs_approval(self):
        """L1.9 L1.10: textless hero -> approved SHA -> K hooks x typography, existing anim still."""
        import lessons_static as S
        plan=E.plan(8,no_refs=True,out=self.out,state=self.state,method='compose')
        for it in plan['items']:
            self.assertEqual(it['copy'],{})
            self.assertIn('No text',it['prompt']);self.assertNotIn('headline: "',it['prompt'])
            self.assertEqual(it['compose_roi'],it['effective_snapshot']['exploration_profile']['negative_space_roi'])
        bdir,batch,item=self.approved(method='compose')
        with patch.object(S,'render_composed',return_value={'status':'UNVERIFIED'}) as render:
            result=S.compose(item['id'],2,self.out,self.state)
        self.assertEqual(len(result['items']),4);self.assertEqual(render.call_count,1)
        self.assertTrue(all(x['source_sha256'] and x['visual_review']=='pending' for x in result['items']))

    def test_critic_is_advisory_and_hash_bound(self):
        """CALL.5 CALL.6 L1.6: vision warnings cannot approve or change OCR readiness."""
        import lessons_static as S
        bdir,batch,item=self.approved()
        before=read_json(self.state/'registry.json')
        def fake(prompt,attachments,state,**kw):
            self.assertIn('face',prompt);self.assertIn('profile',prompt)
            return {'warnings':['text over hands','hook too small'],'fix_ru':'Укрупнить хук','lesson_checks':{'L1.6':False},'defects':[dict(criterion='L1.6',defect='text over hands',observation='headline intersects lower right hand')]}
        result=S.critic(bdir,self.state,runner=fake)
        self.assertEqual(len(result),8)
        after=read_json(self.state/'registry.json')
        for iid,rec in before['items'].items():
            self.assertEqual(after['items'][iid].get('verdict'),rec.get('verdict'))
            self.assertEqual(after['items'][iid].get('text_check'),rec.get('text_check'))
            self.assertIn('critic',after['items'][iid]['visual_warnings'])

    def test_old_rev3_prompts_remain_exact(self):
        from core import HERE
        fixture=read_json(HERE/'tests/fixtures/lessons39-prompts.json')
        for row in fixture:
            self.assertEqual(build_concept_prompt(load_presets(),row['snapshot']),row['prompt'])


class Grids(Base):
    def sample(self):
        import lessons_grids as G
        return G.example_set(load_presets(),'spam_calls')

    def test_set_content_not_self_declared_labels(self):
        """L3.2 L3.4 L3.6 L3.9 L3.11 L3.12 L3.13: six diverse frameworks, content-grounded anti-tips."""
        import lessons_grids as G
        rows=self.sample();self.assertEqual(G.check_set(rows,load_presets()),[])
        bad=deepcopy(rows)
        for r in bad:r['segmentation']='persona'
        self.assertTrue(G.check_set(bad,load_presets()))
        bad=deepcopy(rows);bad[0]['tiles'][0]['title']='one two three four'
        self.assertTrue(G.check_set(bad,load_presets()))
        bad=deepcopy(rows)
        for r in bad:
            r['anti_tips']=['fake']
            for t in r['tiles']:t['lines']=['A simple description.']
        self.assertTrue(G.check_set(bad,load_presets()))

    def test_draft_approve_and_explore_quota(self):
        """L3.1 L3.3 L3.4 L3.14 L3.15: read-only draft, explicit human approval and <=20% grids."""
        import lessons_grids as G
        answer={'grids':self.sample()}
        def fake(prompt,attachments,state,**kw):
            self.assertIn('6 distinct',prompt);self.assertIn('DOSSIER',prompt)
            return deepcopy(answer)
        rows=G.draft('spam_calls',6,self.state,runner=fake)
        self.assertTrue(all(r['status']=='draft' and r['use'] is False for r in rows))
        with self.assertRaises(ValueError):G.approve(rows[0]['id'],'',self.state)
        G.approve(rows[0]['id'],'Max: утверждаю',self.state)
        plan=E.plan(10,no_refs=True,out=self.out,state=self.state,with_grids=True)
        grids=[i for i in plan['items'] if i['format']=='info_grid']
        self.assertGreater(len(grids),0);self.assertLessEqual(len(grids),2)
        self.assertTrue(all(i['effective_snapshot']['grid_recipe']['status']=='approved' for i in grids))


if __name__=='__main__':unittest.main()
