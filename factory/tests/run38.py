"""Isolated runner, inherited guards for Python children; no real generation/network."""
import contextlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
import uuid

ROOT=Path(__file__).resolve().parents[1]
label=sys.argv[1] if len(sys.argv)>1 else 'new'
if not label or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_' for c in label):
    raise ValueError('runner label must be a filename-safe identifier')
scratch=ROOT/'.test38'
for name in ('tmp','localappdata','guard','cp'):
    (scratch/name).mkdir(parents=True,exist_ok=True)
os.environ.update(TEMP=str(scratch/'tmp'),TMP=str(scratch/'tmp'),LOCALAPPDATA=str(scratch/'localappdata'),
                  FACTORY_TEST_ROOT=str(ROOT),FACTORY_TEST_CP_ROOT=str(scratch/'cp'/label),
                  FACTORY_CODEX_BIN='__disabled__',VIF_HF_CLI='__disabled__',FACTORY_SKIP_LIVE='1',
                  PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8')
run_id=label+'-'+uuid.uuid4().hex
guard=scratch/'guard'/run_id
guard.mkdir(parents=True)
(guard/'sitecustomize.py').write_text('import os\ntry:\n import offline38\nexcept BaseException:\n os._exit(97)\n',encoding='utf-8')
os.environ['PYTHONPATH']=os.pathsep.join([str(guard),str(ROOT/'tests'),str(ROOT),str(ROOT.parent)])
denial_dir=scratch/'denials'/run_id
denial_dir.mkdir(parents=True)
os.environ['FACTORY_TEST_DENIAL_DIR']=str(denial_dir)
sys.path[:0]=[str(ROOT.parent),str(ROOT),str(ROOT/'tests')]
sys.dont_write_bytecode=True
tempfile.tempdir=str(scratch/'tmp')
import offline38
from unittest.mock import patch
names=sys.argv[2:] or ([] if label.startswith('full') else ['factory.tests.test_brief38','factory.tests.test_docs','factory.tests.test_hermes_manual'])
log=ROOT/f'test38-{label}.log'
with log.open('w',encoding='utf-8') as stream,contextlib.redirect_stdout(stream),contextlib.redirect_stderr(stream):
    suite=unittest.defaultTestLoader.loadTestsFromNames(names) if names else unittest.defaultTestLoader.discover(str(ROOT/'tests'),top_level_dir=str(ROOT.parent))
    from ffmpeg38 import mark
    mark(suite)
    # Existing compositor fixtures/output paths must also be private.
    import factory.tests.test_tixu_zoom as zoom
    from factory.tests.music_fixture38 import fixture as frozen_music
    with tempfile.TemporaryDirectory(prefix='zoom38-') as tmp, patch.object(zoom,'DIR',Path(tmp)), frozen_music():
        result=unittest.TextTestRunner(stream=stream,verbosity=2,
            failfast=os.environ.get('FACTORY_TEST_FAILFAST')=='1').run(suite)
denied=[json.loads(line) for path in sorted(denial_dir.glob('*.jsonl')) for line in path.read_text(encoding='utf-8').splitlines()]
unexpected=[row for row in denied if not row.get('expected')]
if unexpected:
    with log.open('a',encoding='utf-8') as stream:
        stream.write('\nOFFLINE POLICY FAILURE: '+json.dumps(unexpected,ensure_ascii=False)+'\n')
summary=dict(tests=result.testsRun,failures=[t.id() for t,_ in result.failures],errors=[t.id() for t,_ in result.errors],
             skipped=[dict(test=t.id(),reason=reason) for t,reason in result.skipped],denied=denied,unexpected_denied=unexpected)
(ROOT/f'test38-{label}.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(tests=result.testsRun,failures=len(result.failures),errors=len(result.errors),skipped=len(result.skipped),denied=len(denied),unexpected_denied=len(unexpected))))
sys.exit(not result.wasSuccessful() or bool(unexpected))
