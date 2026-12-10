"""L11 behavioral evidence. All images are synthetic test PNGs, never generated.

Max evidence in this module is a test fixture isolated in TemporaryDirectory.
"""
from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from datetime import date
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from factory import factory as F
from core import read_json, write_json, load_registry
from prompt_builder import load_presets
from provider_request import file_sha, digest
import provider_request as G
import comparisons as C
import comparisons_policy as P
import comparison_render as R
import comparison_qa as Q
import static_edit_pixels as PX

ROOT=Path(__file__).resolve().parents[1]
SPEC=dict(pair='diy_kitchen_table',angle='data_brokers',labels='none',headline='H013',cta='Check your email free.')
EVIDENCE='Max: TEST ONLY прочитал точный промпт и состав сцен'
SEEN='TEST ONLY: слева человек занят бумагами, справа отдыхает; сравнение способов, без гарантии результата'


def pixels(size=(400,500),duplicate=False):
    w,h=size
    return w,h,bytearray().join(bytes((90,130,170,255))*(w//2)+bytes((90,130,170,255) if duplicate else (220,190,150,255))*(w-w//2) for _ in range(h))


def paint(image,box,colour):
    w,h,p=image; x,y,bw,bh=box
    for yy in range(y,y+bh):p[(yy*w+x)*4:(yy*w+x+bw)*4]=bytes(colour)*bw


def rasterizer(item,plate,final,mask,doc):
    image=PX.read(plate); w,h=image[:2]; ink=(w,h,bytearray(bytes((0,0,0,255))*(w*h)))
    geo=R.layout(item); measured=[]
    for role in geo['roles']:
        box=role['box']; x,y,bw,bh=box; paint(image,box,(255,255,255,255))
        glyph=[x+3,y+3,bw-6,min(bh-6,25)]
        # Striped simulated glyph ink; OCR transport is separately injected.
        for xx in range(glyph[0],glyph[0]+glyph[2]-2,6):
            paint(image,[xx,glyph[1],3,glyph[3]],(17,17,17,255));paint(ink,[xx,glyph[1],3,glyph[3]],(255,255,255,255))
        measured.append(dict(role=role['role'],text=role['text'],box=glyph,panel_box=([0,0,w,round(300*w/1080)] if role['role']=='headline' else box),lines=[glyph],font_family='Geist',font_px=(74 if role['role']=='headline' else R.ROLE_FONT_PX)*w/1080,overflow=False))
    paint(image,geo['divider'],(255,255,255,255)); PX.write(final,image);PX.write(mask,ink)
    return dict(roles=measured,fonts_loaded=True,headline_fits=True,divider=geo['divider'],photo=geo['photo'])


def ocr_fixture(item,extra=False,swapped=False,plate_text=False,unavailable=False):
    geo=R.layout(item)
    def engine(path):
        if unavailable:return None
        w,h=PX.read(path)[:2]; stem=path.name.split('.')[0]; lines=[]
        if stem==item['id']:
            chosen=geo['roles']
        elif stem=='plate':
            chosen=[dict(role='extra',text='BONUS',box=[2,2,20,20])] if plate_text else []
        else:
            chosen=[dict(r,box=[2,2,w-4,h-4]) for r in geo['roles'] if r['role']==stem]
        for row in chosen:
            text=row['text']; box=row['box']
            if swapped and row['role'] in ('left_label','right_label'):
                text=next(r['text'] for r in geo['roles'] if r['role'] in ('left_label','right_label') and r['role']!=row['role'])
            tokens=text.split(); unit=max(1,(box[2]-4)/max(1,len(tokens)))
            words=[dict(text=t,bbox=[box[0]+i*unit,box[1]+2,unit-1,min(20,box[3]-4)]) for i,t in enumerate(tokens)]
            lines.append(dict(text=text,words=words))
        if extra and stem in (item['id'],'outside'):lines.append(dict(text='BONUS',words=[dict(text='BONUS',bbox=[1,1,30,12])]))
        return dict(schema='windows.ocr-geometry/v1',width=w,height=h,lines=lines)
    return engine


def fixture_attempts(path,engine):
    return [dict(variant=name,ocr_lines=[r['text'] for r in engine(path)['lines']],raw_ocr=engine(path),error=None) for name,_ in Q.VARIANTS]


def simulated_certificate(bdir,item):
    """Fixture only for downstream human/SHA gate tests, never a live QA result."""
    folder=bdir/'comparison'/item['id'];e=read_json(folder/'render.json');q=read_json(folder/'qa.json')
    e['injected']=False;q.update(injected=False,status='PASS');q['render_sha256']=digest(e)
    write_json(folder/'render.json',e);write_json(folder/'qa.json',q)


class Comparison(unittest.TestCase):
    def setUp(self):
        scratch=ROOT/'.test-tmp';scratch.mkdir(exist_ok=True)
        tmp=tempfile.TemporaryDirectory(dir=scratch);self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name);self.out=self.root/'out';self.state=self.root/'state';self.p=load_presets()
        self.enterContext(patch.dict(os.environ,FACTORY_UNATTENDED='0',FACTORY_CODEX_BIN='__disabled__',VIF_HF_CLI='__disabled__'))
        self.enterContext(patch.dict(R.RATIOS,{'4:5':(400,500),'9:16':(360,640)}))

    def cli(self,*args):
        out,err=io.StringIO(),io.StringIO()
        with redirect_stdout(out),redirect_stderr(err):code=F.main([*args,'--out',str(self.out),'--state',str(self.state)])
        return code,out.getvalue(),err.getvalue()

    def plan(self,**changes):return C.plan(self.p,dict(SPEC,**changes),self.out,self.state)

    def reviewed(self,**changes):
        batch=self.plan(**changes);bdir=self.out/batch['batch_id']
        self.assertEqual(self.cli('comparison','review','--batch',str(bdir),'--reviewer','Max','--evidence',EVIDENCE)[0],0)
        return bdir,read_json(bdir/'batch.json')

    def delivered(self,bdir,batch,duplicate=False):
        from factory.tests.test_brief38 import Base
        Base.delivered(self,bdir,batch)
        import jobs as J
        journal=J.load_jobs(bdir,batch); rows=read_json(bdir/'results.json');registry=load_registry(self.state)
        for item,row in zip(batch['items'],rows):
            path=bdir/'img'/(item['id']+'.png');PX.write(path,pixels(R.RATIOS[item['ratio']],duplicate))
            sha=file_sha(path);row['native_sha256']=sha;journal['jobs'][str(item['index'])]['native_sha256']=sha
            registry['items'][item['id']]['artifact_binding']['sha256']=sha
            registry['items'][item['id']].update(native_sha256=sha,native_path=row['native_path'])
            registry['items'][item['id']]['url']=row['url']
        J.save_jobs(bdir,journal,set(range(len(batch['items']))));write_json(bdir/'results.json',rows);write_json(self.state/'registry.json',registry)

    def rendered(self,duplicate=False,**changes):
        bdir,batch=self.reviewed(**changes);self.delivered(bdir,batch,duplicate)
        R.render_batch(bdir,self.state,rasterizer)
        return bdir,batch['items'][0]

    def green(self,**changes):
        bdir,item=self.rendered(**changes);got=Q.qa_batch(bdir,ocr_fixture(item))[item['id']]
        self.assertEqual(got['status'],'UNVERIFIED',got)
        self.assertTrue(got['injected'])
        self.assertTrue(all(v['status']=='PASS' for k,v in got['checks'].items() if k!='continuity'),got)
        simulated_certificate(bdir,item)
        return bdir,item

    def opened_labels(self,key):
        cat=C.catalogue();cat['max_decisions']['labels:'+key]=date.today().strftime('%d.%m.%Y')+' Max: TEST exact label pair'
        self.enterContext(patch.object(C,'catalogue',return_value=cat));return cat

    def full(self):
        row=C.resolve_pair('diy_kitchen_table');source=C.source_context(self.p,'data_brokers')
        return dict(SPEC,product='PersProtect',benefit=source['benefit'],audience='self_privacy',logic='method',direction='process',
                    left=row['left'],right=row['right'],placement='as_scene',references='none',constraints=['none'],concepts=1)

    def test_l11_1_comparable_methods(self):
        got=C.plan(self.p,SPEC,self.out,self.state,False)
        self.assertEqual(got['items'][0]['effective_snapshot']['comparison']['pair']['logic'],'method')
        with self.assertRaises(ValueError):self.plan(angle='leaks')

    def test_l11_2_before_after_continuity(self):
        got=C.plan(self.p,dict(pair='directory_line',labels='none'),self.out,self.state,False)
        self.assertIn('hands, directory, page',got['items'][0]['prompt'])
        changed=deepcopy(got['items'][0]);changed['effective_snapshot']['comparison']['pair']['right']['subject']='a different person'
        self.assertTrue(C.flags(self.p,changed))

    def test_l11_3_one_unanswered_question(self):
        got=C.interview(self.p,dict(product='PersProtect',angle='data_brokers'),self.state)
        self.assertEqual(got['question']['step'],2)
        self.assertNotIn('prompts',got)

    def test_l11_4_context_examples_shortage(self):
        got=C.interview(self.p,{},self.state)
        self.assertGreaterEqual(len(got['question']['examples']),3)
        self.assertEqual(got['reminder'],C.REMINDER)
        full=self.full();full.pop('labels')
        smaller=C.interview(self.p,full,self.state);self.assertTrue(smaller['shortage'])

    def test_l11_5_memory_many_answers(self):
        got=C.interview(self.p,dict(product='PersProtect',angle='data_brokers',audience='parent_help',headline='none',cta='none'),self.state)
        self.assertEqual([got['answers'][k] for k in ('audience','headline','cta')],['parent_help','none','none'])
        self.assertEqual(got['question']['step'],3)

    def test_l11_6_choose_proposed(self):
        got=C.interview(self.p,{'choose':'выбери сам'},self.state)
        self.assertEqual(got['proposed'][0]['status'],'proposed')
        self.assertTrue(got['proposed'][0]['reason']);self.assertIsNone(got['review'])

    def test_l11_7_dependency_change(self):
        prior=C.interview(self.p,self.full(),self.state)
        got=C.interview(self.p,{'logic':'before_after'},self.state,prior)
        self.assertNotIn('left',got['answers']);self.assertNotIn('prompts',got)
        self.assertIsNone(got['review'])
        with self.assertRaises(ValueError):C.interview(self.p,{'product':'Imaginary'},self.state,prior)

    def test_l11_8_no_early_final(self):
        got=C.interview(self.p,self.full(),self.state)
        self.assertTrue(got['complete']);self.assertEqual(len(got['prompts']),1)
        ready=self.full();ready.pop('pair');self.assertTrue(C.interview(self.p,ready,self.state)['complete'])
        bad=self.full();bad['left']='сложно';bad.pop('pair');self.assertNotIn('prompts',C.interview(self.p,bad,self.state))

    def test_l11_9_fourteen_fields_none_not_missing(self):
        got=C.plan(self.p,SPEC,self.out,self.state,False)
        self.assertEqual(set(got['comparison_plan']['brief']),set(C.FIELDS))
        full=self.full();full.pop('cta');self.assertEqual(C.interview(self.p,full,self.state)['question']['step'],9)

    def test_l11_10_grounded_product(self):
        got=C.source_context(self.p,'data_brokers')
        self.assertEqual(got['benefit'],self.p['angles']['data_brokers']['promise'])
        self.assertTrue(got['dossier_sha256'])
        with self.assertRaises(ValueError):self.plan(benefit='Guaranteed deletion')

    def test_l11_11_audience_no_sensitive(self):
        got=C.examples(self.p,1,{'angle':'data_brokers'},self.state)
        self.assertEqual({r['audience'] for r in got},set(C.AUDIENCES))
        for audience in ('depressed','бедные','religion'):
            with self.assertRaises(ValueError):self.plan(audience=audience)

    def test_l11_12_strategy_not_scene(self):
        got=C.interview(self.p,dict(product='PersProtect',angle='data_brokers',audience='self_privacy',logic='method'),self.state)
        self.assertEqual(got['question']['step'],4)
        with self.assertRaises(ValueError):self.plan(logic='best_service')

    def test_l11_13_person_invariants(self):
        got=C.resolve_pair('two_ways_same_chore')
        self.assertIn('man',got['same']);self.assertTrue(any('posture' in x for x in got['changed']))
        altered=deepcopy(got);altered['same']=[];self.assertIn('continuity:same',P.validate_pair(altered,False))

    def test_l11_14_environment_changes_both_sides(self):
        got=C.resolve_pair('directory_line')
        self.assertEqual(got['group'],'environment')
        self.assertNotEqual(got['left']['action'],got['right']['action'])

    def test_l11_15_process_literal_actions(self):
        got=C.resolve_pair('card_on_the_call')
        self.assertIn('phone',got['left']['action']);self.assertIn('arms folded',got['right']['action'])
        changed=deepcopy(got);changed['right']['action']='all gone';self.assertTrue(P.validate_pair(changed,False))

    def test_l11_16_screen_no_invented_ui(self):
        got=C.plan(self.p,dict(pair='listing_row_requested',labels='none'),self.out,self.state,False)
        self.assertIn('abstract grey',got['items'][0]['prompt'])
        with self.assertRaises(ValueError):self.plan(placement='exact_ui')

    def test_l11_17_six_fields_both_scenes(self):
        got=C.resolve_pair('diy_kitchen_table')
        self.assertEqual(set(got['left']),set(P.SCENE_FIELDS))
        for side in ('left','right'):
            for field in P.SCENE_FIELDS:
                bad=deepcopy(got);del bad[side][field];self.assertIn('scene_fields:'+side,P.validate_pair(bad,False))

    def test_l11_18_vague_three_ready_pairs(self):
        got=C.interview(self.p,{'angle':'data_brokers','left':'раньше сложно','right':'теперь спокойно'},self.state)
        self.assertEqual(len(got['proposals']),3);self.assertNotIn('question',got)
        self.assertEqual(len({r['pair'] for r in got['proposals']}),3)

    def test_l11_19_product_placement(self):
        got=C.plan(self.p,dict(SPEC,placement='as_scene'),self.out,self.state,False)
        self.assertEqual(got['comparison_plan']['brief']['placement'],'as_scene')
        with self.assertRaises(ValueError):self.plan(placement='service packaging')

    def test_l11_20_reference_fallback(self):
        got=C.plan(self.p,SPEC,self.out,self.state,False)
        self.assertEqual(got['comparison_plan']['brief']['references'],'none')
        with self.assertRaises(ValueError):self.plan(references=[{'file':'fake.png','sha256':'fake'}])

    def test_l11_21_exact_labels_need_decision(self):
        got=C.label_fragments()
        self.assertEqual(got,{})
        with self.assertRaisesRegex(ValueError,'label_pair_needs_max_decision'):self.plan(labels='old_new_way')
        self.opened_labels('old_new_way');self.assertIn('Old Way',C.label_fragments())
        self.assertEqual(self.plan(labels='old_new_way')['items'][0]['copy']['labels'],['Old Way','New Way'])

    def test_l11_22_them_us_explicit(self):
        self.opened_labels('them_us')
        got=C.plan(self.p,dict(SPEC,labels='them_us',labels_explicit=True),self.out,self.state,False)
        self.assertEqual(got['items'][0]['copy']['labels'],['Them','Us'])
        with self.assertRaises(ValueError):self.plan(labels='them_us')

    def test_l11_23_headline_none_is_final(self):
        got=C.plan(self.p,dict(SPEC,headline='none'),self.out,self.state,False)
        self.assertEqual(got['items'][0]['copy']['hook'],'')
        with self.assertRaises(ValueError):self.plan(headline='Invented title')

    def test_l11_24_cta_none_has_no_button(self):
        got=R.layout(C.plan(self.p,dict(SPEC,cta='none'),self.out,self.state,False)['items'][0])
        self.assertNotIn('cta',[r['role'] for r in got['roles']])
        with self.assertRaises(ValueError):self.plan(cta='Buy now!')

    def test_l11_25_constraints_reach_both_sides(self):
        got=C.plan(self.p,dict(SPEC,pair='envelopes_by_hand',constraints=['calm_light']),self.out,self.state,False)
        self.assertIn('soft daylight',got['items'][0]['prompt'])
        with self.assertRaises(ValueError):self.plan(constraints=['no_face'])

    def test_l11_26_concepts_and_ratios(self):
        got=C.plan(self.p,dict(SPEC,ratios='4:5,9:16'),self.out,self.state)
        self.assertEqual(len({i['concept'] for i in got['items']}),1)
        self.assertEqual(len(got['items']),2)
        for n in (0,4):
            with self.assertRaises(ValueError):self.plan(concepts=n)

    def test_l11_27_distinct_concepts(self):
        got=C.plan(self.p,dict(SPEC,pair='diy_kitchen_table,envelopes_by_hand,two_ways_same_chore',concepts=3),self.out,self.state,False)
        self.assertEqual(len(got['items']),3)
        with self.assertRaisesRegex(ValueError,'concepts_not_distinct'):self.plan(pair='diy_kitchen_table,diy_kitchen_table',concepts=2)

    def test_l11_28_prompts_only_real_parser(self):
        path=self.root/'answers.json';write_json(path,self.full())
        got=C.interview(self.p,self.full(),self.state)
        code,out,err=self.cli('comparison','interview','--file',str(path),'--prompts-only')
        self.assertEqual(out.strip(),'\n\n'.join(got['prompts']));self.assertEqual(code,0,err)

    def test_l11_29_extra_copy_fails_ocr(self):
        bdir,item=self.rendered()
        got=Q.qa_batch(bdir,ocr_fixture(item,extra=True))
        self.assertEqual(got[item['id']]['status'],'FAIL')
        with self.assertRaises(ValueError):Q.blind(bdir,item['id'],'Max',SEEN,'yes')

    def test_l11_30_geometry_real_safe_area(self):
        item=C.plan(self.p,SPEC,self.out,self.state,False)['items'][0];geo=R.layout(item)
        got=Q.geometry(item,geo)
        self.assertEqual(got['crop'][0],.04*400)
        geo['roles'][0]['box'][0]=0;self.assertEqual(Q.geometry(item,geo)['status'],'FAIL')
        geo=R.layout(item);geo['actions'][0][0]=0;self.assertEqual(Q.geometry(item,geo)['status'],'FAIL')

    def test_l11_31_native_separate_prompt(self):
        got=C.plan(self.p,dict(SPEC,ratios='4:5,9:16'),self.out,self.state,False)
        self.assertTrue(got['items'][1]['prompt'].startswith('Aspect ratio: 9:16 portrait.'))
        self.assertNotEqual(got['items'][0]['prompt'],got['items'][1]['prompt'])
        with self.assertRaises(ValueError):self.plan(ratios='1:1')

    def test_l11_32_section_order(self):
        got=C.render(self.p,C.plan(self.p,SPEC,self.out,self.state,False)['items'][0]['effective_snapshot'])
        self.assertEqual([block.splitlines()[0] for block in got.split('\n\n')][1:],['AD FORMAT','CORE VISUAL IDEA','COMPOSITION','LEFT SIDE','RIGHT SIDE','CONTINUITY','CAMERA AND LIGHTING','NO TEXT','DESIGN','HARD CONSTRAINTS'])
        self.assertIn('reading a paperback held open',got)

    def test_l11_33_realism_critic_rubric(self):
        bdir,item=self.rendered()
        got=Q.critic(bdir,item['id'],lambda prompt,images:{k:'test observation' for k in Q.RUBRIC})
        self.assertTrue(got['advisory_only']);self.assertIn('reflections',got['observations'])
        self.assertIsNone(load_registry(self.state)['items'][item['id']]['verdict'])
        with self.assertRaises(ValueError):Q.critic(bdir,item['id'],lambda *_:{'verdict':'approve'})

    def test_l11_34_metaphors_blocked(self):
        row=C.resolve_pair('diy_kitchen_table');row['left']['action']='personal data dissolves into floating icons'
        got=P.validate_pair(row,False)
        self.assertIn('scene_policy:left.action',got)

    def test_l11_35_fear_and_result_policy(self):
        row=C.resolve_pair('diy_kitchen_table');row['left']['state']='panic and tears'
        got=P.validate_pair(row,False)
        self.assertIn('scene_policy:left.state',got)
        for sid in ('dinner_table_phone','nightstand_phone'):
            with self.assertRaises(ValueError):C.resolve_pair(sid)

    def test_l11_36_unrequested_props_blocked(self):
        row=C.resolve_pair('diy_kitchen_table');row['right']['details']='competitor brand logo, statistics, testimonial'
        got=P.validate_pair(row,False)
        self.assertIn('scene_policy:right.details',got)
        self.assertEqual(P.validate_catalogue(C.catalogue()),[])

    def test_l11_37_blind_human_required(self):
        bdir,item=self.green();got=Q.blind(bdir,item['id'],'Max',SEEN,'no')
        self.assertEqual(got['understood'],'no')
        with self.assertRaises(ValueError):Q.gate(item,bdir)
        Q.blind(bdir,item['id'],'Max',SEEN,'yes');self.assertTrue(Q.gate(item,bdir))
        with self.assertRaises(ValueError):Q.blind(bdir,item['id'],'Codex',SEEN,'yes')

    def test_l11_38_actual_ink_mobile_height_and_contrast(self):
        bdir,item=self.green();got=Q.qa_one(item,bdir,ocr_fixture(item))
        self.assertGreaterEqual(got['checks']['headline_letters']['mobile_px'],16)
        self.assertGreaterEqual(got['checks']['headline_letters']['contrast_p10'],4.5)
        image=pixels();mask=(400,500,bytearray(bytes((0,0,0,255))*400*500));paint(mask,[80,20,200,4],(255,255,255,255))
        self.assertNotEqual(Q.letter_metrics(image,mask,[75,15,250,50],'headline',16,4.5)['status'],'PASS')

    def test_l11_39_plate_reuse_and_recheck(self):
        bdir,item=self.green();Q.blind(bdir,item['id'],'Max',SEEN,'yes')
        code,_,err=self.cli('verdict','--batch',str(bdir),'--id',item['id'],'--v','approve','--reviewer','Max','--reason',SEEN)
        self.assertEqual(code,0,err)
        got=C.plan(self.p,dict(SPEC,plate=item['id'],headline='none'),self.out,self.state)
        self.assertEqual(got['items'][0]['comparison_plate']['id'],item['id'])
        self.assertNotIn('request_review',got['items'][0])
        with self.assertRaises(ValueError):self.plan(plate=item['id'],visual='illustration')
        import static_edit
        with self.assertRaisesRegex(ValueError,'L11.39 partial'):static_edit.plan(item['id'],{},self.out,self.state)

    def test_l11_40_example_adaptation_registry(self):
        got=C.catalogue()
        self.assertIn('Unavailable',got['examples']['packaging'])
        self.assertIn('no apple metaphor',got['examples']['objects'])

    def test_l11_41_bedroom_time_change_explicit(self):
        got=C.catalogue()
        self.assertIn('night/day',got['examples']['bedroom'])
        with self.assertRaises(ValueError):C.resolve_pair('nightstand_phone')

    def test_l11_42_attention_adapted_to_adults(self):
        got=C.resolve_pair('helping_parent')
        self.assertIn('photos on a phone',got['right']['action'])
        self.assertIn('both women',got['same'])

    def test_l11_43_office_actions_no_bubbles(self):
        got=C.plan(self.p,dict(SPEC,pair='two_ways_same_chore'),self.out,self.state,False)
        self.assertIn('leaning back in the chair',got['items'][0]['prompt'])
        self.assertNotIn('bubble',got['items'][0]['prompt'])

    def test_l11_44_illustration_explicit_deviation(self):
        got=C.plan(self.p,SPEC,self.out,self.state,False)
        self.assertFalse(got['comparison_plan']['deviations'])
        with self.assertRaises(ValueError):self.plan(visual='illustration')

    def test_l11_45_one_second_protocol(self):
        bdir,item=self.green();got=Q.blind(bdir,item['id'],'Max',SEEN,'yes')
        self.assertIn('one second before reading the brief',got['protocol'])
        self.assertEqual(got['media_sha256'],file_sha(bdir/'img'/(item['id']+'.png')))

    def test_full_offline_parser_flow(self):
        path=self.root/'answers.json';saved=self.root/'interview.json';write_json(path,self.full())
        self.assertEqual(self.cli('comparison','interview','--file',str(path),'--save',str(saved))[0],0)
        code,out,err=self.cli('comparison','plan','--file',str(saved));self.assertEqual(code,0,err)
        batch=json.loads(out);bdir=self.out/batch['batch_id']
        self.assertEqual(self.cli('comparison','review','--batch',str(bdir),'--reviewer','Max','--evidence',EVIDENCE)[0],0)
        from executors import chatgpt_codex as E
        def fake_run(exe,folder,item,aid,timeout,prepared):
            current=read_json(folder/'batch.json')
            G.validate(item['model'],['--prompt',item['prompt'],'--aspect_ratio',item['ratio']],
                       dict(job_type=item['model'],params=[dict(name=n) for n in ('prompt','aspect_ratio')]),current,item,folder)
            target=folder/'img'/(item['id']+'.png');PX.write(target,pixels(R.RATIOS[item['ratio']]))
            return 'completed',dict(native_path=target.relative_to(folder).as_posix(),native_sha256=file_sha(target),native_size=list(R.RATIOS[item['ratio']]))
        with patch.object(E,'binary',return_value='FAKE'),patch.object(E,'availability',return_value={'available':True}),patch.object(E,'run_item',side_effect=fake_run):
            code,out,err=self.cli('gen','--batch',str(bdir),'--confirm-images','1');self.assertEqual(code,0,out+err)
        self.assertEqual(self.cli('ingest','--batch',str(bdir),'--no-download')[0],0)
        real_render=R.render_batch
        with patch.object(R,'render_batch',side_effect=lambda b,s:real_render(b,s,rasterizer)):
            code,out,err=self.cli('comparison','render','--batch',str(bdir));self.assertEqual(code,0,err)
        item=read_json(bdir/'batch.json')['items'][0];real_qa=Q.qa_batch
        with patch.object(Q,'qa_batch',side_effect=lambda b:real_qa(b,ocr_fixture(item))):
            code,out,err=self.cli('comparison','qa','--batch',str(bdir));self.assertEqual(code,3,out+err)
        simulated_certificate(bdir,item)
        denied=self.cli('verdict','--batch',str(bdir),'--id',item['id'],'--v','approve','--reviewer','Max','--reason',SEEN)
        self.assertNotEqual(denied[0],0)
        self.assertEqual(self.cli('comparison','blind','--batch',str(bdir),'--id',item['id'],'--reviewer','Max','--seen',SEEN,'--understood','yes')[0],0)
        self.assertEqual(self.cli('verdict','--batch',str(bdir),'--id',item['id'],'--v','approve','--reviewer','Max','--reason',SEEN)[0],0)
        code,out,err=self.cli('export','--batch',str(bdir));self.assertEqual(code,0,out+err)
        self.assertEqual(self.cli('comparison','album','--batch',str(bdir))[0],0)

    def test_fail_closed_ocr_plate_duplicate_swapped_and_stale(self):
        self.opened_labels('old_new_way')
        bdir,item=self.rendered(labels='old_new_way')
        for opts in ({'swapped':True},{'plate_text':True},{'unavailable':True}):
            q=Q.qa_batch(bdir,ocr_fixture(item,**opts))[item['id']]
            self.assertNotEqual(q['status'],'PASS',opts)
        bdir,item=self.rendered(duplicate=True)
        self.assertEqual(Q.qa_batch(bdir,ocr_fixture(item))[item['id']]['checks']['difference']['status'],'FAIL')
        bdir,item=self.green();Q.blind(bdir,item['id'],'Max',SEEN,'yes')
        path=bdir/'img'/(item['id']+'.png');PX.write(path,pixels(duplicate=True))
        with self.assertRaises(ValueError):Q.gate(item,bdir)

    def test_direct_executor_tampering_and_review_registry(self):
        bdir,batch=self.reviewed();item=batch['items'][0]
        schema=dict(job_type=item['model'],params=[dict(name=n) for n in ('prompt','aspect_ratio')])
        args=['--prompt',item['prompt'],'--aspect_ratio',item['ratio']]
        self.assertTrue(G.validate(item['model'],args,schema,batch,item,bdir))
        mutations=[lambda i:i.update(prompt=i['prompt']+' EXTRA'),lambda i:i.update(ratio='9:16'),
                   lambda i:i['copy'].update(cta='BONUS'),lambda i:i['effective_snapshot']['comparison']['pair']['left'].update(action='different scene'),
                   lambda i:i.pop('request_review'),lambda i:i['request_review'].update(evidence='forged exact request')]
        for mutate in mutations:
            altered=deepcopy(batch);mutate(altered['items'][0]);write_json(bdir/'batch.json',altered)
            with self.assertRaises(ValueError):G.validate(item['model'],args,schema,altered,altered['items'][0],bdir)
        write_json(bdir/'batch.json',batch);write_json(self.state/'prompt-reviews.json',[])
        with self.assertRaises(ValueError):C.verify_batch(batch,self.state)

    def test_dated_decisions_and_frozen_catalogue(self):
        cat=C.catalogue()
        for value in ('Max: allow','31.02.2026 Max: allow labels','01.01.2999 Max: allow labels'):
            cat['max_decisions']['labels:old_new_way']=value;self.assertFalse(P.decision(cat,'labels:old_new_way'))
        for row in cat['pairs']:
            bad=deepcopy(cat);next(r for r in bad['pairs'] if r['id']==row['id'])['right']['action']='quietly sitting'
            self.assertTrue(P.validate_catalogue(bad))
        code,out,err=self.cli('comparison','freeze','--check');self.assertEqual(code,0,err)

    def test_custom_scene_review_and_hash(self):
        row=C.resolve_pair('envelopes_by_hand');row['id']='custom_hands'
        C.draft(row,self.state)
        with self.assertRaises(ValueError):C.resolve_pair('custom_hands',self.state)
        C.approve('custom_hands',self.state,'Max',EVIDENCE)
        batch=self.plan(pair='custom_hands');self.assertEqual(batch['items'][0]['effective_snapshot']['comparison']['pair'],row)
        path=self.state/'comparison-drafts.json';rows=read_json(path);rows[0]['pair']['right']['action']='holding a bowl';write_json(path,rows)
        with self.assertRaises(ValueError):C.resolve_pair('custom_hands',self.state)

    def test_catalogue_failure_does_not_change_other_copy_routes(self):
        from copy_bank import fragments
        bank=fragments(self.p);bad=C.catalogue();bad['pairs'][0]['right']['action']='changed'
        with patch.object(C,'catalogue',return_value=bad):
            self.assertEqual(fragments(self.p),bank)
            with self.assertRaises(ValueError):self.plan()

    def test_dry_plan_writes_nothing_and_glyphs_stay_native(self):
        C.plan(self.p,SPEC,self.out,self.state,False)
        self.assertFalse(self.out.exists());self.assertFalse(self.state.exists())
        item=C.plan(self.p,SPEC,self.out,self.state,False)['items'][0]
        plate=self.root/'native.png';PX.write(plate,pixels((800,1000)))
        doc=R.html_document(item,plate)
        self.assertIn('width:400px;height:500px',doc)
        self.assertNotIn('Arial',doc)
        self.assertIn('document.fonts.check',doc)
        self.assertEqual(R.layout(item,(800,1000))['safe'][0],32)

    def test_generated_mask_no_action_hidden(self):
        item=C.plan(self.p,dict(SPEC,route='generated'),self.out,self.state,False)['items'][0];item['id']='AIF_001_v1_4x5'
        folder=self.root/'mask';folder.mkdir();final=folder/(item['id']+'.png');PX.write(final,pixels())
        path,valid=Q.generated_mask(item,final,folder,ocr_fixture(item));self.assertTrue(valid);self.assertNotEqual(file_sha(path),file_sha(final))
        engine=ocr_fixture(item)
        def over_action(path):
            raw=engine(path);raw['lines'][0]['words'][0]['bbox']=[100,200,20,20];return raw
        self.assertFalse(Q.generated_mask(item,final,folder,over_action)[1])

    def test_every_catalogue_pair_final_request_gate(self):
        for row in C.pairs():
            for route in ('overlay','generated'):
                batch=C.plan(self.p,dict(pair=row['id'],labels='none',route=route),self.out,self.state)
                bdir=self.out/batch['batch_id'];C.review_items(bdir,self.state,'Max',EVIDENCE);batch=read_json(bdir/'batch.json');item=batch['items'][0]
                schema=dict(job_type=item['model'],params=[dict(name=n) for n in ('prompt','aspect_ratio')])
                self.assertTrue(G.validate(item['model'],['--prompt',item['prompt'],'--aspect_ratio',item['ratio']],schema,batch,item,bdir),(row['id'],route))

    def test_interview_each_step_and_offered_answer(self):
        previous={}; steps=[]
        for _ in range(15):
            response=C.interview(self.p,{},self.state,previous)
            if response['complete']:break
            self.assertIn('question',response)
            q=response['question'];steps.append(q['step']);self.assertTrue(q['examples'])
            previous=C.interview(self.p,q['examples'][0],self.state,response)
        self.assertTrue(previous['complete']);self.assertEqual(len(set(steps)),len(steps))
        for i,fields in enumerate(C.STEPS):
            answers=self.full()
            for field in fields:answers.pop(field,None)
            if i in (2,3,4):answers.pop('pair',None)
            response=C.interview(self.p,answers,self.state)
            self.assertEqual(response['question']['step'],i+1)

    def test_export_all_verified_cannot_bypass_human_and_stale_checks(self):
        bdir,item=self.green()
        self.assertNotEqual(self.cli('export','--batch',str(bdir),'--all-verified')[0],0)
        Q.blind(bdir,item['id'],'Max',SEEN,'yes')
        self.assertNotEqual(self.cli('export','--batch',str(bdir),'--all-verified')[0],0)
        self.assertEqual(self.cli('verdict','--batch',str(bdir),'--id',item['id'],'--v','approve','--reviewer','Max','--reason',SEEN)[0],0)
        evidence=bdir/'comparison'/item['id']/'headline.png';PX.write(evidence,pixels((10,10)))
        self.assertNotEqual(self.cli('export','--batch',str(bdir),'--all-verified')[0],0)

    def test_generated_review_text_and_sha_masked_view(self):
        self.opened_labels('old_new_way')
        bdir,batch=self.reviewed(route='generated',labels='old_new_way');item=batch['items'][0]
        self.delivered(bdir,batch)
        plate=bdir/'plate-test.png';PX.write(plate,pixels());final=bdir/'img'/(item['id']+'.png')
        rasterizer(item,plate,final,bdir/'test-mask.png','')
        import jobs as J
        journal=J.load_jobs(bdir,batch);registry=load_registry(self.state);rows=read_json(bdir/'results.json');sha=file_sha(final)
        journal['jobs']['0']['native_sha256']=sha;rows[0]['native_sha256']=sha
        rec=registry['items'][item['id']];rec['native_sha256']=sha;rec['artifact_binding']['sha256']=sha
        J.save_jobs(bdir,journal,{0});write_json(bdir/'results.json',rows);write_json(self.state/'registry.json',registry)
        with patch.object(Q,'recognize',side_effect=lambda path,expected,engine=None,unordered=False: Q.reconcile(expected,fixture_attempts(path,ocr_fixture(item)),unordered=unordered)):
            e=R.render_batch(bdir,self.state)[item['id']]
        self.assertEqual(e['media_sha256'],sha);self.assertTrue(e['mask_valid'])
        q=Q.qa_batch(bdir,ocr_fixture(item))[item['id']];self.assertNotEqual(q['status'],'PASS',q)
        with self.assertRaises(ValueError):Q.blind(bdir,item['id'],'Max',SEEN,'yes')
        schema=dict(job_type=item['model'],params=[dict(name=n) for n in ('prompt','aspect_ratio')])
        self.assertTrue(G.validate(item['model'],['--prompt',item['prompt'],'--aspect_ratio',item['ratio']],schema,batch,item,bdir))


def photo_plate(size=(1122,1402)):
    """Two existing 4:5 hero photographs, equal centre crops, like Claude's mockup."""
    rows=read_json(ROOT/'assets/anim_art/registry.json')['items']
    heroes=[r for r in rows if r.get('kind')=='hero' and r.get('ratio')=='4:5'][:2]
    if len(heroes)!=2:raise AssertionError('two real 4:5 hero photos required')
    w,h=size;halves=[]
    for row in heroes:
        source=(ROOT/row['file']).resolve()
        if not source.is_relative_to((ROOT/'assets/anim_art').resolve()):raise AssertionError('photo outside fixture asset root')
        sw,sh,data=PX.read(source);half=bytearray()
        # Scale by height once, then crop each half horizontally. No aspect stretch.
        for y in range(h):
            sy=min(sh-1,int(y*sh/h))
            for x in range(w//2):
                sx=min(sw-1,max(0,int(sw/2+(x-w/4)*sh/h)))
                offset=(sy*sw+sx)*4;half.extend(data[offset:offset+4])
        halves.append(half)
    out=bytearray();stride=w//2*4
    for y in range(h):
        out.extend(halves[0][y*stride:(y+1)*stride]);out.extend(halves[1][y*stride:(y+1)*stride])
    return w,h,out


@unittest.skipUnless(os.environ.get('FACTORY_TEST_COMPARISON_LIVE')=='1','Claude only: real Chromium + Windows OCR on existing photographs')
class LiveComparison(unittest.TestCase):
    setUp=Comparison.setUp
    cli=Comparison.cli
    plan=Comparison.plan
    reviewed=Comparison.reviewed
    delivered=Comparison.delivered

    def fixture(self):
        cat=C.catalogue();cat['max_decisions']['labels:old_new_way']=date.today().strftime('%d.%m.%Y')+' Max: TEST ONLY exact label pair'
        self.enterContext(patch.object(C,'catalogue',return_value=cat))
        self.enterContext(patch.dict(R.RATIOS,{'4:5':(1080,1350),'9:16':(1080,1920)}))

    def check_live(self,bdir):
        import shutil
        results=Q.qa_batch(bdir)
        if any(q['status']!='PASS' for q in results.values()):
            target=ROOT/'test52-results/live-comparison-fix1'/bdir.name
            shutil.copytree(bdir,target,dirs_exist_ok=True)
        self.assertTrue(all(q['status']=='PASS' and not q['injected'] for q in results.values()),
                        {k:{c:v['status'] for c,v in q['checks'].items()} for k,q in results.items()})

    def test_live_photos_both_themes_4x5_and_reused_9x16(self):
        self.fixture()
        photo=photo_plate()
        for theme in ('dark','light'):
            bdir,batch=self.reviewed(labels='old_new_way',theme=theme)
            with patch(__name__+'.pixels',return_value=photo):self.delivered(bdir,batch)
            R.render_batch(bdir,self.state);self.check_live(bdir)
            item=batch['items'][0]
            Q.blind(bdir,item['id'],'Max',SEEN,'yes')
            self.assertEqual(self.cli('verdict','--batch',str(bdir),'--id',item['id'],'--v','approve','--reviewer','Max','--reason',SEEN)[0],0)
            new=self.plan(plate=item['id'],ratios='9:16',labels='old_new_way',theme=theme)
            target=self.out/new['batch_id'];C.review_items(target,self.state,'Max',EVIDENCE)
            R.render_batch(target,self.state);self.check_live(target)
            for folder in (bdir,target):
                manifest=read_json(folder/'batch.json');row=manifest['items'][0];e=read_json(folder/'comparison'/row['id']/'render.json')
                self.assertEqual(PX.read(folder/e['final'])[:2],R.RATIOS[row['ratio']])
                self.assertTrue(e['measured']['fonts_loaded']);self.assertTrue(e['measured']['headline_fits'])
                self.assertEqual({r['role'] for r in e['measured']['roles']},{'headline','left_label','right_label','cta'})

    def test_live_native_9x16_is_a_separate_photo(self):
        self.fixture();bdir,batch=self.reviewed(labels='old_new_way',ratios='9:16')
        photo=photo_plate((1080,1920))
        with patch(__name__+'.pixels',return_value=photo):self.delivered(bdir,batch)
        R.render_batch(bdir,self.state);self.check_live(bdir)
        e=read_json(bdir/'comparison'/batch['items'][0]['id']/'render.json')
        self.assertEqual(e['layout']['photo'],[0,0,1080,1920])


if __name__=='__main__':unittest.main()
