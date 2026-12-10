"""L10.27–141: real offline functions, fail-closed mutations, no model calls."""
from copy import deepcopy
from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch

import broll as B
import broll_plan as P
import broll_prompts as C
import broll_refs as R
import broll_request as Q
import broll_qa as V
from core import read_json, write_json
from provider_request import digest, file_sha
from factory.tests.test_imagecheck import png


class Broll(unittest.TestCase):
    def setUp(self):
        scratch=B.ROOT/'.test53'
        scratch.mkdir(exist_ok=True)
        temp=tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.out,self.state=self.root/'out',self.root/'state'

    def plan(self, **kw):
        return P.build(dict(purpose='wall_text_background', **kw))

    def seal(self,p):
        p.pop('sha256',None)
        p['sha256']=digest(p)
        return p

    def ref(self,n=1,kind='image',field=None,role='composition/keyframe'):
        file=self.root/(str(n)+'.'+dict(image='png',video='mp4',audio='wav')[kind])
        file.write_bytes(png(288+n*9,512+n*16) if kind=='image' else b'typed-media-fixture')
        return dict(id='REF-'+dict(image='IMG',video='VID',audio='AUD')[kind]+f'-{n:02d}',kind=kind,
                    file=str(file),sha256=file_sha(file),role=role,preserve=['geometry'],ignore=['background'],
                    reason='needed for boundary',shots=['S01'],**(dict(field=field) if field else {}))

    def image_graph(self,p=None):
        p=p or self.plan()
        graph=R.reference_plan(p)
        for node in graph['nodes']:
            if node['needs_bible'] and not graph['bible_approval']:
                graph=R.confirm_bible(graph,dict(reviewer='max',verdict='approved',sha256=R.bible_sha(graph),evidence='fixture bible decision'))
            if node['needs_bible'] and not node['id'].startswith('S01-'):
                continue
            file=self.root/(node['id']+'.png');file.write_bytes(png(288,512))
            qa=R.reference_qa(graph,node['id'],file,dict(sha256=file_sha(file),facts=R.FACTS),reader=lambda _:[])
            qfile=self.root/(node['id']+'-qa.json');write_json(qfile,qa)
            graph=R.approve(graph,node['id'],dict(file=str(file),qa_file=str(qfile),origin=dict(source='own:synthetic-fixture',evidence='fixture'),
                              approval=dict(reviewer='max',verdict='approved',sha256=file_sha(file),evidence='fixture actual-frame decision')))
        path=self.root/'graph.json';write_json(path,graph)
        return p,graph,path

    def hero(self, model='minimax_h3',mode='T2V'):
        s=B.preset()['ideas'][0]
        seq=[dict(start=0,duration=4,initial=s['initial'],action=s['action'],end=s['end'],camera='locked-off static camera',information='reveal small vibration'),
             dict(start=4,duration=6,initial=s['end'],action='the curtain edge settles beside the desk',end=s['end'],camera='one slow push forward',information='show quiet room context')]
        return self.plan(model=model,mode=mode,architecture='HERO SEQUENCE',hero_reason='Два связанных наблюдения',duration=10,sequence=seq)

    def speech(self,model='minimax_h3',voiceover=False):
        text='Точная фраза, без изменений!'
        copy=dict(labels=[],lines=[text])
        return P.build(dict(model=model,mode='T2V',audio='DIALOGUE+FOLEY',voiceover=voiceover,
                            dialogue=[dict(speaker='Demonstrator',text=text,language='Russian',accent='neutral',delivery='calm')],
                            copy_approval=dict(reviewer='max',copy=copy,sha256=digest(copy),evidence='fixture exact-copy approval')))

    def test_l10_27_ideas_action_job_risk(self):
        got=P.build({'purpose':'wall_text_background'})
        self.assertEqual(len(got['ideas']),10)
        self.assertTrue(all(s['action'] and s['job'] and s['risk']['raw']>=0 for s in got['ideas']))
        with self.assertRaises(ValueError):P.build({'idea_count':9})

    def test_l10_28_followup_changes_plan(self):
        state=B.interview(answer={'topic':'спам-звонки'})
        got=B.interview(state,{'duration':7})
        self.assertEqual(got['brief']['duration'],7)
        self.assertEqual(P.build(got['answers'])['shots'][0]['duration'],7)
        self.assertTrue(got['approvals_invalidated'])

    def test_l10_29_image_formula_per_shot(self):
        got=C.compile_images(self.plan())
        self.assertEqual(len(got['shots']),8)
        self.assertNotEqual(got['shots'][0]['prompt'],got['shots'][1]['prompt'])

    def test_l10_30_native_model_structure(self):
        got=C.compile_video(self.plan(model='minimax_h3'),'S01')
        self.assertEqual(list(got['fields']),['integrated_multimodal_description','overall_soundscape','non_diegetic_music'])
        self.assertTrue(got['preview_only'])

    def test_l10_31_frame_qa_and_sha(self):
        p,g,path=self.image_graph()
        got=Q.request(p,'S01',{'reference_graph':str(path)})
        self.assertEqual(got['status'],'AWAITING_MAX_REQUEST_REVIEW')
        Path(g['assets']['S01-START']['file']).write_bytes(png(289,512))
        with self.assertRaises(ValueError):Q.request(p,'S01',{'reference_graph':str(path)})

    def test_l10_32_explicit_t2v(self):
        got=Q.request(self.plan(mode='T2V'),'S01')
        self.assertEqual(got['request']['media'],{})
        with self.assertRaises(ValueError):Q.request(self.plan(),'S01')

    def test_l10_33_exact_first_response(self):
        got=B.interview()
        source=B.SOURCE.read_text(encoding='utf-8')
        self.assertEqual(got['message'],source[source.index('**Скинь контекст'):].strip())
        self.assertNotIn('shots',got)

    def test_l10_34_meaningful_context_starts(self):
        got=B.interview(B.interview(),{'topic':'спам-звонки'})
        self.assertTrue(got['start_planning'])
        self.assertFalse(got['money_consent'])

    def test_l10_35_start_is_not_money(self):
        got=B.interview(answer='GO')
        self.assertEqual(got['brief']['model'],'AUTO')
        self.assertLessEqual(len(got['questions']),3)
        self.assertFalse(got['money_consent'])

    def test_l10_36_wait_stops_even_filled(self):
        got=B.interview(B.interview(answer={'topic':'спам-звонки'}),'WAIT')
        self.assertFalse(got['start_planning'])
        self.assertNotIn('brief',got)

    def test_l10_37_merge_context_files_answers(self):
        got=B.interview(answer={'model':'AUTO'},context={'platform':'social'},files=[{'must_avoid':'любой текст'}])
        self.assertEqual(got['questions'],[])
        self.assertEqual(got['answers']['must_avoid'],'любой текст')

    def test_l10_38_all_seventeen_inputs(self):
        answers=B.preset()['defaults'];answers.update(topic='спам-звонки',script='Exact source phrase.',duration=7)
        got=P.build(answers)
        self.assertEqual(got['shots'][0]['script_phrase'],answers['script'])
        self.assertTrue(set(B.FIELDS)<=set(got['brief']))
        self.assertEqual(got['shots'][0]['duration'],7)

    def test_l10_39_russian_report(self):
        got=P.report(self.plan())
        self.assertIn('РЕКОМЕНДАЦИЯ ПО МОДЕЛИ И РЕЖИМУ',got)
        self.assertIn('Менять одну группу параметров',got)

    def test_l10_40_prompt_language(self):
        got=C.english('Silent picture only.')
        self.assertEqual(got,'Silent picture only.')
        with self.assertRaises(ValueError):C.english('Камера неподвижна.')

    def test_l10_41_verbatim_russian_copy(self):
        got=C.compile_video(self.speech(),'S01')
        self.assertIn('Точная фраза, без изменений!',got['prompt'])
        with self.assertRaises(ValueError):P.build(dict(dialogue=[dict(speaker='A',text='Unapproved!',language='English',accent='neutral',delivery='calm')],audio='ON'))

    def test_l10_42_bound_native_tokens(self):
        refs=[self.ref(field='start_image')]
        got=R.bindings(refs,'minimax_h3','I2V')
        self.assertEqual(got[0]['label'],'<Picture 1>')
        refs[0]['label']='<Picture 2>'
        with self.assertRaises(ValueError):R.bindings(refs,'minimax_h3','I2V')

    def test_l10_43_auto_resolves(self):
        got=P.build({})
        self.assertEqual(got['routing']['model'],'kling3_0')
        self.assertEqual(got['brief']['model'],'AUTO')

    def test_l10_44_hybrid_default_without_hero(self):
        got=P.build({})
        self.assertEqual(got['routing']['architecture'],'HYBRID SAFE')
        self.assertNotIn('hero',got['brief'])

    def test_l10_45_platform_aspect(self):
        got=B.brief({'platform':'presentation'})
        self.assertEqual(got['ratio'],'16:9')
        self.assertEqual(B.brief({'platform':'social','ratio':'1:1'})['ratio'],'1:1')
        with self.assertRaises(ValueError):B.brief({'ratio':'7:2'})

    def test_l10_46_modular_duration(self):
        got=B.brief({})
        self.assertTrue(4<=got['duration']<=7)
        with self.assertRaises(ValueError):B.brief({'duration':16})

    def test_l10_47_hero_needs_reason(self):
        got=P.build(dict(architecture='HERO SEQUENCE',hero_reason='Непрерывная сцена',duration=10))
        self.assertEqual(got['shots'][0]['duration'],10)
        with self.assertRaises(ValueError):P.build({'architecture':'HERO SEQUENCE'})

    def test_l10_48_anchor_each_selected_shot(self):
        got=R.reference_plan(self.plan())
        self.assertEqual(sum(n['purpose']=='start frame' for n in got['nodes']),8)

    def test_l10_49_realism_cues(self):
        got=C.compile_images(self.plan())
        self.assertIn('believable weight and contact',got['shots'][0]['prompt'])
        self.assertIn('soft window light from the left',got['shots'][0]['prompt'])

    def test_l10_50_face_free_default(self):
        got=P.build({})
        self.assertGreaterEqual(sum(s['face_free'] for s in got['shots']),2)

    def test_l10_51_clean_image_rejects_ocr_text(self):
        p=R.reference_plan(self.plan());file=self.root/'frame.png';file.write_bytes(png(288,512))
        got=R.reference_qa(p,p['nodes'][0]['id'],file,dict(sha256=file_sha(file),facts=R.FACTS),reader=lambda _:['Hidden text'])
        self.assertEqual(got['status'],'FAIL')
        with self.assertRaises(ValueError):R.reference_qa(p,p['nodes'][0]['id'],file,dict(sha256=file_sha(file),facts=R.FACTS),reader=lambda _:None)

    def test_l10_52_separate_audio_defaults(self):
        got=P.build({'purpose':'wall_text_background'})
        self.assertFalse(got['shots'][0]['audio']['native'])
        self.assertEqual(P.build({})['shots'][0]['audio']['mode'],'FOLEY ONLY')

    def test_l10_53_two_handles(self):
        got=P.build({})
        self.assertEqual(got['shots'][0]['handles'],[.6,.6])
        got['shots'][0]['handles'][0]=0
        self.assertIn('edit_handles',P.check(self.seal(got))['issues'])

    def test_l10_54_default_quantity_and_no_duplicates(self):
        got=P.build({})
        self.assertEqual((len(got['ideas']),len(got['shots'])),(10,8))
        with self.assertRaises(ValueError):P.select([got['ideas'][0]]*12)

    def test_l10_55_one_compiler_set(self):
        got=C.compile_video(self.plan(),'S01')
        self.assertEqual(got['model'],'kling3_0')
        self.assertNotIn('minimax',got['prompt'])

    def test_l10_56_kling_elements_preview(self):
        got=B.route(B.brief({'elements':True}))
        self.assertEqual(got['model'],'kling_o3_image_reference')
        self.assertTrue(got['preview_only'])

    def test_l10_57_h3_not_substituted(self):
        got=B.route(B.brief({'audio_timeline':True}))
        self.assertEqual(got['model'],'minimax_h3')
        self.assertTrue(got['preview_only'])

    def test_l10_58_seedance_motion_router(self):
        got=B.route(B.brief({'complex_motion':True}))
        self.assertEqual(got['model'],'seedance_2_0')
        self.assertIn('риск',got['why_ru'])

    def test_l10_59_generic_unknown_interface(self):
        got=B.route(B.brief({'model':'unknown-vendor'}))
        self.assertEqual(got['model'],'UNIVERSAL')
        self.assertTrue(got['preview_only'])

    def test_l10_60_capability_before_transport(self):
        got=Q.request(self.plan(model='minimax_h3'),'S01')
        self.assertEqual(got['status'],'PREVIEW_ONLY')
        self.assertNotIn('batch',got)
        with self.assertRaises(ValueError):Q.capability('kling_o3_flf')

    def test_l10_61_russian_kling_speech_warning(self):
        got=B.route(B.brief({'model':'kling3_0','dialogue':[{'language':'Russian'}],'audio':'ON'}))
        self.assertTrue(got['speech_warning'])
        self.assertTrue(got['preview_only'])

    def test_l10_62_complete_router_decision(self):
        got=B.route(B.brief({}))
        self.assertTrue({'model','mode','why_ru','limitation_ru','fallback_ru','audio'}<=set(got))

    def test_l10_63_modular_independent_actions(self):
        got=P.build({'architecture':'MODULAR SAFE PACK'})
        self.assertEqual(len(got['shots']),8)
        self.assertTrue(all(len(s['actions'])==1 for s in got['shots']))

    def test_l10_64_hybrid_optional_hero_guard(self):
        got=P.build({'architecture':'HYBRID SAFE'})
        self.assertEqual(len(got['shots']),8)
        with self.assertRaises(ValueError):P.build({'hero':{'duration':10,'reason':'смысл'}})
        with self.assertRaises(ValueError):P.build({'shot_count':11})

    def test_l10_65_one_hero_and_fallback(self):
        got=P.build({'architecture':'HERO SEQUENCE','duration':10,'hero_reason':'Одна сцена'})
        self.assertEqual(len(got['shots']),1)
        self.assertEqual(got['shots'][0]['fallback']['job'],got['shots'][0]['job'])

    def test_l10_66_edit_preserve_change_audio(self):
        edit=dict(source='REF-VID-01',preserve=['geometry'],change=['light'],operation='Change light only.',audio='retain',ending_state='The phone rests still')
        got=P.build({'architecture':'REFERENCE EDIT','mode':'edit','model':'minimax_h3','edit':edit})
        self.assertEqual(got['brief']['edit'],edit)
        with self.assertRaises(ValueError):P.build({'architecture':'REFERENCE EDIT','mode':'edit'})

    def test_l10_67_one_primary_action(self):
        p=self.plan();p['shots'][0]['actions'].append('another action')
        got=P.check(self.seal(p))
        self.assertIn('one_action_or_gesture',got['issues'])

    def test_l10_68_capacity_boundaries(self):
        got=P.capacity(12,2,3)
        self.assertEqual(got['max_beats'],2)
        for duration,beats,shots in [(5,1,1),(8,1,1),(15,3,5)]:P.capacity(duration,beats,shots)
        for duration,beats,shots in [(5,2,1),(8,1,2),(12,3,3),(15,3,6)]:
            with self.assertRaises(ValueError):P.capacity(duration,beats,shots)

    def test_l10_69_split_physical_actions(self):
        got=P.split_actions(['lift the card','place the phone'])
        self.assertEqual(len(got),2)
        self.assertEqual(got[1]['action'],'place the phone')

    def test_l10_70_camera_budget(self):
        got=P.camera(['static'])
        self.assertEqual(got,'locked-off static camera')
        with self.assertRaises(ValueError):P.camera(['static','tracking'],'wanted')
        with self.assertRaises(ValueError):P.camera(['truck','pan'])

    def test_l10_71_contact_path(self):
        got=P.build({})
        self.assertIn('desk',got['shots'][0]['contact'])
        got['shots'][0]['contact']=''
        self.assertIn('physical_path_or_editorial_job',P.check(self.seal(got))['issues'])

    def test_l10_72_three_scales_six_boolean_flags(self):
        got=P.risk(3,3,3,dict.fromkeys(B.preset()['risk_flags'],True))
        self.assertEqual(got['raw'],15)
        for flag in B.preset()['risk_flags']:self.assertEqual(P.risk(0,0,0,{flag:True})['raw'],1)
        for scores in [(4,0,0),(0,-1,0),(0,0,True)]:
            with self.assertRaises(ValueError):P.risk(*scores)
        with self.assertRaises(ValueError):P.risk(0,0,0,{'liquid':True})

    def test_l10_73_thresholds(self):
        got=P.risk(3,0,0)
        self.assertEqual(got['label'],'LOW')
        self.assertEqual([P.risk(3,n,0)['label'] for n in (1,3)],['MEDIUM','MEDIUM'])
        self.assertEqual(P.risk(3,3,1)['label'],'HIGH')

    def test_l10_74_at_most_one_band(self):
        got=P.risk(3,3,1,reduction=dict(bands=1,feature='start_image',schema_evidence=dict(model='kling3_0',sha256=Q.capability('kling3_0')['sha256'])))
        self.assertEqual((got['raw'],got['adjusted']),(7,'MEDIUM'))
        with self.assertRaises(ValueError):P.risk(3,3,1,reduction=dict(bands=2,feature='x',schema_evidence='x'))
        with self.assertRaises(ValueError):P.risk(3,3,1,reduction=dict(bands=1,feature='invented',schema_evidence='claimed'))

    def test_l10_75_eight_shot_mix(self):
        got=P.select(P.build({})['ideas'])
        self.assertGreaterEqual(sum(s['risk']['label']=='LOW' for s in got),5)
        with self.assertRaises(ValueError):P.select([s for s in got if s['risk']['label']=='MEDIUM']*4)

    def test_l10_76_integer_ten_to_twelve_mix(self):
        got=P.build({'architecture':'MODULAR SAFE PACK','shot_count':12,'idea_count':14})
        self.assertTrue(P.valid_mix(got['shots']))
        for count in (10,11):self.assertTrue(P.valid_mix(P.build({'architecture':'MODULAR SAFE PACK','shot_count':count,'idea_count':14})['shots']))

    def test_l10_77_high_fallback_same_job(self):
        got=P.build({'idea_count':14})
        high=next(s for s in got['ideas'] if s['risk']['label']=='HIGH')
        self.assertEqual(high['fallback']['job'],high['job'])
        high['fallback']=None
        self.assertIn('high_without_fallback',P.check(self.seal(got))['issues'])

    def test_l10_78_entity_registry_ids(self):
        got=P.build({})
        self.assertEqual([e['id'] for e in got['continuity']['entities']],['CHAR-01','PRODUCT-01','PROP-01','LOCATION-01','WARDROBE-01'])
        entities=got['continuity']['entities']*2
        with self.assertRaises(ValueError):P.build({'entities':entities})

    def test_l10_79_canonical_descriptor_exact(self):
        p=self.plan();got=C.compile_images(p)
        self.assertIn(p['continuity']['entities'][2]['descriptor'],got['shots'][0]['prompt'])
        p['continuity']['entities'][2]['descriptor']='a shiny red phone'
        with self.assertRaises(ValueError):C.compile_images(self.seal(p))

    def test_l10_80_visual_bible_style_limit(self):
        got=P.build({'tone':'UGC'})
        self.assertEqual(got['continuity']['visual']['style'],'photoreal available-light phone capture')
        with self.assertRaises(ValueError):P.build({'visual':{'textures':['one','two','three']}})

    def test_l10_81_direction_hand_continuity(self):
        p=self.plan();p['shots'][0]['prop_hand']='left'
        got=P.check(self.seal(p))
        self.assertIn('spatial_continuity',got['issues'])

    def test_l10_82_minimal_neutral_anchors(self):
        got=R.reference_plan(self.plan())
        self.assertTrue(all('neutral' in n['prompt'] for n in got['nodes'] if not n['needs_bible']))
        self.assertFalse(any(n['id'].startswith('PRODUCT') for n in got['nodes']))

    def test_l10_83_explicit_inheritance(self):
        refs=[self.ref()];got=R.bindings(refs,'minimax_h3','I2V')
        self.assertEqual(got[0]['ignore'],['background'])
        refs[0]['role']=['identity','style']
        with self.assertRaises((ValueError,TypeError)):R.bindings(refs,'minimax_h3','I2V')

    def test_l10_84_label_adapters(self):
        refs=[self.ref(field='start_image')];got=R.bindings(refs,'kling3_0','I2V')
        self.assertEqual(got[0]['label'],'Start Frame')
        self.assertEqual(R.bindings(refs,'seedance_2_0','I2V',{'REF-IMG-01':'@Image 1'})[0]['label'],'@Image 1')
        self.assertEqual(R.bindings(refs,'UNIVERSAL','I2V')[0]['label'],'Reference Image 1')

    def test_l10_85_graph_dependency_order(self):
        got=R.reference_plan(self.plan())
        self.assertTrue(next(n for n in got['nodes'] if n['needs_bible'])['depends_on'])
        with self.assertRaises(ValueError):R.confirm_bible(got,{'reviewer':'max'})
        with self.assertRaises(ValueError):R.generation_batch(got,'S01-START',self.out,self.state)

    def test_l10_86_start_and_end_frames(self):
        got=R.reference_plan(self.plan(mode='FL2V'))
        self.assertEqual(sum(n['purpose']=='end frame' for n in got['nodes']),8)
        self.assertNotEqual(got['nodes'][4]['prompt'],got['nodes'][5]['prompt'])

    def test_l10_87_image_order_and_single_state(self):
        p=self.plan();got=C.compile_images(p)
        prompt=got['shots'][0]['prompt']
        self.assertLess(prompt.index(p['shots'][0]['initial']),prompt.index('soft window light'))
        self.assertNotIn(p['shots'][0]['action'],prompt)
        self.assertNotIn('Keep the right hand',prompt)
        self.assertIn('Keep the right hand',next(s for s in got['shots'] if s['id']=='S03')['prompt'])

    def test_l10_88_one_global_negatives(self):
        got=P.report(self.plan())
        self.assertEqual(got.count(B.preset()['global_negatives']),1)

    def test_l10_89_without_negative_field(self):
        got=C.compile_images(self.plan(),negative_field=False)
        self.assertEqual(got['global_negatives'],'')
        self.assertIn('Unmarked surfaces',got['shots'][0]['prompt'])

    def test_l10_90_one_audio_mode_payload(self):
        got=C.compile_video(self.plan(model='seedance_2_0'),'S01')
        self.assertFalse(got['params']['generate_audio'])
        with self.assertRaises(ValueError):B.brief({'audio':['OFF','ON']})

    def test_l10_91_concrete_sound_layers(self):
        got=P.build({})
        self.assertEqual(got['shots'][0]['audio']['foley'][0]['source'],'primary contact')
        self.assertEqual(got['shots'][0]['audio']['music'],[])

    def test_l10_92_speaker_assignment(self):
        got=C.compile_video(self.speech(),'S01')
        self.assertIn('Demonstrator (S1)',got['prompt'])
        p=self.speech();p['brief']['dialogue'][0]['speaker']=''
        with self.assertRaises(ValueError):C.compile_video(self.seal(p),'S01')

    def test_l10_93_speech_capacity(self):
        got=P.audio_spec(B.brief({'audio':'OFF'}),6)
        self.assertEqual(got['dialogue'],[])
        p=self.speech();b=p['brief'];b['dialogue'][0]['text']='word '*100
        with self.assertRaisesRegex(ValueError,'breath'):P.audio_spec(b,6)

    def test_l10_94_no_additional_speech(self):
        got=C.compile_video(self.speech(),'S01')
        self.assertIn('No additional speech.',got['prompt'])
        self.assertEqual(got['prompt'].count('Точная фраза, без изменений!'),2)

    def test_l10_95_vo_lips_closed(self):
        got=C.compile_video(self.speech(voiceover=True),'S01')
        self.assertIn('Visible lips remain completely closed.',got['prompt'])

    def test_l10_96_prompt_hierarchy(self):
        p=self.plan();got=C.compile_video(p,'S01')
        self.assertLess(got['prompt'].index('Preserve'),got['prompt'].index(p['shots'][0]['action']))
        self.assertLess(got['prompt'].index('End with'),got['prompt'].index('Silent picture'))

    def test_l10_97_positive_before_negative(self):
        p=self.plan(mode='T2V');got=C.compile_video(p,'S01')
        self.assertLess(got['prompt'].index(p['shots'][0]['end']),got['prompt'].index('No lettering'))

    def test_l10_98_conflicting_camera_prose(self):
        p=self.plan();p['shots'][0]['camera']+=' and tracking'
        got=P.check(self.seal(p))
        self.assertIn('camera_prose_conflict',got['issues'])

    def test_l10_99_unreadable_phone(self):
        got=C.compile_video(self.plan(),'S01')
        self.assertIn('unreadable screen',got['prompt'])
        with self.assertRaises(ValueError):self.plan(exact_ui=True)

    def test_l10_100_single_phone_gesture(self):
        p=self.plan();p['ideas'][8]['gestures']=['tap','scroll']
        got=P.check(self.seal(p))
        self.assertIn('one_action_or_gesture',got['issues'])

    def test_l10_101_exact_text_profile_refusal(self):
        got=B.brief({})
        self.assertEqual(got['visible_text'],[])
        with self.assertRaises(ValueError):B.brief({'purpose':'wall_text_background','visible_text':['Approved or not']})

    def test_l10_102_kling_single_shot(self):
        got=C.compile_video(self.plan(),'S01')
        self.assertIn('one continuous shot with no cuts',got['prompt'])
        self.assertNotIn('GLOBAL CONTINUITY:',got['prompt'])

    def test_l10_103_kling_multishot(self):
        got=C.compile_video(self.hero('kling_o3_image_reference'),'S01')
        self.assertIn('GLOBAL CONTINUITY:',got['prompt'])
        self.assertNotIn('no cuts',got['prompt'])
        self.assertEqual(sum(x['duration'] for x in got['fields']['shots']),10)

    def test_l10_104_separate_ui_fields(self):
        got=C.compile_video(self.hero('kling_o3_image_reference'),'S01',separate_fields=True)
        self.assertEqual(len(got['ui_fields']),2)
        self.assertNotIn('GLOBAL CONTINUITY',got['ui_fields'][0]['prompt'])
        self.assertTrue(got['preview_only'])

    def test_l10_105_real_element_names_and_bound_voice(self):
        refs=[self.ref(role='identity')]
        got=R.bindings(refs,'kling_o3_image_reference','R2V',{'REF-IMG-01':'Desk demonstrator'})
        self.assertEqual(got[0]['label'],'Desk demonstrator')
        refs[0].update(bound_voice='known',voice_override='new')
        with self.assertRaises(ValueError):R.bindings(refs,'kling_o3_image_reference','R2V',{'REF-IMG-01':'Desk demonstrator'})

    def test_l10_106_kling_dialogue_format(self):
        got=C.compile_video(self.speech('kling3_0'),'S01')
        self.assertIn('Demonstrator (Russian, neutral, calm): "Точная фраза, без изменений!"',got['prompt'])
        self.assertTrue(got['preview_only'])

    def test_l10_107_h3_task_selection(self):
        got=C.compile_video(self.plan(model='minimax_h3',mode='T2V'),'S01')
        self.assertEqual(got['task'],'T2VA')
        for mode,task in [('I2V','I2VA'),('FL2V','FL2VA'),('L2V','L2VA'),('R2V','FULL-REFERENCE')]:
            self.assertEqual(C.compile_video(self.plan(model='minimax_h3',mode=mode),'S01')['task'],task)

    def test_l10_108_h3_three_fields(self):
        got=C.compile_video(self.plan(model='minimax_h3'),'S01')
        self.assertEqual(list(got['fields']),['integrated_multimodal_description','overall_soundscape','non_diegetic_music'])

    def test_l10_109_h3_first_frame_prefix(self):
        got=C.compile_video(self.plan(model='minimax_h3'),'S01',[self.ref(field='start_image')])
        self.assertTrue(got['fields']['integrated_multimodal_description'].startswith('For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.'))
        self.assertEqual(got['references'][0]['label'],'<Picture 1>')

    def test_l10_110_h3_first_last_prefix(self):
        got=C.compile_video(self.hero(mode='FL2V'),'S01',[self.ref(1,field='start_image'),self.ref(2,field='end_image')])
        self.assertTrue(got['fields']['integrated_multimodal_description'].startswith('How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; Picture 2 (from Shot 2) aligns with the 10.00-second mark of the target video.'))

    def test_l10_111_h3_last_only_prefix(self):
        got=C.compile_video(self.hero(mode='L2V'),'S01',[self.ref(field='end_image')])
        self.assertTrue(got['fields']['integrated_multimodal_description'].startswith('How the reference pictures align with the target video — <Picture 1> (from [Shot 2]) aligns with the 10.00-second mark of the target video.'))

    def test_l10_112_h3_timestamps_and_bad_order(self):
        p=self.hero();got=C.compile_video(p,'S01')
        self.assertIn('[Shot 2] At 00:04.000, the camera cuts to',got['prompt'])
        for start in (0,3,11):
            bad=deepcopy(p);bad['shots'][0]['sequence'][1]['start']=start
            with self.assertRaises(ValueError):C.compile_video(self.seal(bad),'S01')

    def test_l10_113_h3_dialogue_marker_music_na(self):
        got=C.compile_video(self.speech(),'S01')
        self.assertIn('<d>[Russian] Точная фраза, без изменений!</d>',got['prompt'])
        self.assertEqual(got['fields']['non_diegetic_music'],'N/A')

    def test_l10_114_h3_six_sections_order(self):
        got=C.compile_video(self.plan(model='minimax_h3',mode='R2V'),'S01')
        self.assertEqual(list(got['fields']),['subject_definitions','summary','retention_analysis','detailed_description','overall_soundscape','non_diegetic_music'])

    def test_l10_115_h3_retention_types(self):
        refs=[self.ref()];refs[0]['retention']='attribute_transfer'
        p=self.plan(model='minimax_h3',mode='R2V');got=C.compile_video(p,'S01',refs)
        self.assertIn('attribute_transfer',got['fields']['retention_analysis'])
        refs[0]['retention']='fully_copy'
        with self.assertRaises(ValueError):C.compile_video(p,'S01',refs)

    def test_l10_116_h3_direct_edit_source(self):
        edit=dict(source='REF-VID-01',preserve=['geometry'],change=['light'],operation='Change light only.',audio='retain',ending_state='The phone rests still')
        p=self.plan(model='minimax_h3',mode='edit',architecture='REFERENCE EDIT',edit=edit)
        with patch('anim_qa.probe',return_value={'format':{'duration':5}}):
            got=C.compile_video(p,'S01',[self.ref(kind='video',role='edit source')])
        self.assertTrue(got['fields']['summary'].startswith('The target video is an edited version of <Video 1>.'))
        self.assertIn('<Video 1> is the source video for the target video edit.',got['fields']['subject_definitions'])

    def test_l10_117_h3_interface_capability(self):
        got=C.compile_video(self.plan(model='minimax_h3',mode='T2V'),'S01',interface_tasks=['T2VA','I2VA'])
        self.assertEqual(got['task'],'T2VA')
        with self.assertRaises(ValueError):C.compile_video(self.plan(model='minimax_h3',mode='R2V'),'S01',interface_tasks=['T2VA','I2VA'])

    def test_l10_118_h3_file_caps(self):
        refs=[self.ref(n) for n in range(1,10)];got=R.bindings(refs,'minimax_h3','R2V')
        self.assertEqual(len(got),9)
        with self.assertRaises(ValueError):R.bindings(refs+[self.ref(10)],'minimax_h3','R2V')

    def test_l10_119_h3_durations_and_audio_only(self):
        with patch('anim_qa.probe',return_value={'format':{'duration':8}}):
            refs=[self.ref(),self.ref(kind='audio',role='ambience/foley')]
            got=R.bindings(refs,'minimax_h3','R2V')
            self.assertEqual(got[1]['duration'],8)
            with self.assertRaises(ValueError):R.bindings(refs+[self.ref(2,kind='audio',role='ambience/foley')],'minimax_h3','R2V')
            with self.assertRaises(ValueError):R.bindings(refs[1:],'minimax_h3','R2V')

    def test_l10_120_seedance_role_map(self):
        got=C.compile_video(self.plan(model='seedance_2_0'),'S01',[self.ref(field='start_image')],{'REF-IMG-01':'@Image 1'})
        self.assertIn('@Image 1: composition/keyframe; preserve geometry; ignore background.',got['prompt'])
        self.assertTrue(got['preview_only'])

    def test_l10_121_seedance_required_blocks(self):
        got=C.compile_video(self.plan(model='seedance_2_0'),'S01')
        self.assertEqual(list(got['fields']),['REFERENCE_ROLES','TARGET','GLOBAL_CONTINUITY','TIMELINE_SHOTS','CAMERA','AUDIO','END_STATE','HARD_CONSTRAINTS'])

    def test_l10_122_storyboard_inheritance(self):
        refs=[self.ref(role='storyboard')];refs[0]['storyboard']=dict(scale='close',placement='bottom',camera='static',order='first')
        got=C.compile_video(self.plan(model='seedance_2_0'),'S01',refs)
        self.assertIn('Storyboard inheritance:',got['prompt'])
        del refs[0]['storyboard']['order']
        with self.assertRaises(ValueError):C.compile_video(self.plan(model='seedance_2_0'),'S01',refs)

    def test_l10_123_seedance_continuation(self):
        edit=dict(source='REF-VID-01',preserve=['geometry'],change=['time'],operation='Continue motion.',audio='retain',ending_state='The phone rests still')
        p=self.plan(model='seedance_2_0',mode='continuation',architecture='REFERENCE EDIT',edit=edit)
        with patch('anim_qa.probe',return_value={'format':{'duration':5}}):
            got=C.compile_video(p,'S01',[self.ref(kind='video',role='continuation source')])
        self.assertIn('Source ending state: The phone rests still.',got['prompt'])
        self.assertIn('without resetting the scene',got['prompt'])

    def test_l10_124_seedance_total_includes_boundaries(self):
        refs=[self.ref(n,field='start_image' if n==1 else 'end_image' if n==2 else None) for n in range(1,10)]
        with patch('anim_qa.probe',return_value={'format':{'duration':1}}):
            refs += [self.ref(n,kind='video',role='motion/performance') for n in range(1,4)]
            got=R.bindings(refs,'seedance_2_0','FL2V')
            self.assertEqual(len(got),12)
            with self.assertRaises(ValueError):R.bindings(refs+[self.ref(kind='audio',role='ambience/foley')],'seedance_2_0','FL2V')

    def test_l10_125_universal_prose(self):
        got=C.compile_video(self.plan(model='UNIVERSAL'),'S01')
        self.assertNotIn('\n',got['prompt'])
        self.assertIn('Single continuous shot, no cuts.',got['prompt'])
        self.assertTrue(got['preview_only'])

    def test_l10_126_four_scales_compositions(self):
        got=P.build({})
        self.assertEqual({s['scale'] for s in got['shots']},{'wide','medium','close','macro'})
        self.assertTrue(all(s['scale'] in s['framing'] for s in got['shots']))

    def test_l10_127_face_free_in_selected_and_ideas(self):
        got=P.build({})
        self.assertGreaterEqual(sum(s['face_free'] for s in got['shots']),2)
        self.assertGreaterEqual(sum(s['face_free'] for s in got['ideas']),2)

    def test_l10_128_environment_specific(self):
        got=P.build({})
        self.assertTrue(any('environment' in s['tags'] and 'curtain' in s['action'] for s in got['shots']))

    def test_l10_129_synthetic_observable_human_evidence(self):
        got=P.build({})
        self.assertEqual(got['brief']['story_status'],'synthetic_demonstrator')
        self.assertTrue(any('human_evidence' in s['tags'] and 'hand' in s['action'] for s in got['shots']))
        with self.assertRaises(ValueError):P.build({'story_status':'real_customer'})

    def test_l10_130_two_physical_metaphors(self):
        got=P.build({})
        self.assertEqual(len([s for s in got['shots'] if 'metaphor' in s['tags'] and s['contact']!='N/A']),2)

    def test_l10_131_safe_pattern_interrupt(self):
        got=P.build({})
        self.assertTrue(any('pattern_interrupt' in s['tags'] and s['risk']['label']=='LOW' for s in got['shots']))

    def test_l10_132_premium_and_ugc_visuals(self):
        got=P.build({})
        self.assertTrue({'premium','UGC'}<={t for s in got['shots'] for t in s['tags']})
        self.assertIn('sleeve',next(s for s in got['shots'] if 'UGC' in s['tags'])['framing'])

    def test_l10_133_story_function_coverage(self):
        got=P.build({})
        self.assertTrue({'hook','proof','feature','process','human reaction','payoff'}<={s['job'] for s in got['shots']})

    def test_l10_134_transition_pair_vector(self):
        got=P.build({})
        pair=[s for s in got['shots'] if s['id'] in ('S05','S08')]
        self.assertEqual([s['direction'] for s in pair],['right','right'])
        self.assertIn('S05',pair[1]['end'])

    def test_l10_135_no_unbound_thesis(self):
        p=self.plan();p['shots'][0]['thesis']='random city timelapse'
        got=P.check(self.seal(p))
        self.assertIn('script_binding',got['issues'])

    def test_l10_136_explicit_editorial_job(self):
        p=self.plan();p['shots'][0]['job']='decorative'
        got=P.check(self.seal(p))
        self.assertIn('physical_path_or_editorial_job',got['issues'])

    def test_l10_137_verbatim_script_span(self):
        script='Incoming call. Resume work.'
        spans={s['id']:([0,14] if i%2==0 else [15,len(script)]) for i,s in enumerate(B.preset()['ideas'][:10])}
        got=P.build({'script':script,'script_spans':spans})
        self.assertEqual(got['shots'][0]['script_phrase'],'Incoming call.')
        self.assertEqual(got['shots'][1]['script_phrase'],'Resume work.')
        with self.assertRaises(ValueError):P.build({'script':script,'script_spans':{'S01':[0,len(script)]}})

    def test_l10_138_edit_regions_and_audio_policy(self):
        got=P.build({'purpose':'wall_text_background'})
        self.assertEqual(got['shots'][0]['edit']['usable'],[.6,5.4])
        self.assertEqual(got['shots'][0]['edit']['audio'],'remove')
        got['shots'][0]['edit']['speed_ramp']=2
        self.assertIn('edit_region',P.check(self.seal(got))['issues'])

    def test_l10_139_all_twelve_sections_or_refuse(self):
        p=self.plan();got=P.report(p)
        self.assertEqual([line[3] for line in got.splitlines() if line.startswith('## ')],list('ABCDEFGHIJKL'))
        del p['retry']
        with self.assertRaises(ValueError):P.report(p)

    def test_l10_140_surgical_retry_three_defects(self):
        plan=self.plan()
        entities=deepcopy(plan['continuity']['entities'])
        entities[2]['descriptor']='one matte blue unbranded phone with an unreadable screen'
        got=P.revise(plan,'S01','identity/reference mapping',{'entities':entities})
        self.assertEqual(got['continuity']['entities'][2]['descriptor'],entities[2]['descriptor'])
        self.assertEqual(got['shots'],plan['shots'])
        self.assertNotEqual(got['sha256'],plan['sha256'])
        with self.assertRaises(ValueError):P.revise(plan,'S01','identity/reference mapping',{'entities':entities,'camera':'static'})

    def test_l10_141_preflight_mutation(self):
        p=self.plan();got=P.check(p)
        self.assertEqual(got['status'],'PASS')
        p['shots'][0]['camera_moves']=['static','tracking']
        self.assertEqual(P.check(self.seal(p))['status'],'FAIL')


if __name__=='__main__':unittest.main()
