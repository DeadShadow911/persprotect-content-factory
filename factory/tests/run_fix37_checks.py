"""Offline staging runner: redirect scratch and reject writes outside factory."""
import contextlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE.parent))
scratch = HERE / '.test37'
scratch.mkdir(exist_ok=True)
localappdata = scratch / 'localappdata'
localappdata.mkdir(exist_ok=True)
ffmpeg = Path(os.environ.get('LOCALAPPDATA', '')) / 'hermes/tools/ffmpeg-9.0.1-win32-x64/bin'
os.environ.update(TEMP=str(scratch), TMP=str(scratch), PYTHONDONTWRITEBYTECODE='1',
                  LOCALAPPDATA=str(localappdata), FACTORY_SKIP_LIVE='1',
                  PYTHONIOENCODING='utf-8', FACTORY_CODEX_BIN='__disabled__', VIF_HF_CLI='__disabled__')
tempfile.tempdir = str(scratch)
os.environ['PATH'] = str(ffmpeg) + os.pathsep + os.environ.get('PATH', '')
denied = []


def check(path):
    if isinstance(path, (str, bytes, os.PathLike)):
        resolved = Path(os.fsdecode(path)).resolve()
        if str(resolved).lower() in ('nul', '\\\\.\\nul') or os.fsdecode(path).lower() in ('nul', os.devnull.lower()):
            return
        if not resolved.is_relative_to(HERE):
            denied.append(str(resolved))
            raise PermissionError('test runner: write outside factory refused: ' + str(resolved))


def audit(event, args):
    if event == 'open':
        path, mode, flags = args
        if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
            check(path)
    elif event in ('os.remove', 'os.rmdir', 'os.mkdir', 'os.chmod', 'os.utime', 'os.truncate'):
        check(args[0])
    elif event in ('os.rename', 'os.link', 'os.symlink'):
        check(args[0]); check(args[1])
    elif event == 'shutil.copyfile':
        check(args[1])


sys.addaudithook(audit)
label = sys.argv[1]
modules = sys.argv[2:]
log = HERE / ('test-fix37-' + label + '.log')
# This existing suite rewrites its checked-in creative-control fixture.
fixture = HERE / 'creative_control/test-fixture/TEST-spec.json'
original = fixture.read_bytes() if fixture.exists() else None
with log.open('w', encoding='utf-8') as stream, contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream):
    suite = unittest.defaultTestLoader.loadTestsFromNames(modules) if modules else unittest.defaultTestLoader.discover(str(HERE / 'tests'), top_level_dir=str(HERE.parent))
    try:
        result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    finally:
        if original is not None and fixture.read_bytes() != original:
            fixture.write_bytes(original)
summary = dict(tests=result.testsRun, failures=[t.id() for t, _ in result.failures],
               errors=[t.id() for t, _ in result.errors], skipped=[t.id() for t, _ in result.skipped], denied=denied)
(HERE / ('test-fix37-' + label + '.json')).write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(summary, ensure_ascii=False))
sys.exit(not result.wasSuccessful())
