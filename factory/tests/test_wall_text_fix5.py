"""fix5: DOM provenance, consistent OCR, independent families and parallel transport."""
from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
from threading import Barrier, Event, Lock
import unittest
from unittest.mock import patch

from factory.tests import test_wall_text as fixtures
from factory.tests import test_wall_text_fix1 as metrics
from factory.tests import test_wall_text_fix3 as previous
from core import read_json, write_json
import static_edit_pixels as P
import textcheck as T
import wall_text as W
import wall_text_ocr as O
import wall_text_qa as Q
import wall_text_render as R


class Fix5(unittest.TestCase):
    setUp = fixtures.WallText.setUp
    draft = fixtures.WallText.draft
    approved = fixtures.WallText.approved
    spec = fixtures.WallText.spec
    attempts = previous.Fix3.attempts
    edge = previous.Fix3.edge
    image = previous.Fix3.image
    transform = previous.Fix3.transform

    def policy(self, **changes):
        p = W.preset(self.root)
        p.update(changes)
        write_json(self.root/'presets/wall_text.json', p)
        return p

    def test_layout_records_both_hand_modes_and_refuses_either_substitution(self):
        p = W.preset(self.root)
        for enabled in (False, True):
            with self.subTest(enabled=enabled):
                p['styles']['editorial']['hand_enabled'] = enabled
                write_json(self.root/'presets/wall_text.json', p)
                spec = self.spec(style='editorial')
                layout = R.fit_layout(metrics.MetricPage(spec,self.root),spec,self.root)
                opening = fixtures.TEXT.split('. ')[0]+'.' if enabled else ''
                for row in layout.values():
                    self.assertEqual(row['style'],'editorial')
                    self.assertEqual(row['hand_opening'],dict(enabled=enabled,text=opening))
                    self.assertEqual(row['text_runs'],[
                        dict(text=opening,font_family='hand',hand=True),
                        dict(text=fixtures.TEXT[len(opening):],font_family='serif',hand=False)
                    ] if enabled else [dict(text=fixtures.TEXT,font_family='serif',hand=False)])
                self.assertEqual(R.layout_issues(spec,layout,self.root),[])
                p['styles']['editorial']['hand_enabled'] = not enabled
                write_json(self.root/'presets/wall_text.json',p)
                current = self.spec(style='editorial')
                issues = R.layout_issues(current,layout,self.root)
                self.assertIn('dom_hand_opening_mismatch',issues)
                self.assertIn('dom_text_font_mismatch',issues)
                self.assertEqual(self.qa_layout(current,layout)['status'],'FAIL')

    def qa_layout(self, spec, layout):
        folder = self.root/'qa'; folder.mkdir(exist_ok=True)
        write_json(folder/'render.json',dict(live=True))
        write_json(folder/'layout.json',layout)
        for name in ('layer.png','glyph-mask.png'):
            P.write(folder/name,(1,1,bytearray([0,0,0,255])))
        spec = dict(spec,font_px=layout['desktop']['nominal_font_px'])
        with patch.object(Q,'provenance'),patch.object(Q,'technical',return_value=[]),patch.object(
                Q,'sample_times',return_value=[]),patch('anim_qa.decode_evidence',return_value={}):
            result = Q.qa_one(spec,folder,self.root,runner=self.transform,prober=lambda f:{})
        self.assertEqual(result,read_json(folder/'qa.json'))
        return result

    def test_style_each_face_and_exact_hand_text_are_checked_in_qa(self):
        p=W.preset(self.root);p['styles']['editorial']['hand_enabled']=True
        write_json(self.root/'presets/wall_text.json',p)
        spec=self.spec(style='editorial')
        layout=R.fit_layout(metrics.MetricPage(spec,self.root),spec,self.root)
        self.assertEqual(self.qa_layout(spec,layout)['issues'],[])
        for viewport in ('desktop','mobile'):
            for field, code in [('style','dom_style_mismatch'),('text_runs','dom_text_font_mismatch'),
                                ('hand_opening','dom_hand_opening_mismatch')]:
                broken=deepcopy(layout)
                if field=='style': broken[viewport][field]='box'
                elif field=='text_runs': broken[viewport][field][-1]['font_family']='sans'
                else: broken[viewport][field]['text']='A different opening.'
                result=self.qa_layout(spec,broken)
                self.assertEqual(result['status'],'FAIL')
                self.assertIn(code,result['issues'])
            broken=deepcopy(layout)
            for field in ('style','text_runs','hand_opening'): broken[viewport].pop(field)
            self.assertIn('dom_hand_opening_mismatch',R.layout_issues(spec,broken,self.root))

    def test_hand_enabled_without_eligible_sentence_stays_serif(self):
        p=W.preset(self.root);p['styles']['editorial']['hand_enabled']=True
        write_json(self.root/'presets/wall_text.json',p)
        spec=self.spec(style='editorial');spec['text']=fixtures.TEXT.replace('.','')
        layout=R.fit_layout(metrics.MetricPage(spec,self.root),spec,self.root)
        self.assertEqual(layout['desktop']['hand_opening'],dict(enabled=False,text=''))
        self.assertEqual(R.layout_issues(spec,layout,self.root),[])

    @unittest.skipUnless(shutil.which('node'),'Node unavailable for deterministic DOM probe')
    def test_measure_js_reads_observed_dom_faces_style_and_hand_text(self):
        # Execute the production probe against an independent DOM double, with no spec/expected helper.
        code = r'''
const assert=require('assert');
global.innerWidth=1080;global.NodeFilter={SHOW_TEXT:4};
const box={x:100,y:300,width:700,height:60};
const hand={textContent:'A phone.',face:'"hand"',closest:()=>true};
const plain={face:'"serif"',closest:()=>false};
const nodes=[{textContent:hand.textContent,parentElement:hand},{textContent:' More words.',parentElement:plain}];
const p={textContent:'A phone. More words.',dataset:{style:'editorial'},fontSize:'56px',face:'"serif"',
 getBoundingClientRect:()=>box,querySelectorAll:q=>q==='.hand'?[hand]:[],scrollWidth:700,clientWidth:700,scrollHeight:60,clientHeight:60};
global.getComputedStyle=e=>({fontFamily:e.face,fontSize:e.fontSize,textAlign:'center'});
global.document={getElementById:()=>p,fonts:{status:'loaded'},
 createTreeWalker:()=>{let i=0;return {nextNode:()=>nodes[i++]};},
 createRange:()=>({setStart:()=>{},setEnd:()=>{},getClientRects:()=>[box]})};
const measure=eval('('+process.argv[1]+')');
let row=measure();
assert.strictEqual(row.style,'editorial');
assert.deepStrictEqual(row.hand_opening,{enabled:true,text:'A phone.'});
assert.deepStrictEqual(row.text_runs,[{text:'A phone.',font_family:'hand',hand:true},{text:' More words.',font_family:'serif',hand:false}]);
plain.face='"wrong-face"';p.dataset.style='box';hand.textContent='Different';
row=measure();assert.strictEqual(row.text_runs[1].font_family,'wrong-face');
assert.strictEqual(row.style,'box');assert.strictEqual(row.hand_opening.text,'Different');
'''
        from factory.tests.offline_support38 import allow_command
        command=[shutil.which('node'),'-e',code,R.MEASURE_JS]
        with allow_command(command):subprocess.run(command,check=True,capture_output=True,timeout=10)

    def test_inconsistent_line_is_invalid_not_absent_and_never_cached(self):
        for text,words in [('', 'BONUS'),('A B','A C'),('A','a'),('A B','B A')]:
            raw=self.edge(words);raw['lines'][0]['text']=text
            self.assertFalse(T.valid_ocr_evidence(raw))
            cache={};batch=O.OCRBatch(self.transform,root=self.root,cache=cache)
            result=batch.add(self.image('contradiction.png'),'')
            with patch.object(O,'ocr_structured_batch',side_effect=lambda files,manifest:[deepcopy(raw)]*len(files)):
                batch.finish()
            self.assertEqual(result['status'],'FAIL')
            self.assertEqual(result['exact_count'],0)
            self.assertEqual(len(result['ocr_attempts']),5)
            self.assertTrue(all(a['error'] for a in result['ocr_attempts']))
            self.assertEqual(cache,{})

    def test_transport_preserves_consistent_words_and_normalizes_only_whitespace(self):
        good=self.edge('A B');good['lines'][0]['text']='  A\t B\n'
        bad=deepcopy(good);bad['lines'][0]['words'][1]['text']='C'
        self.assertTrue(T.valid_ocr_evidence(good))
        files=[self.image('a.png'),self.image('b.png',10)]
        rows=[dict(path=str(f.resolve()),evidence=e) for f,e in zip(files,[bad,good])]
        response=subprocess.CompletedProcess([],0,json.dumps(dict(schema='windows.ocr-batch/v1',results=rows)),'')
        with patch.object(T.subprocess,'run',return_value=response):
            self.assertEqual(T.ocr_structured_batch(files,self.root/'manifest.json'),[None,good])
        cache={};batch=O.OCRBatch(self.transform,root=self.root,cache=cache)
        result=batch.add(files[0],'A B')
        with patch.object(O,'ocr_structured_batch',side_effect=lambda files,manifest:[good]*len(files)):batch.finish()
        self.assertEqual((result['status'],result['exact_count'],len(cache)),('PASS',5,1))

    def test_family_pair_is_one_vote_but_cross_family_errors_fail(self):
        expected='the phone rings'
        for pair, wrong, passed in [
            (('binary_x2','binary_inv_x2'),'thc phone rings',True),
            (('x2','inv_x2'),'thc phone rings',True),
            (('inv_x2','binary_x2'),'the stone rings',False),
            (('original','binary_x2'),'the phone phone rings',False),
            (('original','binary_x2'),'the rings',False),
            (('binary_x2','binary_inv_x2'),'the phone ring',True),
            (('original','binary_x2'),'the phone ring',False)]:
            with self.subTest(pair=pair,wrong=wrong):
                attempts=self.attempts([wrong if v in pair else expected for v,_ in O.VARIANTS])
                result=Q.reconcile_ocr(expected,attempts,self.root)
                self.assertEqual(result['status'],'PASS' if passed else 'FAIL')
                self.assertEqual(result['exact_count'],3)
                self.assertTrue(all(r['count']==(1 if passed else 2) for r in result['position_deviations']))
                self.assertFalse(result['recovered'])

    def test_single_prefix_and_old_gray_pair_are_noise_without_independent_support(self):
        for expected, values in [('the caller',['the call','the caller','the caller','the caller','the caller']),
                                 ('caller and',['caller and','caller or','caller or','caller and'])]:
            result=Q.reconcile_ocr(expected,self.attempts(values),self.root)
            self.assertEqual(result['status'],'PASS')
            self.assertFalse(result['recovered'])
            self.assertTrue(result['noise'])
        # The r3 binary-only case now passes, while every transform still runs.
        def engine(path):
            return ['calks'] if path.stem.endswith(('.binary_x2','.binary_inv_x2')) else ['calls']
        result=Q.read_crop(self.image('families.png'),'calls',engine,self.transform,self.root)
        self.assertEqual(result['status'],'PASS')
        self.assertEqual(len(result['ocr_attempts']),5)

    def test_errors_and_extra_text_still_block_pass_for_every_variant(self):
        for expected in ('the phone rings',''):
            for index in range(5):
                attempts=self.attempts([expected]*5);attempts[index]['error']='unavailable'
                result=Q.reconcile_ocr(expected,attempts,self.root)
                self.assertEqual(result['status'],'FAIL')
                self.assertIn('ocr_unavailable',result['issues'])
        for index in range(5):
            values=['']*5;values[index]='BONUS'
            self.assertEqual(Q.reconcile_ocr('',self.attempts(values),self.root)['status'],'FAIL')

    def test_minimum_is_same_for_families_and_exact_attempts(self):
        self.policy(ocr_min_exact=3)
        expected='the phone rings'
        got=Q.reconcile_ocr(expected,self.attempts([expected,expected,'the stone rings','the stone rings',expected]),self.root)
        self.assertEqual((got['status'],got['exact_count']),('PASS',3))
        got=Q.reconcile_ocr(expected,self.attempts(['the stone rings',expected,'the stone rings','the stone rings',expected]),self.root)
        self.assertEqual(got['status'],'FAIL')
        self.assertEqual(got['position_deviations'][0]['count'],3)

    def test_worker_limits_and_mobile_raster_are_separate_from_dom(self):
        p=W.preset(self.root)
        self.assertEqual((p['mobile_width'],p['mobile_ocr_width']),(360,720))
        self.assertEqual((p['reading_wps'],p['min_font_px'],p['ocr_min_exact']),(3,46,2))
        self.assertFalse(p['styles']['editorial']['hand_enabled'])
        self.assertEqual([v for v,_ in O.VARIANTS],['original','x2','inv_x2','binary_x2','binary_inv_x2'])
        for cores, expected in ((None,1),(1,1),(2,2),(3,3),(64,4)):
            with patch.object(O.os,'cpu_count',return_value=cores):self.assertEqual(O.worker_count(p),expected)
        for value in (1,2,3,4): self.assertEqual(O.worker_count(dict(p,ocr_workers=value)),value)
        for value in (0,5,True,'2'):
            with self.assertRaises(ValueError):O.worker_count(dict(p,ocr_workers=value))
        calls=[]
        Q.extract('test.mp4',0,self.root/'mobile.png',calls.append,True,p['mobile_ocr_width'])
        self.assertIn('scale=720:1280:flags=lanczos',calls[0])

    def test_parallel_processes_overlap_and_collect_strictly_by_index(self):
        for workers in (2,3,4):
            self.policy(ocr_workers=workers)
            batch=O.OCRBatch(self.transform,root=self.root)
            files=[self.root/f'indexed-{i}.png' for i in range(17)]
            barrier=Barrier(workers,timeout=10);last=Event();completed=[];lock=Lock()
            def transport(paths,manifest):
                shard=int(manifest.stem.rsplit('-',1)[1])
                barrier.wait()
                if shard==0:
                    self.assertTrue(last.wait(10))
                with lock: completed.append(shard)
                if shard==workers-1:last.set()
                return [self.edge(f.stem) for f in paths]
            with patch.object(O,'ocr_structured_batch',side_effect=transport) as engine:
                results=batch.recognize(files)
            self.assertEqual(engine.call_count,workers)
            self.assertEqual(batch.stats['ocr_batches'],workers)
            self.assertLess(completed.index(workers-1),completed.index(0))
            self.assertEqual([v['lines'][0]['text'] for v in results],[f.stem for f in files])
            flattened=[f for call in engine.call_args_list for f in call.args[0]]
            self.assertEqual(sorted(flattened),sorted(files))
            self.assertEqual(len({call.args[1] for call in engine.call_args_list}),workers)

    def test_process_failure_invalidates_its_attempts_and_blocks_cache(self):
        for problem in ('exception','missing','malformed'):
            self.policy(ocr_workers=3)
            cache={};batch=O.OCRBatch(self.transform,root=self.root,cache=cache)
            result=batch.add(self.image(problem+'.png'),'')
            def transport(files,manifest):
                if manifest.stem.endswith('-1'):
                    if problem=='exception':raise subprocess.TimeoutExpired('powershell',60)
                    return [] if problem=='missing' else {'invalid':True}
                return [self.edge('') for _ in files]
            with patch.object(O,'ocr_structured_batch',side_effect=transport):batch.finish()
            self.assertEqual(result['status'],'FAIL')
            self.assertEqual([bool(a['error']) for a in result['ocr_attempts']],[False,True,False,False,True])
            self.assertEqual(result['exact_count'],3)
            self.assertEqual(cache,{})

    def test_parallel_and_serial_transport_have_identical_evidence_and_decisions(self):
        # Same full five-transform workload; include exact, conflict, missing and empty regions.
        cases=[('exact','the phone rings'),('conflict','the phone rings'),('failed','the phone rings'),('empty','')]
        def transport(files,manifest):
            result=[]
            for f in files:
                if f.stem.startswith('failed') and f.stem.endswith('.x2'):result.append(None);continue
                wrong=f.stem.startswith('conflict') and f.stem.endswith(('.inv_x2','.binary_x2'))
                result.append(self.edge('' if f.stem.startswith('empty') else 'the stone rings' if wrong else 'the phone rings'))
            return result
        outcomes=[]
        for workers in (1,4):
            self.policy(ocr_workers=workers)
            batch=O.OCRBatch(self.transform,root=self.root)
            records=[batch.add(self.image(name+'.png',index*30),expected) for index,(name,expected) in enumerate(cases)]
            with patch.object(O,'ocr_structured_batch',side_effect=transport):batch.finish()
            self.assertEqual(batch.stats['ocr_images'],20)
            self.assertEqual(batch.stats['ocr_batches'],workers)
            outcomes.append([{k:v for k,v in record.items() if k!='ocr_check_version'} for record in records])
        self.assertEqual(outcomes[0],outcomes[1])
        self.assertEqual([r['status'] for r in outcomes[0]],['PASS','FAIL','FAIL','PASS'])

    def test_live_timing_method_rejects_either_limit_after_saving_measurements(self):
        from factory.tests import test_wall_text_live as live
        folder=self.root/'timing';(folder/'fixture').mkdir(parents=True)
        one=dict(status='PASS',ocr_work=dict(ocr_batches=4,transform_processes=7))
        for single,pack,passed in [(120,600,True),(120.01,600,False),(120,600.01,False)]:
            with patch.object(self,'approved',return_value=dict(id='fixture')),patch.object(
                    self,'save',return_value=folder,create=True),patch.object(self,'assert_qa',create=True),patch.object(
                    W,'ROOT',self.root),patch.object(W,'load_pack',return_value=dict(specs=[dict(id='fixture')])),patch.object(
                    R,'render_batch'),patch.object(Q,'qa_one',return_value=one),patch.object(
                    Q,'qa_batch',return_value=dict(status='PASS',results=[one]*5)),patch.object(
                    live.time,'perf_counter',side_effect=[0,single,200,200+pack]):
                if passed:live.LiveWall.test_30s_video_and_five_text_pack_qa_timing(self)
                else:
                    with self.assertRaises(AssertionError):live.LiveWall.test_30s_video_and_five_text_pack_qa_timing(self)
            evidence=read_json(self.root/'test52-results/live-fix3-timing.json')
            self.assertEqual(evidence['meets_target'],passed)
            self.assertAlmostEqual(evidence['single_seconds'],single)
            self.assertAlmostEqual(evidence['pack_seconds'],pack)


if __name__=='__main__':unittest.main()
