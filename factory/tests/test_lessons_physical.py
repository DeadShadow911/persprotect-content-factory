"""Physical-hook causal pipeline, actual-frame QC and avatar drafts. Services injected."""
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from factory.tests.test_brief38 import Base
from factory.tests.test_imagecheck import png
from core import read_json,write_json
from prompt_builder import load_presets,build_concept_prompt


class Physical(Base):
    def locked(self):
        import physical_hook as P
        start=P.start('spam_calls');hook=start['hooks'][0]['id']
        return P.lock('spam_calls',hook,'paper_press')

    def test_bank_options_contract_grade_and_eleven_sections(self):
        """L4.1 L4.2 L4.3 L4.4 L4.5 L4.6 L4.10 L4.11 L4.12 L4.13 L4.14 L4.15 L4.16 L4.17 L4.18"""
        import physical_hook as P
        s=P.start('spam_calls');self.assertTrue(5<=len(s['angles'])<=7);self.assertTrue(7<=len(s['hooks'])<=10)
        self.assertTrue(5<=len(s['systems'])<=7)
        card=self.locked();self.assertEqual(card['grade'],'GREEN');self.assertEqual(card['model'],'seedance_2_0')
        for field in P.CONTRACT:self.assertTrue(card['motion_contract'][field])
        prompt=P.image_prompt(card)
        self.assertEqual([k for k in P.SECTIONS if k in prompt],P.SECTIONS)
        self.assertIn('No other text anywhere',prompt);self.assertIn(card['hook'],prompt)
        self.assertNotIn('nano_banana',prompt);self.assertIn('pre-action',prompt)
        bad=deepcopy(card);bad['complexity']['contacts']=2;self.assertEqual(P.grade(bad)['grade'],'RED')
        with self.assertRaises(ValueError):P.image_prompt(bad)
        with self.assertRaises(ValueError):P.lock('spam_calls','unapproved new ad line','paper_press')
        proven=deepcopy(card);proven['complexity']['secondary']=4
        self.assertEqual(P.grade(proven)['grade'],'YELLOW')
        with self.assertRaises(ValueError):P.image_prompt(proven)
        proven['risk_evidence']='Max: accept the extra complexity';self.assertIn('HERO OBJECT',P.image_prompt(proven))

    def test_keyframe_free_compiles_and_frame_qc_controls_video(self):
        'SD.7 L4.6 L4.7 L4.8 L4.9: actual image replaces imagined geometry; blocking vs cosmetic; one model prompt.'
        import physical_hook as P
        card=self.locked();b=P.keyframe(card,self.out,self.state);it=b['items'][0]
        self.assertEqual(it['model'],'chatgpt_imagegen');self.assertEqual(it['est_credits'],0)
        self.assertEqual(build_concept_prompt(load_presets(),it['effective_snapshot']),it['prompt'])
        image=self.root/'frame.png';image.write_bytes(png(3,3))
        def fake(prompt,attachments,state,**kw):
            self.assertEqual(attachments,[image]);self.assertIn('actual',prompt)
            mc=deepcopy(card['motion_contract']);mc['contact']='visible lower-left contact'
            return dict(checks={k:True for k in P.QC_CHECKS},contract=mc,keep=['text','shape'],risk=['minor reflection'],cosmetic=['minor reflection'],blocking=[],grade='GREEN')
        qc=P.qc(card,image,self.state,runner=fake);self.assertEqual(qc['status'],'PASS')
        self.assertEqual(qc['video_handoff']['model'],'seedance_2_0')
        self.assertIn('visible lower-left contact',qc['video_handoff']['prompt'])
        self.assertIn('SHOOTING SCRIPT',qc['video_handoff']['prompt'])
        video=P.video_spec(card,qc,image);self.assertIn('visible lower-left contact',video['prompt_spec']['action'])
        self.assertEqual(video['model'],'seedance_2_0');self.assertIn('no voice, no music',video['prompt_spec']['sound'])
        bad=deepcopy(qc);bad['blocking']=['unreadable hook'];bad['status']='FIX FIRST'
        with self.assertRaises(ValueError):P.video_spec(card,bad,image)
        image.write_bytes(png(4,4))
        with self.assertRaises(ValueError):P.video_spec(card,qc,image)
        revision=P.revise(card,['contact slides instead of pressing'],['text','lighting'])
        self.assertEqual(revision['model'],card['model']);self.assertIn('Preserve',revision['prompt'])


class Avatar(Base):
    def test_conversation_speakers_ctas_captions_and_approval(self):
        'CALL.8 L1.26 L2.6 L2.8 L2.9 L2.1 L2.2 L2.3 L2.4 L2.5 L2.10 L2.11 L2.12 L2.15 L2.16 L2.17'
        import lesson_avatar as A
        fake=lambda *a,**kw:dict(lines=['Well, I checked my phone.','I mean, I checked the number.','Then I took a look.'],
                                 ctas=['Take the free check','See how it works','Check your phone now'],
                                 captions=['I checked my phone','I checked the number','Then I took a look'],
                                 room_acoustics='quiet kitchen, close mic, faint room reflection',self_correction=1,
                                 sections=[dict(role=r,text=t) for r,t in zip(A.STRUCTURE,[
                                     'Well, I checked my phone.','I mean, I checked the number.',
                                     'We send removal requests for you.','Re-checked every 30 days','See how it works'])])
        options=A.draft('spam_calls','not sure',self.state,runner=fake)
        self.assertEqual(len(options['speakers']),3)
        draft=A.select_speaker(options,0,self.state,runner=fake)
        self.assertEqual(len(draft['speakers']),1);self.assertEqual(len(draft['ctas']),3)
        self.assertFalse(draft['use']);self.assertEqual(draft['status'],'draft');self.assertIn('picture',draft['layout'])
        with self.assertRaises(ValueError):A.approve(draft,'')
        approved=A.approve(draft,'Max: this script, speaker 1 and CTA 2 are approved',speaker=0,cta=1)
        self.assertEqual(approved['selected_cta'],1)
        with self.assertRaises(ValueError):A.approve(draft,'Max approve',cta=3)
        frame=self.root/'actor.png';frame.write_bytes(png(2,2));audio=self.root/'voice.wav';audio.write_bytes(b'fake wave')
        spec=A.stage(approved,'lipsync',{'image':str(frame),'audio':str(audio)})
        self.assertEqual(spec['model'],'sync_so');self.assertIn('quiet kitchen',spec['prompt'])
        self.assertIn(draft['ctas'][1],spec['prompt']);self.assertIn(draft['ctas'][1],spec['copy_approval']['copy'])
        self.assertIn('avoid golden hour',spec['prompt'])
        self.assertEqual(A.stage(approved,'angles',{'image':str(frame)})['model'],'3d_jutsu_angles')
        self.assertEqual(A.stage(approved,'voice_change',{'audio':str(audio)})['model'],'voice_change')
        bad=deepcopy(approved);bad['lines'].append('New unsupported promise')
        with self.assertRaises(ValueError):A.stage(bad,'lipsync',{'image':str(frame),'audio':str(audio)})
