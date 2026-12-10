"""Accepted r4 cases, batch transport and SHA/version cache contracts, offline."""
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

from factory.tests import test_wall_text as fixtures
from factory.tests import test_wall_text_fix2 as previous
from anim_compile import Refusal
from core import read_json, write_json
import static_edit_pixels as P
import textcheck as T
import wall_text as W
import wall_text_qa as Q
import wall_text_ocr as O


class Fix3(unittest.TestCase):
    setUp = fixtures.WallText.setUp
    attempts = previous.Fix2.attempts
    transform = previous.Fix2.transform

    def image(self, name, value=0):
        file = self.root/name
        P.write(file, (40,20,bytearray([value,0,0,255]*800)))
        return file

    def test_repeated_substitution_ignores_different_other_words(self):
        expected = 'the phone rings'
        errors = ('the stone rings', 'the stone ring', 'the stone ringz')
        got = Q.reconcile_ocr(expected, self.attempts([expected, expected, *errors]), self.root)
        self.assertEqual(got['status'], 'FAIL')
        row = next(r for r in got['position_deviations'] if r['kind']=='replace' and r['position']==1)
        self.assertEqual((row['count'], row['token']), (2, 'stone'))
        self.assertEqual(got['conflicts'], ['inv_x2','binary_x2','binary_inv_x2'])
        # Wave 54: different misreads of one word are noise when two families read it exactly.
        got = Q.reconcile_ocr(expected, self.attempts([expected, expected, 'the stone rings', 'the ph0ne rings', 'the fone ringz']), self.root)
        self.assertEqual((got['status'], got['exact_families']), ('PASS', ['gray','original']))

    def test_reading_with_other_gaps_is_exact_and_letters_still_count(self):
        # Live 02.11.2026: `ifa` for `If a` (serif at phone size), `yourrelatives` for `your relatives`.
        expected = 'If a scam call ever knew your'
        merged = 'Ifa scam call ever knew your'
        got = Q.reconcile_ocr(expected, self.attempts([expected, merged, merged, merged, merged]), self.root)
        self.assertEqual((got['status'], got['exact_families']), ('PASS', ['binary','gray','original']))
        expected = 'your relatives, all on one'
        got = Q.reconcile_ocr(expected, self.attempts(['yourrelatives, all on one', 'yogrrelagives, all on one', 'yogrrelagives, all on one', expected, expected]), self.root)
        self.assertEqual((got['status'], got['exact_families']), ('PASS', ['binary','original']))
        self.assertEqual(got['conflicts'], [])
        # A gap the other way is the same letters too.
        self.assertEqual(Q.reconcile_ocr('the phone', self.attempts(['the pho ne']*5), self.root)['status'], 'PASS')
        # A changed or lost letter is never rescued by the join, in any number of families.
        for wrong in ('yourrelative, all on one', 'yourrelatives, all on on', 'yourrelatjves, all on one', 'yourrelatives, all on one more', 'your relatives all on one #'):
            self.assertEqual(Q.reconcile_ocr('your relatives, all on one', self.attempts([wrong]*5), self.root)['status'], 'FAIL', wrong)
        # The same joined misread in two families still fails.
        got = Q.reconcile_ocr('your relatives', self.attempts(['yogrrelagives', 'yogrrelagives', 'yogrrelagives', 'your relatives', 'your relatives']), self.root)
        self.assertEqual(got['status'], 'FAIL')

    def test_insertions_at_each_boundary_ignore_spelling(self):
        expected = 'the phone rings'
        for position in range(4):
            errors = []
            for token in ('more','m0re','rnore'):
                words = expected.split(); words.insert(position, token)
                errors.append(' '.join(words))
            got = Q.reconcile_ocr(expected, self.attempts([expected, expected, *errors]), self.root)
            self.assertEqual(got['status'], 'FAIL')
            row = next(r for r in got['position_deviations'] if r['kind']=='insert')
            self.assertEqual((row['position'], row['count']), (position-1,2))

    def test_duplicate_and_missing_with_other_errors_cannot_hide(self):
        expected = 'the phone rings'
        for errors, kind, position in [
                (['the phone phone rings','the phone phone ring','the phone phone ringz'], 'duplicate', 1),
                (['the rings','the ring','the ringz'], 'delete', 1)]:
            got = Q.reconcile_ocr(expected, self.attempts([expected,expected,*errors]), self.root)
            self.assertEqual(got['status'], 'FAIL')
            self.assertFalse(got['recovered'])
            row = next(r for r in got['position_deviations'] if r['kind']==kind and r['position']==position)
            self.assertEqual(row['count'], 2)

    def test_noise_and_different_positions_do_not_form_false_consensus(self):
        expected = 'calls sometimes seem unfamiliar'
        got = Q.reconcile_ocr(expected, self.attempts([expected, expected, expected, expected,
                                                    'calks sometimes seem unfamiliar']), self.root)
        self.assertEqual(got['status'], 'PASS')
        self.assertEqual(len(got['noise']), 1)
        got = Q.reconcile_ocr('the phone rings', self.attempts([
            'the phone rings', 'the phone rings', 'a phone rings', 'the stone rings', 'the phone rung']), self.root)
        self.assertEqual(got['status'], 'PASS')
        self.assertEqual(len(got['noise']), 3)
        got = Q.reconcile_ocr('the phone rings', self.attempts([
            'the phone rings', 'the phone rings', 'the phone phone phone phone rings']), self.root)
        self.assertEqual(got['status'], 'PASS')
        self.assertTrue(all(row['count']==1 for row in got['position_deviations']))

    def edge(self, text, right=True):
        words = text.split()
        return dict(schema='windows.ocr-geometry/v1', width=100, height=40, lines=[dict(text=text, words=[
            dict(text=word, bbox=[70 if right and i==len(words)-1 else i*20,5,30 if right and i==len(words)-1 else 15,15])
            for i, word in enumerate(words)])])

    def test_edge_exemption_never_covers_missing_earlier_word(self):
        for wrong in ('the ring', 'the phone phone ring', 'a phone ring'):
            attempts = self.attempts([wrong,wrong,'the phone rings','the phone rings','the phone rings'])
            for a in attempts[:2]: a['raw_ocr'] = self.edge(wrong)
            got = Q.reconcile_ocr('the phone rings', attempts, self.root)
            self.assertEqual(got['status'], 'FAIL')
            self.assertEqual(got['clipped_tokens'], [])
            self.assertFalse(got['recovered'])
        attempts = self.attempts(['the phone ring']*2+['the phone rings']*3)
        for a in attempts[:2]: a['raw_ocr'] = self.edge('the phone ring')
        got = Q.reconcile_ocr('the phone rings', attempts, self.root)
        self.assertEqual(got['status'], 'PASS')
        self.assertEqual(len(got['clipped_tokens']), 2)

    def test_cta_introductions_and_compounds_full_validation(self):
        for cta in ('Simply sign up.', 'Now download.', 'Just try it', 'Go get it.', 'So join today.',
                    'Today, start here.', 'Please just go and get started.', 'Then simply subscribe.',
                    'Now, please download.', 'Go sign up.'):
            for suffix in (cta, cta.upper()):
                with self.subTest(cta=suffix):
                    with self.assertRaisesRegex(Refusal, 'cta_not_allowed'):
                        W.validate_paragraph(fixtures.TEXT+' '+suffix, 'D', 'spam_calls', root=self.root)
        p = W.preset(self.root); p['cta_introducers'].append('immediately')
        self.assertTrue(W.selling_cta('Immediately sign up.',p))
        for sentence in ('Now people download files.', 'Simply noticing the phone was enough.',
                         'Today, people start conversations.', 'So neighbors join groups.',
                         'People go get a book.', 'People just try different approaches.'):
            self.assertFalse(W.selling_cta(sentence, p), sentence)

    def test_us_country_is_contextual_for_every_case(self):
        original = ('It helped us understand why unfamiliar phone calls kept interrupting quiet evenings at home, '
                    'and how public phone listings can become another way to reach someone.')
        for text in (original.replace('us','US'), original.upper(), original.replace('us','Us')):
            with self.assertRaisesRegex(Refusal,'first_person_experience_requires_max'):
                W.validate_paragraph(text,'D','spam_calls',root=self.root)
        for context in ('across the US', 'in the US', 'throughout the US', 'the US', 'U.S.',
                        'US-based', 'the US residents', 'the US citizens'):
            self.assertFalse(W.first_person(context), context)
            text = fixtures.TEXT.replace('unfamiliar calls',context+' calls')
            self.assertEqual(W.validate_paragraph(text,'D','spam_calls',root=self.root)['pattern'], 'D')
        for text in ('It helped US.', 'US understand the phone.', 'Talk with US.', 'US calls',
                     'It helped us across the US.', 'THE US HELPED US UNDERSTAND.',
                     'They believe in us.', 'THEY BELIEVE IN US.'):
            self.assertTrue(W.first_person(text),text)

    def test_same_frame_two_resolutions_one_graph_all_five_variants(self):
        desktop = self.root/'desktop.png'; mobile = self.root/'mobile.png'
        P.write(desktop,(108,192,bytearray([90,100,110,255]*(108*192))))
        P.write(mobile,(36,64,bytearray([90,100,110,255]*(36*64))))
        layout = dict(lines=[[120,340,730,90],[120,460,650,90]],
                      line_texts=['caller and','questions remain'],nominal_font_px=56)
        calls = []
        def runner(args): calls.append(args); return self.transform(args)
        def engine(file):
            if '.outside' in file.stem: return []
            return ['caller and' if '.line-0' in file.stem else 'questions remain']
        batch = O.OCRBatch(runner,engine,self.root)
        checked = [Q.paragraph_ocr(f,'caller and questions remain',layout,engine,runner,self.root,batch=batch)
                   for f in (desktop,mobile)]
        batch.transform_frame(); batch.finish()
        self.assertEqual(len(calls),1)
        graph = Path(calls[0][calls[0].index('-/filter_complex')+1]).read_text(encoding='utf-8')
        self.assertIn('crop=',graph); self.assertIn('split=4',graph)
        self.assertIn('negate',graph); self.assertIn('lut=',graph)
        self.assertEqual(calls[0].count('-map'),24)
        for check in checked:
            self.assertEqual(check['status'],'PASS')
            for row in check['lines']+[check['extra']]:
                self.assertEqual([a['variant'] for a in row['ocr_attempts']],[v for v,_ in O.VARIANTS])
                self.assertTrue(all(Path(a['image']).is_file() for a in row['ocr_attempts']))

    def test_video_and_pack_process_counts_without_cache_hits(self):
        # 7 samples x 2 resolutions x (10 lines + outside) x 5 variants.
        # Tiny distinct PNGs test real queue cardinality, not media performance.
        total_graphs, total_batches, total_images = 0, 0, 0
        cache = {}
        for video in range(5):
            batch = O.OCRBatch(self.transform,root=self.root,cache=cache)
            records = []
            for frame in range(7):
                for region in range(22):
                    file = self.image(f'{video}-{frame}-{region}.png',frame*22+region)
                    # Distinguish every video without increasing image size.
                    w,h,pixels = P.read(file); pixels[1] = video; P.write(file,(w,h,pixels))
                    records.append(batch.add(file,''))
                batch.transform_frame()
            with patch.object(O,'ocr_structured_batch',side_effect=lambda files,manifest: [self.edge('') for f in files]) as ocr:
                batch.finish()
            self.assertEqual(ocr.call_count,batch.workers)
            self.assertEqual(batch.stats['transform_processes'],7)
            self.assertEqual(batch.stats['ocr_images'],770)
            self.assertTrue(all(r['status']=='PASS' for r in records))
            total_graphs += batch.stats['transform_processes']
            total_batches += batch.stats['ocr_batches']; total_images += batch.stats['ocr_images']
        self.assertEqual((total_graphs,total_batches,total_images),(35,5*batch.workers,3850))

    def test_sha_cache_reuses_evidence_but_rechecks_text_and_preserves_files(self):
        cache = {}; file = self.image('first.png')
        first = O.OCRBatch(self.transform,root=self.root,cache=cache)
        good = first.add(file,'the phone rings')
        with patch.object(O,'ocr_structured_batch',side_effect=lambda files,manifest:[self.edge('the phone rings')]*len(files)): first.finish()
        self.assertEqual(good['status'],'PASS')
        for n in range(2):
            clone = self.image(f'clone{n}.png')
            batch = O.OCRBatch(self.transform,root=self.root,cache=cache)
            result = batch.add(clone,'the stone rings' if n else 'the phone rings')
            with patch.object(O,'ocr_structured_batch') as engine: batch.finish()
            engine.assert_not_called()
            self.assertEqual(batch.stats['transform_processes'],0)
            self.assertTrue(result['cache_hit'])
            self.assertEqual(result['status'],'FAIL' if n else 'PASS')
            self.assertTrue(all(Path(a['image']).parent==clone.parent and Path(a['image']).is_file()
                                for a in result['ocr_attempts']))

    def test_cache_invalidates_pixel_policy_version_and_missing_transform(self):
        for change in ('pixels','policy','version','artifact','artifact_sha'):
            with self.subTest(change=change):
                file = self.image('cache-'+change+'.png'); cache = {}
                first = O.OCRBatch(self.transform,root=self.root,cache=cache); first.add(file,'')
                with patch.object(O,'ocr_structured_batch',side_effect=lambda files,manifest:[self.edge('')]*len(files)): first.finish()
                if change=='pixels': self.image(file.name,80)
                if change=='policy':
                    p=W.preset(self.root); p['ocr_edge_tolerance_px']+=1; write_json(self.root/'presets/wall_text.json',p)
                if change=='artifact': O.variant_file(file,'x2').unlink()
                if change=='artifact_sha': O.variant_file(file,'x2').write_bytes(b'changed cached artifact')
                with patch.object(O,'CHECK_VERSION',O.CHECK_VERSION+'-changed' if change=='version' else O.CHECK_VERSION):
                    second=O.OCRBatch(self.transform,root=self.root,cache=cache)
                result=second.add(file,'')
                with patch.object(O,'ocr_structured_batch',side_effect=lambda files,manifest:[self.edge('')]*len(files)) as engine: second.finish()
                self.assertEqual(engine.call_count,second.workers); self.assertFalse(result['cache_hit'])

    def test_batch_failure_or_missing_output_cannot_certify_absence_or_enter_cache(self):
        for problem in ('missing','exception','malformed','one_unavailable'):
            file=self.image(problem+'.png'); cache={}
            def runner(args):
                if problem=='exception': raise OSError('test graph failure')
                self.transform(args)
                if problem=='missing': Path(args[-1]).unlink()
            batch=O.OCRBatch(runner,root=self.root,cache=cache); result=batch.add(file,'')
            def ocr(files,manifest):
                if problem=='malformed': return []
                values=[self.edge('') for file in files]
                if problem=='one_unavailable': values[-1]=None
                return values
            with patch.object(O,'ocr_structured_batch',side_effect=ocr): batch.finish()
            self.assertEqual(result['status'],'FAIL'); self.assertEqual(cache,{})
            self.assertEqual(len(result['ocr_attempts']),5)

    def test_manifest_transport_is_one_process_and_checks_ordered_response(self):
        files=[self.image('unicode-тест.png'),self.image('second.png',50)]
        manifest=self.root/'request.json'
        def run(args,**kwargs):
            self.assertIn('-BatchManifest',args)
            request=read_json(manifest)
            self.assertEqual(request['paths'],[str(f.resolve()) for f in files])
            rows=[dict(path=path,evidence=self.edge('hello')) for path in request['paths']]
            return subprocess.CompletedProcess(args,0,json.dumps(dict(schema='windows.ocr-batch/v1',results=rows)), '')
        with patch.object(T.subprocess,'run',side_effect=run) as process:
            got=T.ocr_structured_batch(files,manifest)
        self.assertEqual(process.call_count,1); self.assertEqual(len(got),2)
        self.assertEqual(got[0]['lines'][0]['text'],'hello')
        for payload in ({},dict(schema='windows.ocr-batch/v1',results=[dict(path='wrong',evidence=self.edge(''))]*2)):
            with patch.object(T.subprocess,'run',return_value=subprocess.CompletedProcess([],0,json.dumps(payload),'')):
                self.assertEqual(T.ocr_structured_batch(files,manifest),[None,None])
        with patch.object(T.subprocess,'run',side_effect=subprocess.TimeoutExpired('powershell',60)):
            self.assertEqual(T.ocr_structured_batch(files,manifest),[None,None])

    def test_paragraph_position_conflict_survives_outside_mask(self):
        file=self.root/'frame.png';P.write(file,(108,192,bytearray([90,100,110,255]*(108*192))))
        layout=dict(lines=[[120,340,730,90]],line_texts=['the phone rings'],nominal_font_px=56)
        def engine(path):
            if '.outside' in path.stem: return []
            if path.stem.endswith('.inv_x2'): return ['the stone rings']
            if path.stem.endswith('.binary_x2'): return ['the stone ring']
            if path.stem.endswith('.binary_inv_x2'): return ['the stone ringz']
            return ['the phone rings']
        got=Q.paragraph_ocr(file,'the phone rings',layout,engine,self.transform,self.root)
        self.assertEqual(got['status'],'FAIL'); self.assertEqual(got['extra']['status'],'PASS')
        self.assertIn('ocr_conflict',got['issues'])

    def test_qa_one_collects_all_frames_before_parallel_ocr_and_stays_unverified(self):
        folder=self.root/'qa'; folder.mkdir()
        write_json(folder/'render.json',dict(live=True))
        layout=dict(lines=[[120,340,730,90],[120,460,650,90]],
                    line_texts=['caller and','questions remain'],nominal_font_px=56)
        write_json(folder/'layout.json',dict(desktop=layout,mobile=layout))
        for name in ('layer.png','glyph-mask.png'):
            P.write(folder/name,(108,192,bytearray([0,0,0,255]*(108*192))))
        spec=dict(text='caller and questions remain',font_px=56,style='box',
                  zones=dict(status='fixture'),canvas=dict(duration_s=30,fps=30))
        def extract(media,time,dest,runner,mobile=False,mobile_width=360):
            if mobile:self.assertEqual(mobile_width,720)
            w,h=(72,128) if mobile else (108,192)
            P.write(dest,(w,h,bytearray([int(time)*5,100,110,255]*(w*h))))
            return dest
        def engine(files,manifest):
            return [self.edge('' if '.outside' in f.stem else
                             'caller and' if '.line-0' in f.stem else 'questions remain') for f in files]
        with patch.object(Q,'provenance'),patch.object(Q,'layout_issues',return_value=[]),patch.object(
                Q,'technical',return_value=[]),patch.object(Q,'extract',side_effect=extract),patch.object(
                Q,'contrast',return_value=dict(status='PASS')),patch('anim_qa.decode_evidence',return_value={}),patch.object(
                O,'ocr_structured_batch',side_effect=engine) as ocr:
            got=Q.qa_one(spec,folder,self.root,runner=self.transform,prober=lambda file:{})
        self.assertEqual(ocr.call_count,O.worker_count(W.preset(self.root)))
        self.assertEqual(got['status'],'UNVERIFIED'); self.assertFalse(got['live'])
        self.assertEqual(got['issues'],[]); self.assertEqual(len(got['samples']),7)
        self.assertEqual(got['ocr_work']['transform_processes'],7)
        self.assertEqual(got['ocr_work']['ocr_images'],7*2*3*5)
        self.assertEqual(read_json(folder/'qa.json')['status'],'UNVERIFIED')

    def test_live_timing_texts_still_pass_full_validator(self):
        for word in ('quiet','small','ordinary','familiar','nearby'):
            self.assertEqual(W.validate_paragraph(fixtures.TEXT.replace('quiet',word),'D','spam_calls',
                                                  root=self.root)['pattern'],'D')


if __name__=='__main__': unittest.main()
