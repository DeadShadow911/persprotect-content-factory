"""Accepted r3 regressions. Synthetic evidence is never live media approval."""
from copy import deepcopy
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

from factory.tests import test_wall_text as fixtures
from factory.tests.test_wall_text_fix1 import MetricPage
import wall_text as W
import wall_text_render as R
import wall_text_qa as Q
import wall_text_broll as B
import static_edit_pixels as P
from core import read_json, write_json
from anim_compile import Refusal, file_hash


class Fix2(unittest.TestCase):
    setUp = fixtures.WallText.setUp
    draft = fixtures.WallText.draft
    approved = fixtures.WallText.approved
    spec = fixtures.WallText.spec
    layout = fixtures.WallText.layout
    info = fixtures.WallText.info
    clip = fixtures.WallText.clip

    def attempts(self, values):
        from wall_text_ocr import VARIANTS
        return [dict(variant=VARIANTS[i][0], ocr_lines=None if v is None else [v]) for i,v in enumerate(values)]

    def transform(self, args):
        source = Path(args[args.index('-i')+1]).read_bytes()
        for index, arg in enumerate(args):
            if arg == '-map': Path(args[index+6]).write_bytes(source)
        return subprocess.CompletedProcess(args,0,b'',b'')

    def image(self, name='crop.png'):
        file = self.root/name
        P.write(file, (100,50,bytearray([0,0,0,255]*5000)))
        return file

    def test_first_person_all_forms_patterns_and_critic_reproduction(self):
        text = ('It helped us understand why unfamiliar phone calls kept interrupting quiet evenings at home, '
                'and how public phone listings can become another way to reach someone.')
        for pattern in 'ABCDE':
            with self.subTest(pattern=pattern):
                with self.assertRaisesRegex(Refusal,'first_person_experience_requires_max'):
                    W.validate_paragraph(text,pattern,'spam_calls',root=self.root)
        for word in ('us','Us','our','ours','me','my','mine','myself','ourselves',"we're","we've","we'll","we’d","i'd","I'll","I’m","I’ve"):
            for pattern in 'CD':
                with self.subTest(word=word,pattern=pattern):
                    with self.assertRaisesRegex(Refusal,'first_person_experience_requires_max'):
                        W.validate_paragraph(word+' '+fixtures.TEXT,pattern,'spam_calls',root=self.root)

    def test_country_quoted_pronouns_and_unpaired_quotes(self):
        for word in ('the US','U.S.'):
            text=fixtures.TEXT.replace('unfamiliar calls',word+' calls')
            self.assertEqual(W.validate_paragraph(text,'D','spam_calls',root=self.root)['pattern'],'D')
        for opening,closing in [('"','"'),('“','”'),('‘','’'),("'","'"),('«','»')]:
            self.assertFalse(W.first_person(opening+"we're with us and our phone"+closing))
        quoted=fixtures.TEXT.replace('unfamiliar calls','“our calls”')
        self.assertEqual(W.validate_paragraph(quoted,'D','spam_calls',root=self.root)['pattern'],'D')
        for unpaired in ('"us',"'us",'“us','‘us'):
            self.assertTrue(W.first_person(unpaired))

    def test_cta_at_start_middle_end_case_and_punctuation(self):
        for cta in ('Get started.','Join today.','SIGN UP!','Start now…','Try it!','Download.',
                    'Learn more.','Click!','Tap.','Book.','Subscribe.', 'Please get-started!', 'sign-up'):
            for text in (cta+' '+fixtures.TEXT, fixtures.TEXT+' '+cta,
                         fixtures.TEXT.replace('Sometimes',cta+' Sometimes')):
                with self.subTest(cta=cta,text=text):
                    with self.assertRaisesRegex(Refusal,'cta_not_allowed'):
                        W.validate_paragraph(text,'D','spam_calls',root=self.root)
        for separator in (', ',': ','; ',' — ',' - ','\n'):
            with self.assertRaisesRegex(Refusal,'cta_not_allowed'):
                self.draft(fixtures.TEXT.rstrip('.')+separator+'join today.')

    def test_cta_narrative_verbs_and_preset_source(self):
        for sentence in ('People download files.', 'Readers subscribe to newsletters.', 'Some people join groups.',
                         'A book sits nearby.', 'The download finished.', 'People get started at different times.',
                         'Neighbors learn more about phone listings.', 'A tap interrupts a quiet evening.'):
            text=sentence+' '+' '.join(fixtures.TEXT.split()[:28])+'.'
            self.assertEqual(W.validate_paragraph(text,'D','spam_calls',root=self.root)['cta_mode'],'none')
        p=W.preset(self.root)
        p['cta_imperatives'].append('begin\\s+here')
        write_json(self.root/'presets/wall_text.json',p)
        with self.assertRaisesRegex(Refusal,'cta_not_allowed'):self.draft(fixtures.TEXT+' Begin here.')

    def test_prefix_replacement_never_recovers_without_edge_geometry(self):
        for expected,wrong in [('the caller','the call'),('listing','list')]:
            for values in ([wrong,wrong,expected,expected], [wrong,expected,expected,wrong,expected]):
                got=Q.reconcile_ocr(expected,self.attempts(values),self.root)
                self.assertEqual(got['status'],'FAIL')
                self.assertIn('ocr_conflict',got['issues'])
                self.assertFalse(got['recovered'])

    def test_true_edge_prefix_has_structured_geometry_and_two_exact_reads(self):
        for right,passed in [(100,True),(70,False)]:
            attempts=self.attempts(['the call','the call','the caller','the caller','the caller'])
            evidence=dict(schema='windows.ocr-geometry/v1',width=100,height=40,lines=[
                dict(text='the call',words=[dict(text='the',bbox=[0,5,20,15]),dict(text='call',bbox=[right-30,5,30,15])])])
            for a in attempts[:2]: a['raw_ocr']=evidence
            got=Q.reconcile_ocr('the caller',attempts,self.root)
            self.assertEqual(got['status'],'PASS' if passed else 'FAIL')
            self.assertEqual(got['recovered'],passed)
            self.assertEqual(bool(got['clipped_tokens']),passed)
            self.assertEqual(Q.reconcile_ocr('the caller',attempts[:1],self.root)['status'],'FAIL')

    def test_consensus_single_noise_pass_repeated_noise_fail(self):
        exact='calls. Sometimes the useful'
        wrong='calks. Sometimes the useful'
        good=Q.reconcile_ocr(exact,self.attempts([exact,exact,exact,exact,wrong]),self.root)
        self.assertEqual(good['status'],'PASS')
        self.assertEqual(good['exact_count'],4)
        self.assertIn('binary_inv_x2',[n['variant'] for n in good['noise']])
        bad=Q.reconcile_ocr(exact,self.attempts([wrong,exact,exact,exact,wrong]),self.root)
        self.assertEqual(bad['status'],'FAIL')
        self.assertEqual(set(bad['conflicts']),{'original','binary_inv_x2'})
        self.assertFalse(bad['recovered'])

    def test_consensus_missing_duplicate_extra_and_real_substitution_fail(self):
        expected='the phone rings'
        for wrong in ('the rings','the phone phone rings','the phone rings more','the stone rings',''):
            for values in ([wrong,wrong,expected,expected,expected],[wrong]*5):
                got=Q.reconcile_ocr(expected,self.attempts(values),self.root)
                self.assertEqual(got['status'],'FAIL')
                self.assertIn('ocr_conflict',got['issues'])
        self.assertEqual(Q.reconcile_ocr(expected,self.attempts([expected,None,None]),self.root)['status'],'FAIL')
        p=W.preset(self.root);p['ocr_min_exact']=3;write_json(self.root/'presets/wall_text.json',p)
        self.assertEqual(Q.reconcile_ocr(expected,self.attempts([expected,expected,None]),self.root)['status'],'FAIL')

    def test_original_exact_does_not_skip_conflicting_transforms(self):
        file=self.image()
        def engine(path):
            return ['calks'] if path.stem.endswith(('.inv_x2','.binary_x2')) else ['calls']
        got=Q.read_crop(file,'calls',engine,self.transform,self.root)
        self.assertEqual(len(got['ocr_attempts']),5)
        self.assertEqual(got['status'],'FAIL')

    def test_absence_runs_all_transforms_even_if_original_empty(self):
        file=self.image()
        for hidden in ('x2','inv_x2','binary_x2','binary_inv_x2'):
            def engine(path):
                return ['tiny label'] if path.stem==file.stem+'.'+hidden else []
            got=Q.read_crop(file,'',engine,self.transform,self.root)
            self.assertEqual(got['status'],'FAIL')
            self.assertEqual(len(got['ocr_attempts']),5)
        def failed(args):raise OSError('fixture transform error')
        self.assertEqual(Q.read_crop(file,'',lambda path:[],failed,self.root)['status'],'FAIL')

    def test_broll_absence_uses_same_complete_transform_audit(self):
        file=self.root/'fixture.mp4';file.write_bytes(b'local synthetic fixture')
        calls=[]
        def runner(args):
            if '-/filter_complex' in args or '-filter_complex_script' in args:
                for index, arg in enumerate(args):
                    if arg == '-map': Path(args[index+6]).write_bytes(b'fixture image')
            elif args[-1]!='-':Path(args[-1]).write_bytes(b'fixture image')
        def engine(path):
            calls.append(path.name)
            return ['small label'] if path.stem.endswith('.binary_inv_x2') else []
        info=dict(streams=[dict(codec_type='video',width=720,height=1280,avg_frame_rate='30',duration='5')])
        with patch('anim_qa.probe',return_value=info),patch('anim_render.run_ffmpeg',side_effect=runner),patch('textcheck.ocr',side_effect=engine):
            with self.assertRaisesRegex(Refusal,'broll_contains_text'):B.inspect_file(file,root=self.root)
        self.assertEqual(len(calls),5)
        self.clip()
        bank=read_json(self.root/'assets/broll/registry.json')
        bank['items'][0]['inspection']['samples'][0].pop('ocr')
        write_json(self.root/'assets/broll/registry.json',bank)
        with self.assertRaisesRegex(Refusal,'broll_text_check_required'):B.record('test',self.root)

    def test_nominal_bounds_and_chromium_measurement_precision(self):
        s=self.spec()
        for nominal,measured in [(46,45.9999),(56,56.0001),(55,54.9999)]:
            fixed=dict(s,font_px=nominal);layout=self.layout(fixed)
            layout['mobile']['font_px']=measured
            self.assertEqual(R.layout_issues(fixed,layout,self.root),[])
        for nominal in (45.9999,56.0001):
            layout=self.layout(s)
            for row in layout.values():row.update(nominal_font_px=nominal,font_px=nominal)
            self.assertIn('paragraph_overflow',R.layout_issues(s,layout,self.root))
        layout=self.layout(s);layout['mobile']['font_px']-=.02
        self.assertIn('font_measurement_mismatch',R.layout_issues(s,layout,self.root))

    def test_frozen_font_cannot_shrink_and_pack_requires_all_viewports(self):
        s=self.spec(style='outline');s['font_px']=60
        with self.assertRaisesRegex(Refusal,'paragraph_overflow'):
            R.fit_layout(MetricPage(s,self.root),s,self.root)
        s['font_px']=None
        specs=[s,dict(deepcopy(s),id='second')]
        pages=[MetricPage(v,self.root) for v in specs]
        original=pages[1].measure
        def measure():
            row=original()
            if pages[1].width==360 and pages[1].size>46:row['overflow']=True
            return row
        pages[1].measure=measure
        self.assertEqual(R.fit_pack_layout(pages,specs,self.root),46)
        pages[1].measure=lambda:dict(original(),overflow=True)
        with self.assertRaisesRegex(Refusal,'paragraph_overflow'):R.fit_pack_layout(pages,specs,self.root)

    def test_qa_reads_frozen_font_from_layout_and_keeps_failure_evidence(self):
        rec=self.approved()
        data=W.pack(self.art['art_id'],[rec['id']],root=self.root)
        with patch.object(R,'preflight',return_value=56):batch=W.save_pack(data,self.root/'batch',self.root)
        s=W.load_pack(batch,self.root)['specs'][0]
        def runner(args):
            dest=Path(args[-1])
            if dest.suffix=='.png':P.write(dest,(20,20,bytearray([0,0,0,255]*400)))
            else:dest.write_bytes(b'synthetic video')
            return subprocess.CompletedProcess(args,0,b'',b'')
        def raster(spec,folder):
            for name in ('layer.png','glyph-mask.png','emoji-mask.png','backdrop.png'):
                P.write(folder/name,(20,20,bytearray([0,0,0,255]*400)))
            return self.layout(spec)
        R.render_batch(batch,self.root,raster,runner)
        folder=batch/rec['id']
        layout=read_json(folder/'layout.json')
        for row in layout.values():row.update(nominal_font_px=55,font_px=55)
        write_json(folder/'layout.json',layout)
        manifest=read_json(folder/'render.json');manifest['layout_sha256']=file_hash(folder/'layout.json')
        write_json(folder/'render.json',manifest)
        with patch('anim_render.run_ffmpeg',side_effect=runner),patch('anim_qa.probe',return_value=self.info(s)),patch(
                'anim_qa.decode_evidence',return_value=dict(ok=True,blank_verified=True,blank_frames=[],faststart=True)),patch.object(
                Q,'contrast',return_value=dict(status='PASS')),patch.object(Q,'paragraph_ocr',return_value=dict(status='PASS',issues=[])):
            result=Q.qa_batch(batch,self.root)
        self.assertEqual(result['status'],'FAIL')
        qa=read_json(folder/'qa.json')
        self.assertIn('pack_font_mismatch',qa['issues'])
        self.assertTrue((folder/qa['samples'][0]['frame']).is_file())
        self.assertTrue((folder/qa['samples'][0]['mobile_frame']).is_file())

    def test_live_assertion_preserves_failed_pack_before_fixture_cleanup(self):
        from factory.tests.test_wall_text_live import LiveWall
        batch=self.root/'out/WT-fixture'
        write_json(batch/'H001/qa.json',dict(status='FAIL',issues=['fixture']))
        (batch/'H001/qa-frames').mkdir()
        (batch/'H001/qa-frames/0.png').write_bytes(self.image().read_bytes())
        with patch.object(W,'ROOT',self.root):
            with self.assertRaisesRegex(AssertionError,'QA evidence:'):
                LiveWall.assert_qa(self,batch,dict(status='FAIL',results=[dict(issues=['fixture'])]))
        saved=list((self.root/'test52-results/live-failures').glob('*/WT-fixture/H001/qa.json'))
        self.assertEqual(len(saved),1)
        self.assertEqual(read_json(saved[0])['issues'],['fixture'])
        self.assertTrue((saved[0].parent/'qa-frames/0.png').is_file())


if __name__=='__main__':unittest.main()
