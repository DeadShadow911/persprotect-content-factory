"""BRIEF-36 offline contracts. No real Codex, network, ffmpeg or OCR."""
import argparse
import contextlib
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zlib
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from factory import factory as F
import concepts as C
import refs as R
import outputs as O
import pack as P
import core
import production as PR
from prompt_builder import load_presets, build_concept_prompt, QUALITY, TEXT_NEGATIVE, build_prompt
from executors import chatgpt_codex as E
from factory.tests.test_chatgpt_exec import FAKE


def png(path, value=1):
    def chunk(kind, payload):
        return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', zlib.crc32(kind + payload))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 8, 8, 8, 2, 0, 0, 0))
                     + chunk(b'IDAT', zlib.compress((b'\0' + bytes([value]) * 24) * 8)) + chunk(b'IEND', b''))
    return path


class Brief36(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.patch = patch.object(R, 'HERE', self.root)
        self.patch.start(); self.addCleanup(self.patch.stop)
        self.p = load_presets()
        numbering = patch.object(core, 'HERE', self.root)
        numbering.start(); self.addCleanup(numbering.stop)
        self.env = patch.dict(os.environ, FACTORY_CODEX_BIN='__disabled__', VIF_HF_CLI='__disabled__', FACTORY_UNATTENDED='0')
        self.env.start(); self.addCleanup(self.env.stop)

    def ref(self, value=1, roles='layout,style,identity'):
        return R.add(png(self.root / f'in{value}.png', value), roles, 'own:test human declaration')

    def item(self, cid='C01', **controls):
        p = PR.configure(self.p, **controls)
        c = next(c for c in p['concepts'] if c['id'] == cid)
        ratio = '9:16' if c.get('grid') else '1:1'
        return F.plan_items(p, C.concept_slots(p, c, 1, None, [ratio], {}), 1, 'AIF', False, 'chatgpt')[0]

    def cli(self, args):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream):
            code = F.main([*args, '--out', str(self.root / 'out'), '--state', str(self.root / 'state')])
        self.assertEqual(code, 0, stream.getvalue())
        return stream.getvalue()

    def latest(self):
        path = sorted((self.root / 'out').glob('*/batch.json'))[-1]
        return path.parent, core.read_json(path)

    def test_registry_dedup_roles_metadata_and_tamper(self):
        rec = self.ref()
        self.assertEqual(rec['id'], 'R001')
        self.assertEqual((rec['width'], rec['height']), (8, 8))
        self.assertEqual(self.ref()['id'], 'R001')
        self.assertEqual(len(R.registry()['items']), 1)
        refs = R.resolve(['R001', 'R001:identity'])
        self.assertEqual([r['role'] for r in refs], ['layout', 'identity'])
        self.assertEqual(set(refs[0]), {'id', 'role', 'path', 'sha256'})
        png(self.root / rec['path'], 7)
        with self.assertRaisesRegex(R.RefError, 'sha256'):
            R.verify_refs(refs)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(R.cmd_refs(argparse.Namespace(refs_action='verify')), 3)

    def test_invalid_role_limit_extension_and_header(self):
        self.ref(roles='style')
        for values in (['R001:layout'], ['R001'] * 4):
            with self.assertRaises(R.RefError): R.resolve(values)
        bad = self.root / 'bad.png'; bad.write_text('not an image')
        with self.assertRaisesRegex(R.RefError, 'header'): R.add(bad, 'style', 'test')
        bad = self.root / 'ref.md'; bad.write_text('doc')
        with self.assertRaisesRegex(R.RefError, 'not an image'): R.add(bad, 'style', 'test')

    def test_webp_dimensions_and_registration(self):
        from factory.tests.test_review36 import webp_bytes
        path = self.root / 'ref.webp'; path.write_bytes(webp_bytes(extended=True))
        rec = R.add(path, 'style', 'complete lossless WebP fixture')
        self.assertEqual((rec['width'], rec['height']), (1, 1))

    def test_grid_reference_is_explicit_and_md_refused(self):
        p = copy.deepcopy(self.p)
        g = p['grids']['grids'][0]
        png(self.root / g['reference'])
        self.assertEqual(R.resolve([], None, p), [])
        refs = R.resolve([], 'G01', p)
        self.assertEqual(refs[0]['role'], 'style')
        self.assertEqual(len(R.registry()['items']), 1)
        g['reference'] = 'lesson.md'
        with self.assertRaisesRegex(R.RefError, 'not an image'): R.resolve([], 'G01', p)

    def test_reference_prompt_order_and_no_reference_bytes(self):
        one, two = self.ref(1), self.ref(2)
        base = self.item(prompt_rev=1, disclosure='allow')
        snap = copy.deepcopy(base['effective_snapshot'])
        snap.pop('refs'); snap.pop('prompt_rev')
        self.assertEqual(build_concept_prompt(self.p, snap), base['prompt'])
        refs = R.resolve([two['id'] + ':style', one['id'] + ':identity'])
        item = self.item(prompt_rev=1, disclosure='allow', refs=refs)
        self.assertIn('Image 1 is a STYLE reference', item['prompt'])
        self.assertIn('Image 2 is the CHARACTER reference', item['prompt'])
        self.assertLess(item['prompt'].index('REFERENCE IMAGES:'), item['prompt'].index('NEGATIVES:'))
        self.assertEqual(item['refs'], item['effective_snapshot']['refs'])

    def test_revision_one_pins_unchanged(self):
        expected = {'C01': '0b9314dd4fad1dfe12d7f706396767c8be73094352b817d59615c1e3b3b6d0a2',
                    'C02': '10de8ed90c5009bad18e6bb27922c04b1f963fc492eb5ce95bf723eda02775a3'}
        for cid, sha in expected.items():
            p = PR.configure(self.p, prompt_rev=1, disclosure='allow')
            c = next(c for c in p['concepts'] if c['id'] == cid)
            ratio = '1:1' if cid == 'C01' else '9:16'
            item = F.plan_items(p, C.concept_slots(p, c, 1, None, [ratio], {}), 1, 'AIF', False, None)[0]
            self.assertEqual(hashlib.sha256(item['prompt'].encode()).hexdigest(), sha)

    def test_revision_two_exact_phrases_once_and_grid_exception(self):
        for cid in ('C01', 'C02'):
            item = self.item(cid)
            self.assertEqual(item['prompt_rev'], 2)
            self.assertEqual(item['prompt'].count(QUALITY), 1)
            self.assertEqual(item['prompt'].count(TEXT_NEGATIVE), 1)
            self.assertEqual(C.conflict_flags(self.p, item), [])
        grid = self.item('C17')
        self.assertEqual(grid['prompt'].count(QUALITY), 1)
        self.assertIn('ONLY these authored prop strings', grid['prompt'])
        self.assertIn('"Name: Alex J. Carter"', grid['prompt'])
        self.assertEqual(grid['prompt'].count('never invent names'), 1)
        self.cli(['plan', '--angle', 'spam_calls', '--format', 'alert_card', '--ratios', '1:1'])
        ordinary = self.latest()[1]['items'][0]
        self.assertEqual(ordinary['prompt'].count(TEXT_NEGATIVE), 1)

    def test_pack_like_and_redo_inherit_revision_and_refs(self):
        self.ref()
        self.cli(['pack', '--concept', 'C01', '--size', '1', '--prompt-rev', '1', '--ref', 'R001:style'])
        bdir, batch = self.latest(); parent = batch['items'][0]
        self.cli(['pack', 'like', parent['id'], '--batch', str(bdir), '--size', '1', '--change', 'ratio=4:5'])
        child = self.latest()[1]['items'][0]
        self.assertEqual((child['prompt_rev'], child['refs']), (1, parent['refs']))
        core.write_json(self.root / 'state/registry.json', {'items': {parent['id']: dict(parent, batch_id=batch['batch_id'], text_check={'status': 'fail'})}})
        self.cli(['redo', '--batch', str(bdir)])
        redo = self.latest()[1]['items'][0]
        self.assertEqual(redo['prompt'], parent['prompt'])
        self.assertEqual(redo['refs'], parent['refs'])
        self.cli(['redo', '--batch', str(bdir), '--prompt-rev', '2'])
        redo = self.latest()[1]['items'][0]
        self.assertEqual(redo['prompt_rev'], 2)
        self.assertIn(QUALITY, redo['prompt'])

    def test_missing_revision_inherits_one(self):
        self.assertEqual(PR.controls(PR.configure(self.p, parent={'id': 'old'}))['prompt_rev'], 1)

    def test_fieldless_parent_keeps_legacy_labels_without_granting_allow(self):
        parent = self.item('C02', prompt_rev=1, disclosure='allow')
        for obj in (parent, parent['effective_snapshot']):
            for field in ('prompt_rev', 'disclosure', 'refs'):
                obj.pop(field, None)
        p = PR.configure(self.p, parent=parent)
        cid, changes, _ = P.resolved_controls(p, parent, {})
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            result = P.plan_pack(p, cid, changes, parent['ratio'], 1, write=False,
                                 out=self.root / 'out', state=self.root / 'state')
        child = result['batch']['items'][0]
        self.assertEqual(child['prompt'], parent['prompt'])
        self.assertEqual(child['prompt_rev'], 1)
        self.assertEqual(child['disclosure'], 'omit')
        self.assertIn('forbidden_text', O._qa(dict(child, status='completed'), self.root))

    def test_ordinary_snapshot_and_reference_executor(self):
        self.ref()
        self.cli(['plan', '--angle', 'spam_calls', '--format', 'alert_card', '--n', '1',
                  '--ratios', '1:1', '--ref', 'R001:layout'])
        bdir, batch = self.latest(); item = batch['items'][0]
        self.assertEqual(item['refs'], item['effective_snapshot']['refs'])
        self.assertEqual(item['prompt_rev'], item['effective_snapshot']['prompt_rev'])
        self.assertEqual(build_concept_prompt(self.p, item['effective_snapshot']), item['prompt'])
        self.assertEqual(C.conflict_flags(self.p, item), [])
        fake = self.root / 'ordinary_codex.py'; fake.write_text(FAKE, encoding='utf-8')
        from factory.tests.offline_support38 import register_script
        register_script(fake)
        with patch.dict(os.environ, FACTORY_CODEX_BIN=str(fake), FAKE_BATCH=str(bdir / 'batch.json'),
                        FAKE_COUNTER=str(self.root / 'count'), FAKE_HOME=str(self.root / 'home'), FAKE_MODE='success'), \
                patch.object(E.shutil, 'which', return_value=None):
            self.assertEqual(E.submit_batch(bdir, self.root / 'state', 1, log=lambda _: None)['submitted'], [0])

    def test_all_default_concept_prompts_omit_forbidden_disclosures(self):
        for concept in C.load_concepts(self.p):
            ratios = self.p['formats'][concept['formats'][0]]['ratios']
            with contextlib.redirect_stderr(io.StringIO()):
                items = F.plan_items(self.p, C.concept_slots(self.p, concept, 1, None, ratios, {}), 1, 'AIF', False, None)
            for item in items:
                self.assertEqual(PR.forbidden_text(item, self.p['guardrails'], item['prompt']), [], concept['id'])

    def test_shared_numbering_used_by_static_anim_and_video_static(self):
        import anim
        import anim_render
        from vif_plan import plan_static_chunk
        self.cli(['pack', '--concept', 'C01', '--size', '1'])
        first = self.latest()[1]['items'][0]['id']
        with patch.object(anim_render, 'preflight', return_value={}):
            bdir = anim.save_pack(anim.plan('C02', mode='test', size=1), self.root / 'out-anim')
        second = core.read_json(bdir / 'pack.json')['specs'][0]['id']
        plan_static_chunk({'media': 'static', 'count': 1, 'angle': 'spam_calls', 'format': 'alert_card',
                           'ratios': ['1:1'], 'disclosure': 'omit'}, 1,
                          self.root / 'out-vif/static', self.root / 'state-vif/static')
        third = core.read_json(next((self.root / 'out-vif/static').glob('*/batch.json')))['items'][0]['id']
        self.assertEqual([int(i.split('_')[1]) for i in (first, second, third)], [1, 2, 3])

    def test_refs_change_request_and_base_identity(self):
        self.ref(1); self.ref(2)
        for rid in ('R001', 'R002'):
            self.cli(['pack', '--concept', 'C01', '--size', '1', '--ref', rid])
        items = [core.read_json(p)['items'][0] for p in sorted((self.root / 'out').glob('*/batch.json'))]
        self.assertEqual(len(items), 2)
        self.assertNotEqual(E.request_sha256(items[0]), E.request_sha256(items[1]))
        self.assertNotEqual(items[0]['id'], items[1]['id'])

    def test_iterate_reference_only_is_a_new_request(self):
        self.ref(1); self.ref(2)
        self.cli(['plan', '--concept', 'C01', '--n', '1', '--ref', 'R001:style'])
        parent = self.latest()[1]['items'][0]
        self.cli(['iterate', '--from', parent['id'], '--ref', 'R002:style'])
        child = self.latest()[1]['items'][0]
        self.assertEqual(child['prompt'], parent['prompt'])
        self.assertNotEqual(E.request_sha256(child), E.request_sha256(parent))
        self.assertEqual(child['refs'][0]['id'], 'R002')
        self.assertEqual(child['parent_id'], parent['id'])

    def prepare_executor(self):
        self.ref(1); self.ref(2)
        refs = R.resolve(['R002:style', 'R001:identity'])
        item = self.item('C17', refs=refs)
        bdir = self.root / 'batch'
        batch = dict(batch_id='AIF-20261006-001', created=core.now_iso(), est_credits=0, items=[item])
        core.write_json(bdir / 'batch.json', batch)
        fake = self.root / 'codex.py'
        fake.write_text(FAKE.replace("counter=Path(os.environ['FAKE_COUNTER'])", "(p/'argv.json').write_text(json.dumps(sys.argv));counter=Path(os.environ['FAKE_COUNTER'])"), encoding='utf-8')
        from factory.tests.offline_support38 import register_script
        register_script(fake)
        os.environ.update(FACTORY_CODEX_BIN=str(fake), FAKE_BATCH=str(bdir / 'batch.json'), FAKE_COUNTER=str(self.root / 'count'), FAKE_HOME=str(self.root / 'home'), FAKE_MODE='success')
        return bdir, item

    def test_codex_argv_attachments_copies_fingerprint_and_results(self):
        bdir, item = self.prepare_executor()
        with patch.object(E.shutil, 'which', return_value=None):
            report = E.submit_batch(bdir, self.root / 'state', 1, log=lambda _: None)
        self.assertEqual(report['submitted'], [0])
        work = next((bdir / 'chatgpt' / item['id']).glob('*/argv.json')).parent
        argv = core.read_json(work / 'argv.json')
        split = argv.index('--')
        self.assertEqual(split, len(argv) - 2)
        self.assertEqual([Path(argv[i + 1]).name for i, x in enumerate(argv) if x == '-i'], ['ref_1.png', 'ref_2.png'])
        self.assertIn('2 reference images are attached in order (ref_1 = Image 1, ref_2 = Image 2)', argv[-1])
        for n, ref in enumerate(item['refs'], 1):
            self.assertEqual(hashlib.sha256((work / f'ref_{n}.png').read_bytes()).hexdigest(), ref['sha256'])
        journal = core.read_json(bdir / 'jobs.json')['jobs']['0']
        self.assertEqual(journal['refs'], item['refs'])
        self.assertEqual(journal['attempts'][0]['request_sha256'], E.request_sha256(item))

    def test_ref_tamper_and_missing_ref_refuse_before_any_codex_call(self):
        bdir, item = self.prepare_executor()
        path = self.root / item['refs'][0]['path']; png(path, 12)
        with patch.object(E, 'availability', side_effect=AssertionError('must not probe/send')):
            with self.assertRaisesRegex(R.RefError, 'sha256'): E.submit_batch(bdir, self.root / 'state', 1)
            path.unlink()
            with self.assertRaisesRegex(R.RefError, 'missing'): E.submit_batch(bdir, self.root / 'state', 1)
        self.assertFalse((bdir / 'jobs.json').exists())

    def test_higgsfield_refused_before_send(self):
        import static_exec
        bdir, item = self.prepare_executor()
        b = core.read_json(bdir / 'batch.json'); b['items'][0]['model'] = 'gpt_image_2_5'
        core.write_json(bdir / 'batch.json', b)
        with self.assertRaisesRegex(ValueError, 'only the chatgpt route'):
            static_exec.submit_batch(bdir, self.root / 'state', 2)

    def test_disclosures_default_empty_and_explicit_allow(self):
        for cid in ('C01', 'C02', 'C13', 'C14', 'C15', 'C16'):
            item = self.item(cid)
            self.assertEqual(item['copy']['labels'], [], cid)
            self.assertEqual(item['disclosure'], 'omit')
        self.assertIn('Illustrative example', self.item('C02', disclosure='allow')['copy']['labels'])

    def test_anim_default_and_allow_and_forbidden_text_qa(self):
        import anim
        import anim_compile
        import anim_qa
        from factory.tests.test_anim_render import synthetic_layout
        for mode in ('omit', 'allow'):
            # This test checks disclosure and text QA, not live Chromium.
            with patch('anim_render.preflight',return_value=[]):
                spec = anim.plan('C02', size=1, mode='test', disclosure=mode)[0]
            self.assertEqual(spec['disclosure'], mode)
            self.assertEqual('Illustrative example' in spec['copy'].values(), mode == 'allow')
            anim_compile.validate_spec(spec)
            checked = anim_qa.text_qa(spec, 'fake.mp4', synthetic_layout(spec), self.root,
                                     lambda *args: {'status': 'PASS', 'ocr_lines': ['PAID PLAN']})
            self.assertEqual(checked['status'], 'FAIL' if mode == 'omit' else 'PASS')
            self.assertEqual('forbidden_text' in checked, mode == 'omit')

    def test_video_default_and_explicit_allow(self):
        from vif_concepts import resolve_rows
        from vif_recipes import load_recipes
        from vif_plan import _labels_for
        from vif_copycheck import require_copy
        lib = load_recipes(research_file=None)
        rows = [dict(concept='C01', recipe='ugc_presenter_sandwich')]
        for mode in ('omit', 'allow'):
            items, _ = resolve_rows(rows, PR.configure(self.p, disclosure=mode), lib)
            self.assertEqual(bool(items[0]['labels']), mode == 'allow')
            self.assertEqual(items[0]['disclosure'], mode)
            self.assertEqual(require_copy(items[0], [], self.p)['status'], 'pass')
        self.assertEqual(_labels_for({'labels': [], 'disclosure_labels': ['Dramatization']}, {}, 'Story'), [])
        self.assertEqual(_labels_for({'labels': [], 'disclosure_labels': ['Dramatization']}, {}, 'Story', 'allow'), ['Dramatization'])

    def test_ref_results_and_registry_survive_ingest(self):
        import jobs
        bdir, item = self.prepare_executor()
        with patch.object(E.shutil, 'which', return_value=None):
            E.submit_batch(bdir, self.root / 'state', 1, log=lambda _: None)
        args = argparse.Namespace(batch=str(bdir), state=str(self.root / 'state'), out=str(self.root), results=None, no_download=True)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(jobs.cmd_results(args), 0)
            self.assertEqual(O.cmd_ingest(args), 0)
        self.assertEqual(core.read_json(bdir / 'results.json')[0]['refs'], item['refs'])
        self.assertEqual(core.load_registry(self.root / 'state')['items'][item['id']]['refs'], item['refs'])

    def test_iterate_ref_inheritance(self):
        self.ref()
        self.cli(['plan', '--concept', 'C01', '--n', '1', '--ratios', '1:1', '--ref', 'R001:style', '--prompt-rev', '1'])
        parent = self.latest()[1]['items'][0]
        self.cli(['iterate', '--from', parent['id'], '--change', 'ratio=4:5'])
        child = self.latest()[1]['items'][0]
        self.assertEqual(child['refs'], parent['refs'])
        self.assertEqual(child['prompt_rev'], 1)

    def test_qa_forbidden_unchecked_and_allow(self):
        path = png(self.root / 'image.png')
        item = dict(self.item(), status='completed', local_path=path.name, image={'verified': True, 'check': 'png-full'},
                    job_id='job', verdict='approve', verdict_job='job')
        self.assertIn('text_unchecked', O._qa(item, self.root))
        self.assertFalse(O.ready(item, self.root)[0])
        for checked in (None, {}, {'status': 'unavailable'}, {'status': 'UNVERIFIED'}):
            self.assertIn('text_unchecked', O._qa(dict(item, text_check=checked), self.root))
        item['text_check'] = {'status': 'pass', 'ocr_lines': ['PAID---PLAN']}
        self.assertIn('forbidden_text', O._qa(item, self.root))
        item['text_check'] = {'status': 'pass', 'ocr_lines': []}; item['prompt'] += ' paid plan'
        self.assertIn('forbidden_text', O._qa(item, self.root))
        item['disclosure'] = 'allow'
        self.assertNotIn('forbidden_text', O._qa(item, self.root))
        self.assertTrue(O.ready(item, self.root)[0])

    def test_cross_root_numbers_and_export_warning(self):
        for root, num in [('out', 11), ('out-anim', 35), ('out-vif/static', 35)]:
            core.write_json(self.root / root / 'batch' / ('pack.json' if root == 'out-anim' else 'batch.json'),
                            {'specs' if root == 'out-anim' else 'items': [{'id': f'AIF_{num:03d}_v1_9x16'}]})
        with core.numbering_lock(self.root / 'out'):
            self.assertEqual(core.next_creative_number(self.root / 'out'), 36)
        stream = io.StringIO()
        with contextlib.redirect_stderr(stream): core.warn_duplicate_ids(self.root / 'out-anim', ['AIF_035_v1_9x16'])
        self.assertIn('another output root', stream.getvalue())

    def test_competitor_directions_match_taxonomy(self):
        path = HERE / '../../competitors/config.json'
        if not path.exists(): self.skipTest('competitors/config.json unavailable in isolated copy')
        directions = core.read_json(path)['cp_taxonomy']['directions']
        include = core.read_json(HERE / 'presets/learn_map.json')['competitor_directions']['include']
        self.assertEqual([v for v in include if v not in directions], [])


if __name__ == '__main__':
    unittest.main()
