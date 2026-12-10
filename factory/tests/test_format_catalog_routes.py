"""The catalogue must stay true to the factory: every lesson has a format, every command parses, every first step really runs.

Runs real CLI subprocesses with generators disabled. A new lesson in presets/lessons.json without a catalogue row fails here.
"""
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import unittest

from factory import format_catalog as C

ROOT = Path(__file__).resolve().parents[1]

ENV = dict(os.environ, FACTORY_CODEX_BIN='__disabled__', VIF_HF_CLI='__disabled__', PYTHONDONTWRITEBYTECODE='1', PYTHONIOENCODING='utf-8')
SCRIPTS = dict(factory='factory.py', vif='vif.py')


class Catalogue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.formats = C.load(ROOT)['formats']

    def test_every_lesson_in_the_registry_has_a_format(self):
        items = json.loads((ROOT/'presets/lessons.json').read_text(encoding='utf-8'))['items']
        lessons = {i['id'].split('.', 1)[0] for i in items if re.fullmatch(r'L\d+', i['id'].split('.', 1)[0])}
        covered = {p for f in self.formats for p in f['registry']}
        self.assertFalse(lessons - covered, f'нет формата в presets/lesson_formats.json для: {sorted(lessons-covered)}')

    def test_every_doc_exists(self):
        for f in self.formats:
            with self.subTest(format=f['id']):
                self.assertTrue((ROOT/f['doc']).is_file(), f['doc'])

    def test_every_start_command_parses_with_the_real_parser(self):
        commands = {}
        for f in self.formats:
            for command in f['start']:
                self.assertTrue(command.startswith('python '), command)
                # A placeholder like <id одобренной статики> is one value for the parser.
                argv = shlex.split(re.sub(r'<[^>]+>', 'PLACEHOLDER', command))[1:]
                self.assertIn(argv[0], SCRIPTS.values(), command)
                commands.setdefault(argv[0], []).append(argv[1:])
        probe = (
            'import json,sys,importlib\n'
            'module=importlib.import_module(sys.argv[1])\n'
            'failed=[]\n'
            'for argv in json.loads(sys.argv[2]):\n'
            '    try:\n'
            '        getattr(module,"full_parser",module.build_parser)().parse_args(argv)\n'
            '    except SystemExit:\n'
            '        failed.append(argv)\n'
            'print(json.dumps(failed,ensure_ascii=False))\n')
        for script, argvs in commands.items():
            got = subprocess.run([sys.executable, '-X', 'utf8', '-B', '-c', probe, script[:-3], json.dumps(argvs, ensure_ascii=False)],
                                 cwd=ROOT, env=ENV, capture_output=True, text=True, encoding='utf-8', timeout=120)
            self.assertEqual(got.returncode, 0, got.stderr[-400:])
            self.assertEqual(json.loads(got.stdout.strip().splitlines()[-1]), [], got.stderr[-600:])

    def test_every_first_step_runs(self):
        scratch = ROOT/'.tmp'
        scratch.mkdir(exist_ok=True)
        # Some routes refuse paths outside the workspace, so the scratch folder lives inside it.
        with tempfile.TemporaryDirectory(dir=scratch) as tmp:
            for f in self.formats:
                for argv in f['smoke']:
                    with self.subTest(format=f['id'], argv=argv):
                        cmd = [sys.executable, '-X', 'utf8', '-B', SCRIPTS[argv[0]], *[a.replace('{tmp}', tmp) for a in argv[1:]]]
                        got = subprocess.run(cmd, cwd=ROOT, env=ENV, capture_output=True, text=True, encoding='utf-8', timeout=180)
                        self.assertEqual(got.returncode, 0, (got.stdout[-400:], got.stderr[-400:]))
                        self.assertTrue(got.stdout.strip(), 'команда ничего не вывела')

    def test_route_via_the_real_cli(self):
        got = subprocess.run([sys.executable, '-X', 'utf8', '-B', 'factory.py', 'catalog', 'route', 'сделай стену текста на 30 секунд'],
                             cwd=ROOT, env=ENV, capture_output=True, text=True, encoding='utf-8', timeout=120)
        self.assertEqual(got.returncode, 0, got.stderr[-400:])
        self.assertIn('Wall of text', got.stdout)
        self.assertIn('wall-text', got.stdout)

    def test_studio_menu_names_the_lesson_formats(self):
        got = subprocess.run([sys.executable, '-X', 'utf8', '-B', 'factory.py', 'studio', 'menu'], cwd=ROOT, env=ENV,
                             capture_output=True, text=True, encoding='utf-8', timeout=120)
        self.assertEqual(got.returncode, 0, got.stderr[-400:])
        self.assertIn('catalog route', got.stdout)
        for f in self.formats:
            with self.subTest(format=f['id']):
                self.assertIn(f['title_ru'], got.stdout)


if __name__ == '__main__':
    unittest.main()
