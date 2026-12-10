"""Specific legacy acceptance assertions used by the stricter evidence registry."""
from copy import deepcopy
import unittest
from factory.tests.test_brief38 import Base
from factory.tests import test_lessons_video as video_fixture
from prompt_builder import load_presets,build_concept_prompt
import explore as E


class Acceptance(Base):
    def test_static_profile_axes_are_in_generated_prompts(self):
        p=load_presets();plan=E.plan(24,no_refs=True,out=self.out,state=self.state,model_route='auto')
        items=plan['items']
        self.assertTrue(any(i['format']=='character_text' and 'HERO:' in i['prompt'] and 'TEXT OVERLAY:' in i['prompt'] for i in items))
        self.assertTrue({'peer','expert','striking','object','stylized','aspirational'} <= {i['archetype'] for i in items})
        self.assertTrue(any(i['archetype']=='object' and 'HERO:' in i['prompt'] for i in items))
        self.assertTrue(any('benefit bullets' in i['prompt'] and len(i['copy'].get('bullets',[]))>=2 for i in items))
        self.assertTrue(all('never on faces, hands' in i['prompt'] for i in items))
        self.assertTrue(all(i['effective_snapshot']['exploration_profile']['typography'].rstrip('.') in i['prompt'] for i in items))
        people=[i for i in items if i['persona']];self.assertTrue(people)
        self.assertTrue(all(i['effective_snapshot']['exploration_profile']['wardrobe_prompt'] in i['prompt'] for i in people))
        self.assertGreaterEqual(len({i['style'] for i in items}),8)
        self.assertTrue(all('LIGHTING' in i['prompt'] for i in items))
        self.assertTrue(all('model_advice' in i and i['model_advice']['auto_spend'] is False for i in items))
        self.assertTrue(plan['research_context']['voc'])
        self.assertTrue(plan['research_context']['triggers'])
        self.assertEqual(len(plan['research_context']['angles']),24)
        self.assertTrue(all(i['research']['source_sha256']==plan['research_context']['source_sha256'] for i in items))

    def test_persona_cast_and_bank_metadata_reach_planning(self):
        import factory as F
        if not hasattr(F,'plan_items'):from factory import factory as F
        import concepts as C
        p=load_presets()
        concept=next(c for c in p['concepts'] if c['id']=='C01')
        slots=C.concept_slots(p,concept,1,None,['9:16'],{})
        item=F.plan_items(p,slots,1,'AIF',False,'chatgpt')[0]
        self.assertIn(item['hook'],item['prompt'])
        self.assertEqual(item['hook_id'],next(h['id'] for h in p['hooks'] if h['text']==item['hook']))
        self.assertTrue(item['persona'])
        self.assertIn('during a morning of repeated unwanted calls',item['prompt'])
        self.assertIn('HERO:',item['prompt'])
        self.assertIn('ENVIRONMENT:',item['prompt'])
        self.assertTrue(item['copy']['sub'])
        self.assertIn('mid-60s',item['prompt'])

    def test_persona_situation_is_used_without_a_scene_override(self):
        from prompt_builder import build_prompt
        p=load_presets();person=p['personas']['woman_55'];angle=p['angles']['spam_calls']
        hook=next(h['text'] for h in p['hooks'] if h['angle']=='spam_calls')
        copy=dict(hook=hook,cta='Take the free check')
        prompt=build_prompt(angle,p['formats']['character_text'],person,next(iter(p['styles'].values())),hook,'9:16',copy,p['guardrails'])
        self.assertIn(person['situations'][sum(map(ord,hook))%len(person['situations'])],prompt)
        self.assertIn(angle['pains'][0].rstrip('.'),prompt)

    def test_legacy_video_stages_and_three_alternative_hooks(self):
        import vif_plan as V
        import vif_recipes as R
        p=load_presets();lib=R.load_recipes(research_file=None)
        req=V.normalize_request({'outputs':[dict(media='video',count=3,recipe='ugc_presenter_sandwich',duration_s=25,persona='man_48',angle='spam_calls',variation_axes=['hook'])]},lib,p)
        outputs=V.plan_video_outputs(req['outputs'][0],0,lib,p,1)
        self.assertEqual(len({o['hook'] for o in outputs}),3)
        stages=V.stage_jobs(lib,p,lib['recipes']['ugc_presenter_sandwich'],outputs[0],0)
        by={s['stage']:s for s in stages}
        self.assertEqual(by['lipsync_a']['model'],'wan2_7')
        self.assertIn('voice_a',by);self.assertIn('voice_c',by)
        self.assertEqual(by['voice_a']['params']['dialogue'][0]['text'],outputs[0]['script']['segments']['a'])
        self.assertIn('aged 50',by['character']['prompt'])
        self.assertIn('eye-level',by['character']['prompt'])
        self.assertLessEqual(by['lipsync_a']['params']['duration'],15)
        self.assertIn('no text',by['lipsync_a']['prompt'])
        self.assertIn('no logos, no captions',by['character']['prompt'])

    def test_grid_defaults_and_dominance_are_rendered(self):
        import lessons_grids as G
        from prompt_builder import build_grid_prompt
        p=load_presets();rows=G.example_set(p,'spam_calls');g=rows[0]
        self.assertEqual(len({r['framework'] for r in rows}),6)
        for field in G.LOOK_DEFAULTS:g['look'].pop(field,None)
        cp=dict(hook=next(h['text'] for h in p['hooks'] if h['id']==g['hook_id']),tiles=g['tiles'],cta=g['cta'])
        prompt=build_grid_prompt(p,dict(grid_recipe=g,copy=cp,ratio='9:16',prompt_rev=3))
        self.assertIn('asymmetric collage',prompt)
        self.assertIn('cartoon realism',prompt)
        self.assertIn('vibrant warm colors',prompt)
        self.assertIn('friendly sans-serif',prompt)
        self.assertIn('simple line icons',prompt)
        self.assertIn('largest, bottom',prompt)
        self.assertIn('1080x1920',prompt)
        self.assertIn('zoom-worthy',prompt)
        self.assertIn('CTA button at the very bottom',prompt)
        self.assertIn('no extra text',prompt)

    def test_video_adapters_carry_each_contract(self):
        import video_prompts as V
        s=video_fixture.Prompts().spec()
        built=V.build('seedance_2_0',s)
        prompt=built['prompt']
        self.assertIn('Image1 supplies only layout',prompt)
        self.assertIn('exact text, object count, light',prompt)
        self.assertIn('Immediately start '+s['action'],prompt)
        self.assertIn('one slow forward dolly',prompt)
        self.assertIn('no text morphing',prompt)
        self.assertIn('no duplicate tools',prompt)
        self.assertIn('describe only motion delta',prompt)
        self.assertIn(s['sound'],prompt)
        self.assertEqual(built['spec']['constraints'],['no text morphing','no duplicate tools'])
        self.assertIn('explicit audio',built['preflight']['checks'])
        self.assertIn('one role per reference',built['preflight']['checks'])
        cameras=[]
        for camera in V.CAMERAS:
            compiled=V.build('kling3_0',dict(s,camera=camera));cameras.append(compiled['prompt'])
            self.assertIn(V.CAMERAS[camera],compiled['prompt'])
        self.assertEqual(len(set(cameras)),len(V.CAMERAS))

    def test_physical_image_is_product_and_motion_first(self):
        import physical_hook as P
        options=P.start('spam_calls');card=P.lock('spam_calls',options['hooks'][0]['id'],'paper_press');prompt=P.image_prompt(card)
        self.assertTrue(options['product_context'])
        self.assertTrue(all(a['trigger'] and a['metaphor'] for a in options['angles']))
        self.assertIn('GOAL AND FORMAT',prompt)
        self.assertIn(card['hook'],prompt)
        self.assertIn('One-second reading',prompt)
        self.assertIn('undamaged',prompt)
        self.assertIn('one',card['object'])
        self.assertIn('contact shadows and plausible thickness',prompt)
        self.assertIn('Preserve topology continuity',prompt)
        self.assertIn(card['protected_zone'],prompt)
        self.assertIn(card['text_method'],prompt)
        self.assertIn(card['motion_contract']['vector'],prompt)
        self.assertIn('No other text anywhere',prompt)
        self.assertEqual(card['complexity']['contacts'],1)
        self.assertEqual(card['grade'],'GREEN')

    def test_grid_validation_catches_each_tile_contract(self):
        import concepts as C
        p=load_presets()
        for field,value in [('title','one two three four five'),('lines',['one']*4),('icon',''),('dominant',True)]:
            bad=deepcopy(p);bad['grids']['grids'][0]['tiles'][0][field]=value
            errors=C.validate_grids(bad)
            self.assertTrue(errors,field)
        bad=deepcopy(p);bad['grids']['grids'][0]['tiles']=bad['grids']['grids'][0]['tiles'][:3]
        self.assertTrue(C.validate_grids(bad))
        bad=deepcopy(p);bad['grids']['grids'][0]['tiles'][-1]['lines']=['Nothing concrete']
        self.assertTrue(any('mechanism' in e for e in C.validate_grids(bad)))
