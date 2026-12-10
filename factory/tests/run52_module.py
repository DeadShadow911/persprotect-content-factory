"""One module/process, no network/generators, writes only within staging w.

Inherits run38's fail-closed subprocess guard and its explicit ffmpeg markers.
The only configurable difference is the writable root w (TEMP is w/.tmp).
Uses the dated full dossier snapshot included in this staging copy.
"""
import contextlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
WORKSPACE=ROOT.parent
sys.path[:0]=[str(WORKSPACE),str(ROOT),str(ROOT/'tests')]
sys.dont_write_bytecode=True
module=sys.argv[1]
if not re.fullmatch(r'factory\.tests\.test_[a-z0-9_]+',module):
    raise ValueError('one test module required')
scratch=WORKSPACE/'.tmp'
guard=scratch/'guard52'
logs=ROOT/'test52-results'
if len(sys.argv)>2:
    label=sys.argv[2]
    if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*',label):
        raise ValueError('invalid local result label')
    logs=logs/label
denials=scratch/'denials52'/module.rsplit('.',1)[1]
for p in (scratch,guard,logs,denials,scratch/'localappdata',ROOT/'.test38/cp'):
    p.mkdir(parents=True,exist_ok=True)
# A clean per-process denial folder distinguishes regressions from prior runs.
for p in denials.glob('*.jsonl'):p.unlink()
(guard/'sitecustomize.py').write_text('import os\ntry:\n import offline38\nexcept BaseException:\n os._exit(97)\n',encoding='utf-8')
os.environ.update(TEMP=str(scratch),TMP=str(scratch),LOCALAPPDATA=str(scratch/'localappdata'),
                  FACTORY_TEST_ROOT=str(ROOT),FACTORY_TEST_WRITE_ROOT=str(WORKSPACE),
                  FACTORY_TEST_CP_ROOT=str(ROOT/'.test38/cp'),FACTORY_TEST_DENIAL_DIR=str(denials),
                  FACTORY_CODEX_BIN='__disabled__',VIF_HF_CLI='__disabled__',FACTORY_SKIP_LIVE='1',
                  PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8',
                  PYTHONPATH=os.pathsep.join([str(guard),str(ROOT/'tests'),str(ROOT),str(WORKSPACE)]))
tempfile.tempdir=str(scratch)
import offline38
from unittest.mock import patch

# The staging copy contains the full dated dossier snapshot. Use it rather
# than the older run51 transport mini-fixture, which cannot prove source counts.
fixture=ROOT/'review-evidence-2026-10-02/third-pass-dossier-snapshot-20261002.md'
if not fixture.is_file():
    raise FileNotFoundError('full local dossier snapshot required for wave52 regression')
os.environ['FACTORY_DOSSIER']=str(fixture)
path=logs/(module.rsplit('.',1)[1]+'.log')
with path.open('w',encoding='utf-8') as stream,contextlib.redirect_stdout(stream),contextlib.redirect_stderr(stream):
    suite=unittest.defaultTestLoader.loadTestsFromName(module)
    from ffmpeg38 import mark
    mark(suite)
    from music_fixture38 import fixture as music_fixture
    with music_fixture():
        result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
denied=[json.loads(line) for p in denials.glob('*.jsonl') for line in p.read_text(encoding='utf-8').splitlines()]
unexpected=[r for r in denied if not r.get('expected')]
summary=dict(module=module,tests=result.testsRun,failures=len(result.failures),errors=len(result.errors),
             skipped=[dict(test=t.id(),reason=reason) for t,reason in result.skipped],
             unexpected_denied=unexpected,fixture='full dated local dossier snapshot 2026-10-02',
             successful=result.wasSuccessful() and not unexpected)
(logs/(module.rsplit('.',1)[1]+'.json')).write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False))
if not summary['successful']:
    print(path.read_text(encoding='utf-8')[-14000:])
sys.exit(not summary['successful'])
