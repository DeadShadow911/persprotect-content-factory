"""Accepted fix4/r5 regressions. All processes/media are offline test doubles."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

from factory.tests import test_wall_text as fixtures
from factory.tests import test_wall_text_fix3 as previous
from anim_compile import Refusal
import static_edit_pixels as P
import textcheck as T
import wall_text as W
import wall_text_ocr as O
import wall_text_qa as Q


class Fix4(unittest.TestCase):
    setUp = fixtures.WallText.setUp
    attempts = previous.Fix3.attempts
    image = previous.Fix3.image
    edge = previous.Fix3.edge
    transform = previous.Fix3.transform

    def test_modern_filter_file_option_succeeds_without_legacy_or_probe_process(self):
        calls = []
        def runner(args):
            calls.append(args)
            self.assertIn('-/filter_complex', args)
            self.assertNotIn('-filter_complex_script', args)
            graph = Path(args[args.index('-/filter_complex')+1]).read_text(encoding='utf-8')
            self.assertIn('split=4', graph)
            self.assertIn('negate', graph)
            self.assertIn('lut=', graph)
            return self.transform(args)
        for n in range(2):
            batch = O.OCRBatch(runner, lambda path: [], self.root)
            got = batch.add(self.image(f'modern-{n}.png'), '')
            batch.finish()
            self.assertEqual(got['status'], 'PASS')
            self.assertEqual(batch.stats['transform_processes'], 1)
        self.assertEqual(len(calls), 2)
        self.assertEqual(O._FILTER_OPTIONS[runner], '-/filter_complex')

    def test_legacy_support_is_detected_once_for_return_code_and_exception(self):
        for raised in (False, True):
            calls = []
            def runner(args):
                calls.append(args)
                if '-/filter_complex' in args:
                    error = b"Unrecognized option '/filter_complex'.\nError splitting the argument list: Option not found"
                    if raised: raise subprocess.CalledProcessError(1, args, stderr=error)
                    return subprocess.CompletedProcess(args, 1, b'', error)
                self.assertIn('-filter_complex_script', args)
                self.assertTrue(Path(args[args.index('-filter_complex_script')+1]).is_file())
                return self.transform(args)
            for n in range(2):
                batch = O.OCRBatch(runner, lambda path: [], self.root)
                got = batch.add(self.image(f'legacy-{raised}-{n}.png'), '')
                batch.finish()
                self.assertEqual(got['status'], 'PASS')
                self.assertEqual(batch.stats['transform_processes'], 2 if n == 0 else 1)
            self.assertEqual(sum('-/filter_complex' in a for a in calls), 1)
            self.assertEqual(sum('-filter_complex_script' in a for a in calls), 2)

    def test_other_ffmpeg_errors_never_trigger_legacy_fallback(self):
        calls = []
        def runner(args):
            calls.append(args)
            raise subprocess.CalledProcessError(1, args, stderr=b'No such filter: broken')
        cache = {}
        batch = O.OCRBatch(runner, lambda path: [], self.root, cache)
        got = batch.add(self.image('broken.png'), '')
        batch.finish()
        self.assertEqual(len(calls), 1)
        self.assertNotIn(runner, O._FILTER_OPTIONS)
        self.assertEqual(got['status'], 'FAIL')
        self.assertIn('ocr_unavailable', got['issues'])
        self.assertEqual(cache, {})

    def test_duplicate_votes_survive_different_alignment_and_missing_word(self):
        expected = 'the phone rings'
        for errors in (['the phone phone rings', 'the phone phone'],
                       ['the phone phone', 'phone phone rings']):
            got = Q.reconcile_ocr(expected, self.attempts([expected, expected, *errors, expected]), self.root)
            self.assertEqual(got['status'], 'FAIL')
            self.assertFalse(got['recovered'])
            self.assertEqual(got['conflicts'], ['inv_x2', 'binary_x2'])
            row = next(r for r in got['token_count_deviations'] if r['kind']=='surplus' and r['token']=='phone')
            self.assertEqual((row['count'], row['variants']), (2, ['inv_x2', 'binary_x2']))

    def test_missing_votes_are_independent_of_position_alignment(self):
        expected = 'phone rings phone'
        got = Q.reconcile_ocr(expected, self.attempts([
            expected, expected, 'rings phone', 'phone rings', expected]), self.root)
        self.assertEqual(got['status'], 'FAIL')
        self.assertTrue(all(r['count']==1 for r in got['position_deviations']))
        self.assertIn(dict(kind='missing', token='phone', count=2, families=['binary','gray'], variants=['inv_x2','binary_x2']),
                      got['token_count_deviations'])

    def test_repeated_absence_even_with_different_errors_is_not_single_noise(self):
        expected = 'calls sometimes seem unfamiliar'
        got = Q.reconcile_ocr(expected, self.attempts([
            '', expected, expected, expected, 'sometimes seem unfamiliar']), self.root)
        self.assertEqual(got['status'], 'FAIL')
        self.assertIn(dict(kind='missing', token='calls', count=2, families=['binary','original'], variants=['original','binary_inv_x2']),
                      got['token_count_deviations'])

    def test_expected_repetition_single_noise_and_edge_recovery_are_preserved(self):
        expected = 'the phone phone rings'
        self.assertEqual(Q.reconcile_ocr(expected, self.attempts([expected]*5), self.root)['status'], 'PASS')
        got = Q.reconcile_ocr('the phone rings', self.attempts([
            'the phone rings']*4+['the phone phone rings']), self.root)
        self.assertEqual(got['status'], 'PASS')
        self.assertEqual(len(got['noise']), 1)
        attempts = self.attempts(['the phone ring']*2+['the phone rings']*3)
        for a in attempts[:2]: a['raw_ocr'] = self.edge('the phone ring')
        got = Q.reconcile_ocr('the phone rings', attempts, self.root)
        self.assertEqual(got['status'], 'PASS')
        self.assertTrue(got['recovered'])
        self.assertEqual(got['token_count_deviations'], [])

    def test_error_flag_blocks_exact_line_and_absence_in_reconciliation(self):
        for expected in ('the phone rings', ''):
            for errors in (1, 3):
                attempts = self.attempts([expected]*5)
                for a in attempts[-errors:]: a['error'] = 'decode failed'
                got = Q.reconcile_ocr(expected, attempts, self.root)
                self.assertEqual(got['status'], 'FAIL')
                self.assertIn('ocr_unavailable', got['issues'])
                self.assertEqual(got['exact_count'], 5-errors)
                self.assertEqual(got['ocr_attempts'], attempts)

    def test_batch_partial_ocr_failures_block_only_affected_region_and_cache(self):
        for expected in ('the phone rings', ''):
            for errors in (1, 3):
                cache = {}
                batch = O.OCRBatch(self.transform, root=self.root, cache=cache)
                bad = batch.add(self.image('partial.png'), expected)
                good = batch.add(self.image('peer.png', 50), expected)
                failed = [v for v,_ in O.VARIANTS[-errors:]]
                def recognize(files,manifest):
                    return [None if f.stem.startswith('partial') and any(f.stem.endswith('.'+v) for v in failed)
                            else self.edge(expected) for f in files]
                with patch.object(O, 'ocr_structured_batch', side_effect=recognize): batch.finish()
                self.assertEqual(bad['status'], 'FAIL')
                self.assertIn('ocr_unavailable', bad['issues'])
                self.assertEqual(bad['exact_count'], 5-errors)
                self.assertEqual(len(bad['ocr_attempts']), 5)
                self.assertEqual(sum(bool(a['error']) for a in bad['ocr_attempts']), errors)
                self.assertEqual(good['status'], 'PASS')
                self.assertEqual(len(cache), 1)

    def test_missing_transform_file_blocks_text_and_empty_region(self):
        for expected in ('the phone rings', ''):
            def runner(args):
                result = self.transform(args)
                Path(args[-1]).unlink()
                return result
            cache = {}
            batch = O.OCRBatch(runner, lambda path: [expected] if expected else [], self.root, cache)
            got = batch.add(self.image('missing.png'), expected)
            batch.finish()
            self.assertEqual(got['status'], 'FAIL')
            self.assertIn('ocr_unavailable', got['issues'])
            self.assertEqual(got['exact_count'], 4)
            self.assertEqual(len(got['ocr_attempts']), 5)
            self.assertEqual(cache, {})

    def test_decode_exception_blocks_pass_with_four_or_two_exact_reads(self):
        for errors in (1, 3):
            count = 0
            def engine(path):
                nonlocal count
                count += 1
                if count > 5-errors: raise UnicodeDecodeError('utf-8', b'\xff', 0, 1, 'test decode')
                return ['the phone rings']
            got = Q.read_crop(self.image('decode.png'), 'the phone rings', engine, self.transform, self.root)
            self.assertEqual(got['status'], 'FAIL')
            self.assertIn('ocr_unavailable', got['issues'])
            self.assertEqual(got['exact_count'], 5-errors)

    def malformed(self):
        for lines in ({}, '', None, [None], ['hello'], [{}], [dict(text=3, words=[])],
                      [dict(text='', words={})], [dict(text='', words='')], [dict(text='hello', words=[])],
                      [dict(text='', words=[dict(text='hello')])]):
            yield dict(self.edge(''), lines=lines)
        for bbox in ({}, '', None, [1,2,3], [1,2,True,4], [1,2,float('nan'),4], [1,2,0,4]):
            raw = self.edge('hello'); raw['lines'][0]['words'][0]['bbox'] = bbox
            yield raw
        for change in (dict(error='decode failure'), dict(width='100'), dict(height=None), dict(schema='wrong')):
            yield dict(self.edge(''), **change)
        for field in ('schema', 'width', 'height', 'lines'):
            raw = self.edge(''); raw.pop(field); yield raw

    def test_malformed_structured_evidence_never_certifies_absence_or_enters_cache(self):
        for raw in self.malformed():
            with self.subTest(raw=raw):
                self.assertFalse(T.valid_ocr_evidence(raw))
                cache = {}
                batch = O.OCRBatch(self.transform, root=self.root, cache=cache)
                got = batch.add(self.image('malformed.png'), '')
                with patch.object(O, 'ocr_structured_batch', side_effect=lambda files,manifest:[deepcopy(raw)]*len(files)): batch.finish()
                self.assertEqual(got['status'], 'FAIL')
                self.assertEqual(got['exact_count'], 0)
                self.assertIn('ocr_unavailable', got['issues'])
                self.assertTrue(all(a['error'] and a['raw_ocr'] is not None for a in got['ocr_attempts']))
                self.assertEqual(cache, {})

    def test_transport_rejects_bad_geometry_and_nonempty_row_error_preserving_peers(self):
        files = [self.image('row-a.png'), self.image('row-b.png', 50)]
        good = self.edge('the phone rings')
        rows_to_reject = [dict(evidence=raw) for raw in self.malformed()]
        rows_to_reject += [dict(evidence=good, error='decode failed'), dict(evidence=None, error='decode failed')]
        for bad in rows_to_reject:
            rows = [dict(path=str(files[0].resolve()), **bad), dict(path=str(files[1].resolve()), evidence=good, error=None)]
            response = subprocess.CompletedProcess([], 0, json.dumps(dict(schema='windows.ocr-batch/v1', results=rows)), '')
            with patch.object(T.subprocess, 'run', return_value=response):
                got = T.ocr_structured_batch(files, self.root/'manifest.json')
            self.assertEqual(got, [None, good])

    def test_valid_empty_structured_response_is_cached(self):
        cache = {}
        batch = O.OCRBatch(self.transform, root=self.root, cache=cache)
        got = batch.add(self.image('empty.png'), '')
        raw = dict(schema='windows.ocr-geometry/v1', width=40, height=20, lines=[])
        self.assertTrue(T.valid_ocr_evidence(raw))
        with patch.object(O, 'ocr_structured_batch', side_effect=lambda files,manifest:[raw]*len(files)): batch.finish()
        self.assertEqual(got['status'], 'PASS')
        self.assertEqual(got['exact_count'], 5)
        self.assertEqual(len(cache), 1)

    def test_paragraph_duplicate_and_error_cannot_hide_behind_empty_outside(self):
        file = self.root/'frame.png'
        P.write(file, (108,192,bytearray([90,100,110,255]*(108*192))))
        layout = dict(lines=[[120,340,730,90]], line_texts=['the phone rings'], nominal_font_px=56)
        for error in (False, True):
            def engine(path):
                if '.outside' in path.stem: return []
                if path.stem.endswith('.inv_x2'): return ['the phone phone rings']
                if path.stem.endswith('.binary_x2'): return None if error else ['the phone phone']
                return ['the phone rings']
            got = Q.paragraph_ocr(file, 'the phone rings', layout, engine, self.transform, self.root)
            self.assertEqual(got['status'], 'FAIL')
            self.assertEqual(got['extra']['status'], 'PASS')
            self.assertIn('ocr_unavailable' if error else 'ocr_conflict', got['issues'])

    def test_us_residents_needs_explicit_country_context_in_full_validator(self):
        original = ('It helped us residents understand why unfamiliar phone calls kept interrupting quiet evenings at home, '
                    'and how public phone listings can become another way to reach someone.')
        for text in (original, original.replace('us', 'US'), original.upper(),
                     original.replace('It helped us residents', 'For us residents'),
                     original.replace('It helped us residents understand', 'US residents can understand')):
            with self.subTest(text=text):
                self.assertTrue(W.first_person(text))
                with self.assertRaisesRegex(Refusal, 'first_person_experience_requires_max'):
                    W.validate_paragraph(text, 'D', 'spam_calls', root=self.root)
        for context in ('the US residents', 'U.S. residents', 'the US citizens', 'US-based residents', 'in the US'):
            for value in (context, context.upper(), context.lower()):
                self.assertFalse(W.first_person(value), value)
                text = fixtures.TEXT.replace('unfamiliar calls', value+' calls')
                self.assertEqual(W.validate_paragraph(text, 'D', 'spam_calls', root=self.root)['pattern'], 'D')
        for value in ('US residents', 'us citizens', 'helped us residents', 'for US residents',
                      'The US helped us residents', 'U.S. residents helped us'):
            self.assertTrue(W.first_person(value), value)

    def test_narrative_predicate_is_not_cta_but_phrase_initial_introductions_are(self):
        text = ('Neighbors meet, then go get coffee while unfamiliar phone calls interrupt quiet mornings at home, '
                'and public phone listings remain another ordinary way for strangers to reach someone.')
        self.assertEqual(W.validate_paragraph(text, 'D', 'spam_calls', root=self.root)['cta_mode'], 'none')
        p = W.preset(self.root)
        for sentence in ('Neighbors meet, then go get coffee.', 'Readers talk, then simply download files.',
                         'People meet, and then join groups.', 'Today, people start conversations.'):
            self.assertFalse(W.selling_cta(sentence, p), sentence)
        for prefix in ('', 'A thought. ', 'A thought: ', 'A thought — ', 'A thought - '):
            for cta in ('Simply sign up.', 'Now download.', 'Just try it.', 'Then go get coffee.',
                        'Today, start here.', 'Now, please download.', 'Please just go and get started.'):
                for value in (prefix+cta, (prefix+cta).upper()):
                    self.assertTrue(W.selling_cta(value, p), value)


if __name__ == '__main__': unittest.main()
