"""Frozen, byte-verified art contexts. Never generate fixtures from live data at test time."""
import json
import shutil
import tempfile
import time
from contextlib import contextmanager, ExitStack
from pathlib import Path
from unittest.mock import patch

HERE=Path(__file__).resolve().parents[1]
FIXTURE=HERE/'tests/fixtures/anim27'


def cleanup_fixture(temp):
    """Retry only Windows sharing violations; never hide a cleanup refusal."""
    for attempt in range(6):
        target=Path(temp.name).resolve()
        if target.parent!=(HERE/'tests').resolve() or not target.name.startswith('fixture27-'):
            raise ValueError('fixture cleanup target must stay inside factory/tests')
        try:
            temp.cleanup()
            return
        except PermissionError as exc:
            if getattr(exc,'winerror',None)!=32 or attempt==5:
                raise
            time.sleep(.2)


@contextmanager
def fixture(name='base12', *, fake_measurement=True):
    import anim_art as A
    import anim_render as R
    import core
    temp=tempfile.TemporaryDirectory(prefix='fixture27-',dir=HERE/'tests')
    try:
        with ExitStack() as stack:
            root=Path(temp.name)
            stack.enter_context(patch.object(core, 'HERE', root))
            shutil.copytree(FIXTURE/'presets',root/'presets')
            shutil.copytree(FIXTURE/'assets',root/'assets')
            shutil.copyfile(FIXTURE/(name+'.json'),root/'assets/anim_art/registry.json')
            stack.enter_context(A.store(root))
            if fake_measurement:
                stack.enter_context(patch.object(R,'preflight',side_effect=lambda specs:
                    [dict(status='PASS',key=R.measurement_key(s),verification='injected unit boundary') for s in specs]))
            yield root
    finally:
        cleanup_fixture(temp)


def install(namespace, name='base12'):
    def setup():
        cm=fixture(name);namespace['_fixture27']=cm;cm.__enter__()
    def teardown():
        namespace.pop('_fixture27').__exit__(None,None,None)
    namespace['setUpModule']=setup
    namespace['tearDownModule']=teardown
