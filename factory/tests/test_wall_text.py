"""L10.1–26 executable contracts; all ad-like text below is an isolated test fixture."""
from copy import deepcopy
import io
import json
import math
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import wall_text as W
import wall_text_broll as B
import wall_text_render as R
import wall_text_qa as Q
from core import read_json, write_json
from anim_compile import digest, file_hash, Refusal

# Synthetic validation fixture, never seeded to the real hook bank.
TEXT = ('A quiet phone on the kitchen table can still leave room for questions about unfamiliar calls. '
        'Sometimes the useful shift is simply noticing the difference between hiding a caller and understanding '
        'how phone listings can become another way to reach someone.')


def answers():
    import diagnostic_quiz as quiz
    return dict(product=dict(name='PersProtect', type='web_service', funnel='spam-b', promise=quiz.first_screen('spam-b')['text']),
                persona=dict(id='man_48', age=55, gender='man', situation='at home with a phone'),
                quiet_problem='unfamiliar phone calls', realization='a pause at the kitchen table',
                new_belief='phone listings can be another way to reach someone', platform='instagram', tone='calm_reflective')


class WallText(unittest.TestCase):
    def setUp(self):
        scratch = W.WORKSPACE/'.tmp'
        scratch.mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(prefix='wall52-', dir=scratch)
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root/'presets').mkdir()
        for path in (W.ROOT/'presets').glob('*.json'):
            shutil.copyfile(path, self.root/'presets'/path.name)
        write_json(self.root/'presets/hooks.json', [])
        shutil.copytree(W.ROOT/'assets/fonts', self.root/'assets/fonts')
        data = read_json(W.ROOT/'assets/anim_art/registry.json')
        self.art = next(r for r in data['items'] if r['kind'] == 'background' and r['ratio'] == '9:16')
        write_json(self.root/'assets/anim_art/registry.json', dict(data, items=[self.art]))
        shutil.copyfile(W.ROOT/self.art['file'], self.root/self.art['file'])
        write_json(self.root/'assets/broll/registry.json', dict(schema='persprotect.broll/v1', items=[]))
        self.a = answers()

    def draft(self, text=TEXT, pattern='D', **kw):
        return W.draft(text, pattern, 'spam_calls', self.a, 'human', root=self.root, **kw)

    def approved(self, text=TEXT, pattern='D'):
        rec = self.draft(text, pattern)
        W.review(rec['id'], True, True, True, 'critic-alex', 'Fixture review: observation, no invented experience; mobile viewing still required.', self.root)
        return W.approve(rec['id'], 'max', 'Test-only explicit exact-text approval.', self.root)

    def spec(self, **kw):
        rec = self.approved()
        return W.pack(self.art['art_id'], [rec['id']], root=self.root, **kw)['specs'][0]

    def layout(self, spec):
        x, y, w, h = spec['zones']['safe_box']
        row = dict(text=spec['text'], lines=[[x+20, y+80+i*66, w-40, 64] for i in range(7)],
                   line_texts=[' '.join(spec['text'].split()[i*len(spec['text'].split())//7:(i+1)*len(spec['text'].split())//7]) for i in range(7)],
                   box=[x,y+60,w,530], font_px=spec.get('font_px') or 56, nominal_font_px=spec.get('font_px') or 56,
                   overflow=False, fonts_loaded=True, emoji=[], align=spec['align'], style=spec['style'],
                   text_runs=R.expected_text_runs(spec, W.preset(self.root)),
                   hand_opening=dict(enabled=bool(R.hand_opening(spec,W.preset(self.root)['styles'][spec['style']])[0]),
                                     text=R.hand_opening(spec,W.preset(self.root)['styles'][spec['style']])[0]))
        return dict(desktop=dict(deepcopy(row), width=1080), mobile=dict(deepcopy(row), width=360))

    def info(self, spec):
        c = spec['canvas']
        return dict(streams=[dict(codec_type='video',codec_name='h264',pix_fmt='yuv420p',width=1080,height=1920,
                                 sample_aspect_ratio='1:1',avg_frame_rate=str(c['fps']),r_frame_rate=str(c['fps']),
                                 nb_read_frames=str(c['fps']*c['duration_s']))],format=dict(duration=str(c['duration_s'])))

    def clip(self, seconds=5):
        file = self.root/'assets/broll/test.mp4'
        file.write_bytes(b'test-not-real-mp4')
        sha = file_hash(file)
        row = dict(id='test',file='assets/broll/test.mp4',sha256=sha,source='synthetic unit fixture',generated_by=None,
                   approval=dict(by='max',evidence='test only',sha256=sha),
                   inspection=dict(sha256=sha,full_decode=True,
                                   metadata=dict(width=720,height=1280,duration_s=seconds,fps=30,crop=None),
                                   samples=[dict(ocr_lines=[],frame_sha256='fixture-'+str(n),ocr=dict(status='PASS',ocr_attempts=[
                                       dict(variant=v,ocr_lines=[],image_sha256='fixture',error=None)
                                       for v in ('original','x2','inv_x2','binary_x2','binary_inv_x2')]))
                                       for n in W.preset(self.root)['sample_fractions']]))
        write_json(self.root/'assets/broll/registry.json',dict(schema='persprotect.broll/v1',items=[row]))
        return file

    def test_l10_1_video_background_not_image_lifestyle_and_ingest_checks(self):
        file = self.clip()
        got = B.resolve('test', 30, 'loop', root=self.root)
        self.assertEqual(got['kind'], 'video')
        self.assertEqual(W.background(self.art['art_id'],30,root=self.root)['adaptation'],'moving_image_not_lifestyle_video')
        with self.assertRaisesRegex(Refusal,'clip_too_short'):
            B.resolve('test',30,root=self.root)
        for policy in ('loop','pingpong'):
            spec=self.spec();spec['background']=B.resolve('test',30,policy,root=self.root)
            args=R.background_args(spec,self.root/'clip.mp4')
            self.assertIn('-an',args)
            self.assertNotIn('tpad',' '.join(args))
        file.write_bytes(b'changed')
        with self.assertRaisesRegex(Refusal,'broll_sha_changed'):
            B.resolve('test',30,'loop',root=self.root)

    def test_l10_2_actual_technical_dimensions(self):
        s=self.spec();info=self.info(s)
        dec=dict(ok=True,blank_verified=True,blank_frames=[],faststart=True)
        got=Q.technical(s,info,dec)
        self.assertEqual(got, [])
        info['streams'][0]['width']=720
        self.assertIn('video_width',Q.technical(s,info,dec))
        self.assertIn('full_decode_required',Q.technical(s,self.info(s),None))

    def test_l10_3_preset_durations_and_audio_none(self):
        rec=self.approved()
        for duration in W.preset(self.root)['durations_s']:
            got=W.pack(self.art['art_id'],[rec['id']],duration_s=duration,root=self.root)
            self.assertEqual(got['specs'][0]['canvas']['duration_s'], duration)
            s=got['specs'][0];info=self.info(s)
            info['streams'].append(dict(codec_type='audio'))
            self.assertIn('unexpected_audio',Q.technical(s,info,dict(ok=True,blank_verified=True,blank_frames=[],faststart=True)))
            self.assertIn(str(duration),R.composite_args(s,self.root,self.root))
        with self.assertRaisesRegex(Refusal,'unsupported_duration'):
            W.pack(self.art['art_id'],[rec['id']],duration_s=20,root=self.root)

    def test_l10_4_constant_complete_text_including_last_frame(self):
        s=self.spec()
        times=Q.sample_times(s,self.root)
        self.assertEqual(times[-1], s['canvas']['duration_s']-1/s['canvas']['fps'])
        self.assertEqual(times[0],0)
        self.assertGreaterEqual(len(times),7)
        self.assertEqual(Q.text_issues(TEXT,[TEXT]),[])
        for bad in (TEXT.rsplit(' ',1)[0],TEXT+' someone',TEXT.replace('phone','stone',1)):
            self.assertIn('paragraph_ocr_mismatch',Q.text_issues(TEXT,[bad]))
        self.assertNotIn('enable=', ' '.join(R.composite_args(s,self.root,self.root)))

    def test_l10_5_mobile_dom_lines_overflow_and_no_shrinking(self):
        s=self.spec();layout=self.layout(s)
        got=R.layout_issues(s,layout,self.root)
        self.assertEqual(got, [])
        for name in ('desktop','mobile'):
            for key,value in [('lines',layout[name]['lines']*2),('overflow',True),('nominal_font_px',W.preset(self.root)['min_font_px']-1)]:
                bad=deepcopy(layout);bad[name][key]=value
                self.assertIn('paragraph_overflow',R.layout_issues(s,bad,self.root))

    def test_l10_6_placements_platforms_and_safe_zones(self):
        s=self.spec();layout=self.layout(s)
        got=R.layout_issues(s,layout,self.root)
        self.assertEqual(got, [])
        layout['mobile']['box'][1]=0
        self.assertIn('platform_zone_overlap',R.layout_issues(s,layout,self.root))
        for place in W.preset(self.root)['placements']:
            s['placement']=place
            self.assertIn('align-items:'+('center' if place=='center' else 'flex-start'),R.html_document(s,self.root))
        self.a['platform']='tiktok';s=self.spec()
        self.assertEqual(s['zones']['profile'],'tiktok')
        self.assertEqual(s['zones']['status'],'unverified_platform_zones')

    def test_l10_7_styles_local_fonts_and_temporal_bright_background(self):
        s=self.spec();pages=[]
        for style in W.preset(self.root)['styles']:
            s['style']=style
            got=R.html_document(s,self.root)
            self.assertIn('@font-face', got)
            pages.append(got)
        self.assertEqual(len(set(pages)),4)
        self.assertNotIn('class="hand"',pages[-1])
        self.assertIn('background:#080808',pages[2])
        mask=bytearray([0,0,0,0]*400)
        dark=bytearray([0,0,0,255]*400)
        for y in range(4,16):
            for x in range(8,11):
                q=(y*20+x)*4;mask[q:q+4]=bytes([255]*4);dark[q:q+4]=bytes([255]*4)
        self.assertEqual(Q.contrast((20,20,dark),(20,20,mask),[[0,0,20,20]],4.5)['status'],'PASS')
        self.assertEqual(Q.contrast((20,20,bytearray([255]*1600)),(20,20,mask),[[0,0,20,20]],4.5)['status'],'FAIL')
        (self.root/'assets/fonts/SourceSerif4-Regular.ttf').write_bytes(b'changed')
        with self.assertRaisesRegex(Refusal,'font_missing_or_changed'):
            R.html_document(s,self.root)

    def test_l10_8_independent_sources_and_exact_sha(self):
        a=self.approved();b=self.approved(TEXT.replace('quiet','small'))
        got=W.pack(self.art['art_id'],[a['id'],b['id']],root=self.root)
        self.assertEqual(got['specs'][0]['background'], got['specs'][1]['background'])
        self.assertNotEqual(got['specs'][0]['text_sha256'],got['specs'][1]['text_sha256'])
        s=deepcopy(got['specs'][0]);s['text']=s['text'].lower()
        with self.assertRaisesRegex(Refusal,'spec_or_source_changed'):
            W.validate_spec(s,self.root)
        (self.root/self.art['file']).write_bytes(b'changed')
        with self.assertRaises(Refusal):
            W.validate_spec(got['specs'][0],self.root)

    def test_l10_9_one_unanswered_question_and_preserve_early_answers(self):
        got=W.interview(answers={'tone':'slightly_chaotic','platform':'tiktok'})
        self.assertEqual(got['question']['field'], 'product')
        next_state=W.interview(got,{'product':self.a['product']})
        self.assertEqual(next_state['answers']['tone'],'slightly_chaotic')
        self.assertEqual(next_state['question']['field'],'persona')
        with self.assertRaisesRegex(Refusal,'unknown_interview_field'):
            W.interview(got,{'ignored':'x'})

    def test_l10_10_context_affects_brief_and_product_gate(self):
        got=W.brief(self.a,'spam_calls',self.root)
        self.assertEqual(got['answers']['tone'], self.a['tone'])
        self.assertEqual(got['product']['quiet_problem'],self.a['quiet_problem'])
        for mutate in (lambda a:a['product'].update(promise='invented'),lambda a:a['persona'].update(id='child'),
                       lambda a:a['persona'].update(age=22),lambda a:a['persona'].update(gender='woman'),
                       lambda a:a.update(quiet_problem='fitness',persona=dict(id='man_48',age=55,gender='man',situation='gym'))):
            a=deepcopy(self.a);mutate(a)
            with self.assertRaises(Refusal):W.brief(a,'spam_calls',self.root)

    def test_l10_11_whole_paragraph_lint_not_automatic_naturalness(self):
        got=W.validate_paragraph(TEXT,'D','spam_calls',root=self.root)
        self.assertEqual(got['semantic_status'], 'requires_named_review')
        for suffix in (' Buy now.', ' Your data is exposed.', ' Calls will stop.', ' Actor portrayal.', ' Get free removal.'):
            with self.assertRaises(ValueError):W.validate_paragraph(TEXT+suffix,'D','spam_calls',root=self.root)

    def test_l10_12_paragraph_no_lists_typographic_newline_retained(self):
        text=TEXT.replace(' kitchen','\nkitchen')
        got=W.validate_paragraph(text,'D','spam_calls',root=self.root)
        self.assertEqual(got['text_sha256'], W.text_sha(text))
        for t in (TEXT.replace(' kitchen','\n\nkitchen'),'- '+TEXT,'1. '+TEXT,TEXT+' 2. ending','• '+TEXT):
            with self.assertRaisesRegex(Refusal,'one_paragraph_no_lists'):
                W.validate_paragraph(t,'D','spam_calls',root=self.root)

    def test_l10_13_reading_time_uses_preset_formula(self):
        p=W.preset(self.root)
        for bound in p['reading_s']:
            text=' '.join(['phone']*int(bound*p['reading_wps']))
            got=W.validate_paragraph(text,'D','spam_calls',root=self.root)
            self.assertEqual(got['reading_s'], len(text.split())/p['reading_wps'])
        for count in (math.ceil(p['reading_s'][0]*p['reading_wps'])-1,math.floor(p['reading_s'][1]*p['reading_wps'])+1):
            with self.assertRaisesRegex(Refusal,'reading_time'):
                W.validate_paragraph(' '.join(['phone']*count),'D','spam_calls',root=self.root)

    def test_l10_14_emoji_graphemes_missing_font_and_pixels(self):
        got=W.emoji_spans('👩🏽‍💻🇺🇸👍🏿1️⃣')
        self.assertEqual(len(got), 4)
        for emoji in ('🙂','👩🏽‍💻','🇺🇸','👍🏿','1️⃣'):
            with self.assertRaisesRegex(Refusal,'emoji_font_missing'):
                W.validate_paragraph(TEXT+' '+emoji,'D','spam_calls',root=self.root)
        with self.assertRaisesRegex(Refusal,'too_many_emoji'):
            W.validate_paragraph(TEXT+' 🙂🙂🙂','D','spam_calls',root=self.root)
        full=(4,4,bytearray([255,20,50,255]*16));empty=(4,4,bytearray([0,0,0,255]*16))
        region=[dict(text='🙂',box=[0,0,4,4])]
        self.assertEqual(Q.emoji_pixels('🙂',full,full,empty,region,0),[])
        self.assertIn('emoji_pixels_missing_or_changed',Q.emoji_pixels('🙂',empty,full,empty,region,0))

    def test_l10_15_case_exact_approval_and_one_character_revocation(self):
        got=self.approved()
        self.assertEqual(W.paragraph(got['id'],self.root)['text'], TEXT)
        bank=read_json(self.root/'presets/hooks.json');bank[0]['text']=TEXT.lower();write_json(self.root/'presets/hooks.json',bank)
        with self.assertRaisesRegex(Refusal,'paragraph_changed'):
            W.paragraph(got['id'],self.root)

    def pattern_gate(self, pattern):
        with self.assertRaisesRegex(Refusal,'first_person_experience_requires_max'):
            W.validate_paragraph(TEXT,pattern,'spam_calls',root=self.root)
        p=W.preset(self.root)
        p['max_decisions']['first_person_experience']='28.10.2026 Max: confirmed test story and permission; fixture only.'
        write_json(self.root/'presets/wall_text.json',p)
        return W.validate_paragraph(TEXT,pattern,'spam_calls',root=self.root)

    def test_l10_16_pattern_a_requires_dated_max_basis(self):
        got=self.pattern_gate('A')
        self.assertEqual(got['pattern'], 'A')
        p=W.preset(self.root);p['max_decisions']['first_person_experience']='01.01.2999 Max: future';write_json(self.root/'presets/wall_text.json',p)
        with self.assertRaisesRegex(Refusal,'first_person_experience_requires_max'):
            W.validate_paragraph(TEXT,'A','spam_calls',root=self.root)

    def test_l10_17_pattern_b_not_legacy_bab(self):
        got=self.pattern_gate('B')
        self.assertEqual(got['pattern'], 'B')
        with self.assertRaisesRegex(Refusal,'unknown_pattern'):
            W.validate_paragraph(TEXT,'BAB','spam_calls',root=self.root)

    def test_l10_18_c_still_needs_meaning_review_and_no_viewer_diagnosis(self):
        got=W.validate_paragraph(TEXT,'C','spam_calls',root=self.root)
        self.assertEqual(got['semantic_status'], 'requires_named_review')
        r=self.draft(pattern='C')
        with self.assertRaisesRegex(Refusal,'review_required_or_rework'):
            W.approve(r['id'],'max','test approval',self.root)
        with self.assertRaises(ValueError):
            W.validate_paragraph(TEXT+' Your data is exposed.','C','spam_calls',root=self.root)

    def test_l10_19_d_first_person_detector_outside_quotes(self):
        got=W.validate_paragraph(TEXT,'D','spam_calls',root=self.root)
        self.assertEqual(got['pattern'], 'D')
        for prefix in ('I was here. ',"I'm here. ","I've noticed. ",'My phone. ','For me. ','We used this. '):
            with self.assertRaisesRegex(Refusal,'first_person_experience_requires_max'):
                W.validate_paragraph(prefix+TEXT,'D','spam_calls',root=self.root)
        for text in ('time and memories','The sign says "I was here".',"The label 'my phone' is quoted.",'The word “I” is quoted.'):
            self.assertFalse(W.first_person(text))

    def test_l10_20_pattern_e_real_basis_not_emotional_label(self):
        got=self.pattern_gate('E')
        self.assertEqual(got['pattern'], 'E')
        p=W.preset(self.root);p['max_decisions']['first_person_experience']='Max approved';write_json(self.root/'presets/wall_text.json',p)
        with self.assertRaisesRegex(Refusal,'first_person_experience_requires_max'):
            W.validate_paragraph(TEXT,'E','spam_calls',root=self.root)

    def test_l10_21_five_independent_approved_texts_honest_pattern_coverage(self):
        ids=[self.approved(TEXT.replace('quiet',word),'C' if n%2 else 'D')['id'] for n,word in enumerate(['quiet','plain','small','familiar','ordinary'])]
        got=W.pack(self.art['art_id'],ids,root=self.root)
        self.assertEqual(len(got['specs']), 5)
        self.assertEqual(got['unavailable_patterns'],['A','B','E'])
        with self.assertRaisesRegex(Refusal,'pack_size_or_duplicate'):
            W.pack(self.art['art_id'],ids+[ids[0]],root=self.root)
        from prompt_builder import load_presets
        self.assertEqual(load_presets(self.root/'presets')['hooks'],[])

    def test_l10_22_hashtags_at_source_and_extra_text_in_frame(self):
        got=Q.text_issues(TEXT,[TEXT])
        self.assertEqual(got, [])
        self.assertIn('extra_hashtag',Q.text_issues(TEXT,[TEXT+' #privacy']))
        self.assertIn('paragraph_ocr_mismatch',Q.text_issues(TEXT,[TEXT,'Actor portrayal']))
        with self.assertRaisesRegex(Refusal,'hashtags_forbidden'):
            self.draft(TEXT+' #privacy')

    def test_l10_23_optional_ending_full_text_approval_no_cta(self):
        ending='For another quiet evening.'
        p=W.preset(self.root)
        p['soft_endings']=[dict(text=ending,sha256=W.text_sha(ending),decision='28.10.2026 Max: fixture ending approved.')]
        write_json(self.root/'presets/wall_text.json',p)
        got=self.draft(TEXT+' '+ending,soft_ending=ending)
        self.assertEqual(got['text'], TEXT+' '+ending)
        with self.assertRaisesRegex(Refusal,'soft_ending_unapproved'):
            self.draft(TEXT+' Another ending.',soft_ending='Another ending.')
        selling='Subscribe now.';p['soft_endings']=[dict(text=selling,sha256=W.text_sha(selling),decision='28.10.2026 Max: fixture')];write_json(self.root/'presets/wall_text.json',p)
        with self.assertRaisesRegex(Refusal,'cta_not_allowed'):
            self.draft(TEXT+' '+selling,soft_ending=selling)

    def test_l10_24_named_review_rework_and_generic_hook_cannot_bypass(self):
        r=self.draft()
        got=W.review(r['id'],True,False,True,'critic-alex','Needs a better observation.',self.root)
        self.assertFalse(got['use'])
        with self.assertRaisesRegex(Refusal,'review_required_or_rework'):
            W.approve(r['id'],'max','fixture',self.root)
        with self.assertRaisesRegex(Refusal,'named_reviewer'):
            W.review(r['id'],True,True,True,'auto','automatic',self.root)
        import cp_commands
        with self.assertRaisesRegex(ValueError,'wall_text requires'):
            cp_commands.approve_hook(r['id'],'max',root=self.root)

    def test_l10_25_pack_freezes_every_visual_except_paragraph(self):
        from factory.tests.test_wall_text_fix1 import MetricPage, maximum_text
        self.a['platform']='tiktok'
        a=self.approved();b=self.approved(maximum_text(W.preset(self.root)))
        got=W.pack(self.art['art_id'],[a['id'],b['id']],style='outline',root=self.root)
        self.assertEqual(W.shared(got['specs'][0]), W.shared(got['specs'][1]))
        individual=[R.fit_layout(MetricPage(s,self.root),s,self.root)['desktop']['nominal_font_px'] for s in got['specs']]
        self.assertEqual(individual,[55,52])
        def preflight(specs, root):
            return R.fit_pack_layout([MetricPage(s,root) for s in specs],specs,root)
        with patch.object(R,'preflight',side_effect=preflight):
            folder=W.save_pack(got,self.root/'batch',self.root)
        got=read_json(folder/'pack.json')
        self.assertEqual(W.load_pack(folder,self.root),got)
        self.assertEqual(got['specs'][0]['font_px'],52)
        self.assertEqual([s['font_px'] for s in got['specs']],[52,52])
        for s in got['specs']:
            layout=R.fit_layout(MetricPage(s,self.root),s,self.root)
            self.assertEqual(R.layout_issues(s,layout,self.root),[])
            write_json(folder/s['id']/'layout.json',layout)
            layout['mobile']['nominal_font_px']=53
            layout['mobile']['font_px']=53
            self.assertIn('pack_font_mismatch',R.layout_issues(s,layout,self.root))
        changed=deepcopy(got);changed['specs'][1]['font_px']=53
        changed['pack_sha256']=digest({k:v for k,v in changed.items() if k!='pack_sha256'})
        write_json(folder/'pack.json',changed)
        with self.assertRaisesRegex(Refusal,'pack_constants_changed'):W.load_pack(folder,self.root)
        bad=deepcopy(got);bad['specs'][1]['motion']['to']=1.2;bad['pack_sha256']=digest({k:v for k,v in bad.items() if k!='pack_sha256'});write_json(folder/'pack.json',bad)
        with self.assertRaises(Refusal):W.load_pack(folder,self.root)

    def test_l10_26_hypotheses_not_measured_no_ctr_claim(self):
        import lesson_hypothesis as H
        approved=self.approved()
        got=H.plan('L10',approved['id'],'spam_calls','same subscription',root=self.root)
        self.assertEqual(got['variants'], ['wall_text','character_text'])
        self.assertFalse(got['automatic_launch'])
        report=H.report('L10',self.root/'state',preset_dir=self.root/'presets')
        self.assertIn('not_measured',report['not_measured'])
        a=self.approved();b=self.approved(TEXT.replace('quiet','small'))
        data=W.pack(self.art['art_id'],[a['id'],b['id']],root=self.root)
        folder=self.root/'batch';write_json(folder/'pack.json',data)
        hyp=H.wall_plan(folder,'same subscription',root=self.root)
        self.assertEqual(hyp['stage'],'paragraph')
        with patch.object(W,'load_pack',return_value=dict(data,specs=data['specs'][:1])):
            with self.assertRaises(ValueError):H.wall_plan(self.root/'batch','same subscription')
        with self.assertRaisesRegex(Refusal,'paragraph_not_found'):
            H.plan('L10','H999','spam_calls','same subscription',root=self.root)

    def test_paths_fonts_and_unattended_fail_closed(self):
        with self.assertRaisesRegex(Refusal,'outside_workspace'):W.local(W.WORKSPACE.parent/'escape.json')
        r=self.draft()
        with patch.dict(os.environ,FACTORY_UNATTENDED='1'):
            with self.assertRaises(Refusal):W.approve(r['id'],'max','fixture',self.root)
        self.assertFalse(W.decision('31.02.2026 Max: invalid calendar date'))

    def test_broll_metadata_crop_approval_and_ocr_failures(self):
        info=dict(streams=[dict(codec_type='video',width=1920,height=1080,avg_frame_rate='30',duration='5')],format={})
        with self.assertRaisesRegex(Refusal,'broll_crop_required'):B.metadata(info)
        info['streams'][0].update(width=2560,height=1440)
        self.assertEqual(B.metadata(info,'center_cover')['crop'],'center_cover')
        info['streams'][0]['tags']={'rotate':'90'}
        with self.assertRaisesRegex(Refusal,'broll_rotation'):B.metadata(info,'center_cover')
        file=self.clip()
        data=read_json(self.root/'assets/broll/registry.json');data['items'][0]['approval']={};write_json(self.root/'assets/broll/registry.json',data)
        with self.assertRaisesRegex(Refusal,'broll_unapproved'):B.record('test',self.root)
        def runner(args):
            if args[-1] != '-':Path(args[-1]).write_bytes(b'fixture image')
        with patch('anim_qa.probe',return_value=dict(streams=[dict(codec_type='video',width=720,height=1280,avg_frame_rate='30',duration='5')])),patch('anim_render.run_ffmpeg',side_effect=runner),patch('textcheck.ocr',return_value=['visible label']):
            with self.assertRaisesRegex(Refusal,'broll_contains_text'):B.inspect_file(file,root=self.root)

    def test_lifecycle_mock_qa_never_approves_export_and_binds_every_file(self):
        from factory.tests.test_imagecheck import png
        import subprocess
        a=self.approved();b=self.approved(TEXT.replace('quiet','small'))
        data=W.pack(self.art['art_id'],[a['id'],b['id']],root=self.root)
        with patch.object(R,'preflight',return_value=56):
            batch=W.save_pack(data,self.root/'batch',self.root)
        data=W.load_pack(batch,self.root)
        calls=[]
        def raster(spec,folder):
            for name in ('layer.png','backdrop.png','glyph-mask.png','emoji-mask.png'):(folder/name).write_bytes(png(20,20))
            return self.layout(spec)
        def runner(argv):
            calls.append(argv)
            dest=Path(argv[-1]);dest.write_bytes(png(20,20) if dest.suffix=='.png' else b'synthetic unit video')
            return subprocess.CompletedProcess(argv,0,b'',b'')
        rendered=R.render_batch(batch,self.root,raster,runner)
        self.assertFalse(rendered['live'])
        self.assertEqual(len([c for c in calls if 'zoompan' in ' '.join(c)]),1)
        self.assertTrue(Path(W.album(batch,self.root)).is_file())
        s=data['specs'][0];folder=batch/s['id']
        with patch('anim_qa.decode_evidence',return_value=dict(ok=True,blank_verified=True,blank_frames=[],faststart=True)),patch.object(Q,'contrast',return_value=dict(status='PASS')),patch.object(Q,'paragraph_ocr',return_value=dict(status='PASS',issues=[])):
            qa=Q.qa_one(s,folder,self.root,runner,lambda file:[s['text']],lambda file:self.info(s))
        self.assertEqual(qa['status'],'UNVERIFIED')
        write_json(folder/'qa.json',dict(qa,status='PASS',live=True))
        self.assertIn('UNVERIFIED',Path(W.album(batch,self.root)).read_text(encoding='utf-8'))
        with self.assertRaisesRegex(Refusal,'live_qa_required'):
            W.verdict(batch,s['id'],'approve','max','unit-only decision',self.root)
        with self.assertRaisesRegex(Refusal,'human_decision_required'):
            W.verdict(batch,s['id'],'approve','agent','automatic',self.root)
        with self.assertRaisesRegex(Refusal,'no_approved_renders'):
            W.export(batch,self.root)
        rejection=W.verdict(batch,s['id'],'reject','max','Reject this test render.',self.root)
        self.assertEqual(rejection['verdict'],'reject')
        manifest=read_json(folder/'render.json')
        (folder/'layer.png').write_bytes(png(21,20))
        with self.assertRaisesRegex(Refusal,'render_file_changed'):
            Q.provenance(s,manifest,folder,self.root)

    def test_cli_interview_draft_review_and_legacy_limits(self):
        from factory import factory as F
        from contextlib import redirect_stdout
        parser=F.build_parser()
        for action in ('render','qa','album','export'):
            args=parser.parse_args(['wall-text',action,'--batch',str(self.root/'batch')])
            self.assertTrue(callable(args.fn))
        session=self.root/'interview.json'
        with redirect_stdout(io.StringIO()):
            self.assertEqual(F.main(['wall-text','interview','--session',str(session),'--answers',json.dumps({'tone':'slightly_chaotic'})]),0)
        self.assertEqual(read_json(session)['question']['field'],'product')
        import anim
        with self.assertRaises(ValueError):anim.plan('C02',size=5)
        with self.assertRaises(ValueError):anim.plan('C02',duration_s=30)

    def test_surface_hero_geometry_is_not_assumed_suitable(self):
        s=self.spec();layout=self.layout(s)
        s['background'].update(role='hero',protected_roi=[.4,.15,.2,.15],negative_space_roi=[.05,.1,.85,.75])
        self.assertEqual(R.layout_issues(s,layout,self.root),[])
        s['background']['negative_space_roi']=[.8,.1,.1,.2]
        self.assertIn('art_hero_text_outside_negative_space',R.layout_issues(s,layout,self.root))
        s['background'].update(role='surface',protected_roi=[.8,.1,.1,.2])
        self.assertIn('art_surface_text_outside',R.layout_issues(s,layout,self.root))

    def test_hypothesis_exact_export_filename_join_not_fuzzy_hook(self):
        import lesson_hypothesis as H
        iid='WT_0123456789ab_H001'
        state=self.root/'state'
        write_json(state/'wall-text/registry.json',dict(items={iid:dict(format='wall_text',angle='spam_calls',hook_id='H001',
            text_sha256='exact',pack_sha256='pack',file=str(self.root/(iid+'.mp4')))}))
        rows=[dict(name=iid+'.mp4',spend=120,purchases=2),dict(name='H001.mp4',spend=900,purchases=9)]
        got=H.wall_rows(dict(files=rows),state)
        self.assertEqual(len(got),1)
        self.assertEqual(got[0]['spend'],120)
        self.assertEqual(H.group(got)['cpa'],60)

    def test_emoji_pixels_cannot_pass_by_matching_only_the_black_box(self):
        frame=bytearray([0,0,0,255]*400)
        layer=bytearray(frame)
        mask=bytearray([0,0,0,0]*400)
        for y in range(5,10):
            for x in range(5,10):
                q=(y*20+x)*4;layer[q:q+4]=bytes([250,100,0,255]);mask[q:q+4]=bytes([255]*4)
        got=Q.emoji_pixels('🙂',(20,20,frame),(20,20,layer),(20,20,frame),[dict(text='🙂',box=[0,0,20,20])],0,(20,20,mask))
        self.assertIn('emoji_pixels_missing_or_changed',got)

    def test_local_font_cmap_blocks_silent_os_emoji_fallback(self):
        raw=(self.root/'assets/fonts/Geist-SemiBold.ttf').read_bytes()
        self.assertTrue(W.font_has_codepoint(raw,ord('A')))
        self.assertFalse(W.font_has_codepoint(raw,ord('🙂')))
        p=W.preset(self.root)
        p['emoji_font']=dict(p['fonts']['sans'],verified_glyphs={'🙂':'0'*64})
        write_json(self.root/'presets/wall_text.json',p)
        with self.assertRaisesRegex(Refusal,'emoji_font_missing'):
            self.draft(TEXT+' 🙂')


if __name__ == '__main__':
    unittest.main()
