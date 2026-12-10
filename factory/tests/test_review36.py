"""REVIEW-36 reproductions. All media/engines are local fixtures, never live."""
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

from factory.tests import test_brief36 as B

C, E, F, O, P, PR, R, core = B.C, B.E, B.F, B.O, B.P, B.PR, B.R, B.core


def webp_bytes(extended=False):
    # Complete lossless 1x1 RGBA WebP bitstream (not just dimensions).
    payload = bytes.fromhex('2f00000000075081d3080020000000')
    image = b'VP8L' + struct.pack('<I', len(payload)) + payload + bytes(len(payload) % 2)  # RIFF chunks are padded to even size
    canvas = b'VP8X' + struct.pack('<I', 10) + b'\0' * 10
    body = b'WEBP' + (canvas if extended else b'') + image
    return b'RIFF' + struct.pack('<I', len(body)) + body


class Review36(unittest.TestCase):
    setUp = B.Brief36.setUp
    ref = B.Brief36.ref
    item = B.Brief36.item
    prepare_executor = B.Brief36.prepare_executor

    def record(self, lines):
        import textcheck
        item = self.item()
        checked = textcheck.compare(textcheck.expected_strings(item), textcheck.expected_strings(item) + lines)
        self.assertEqual(checked['status'], 'pass')  # comparator alone tolerates these extras
        path = B.png(self.root / 'image.png')
        return dict(item, status='completed', local_path=path.name, batch_id='test',
                    image={'verified': True, 'check': 'png-full'}, text_check=checked,
                    job_id='job', verdict='approve', verdict_job='job')

    def assert_blocked_export(self, rec):
        from export import select
        self.assertIn('forbidden_text', O._qa(rec, self.root))
        self.assertFalse(O.ready(rec, self.root)[0])
        for mode in ('ready', 'verified'):
            rows, skipped = select({'batch_id': 'test', 'items': [rec]}, {'items': {rec['id']: rec}}, self.root, mode)
            self.assertEqual(rows, [])
            self.assertIn('forbidden_text', skipped[0][1])

    def test_01_punctuation_and_ai_abbreviation_block_delivery(self):
        for text in ('A.I.-generated', 'AI_generated', 'A I generated', 'A/I/generated', 'paid_plan'):
            with self.subTest(text=text):
                self.assert_blocked_export(self.record([text]))

    def test_02_adjacent_ocr_lines_block_delivery(self):
        for lines in (['paid', 'plan'], ['A', 'I', 'generated'], ['for', 'illustration']):
            with self.subTest(lines=lines):
                self.assert_blocked_export(self.record(lines))

    def test_02_frames_and_independent_fields_are_not_joined(self):
        checked = {'status': 'PASS', 'samples': [{'ocr_lines': ['paid']}, {'ocr_lines': ['plan']}]}
        self.assertEqual(PR.text_qa_policy({}, checked)['status'], 'PASS')
        self.assertEqual(PR.forbidden_text({}, self.p['guardrails'], {'hook': 'paid', 'cta': 'plan'}), [])
        checked['samples'][1]['ocr_lines'] = ['paid', 'plan']
        self.assertEqual(PR.text_qa_policy({}, checked)['status'], 'FAIL')

    def still_fixture(self):
        import anim
        from anim_compile import file_hash
        from anim_still import still_key
        # Export-policy regression uses synthetic pixels and QA, not Chromium.
        with patch('anim_render.preflight',return_value=[]):
            spec = anim.plan('C02', mode='test', size=1)[0]
        media = B.png(self.root / 'still.png')
        checks = {k: {'status': 'PASS'} for k in ('technical', 'layout', 'copy', 'text')}
        checks.update(spec_sha256=still_key(spec), media_sha256=file_hash(media))
        verdict = dict(v='approve', media_sha256=file_hash(media), at=core.now_iso(), reviewer='Max')
        return spec, media, checks, verdict

    def test_03_still_export_rechecks_old_pass_copy_and_ocr(self):
        from anim_compile import Refusal
        from anim_still import export_gate, still_key
        for field in ('ocr', 'copy', 'missing'):
            with self.subTest(field=field):
                spec, media, checks, verdict = self.still_fixture()
                if field == 'ocr': checks['text']['ocr_lines'] = ['Illustrative', 'example']
                if field == 'copy':
                    spec['copy']['label'] = 'Illustrative example'
                    checks['text']['ocr_lines'] = ['clean']
                    checks['spec_sha256'] = still_key(spec)
                with self.assertRaises(Refusal): export_gate(spec, media, checks, verdict)

    def test_03_anim_export_rechecks_old_pass(self):
        import anim
        from anim_compile import Refusal, digest, file_hash
        spec, _, _, verdict = self.still_fixture()
        spec['id'] = spec.get('id') or 'AIF_001_v1_9x16'  # plan() returns specs before save_pack assigns ids
        batch = self.root / 'anim'; batch.mkdir()
        media = batch / (spec['id'] + '.mp4'); media.write_bytes(b'fixture')
        checks = {k: {'status': 'PASS'} for k in ('technical', 'audio', 'layout', 'copy', 'text', 'rights')}
        checks.update(spec_sha256=digest(spec), media_sha256=file_hash(media))
        checks['text']['samples'] = [{'status': 'PASS', 'ocr_lines': ['paid', 'plan']}]
        verdict['media_sha256'] = file_hash(media)
        core.write_json(batch / 'qa.json', {spec['id']: checks})
        core.write_json(batch / 'verdicts.json', {spec['id']: verdict})
        with patch.object(anim, 'inside', side_effect=lambda p: p), patch.object(anim, 'load_pack', return_value={'batch_id': 'test', 'specs': [spec]}), \
                patch('anim_music.export_gate'), patch('anim_music.track', return_value={}):
            with self.assertRaises(Refusal): anim.export_pack(batch)
        self.assertFalse((batch / 'export').exists())

    def test_03_vif_package_rechecks_old_pass(self):
        import vif_edit as V
        rd = self.root / 'render'; rd.mkdir()
        tl = dict(id='VIV_001', concept_snapshot={'controls': {}}, overlays=[], captions={}, sources={})
        qa = {'pass': True, 'states': {k: 'PASS' for k in ('technical', 'copy', 'semantic', 'text', 'human')},
              'text_check': {'status': 'PASS', 'overlays': [{'ocr_lines': ['AI_generated']}]}}
        core.write_json(rd / 'qa.json', qa)
        with patch.object(V, 'load_timeline', return_value=tl), patch.object(V, 'qa_fresh', return_value=True), \
                patch.object(V, 'probe', side_effect=AssertionError('blocked video must not be packaged')):
            dest = self.root / 'package'
            V.package([rd], dest, 'test')
        man = core.read_json(dest / 'manifest.json')
        self.assertEqual(man['approved'], [])
        self.assertEqual(man['videos'], [])
        self.assertEqual(man['excluded'][0]['states']['text'], 'FAIL')

    def test_03_static_copy_and_missing_ocr_block_old_pass(self):
        rec = self.record([])
        rec['copy']['labels'] = ['Illustrative example']
        self.assert_blocked_export(rec)
        rec = self.record([]); rec['text_check'] = {'status': 'pass'}
        self.assertIn('text_unchecked', O._qa(rec, self.root))

    def test_03_policy_version_is_recorded(self):
        checked = PR.text_qa_policy({}, {'status': 'PASS', 'ocr_lines': ['clean']})
        self.assertTrue(checked.get('visible_policy_version'))
        import textcheck
        with patch.object(textcheck, 'ocr', return_value=[]):
            self.assertTrue(textcheck.check_item(self.item(), 'fake.png').get('visible_policy_version'))

    def test_04_original_refs_are_not_read_after_attempt_registered(self):
        bdir, item = self.prepare_executor()
        original = E.J.register_attempt
        def register(*args, **kwargs):
            for ref in item['refs']: (self.root / ref['path']).unlink()
            return original(*args, **kwargs)
        with patch.object(E.J, 'register_attempt', side_effect=register), patch.object(E.shutil, 'which', return_value=None):
            E.submit_batch(bdir, self.root / 'state', 1, log=lambda _: None)
        self.assertEqual(core.read_json(bdir / 'jobs.json')['jobs']['0']['status'], 'completed')

    def test_04_changed_sent_copy_is_refused_after_attempt_registered(self):
        bdir, item = self.prepare_executor()
        original = E.J.register_attempt; registered=[]
        def register(*args, **kwargs):
            registered.append(True)
            copies=list((bdir/'chatgpt'/item['id']).glob('prepared-*/ref_*'))
            self.assertTrue(copies)
            copies[0].write_bytes(b'changed actual attachment')
            return original(*args, **kwargs)
        with patch.object(E.J,'register_attempt',side_effect=register), \
             patch.object(E,'availability',return_value={'available':True}), \
             patch.object(E.subprocess,'Popen') as create:
            with self.assertRaises(E.H.ArgError):E.submit_batch(bdir,self.root/'state',1,log=lambda _:None)
            self.assertTrue(registered)
            create.assert_not_called()
        self.assertFalse(any(r.get('status')=='submitting' for r in core.read_json(bdir/'jobs.json')['jobs'].values()))

    def test_04_preparation_race_never_leaves_submitting(self):
        bdir, item = self.prepare_executor()
        original = R.verify_refs; count = 0
        def verify(*args, **kwargs):
            nonlocal count
            paths = original(*args, **kwargs); count += 1
            if count == 2: paths[0].write_bytes(b'changed after validation')
            return paths
        with patch.object(R, 'verify_refs', side_effect=verify), patch.object(E, 'availability', return_value={'available': True}):
            with self.assertRaises((ValueError, OSError)): E.submit_batch(bdir, self.root / 'state', 1)
        journal = core.read_json(bdir / 'jobs.json', {'jobs': {}})
        self.assertFalse(any(r['status'] in ('submitting', 'unknown') for r in journal['jobs'].values()))
        self.assertFalse((self.root / 'count').exists())

    def test_04_spawn_failure_is_retryable_but_timeout_is_not(self):
        bdir, _ = self.prepare_executor()
        with patch.object(E, 'availability', return_value={'available': True}), \
                patch.object(E.subprocess, 'Popen', side_effect=OSError('cannot start codex')):
            E.submit_batch(bdir, self.root / 'state', 1, log=lambda _: None)
        rec = core.read_json(bdir / 'jobs.json')['jobs']['0']
        self.assertEqual(rec['status'], 'submission_failed')
        self.assertEqual(rec['attempts'][-1]['outcome'], 'submission_failed')
        process = Mock()
        process.communicate.side_effect = subprocess.TimeoutExpired('codex', 1)
        with patch.object(E, 'availability', return_value={'available': True}), \
                patch.object(E.subprocess, 'Popen', return_value=process):
            E.submit_batch(bdir, self.root / 'state', 1, log=lambda _: None)
            result = E.submit_batch(bdir, self.root / 'state', 1, log=lambda _: None)
        self.assertTrue(result['refused'])
        self.assertEqual(len(core.read_json(bdir / 'jobs.json')['jobs']['0']['attempts']), 2)

    def plan_args(self, out, angle='spam_calls'):
        return ['plan', '--angle', angle, '--format', 'alert_card', '--ratios', '1:1', '--out', str(out), '--state', str(self.root / 'state')]

    def number(self, out):
        return int(core.read_json(next(out.glob('*/batch.json')))['items'][0]['id'].split('_')[1])

    def test_05_distinct_output_roots_share_persistent_state(self):
        nums = []
        for name in ('a/out-custom', 'b/out-custom'):
            out = self.root / name
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(F.main(self.plan_args(out)), 0)
            nums.append(self.number(out))
        self.assertEqual(nums, [1, 2])
        self.assertTrue((self.root / 'state/numbering.json').is_file())

    def test_05_two_processes_reserve_different_numbers(self):
        outs = [self.root / 'a/out-custom', self.root / 'b/out-custom']
        processes = [subprocess.Popen([sys.executable, '-B', '-X', 'utf8', str(B.HERE / 'factory.py'), *self.plan_args(out)],
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8') for out in outs]
        for p in processes:
            stdout, stderr = p.communicate(timeout=40)
            self.assertEqual(p.returncode, 0, stdout + stderr)
        self.assertEqual(sorted(self.number(out) for out in outs), [1, 2])

    def test_06_all_21_fieldless_snapshots_and_pack_like_preserve_bytes(self):
        parents = core.read_json(B.HERE / 'tests/fixtures/brief36_legacy_items.json')
        self.assertEqual(len(parents), 21)
        for parent in parents:
            with self.subTest(cid=parent['concept_ref']):
                self.assertEqual(B.build_concept_prompt(self.p, parent['effective_snapshot']), parent['prompt'])
                p = PR.configure(self.p, parent=parent)
                cid, changes, _ = P.resolved_controls(p, parent, {})
                with contextlib.redirect_stderr(io.StringIO()):
                    _, slot = P.base_slot(p, cid, changes, [parent['ratio']])
                    child = F.plan_items(p, [slot], 1, 'AIF', False, 'chatgpt')[0]
                self.assertEqual(child['prompt_rev'], 1)
                self.assertEqual(child['prompt'], parent['prompt'])
                self.assertEqual(child['copy'], parent['copy'])

    def test_06_c22_redo_preserves_grid_and_copy(self):
        parent = next(i for i in core.read_json(B.HERE / 'tests/fixtures/brief36_legacy_items.json') if i['concept_ref'] == 'C22')
        bdir = self.root / 'old'
        core.write_json(bdir / 'batch.json', dict(batch_id='old', items=[parent], created=core.now_iso(), est_credits=0))
        core.write_json(self.root / 'state/registry.json', {'items': {parent['id']: dict(parent, batch_id='old', text_check={'status': 'fail'})}})
        out = self.root / 'out'
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(F.main(['redo', '--batch', str(bdir), '--out', str(out), '--state', str(self.root / 'state')]), 0)
        child = core.read_json(next(out.glob('*/batch.json')))['items'][0]
        self.assertEqual(child['prompt'], parent['prompt'])
        self.assertEqual(child['copy'], parent['copy'])
        self.assertEqual(child['effective_snapshot']['grid_recipe'], parent['effective_snapshot']['grid_recipe'])

    def test_07_webp_requires_image_payload(self):
        from imagecheck import read_dimensions
        body = b'WEBPVP8X' + struct.pack('<I', 10) + b'\0' * 4 + (7).to_bytes(3, 'little') + (9).to_bytes(3, 'little')
        path = self.root / 'header.webp'; path.write_bytes(b'RIFF' + struct.pack('<I', len(body)) + body)
        self.assertEqual(path.stat().st_size, 30)
        self.assertIsNone(read_dimensions(path))
        with self.assertRaises(R.RefError): R.add(path, 'style', 'header-only')

    def test_07_complete_webp_and_malformed_chunks(self):
        from imagecheck import read_dimensions
        for extended in (False, True):
            data = webp_bytes(extended)
            path = self.root / 'full.webp'; path.write_bytes(data)
            self.assertEqual(read_dimensions(path), (1, 1))
            rec = R.add(path, 'style', 'complete WebP')
            self.assertEqual((rec['width'], rec['height']), (1, 1))
            path.write_bytes(data[:-1])
            self.assertIsNone(read_dimensions(path))
        # RIFF length alone must not legitimize a truncated image chunk.
        body = b'WEBPVP8L' + struct.pack('<I', 5) + bytes.fromhex('2f00000000') + b'\0'
        path.write_bytes(b'RIFF' + struct.pack('<I', len(body)) + body)
        self.assertIsNone(read_dimensions(path))

    def test_08_signature_overrides_declared_extension(self):
        path = B.png(self.root / 'actually-png.jpg')
        rec = R.add(path, 'style', 'mislabeled PNG')
        self.assertTrue(rec['path'].endswith('.png'))
        self.assertEqual(rec['declared_ext'], '.jpg')
        self.assertEqual((self.root / rec['path']).read_bytes(), path.read_bytes())
        R.verify_refs(R.resolve([rec['id']]))


if __name__ == '__main__':
    unittest.main()
