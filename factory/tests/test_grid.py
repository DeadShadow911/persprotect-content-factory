"""Grid contracts; hand-transcribed overlay and full-reference OCR evidence."""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from factory import factory as F
import concepts as C
import pack
from prompt_builder import load_presets, GuardrailError
from lint import lint_item
from textcheck import expected_strings, compare_grid

G01_OCR = '''5 Things Scam Callers Already Know About You
1. YOUR NAME
Spelled right, middle initial too.
That's why they sound so sure.
2. YOUR ADDRESS
Street, city, even past homes.
Listed for anyone who pays.
3. YOUR RELATIVES
Names of kids and grandkids.
Perfect for the 'I'm in trouble' call.
4. YOUR EMAIL
Maybe exposed in an old breach.
A quick check shows where.
5. WHERE THEY GOT IT
Sites that sell your number.
We send removal requests for you.
And re-check every 30 days.
Check your email free'''.splitlines()
G02_OCR = '''4 'Fixes' for Spam Calls That Don't Work
Block every number
They switch numbers daily.
Your phone is still listed.
Join Do Not Call
FTC: it won't stop scammers.
Scammers ignore the list.
Answer and yell
Picking up confirms a live number.
More calls follow.
Opt out once
Listings come back in months.
One-time cleanup fades.
What helps instead
Get off the sites that sell your number.
Removal requests sent for you.
Re-checked every 30 days.
Check your email free'''.splitlines()
# Reference PNGs are round 1. These extra strings were read by eye, not generated
# from presets. They are evidence of why the complete old PNG cannot PASS round 2.
G01_REFERENCE_OCR = [s.replace('A quick check','A free check') for s in G01_OCR] + ['Name: Jordan A. Matthews', 'Robert & Linda', 'Jason Melissa Brian', 'Ethan Lily Noah Ava Mason Zoe', 'REMOVAL REQUESTED']
G02_REFERENCE_OCR = [s.replace('What helps instead','What actually helps') for s in G02_OCR] + ['10:47', 'Blocked Numbers', '(555) 014-2258', '(555) 019-3321', '(555) 027-8846', '(555) 033-6502', '(555) 041-9933', '(555) 056-7714', '(555) 067-1820', '(555) 072-8891', '(555) 083-2290', 'Block', 'DO NOT CALL REGISTRY', 'PLEASE PRINT', 'Name Phone Number Address', 'Add my number to the list.', 'Spam Likely', '(555) 123-4567', 'SUN MON TUE WED THU FRI SAT', '1 2 3 4 6 7 8 9 10 10 11 13 14 15 20 21 22 27 28', 'done!']

