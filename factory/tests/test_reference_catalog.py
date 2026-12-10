import unittest

from factory import format_catalog as C


class ReferenceRoute(unittest.TestCase):
    def test_plain_words_find_the_route(self):
        for ask in ('найди референс для статики про спам', 'разбери эту рекламу', 'сделай как на этой картинке', 'такой же ролик как у конкурента',
                    'хочу разные виды рекламы как на runneth'):
            with self.subTest(ask=ask):
                got = C.route(ask)
                self.assertEqual(got['status'], 'match', got)
                self.assertEqual(got['best']['id'], 'reference', got)


if __name__ == '__main__':
    unittest.main()
