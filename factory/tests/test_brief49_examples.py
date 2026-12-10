"""Wave 49: the example pictures of lessons 5–7, captured from the lesson pages, are registered with their SHA and mapped to what the factory
makes (lesson 5 → surfaces, lesson 7 → styles, lesson 6 → frames of the example clips). Offline."""
import hashlib
from pathlib import Path
import unittest

from core import HERE, read_json
import surfaces as S
import diagnostics as D


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Brief49Examples(unittest.TestCase):
    def test_lesson5_examples_are_registered_and_every_one_maps_to_a_catalogue_surface(self):
        'L5.25'
        examples = S.catalogue()['lesson_examples']
        self.assertEqual(len(examples), 33)
        ids = {r['id'] for r in S.catalogue()['surfaces']}
        self.assertTrue(all(e['surface'] in ids and sha(HERE / e['file']) == e['sha256'] for e in examples))
        self.assertEqual(S.validate_catalogue(), [])                               # a changed or missing example file is a catalogue error
        self.assertTrue({'frosted_cake', 'wall_shadow', 'bed_sheet', 'chalkboard'} <= {e['surface'] for e in examples})

    def test_lesson7_examples_are_registered_and_mapped_to_styles(self):
        'L7.24'
        examples = D.catalogue()['lesson_examples']
        self.assertEqual(len(examples), 9)
        self.assertTrue(all(e['style'] in D.catalogue()['styles'] and sha(HERE / e['file']) == e['sha256'] for e in examples))
        self.assertEqual(sum(e['exact'] for e in examples), 5)                     # five styles of the lesson; four results map to the closest

    def test_lesson6_example_frames_are_registered(self):
        'L6.12'
        data = read_json(HERE / 'presets/video/lesson6_examples.json')
        clips = [i for i in data['items'] if 'clip' in i]
        self.assertEqual(len(clips), 11)
        self.assertTrue(all(sha(HERE / f['file']) == f['sha256'] for c in clips for f in c['frames']))


if __name__ == '__main__':
    unittest.main()
