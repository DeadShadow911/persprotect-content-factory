"""Live-run findings of 09.10.2026 (lesson 4 video attempt): the npm .cmd shim corrupts multi-line prompts; `physical-hook --save` took a str."""
import argparse
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import hf_cli as H
import physical_hook


class CmdShim(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='hfshim-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.shim = self.tmp / 'higgsfield.CMD'
        self.shim.write_text('@ECHO off\r\n', encoding='utf-8')
        self.js = self.tmp / 'node_modules' / '@higgsfield' / 'cli' / 'bin' / 'higgsfield.js'

    def test_cmd_shim_resolves_to_the_node_entry_point(self):
        self.js.parent.mkdir(parents=True)
        self.js.write_text('#!/usr/bin/env node\n', encoding='utf-8')
        with patch.dict(os.environ, VIF_HF_CLI=str(self.shim)), patch.object(shutil, 'which', lambda name: r'C:\node\node.exe' if name == 'node' else None):
            self.assertEqual(H.cli_prefix(), [r'C:\node\node.exe', str(self.js)])
        with patch.dict(os.environ, VIF_HF_CLI=''), patch.object(shutil, 'which', lambda name: {'higgsfield': str(self.shim), 'node': 'node'}.get(name)):
            self.assertEqual(H.cli_prefix(), ['node', str(self.js)])

    def test_cmd_shim_without_entry_point_is_refused(self):
        with patch.dict(os.environ, VIF_HF_CLI=str(self.shim)), patch.object(shutil, 'which', lambda name: 'node'):
            with self.assertRaises(H.CliError):
                H.cli_prefix()

    def test_explicit_argv_and_exe_stay_verbatim(self):
        exe = self.tmp / 'higgsfield.exe'
        exe.write_bytes(b'')
        with patch.dict(os.environ, VIF_HF_CLI=str(exe)):
            self.assertEqual(H.cli_prefix(), [str(exe)])
        with patch.dict(os.environ, VIF_HF_CLI=json.dumps(['node', str(self.js)])):
            self.assertEqual(H.cli_prefix(), ['node', str(self.js)])


class VideoFrames(unittest.TestCase):
    def test_missing_late_frame_is_skipped_not_fatal(self):
        """Seedance 2.0 containers report 6.08 s while the stream ends earlier: ffmpeg writes nothing at 99 % and exits 0."""
        import creative_control.tixu_zoom as Z
        tmp = Path(tempfile.mkdtemp(prefix='vqc-'))
        self.addCleanup(shutil.rmtree, tmp, True)
        calls = []

        def fake_run(args):
            calls.append(args)
            seek = float(args[args.index('-ss') + 1])
            if seek < 6.0:
                Path(args[-1]).write_bytes(b'png')
        with patch.object(Z, 'run', fake_run), patch.object(Z, 'tool', lambda name: name), \
                patch.object(Z, 'probe', lambda video: {'format': {'duration': '6.08'}}):
            frames = physical_hook.extract_video_frames('clip.mp4', tmp)
        self.assertEqual(len(calls), 7)
        self.assertEqual([f.name for f in frames], [f'frame-{i}.png' for i in range(6)])
        self.assertTrue(all(f.is_file() for f in frames))


class PhysicalHookSave(unittest.TestCase):
    def test_save_accepts_a_plain_path_string(self):
        tmp = Path(tempfile.mkdtemp(prefix='phsave-'))
        self.addCleanup(shutil.rmtree, tmp, True)
        target = tmp / 'nested' / 'start.json'
        args = argparse.Namespace(action='start', angle='spam_calls', save=str(target), out=str(tmp / 'out'), state=str(tmp / 'state'))
        with open(os.devnull, 'w', encoding='utf-8') as sink, patch('sys.stdout', new=sink):
            code = physical_hook.cmd(args)
        self.assertEqual(code, 0)
        saved = json.loads(target.read_text(encoding='utf-8'))
        self.assertTrue(saved['hooks'] and saved['systems'])


if __name__ == '__main__':
    unittest.main()
