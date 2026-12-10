"""The grid text check on real readings of 02.11.2026: icon crumbs and a single short misread are not extra words."""
import tempfile
from pathlib import Path
import unittest

import textcheck as T


def item():
    return dict(copy=dict(hook='5 things', cta='Check', tiles=[dict(title='YOUR EMAIL', lines=['Maybe exposed']), dict(title='WHERE THEY GOT IT', lines=['Sites'])]))


class GridCheck(unittest.TestCase):
    def lines(self, *extra):
        return ['5 things', 'Maybe exposed', 'Sites', 'Check', *extra]

    def test_crumb_before_a_title_number_is_not_a_word(self):
        for extra in (['E 4. YOUR EMAIL', '...z 5. WHERE THEY GOT IT'], ['4. YOUR EMAIL', '5) WHERE THEY GOT IT'], ['4, YOUR EMAIL', 'E 5. WHERE THEY GOT IT']):
            got = T.compare_grid(item(), self.lines(*extra))
            self.assertEqual((got['status'], got['issues']), ('pass', []), extra)

    def test_a_real_word_before_the_number_stays_extra(self):
        got = T.compare_grid(item(), self.lines('Free 4. YOUR EMAIL', '5. WHERE THEY GOT IT'))
        self.assertEqual({i['word'] for i in got['issues'] if i['type'] == 'extra_word'}, {'free', '4'})

    def test_number_without_its_title_stays_extra(self):
        got = T.compare_grid(item(), self.lines('YOUR EMAIL', 'WHERE THEY GOT IT', '7.'))
        self.assertEqual([i['word'] for i in got['issues']], ['7'])

    def retry(self, first_words, others):
        first = dict(status='fail', ocr_lines=['x'], issues=[dict(type='extra_word', word=w) for w in first_words])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'image.png'
            path.write_bytes(b'x')
            answers = iter(others)
            return T.retry_static(item(), path, first, engine=lambda _: next(answers), transform=lambda src, dest, vf: dest.write_bytes(b'x'))

    def test_single_short_misread_is_noise(self):
        got = self.retry(['ioc'], [['Bloc'], ['Bloc']])
        self.assertEqual((got['status'], got['issues'], got['recovery'], got['noise_words']), ('pass', [], 'ocr_retry_noise', ['ioc']))

    def test_repeated_long_missing_or_unread_stays_fail(self):
        self.assertEqual(self.retry(['ioc'], [['Ioc'], ['Bloc']])['status'], 'fail')
        self.assertEqual(self.retry(['grandma'], [['x'], ['y']])['status'], 'fail')
        self.assertEqual(self.retry(['ioc'], [None, None])['status'], 'fail')
        first = dict(status='fail', ocr_lines=['x'], issues=[dict(type='extra_word', word='ioc'), dict(type='missing_word', word='check')])
        self.assertFalse(T.grid_noise_only(first, [dict(variant='original', ocr_lines=['x']), dict(variant='x2', ocr_lines=['y'])]))

    def test_plain_statics_are_not_touched(self):
        first = dict(status='fail', ocr_lines=['x'], issues=[dict(type='extra_word', word='ioc')])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'image.png'
            path.write_bytes(b'x')
            answers = iter([['y'], ['y']])
            got = T.retry_static(dict(copy=dict(hook='h', cta='c')), path, first, engine=lambda _: next(answers), transform=lambda src, dest, vf: dest.write_bytes(b'x'))
        self.assertEqual(got['status'], 'fail')


if __name__ == '__main__':
    unittest.main()
