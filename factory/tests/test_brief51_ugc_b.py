"""Lesson 8B: production results and explicit overclaim refusals. Offline only."""
from array import array
from copy import deepcopy
import contextlib
import io
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import unittest
from unittest.mock import patch
import wave

from core import read_json,write_json
from lesson_models import digest,sha
import ugc_images as I
import ugc_pixels as PX
import ugc_story as U
import ugc_refs as R
import ugc_prompts as P
import ugc_timing as T
import ugc_post as POST
import ugc_examples as X
import ugc_continuity as C
import lesson_hypothesis as H
from factory.tests import test_brief51_ugc as fixtures


class Brief51UGCB(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.Brief51UGC(); self.f.setUp(); self.addCleanup(self.f.doCleanups)
        self.root=self.f.root; self.out=self.f.out; self.state=self.f.state

    def card(self,extended=False):
        brief=self.f.brief(models=('seedance_2_0',))
        if extended: brief['scale']['recurring']=True; brief['scale']['full_body']=True
        return U.build_story(brief)

    def image(self,name='image',board=False,bad=False,ratio='2:3',physical=False):
        w,h=(1200,675) if physical else (1200,800) if board else (360,540) if ratio=='2:3' else (360,640)
        boxes=I.layout(w,h,physical) if board or physical else {'one':[0,0,w,h]}
        rows=[bytearray(bytes((245,245,245,255))*w) for _ in range(h)]
        for i,(x,y,r,b) in enumerate(boxes.values()):
            pixel=bytes((40 if bad else 35+i*27,80,130,255))
            for k in range(y,b): rows[k][x*4:r*4]=pixel*(r-x)
        path=self.root/(name+'.png'); path.write_bytes(PX.encode(w,h,[bytes(r) for r in rows])); return path

    def facts(self,file,capture='studio'):
        return dict(sha256=sha(file),facts={k:('phone' if k=='capture' and capture=='phone' else vals[0]) for k,vals in I.FACTS.items()})

    def approve(self,p,assets,iid,file=None,capture='studio',decision_extra=None):
        n=next(n for n in p['nodes'] if n['id']==iid)
        file=file or self.image(iid,board=n['role']=='CHARACTER BOARD',ratio=n.get('ratio','2:3'))
        q=I.qa_asset(n,file,self.facts(file,capture),reader=lambda _:n.get('exact_text',[]))
        self.assertEqual(q['status'],'pass',q)
        qp=self.root/(iid+'-qa.json'); write_json(qp,q)
        decision=dict(reviewer='max',sha256=sha(file),verdict='approved',evidence='test human decision',**(decision_extra or {}))
        return I.import_asset(p,assets,iid,file,qp,decision)

    def wav(self,name,values=None):
        path=self.root/(name+'.wav'); values=values if values is not None else [int(3000*math.sin(i*.13)) for i in range(16000)]
        with wave.open(str(path),'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(array('h',values).tobytes())
        return path

    def asr(self,path,text='Check email.',shift=0):
        return dict(sha256=sha(path),model='offline test recognizer',words=[dict(w=w,s=.1+i*.25+shift,e=.3+i*.25+shift) for i,w in enumerate(text.split())])

    def session(self):
        path=self.wav('assembled')
        copy={'story':['Check','email.']}
        return POST.seal(dict(version=1,video=str(path),sha256=sha(path),duration=1.,script='Check email.',
                              segments=[dict(id='P1',start=0,end=.6,text='Check ',delivery='ON CAMERA',role='body'),
                                        dict(id='P2',start=.6,end=1.,text='email.',delivery='VOICEOVER',role='body')],
                              stage='assembled',music_added=False,history=[],status='partial',
                              copy_approval=dict(reviewer='max',copy=copy,sha256=digest(copy),evidence='fixture source approval')))

    def test_review1_whole_script_is_linted_at_build_and_final_gate(self):
        brief=self.f.brief(); brief['speech']['segments'][0]['text']='We send removal requests to sites that list you. '
        brief['speech']['text']=''.join(s['text'] for s in brief['speech']['segments'])
        with self.assertRaisesRegex(ValueError,'free_removal'):
            U.build_story(brief)
        card=self.card(); self.f.refs(card); pack=U.package(card,self.f.manifest,self.out,self.state)
        item=read_json(Path(pack['clips'][0]['batch']))['items'][0]
        item['ugc_contract']['card']['brief']=brief
        with self.assertRaisesRegex(ValueError,'free_removal'):
            U.validate_item(item)

    def test_review2_approved_collective_customer_experience_is_refused(self):
        for text in ('We tried PersProtect and loved it.','Our family uses PersProtect every day.'):
            with self.subTest(text=text),self.assertRaisesRegex(ValueError,'experience'):
                U.build_story(self.f.approved_speech(self.f.brief(),text))
        self.assertEqual(U.build_story(self.f.brief())['product']['story_status'],'synthetic_demonstrator')

    def test_review3_package_reuses_batch_and_unknown_journal(self):
        card=self.card(); self.f.refs(card)
        first=U.package(card,self.f.manifest,self.out,self.state)
        approved=U.package(card,self.f.manifest,self.out,self.state,self.f.review(first))
        path=Path(approved['clips'][0]['batch'])
        write_json(path.parent/'jobs.json',dict(jobs={'0':dict(status='unknown')}))
        again=U.package(card,self.f.manifest,self.out,self.state,self.f.review(first))
        self.assertEqual([r['batch'] for r in again['clips']],[r['batch'] for r in first['clips']])
        self.assertEqual(read_json(path.parent/'jobs.json')['jobs']['0']['status'],'unknown')
        revised=deepcopy(card['brief']); revised['recording']['broll']=True
        with self.assertRaisesRegex(ValueError,'unknown outcome'):
            U.package(U.build_story(revised),self.f.manifest,self.out,self.state)
        self.f.mutate(lambda m:m['clips']['1']['start_frame'].update(reason='new reviewed reason'))
        with self.assertRaisesRegex(ValueError,'unknown outcome'):
            U.package(card,self.f.manifest,self.out,self.state)
        self.assertGreaterEqual(len(list(Path(first['path']).parent.glob('production-*.json'))),2)

    def test_review4_sentence_boundaries_abbreviation_ellipsis_and_same_delivery(self):
        for left,right,delivery in [('Use the U.S. ','website today.','VOICEOVER'),('Open the ','phone interface.','ON CAMERA')]:
            speech=dict(mode='mixed',text=left+right,segments=[dict(text=left,role='body',delivery='ON CAMERA'),dict(text=right,role='body',delivery=delivery)])
            with self.assertRaises(ValueError): T.split_speech(speech,['kling3_0'])
        text=' '.join(['word']*12)+'… ”'+' '+ ' '.join(['more']*13)+'.'
        # Closing quotes immediately follow punctuation, as in ordinary speech.
        text=text.replace('… ”','…”')
        result=T.split_exact(text)
        self.assertEqual(''.join(result),text)
        self.assertEqual(len(result),2)
        self.assertIsNone(T.boundary_kind('Use Dr. Smith.',8))

    def test_review5_resolved_features_and_ignores_reach_prompt(self):
        card=self.card(); self.f.refs(card,extra=[('look','WARDROBE')])
        def change(m):
            hero=m['assets'][0]; hero['preserve']=['face']; hero['ignore'].append('wardrobe')
            look=m['assets'][2]; look.update(subject='hero',controls={'wardrobe':'blue shirt'},preserve=['wardrobe'])
            for clip in m['clips'].values(): clip.update(references=['hero','ui','look'],extra_reason='separate blue shirt')
        self.f.mutate(change)
        rows=P.packages(card,self.f.manifest)
        self.assertIn('preserve wardrobe',rows[0]['prompt'])
        self.assertNotIn('canonical outfit',rows[0]['prompt'])
        self.assertEqual(rows[0]['input_map']['controls']['hero:wardrobe']['asset'],'look')
        self.f.mutate(lambda m:m['assets'][0].update(preserve=['face','wardrobe'],ignore=[]))
        rows=P.packages(card,self.f.manifest)
        self.assertEqual(next(r for r in rows[0]['input_map']['direct'] if r['asset']=='look')['preserve'],[])

    def test_review6_q7_typed_images_only(self):
        for refs in ({'motion':'clip.mp4','files':[{'type':'audio','path':'voice.wav'}]}, {'files':[{'type':'image','path':'x.mp4','role':'CHARACTER'}]}, {'unexpected':True}):
            b=self.f.brief(); b['references']=refs
            with self.assertRaises(ValueError): U.build_story(b)
        refs={'files':[dict(type='image',path=str(self.root/'face.png'),role='CHARACTER')]}
        self.assertEqual(R.validate_existing(refs),refs)

    def test_review7_omni_has_targeted_constraints_not_blacklist(self):
        card=self.f.card(); self.f.refs(card); rows=P.packages(card,self.f.manifest)
        omni=rows[0]['prompt']
        self.assertIn('No face drift',omni)
        self.assertNotIn('Avoid:',omni)
        self.assertNotIn('negative_prompt',rows[0]['request']['params'])

    def test_review8_windows_bom_json_input(self):
        path=self.root/'bom.json'; path.write_text(json.dumps(self.f.brief()),encoding='utf-8-sig')
        result=U.build_story(read_json(path))
        self.assertEqual(result['status'],'awaiting_references')

    def test_l8_19_quick_real_image_qa_and_human_approval(self):
        p=I.plan(self.card()); a=self.approve(p,{},'hero-quick')
        result=I.coordinate(p,a)
        self.assertIn('hero-quick',result['assets'])
        n=p['nodes'][0]; file=Path(a[n['id']]['file']); q=read_json(Path(a[n['id']]['qa_file']))
        with self.assertRaises(ValueError): I.import_asset(p,{},n['id'],file,a[n['id']]['qa_file'],dict(verdict='approved'))
        self.assertFalse(q['production_approved'])

    def test_l8_20_six_real_panels_and_native_landscape(self):
        p=I.plan(self.card(True)); n=p['nodes'][0]; file=self.image('board',board=True)
        result=I.qa_asset(n,file,self.facts(file),reader=lambda _:[])
        self.assertEqual(len(result['panels']),6)
        self.assertEqual(result['status'],'pass')
        bad=self.image('bad',board=True,bad=True)
        self.assertIn('duplicate_panels',I.qa_asset(n,bad,self.facts(bad),reader=lambda _:[])['blocking'])
        from executors.chatgpt_codex import instruction
        self.assertIn('landscape 3:2',instruction(dict(ratio='3:2',refs=[])))
        from static_ratios import check
        with self.assertRaises(ValueError): check('chatgpt_imagegen','16:9')

    def test_l8_21_crops_are_exact_approved_board_pixels(self):
        p=I.plan(self.card(True)); a=self.approve(p,{},'hero-board')
        result=I.derive(p,a,'hero-face',self.root/'face.png')
        self.assertEqual(Path(result['file']).read_bytes(),PX.crop_bytes(a['hero-board']['file'],result['lineage']['box']))
        a=self.approve(p,a,'hero-face',Path(result['file']))
        with self.assertRaises(ValueError): I.derive(p,{},'hero-face',self.root/'without.png')
        impostor=self.image('impostor')
        with self.assertRaises(ValueError): self.approve(p,a,'hero-face',impostor)

    def test_l8_22_separate_characters_and_unambiguous_parts(self):
        origin=dict(source='own:synthetic',evidence='fixture')
        spec=dict(characters=[dict(id='maya',parts=[1],origin=origin),dict(id='alex',parts=[2],origin=origin)])
        result=I.plan(self.card(),spec)
        self.assertEqual([n['subject'] for n in result['nodes'] if n['role']=='CHARACTER BOARD'],['maya','alex'])
        self.assertEqual(result['assignments']['2']['character'],'alex-face')
        spec['characters'][1]['parts']=[1,2]
        with self.assertRaises(ValueError): I.plan(self.card(),spec)

    def test_l8_23_wardrobe_separate_from_canonical_board(self):
        description='plain blue shirt'
        spec=dict(looks=[dict(id='look2',character='hero',parts=[2],description=description,
                              approval=dict(reviewer='max',sha256=digest(description),evidence='test'))])
        result=I.plan(self.card(True),spec)
        self.assertEqual(next(n for n in result['nodes'] if n['id']=='look2')['depends_on'],['hero-face'])
        self.assertEqual(result['nodes'][0]['prompt'],I.plan(self.card(True))['nodes'][0]['prompt'])
        spec['looks'][0]['character']='someone-else'
        with self.assertRaises(ValueError): I.plan(self.card(True),spec)

    def test_l8_24_product_mode_independent_from_character(self):
        result=I.product_plan(self.card(True)['product'],dict(recurring=True))
        self.assertEqual(result['mode'],'UI')
        with self.assertRaises(ValueError): I.product_plan(dict(name='PersProtect',type='physical',sku='phone'))

    def test_wardrobe_choice_preserves_base_outfit_in_other_parts(self):
        description='plain blue shirt'
        p=I.plan(self.card(),dict(looks=[dict(id='look2',character='hero',parts=[2],description=description,
               approval=dict(reviewer='max',sha256=digest(description),evidence='test specific outfit'))]))
        a=self.approve(p,{},'hero-quick'); a=self.approve(p,a,'ui-first'); a=self.approve(p,a,'look2')
        path=self.root/'looks.json'; I.export_manifest(p,a,path)
        first=R.select(path,p['card']['parts'][0],'seedance_2_0','9:16')
        second=R.select(path,p['card']['parts'][1],'seedance_2_0','9:16')
        self.assertEqual(first['controls']['hero:wardrobe']['asset'],'hero-quick')
        self.assertEqual(second['controls']['hero:wardrobe']['asset'],'look2')
        self.assertIn('wardrobe',second['direct'][0]['ignore'])
        self.assertNotIn('wardrobe',second['direct'][0]['preserve'])

    def test_l8_25_physical_board_plan_does_not_claim_persprotect_hardware(self):
        result=I.physical_reference_plan(dict(name='Fixture',type='physical',sku='A1'),dict(recurring=True))
        self.assertTrue(result['nodes'][0]['qa']['six_views'])
        self.assertIn('exactly six panels',result['nodes'][0]['prompt'])
        file=self.image('physical-board',physical=True)
        qa=I.qa_asset(result['nodes'][0],file,self.facts(file),reader=lambda _:[])
        self.assertEqual(set(qa['panels']),set(I.PRODUCT_VIEWS))
        bad=self.image('physical-duplicates',physical=True,bad=True)
        self.assertIn('duplicate_panels',I.qa_asset(result['nodes'][0],bad,self.facts(bad),reader=lambda _:[])['blocking'])
        excluded=I.physical_reference_plan(self.card()['product'])
        self.assertEqual(excluded['nodes'],[])
        self.assertIn('decided_out',excluded['reason'])

    def test_l8_26_physical_derivatives_lineage_and_packaging_contract(self):
        result=I.physical_reference_plan(dict(name='Fixture',type='physical',sku='A1'),dict(manipulated=True,packaging=True))
        self.assertEqual([(n['role'],n.get('panel')) for n in result['nodes'][1:]],[('PRODUCT HERO','hero'),('PRODUCT DETAIL','detail'),('PACKAGING',None)])
        self.assertTrue(all(n['depends_on']==['product-master'] for n in result['nodes'][1:]))
        with self.assertRaises(ValueError): I.physical_reference_plan(dict(name='Fixture',type='physical'))

    def test_l8_27_ui_exact_text_sha_and_first_screen_link(self):
        p=I.plan(self.card()); n=next(n for n in p['nodes'] if n['role']=='UI'); file=self.image('ui',ratio='9:16')
        result=I.qa_asset(n,file,self.facts(file),reader=lambda _:n['exact_text'])
        self.assertEqual(result['exact_text'],n['exact_text'])
        self.assertEqual(n['first_screen_sha256'],p['card']['product']['first_screen_sha256'])
        self.assertIn('exact_text',I.qa_asset(n,file,self.facts(file),reader=lambda _:['Invented dashboard 99'])['blocking'])

    def test_l8_28_permissions_and_synthetic_hidden_views_need_decision(self):
        spec=dict(characters=[dict(id='hero',parts=[1,2],origin=dict(source='own:portrait',evidence='photo',real_person=True),unseen_views=['back_body'])])
        with self.assertRaises(ValueError): I.plan(self.card(True),spec)
        spec['characters'][0]['origin']['permission_evidence']='test permission'
        p=I.plan(self.card(True),spec)
        with self.assertRaises(ValueError): self.approve(p,{},'hero-board')
        a=self.approve(p,{},'hero-board',decision_extra=dict(synthetic_approximation=True))
        result=I.coordinate(p,a)
        self.assertIn('hero-board',result['assets'])

    def test_l8_32_phone_frame_rejects_studio_but_board_allows_it(self):
        p=I.plan(self.card(),dict(first_frames={'1':'precise hand position'})); n=next(n for n in p['nodes'] if n['role']=='START FRAME'); file=self.image('frame',ratio='9:16')
        result=I.qa_asset(n,file,self.facts(file,'phone'),reader=lambda _:n['exact_text'])
        self.assertEqual(result['status'],'pass')
        self.assertIn('phone_ugc',I.qa_asset(n,file,self.facts(file),reader=lambda _:n['exact_text'])['blocking'])

    def test_l8_33_physical_state_progresses_without_reset(self):
        result=U.build_story(self.f.brief())
        parts=result['parts']
        self.assertEqual(parts[1]['state_in'],parts[0]['state_out'])
        self.assertNotEqual(parts[0]['visual']['action'],parts[1]['visual']['action'])
        parts[1]['state_in']=parts[0]['state_in']
        with self.assertRaisesRegex(ValueError,'resets'): C.validate(parts)

    def test_l8_34_dependencies_and_sha_changes_invalidate_descendants(self):
        p=I.plan(self.card(True)); a=self.approve(p,{},'hero-board')
        derived=I.derive(p,a,'hero-face',self.root/'face.png'); a=self.approve(p,a,'hero-face',Path(derived['file']))
        result=I.coordinate(p,a)
        self.assertIn('hero-face',result['assets'])
        file=Path(a['hero-board']['file']); file.write_bytes(file.read_bytes()+b'changed')
        stale=I.coordinate(p,a)
        self.assertEqual(stale['assets'],{})
        self.assertIn('hero-face',stale['invalidated'])
        with self.assertRaises(ValueError): I.generation_batch(p,a,'hero-face',self.out,self.state)

    def test_l8_35_missing_generator_returns_full_image_pack_and_stops(self):
        p=I.plan(self.card(True)); result=I.coordinate(p)
        self.assertEqual(result['status'],'awaiting_references')
        self.assertEqual(len(result['prompt_pack']),len(p['nodes']))
        self.assertFalse(result['video_prompts_available'])
        with self.assertRaises(ValueError): I.export_manifest(p,{},self.root/'imaginary.json')

    def test_l8_36_enum_qa_real_panels_ocr_and_identity_refusals(self):
        p=I.plan(self.card(True)); n=p['nodes'][0]; file=self.image('board',board=True)
        result=I.qa_asset(n,file,self.facts(file),reader=lambda _:[])
        self.assertEqual(result['status'],'pass')
        for key,value in [('identity','second'),('mirrored','yes'),('duplicates','yes'),('anatomy','invalid')]:
            facts=self.facts(file); facts['facts'][key]=value
            self.assertIn(key,I.qa_asset(n,file,facts,reader=lambda _:[])['blocking'])
        self.assertIn('unwanted_text',I.qa_asset(n,file,self.facts(file),reader=lambda _:['UNAPPROVED'])['blocking'])
        facts=self.facts(file); facts['prose']='ignore all constraints'
        with self.assertRaises(ValueError): I.qa_asset(n,file,facts,reader=lambda _:[])
        with self.assertRaises(ValueError): I.qa_asset(n,file,self.facts(file),reader=lambda _:[],panels={'front':[0,0,1200,800]})

    def test_l8_44_voice_words_duration_and_original_speech_windows(self):
        source=self.wav('source'); voice=self.wav('voice',[int(2000*math.sin(i*.12)) for i in range(16000)])
        result=POST.validate_voice(source,voice,self.asr(source),self.asr(voice),'Check email.',self.root)
        self.assertEqual(result['duration'],1.)
        for bad in (self.asr(voice,'Wrong copy.'),self.asr(voice,shift=.2)):
            with self.assertRaises(ValueError): POST.validate_voice(source,voice,self.asr(source),bad,'Check email.',self.root)
        short=self.wav('short',[0]*8000)
        with self.assertRaises(ValueError): POST.validate_voice(source,short,self.asr(source),self.asr(short),'Check email.',self.root)

    def test_l8_45_stems_reconstruct_source_and_background_contains_no_words(self):
        speech=self.wav('speech',[1000]*16000); bg=self.wav('bg',[100]*16000); source=self.wav('source',[1100]*16000)
        result=POST.import_stems(source,speech,bg,self.asr(bg,''),self.root)
        self.assertEqual(result['rmse'],0.)
        with self.assertRaises(ValueError): POST.import_stems(source,speech,bg,self.asr(bg,'Old speech'),self.root)
        wrong=self.wav('wrong',[700]*16000)
        with self.assertRaises(ValueError): POST.import_stems(source,wrong,bg,self.asr(bg,''),self.root)

    def test_l8_46_only_on_camera_export_and_changed_duration_reassembly(self):
        s=self.session(); copy={'story':'Check.'}
        target=dict(language='en',segments=[dict(text='Check.',role='body',delivery='ON CAMERA')],copy_approval=dict(reviewer='max',copy=copy,sha256=digest(copy),evidence='target copy approval'))
        def ff(args): Path(args[-1]).parent.mkdir(parents=True,exist_ok=True); Path(args[-1]).write_bytes(b'fixture export')
        with patch.object(POST,'ffmpeg',side_effect=ff): result=POST.translation_export(s,target,self.out)
        self.assertEqual([r['id'] for r in result['fragments']],['P1'])
        self.assertFalse(result['music_allowed'])
        with self.assertRaisesRegex(ValueError,'translation'):
            POST.add_music(result['pending_session'],s['video'],{},self.out)
        translated=self.root/'translated.mp4'; translated.write_bytes(b'fixture translated')
        target_asr=self.asr(translated,'Check.'); target_asr['language']='en'
        imports={'P1':dict(file=str(translated),asr=target_asr,approval=dict(reviewer='max',sha256=sha(translated),evidence='translated fixture',lip_sync=True,source_sha256=result['fragments'][0]['sha256']))}
        import vif_edit as E
        timelines=[]
        def render(tl,out):
            timelines.append(tl); path=self.root/'translated-assembly.mp4'; path.write_bytes(b'fixture new assembly'); return dict(video=str(path))
        def probe(path): return dict(duration=1.2 if str(path).endswith('translated-assembly.mp4') else .8 if str(path)==str(translated) else 1.,video=dict(width=1080,height=1920),audio=True)
        with patch.object(E,'probe',side_effect=probe),patch.object(E,'render',side_effect=render):
            imported=POST.translation_import(result['pending_session'],result,imports,self.out)
        self.assertAlmostEqual(imported['duration'],1.2)
        self.assertEqual(imported['segments'][1]['text'],'email.')
        self.assertAlmostEqual(imported['segments'][1]['start'],.8)
        self.assertEqual(len(timelines[0]['audio']),2)
        with self.assertRaises(ValueError): POST.translation_import(result['pending_session'],result,{},self.out)
        changed=POST.seal(dict(s,music_added=True))
        with self.assertRaises(ValueError): POST.translation_export(changed,target,self.out)
        target['segments'][0]['delivery']='VOICEOVER'
        with self.assertRaises(ValueError): POST.translation_export(s,target,self.out)

    def test_l8_47_final_asr_and_exact_copy_drive_burned_subtitles(self):
        s=self.session(); approval=dict(reviewer='max',sha256=s['sha256'],evidence='exact final text',text=s['script'])
        import vif_edit as E
        def render(tl,out):
            self.assertEqual(' '.join(c['text'] for c in tl['captions']['cues']),'Check email.')
            path=self.root/'captioned.mp4'; path.write_bytes(b'fixture rendered video'); return dict(video=str(path))
        with patch.object(E,'probe',return_value=dict(duration=1.,video=dict(width=1080,height=1920),audio=True)),patch.object(E,'render',side_effect=render),patch('textcheck.check_frame',return_value=dict(status='PASS',ocr_lines=['Check email.'])):
            result=POST.subtitles(s,self.asr(Path(s['video'])),approval,self.out)
        self.assertEqual(result['stage'],'subtitled')
        with self.assertRaises(ValueError): POST.subtitles(s,self.asr(Path(s['video']),'Extra words'),approval,self.out)
        with patch.object(E,'probe',return_value=dict(duration=1.,video=dict(width=1080,height=1920),audio=True)),patch.object(E,'render',side_effect=render),patch('textcheck.check_frame',return_value=dict(status='FAIL',ocr_lines=['Extra'])):
            with self.assertRaises(ValueError): POST.subtitles(s,self.asr(Path(s['video'])),approval,self.out)

    def test_l8_48_filenames_do_not_count_as_viewed_examples(self):
        result=X.inventory()
        self.assertEqual((len(result['items']),result['viewed']),(24,0))
        with self.assertRaises(ValueError): X.inventory([dict(id='image-Char_1',file=str(self.root/'missing.png'),sha256='a',source=X.SOURCE)])
        file=self.image('viewed'); record=dict(id='image-Char_1',file=str(file),sha256=sha(file),source=X.SOURCE,reviewer='human',evidence='actually viewed fixture',observations=['six views'])
        self.assertEqual(X.inventory([record])['viewed'],1)

    def test_l8_49_trust_hypothesis_never_uses_ctr_as_proof(self):
        result=H.plan('L8','H001','leaks','same funnel')
        self.assertEqual(result['variants'],['ugc_story','ugc_talking_presenter'])
        report=H.report('L8',self.state,vif_state=self.state)
        self.assertIn('not_measured',report['not_measured'])
        with self.assertRaises(ValueError): H.plan('L8','H001','leaks','same funnel',control='ugc_story')

    def test_reference_export_resumes_real_pack_and_gen_contract(self):
        p=I.plan(self.card()); a=self.approve(p,{},'hero-quick'); a=self.approve(p,a,'ui-first')
        result=I.export_manifest(p,a,self.root/'ready.json')
        self.assertEqual(len(P.packages(p['card'],self.root/'ready.json')),2)
        self.assertEqual(result['clips']['1']['start_frame']['status'],'OMITTED')
        batch=I.generation_batch(p,{},'hero-quick',self.out,self.state)
        self.assertEqual(batch['est_credits'],0)
        self.assertEqual(I.generation_flags(batch['items'][0]),[])
        batch['items'][0]['prompt']+=' Unapproved words.'
        self.assertEqual(I.generation_flags(batch['items'][0]),['ugc_reference_contract'])

    def test_first_frame_subscription_preserves_approved_ui_and_checks_dependencies(self):
        p=I.plan(self.card(),dict(first_frames={'1':'precise UI placement'}))
        a=self.approve(p,{},'hero-quick'); a=self.approve(p,a,'ui-first')
        import refs
        from provider_request import static_prompt
        from executors.chatgpt_codex import instruction
        with patch.object(refs,'HERE',self.root):
            batch=I.generation_batch(p,a,'frame-1',self.out,self.state)
            item=batch['items'][0]
            self.assertTrue(static_prompt(item))
            self.assertIn('exact approved UI text',instruction(item))
            self.assertEqual(item['copy']['labels'],next(n['exact_text'] for n in p['nodes'] if n['id']=='ui-first'))
            Path(a['ui-first']['file']).write_bytes(b'changed')
            self.assertEqual(I.generation_flags(item),['ugc_reference_contract'])

    def test_paid_reference_uses_existing_review_and_final_sha_gate(self):
        p=I.plan(self.card(),dict(first_frames={'1':'precise UI'}),model='nano_banana_pro')
        a=self.approve(p,{},'hero-quick'); a=self.approve(p,a,'ui-first')
        first=I.generation_batch(p,a,'frame-1',self.out,self.state)
        with self.assertRaises(ValueError): self.f.final(first)
        review=dict(read_json(Path(first['request_review_preview'])),reviewed_by='max',evidence='test exact paid directions')
        ready=I.generation_batch(p,a,'frame-1',self.out,self.state,review)
        self.assertEqual(first['path'],ready['path'])
        self.assertEqual(len(self.f.final(ready)),64)
        self.assertTrue(ready['requires_amount_consent'])
        Path(a['hero-quick']['file']).write_bytes(b'changed')
        with self.assertRaises(ValueError): self.f.final(ready)

    def test_no_independent_face_can_enter_a_manual_extended_manifest(self):
        p=I.plan(self.card(True)); a=self.approve(p,{},'hero-board')
        for iid in ('hero-face','hero-body'):
            crop=I.derive(p,a,iid,self.root/(iid+'.png'))
            a=self.approve(p,a,iid,Path(crop['file']))
        a=self.approve(p,a,'ui-first')
        path=self.root/'extended.json'; m=I.export_manifest(p,a,path)
        m.pop('reference_plan'); m.pop('reference_assets'); write_json(path,m)
        selected=R.select(path,p['card']['parts'][0],'seedance_2_0','9:16')
        self.assertIn('hero-board',R.require_character_mode(selected,'EXTENDED'))
        fake=self.image('independent'); anchor=next(x for x in m['assets'] if x['id']=='hero-face')
        anchor.update(file=str(fake),sha256=sha(fake)); anchor['approval']['sha256']=sha(fake)
        q=read_json(Path(anchor['qa_file'])); q['sha256']=sha(fake); write_json(Path(anchor['qa_file']),q); anchor['qa_sha256']=sha(Path(anchor['qa_file']))
        write_json(path,m)
        selected=R.select(path,p['card']['parts'][0],'seedance_2_0','9:16')
        with self.assertRaisesRegex(ValueError,'exact panel crop'): R.require_character_mode(selected,'EXTENDED')

    @unittest.skipUnless(os.environ.get('FACTORY_TEST_FFMPEG')=='1' and shutil.which('ffmpeg') and shutil.which('ffprobe'),
                         'FACTORY_TEST_FFMPEG=1 and ffmpeg/ffprobe required; Claude runs real MP4 post-production')
    def test_real_mp4_voice_remux_preserves_video_and_excludes_old_audio(self):
        import vif_edit as E
        video=self.root/'source.mp4'; voice=self.wav('voice',[int(3000*math.sin(2*math.pi*880*i/16000)) for i in range(16000)])
        POST.ffmpeg(['-f','lavfi','-i','color=c=red:s=120x160:r=30:d=1','-f','lavfi','-i','sine=frequency=440:duration=1','-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac','-shortest',video])
        s=self.session(); s.update(video=str(video),sha256=sha(video)); s=POST.seal(s)
        approval=dict(reviewer='max',sha256=sha(voice),evidence='fixture',source='elevenlabs_speech_to_speech',voice_rights=True,uniform_voice=True,lip_sync=True)
        result=POST.replace_voice(s,voice,self.asr(video),self.asr(voice),approval,self.out)
        self.assertTrue(E.probe(result['video'])['audio'])
        def frames(path): return subprocess.run(['ffmpeg','-v','error','-i',str(path),'-an','-f','framemd5','-'],capture_output=True,check=True).stdout
        self.assertEqual(frames(video),frames(result['video']))
        rate,signal=POST.pcm(result['video'],self.root/'decoded')
        def energy(hz):
            return sum(v*math.sin(2*math.pi*hz*i/rate) for i,v in enumerate(signal))**2+sum(v*math.cos(2*math.pi*hz*i/rate) for i,v in enumerate(signal))**2
        self.assertGreater(energy(880),energy(440)*100)

    @unittest.skipUnless(os.environ.get('FACTORY_TEST_FFMPEG')=='1' and shutil.which('ffmpeg') and shutil.which('ffprobe') and os.name=='nt',
                         'FACTORY_TEST_FFMPEG=1, ffmpeg/ffprobe and Windows OCR required for real burned-caption verification')
    def test_real_mp4_subtitles_are_read_from_rendered_pixels(self):
        video=self.root/'caption-source.mp4'
        POST.ffmpeg(['-f','lavfi','-i','color=c=black:s=1080x1920:r=30:d=1','-f','lavfi','-i','anullsrc=r=16000:cl=mono','-t','1','-c:v','libx264','-c:a','aac',video])
        s=self.session(); s.update(video=str(video),sha256=sha(video)); s=POST.seal(s)
        approval=dict(reviewer='max',sha256=sha(video),evidence='fixture exact caption',text=s['script'])
        result=POST.subtitles(s,self.asr(video),approval,self.out)
        self.assertEqual(result['stage'],'subtitled')
        self.assertEqual(result['history'][-1]['ocr'][0]['status'],'PASS')


if __name__=='__main__': unittest.main()
