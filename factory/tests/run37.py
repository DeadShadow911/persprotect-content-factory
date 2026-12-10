"""Isolated offline suite runner. All scratch and logs remain inside factory/."""
import os
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parents[1]
scratch = HERE / '.test37'
for name in ('tmp', 'localappdata'):
    (scratch / name).mkdir(parents=True, exist_ok=True)
os.environ.update(TEMP=str(scratch / 'tmp'), TMP=str(scratch / 'tmp'), LOCALAPPDATA=str(scratch / 'localappdata'),
                  PYTHONDONTWRITEBYTECODE='1', PYTHONIOENCODING='utf-8', FACTORY_CODEX_BIN='__disabled__',
                  VIF_HF_CLI='__disabled__', FACTORY_SKIP_LIVE='1')
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent))

if __name__ == '__main__':
    target = sys.argv[1] if len(sys.argv) > 1 else 'new'
    if target == 'full':
        suite = unittest.defaultTestLoader.discover(str(HERE / 'tests'), top_level_dir=str(HERE.parent))
    else:
        names = (['factory.tests.test_brief37', 'factory.tests.test_docs', 'factory.tests.test_hermes_manual'] if target == 'new'
                 else ['factory.tests.' + n for n in target.split(',')])
        suite = unittest.defaultTestLoader.loadTestsFromNames(names)
    with (HERE / ('test37-' + ('full' if target == 'full' else 'new') + '.log')).open('w', encoding='utf-8') as log:
        oldout, olderr = sys.stdout, sys.stderr
        sys.stdout = sys.stderr = log
        try:
            result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
        finally:
            sys.stdout, sys.stderr = oldout, olderr
    print(f'{result.testsRun} tests; failures={len(result.failures)} errors={len(result.errors)} skipped={len(result.skipped)}')
    sys.exit(not result.wasSuccessful())
