"""Optional direct-unittest bootstrap: same offline boundaries/fixtures as run38.

Installed only by staging sitecustomize. Does not change assertions or test selection;
uses the existing explicit ffmpeg integration marks and isolated music/zoom fixtures.
"""
import json
import os
from pathlib import Path
import tempfile
import unittest


def install():
    original=unittest.TextTestRunner.run
    def run(self,suite):
        from ffmpeg38 import mark
        from music_fixture38 import fixture
        from unittest.mock import patch
        import factory.tests.test_tixu_zoom as zoom
        mark(suite)
        with tempfile.TemporaryDirectory(prefix='zoom40-') as tmp,patch.object(zoom,'DIR',Path(tmp)),fixture():
            result=original(self,suite)
        root=Path(os.environ['FACTORY_TEST_ROOT'])
        denied=[json.loads(line) for path in Path(os.environ['FACTORY_TEST_DENIAL_DIR']).glob('*.jsonl') for line in path.read_text(encoding='utf-8').splitlines()]
        summary=dict(tests=result.testsRun,failures=[t.id() for t,_ in result.failures],errors=[t.id() for t,_ in result.errors],
          skipped=[dict(test=t.id(),reason=reason) for t,reason in result.skipped],unexpected_denied=[r for r in denied if not r.get('expected')],denied=denied)
        stem=os.environ.get('FACTORY_TEST_REPORT_STEM','test40-unittest')
        if not stem or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_' for c in stem):
            raise ValueError('report stem must be a filename-safe identifier')
        (root/(stem+'.json')).write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
        return result
    unittest.TextTestRunner.run=run