class GridTests(unittest.TestCase):
    def setUp(self): self.p = load_presets()
    def item(self, cid='C17', ratio='9:16', model=None, presets=None):
        p=presets or self.p
        c=next(c for c in p['concepts'] if c['id']==cid)
        return F.plan_items(p,C.concept_slots(p,c,1,None,[ratio],{}),1,'AIF',False,model)[0]
    def test_library_and_default_model(self):
        'L3.2 L3.14'
        self.assertEqual(C.validate_concepts(self.p),[])
        a=self.item();self.assertEqual((a['model'],a['est_credits'],a['params']),('chatgpt_imagegen',0,{}))
        self.assertEqual(self.item(model='grid')['model'],'gpt_image_2')
        self.assertEqual(self.item(model='alt')['model'],'gpt_image_2_5')
        self.assertEqual(self.item(model='chatgpt')['est_credits'],0)
        self.assertEqual(self.item(model='chatgpt')['effective_snapshot']['model'],'chatgpt')
        self.assertFalse(C.conflict_flags(self.p,self.item(model='chatgpt')))
        self.assertTrue(C.conflict_flags(self.p,dict(self.item(),model='gpt_image_2')))
    def test_validation_counts_lengths_dominant_mechanism(self):
        'L3.5 L3.7 L3.8 L3.9'
        for mutation in ('count','title','lines','line','dominant','mechanism','framework','duplicate'):
            with self.subTest(mutation=mutation):
                p=copy.deepcopy(self.p);g=p['grids']['grids'][0]
                if mutation=='count':g['tiles']=g['tiles'][:3]
                if mutation=='title':g['tiles'][0]['title']='one two three four five'
                if mutation=='lines':g['tiles'][0]['lines']=[]
                if mutation=='line':g['tiles'][0]['lines']=['one two three four five six seven eight nine ten']
                if mutation=='dominant':g['tiles'][0]['dominant']=True
                if mutation=='mechanism':g['tiles'][-1]['lines']=['Something vague.']
                if mutation=='framework':g['framework']='bad'
                if mutation=='duplicate':p['grids']['grids'].append(copy.deepcopy(g))
                self.assertTrue(C.validate_grids(p))
    def test_forbidden_tile_text_blocks_plan(self):
        'L3.15'
        for line in ('we erase your data','seniors','$24.99','500+ sites','A free check shows where.'):  # «calls will stop» разрешено Max 06.11.2026
            with self.subTest(line=line):
                p=copy.deepcopy(self.p);p['grids']['grids'][0]['tiles'][0]['lines'][0]=line
                try:
                    item=self.item(presets=p)
                    self.assertTrue(F.lint_items([item],p,False)[1])
                except GuardrailError: pass
    def test_prompt_quotes_negatives_and_ratios(self):
        'L3.1 L3.10'
        for cid in ('C17','C18'):
            a=self.item(cid);b=self.item(cid,'4:5')
            self.assertEqual(a['copy'],b['copy'])
            for s in expected_strings(a):self.assertEqual(a['prompt'].count('"'+s+'"'),1)
            for s in ('no official forms','registries or agency-looking documents','plausible and non-repeating','no logos or brand names','no prices','no extra text'): self.assertIn(s,a['prompt'])
            self.assertIn('1080x1350',b['prompt'])
            self.assertNotIn('icon',a['copy']['tiles'][0]);self.assertNotIn('visual',a['copy']['tiles'][0])
        self.assertIn('blank paper form with no title',self.item('C18')['prompt'])
    def test_missing_extra_or_mutated_overlay_detected(self):
        a=self.item()
        for altered in (a['prompt'].replace('"YOUR NAME"',''),a['prompt']+' "Surprise"',a['prompt'].replace('middle initial','wrong initial')):
            b=dict(a,prompt=altered);self.assertTrue(C.conflict_flags(self.p,b))
    def test_hand_transcribed_ocr_numbering_case_missing_extra(self):
        'SD.4'
        for cid,lines,raw in (('C17',G01_OCR,G01_REFERENCE_OCR),('C18',G02_OCR,G02_REFERENCE_OCR)):
            a=self.item(cid)
            self.assertEqual(compare_grid(a,lines)['status'],'pass')
            self.assertEqual(compare_grid(a,[s.lower() for s in lines])['status'],'pass')
            self.assertEqual(compare_grid(a,list(reversed(lines)))['status'],'pass')
            self.assertEqual(compare_grid(a,lines[:-2]+lines[-1:])['status'],'fail')
            self.assertEqual(compare_grid(a,lines+['Extra'])['status'],'fail')
            self.assertEqual(compare_grid(a,raw)['status'],'fail')
    def test_numbering_only_before_known_title(self):
        a=self.item();lines=list(G01_OCR);lines[2]='1. '+lines[2]
        self.assertEqual(compare_grid(a,lines)['status'],'fail')
    def test_authored_prop_text_tolerated_other_text_fails(self):
        a=self.item('C17');base=list(G01_OCR)
        r=compare_grid(a,base+['Name: Alex J. Carter','Grandma','Jamie Chris','Avery Noah Riley','REMOVAL REQUESTED'])
        self.assertEqual(r['status'],'pass');self.assertIn('riley',r['prop_words'])
        self.assertEqual(compare_grid(a,base+['Emily'])['status'],'fail')        # a name the recipe did not author
        self.assertEqual(compare_grid(a,base+['12'])['status'],'fail')           # G01 does not allow prop numbers
        self.assertEqual(compare_grid(a,base[:-1]+['Alex'])['status'],'fail')    # props never excuse missing copy
        b=self.item('C18');base=list(G02_OCR)
        self.assertEqual(compare_grid(b,base+['Blocked Numbers','(206) 555-0124','sss','Block','Incoming call','14 21 28','done!'])['status'],'pass')
        self.assertEqual(compare_grid(b,base+['24.99 today'])['status'],'fail')  # "today" is not prop text
        self.assertEqual(compare_grid(b,base+['Call now'])['status'],'fail')
        bad=copy.deepcopy(self.p);g=next(x for x in bad['grids']['grids'] if x['id']=='G01');g['prop_text']=['Guardio']
        self.assertTrue(any('prop_text blocked' in e for e in C.validate_grids(bad)))
    def test_hooks_restricted_and_legacy_spread(self):
        for fmt in self.p['formats']:
            h=F.pick_hook(self.p,'spam_calls',fmt,0,False)
            if fmt!='info_grid': self.assertNotIn(h,[x['text'] for x in self.p['hooks'] if x['id'] in ('H170','H171')])
        self.assertTrue(all(x[1]!='info_grid' for x in F.spread_combos(self.p,100,False,['9:16'])))
    def test_grid_draft_planning_and_axes(self):
        for cid in ('C19','C20','C21','C22'): self.assertEqual(self.item(cid)['format'],'info_grid')
        c=next(c for c in self.p['concepts'] if c['id']=='C17')
        for axis in ('persona','scene','text_side','framing','formula'):
            with self.assertRaises(SystemExit):C.concept_slots(self.p,c,2,axis,['9:16'],{})
        slots=C.concept_slots(self.p,c,4,'model',['9:16'],{})
        items=F.plan_items(self.p,slots,1,'AIF',False,None)
        self.assertEqual(len(items),4);self.assertEqual(len({x['model'] for x in items}),4)
        self.assertTrue(all(not C.attribution_flags(items[0],x) for x in items[1:]))
    def test_grid_model_variation_refuses_global_override(self):
        c=next(c for c in self.p['concepts'] if c['id']=='C17')
        slots=C.concept_slots(self.p,c,2,'model',['9:16'],{})
        with self.assertRaises(SystemExit):F.plan_items(self.p,slots,1,'AIF',False,'chatgpt')
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(F.main(['pack','--concept','C17','--size','3','--mix','ratio,model','--model','chatgpt','--out',t+'/out','--state',t+'/state']),3)
    def test_grid_pack_like_replays_actual_model_and_only_grid_axes(self):
        parent=self.item(model='chatgpt')
        cid,changes,companions=pack.resolved_controls(self.p,parent,{'ratio':'4:5'})
        self.assertEqual((cid,changes,companions),('C17',{'ratio':'4:5','model':'chatgpt'},{}))
        self.assertEqual(pack.resolved_controls(self.p,parent,{'model':'alt'})[1]['model'],'alt')
        with self.assertRaises(SystemExit):pack.resolved_controls(self.p,parent,{'persona':'P1'})
    def test_legacy_pack_like_controls_omit_grid_model_axis(self):
        c=next(c for c in self.p['concepts'] if c['id']=='C01')
        parent=F.plan_items(self.p,C.concept_slots(self.p,c,1,None,['1:1'],{}),1,'AIF',False,None)[0]
        cid,changes,companions=pack.resolved_controls(self.p,parent,{'ratio':'4:5'})
        self.assertNotIn('model',changes)
        self.assertNotIn('model',pack.base_slot(self.p,cid,changes,['4:5'])[1][2]['effective_snapshot'])
    def test_duplicate_grid_concept_id_rejected(self):
        p=copy.deepcopy(self.p);p['concepts'].append(copy.deepcopy(next(c for c in p['concepts'] if c['id']=='C17')))
        self.assertTrue(any('duplicate concept id' in x for x in C.validate_concepts(p)))
    def test_cli_singletons_and_model_pack(self):
        with tempfile.TemporaryDirectory() as t:
            env=dict(os.environ,FACTORY_CODEX_BIN='__disabled__')
            with patch.dict(os.environ,env):
                for cid,extra in (('C17',[]),('C18',['--ratios','4:5'])):
                    self.assertEqual(F.main(['pack','--concept',cid,'--size','1','--out',t+'/out','--state',t+'/state',*extra]),0)
                self.assertEqual(F.main(['pack','--concept','C17','--size','4','--vary','model','--out',t+'/other','--state',t+'/state']),0)
                self.assertEqual(F.main(['plan','--angle','spam_calls','--format','info_grid','--out',t+'/out','--state',t+'/state']),3)
    def test_legacy_prompts_stay_byte_identical(self):
        from production import configure
        self.p = configure(self.p, prompt_rev=1, disclosure="allow")
        import hashlib
        expected = {'C01/character_text/1:1/plan': '0b9314dd4fad1dfe12d7f706396767c8be73094352b817d59615c1e3b3b6d0a2', 'C02/alert_card/9:16/plan': '10de8ed90c5009bad18e6bb27922c04b1f963fc492eb5ce95bf723eda02775a3'}
        for key, digest in expected.items():
            cid, fmt, ratio, route = key.split('/')
            c = next(c for c in self.p['concepts'] if c['id'] == cid)
            card = dict(c, formats=[fmt])
            it = F.plan_items(self.p, C.concept_slots(self.p, card, 1, None, [ratio], {}), 1, 'AIF', False, None)[0]
            self.assertEqual(hashlib.sha256(it['prompt'].encode()).hexdigest(), digest)

