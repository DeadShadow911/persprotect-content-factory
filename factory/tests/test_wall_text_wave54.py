"""Wave 54: a PASS needs exact reads from independent OCR families; a wrong word counts when families agree on it."""
import inspect
import unittest

from factory import wall_text_broll
from factory import wall_text_qa as Q
from factory.wall_text_ocr import VARIANTS


def attempts(values):
    return [dict(variant=VARIANTS[n][0], ocr_lines=None if v is None else [v]) for n, v in enumerate(values)]


class ExactFamilies(unittest.TestCase):
    def test_live_case_two_different_misreads_of_one_word_pass(self):
        # live-wall-7, 29.10, 720 px frame, line 7: `how` read as `now` and `Kow`.
        line = 'understanding how phone'
        got = Q.reconcile_ocr(line, attempts(['understanding now phone', 'understanding Kow phone', line, line, line]))
        self.assertEqual(got['status'], 'PASS', got['issues'])
        self.assertEqual(got['exact_families'], ['binary', 'gray'])
        self.assertEqual({n['variant'] for n in got['noise']}, {'original', 'x2'})
        self.assertFalse(got['recovered'])

    def test_exact_reads_from_one_family_are_not_enough(self):
        # Critic r7 no. 1: only the dependent x2/inv_x2 pair is exact.
        line = 'the caller rings'
        got = Q.reconcile_ocr(line, attempts(['the call rings', line, line, 'the caller ringz', 'the caller ringz']))
        self.assertEqual(got['status'], 'FAIL')
        self.assertIn('paragraph_ocr_mismatch', got['issues'])
        self.assertEqual(got['exact_count'], 2)
        self.assertEqual(got['exact_families'], ['gray'])

    def test_same_wrong_word_in_two_families_fails_even_with_exact_reads(self):
        line = 'the phone rings'
        got = Q.reconcile_ocr(line, attempts(['the stone rings', line, line, 'the stone rings', line]))
        self.assertEqual(got['status'], 'FAIL')
        self.assertIn('ocr_conflict', got['issues'])
        row = next(r for r in got['position_deviations'] if r['kind'] == 'replace')
        self.assertEqual((row['token'], row['count'], row['families']), ('stone', 2, ['binary', 'original']))

    def test_lost_word_extra_word_and_duplicate_still_vote_by_position(self):
        line = 'the phone rings'
        for wrong in ('the rings', 'the phone phone rings', 'the phone rings more'):
            with self.subTest(wrong=wrong):
                got = Q.reconcile_ocr(line, attempts([wrong, line, line, wrong, line]))
                self.assertEqual(got['status'], 'FAIL')
                self.assertIn('ocr_conflict', got['issues'])
        # Spelling of an inserted word does not hide it.
        got = Q.reconcile_ocr(line, attempts(['the phone rings m0re', line, line, 'the phone rings more', line]))
        self.assertEqual(got['status'], 'FAIL')

    def test_misread_is_not_counted_as_a_missing_word(self):
        line = 'the phone rings'
        got = Q.reconcile_ocr(line, attempts(['the fone rings', 'the ph0ne rings', line, line, line]))
        self.assertEqual(got['status'], 'PASS')
        self.assertFalse([r for r in got['token_count_deviations'] if r['kind'] == 'missing'])


class OutsideRegion(unittest.TestCase):
    def test_single_family_junk_is_noise_only_when_allowed(self):
        values = ['', '', 'n', '', '']
        self.assertEqual(Q.reconcile_ocr('', attempts(values), junk_allowed=True)['status'], 'PASS')
        self.assertEqual(Q.reconcile_ocr('', attempts(values))['status'], 'FAIL')

    def test_live_texture_reads_are_noise(self):
        # 02.11, 720 px frames of a photo background: only inv_x2 saw these.
        for read in ('-3kn', '-4Vm', 'Ill'):
            with self.subTest(read=read):
                got = Q.reconcile_ocr('', attempts(['', '', read, '', '']), junk_allowed=True)
                self.assertEqual(got['status'], 'PASS', got['issues'])
                self.assertTrue(got['noise'])

    def test_real_text_outside_the_lines_always_fails(self):
        for values in (['', '', 'BONUS', '', ''],             # a word in one attempt
                       ['', '', "don't", '', ''],             # critic r2: an apostrophe is not texture
                       ['', '', "you're", '', ''],
                       ['', '', '2026', '', ''],              # a long plain number is not texture
                       ['ad', '', '', 'ad', ''],              # same short token, two families
                       ['', '', '', '#', '']):                # a hashtag sign is never junk
            with self.subTest(values=values):
                got = Q.reconcile_ocr('', attempts(values), junk_allowed=True)
                self.assertEqual(got['status'], 'FAIL')
                self.assertIn('ocr_conflict', got['issues'])

    def test_failed_attempt_still_blocks_empty_region(self):
        rows = attempts([''] * 5)
        rows[2]['error'] = 'decode failed'
        got = Q.reconcile_ocr('', rows, junk_allowed=True)
        self.assertEqual(got['status'], 'FAIL')
        self.assertIn('ocr_unavailable', got['issues'])

    def test_clip_check_keeps_the_strict_default(self):
        source = inspect.getsource(wall_text_broll)
        self.assertIn("read_crop(file, '', ocr, run_ffmpeg, root)", source)
        self.assertNotIn('junk_allowed', inspect.getsource(Q.read_crop))
        self.assertFalse(inspect.signature(Q.reconcile_ocr).parameters['junk_allowed'].default)


if __name__ == '__main__':
    unittest.main()
