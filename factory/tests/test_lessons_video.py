"""Offline lesson video contracts; no generation services or network."""
from copy import deepcopy
import hashlib
import os
from pathlib import Path
from unittest.mock import patch
import unittest
from factory.tests.test_hf_cli import Base
from core import read_json,write_json


class Prompts(unittest.TestCase):
    def spec(self):
        return dict(duration=6,ratio='9:16',mode='i2v',camera='dolly',action='the tool presses the surface',
                    subject='a paper card and wooden stamp',scene='a clear tabletop',style='photorealistic',framing='medium shot with whole card visible',lighting='soft side daylight',
                    beats=['contact and acceleration','surface bends with inertia','motion stops'],
                    invariants=['exact text','object count','light'],references=[dict(id='Image1',role='layout')],
                    sound='synchronized material creak; no voice, no music',constraints=['no text morphing','no duplicate tools'])

    def test_model_aware_motion_and_preflight(self):
        """KL.1 KL.2 KL.3 KL.4 KL.5 KL.6 KL.7 KL.8 KL.9 SD.1 SD.2 SD.3 SD.4 SD.5 SD.6 SD.7 SD.8 SD.9 L2.6 L2.7 L2.8 L2.9"""
        import video_prompts as V
        import tempfile
        from factory.tests.test_imagecheck import png
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        frame=Path(tmp.name)/'frame.png';frame.write_bytes(png(9,16))
        for model in ('kling3_0','kling_o3_image_reference','seedance_2_0','seedance_2_5','gemini_omni_flash_1_1'):
            result=V.build(model,self.spec(),media={'image_references':[str(frame)]});s=result['prompt']
            self.assertTrue(result['preflight']['ok']);self.assertIn('[0s]',s);self.assertIn('[1.8s]',s)
            self.assertIn('hold',s);self.assertIn('no voice, no music',s);self.assertIn('no text morphing',s)
            self.assertNotIn('@Image',s) # no invented API tags
            if model.startswith('kling'):self.assertTrue(s.startswith('Immediately'))
            if model.startswith('gemini'):self.assertTrue(s.startswith('<FIRST_FRAME>'));self.assertIn('Do not',s)
            if model.startswith('seedance'):self.assertIn('SHOOTING SCRIPT',s)
        bad=self.spec();bad['references'].append(dict(id='Image1',role='identity'))
        with self.assertRaises(ValueError):V.build('seedance_2_0',bad)
        bad=self.spec();bad['camera']=['dolly','pan']
        with self.assertRaises(ValueError):V.build('kling3_0',bad)
        multi=self.spec();multi['mode']='multishot';result=V.build('seedance_2_5',multi)
        self.assertEqual(result['shot_list'],['wide','medium','close','reaction','final'])
        self.assertIn('single continuous shot',V.build('seedance_2_0',self.spec())['prompt'])


class Paid(Base):
    def make_plan(self,**kw):
        import lesson_models as M
        if 'media' not in kw:
            from factory.tests.test_imagecheck import png
            source=self.out/'frame.png';source.parent.mkdir(parents=True,exist_ok=True);source.write_bytes(png(9,16))
            kw['media']={'image_references':[str(source)]}
        plan=M.plan(dict(model='seedance_2_0',prompt_spec=Prompts().spec(),params={'duration':6},**kw),self.out,self.state)
        # The money test starts from reviewed directions; this is a fixture, not
        # an automatic approval in production. Every monetary assertion below stays.
        import provider_request as G
        bdir=Path(plan['path']).parent;batch=read_json(bdir/'batch.json');item=batch['items'][0]
        payload=G.planned_payload(item,batch,bdir)
        item['request_review']=dict(reviewed_by='human',evidence='Fixture exact video directions reviewed',
            request_sha256=G.digest(G.review_payload(item['model'],payload)),visible_text=[],spoken_text=[],reference_roles=G.reference_roles(item))
        item['request_plan_sha256']=G.plan_hash(item)
        write_json(bdir/'batch.json',batch)
        return dict(batch,path=plan['path'])

    def test_all_models_are_higgsfield_and_prices_are_not_invented(self):
        'L1.21 L1.17 L1.26 L2.13 L2.14: explicit priced HF model route, no subscription switch or invented prices.'
        import lesson_models as M
        self.assertIn('3d_jutsu_angles',M.catalog());self.assertIn('dubbing',M.catalog())
        p=self.make_plan();self.assertIsNone(p['est_credits']);self.assertEqual(p['planning_status'],'quote_required')
        self.assertEqual(self.creates(),[])
        self.assertTrue(all(x['provider']=='higgsfield' for x in M.catalog().values()))
        with self.assertRaises(ValueError):M.plan({'model':'Midjourney','prompt':'x'},self.out,self.state)

    def test_go_amount_quote_ledger_journal_and_unknown_no_retry(self):
        """CALL.7 CALL.8: amount consent cannot be replaced by a cap; unknown outcomes never retry."""
        import lesson_models as M
        p=self.make_plan();bdir=Path(p['path']).parent
        self.vif('ledger','init','--cap','100','--note','fixture Max')
        self.scenario(cost_credits={'seedance_2_0':8},create='garbage',check={'bdir':str(bdir),'state':str(self.state)})
        no=self.vif('submit','--batch',str(bdir));self.assertNotEqual(no.returncode,0);self.assertEqual(self.creates(),[])
        no=self.vif('submit','--batch',str(bdir),'--confirm-credits','7','--note','Max go 7')
        self.assertNotEqual(no.returncode,0);self.assertEqual(self.creates(),[])
        yes=self.vif('submit','--batch',str(bdir),'--confirm-credits','8','--note','Max go 8')
        self.assertEqual(yes.returncode,7,yes.stdout+yes.stderr);self.assertEqual(len(self.creates()),1)
        self.assertTrue([c for c in self.calls() if 'seen_at_create' in c][0]['seen_at_create']['reserved'])
        self.vif('submit','--batch',str(bdir),'--confirm-credits','8','--note','Max go 8')
        self.assertEqual(len(self.creates()),1)

    def test_media_hash_mutation_refuses_even_after_quote(self):
        """L1.17 L1.26: local edit media are content-bound before paid creation."""
        import lesson_models as M
        from factory.tests.test_imagecheck import png
        source=self.out/'source.png';source.parent.mkdir(parents=True);source.write_bytes(png(9,16))
        p=self.make_plan(media={'image_references':[str(source)]});bdir=Path(p['path']).parent
        self.vif('ledger','init','--cap','100','--note','fixture')
        source.write_bytes(b'changed')
        r=self.vif('submit','--batch',str(bdir),'--confirm-credits','20','--note','Max go 20')
        self.assertNotEqual(r.returncode,0);self.assertEqual(self.creates(),[])


if __name__=='__main__':unittest.main()
