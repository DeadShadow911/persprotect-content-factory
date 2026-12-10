"""One exhaustive result per immutable library and renderer within a suite process."""
import copy
import hashlib
import json
from pathlib import Path
import concepts as co
import prompt_builder as pb

_RESULTS = {}


def cached_audit(presets):
    library = {k: v for k, v in presets.items() if not k.startswith('_')}
    digest = hashlib.sha256(json.dumps(library, sort_keys=True).encode())
    for name in ('concepts.py', 'prompt_builder.py', 'factory.py', 'lint.py'):
        digest.update((Path(__file__).resolve().parents[1] / name).read_bytes())
    key = (digest.hexdigest(), pb.build_concept_prompt, co.semantic_flags)
    if key not in _RESULTS:
        _RESULTS[key] = co.audit_concepts(presets)
    return copy.deepcopy(_RESULTS[key])
