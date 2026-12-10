"""Four byte-pinned historical tracks in private scratch, never the live registry."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
@contextmanager
def fixture():
    import anim_music as M
    from core import write_json
    data=json.loads((ROOT/'tests/fixtures/music38.json').read_text('utf-8'))
    with tempfile.TemporaryDirectory(prefix='music38-') as tmp:
        root=Path(tmp)
        for t in data['tracks']:
            for key,hashkey in [('file','sha256'),('license_file','license_sha256')]:
                src=ROOT/'assets/music'/t[key]
                raw=src.read_bytes()
                if hashlib.sha256(raw).hexdigest()!=t[hashkey]:
                    raise AssertionError('frozen music bytes changed: '+t['track_id'])
                dst=root/t[key];dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(raw)
        write_json(root/'registry.json',data)
        original,old=M.load,M.REGISTRY
        def load(registry=None):
            return original(root/'registry.json' if registry is None or registry==old else registry)
        with patch.object(M,'load',side_effect=load):
            yield root
