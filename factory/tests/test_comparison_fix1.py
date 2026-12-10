"""The ten L11 review counterexamples. No network or real generation."""
from copy import deepcopy
import inspect
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from core import read_json, write_json
from provider_request import digest
from factory.tests import test_comparison as fixtures
SPEC=fixtures.SPEC
pixels,paint,ocr_fixture=fixtures.pixels,fixtures.paint,fixtures.ocr_fixture
import comparisons as C
import comparisons_policy as P
import comparison_render as R
import comparison_qa as Q
import static_edit_pixels as PX


class Fix1(unittest.TestCase):
    setUp=fixtures.Comparison.setUp
    full=fixtures.Comparison.full
    plan=fixtures.Comparison.plan
    cli=fixtures.Comparison.cli
    reviewed=fixtures.Comparison.reviewed
    delivered=fixtures.Comparison.delivered
    rendered=fixtures.Comparison.rendered
    green=fixtures.Comparison.green

    def attempts(self,values,raw=None):
        return [dict(variant=name,ocr_lines=None if value is None else [value],error=None,
                     raw_ocr=deepcopy(raw) if raw else None) for (name,_),value in zip(Q.VARIANTS,values)]

    def test_review_1_exact_template_and_seed(self):
        seed=read_json(C.ROOT/'comparison_scenes_seed.json');cat=C.catalogue()
        self.assertEqual({key:cat[key] for key in seed},seed)
        self.assertEqual(P.validate_catalogue(cat),[])
        template=(C.ROOT/'BRIEF-54-L11-fix1.md').read_text(encoding='utf-8').split('```')[1].strip()
        for pair in C.pairs():
            for route in ('overlay','generated'):
                for ratio in ('4:5','9:16'):
                    got=C.plan(self.p,dict(pair=pair['id'],labels='none',route=route,ratios=[ratio]),self.out,self.state,False)
                    prompt=got['items'][0]['prompt']
                    expected=template.replace('4:5 portrait.',ratio+' portrait.').replace('{idea}',pair['idea']).replace('{framing}',pair['framing'])
                    for side in ('left','right'):
                        for key in P.SCENE_FIELDS:expected=expected.replace('{'+key+'}',pair[side][key],1)
                    expected=expected.replace('{same}',', '.join(pair['same'])).replace('{changed}',', '.join(pair['changed']))
                    expected=expected.replace('{TEXT}',C.NO_TEXT if route=='overlay' else 'TEXT OVERLAY\n- Render no additional words, logos, watermarks, or interface copy.')
                    expected=expected.replace('{DESIGN}',C.OVERLAY_DESIGN if route=='overlay' else C.GENERATED_DESIGN)
                    self.assertEqual(prompt,expected)
                    for forbidden in ('Product context','Audience situation','0.1484375','medium camera distance','handwritten checklist','dense tiny print'):
                        self.assertNotIn(forbidden,prompt)

    def test_review_1_text_detector_keeps_negative_and_positive_directives(self):
        from lesson_models import visible_strings
        self.assertEqual(visible_strings(C.NO_TEXT),[])
        for suffix in ('\nText: BONUS','\nCaption: BONUS','\nTEXT OVERLAY\n- Headline: "BONUS"'):
            self.assertIn('BONUS',visible_strings(C.NO_TEXT+suffix))
        self.assertIn('BONUS',visible_strings('NO TEXT\nText: BONUS'))

    def test_review_2_h013_preflight_and_geist_layout(self):
        got=C.headline_fit(next(h['text'] for h in self.p['hooks'] if h['id']=='H013'))
        self.assertTrue(got['fits']);self.assertEqual(got['words'],10)
        self.assertLessEqual(got['estimated_height_px'],300);self.assertGreaterEqual(got['font_px'],68)
        self.assertFalse(C.headline_fit('W'*80)['fits'])
        item=self.plan()['items'][0];plate=self.root/'plate.png';PX.write(plate,pixels((1122,1402)))
        with patch.dict(R.RATIOS,{'4:5':(1080,1350),'9:16':(1080,1920)}):
            doc=R.html_document(item,plate)
        for literal in ('font-family:Geist','width:1080px;height:1350px','document.fonts.check','window.headlineFits','body.mask','panel_box','Geist'):
            self.assertIn(literal,doc)
        self.assertNotIn('Arial',doc);self.assertNotIn('sans-serif',doc)
        self.assertIn("document.fonts.load('700 84px Geist')",doc)
        self.assertIn("document.fonts.load('600 52px Geist')",doc)
        self.assertEqual(set(R.fonts()),{'Geist-SemiBold.ttf','Geist-Bold.ttf'})
        self.assertTrue(all(len(f['sha256'])==64 for f in R.fonts().values()))

    def test_review_3_single_noise_and_repeated_errors(self):
        for expected,values in [('', ['', '', '-3kn', '', '']),('how',['how','how','now','how','Kow'])]:
            got=Q.reconcile(expected,self.attempts(values),junk_allowed=not expected)
            self.assertEqual(got['status'],'PASS',got);self.assertGreaterEqual(len(got['exact_families']),2)
        for values in (['how','how','now','now','how'],['how','how','how BONUS','how BONUS','how']):
            self.assertEqual(Q.reconcile('how',self.attempts(values))['status'],'FAIL')
        for values in (['','','BONUS','',''],['','','-3kn','-3kn','']):
            self.assertEqual(Q.reconcile('',self.attempts(values),junk_allowed=True)['status'],'FAIL')
        self.assertEqual(Q.reconcile('how',self.attempts(['how']*4+[None]))['status'],'UNVERIFIED')
        self.assertEqual(Q.reconcile('',self.attempts([None]*5),junk_allowed=True)['status'],'UNVERIFIED')

    def test_review_3_strict_case_punctuation_multiplicity_and_unordered(self):
        self.assertEqual(Q.reconcile('Old Way New Way',self.attempts(['New Way Old Way']*5),unordered=True)['status'],'PASS')
        for wrong in ('old Way New Way','Old Way New Way!','Old Way New','Old Way Way New Way'):
            self.assertEqual(Q.reconcile('Old Way New Way',self.attempts([wrong]*5),unordered=True)['status'],'FAIL')
        self.assertEqual(Q.reconcile('how',self.attempts(['how',None,'how',None,None]))['exact_families'],['gray','original'])

    def test_review_3_other_gaps_stay_strict_for_model_drawn_text(self):
        # Wall-text tolerates other gaps because its renderer writes the spaces; here a model may draw the text.
        self.assertEqual(Q.reconcile('If a scam',self.attempts(['Ifa scam']*5))['status'],'FAIL')

    def test_review_3_adapter_old_signature(self):
        import wall_text_qa
        original=wall_text_qa.reconcile_ocr
        def legacy(expected,attempts,root):return original(expected,attempts,root)
        with patch.object(wall_text_qa,'reconcile_ocr',side_effect=legacy) as fn:
            # Signature introspection must also work with an older real function.
            fn.__signature__=inspect.signature(legacy)
            self.assertEqual(Q.reconcile('',self.attempts(['','','-3kn','','']),junk_allowed=True)['status'],'PASS')

    def test_review_3_real_local_transforms_and_unavailable_engine(self):
        path=self.root/'empty.png';PX.write(path,pixels((40,50)))
        got=Q.recognize(path,'',lambda path:dict(schema='windows.ocr-geometry/v1',width=PX.read(path)[0],height=PX.read(path)[1],lines=[]))
        self.assertEqual(got['status'],'PASS');self.assertEqual(len(got['attempts']),5)
        for a in got['attempts']:
            self.assertEqual(PX.read(a['image'])[:2],(40,50) if a['variant']=='original' else (80,100))
        self.assertEqual(Q.recognize(path,'',lambda _:None)['status'],'UNVERIFIED')

    def test_review_4_background_cannot_be_letters(self):
        item=self.plan(route='generated',cta='none')['items'][0]
        text=item['copy']['hook'];tokens=text.split()
        raw=dict(schema='windows.ocr-geometry/v1',width=1080,height=1350,
                 lines=[dict(text=text,words=[dict(text=t,bbox=[200+i*60,160,40,12]) for i,t in enumerate(tokens)])])
        reading=Q.reconcile(text,self.attempts([text]*5,raw),unordered=True)
        image=(1080,1350,bytearray(bytes((255,255,255,255))*1080*1350))
        for word in raw['lines'][0]['words']:paint(image,word['bbox'],(0,0,0,255))
        before=Q.generated_checks(item,image,reading)
        paint(image,[194,34,691,80],(0,0,0,255))
        got=Q.generated_checks(item,image,reading)
        self.assertEqual(before['generated_letters']['status'],'FAIL')
        self.assertEqual(got['generated_letters']['status'],'FAIL')
        self.assertTrue(all(m['metrics'][0]['mobile_px']==4 for m in got['generated_letters']['readings']))

    def test_review_4_side_and_crop_only_from_exact_readings(self):
        item=self.plan(route='generated',headline='none',cta='none')['items'][0]
        item['copy']['labels']=['Old Way','New Way'];item['effective_snapshot']['copy']['labels']=['Old Way','New Way']
        raw=dict(schema='windows.ocr-geometry/v1',width=1080,height=1350,lines=[dict(text='Old Way New Way',words=[
            dict(text=t,bbox=[x,350,65,45]) for t,x in [('Old',700),('Way',780),('New',220),('Way',300)]])])
        reading=Q.reconcile('Old Way New Way',self.attempts(['Old Way New Way']*5,raw),unordered=True)
        got=Q.generated_checks(item,pixels((1080,1350)),reading)
        self.assertEqual(got['generated_geometry']['status'],'FAIL')

    def test_review_5_compatible_placement_and_light(self):
        got=C.compatible_constraints(C.resolve_pair('diy_kitchen_table'))
        self.assertNotIn('calm_light',got)
        with self.assertRaisesRegex(ValueError,'placement_incompatible'):self.plan(pair='two_ways_same_chore',placement='right')
        with self.assertRaisesRegex(ValueError,'constraint_incompatible'):self.plan(constraints=['calm_light'])
        self.assertEqual(C.examples(self.p,5,dict(pair='two_ways_same_chore',angle='data_brokers'),self.state)[0]['placement'],'as_scene')
        self.assertIn('calm_light',C.compatible_constraints(C.resolve_pair('envelopes_by_hand')))
        self.assertEqual(C.flags(self.p,self.plan()['items'][0]),[])

    def test_review_6_h163_h164_word_limit(self):
        from surfaces import word_count
        got=C.hooks(self.p,'data_brokers')
        self.assertFalse({'H163','H164'} & {h['id'] for h in got})
        for hid in ('H163','H164'):
            text=next(h['text'] for h in self.p['hooks'] if h['id']==hid)
            self.assertEqual(word_count(text),11)
            self.assertTrue(C.headline_fit(text)['fits'])  # length and placement are independent
            with self.assertRaisesRegex(ValueError,'headline_word_limit'):self.plan(headline=hid)
        self.assertTrue(all(word_count(h['text'])<=10 for h in got))
        self.assertTrue(all(row.get('headline') not in ('H163','H164') for row in C.examples(self.p,7,{'angle':'data_brokers'},self.state)))

    def test_review_7_two_and_three_concepts_collect_pairs(self):
        for count in (2,3):
            spec=self.full();spec.pop('constraints');spec.pop('concepts')
            prior=C.interview(self.p,spec,self.state)
            got=C.interview(self.p,dict(constraints=['none'],concepts=count),self.state,prior)
            self.assertFalse(got['complete']);self.assertNotIn('prompts',got);self.assertEqual(got['question']['step'],11)
            while not got['complete']:
                got=C.interview(self.p,got['question']['examples'][0],self.state,got)
            self.assertEqual(len(got['prompts']),count);self.assertEqual(len(set(got['spec']['pairs'])),count)

    def test_review_8_pair_and_angle_preserve_independent_answers(self):
        prior=C.interview(self.p,self.full(),self.state)
        prior['review']={'stale':True}
        got=C.interview(self.p,dict(pair='envelopes_by_hand'),self.state,prior)
        self.assertEqual(got['derived_answers']['left'],C.resolve_pair('envelopes_by_hand')['left'])
        self.assertNotIn('left',got['explicit_answers']);self.assertNotIn('prompts',got);self.assertIsNone(got['review'])
        changed=C.interview(self.p,dict(angle='spam_calls'),self.state,prior)
        self.assertEqual(changed['answers']['product'],'PersProtect');self.assertEqual(changed['answers']['audience'],'self_privacy')
        self.assertEqual(changed['derived_answers']['benefit'],self.p['angles']['spam_calls']['promise'])
        self.assertNotIn('pair',changed['answers']);self.assertNotIn('prompts',changed)

    def test_review_9_unavailable_angle_skip_has_exit(self):
        initial=C.interview(self.p,{},self.state)
        self.assertNotIn('identity_theft',[r['angle'] for r in initial['question']['examples']])
        for angle in ('identity_theft','leaks'):
            got=C.interview(self.p,dict(product='PersProtect',angle=angle,audience='self_privacy'),self.state)
            self.assertTrue(got['shortage']);self.assertIn('comparison draft',got['next_actions'])
            self.assertTrue(got['question']['examples'])
            resumed=C.interview(self.p,dict(choose='skip'),self.state,got)
            self.assertNotEqual(resumed['answers']['angle'],angle)
            self.assertTrue(resumed['question']['examples'])

    def test_theme_is_bound_and_ratio_reuse_no_crop(self):
        dark=self.plan()['items'][0];light=self.plan(theme='light')['items'][0]
        self.assertNotEqual(C.spec_hash(dark),C.spec_hash(light))
        changed=deepcopy(dark);changed['effective_snapshot']['comparison']['theme']='light'
        # Even when photo prompts are identical, a previously reviewed spec cannot be reused.
        changed['request_review']={'spec_sha256':C.spec_hash(dark)}
        self.assertEqual(C.flags(self.p,changed),['comparison_review_stale'])
        item=self.plan(ratios='9:16')['items'][0];item['comparison_plate']={'ratio':'4:5'}
        with patch.dict(R.RATIOS,{'9:16':(1080,1920)}):geo=R.layout(item,plate_size=(1122,1402))
        self.assertEqual(geo['size'],[1080,1920]);self.assertEqual(geo['photo'][2],1080)
        self.assertAlmostEqual(geo['photo'][3]/geo['photo'][2],1402/1122)
        self.assertAlmostEqual(geo['photo'][1]*2+geo['photo'][3],1920)
        self.assertEqual(geo['safe'][0],43.2)
        native=self.plan(ratios='9:16')['items'][0]
        with patch.dict(R.RATIOS,{'9:16':(1080,1920)}):
            actual=R.layout(native,plate_size=(941,1672))
        self.assertEqual(actual['size'],[1080,1920])
        self.assertAlmostEqual(actual['photo'][3],1080*1672/941)

    def test_plate_reuse_9x16_requires_new_review_and_refuses_generation(self):
        from factory.tests.test_comparison import SEEN, EVIDENCE
        bdir,item=self.green()
        Q.blind(bdir,item['id'],'Max',SEEN,'yes')
        code,_,err=self.cli('verdict','--batch',str(bdir),'--id',item['id'],'--v','approve','--reviewer','Max','--reason',SEEN)
        self.assertEqual(code,0,err)
        got=self.plan(plate=item['id'],ratios='9:16',theme='light')
        target=self.out/got['batch_id'];child=got['items'][0]
        self.assertEqual(child['comparison_plate']['ratio'],'4:5')
        self.assertEqual(child['comparison_plate']['spec_sha256'],C.spec_hash(item))
        self.assertNotIn('request_review',child)
        with self.assertRaises(ValueError):C.verify_batch(got,self.state,sending=False)
        C.review_items(target,self.state,'Max',EVIDENCE)
        reviewed=read_json(target/'batch.json')
        self.assertTrue(C.verify_batch(reviewed,self.state,sending=False))
        with self.assertRaisesRegex(ValueError,'генерация запрещена'):C.verify_batch(reviewed,self.state,sending=True)

    def test_divider_is_below_cta_and_fonts_missing_fail(self):
        item=self.plan()['items'][0];plate=self.root/'plate.png';PX.write(plate,pixels())
        doc=R.html_document(item,plate)
        self.assertLess(doc.index('<div class="divider"'),doc.index('data-role="cta"'))
        bdir,item=self.rendered();e=read_json(bdir/'comparison'/item['id']/'render.json')
        self.assertEqual(Q.geometry(item,e['layout'],e['measured'])['status'],'PASS')
        e['measured']['fonts_loaded']=False
        self.assertEqual(Q.geometry(item,e['layout'],e['measured'])['status'],'FAIL')

    def test_injected_qa_never_allows_live_pass(self):
        bdir,item=self.rendered()
        got=Q.qa_batch(bdir,ocr_fixture(item))[item['id']]
        self.assertEqual(got['status'],'UNVERIFIED');self.assertTrue(got['injected'])
        self.assertNotIn('word_geometry',got['checks']);self.assertNotIn('full_ocr',got['checks'])
        self.assertIn('outside_ocr',got['checks'])
        with self.assertRaises(ValueError):Q.current(item,bdir)

    def test_review_10_registry_requires_counterexamples(self):
        from factory.tests.test_lessons54_guard import guard
        from factory.tests import seed_lessons54 as seed
        got=guard(read_json(seed.REGISTRY))
        self.assertTrue(got)
        for n,name in seed.FIX1_TESTS.items():
            row=next(r for r in read_json(seed.REGISTRY)['items'] if r['id']==f'L11.{n}')
            self.assertEqual(row['status'],'implemented')
            self.assertIn('factory.tests.test_comparison_fix1.Fix1.'+name,row['implementation']['tests'])


if __name__=='__main__':unittest.main()
