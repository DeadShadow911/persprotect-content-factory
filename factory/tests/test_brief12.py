"""BRIEF-12: independent semantics, exhaustive coverage and credit-saving CLI gates."""
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'factory'))
from factory import factory as f
import concepts as co
import prompt_builder as pb
from factory.tests.audit_cache import cached_audit


class Brief12Tests(unittest.TestCase):
    def setUp(self):
        self.p = pb.load_presets()
        # These historical tests cover scene/emotion grammar, absent in opt-in grids.
        self.p["concepts"] = [c for c in self.p["concepts"] if not c.get("grid")]
        self.p["grids"] = {"grids": []}
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name) / 'out'
        self.state = Path(self.tmp.name) / 'state'

    def cli(self, *args):
        env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1', FACTORY_NOW='2026-10-03T12:00:00+03:00')
        env.pop('FACTORY_UNATTENDED', None)
        return subprocess.run([sys.executable, '-B', str(ROOT / 'factory/factory.py'), *args, '--out', str(self.out), '--state', str(self.state)], capture_output=True, text=True, encoding='utf-8', env=env)

    def item(self, cid='C01', change=None, fmt=None, presets=None):
        p = presets or self.p
        c = copy.deepcopy(next(c for c in p['concepts'] if c['id'] == cid))
        if fmt: c['formats'] = [fmt]
        with contextlib.redirect_stderr(io.StringIO()):
            axis = next(a for a in ('ratio','style','hook','format') if a not in (change or {}))
            slots = co.concept_slots(p,c,1,axis,['1:1','9:16','4:5'],change or {})
        return f.plan_items(p,slots,1,'AIF',False,None,c['awareness'])[0]

    def batch(self):
        return json.loads(sorted(self.out.glob('*/batch.json'))[-1].read_text('utf-8'))

    def test_01_current_call_requires_explicit_after_scene(self):
        result = self.cli('plan','--concept','C01','--n','1','--change','emotion=relieved')
        self.assertEqual(result.returncode,3)
        self.assertIn('time_state=before',result.stderr)
        item = self.item(change={'emotion':'relieved','scene':'S02'})
        self.assertEqual(co.conflict_flags(self.p,item),[])
        self.assertNotIn('weeks after Eight', item['prompt'])

    @unittest.skipUnless(os.environ.get('FACTORY_FULL_AUDIT') == '1', 'Full mutation sweep; default has the mandatory CLI audit gate and targeted rendered mutations')
    def test_02_03_04_review13_mutations_are_all_caught(self):
        mutations = [
            ('calendar listing', lambda p:p['scenes']['S06'].update(visual_object='blurred generic broker listing on the left')),
            ('paraphrased panels',lambda p:p['scenes']['S06'].update(visual_object='Left half: a fuzzy broker profile; right half: the profile has vanished.')),
            ('scene either',lambda p:p['scenes']['S10'].update(time_state='either')),
            ('emotion either',lambda p:p['emotions']['relieved'].update(arc_role='either')),
            ('two women illegible',lambda p:p['scenes']['S11'].update(moment='two women have just answered another unknown call; the phone shows Unknown; all screen lettering must be illegible')),
            ('late emotion',lambda p:p['emotions'].update(z_conflict=dict(id='z_conflict',label='Wrong',face='tired, thoughtful face',body='with relaxed hands',arc_role='after'))),
        ]
        for name,mutate in mutations:
            with self.subTest(name=name):
                p=copy.deepcopy(self.p);mutate(p)
                audit=cached_audit(p)
                self.assertGreater(audit['conflicts'],0)
                if name=='two women illegible':
                    self.assertGreater(audit['rules']['screen_Unknown_vs_unreadable'],0)
                    self.assertGreater(audit['rules']['recipe_gender_vs_persona'],0)
                if name=='late emotion':self.assertGreater(audit['rules']['emotion_text_vs_role'],0)

    def test_02_bijective_scene_emotion_hook_renames_preserve_conflicts(self):
        p=copy.deepcopy(self.p)
        p['scenes']['S06']['visual_object']='Left half: a fuzzy broker profile; right half: the profile has vanished.'
        before=cached_audit(p)
        maps={name:{key:f'{name}_{i:03d}' for i,key in enumerate(p[name])} for name in ('scenes','emotions')}
        maps['hooks']={h['id']:f'bank_{i:03d}' for i,h in enumerate(p['hooks'])}
        for name in ('scenes','emotions'):
            p[name]={maps[name][key]:dict(value,id=maps[name][key]) for key,value in p[name].items()}
        for h in p['hooks']:h['id']=maps['hooks'][h['id']]
        p['hook_meta']={maps['hooks'][key]:value for key,value in p['hook_meta'].items()}
        p['emotion_aliases']={key:maps['emotions'][value] for key,value in p['emotion_aliases'].items()}
        for s in p['scenes'].values():
            if s.get('source_recipe'):s['source_recipe']=maps['hooks'][s['source_recipe']]
        for profile in p.get('visual_profiles', []):
            profile['scenes'] = [maps['scenes'][sid] for sid in profile['scenes']]
            profile['emotions'] = [maps['emotions'][eid] for eid in profile['emotions']]
        for c in p['concepts']:
            c['scene']=maps['scenes'][c['scene']]
            c['alt_scenes']=[maps['scenes'][x] for x in c['alt_scenes']]
            c['scene_by_format']={k:maps['scenes'][v] for k,v in c.get('scene_by_format',{}).items()}
            c['emotion']=maps['emotions'][c['emotion']]
            c['emotion_arc']=[maps['emotions'][x] for x in c['emotion_arc']]
            c['hook_ids']=[maps['hooks'][x] for x in c['hook_ids']]
            c['hook_scenes']={maps['hooks'][h]:maps['scenes'][v] for h,v in c.get('hook_scenes',{}).items()}
        after=cached_audit(p)
        self.assertGreater(before['conflicts'],0)
        self.assertEqual(before['rules'],after['rules'])
        self.assertEqual(before['conflicts'],after['conflicts'])
        self.assertEqual(before['items'],after['items'])

    def test_04_every_candidate_explicit_target_and_printed_repair_checked(self):
        result=cached_audit(self.p)
        self.assertEqual(result['conflicts'],0,result['records'])
        # rows = every concept x format pair x axis (22 before BRIEF-30; C13-C15 add 3 pairs)
        self.assertEqual(len(result['coverage']),sum(len(c['formats']) for c in self.p['concepts'])*len(co.AXES))
        self.assertGreater(sum(r['repairs_checked'] for r in result['coverage']),0)
        for row in result['coverage']:
            self.assertEqual(row['checked'],row['available'])
            self.assertEqual(row['explicit_checked'],row['explicit_available'])
            if row['axis']=='emotion':self.assertGreaterEqual(row['available'],11)
        for concept in self.p['concepts']:
            base=self.item(concept['id'])['effective_snapshot']
            for axis in co.AXES:
                for target in dict.fromkeys(co._candidates(self.p,concept,base,axis,self.p['models']['ratios'])):
                    changes=co.transition_changes(self.p,concept,base,axis,target)
                    if not changes:continue
                    repaired=self.item(concept['id'],{a:str(v) if v is not None else 'none' for a,v in changes.items()})
                    self.assertEqual(co.conflict_flags(self.p,repaired),[])

    def test_05_male_hook_vs_rendered_female_hero(self):
        result=self.cli('plan','--concept','C08','--vary','ratio','--n','1','--change','hook=H009','persona=grandma_74','format=character_text')
        self.assertEqual(result.returncode,3)
        item=self.item('C08',{'persona':'grandma_74'},'character_text')
        snap=item['effective_snapshot'];snap['hook']=next(h['text'] for h in self.p['hooks'] if h['id']=='H009');snap['hook_id']='H009';snap['copy']['hook']=snap['hook']
        item.update(hook=snap['hook'],hook_id='H009',prompt=pb.build_concept_prompt(self.p,snap))
        self.assertIn('hook_subject_vs_cast',co.conflict_flags(self.p,item))

    def test_06_subject_changes_reject_and_copy_only_has_executable_repair(self):
        for cid,sid in [('C09','S04'),('C12','S06'),('C10','S08'),('C05','S06')]:
            result=self.cli('plan','--concept',cid,'--vary','ratio','--n','1','--change','scene='+sid)
            self.assertEqual(result.returncode,3)
            self.assertIn('subject=',result.stderr)
        result=self.cli('plan','--concept','C10','--n','1','--change','format=casting_card')
        self.assertEqual(result.returncode,3)
        self.assertIn('Copy-only',result.stderr)
        c=next(c for c in self.p['concepts'] if c['id']=='C10')
        repair=co.transition_changes(self.p,c,self.item('C10')['effective_snapshot'],'format','casting_card')
        self.assertIsNotNone(repair)
        fixed=self.item('C10',{a:str(v) if v is not None else 'none' for a,v in repair.items()})
        self.assertEqual(co.conflict_flags(self.p,fixed),[])

    def test_07_sentence_and_authored_context(self):
        for text in ('How did they know?', 'Enough!'):
            self.assertEqual(pb._sentence(text),text)
        item=self.item('C08',fmt='character_text')
        hero=co.prompt_sections(item['prompt'])['HERO']
        self.assertIn(self.p['angles']['scammers']['before_context'],hero)
        self.assertNotIn('?.',hero)

    def test_08_staging_materials_light_shot_and_legacy_average(self):
        'L2.17 L1.17'
        from production import configure
        legacy = configure(self.p, prompt_rev=1)  # The original word-count fixture includes screen allowlists.
        people=[]
        for c in self.p['concepts']:
            for fmt in c['formats']:
                item=self.item(c['id'],fmt=fmt,presets=legacy)
                env=co.prompt_sections(item['prompt'])['ENVIRONMENT']
                words=len(re.findall(r"\b[\w'-]+\b",env))
                self.assertGreaterEqual(words,45 if item['persona'] else 25)
                self.assertEqual(co.conflict_flags(self.p,item),[])
                if item['persona']:people.append(words)
        self.assertGreaterEqual(sum(people)/len(people),66.67)
        self.assertEqual(len({self.p['scenes'][f'S{i:02d}']['visual_person'] for i in range(1,11)}),10)
        for s in self.p['scenes'].values():
            self.assertTrue(co.matches(co.LIGHT_RE,s['location']))
            self.assertIn(len(s['props']),(2,3))
            self.assertTrue(co.matches(r'shot|view',s['visual_person']))
            self.assertNotIn('at the ear or',s['visual_person'])

    def test_09_overlay_and_device_scopes_are_separate(self):
        item=self.item('C03')
        sec=co.prompt_sections(item['prompt'])
        self.assertIn('SCREEN:',sec['ENVIRONMENT'])
        self.assertIn('on the overlay only',sec['TEXT OVERLAY'])
        self.assertEqual(co.conflict_flags(self.p,item),[])

    def test_10_11_stories_and_move_are_complete_lint_clean(self):
        for cid in ('C03','C08'):
            item=self.item(cid,fmt='story_note');story=' '.join(item['copy']['story'])
            self.assertGreaterEqual(len(story.split()),60);self.assertLessEqual(len(story.split()),90)
            for fragment in ('I ','removal requests','30 days'):self.assertIn(fragment,story)
            self.assertNotIn('free',story)
            self.assertEqual(item['copy']['labels'],[])
            self.assertEqual(f.lint_items([item],self.p,False)[1],[])
            self.assertIn('story paragraph:',item['prompt']);self.assertNotIn('incoming bubble',item['prompt'])
        self.assertIn("I wasn't careless, I was listed",self.item('C08',fmt='story_note')['prompt'])
        move=self.item('C05',fmt='character_text')
        self.assertNotIn('free',move['copy']['sub'])
        for text in ('cardboard','brass keys','unfamiliar caller','no readable address'):self.assertIn(text,move['prompt'])

    def test_13_aliases_resolve_legacy_parent_and_cli(self):
        item=self.item('C08',{'persona':'grandma_74','emotion':'shaken but relieved'},'character_text')
        self.assertEqual(item['emotion'],'shaken_but_relieved')
        old=copy.deepcopy(item);old['effective_snapshot']['emotion']='shaken but relieved'
        self.assertEqual(co.parent_snapshot(self.p,old)['emotion'],'shaken_but_relieved')
        self.assertTrue(all(re.fullmatch(r'[a-z][a-z0-9_]*',x) for x in self.p['emotions']))
        self.assertEqual(self.p['emotion_aliases']['ashamed but composed'],'ashamed_but_composed')

    def test_small_global_cache_blocks_ancestor_repeat_and_cross_prefix_is_allowed(self):
        self.assertEqual(self.cli('plan','--concept','C01','--n','1').returncode,0)
        parent=self.batch()['items'][0]
        self.assertEqual(self.cli('iterate','--from',parent['id'],'--change','style=editorial').returncode,0)
        child=self.batch()['items'][0]
        count=len(list(self.out.glob('*/batch.json')))
        result=self.cli('iterate','--from',child['id'],'--change','style=iphone_ugc')
        self.assertEqual(result.returncode,3);self.assertIn(parent['id'],result.stderr)
        self.assertEqual(len(list(self.out.glob('*/batch.json'))),count)
        result=self.cli('plan','--concept','C01','--n','1')
        self.assertEqual(result.returncode,3);self.assertIn(parent['id'],result.stderr)
        self.assertEqual(self.cli('plan','--concept','C01','--n','1','--prefix','OTHER').returncode,0)

    def test_small_show_prefers_kind_and_legacy_reroll_bool_survives(self):
        self.assertEqual(self.cli('plan','--spread','--angle','data_brokers','--format','character_text','--ratios','1:1','--n','8').returncode,0)
        batch=self.batch();varied=[i for i in batch['items'] if i['reroll'] and i['kind']=='variation']
        self.assertTrue(varied)
        shown=self.cli('show','--batch',str(sorted(self.out.glob('*/batch.json'))[-1].parent))
        self.assertEqual(shown.returncode,0)
        self.assertNotIn('(re-roll)',shown.stdout);self.assertIn('variation',shown.stdout)

    def test_rehearsal_trio_pairs_share_execution(self):
        for cid,people in [('C01',('woman_55','grandpa_68')),('C02',(None,)),('C10',(None,))]:
            for person in people:
                c=next(c for c in self.p['concepts'] if c['id']==cid)
                change={'persona':person} if person else {}
                with contextlib.redirect_stderr(io.StringIO()):slots=co.concept_slots(self.p,c,2,'hook',['1:1'],change)
                items=f.plan_items(self.p,slots,1,'AIF',False,None,c['awareness'])
                self.assertEqual(len(items),2)
                self.assertEqual(co.attribution_flags(*items),[])
                self.assertEqual(co.conflict_flags(self.p,items[0]),[])
                if cid=='C01':self.assertIn('phone at the ear',items[0]['prompt'])
                if cid=='C02':self.assertLessEqual(len(items[1]['hook'].split()),10)
                if cid=='C10':self.assertIn('Removal requested',items[0]['prompt'])  # Fix2: content label survives omit


if __name__=='__main__':unittest.main()
