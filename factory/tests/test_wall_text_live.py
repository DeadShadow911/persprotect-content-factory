"""Real Chromium/ffmpeg/Windows OCR; Claude runs FACTORY_TEST_WALL_LIVE=1.

No mocks at media/OCR boundaries. Fixtures and approvals exist only in .tmp.
No downloads, provider requests or paid generation.
"""
from copy import deepcopy
import os
import shutil
import tempfile
import time
import unittest

from factory.tests import test_wall_text as fixtures
from factory.tests.test_wall_text_fix1 import maximum_text
TEXT = fixtures.TEXT
from core import read_json, write_json
import wall_text as W
import wall_text_render as R
import wall_text_qa as Q
import wall_text_broll as B
from anim_render import run_ffmpeg, ChromiumStates
from anim_compile import file_hash, Refusal


@unittest.skipUnless(os.environ.get('FACTORY_TEST_WALL_LIVE') == '1',
                     'real Chromium/ffmpeg/OCR: Claude must set FACTORY_TEST_WALL_LIVE=1')
class LiveWall(unittest.TestCase):
    setUp = fixtures.WallText.setUp
    draft = fixtures.WallText.draft
    approved = fixtures.WallText.approved

    def save(self, ids, **kw):
        return W.save_pack(W.pack(self.art['art_id'],ids,root=self.root,**kw),self.root/'out',self.root)

    def assert_qa(self, batch, result):
        evidence = batch
        if result['status'] != 'PASS':
            # Temporary fixture banks are cleaned even on assertion failure.
            # Keep the complete failing pack (qa.json + frames + layout + media).
            parent = W.ROOT/'test52-results/live-failures'
            parent.mkdir(parents=True, exist_ok=True)
            evidence = W.local(tempfile.mkdtemp(prefix=batch.name+'-', dir=parent)) / batch.name
            shutil.copytree(batch, evidence)
        self.assertEqual(result['status'], 'PASS', f'QA evidence: {evidence}; issues: {[r["issues"] for r in result["results"]]}')

    def test_all_styles_are_different_real_pixels_and_full_decode_durations(self):
        rec=self.approved()
        layers=set()
        for style in W.preset(self.root)['styles']:
            batch=self.save([rec['id']],style=style)
            R.render_batch(batch,self.root)
            result=Q.qa_batch(batch,self.root)
            self.assert_qa(batch, result)
            layers.add(file_hash(batch/rec['id']/'layer.png'))
        self.assertEqual(len(layers),4)
        for duration in W.preset(self.root)['durations_s']:
            batch=self.save([rec['id']],style='box',duration_s=duration,placement='upper_third')
            R.render_batch(batch,self.root)
            result=Q.qa_batch(batch,self.root)
            self.assert_qa(batch, result)
            self.assertEqual(result['results'][0]['samples'][0]['time_s'],0)
            with self.assertRaisesRegex(Refusal,'no_approved_renders'):W.export(batch,self.root)
            W.verdict(batch,rec['id'],'approve','max','Test fixture viewed by live-test operator; not production approval.',self.root)
            self.assertTrue(W.local(W.export(batch,self.root)).is_dir())

    def test_actual_bright_moving_video_loop_pingpong_ocr_and_last_frame(self):
        file=self.root/'moving.mp4'
        run_ffmpeg(['ffmpeg','-v','error','-y','-f','lavfi','-i',
                    'nullsrc=s=720x1280:r=30,geq=r=128+127*sin(X/80+T*2):g=128+127*sin(Y/90+T*3):b=128+127*sin((X+Y)/90+T)',
                    '-t','3','-an','-c:v','libx264','-pix_fmt','yuv420p',str(file)])
        row=B.add('bright',file,'local synthetic moving QA fixture','ffmpeg','max','test-only text-free clip approval',root=self.root)
        self.assertEqual(row['inspection']['samples'][0]['ocr_lines'],[])
        rec=self.approved()
        for repeat in ('loop','pingpong'):
            data=W.pack('broll:bright',[rec['id']],style='box',repeat=repeat,root=self.root)
            batch=W.save_pack(data,self.root/'out',self.root)
            R.render_batch(batch,self.root)
            result=Q.qa_batch(batch,self.root)
            self.assert_qa(batch, result)
        with self.assertRaisesRegex(Refusal,'clip_too_short'):
            W.pack('broll:bright',[rec['id']],root=self.root)

    def test_real_dom_40_65_90_words_long_word_mobile_and_mutated_video(self):
        base=TEXT.split()
        baseline=W.preset(self.root)
        for count in (40,65,90):
            text=' '.join((base*3)[:count])
            p=W.preset(self.root)
            if not p['reading_s'][0] <= count/p['reading_wps'] <= p['reading_s'][1]:
                with self.assertRaisesRegex(Refusal,'reading_time'):self.approved(text)
                # A local fixture-only speed permits exercising the DOM for
                # long samples; it never changes the shipping reading policy.
                p['reading_wps']=count/p['reading_s'][1]
                write_json(self.root/'presets/wall_text.json',p)
            rec=self.approved(text)
            # Construct without preflight: the assertion below exercises the
            # renderer, including its minimum-size failure, in the same browser.
            data=W.pack(self.art['art_id'],[rec['id']],root=self.root)
            with ChromiumStates(self.root,check_music=False) as browser:
                if count==40:
                    layout=R.rasterize(browser.browser,data['specs'][0],self.root/'raster',self.root)
                    self.assertEqual(R.layout_issues(data['specs'][0],layout,self.root),[])
                else:
                    with self.assertRaisesRegex(Refusal,'paragraph_overflow'):
                        R.rasterize(browser.browser,data['specs'][0],self.root/'raster',self.root)
        write_json(self.root/'presets/wall_text.json',baseline)
        rec=self.approved('x'*220+' '+' '.join(base[:39]))
        with self.assertRaisesRegex(Refusal,'paragraph_overflow'):
            self.save([rec['id']])

    def test_preset_max_reading_words_fit_every_style_real_dom(self):
        p=W.preset(self.root)
        for platform in p['platforms']:
            self.a['platform']=platform
            rec=self.approved(maximum_text(p))
            for style in p['styles']:
                for align in p['alignments']:
                    with self.subTest(platform=platform,style=style,align=align):
                        data=W.pack(self.art['art_id'],[rec['id']],style=style,align=align,root=self.root)
                        with ChromiumStates(self.root,check_music=False) as browser:
                            s=data['specs'][0]
                            layout=R.rasterize(browser.browser,s,self.root/'max-raster',self.root)
                            self.assertEqual(R.layout_issues(s,layout,self.root),[])
                            nominal=layout['desktop']['nominal_font_px']
                            self.assertGreaterEqual(nominal,p['min_font_px'])
                            self.assertLessEqual(nominal,p['styles'][style]['font_px'])
                            self.assertEqual(nominal,layout['mobile']['nominal_font_px'])
                            for row in layout.values():
                                self.assertAlmostEqual(row['font_px'],nominal,delta=p['font_measurement_tolerance_px'])

    def test_real_ocr_detects_missing_duplicate_extra_text_and_no_emoji_font(self):
        from textcheck import ocr, ocr_structured
        rec=self.approved()
        batch=self.save([rec['id']],style='box')
        data=W.load_pack(batch,self.root);s=data['specs'][0]
        R.render_batch(batch,self.root)
        layout=read_json(batch/rec['id']/'layout.json')['desktop']
        with ChromiumStates(self.root,check_music=False) as browser:
            for suffix in (' Actor portrayal.',' #privacy',' '+TEXT.split()[0]):
                bad=deepcopy(s);bad['text']+=suffix
                page=browser.browser.new_page()
                page.set_viewport_size(dict(width=1080,height=1920))
                page.set_content(R.html_document(bad,self.root))
                page.evaluate('async()=>{await document.fonts.ready;document.body.style.background="#000"}')
                file=self.root/'negative.png';page.screenshot(path=str(file));page.close()
                self.assertIn('paragraph_ocr_mismatch',Q.text_issues(s['text'],ocr(file)))
            # End-to-end regression for the new crop/retry/masked-complement
            # path. Mutations use the frozen source font size and actual pixels.
            mutations=[s['text'].rsplit(' ',1)[0],s['text']+' someone',s['text'].replace('phone','stone',1)]
            for index,text in enumerate(mutations+[s['text']]):
                bad=deepcopy(s);bad['text']=text
                page=browser.browser.new_page()
                page.set_viewport_size(dict(width=1080,height=1920))
                page.set_content(R.html_document(bad,self.root))
                page.evaluate('async()=>{await document.fonts.ready;document.body.style.background="#000"}')
                page.evaluate('(s)=>document.getElementById("stage").style.setProperty("--font-px",s)',layout['nominal_font_px'])
                if index==len(mutations):
                    page.evaluate('()=>{let x=document.createElement("div");x.textContent="Extra word";x.style="position:absolute;left:100px;top:80px;font:56px sans;color:white";document.body.appendChild(x)}')
                file=self.root/f'negative-crop-{index}.png';page.screenshot(path=str(file));page.close()
                self.assertEqual(Q.paragraph_ocr(file,s['text'],layout,ocr_structured,run_ffmpeg,self.root)['status'],'FAIL')
        with self.assertRaisesRegex(Refusal,'emoji_font_missing'):
            self.approved(TEXT+' 🙂')

    def test_30s_video_and_five_text_pack_qa_timing(self):
        ids = [self.approved(TEXT.replace('quiet', word))['id']
               for word in ('quiet','small','ordinary','familiar','nearby')]
        batch = self.save(ids, style='box', duration_s=30)
        R.render_batch(batch,self.root)
        spec = W.load_pack(batch,self.root)['specs'][0]
        start = time.perf_counter()
        one = Q.qa_one(spec,batch/spec['id'],self.root)
        single_seconds = time.perf_counter()-start
        write_json(batch/spec['id']/'qa-single-timing.json',one)
        start = time.perf_counter()
        pack = Q.qa_batch(batch,self.root)
        pack_seconds = time.perf_counter()-start
        evidence = dict(single_seconds=single_seconds,pack_seconds=pack_seconds,
                        single_status=one['status'],pack_status=pack['status'],
                        single_work=one['ocr_work'],pack_work=[r.get('ocr_work') for r in pack['results']],
                        target_seconds_per_video=120,target_seconds_per_pack=600,
                        meets_target=single_seconds<=120 and pack_seconds<=600)
        write_json(W.ROOT/'test52-results/live-fix3-timing.json',evidence)
        self.assert_qa(batch,dict(status='PASS' if one['status']==pack['status']=='PASS' else 'FAIL',
                                  results=[one,*pack['results']]))
        self.assertEqual(one['status'],'PASS')
        self.assertLessEqual(single_seconds,120,evidence)
        self.assertLessEqual(pack_seconds,600,evidence)
        self.assertTrue(evidence['meets_target'],evidence)
        self.assertLessEqual(one['ocr_work']['ocr_batches'],4)
        self.assertLessEqual(one['ocr_work']['transform_processes'],7)

    def test_real_dom_records_hand_mode_and_rejects_wrong_font_or_mode(self):
        p=W.preset(self.root)
        for enabled in (False,True):
            p['styles']['editorial']['hand_enabled']=enabled
            write_json(self.root/'presets/wall_text.json',p)
            rec=self.approved()
            spec=W.pack(self.art['art_id'],[rec['id']],style='editorial',root=self.root)['specs'][0]
            with ChromiumStates(self.root,check_music=False) as browser:
                page=browser.browser.new_page()
                try:
                    page.set_viewport_size(dict(width=1080,height=1920))
                    page.set_content(R.html_document(spec,self.root))
                    page.evaluate('async()=>{await document.fonts.ready}')
                    layout=R.fit_layout(page,spec,self.root)
                    self.assertEqual(R.layout_issues(spec,layout,self.root),[])
                    self.assertEqual(layout['desktop']['hand_opening']['enabled'],enabled)
                    page.evaluate('()=>document.getElementById("paragraph").style.fontFamily="sans"')
                    changed=R.measure_layout(page,layout['desktop']['nominal_font_px'],p)
                    self.assertIn('dom_text_font_mismatch',R.layout_issues(spec,changed,self.root))
                    p['styles']['editorial']['hand_enabled']=not enabled
                    write_json(self.root/'presets/wall_text.json',p)
                    self.assertIn('dom_hand_opening_mismatch',R.layout_issues(spec,layout,self.root))
                finally:page.close()


if __name__=='__main__':unittest.main()
