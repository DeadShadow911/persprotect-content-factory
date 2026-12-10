"""Offline isolation for the ordinary `python -m unittest discover` invocation.

Does not replace discovery or select tests. Uses the same explicit ffmpeg skips,
private fixtures and inherited deny guard as run38; records the full result.
"""
import json
from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import patch


def install():
    original=unittest.TextTestRunner.run
    def run(self,suite):
        from ffmpeg38 import mark
        from music_fixture38 import fixture
        import factory.tests.test_tixu_zoom as zoom
        mark(suite)
        with tempfile.TemporaryDirectory(prefix='standard39-zoom-') as tmp,patch.object(zoom,'DIR',Path(tmp)),fixture():
            result=original(self,suite)
        root=Path(os.environ['FACTORY_TEST_ROOT'])
        denied=[json.loads(line) for p in Path(os.environ['FACTORY_TEST_DENIAL_DIR']).glob('*.jsonl') for line in p.read_text(encoding='utf-8').splitlines()]
        unexpected=[d for d in denied if not d.get('expected')]
        data=dict(command='python -m unittest discover -s factory/tests -t .',tests=result.testsRun,
                  failures=[t.id() for t,_ in result.failures],errors=[t.id() for t,_ in result.errors],
                  skipped=[dict(test=t.id(),reason=reason) for t,reason in result.skipped],denied=denied,unexpected_denied=unexpected)
        (root/'test39-standard.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
        if unexpected:raise AssertionError('standard discover violated offline guard: '+repr(unexpected))
        return result
    unittest.TextTestRunner.run=run
