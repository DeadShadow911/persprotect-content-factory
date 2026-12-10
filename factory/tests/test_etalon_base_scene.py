# -*- coding: utf-8 -*-
"""Тесты etalon base-scene: промпт основы по сцене карточки смысла.
Запуск: python -m unittest tests.test_etalon_base_scene
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


import etalon as E  # noqa: E402
import meaning as M  # noqa: E402


ENTRY = {
    "d": "ID",
    "geo": "WW",
    "story": {
        "moment": "Someone tried my bank account at 2 a.m.",
        "step": "PersProtect warned me.",
        "result": "I changed my password."
    },
    "lines": {
        "hook": "Someone tried my bank account at 2 a.m.",
        "subtext": "PersProtect warned me.",
        "cta": "See what leaked"
    },
    "scene": "Женщина 60+ в тёмной спальне, тревога на лице"
}

GOOD = (
    "Vertical 4:5 image, portrait frame. A dark photograph of a bedroom at night. "
    "On the right a woman in her sixties sits on her bed holding a phone, "
    "the screen faces away from the camera and is not visible; "
    "her face shows worry and confusion, eyebrows raised. "
    "The left half of the frame is plain deep shadow so the words can sit on it. "
    "Realistic, cinematic, natural skin, soft cold light from the phone on her face, "
    "quiet room, an unmade bed, a lamp switched off, a window with dark curtains behind her. "
    "No words, letters, numbers, logos, watermarks or signs anywhere in the image. "
    "No text of any kind."
)


def _make_state(tmp):
    """Build a temporary state directory with etalon folders, meaning card and measure.json."""
    state = Path(tmp) / 'state'

    # fx_t1 — target folder
    t1 = state / 'etalon' / 'fx_t1'
    t1.mkdir(parents=True, exist_ok=True)
    (t1 / 'template.html').write_text(
        '<div>{{head}}</div><div>{{sub}}</div><img src="{{base}}">',
        encoding='utf-8'
    )
    E._write_json(t1 / 'measure.json', {"size": [1080, 1350]})

    # fx_s1 — sibling with same slots (head, sub) and a bases.json
    s1 = state / 'etalon' / 'fx_s1'
    s1.mkdir(parents=True, exist_ok=True)
    (s1 / 'template.html').write_text(
        '<div>{{head}}</div><div>{{sub}}</div><img src="{{base}}">',
        encoding='utf-8'
    )
    E._write_json(s1 / 'bases.json', {
        "SP": {
            "prompt": (
                "Vertical 4:5 image, portrait frame. A man on the right, "
                "the left half is plain dark wall for text. No text of any kind."
            )
        },
        "LK": {"prompt": ""}
    })

    # fx_other — different slots (should not be used)
    other = state / 'etalon' / 'fx_other'
    other.mkdir(parents=True, exist_ok=True)
    (other / 'template.html').write_text(
        '<div>{{l1}}</div>',
        encoding='utf-8'
    )
    E._write_json(other / 'bases.json', {
        "X": {"prompt": "This must not appear in examples."}
    })

    # meaning cards
    meaning_dir = Path(tmp) / 'meaning'
    presets = meaning_dir / 'presets'
    presets.mkdir(parents=True, exist_ok=True)
    E._write_json(presets / 'meaning_cards.json', {
        "cards": [
            {
                "id": "fx_card",
                "geo": "WW",
                "directions": [ENTRY]
            }
        ]
    })

    return state, meaning_dir


# ----------------------------------------------------------------

class TestBaseExamples(unittest.TestCase):
    def test_examples_from_sibling(self):
        """base_examples returns the SP prompt of fx_s1 (empty LK prompt skipped; fx_other not used)."""
        with tempfile.TemporaryDirectory() as tmp:
            state, _ = _make_state(tmp)
            examples = E.base_examples(state, 'fx_t1', ['head', 'sub'])
            self.assertEqual(len(examples), 1)
            self.assertIn('A man on the right', examples[0])
            self.assertNotIn('This must not appear', str(examples))

    def test_no_duplicates(self):
        """Duplicate prompts are not added."""
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / 'state'
            folder = state / 'etalon' / 'dup1'
            folder.mkdir(parents=True, exist_ok=True)
            (folder / 'template.html').write_text('<div>{{x}}</div>', encoding='utf-8')
            E._write_json(folder / 'bases.json', {
                "A": {"prompt": "Same prompt."},
                "B": {"prompt": "Same prompt."}
            })
            folder2 = state / 'etalon' / 'dup2'
            folder2.mkdir(parents=True, exist_ok=True)
            (folder2 / 'template.html').write_text('<div>{{x}}</div>', encoding='utf-8')
            E._write_json(folder2 / 'bases.json', {
                "C": {"prompt": "Same prompt."}
            })
            examples = E.base_examples(state, 'dup1', ['x'])
            self.assertEqual(len(examples), 1)

    def test_limit(self):
        """At most `limit` examples are returned."""
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / 'state'
            for i in range(5):
                folder = state / 'etalon' / f's{i}'
                folder.mkdir(parents=True, exist_ok=True)
                (folder / 'template.html').write_text('<div>{{x}}</div>', encoding='utf-8')
                E._write_json(folder / 'bases.json', {
                    "P": {"prompt": f"Prompt {i}."}
                })
            examples = E.base_examples(state, 'nonexistent', ['x'], limit=3)
            self.assertLessEqual(len(examples), 3)


class TestBaseSceneTask(unittest.TestCase):
    def test_contains_example(self):
        """base_scene_task contains the example line, story, scene, and rule phrases."""
        with tempfile.TemporaryDirectory() as tmp:
            state, _ = _make_state(tmp)
            examples = E.base_examples(state, 'fx_t1', ['head', 'sub'])
            task = E.base_scene_task(examples, ENTRY)
            self.assertIn('A man on the right', task)
            self.assertIn('Someone tried my bank account', task)
            self.assertIn('Женщина 60+', task)
            self.assertIn('faces away from the camera and is not visible', task)
            self.assertIn('No text of any kind.', task)

    def test_no_examples(self):
        """base_scene_task with no examples contains '(none)'."""
        task = E.base_scene_task([], ENTRY)
        self.assertIn('(none)', task)
        self.assertNotIn('- ', task.split('\n')[0])  # no dash line


class TestBaseSceneFindings(unittest.TestCase):
    def test_good_prompt(self):
        """GOOD prompt with normal texts → []."""
        findings = E.base_scene_findings(GOOD, ['Someone tried my bank account'])
        self.assertEqual(findings, [])

    def test_base_mood(self):
        """Prompt with 'a smiling woman' and trouble texts → base_mood."""
        prompt = "A smiling woman in her sixties in a dark bedroom."
        texts = ["I was scammed out of my savings"]
        findings = E.base_scene_findings(prompt, texts)
        rules = [f['rule'] for f in findings]
        self.assertIn('base_mood', rules)

    def test_no_text_rule(self):
        """Prompt without 'no text' → no_text_rule."""
        prompt = "Vertical 4:5 image. A woman in a dark room."
        texts = ["Someone tried my bank account"]
        findings = E.base_scene_findings(prompt, texts)
        rules = [f['rule'] for f in findings]
        self.assertIn('no_text_rule', rules)

    def test_screen_visible(self):
        """Prompt with 'the phone screen shows the message' but no 'away from the camera' → screen_visible."""
        prompt = ("Vertical 4:5 image. A woman holds a phone, "
                  "the phone screen shows the message. No text of any kind.")
        texts = ["Someone tried my bank account"]
        findings = E.base_scene_findings(prompt, texts)
        rules = [f['rule'] for f in findings]
        self.assertIn('screen_visible', rules)

    def test_screen_visible_ok(self):
        """Prompt with 'screen' and 'faces away' → no screen_visible."""
        prompt = ("Vertical 4:5 image. A woman holds a phone, "
                  "the screen faces away from the camera. No text of any kind.")
        texts = ["Someone tried my bank account"]
        findings = E.base_scene_findings(prompt, texts)
        rules = [f['rule'] for f in findings]
        self.assertNotIn('screen_visible', rules)

    def test_prompt_length_short(self):
        """10-word prompt → prompt_length."""
        prompt = "A woman in a dark room with a phone."
        texts = ["Someone tried my bank account"]
        findings = E.base_scene_findings(prompt, texts)
        rules = [f['rule'] for f in findings]
        self.assertIn('prompt_length', rules)
        short_finding = next(f for f in findings if f['rule'] == 'prompt_length')
        self.assertIn('9 слов', short_finding['text'])

    def test_prompt_length_long(self):
        """250-word prompt → prompt_length."""
        prompt = "word " * 250
        texts = ["Someone tried my bank account"]
        findings = E.base_scene_findings(prompt, texts)
        rules = [f['rule'] for f in findings]
        self.assertIn('prompt_length', rules)


class TestBaseScene(unittest.TestCase):
    def _fake_run_ok(self, prompt, images, **kw):
        """Fake run returning the GOOD prompt."""
        self._called_with = dict(prompt=prompt, images=images, kw=kw)
        return {'json': {'prompt': GOOD}, 'cost': 0.001}

    @patch('dossier.promise_findings', return_value=[])
    def test_base_scene_creates_prompt(self, mock_pf):
        """base_scene writes bases.json with 'ID' prompt starting with 'Vertical 4:5' and ending
        with 'No text of any kind.'; file base_scene_ID.txt exists; findings == [];
        the fake run got images == [] and kind == 'etalon_base_scene'."""
        with tempfile.TemporaryDirectory() as tmp:
            state, meaning_dir = _make_state(tmp)
            self._called_with = None
            result = E.base_scene(
                'fx_t1', 'ID', 'fx_card',
                state=state, meaning_root=meaning_dir,
                run=self._fake_run_ok
            )
            # Check the run call
            self.assertIsNotNone(self._called_with)
            self.assertEqual(self._called_with['images'], [])
            self.assertEqual(self._called_with['kw']['kind'], 'etalon_base_scene')
            self.assertEqual(self._called_with['kw']['ref_id'], 'fx_t1')
            # Check prompt in result
            self.assertIn('Vertical 4:5', result['prompt'])
            self.assertIn('No text of any kind.', result['prompt'])
            # Check bases.json was written via base()
            folder = E._folder(state, 'fx_t1')
            bases_data = json.loads((folder / 'bases.json').read_text(encoding='utf-8'))
            self.assertIn('ID', bases_data)
            id_rec = bases_data['ID']
            self.assertTrue(id_rec['prompt'].startswith('Vertical 4:5'))
            self.assertTrue(id_rec['prompt'].endswith('No text of any kind.'))
            # Check base_scene_ID.txt exists
            self.assertTrue((folder / 'base_scene_ID.txt').is_file())
            self.assertEqual(
                (folder / 'base_scene_ID.txt').read_text(encoding='utf-8'),
                GOOD
            )
            # Check findings
            self.assertEqual(result['findings'], [])
            self.assertEqual(result['cost'], 0.001)
            self.assertEqual(result['name'], 'ID')

    @patch('dossier.promise_findings', return_value=[])
    def test_name_parameter(self, mock_pf):
        """name='ID2' → stored under 'ID2'."""
        with tempfile.TemporaryDirectory() as tmp:
            state, meaning_dir = _make_state(tmp)
            result = E.base_scene(
                'fx_t1', 'ID', 'fx_card',
                name='ID2',
                state=state, meaning_root=meaning_dir,
                run=self._fake_run_ok
            )
            self.assertEqual(result['name'], 'ID2')
            folder = E._folder(state, 'fx_t1')
            bases_data = json.loads((folder / 'bases.json').read_text(encoding='utf-8'))
            self.assertIn('ID2', bases_data)
            self.assertTrue((folder / 'base_scene_ID2.txt').is_file())

    @patch('dossier.promise_findings', return_value=[])
    def test_dry_true(self, mock_pf):
        """dry=True → no bases.json written in fx_t1."""
        with tempfile.TemporaryDirectory() as tmp:
            state, meaning_dir = _make_state(tmp)
            result = E.base_scene(
                'fx_t1', 'ID', 'fx_card',
                state=state, meaning_root=meaning_dir,
                run=self._fake_run_ok, dry=True
            )
            folder = E._folder(state, 'fx_t1')
            self.assertFalse((folder / 'bases.json').is_file(),
                             msg='bases.json should not be created when dry=True')
            # result still contains the prompt
            self.assertIn('Vertical 4:5', result['prompt'])

    @patch('dossier.promise_findings', return_value=[])
    def test_unknown_card(self, mock_pf):
        """Unknown card → ValueError."""
        with tempfile.TemporaryDirectory() as tmp:
            state, meaning_dir = _make_state(tmp)
            with self.assertRaises(ValueError) as ctx:
                E.base_scene(
                    'fx_t1', 'ID', 'no_such_card',
                    state=state, meaning_root=meaning_dir,
                    run=self._fake_run_ok
                )
            self.assertIn('Нет карточки смысла', str(ctx.exception))

    @patch('dossier.promise_findings', return_value=[])
    def test_empty_json_from_model(self, mock_pf):
        """Fake run returning {'json': {}} → ValueError('Модель не вернула промпт.')."""
        def bad_run(prompt, images, **kw):
            return {'json': {}}
        with tempfile.TemporaryDirectory() as tmp:
            state, meaning_dir = _make_state(tmp)
            with self.assertRaises(ValueError) as ctx:
                E.base_scene(
                    'fx_t1', 'ID', 'fx_card',
                    state=state, meaning_root=meaning_dir,
                    run=bad_run
                )
            self.assertIn('Модель не вернула промпт', str(ctx.exception))


class TestCmdBaseSceneParser(unittest.TestCase):
    def test_parser(self):
        """factory.py-free check — parse base-scene args."""
        import argparse
        p = argparse.ArgumentParser()
        sp = p.add_subparsers()
        E.register(sp)
        args = p.parse_args(['etalon', 'base-scene', 'x', '--direction', 'ID', '--meaning', 'c', '--dry'])
        self.assertEqual(args.fn, E.cmd_base_scene)
        self.assertTrue(args.dry)
        self.assertEqual(args.direction, 'ID')
        self.assertEqual(args.meaning, 'c')
        self.assertEqual(args.id, 'x')


if __name__ == '__main__':
    unittest.main()