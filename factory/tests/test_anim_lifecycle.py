"""Persistence, bound QA/verdicts, L0 and CLI refusal behavior."""
import copy
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
import anim
import anim_compile as C
import anim_qa as Q
import anim_render as R
from core import write_json
from factory import factory as F
from factory.tests.test_anim_render import fake_raster, fake_ffmpeg


class LifecycleTests(unittest.TestCase):
    def test_ids_own_namespace_allocator_and_pack_tamper(self):
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            out=Path(tmp)/'out-anim'
            a=anim.save_pack(anim.plan('C02',size=3),out)
            b=anim.save_pack(anim.plan('C02',size=3),out)
            self.assertTrue(a.name.endswith('001'));self.assertTrue(b.name.endswith('002'))
            pack=anim.load_pack(a)
            self.assertEqual(pack['specs'][1]['variation']['parent_id'],pack['specs'][0]['id'])
            self.assertEqual(len(list((a/'specs').glob('*.json'))),3)
            spec=pack['specs'][0];path=a/'specs'/(spec['id']+'.json')
            changed=copy.deepcopy(spec);changed['audio']['offset_s']=1;write_json(path,changed)
            with self.assertRaisesRegex(C.Refusal,'spec_tamper'):anim.load_pack(a)

    def test_duplicate_ids_refused(self):
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            b=anim.save_pack(anim.plan('C02',size=3),Path(tmp)/'out')
            p=C.read(b/'pack.json');p['specs'][1]['id']=p['specs'][0]['id'];write_json(b/'pack.json',p)
            with self.assertRaisesRegex(C.Refusal,'duplicate_id'):anim.load_pack(b)

    def test_qa_fills_spec_and_retains_resume_keys(self):
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            b=anim.save_pack(anim.plan('C02',size=3),Path(tmp)/'out')
            R.render_batch(b,render_states=fake_raster,run_ffmpeg=fake_ffmpeg,toolchain={'test':1})
            info={'streams':[dict(codec_type='video',codec_name='h264',pix_fmt='yuv420p',width=1080,height=1920,
                                  sample_aspect_ratio='1:1',avg_frame_rate='30/1',r_frame_rate='30/1',nb_read_frames='450'),
                             dict(codec_type='audio',codec_name='aac',sample_rate='48000',channels=2,duration='15')],
                  'format':{'duration':'15'}}
            with patch('anim_qa.decode_evidence',return_value=dict(ok=True,blank_frames=[],blank_verified=True,faststart=True)),\
                 patch('anim_qa.measure_audio',return_value=dict(integrated_lufs=-18,true_peak_dbtp=-2,stream_present=True,windows=[{'silent':False}])):
                results=Q.qa_batch(b,probe=lambda p:info,run_ffmpeg=fake_ffmpeg,check_frame=lambda *a:{'status':'UNVERIFIED'})
            pack=anim.load_pack(b)
            self.assertTrue(all(s['qa']['text']['status']=='UNVERIFIED' for s in pack['specs']))
            self.assertTrue(all(r['rights']['status']=='FAIL' for r in results.values()))
            for s in pack['specs']:self.assertEqual(results[s['id']]['spec_sha256'],C.digest(s))
            self.assertEqual(set(R.render_batch(b,render_states=lambda *a:self.fail('raster called'),run_ffmpeg=lambda *a:self.fail('ffmpeg called'),toolchain={'test':1}).values()),{'cached'})

    def test_missing_render_qa_fail(self):
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            b=anim.save_pack(anim.plan('C02',size=3),Path(tmp)/'out')
            def unavailable(*a):raise OSError('unavailable')
            results=Q.qa_batch(b,probe=unavailable,run_ffmpeg=unavailable,check_frame=lambda *a:{'status':'UNVERIFIED'})
            self.assertTrue(all(r['technical']['status']=='FAIL' for r in results.values()))

    def test_l0_approved_baked_copy_and_editability(self):
        # A synthetic approved source, confined to out/ and removed by the fixture.
        (HERE/'out').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=HERE/'out') as tmp:
            source=Path(tmp);iid='AIF_999_v1_1x1';(source/'img').mkdir()
            (source/'img'/(iid+'.png')).write_bytes(b'fixture PNG (rasterizer is faked)')
            snap,_,_=anim.resolve('C02')
            item=dict(id=iid,concept_ref='C02',copy=snap['copy'])
            write_json(source/'batch.json',{'items':[item]});(source/'approved.txt').write_text(iid+'\n')
            specs=anim.plan('C02',tid='L0',source_id=iid,size=3)
            self.assertFalse(specs[0]['editable_text'])
            self.assertEqual(specs[0]['motion_scope'],'frame')
            self.assertEqual(specs[0]['source']['copy'],item['copy'])
            longer=anim.variant(specs[0],'duration_s',20)
            self.assertEqual(len(longer['keyframes']),600)
            self.assertEqual(longer['source'],specs[0]['source'])
            with self.assertRaisesRegex(C.Refusal,'legacy_not_editable'):
                anim.plan('C02',tid='L0',source_id=iid,size=3,style_profile='ink-dark')
            with self.assertRaisesRegex(C.Refusal,'legacy_not_editable'):anim.variant(specs[0],'hook','H020')
            calls=[]
            def check(media,t,roi,text,dest):calls.append((roi,text));return {'status':'PASS'}
            self.assertEqual(Q.text_qa(specs[0],'fake.mp4',{},source,check)['status'],'PASS')
            self.assertEqual(calls[0][0],[0,0,1080,1920])
            self.assertEqual(calls[0][1],' '.join(specs[0]['source']['expected_strings']))
            item['copy']['hook']='Changed';write_json(source/'batch.json',{'items':[item]})
            with self.assertRaisesRegex(C.Refusal,'legacy_copy_tamper'):C.validate_spec(specs[0])

    def test_l0_foreign_unapproved_and_missing_source(self):
        with self.assertRaisesRegex(C.Refusal,'legacy_source'):anim.plan('C02',tid='L0')
        with self.assertRaisesRegex(C.Refusal,'legacy_unapproved'):anim.plan('C02',tid='L0',source_id='AIF_999_v1_1x1')

    def test_cli_dry_no_id_and_music_list(self):
        from factory.tests.music_fixture38 import fixture
        with fixture():
            self._cli_dry_no_id_and_music_list()

    def _cli_dry_no_id_and_music_list(self):
        before=set(anim.OUT.glob('*')) if anim.OUT.exists() else set()
        buf=io.StringIO()
        with redirect_stdout(buf):self.assertEqual(F.main(['anim','pack','--concept','C02','--dry','--size','3']),0)
        specs=json.loads(buf.getvalue())['specs']
        self.assertTrue(all(s['id'] is None for s in specs))
        self.assertEqual(before,set(anim.OUT.glob('*')) if anim.OUT.exists() else set())
        buf=io.StringIO()
        with redirect_stdout(buf):self.assertEqual(F.main(['anim','music','list']),0)
        self.assertEqual(len(json.loads(buf.getvalue())),4)

    def test_malformed_nested_json_returns_refusal(self):
        s=anim.plan('C02',size=3)[0]
        s['variation']['changed']=[{}]
        with self.assertRaises(C.Refusal):C.validate_spec(s)

    def test_album_and_bound_human_verdict(self):
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            b=anim.save_pack(anim.plan('C02',size=3),Path(tmp)/'out')
            R.render_batch(b,render_states=fake_raster,run_ffmpeg=fake_ffmpeg,toolchain={'test':1})
            buf=io.StringIO()
            with redirect_stdout(buf):self.assertEqual(F.main(['anim','album','--batch',str(b)]),0)
            self.assertEqual(buf.getvalue().count('MEDIA:'),4)
            iid=anim.load_pack(b)['specs'][0]['id']
            with redirect_stdout(io.StringIO()):self.assertEqual(F.main(['anim','verdict','--batch',str(b),'--id',iid,'--v','approve','--reviewer','Max']),0)
            v=C.read(b/'verdicts.json')[iid]
            self.assertEqual(v['media_sha256'],C.file_hash(b/(iid+'.mp4')))
            with redirect_stderr(io.StringIO()):self.assertEqual(F.main(['anim','verdict','--batch',str(b),'--id',iid,'--v','approve','--reviewer','Codex']),4)


if __name__=='__main__':unittest.main()

from factory.tests.anim_fixture27 import install
install(globals())
