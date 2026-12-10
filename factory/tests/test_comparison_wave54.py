"""Critic r3: empty regions judge noise on the raw word; a big word does not hide small ones."""
import unittest

from factory import comparison_qa as Q
from wall_text_ocr import VARIANTS


def attempts(values):
    return [dict(variant=VARIANTS[n][0], ocr_lines=None if v is None else [v]) for n, v in enumerate(values)]


class EmptyRegion(unittest.TestCase):
    def test_real_text_fails_and_texture_passes(self):
        for word in ('BONUS', 'logo', "don't", '2026', '#'):
            with self.subTest(word=word):
                self.assertEqual(Q.reconcile('', attempts(['', '', word, '', '']), junk_allowed=True)['status'], 'FAIL')
        for word in ('-3kn', '-4Vm', 'n'):
            with self.subTest(word=word):
                self.assertEqual(Q.reconcile('', attempts(['', '', word, '', '']), junk_allowed=True)['status'], 'PASS')
        self.assertEqual(Q.reconcile('', attempts(['n', '', '', 'n', '']), junk_allowed=True)['status'], 'FAIL')

    def test_strict_without_junk_allowed(self):
        self.assertEqual(Q.reconcile('', attempts(['', '', '-3kn', '', '']))['status'], 'FAIL')


if __name__ == '__main__':
    unittest.main()
