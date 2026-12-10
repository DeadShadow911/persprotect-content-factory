import copy
import struct
import sys
import tempfile
import unittest
from pathlib import Path

HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
import anim
import anim_compile as C
import anim_qa as Q
from factory.tests.test_anim_render import synthetic_layout


class QATests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.base=anim.plan('C02',size=3)[0]

    def test_aggregate_unverified_never_pass(self):
        self.assertEqual(Q.aggregate({}),'UNVERIFIED')
        self.assertEqual(Q.aggregate({'copy':{'status':'PASS'},'text':{'status':'UNVERIFIED'}}),'UNVERIFIED')
        self.assertEqual(Q.aggregate({'copy':{'status':'PASS'},'text':{'status':'FAIL'}}),'FAIL')
        self.assertEqual(Q.aggregate({'copy':{'status':'PASS'}}),'PASS')

    def test_layout_safe_all_ratios_and_templates(self):
        for tid in ('A03','A02','A13'):
            for ratio in ('9:16','4:5','1:1'):
                s=anim.plan('C02',tid=tid,ratio=ratio,size=3,layout_variant='text_only' if tid=='A06' and ratio=='4:5' else None)[0]
                r=Q.layout_qa(s,synthetic_layout(s))
                self.assertEqual(r['status'],'PASS',(tid,ratio,r))
                self.assertEqual(r['profile_status'],'unverified_meta_zones')

    def test_c02_authored_copy_fits_using_packaged_glyph_advances(self):
        # Independent typography check, useful when Chromium is unavailable.
        # Conservative authored glyph advances at the new minima; DOM QA decides
        # the largest hook size and the actual kerning/line bounds.
        from vif_brand import _font_metrics, FONT_DIR
        from anim_compile import TEMPLATES, profiles
        font=profiles()['font_profile']['standard']
        metrics,units=_font_metrics(str(FONT_DIR/'Geist-SemiBold.ttf'))
        for tid in TEMPLATES:
            for ratio in ('9:16','4:5'):
                if tid in ('A16','A17'):
                    # BRIEF-30: C02 has no authored checklist items -> honest refusal;
                    # C15 fit on A16 is checked in test_brief30.
                    with self.assertRaisesRegex(C.Refusal,'missing_role'):anim.plan('C02',tid=tid,ratio=ratio,size=3)
                    continue
                s=anim.plan('C02',tid=tid,ratio=ratio,size=3,layout_variant='text_only' if tid=='A06' and ratio=='4:5' else None)[0]
                for layer in s['layers']:
                    if not layer['copy_ref']:continue
                    role=Q.readability_role(layer)
                    size=88 if role=='hook' else font['body_px'] if role=='body' else font[role+'_px']
                    if layer.get('surface') and role=='cta':size=46
                    inset=136 if layer['type']=='list_item' else 188 if layer['id']=='notification' else 52 if layer['type']=='card' else 24 if role in ('hook','label','kicker') and not layer.get('surface') else 0
                    width=layer['bbox'][2]-inset
                    count,line=1,''
                    for word in s['copy'][layer['copy_ref']].split():
                        candidate=(line+' '+word).strip()
                        advance=sum(metrics.get(ord(c),units) for c in candidate)*size/units
                        if advance>width and line:count+=1;line=word
                        else:line=candidate
                    padding=32 if layer['type'] in ('card','list_item') else (18 if layer.get('surface') else 36) if role=='hook' else 0
                    # Maximum hook boxes are intentionally reflowed in real DOM.
                    # Static height cannot prove/reject the measured body fit.
                    if not (layer.get('flow') and any(l.get('dynamic_height') for l in s['layers'])):
                        self.assertLessEqual(count*size*(1.04 if role=='hook' else 1.12)+padding,layer['bbox'][3],(tid,ratio,layer['id']))

    def test_layout_frame_extreme_zoom_checked(self):
        s=copy.deepcopy(self.base);s['motion_scope']='frame'
        layout=synthetic_layout(s)
        # In-bounds at identity; +5% camera puts top-left outside the profile.
        layout['elements'][0]['bbox']=[90,300,100,40]
        layout['elements'][0]['line_boxes']=[[90,300,100,40]]
        self.assertEqual(Q.layout_qa(self.base,layout)['status'],'PASS')
        r=Q.layout_qa(s,layout)
        self.assertEqual(r['status'],'FAIL')
        self.assertTrue(any('motion extreme' in x for x in r['issues']))

    def test_layout_pinned_text_ignores_camera(self):
        layout=synthetic_layout(self.base)
        layout['elements'][0]['bbox']=[90,300,100,40];layout['elements'][0]['line_boxes']=[[90,300,100,40]]
        self.assertEqual(Q.layout_qa(self.base,layout)['status'],'PASS')

    def test_layout_overflow_font_line_and_missing_elements(self):
        for field,value in [('scrollWidth',2000),('scrollHeight',3000),('font_family','Arial'),('max_lines',0)]:
            l=synthetic_layout(self.base);l['elements'][0][field]=value
            self.assertEqual(Q.layout_qa(self.base,l)['status'],'FAIL',field)
        l=synthetic_layout(self.base);l['elements'].pop()
        self.assertEqual(Q.layout_qa(self.base,l)['status'],'FAIL')
        self.assertEqual(Q.layout_qa(self.base,None)['status'],'UNVERIFIED')

    def test_layout_overlap(self):
        l=synthetic_layout(self.base);l['elements'][1]['bbox']=l['elements'][0]['bbox'][:]
        self.assertEqual(Q.layout_qa(self.base,l)['status'],'FAIL')

    def test_technical_exact_size_frames_and_decode(self):
        info={'streams':[dict(codec_type='video',codec_name='h264',pix_fmt='yuv420p',width=1080,height=1920,
                              sample_aspect_ratio='1:1',avg_frame_rate='30/1',r_frame_rate='30/1',nb_read_frames='450'),
                         dict(codec_type='audio',codec_name='aac',sample_rate='48000',channels=2)],'format':{'duration':'15'}}
        decoded={'ok':True,'blank_frames':[],'blank_verified':True,'faststart':True}
        self.assertEqual(Q.technical_qa(self.base,info,decoded)['status'],'PASS')
        info['streams'][0]['nb_read_frames']='449'
        self.assertEqual(Q.technical_qa(self.base,info,decoded)['status'],'FAIL')
        info['streams'][0]['nb_read_frames']='450';decoded['blank_frames']=[0]
        self.assertEqual(Q.technical_qa(self.base,info,decoded)['status'],'FAIL')
        self.assertEqual(Q.technical_qa(self.base,info,None)['status'],'UNVERIFIED')

    def test_technical_codec_sar_fps_and_audio_refusals(self):
        for field,value in [('codec_name','hevc'),('sample_aspect_ratio','2:1'),('avg_frame_rate','29/1'),('pix_fmt','rgb24')]:
            info={'streams':[dict(codec_type='video',codec_name='h264',pix_fmt='yuv420p',width=1080,height=1920,
                                  sample_aspect_ratio='1:1',avg_frame_rate='30/1',r_frame_rate='30/1',nb_read_frames='450'),
                             dict(codec_type='audio',codec_name='aac',sample_rate='48000',channels=2)],'format':{'duration':'15'}}
            info['streams'][0][field]=value
            self.assertEqual(Q.technical_qa(self.base,info,{'ok':True,'blank_verified':True,'blank_frames':[],'faststart':True})['status'],'FAIL')

    def test_audio_lufs_true_peak_silence_and_unavailable(self):
        m=dict(integrated_lufs=-18,true_peak_dbtp=-1.6,stream_present=True,windows=[{'silent':False}])
        self.assertEqual(Q.audio_qa(m)['status'],'PASS')
        for field,value in [('integrated_lufs',-20),('integrated_lufs',-15),('true_peak_dbtp',-1.4),('stream_present',False),('windows',[{'silent':True}])]:
            self.assertEqual(Q.audio_qa(dict(m,**{field:value}))['status'],'FAIL')
        self.assertEqual(Q.audio_qa(None)['status'],'UNVERIFIED')
        self.assertEqual(Q.audio_qa(dict(m,windows=[]))['status'],'UNVERIFIED')

    def test_ocr_settled_every_reveal_and_final_hold(self):
        times=Q.settled_times(self.base)
        for t in (.3+1/30,2.5+.3+1/30,5+.3+1/30,7.5+.3+1/30,449/30):
            self.assertIn(t,times)
        calls=[]
        def check(media,t,roi,expected,dest):
            calls.append((t,expected));return {'status':'PASS'}
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            r=Q.text_qa(self.base,'fake.mp4',synthetic_layout(self.base),tmp,check)
        self.assertEqual(r['status'],'PASS')
        for text in [self.base['copy'][l['copy_ref']] for l in self.base['layers'] if l['copy_ref'] and l.get('ocr')!='structural']:
            self.assertIn((449/30,text),calls)

    def test_unavailable_ocr_and_wrong_text(self):
        from textcheck import compare_frame
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            r=Q.text_qa(self.base,'fake',synthetic_layout(self.base),tmp,lambda *a:compare_frame(a[3],None))
            self.assertEqual(r['status'],'UNVERIFIED')
            r=Q.text_qa(self.base,'fake',synthetic_layout(self.base),tmp,lambda *a:compare_frame(a[3],['wrong text']))
            self.assertEqual(r['status'],'FAIL')

    def test_mp4_faststart_box_order(self):
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            p=Path(tmp)/'video.mp4'
            box=lambda name:struct.pack('>I4s',8,name)
            p.write_bytes(box(b'ftyp')+box(b'moov')+box(b'mdat'))
            self.assertTrue(Q.mp4_faststart(p))
            p.write_bytes(box(b'ftyp')+box(b'mdat')+box(b'moov'))
            self.assertFalse(Q.mp4_faststart(p))


if __name__=='__main__':unittest.main()

from factory.tests.anim_fixture27 import install
install(globals())
