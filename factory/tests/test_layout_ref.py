"""A LAYOUT reference replaces the carrier's written composition (Claude, live run 06.10.2026).

Without this the generator followed the written COMPOSITION of the concept and ignored the reference image: a competitor
'reply card over a portrait' came out as the carrier's own kitchen layout with the text on the right.
"""
import unittest

from factory import prompt_builder as PB

BASE = ('HERO: a woman. COMPOSITION: 9:16 frame. Place the hero away from the right text area; text on the right. '
        'Leave explicit negative space for the text and keep safe margins of at least 8%. TEXT OVERLAY: on the overlay only, '
        'render exactly these strings and nothing else, headline: "HOW TO GET RID OF SPAM CALLS". NEGATIVES: no logos.')


class LayoutReference(unittest.TestCase):
    def test_layout_ref_replaces_written_composition(self):
        out = PB.finish_prompt(BASE, 2, [{'id': 'R094', 'role': 'layout', 'path': 'x', 'sha256': 'y'}])
        self.assertIn('COMPOSITION: 9:16 frame. Copy the layout of Image 1:', out)
        self.assertNotIn('text on the right', out)
        self.assertIn('TEXT OVERLAY: on the overlay only', out)
        self.assertIn('HERO: a woman.', out)

    def test_layout_index_follows_attachment_order(self):
        refs = [{'id': 'R001', 'role': 'identity'}, {'id': 'R094', 'role': 'layout'}]
        self.assertIn('Copy the layout of Image 2:', PB.finish_prompt(BASE, 2, refs))

    def test_style_or_identity_refs_keep_the_written_composition(self):
        for role in ('style', 'identity'):
            out = PB.finish_prompt(BASE, 2, [{'id': 'R001', 'role': role}])
            self.assertIn('text on the right', out)

    def test_no_refs_byte_identical(self):
        self.assertEqual(PB.finish_prompt(BASE, 1, None), BASE)


if __name__ == '__main__':
    unittest.main()
