"""Execute the unchanged REVIEW-18 exact script in an isolated evidence namespace.
Only the new budget binding and explicit fixture-only order override are added.
Historical fixture ffprobe/decode/ASR doubles remain labelled in the original runner.
"""
import json
import os
from pathlib import Path
import sys
import tempfile
import types
import time
import unittest
from unittest.mock import patch

FACTORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FACTORY))
import hf_cli as H
import vif_ledger as L
import vif_plan as P
from core import read_json, write_json


class ExactReplay(unittest.TestCase):
    def test_original_review18_exact_script_with_new_guards(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'review18'; root.mkdir()
            module = types.ModuleType('review_runner')
            module.__file__ = str(FACTORY / 'tests/fixtures/review18/review_runner.py')
            source = Path(module.__file__).read_text(encoding='utf-8')
            source = source.replace('ROOT = Path(__file__).resolve().parent', 'ROOT = Path(' + repr(str(root)) + ')')
            source = source.replace('FACTORY = ROOT.parent', 'FACTORY = Path(' + repr(str(FACTORY)) + ')')
            source = source.replace('REPO = FACTORY.parent', 'REPO = Path(' + repr(str(FACTORY.parent)) + ')')
            real_submit, real_plan, real_init = H.submit_batch, P.plan_concepts, L.init
            name = 'C01-ABC-2026-10-03'
            def plan(*args, **kwargs):
                result = real_plan(*args, **kwargs)
                state = Path(args[2]); q = read_json(state / 'queue.json')
                q['requests'][result['request_id']]['budget_credits'] = 40
                write_json(state / 'queue.json', q)
                return result
            def init(state, *args, **kwargs):
                result = real_init(state, *args, **kwargs)
                if name not in L._load(state).get('budgets', {}):
                    L.add_budget(state, name, 40, 'REVIEW18 exact FAKE ONLY; no paid approval')
                return result
            def submit(*args, **kwargs):
                return real_submit(*args, **kwargs, budget_name=name, override_order=True,
                                   note='Explicit fixture-only order override: original script renders A after B; no real A QA, no paid calls')
            old_path = list(sys.path)
            try:
                with patch.dict(os.environ, VIF_HF_CLI='__disabled__', PYTHONDONTWRITEBYTECODE='1'), \
                     patch.dict(sys.modules, review_runner=module):
                    exec(compile(source, module.__file__, 'exec'), module.__dict__)
                    hash_started = time.perf_counter()
                    before = module.guarded_manifest()
                    print('REVIEW18 GUARDED HASH:', len(before), 'files,', round(time.perf_counter() - hash_started, 3), 's')
                    real_cli = module.cli
                    def cli(args, *rest, **kwargs):
                        args = list(args)
                        if args[0] == 'plan': args += ['--budget-credits', '40']
                        result = real_cli(args, *rest, **kwargs)
                        if args[:2] == ['ledger', 'init'] and result['exit'] == 0:
                            state = args[args.index('--state') + 1]
                            L.add_budget(state, name, 40, 'REVIEW18 exact FAKE ONLY; no paid approval')
                        return result
                    module.cli = cli
                    sys.path.insert(0, str(FACTORY / 'tests/fixtures/review18'))
                    with patch.object(H, 'submit_batch', side_effect=submit), patch.object(P, 'plan_concepts', side_effect=plan), patch.object(L, 'init', side_effect=init):
                        code = (FACTORY / 'tests/fixtures/review18/exact_sequence.py').read_text(encoding='utf-8')
                        scope = {'__name__':'replay19', '__file__':str(FACTORY / 'tests/fixtures/review18/exact_sequence.py')}
                        exec(compile(code, scope['__file__'], 'exec'), scope)
                    self.assertEqual(before, module.guarded_manifest(), 'replay changed production inputs or live state')
                    r = scope['R']
                    counts = {label:sum(len(r[stage + '_submit']['result']['submitted']) for stage in stages)
                              for label, stages in dict(A=['A_inputs','A_lipsync'], B=['B_voice','B_lipsync']).items()}
                    counts['C'] = len(r['C_submit']['result']['submitted'])
                    self.assertEqual(counts, dict(A=9, B=2, C=0))
                    self.assertEqual(r['ledger_final']['held'], 34.01)
                    self.assertEqual(r['ledger_final']['budgets'][name]['held'], 34.01)
                    print('ORIGINAL REVIEW18 EXACT REPLAY:', counts, 'holds', r['ledger_final']['held'], '/ 40')
                    evidence = os.environ.get('VIF_PREFLIGHT_EVIDENCE_DIR')
                    if evidence:
                        import shutil
                        dest = Path(evidence); dest.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(root / 'exact-results.json', dest / 'original-exact19.json')
            finally:
                sys.path[:] = old_path

    def test_guarded_hash_detects_changes_without_repo_walk(self):
        source = (FACTORY / 'tests/fixtures/review18/review_runner.py').read_text(encoding='utf-8')
        start = source.index('def guarded_manifest(')
        end = source.index('\n\ndef main():', start)
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp); factory = repo / 'factory'; factory.mkdir()
            scope = dict(Path=Path, hashlib=hashlib, FACTORY=factory, REPO=repo, ROOT=repo/'evidence')
            exec(source[start:end], scope)
            manifest = scope['guarded_manifest']
            for relative in ('concepts.py', 'presets/angles.json', 'executors/run.py', 'assets/logo.png', 'state/registry.json', 'state-vif/ledger.json'):
                path = factory / relative; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(b'original')
            before = manifest()
            self.assertEqual(len(before), 6)
            unrelated = repo / 'large-unrelated-media.mp4'; unrelated.write_bytes(b'unrelated')
            self.assertEqual(before, manifest())
            for relative in ('concepts.py', 'presets/angles.json', 'state/registry.json', 'state-vif/ledger.json'):
                path = factory / relative; path.write_bytes(b'changed')
                self.assertNotEqual(before, manifest(), relative)
                path.write_bytes(b'original')
            added = factory/'state/new.json'; added.write_bytes(b'new')
            self.assertNotEqual(before, manifest())
            added.unlink(); (factory/'state/registry.json').unlink()
            self.assertNotEqual(before, manifest())


if __name__ == '__main__': unittest.main()