class ProductionGridTests(unittest.TestCase):
    """Current production controls are independent of legacy prompt pins."""
    def test_rev2_omit_all_grid_concepts(self):
        from production import configure, forbidden_text
        from prompt_builder import QUALITY, TEXT_NEGATIVE
        p = configure(load_presets(), prompt_rev=2, disclosure='omit')
        for concept in (c for c in p['concepts'] if c.get('grid')):
            with self.subTest(concept=concept['id']):
                item = F.plan_items(p, C.concept_slots(p, concept, 1, None, ['9:16'], {}), 1, 'AIF', False, 'chatgpt')[0]
                self.assertEqual((item['prompt_rev'], item['disclosure']), (2, 'omit'))
                self.assertEqual(item['effective_snapshot']['disclosure'], 'omit')
                self.assertEqual(item['prompt'].count(QUALITY), 1)
                if item['effective_snapshot']['grid_recipe'].get('prop_text'):
                    self.assertIn('ONLY these authored prop strings', item['prompt'])
                    self.assertEqual(item['prompt'].count('never invent names'), 1)
                else:
                    self.assertEqual(item['prompt'].count(TEXT_NEGATIVE), 1)
                self.assertEqual(forbidden_text(item, p['guardrails'], item['copy'], item['prompt']), [])
                self.assertFalse(F.lint_items([item], p, False)[1])
                self.assertEqual(C.conflict_flags(p, item), [])


if __name__=='__main__':unittest.main()
