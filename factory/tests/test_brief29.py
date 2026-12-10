"""BRIEF-29: offline regressions; tiny media fixtures, no rendering or service calls."""
import argparse
import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from factory.tests.test_pack_planning import PackBase, ROOT
from factory.tests import test_pack_chat as Chat
from core import read_json, write_json
from prompt_builder import load_presets
from production import visible_policy_version
import anim_render as R
import concepts as C
import export as X
import hf_cli as H
import jobs as J
import pack as P
import vif_edit as E
from vif_assets import digest
from factory.dossier_import import import_dossier, json_indent, merge_hooks


class Planning29Tests(PackBase):
    def test_planned_base_warns_and_show_names_slot(self):
        source_dir, source = self.plan('--vary', 'emotion')
        code, out, err = self.cli('pack', '--concept', 'C01', '--mix', 'hook,scene,formula')
        self.assertEqual(code, 0, out + err)
        bdir = Path(out.rsplit('-> ', 1)[1].strip()).parent
        pack = read_json(bdir / 'batch.json')['pack']
        self.assertFalse(pack['base_ready'])
        self.assertEqual(pack['base_status'], 'not ingested')
        self.assertIn(f"база {source['items'][0]['id']} спланирована в {source_dir.name}, но не готова (not ingested)", err)
        self.assertIn('своя кнопка', err)
        self.assertEqual(P.album(bdir, self.state)['blocked'][0]['caption_ru'], 'база (не готова)')
        self.assertIn('не готова (not ingested)', self.cli('show', '--batch', str(bdir))[1])

    def test_completed_base_has_ready_marker_without_warning(self):
        sd, source = self.plan('--vary', 'emotion')
        Chat.ReusableBaseTests.complete(self, sd, source)
        code, out, err = self.cli('pack', '--concept', 'C01', '--mix', 'hook,scene,formula')
        self.assertEqual(code, 0, out + err)
        bd = Path(out.rsplit('-> ', 1)[1].strip()).parent
        self.assertTrue(read_json(bd / 'batch.json')['pack']['base_ready'])
        self.assertNotIn('но не готова', err)
        self.assertIn('готова (completed)', self.cli('show', '--batch', str(bd))[1])

    def test_base_readiness_rejects_stale_binding_and_defects(self):
        for rec in (None, {'status': 'planned'}, {'status': 'completed', 'batch_id': 'other'},
                    {'status': 'completed', 'batch_id': 'source', 'risk_flags': ['text_fail']},
                    {'status': 'completed', 'batch_id': 'source', 'image': {'error': 'bad'}}):
            self.assertFalse(P.base_readiness(rec, 'source')[0])

    def test_hook_variation_matches_menu_queue_top(self):
        code, out, err = self.cli('pack', 'options', 'C01', '--json')
        self.assertEqual(code, 0, err)
        top = next(e for e in json.loads(out)['elements'] if e['axis'] == 'hook')['top'][0]['id']
        # The bank insertion order used before BRIEF-29 is not a planning priority.
        _, batch = self.plan('--vary', 'hook')
        self.assertEqual(batch['items'][1]['hook_id'], top)
        self.out = self.root / 'mix'
        _, batch = self.plan('--mix', 'hook,scene,formula')
        self.assertEqual(batch['items'][1]['hook_id'], top)

    def test_like_repairs_controls_preserves_model_and_writes_no_verdict(self):
        sd, source = self.plan('--vary', 'emotion', '--model', 'alt', '--ratios', '4:5')
        before = {p: p.read_bytes() for p in sd.iterdir() if p.is_file()}
        code, out, err = self.cli('pack', 'like', source['items'][0]['id'], '--batch', str(sd), '--change', 'emotion=calm', '--model', 'alt', '--json')
        self.assertEqual(code, 0, out + err)
        batch = json.loads(out)
        self.assertEqual(len(batch['items']), 4)
        self.assertIn('companion changes: scene=S02', err)
        self.assertEqual(batch['items'][0]['effective_snapshot']['emotion'], 'calm')
        self.assertEqual(batch['items'][0]['effective_snapshot']['scene'], 'S02')
        self.assertTrue(all(i['model'] == 'gpt_image_2_5' and i['ratio'] == '4:5' for i in batch['items']))
        self.assertEqual(before, {p: p.read_bytes() for p in sd.iterdir() if p.is_file()})
        self.assertEqual(list(self.out.glob('*/verdicts.json')), [])
        self.assertFalse((self.state / 'registry.json').exists())

    def test_like_accepts_referenced_base(self):
        sd, source = self.plan('--vary', 'emotion')
        bd, batch = self.plan('--mix', 'hook,scene,formula')
        code, out, err = self.cli('pack', 'like', batch['pack']['base_ref'], '--batch', str(bd), '--change', 'emotion=calm', '--model', 'alt')
        self.assertEqual(code, 0, out + err)
        new = read_json(Path(out.rsplit('-> ', 1)[1].strip()))
        self.assertEqual(new['items'][0]['effective_snapshot']['scene'], 'S02')

    def test_like_preserves_selected_variation_controls(self):
        sd, source = self.plan('--vary', 'hook', '--model', 'alt')
        parent = source['items'][1]
        code, out, err = self.cli('pack', 'like', parent['id'], '--batch', str(sd), '--change', 'style=editorial', '--model', 'alt', '--json')
        self.assertEqual(code, 0, out + err)
        base = json.loads(out)['items'][0]
        self.assertEqual(set(C.snapshot_diff(parent['effective_snapshot'], base['effective_snapshot'])), {'style'})
        self.assertEqual(base['hook_id'], parent['hook_id'])
        self.assertEqual(base['model'], parent['model'])

    def test_like_without_snapshot_exits_three_without_new_batch(self):
        sd, source = self.plan('--vary', 'emotion')
        source['items'][0].pop('effective_snapshot')
        write_json(sd / 'batch.json', source)
        code, _, err = self.cli('pack', 'like', source['items'][0]['id'], '--batch', str(sd))
        self.assertEqual(code, 3)
        self.assertIn('iterate --from', err)
        self.assertEqual(len(list(self.out.glob('*/batch.json'))), 1)

    def test_like_keeps_cap_and_duplicate_gates(self):
        sd, source = self.plan('--vary', 'emotion', '--model', 'default')
        args = ('pack', 'like', source['items'][0]['id'], '--batch', str(sd), '--change', 'emotion=calm', '--model', 'default')
        self.assertEqual(self.cli(*args, '--max-credits', '1')[0], 3)
        self.assertEqual(self.cli(*args)[0], 0)
        code, _, err = self.cli(*args)
        self.assertEqual(code, 3)
        self.assertIn('duplicate refused', err)

    def test_spread_repeat_note_and_show(self):
        args = ('plan', '--spread', '--n', '3', '--ratios', '1:1')
        first = self.cli(*args)
        self.assertEqual(first[0], 0, str(first))
        original = read_json(Path(first[1].rsplit('-> ', 1)[1].strip()))
        code, out, err = self.cli(*args)
        self.assertEqual(code, 0, out + err)
        path = Path(out.rsplit('-> ', 1)[1].strip())
        repeated = read_json(path)
        self.assertEqual([i['repeat_of'] for i in repeated['items']], [i['id'] for i in original['items']])
        self.assertIn('note: 3 of 3 prompts were already planned', err)
        self.assertIn('this batch repeats them', err)
        self.assertIn('⚠ repeat of ' + original['items'][0]['id'], self.cli('show', '--batch', str(path.parent))[1])

    def test_unknown_hook_format_is_clean_argument_error(self):
        code, out, err = self.cli('hooks', 'rank', '--format', 'not_a_format')
        self.assertEqual(code, 3)
        self.assertIn('character_text', err)
        self.assertIn('choose one of', err)
        self.assertNotIn('Traceback', err)

    def test_export_includes_only_ready_referenced_base_and_source_column(self):
        sd, source = self.plan('--vary', 'emotion')
        Chat.ReusableBaseTests.complete(self, sd, source)
        for item in source['items']:
            self.assertEqual(self.cli('verdict', '--batch', str(sd), '--id', item['id'], '--v', 'approve')[0], 0)
        bd, batch = self.plan('--mix', 'hook,scene,formula')
        Chat.ReusableBaseTests.complete(self, bd, batch)
        self.assertEqual(self.cli('verdict', '--batch', str(bd), '--id', batch['items'][0]['id'], '--v', 'approve')[0], 0)
        code, out, err = self.cli('export', '--batch', str(bd))
        self.assertEqual(code, 0, out + err)
        manifest = read_json(bd / 'export/manifest.json')
        self.assertEqual([r['file'] for r in manifest['files']], [source['items'][0]['id'] + '.png', batch['items'][0]['id'] + '.png'])
        self.assertEqual([r['source_batch'] for r in manifest['files']], [sd.name, bd.name])
        self.assertEqual((bd / 'export' / manifest['files'][0]['file']).read_bytes(), (sd / 'img' / manifest['files'][0]['file']).read_bytes())
        self.assertEqual(X.COLUMNS[-1], 'source_batch')
        self.assertTrue((bd / 'export/manifest.csv').read_text(encoding='utf8').splitlines()[0].endswith(',source_batch'))
        rows, _ = X.select(batch, read_json(self.state / 'registry.json'), bd, 'verified')
        self.assertEqual(len(rows), 4)  # Only one item from the source batch, even in verified mode.

    def test_export_unready_base_skips_with_original_reason(self):
        sd, source = self.plan('--vary', 'emotion')
        bd, batch = self.plan('--mix', 'hook,scene,formula')
        Chat.ReusableBaseTests.complete(self, bd, batch)
        rows, skipped = X.select(batch, read_json(self.state / 'registry.json'), bd, 'verified')
        self.assertEqual(len(rows), 3)
        self.assertIn((source['items'][0]['id'], 'not ingested'), skipped)


class Package29Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.rd = self.root / 'batch/renders/V01'
        self.rd.mkdir(parents=True)
        self.tl = dict(id='V01', title='fixture', template='text_motion', sources={}, captions={'cues': []}, script={'lines': []})
        self.tl['overlays'] = [dict(text='Take the free check.', start=0, end=1, style='cta')]
        self.video = self.rd / 'V01.mp4'
        self.video.write_bytes(b'fake local mp4')
        self.qa = dict(pass_=True, states={k: 'PASS' for k in ('technical', 'copy', 'semantic', 'text', 'human')})
        self.qa['pass'] = self.qa.pop('pass_')
        # Saved synthetic OCR keeps these tests focused on hashes and source rights.
        self.qa['text_check'] = dict(status='PASS', ocr_lines=['Take the free check.'],
                                    visible_policy_version=visible_policy_version())
        self.qa.update(video_sha256=E.sha256_file(self.video), timeline_sha256=digest(self.tl))
        self.save()

    def save(self):
        write_json(self.rd / 'timeline.json', self.tl)
        write_json(self.rd / 'qa.json', self.qa)

    def package(self):
        with patch.object(E, 'probe', return_value={}):
            res = E.package([self.rd], self.root / 'package', 'fixture')
        return read_json(Path(res['manifest']))

    def concept(self):
        self.tl['concept_snapshot'] = {'fixture': True}
        self.qa['timeline_sha256'] = digest(self.tl)
        bdir = self.rd.parent.parent
        source = bdir / 'source.bin'
        source.write_bytes(b'owned source')
        item = dict(index=0, id='source', output_id='V01', input_sha256='input')
        batch = dict(batch_id='fixture', concept_bridge=True, items=[item])
        write_json(bdir / 'batch.json', batch)
        journal = J.load_jobs(bdir, H._mini(batch))
        job = 'a0000000-0000-4000-8000-000000000000'
        _, aid = J.register_attempt(journal, [0], J.evidence_map(H._mini(batch), {}, None))
        J.merge_rows(journal, [dict(index=0, job_id=job, status='completed', url='https://example.test/source')], {0}, for_attempt=aid)
        J.save_jobs(bdir, journal, {0})
        record = dict(job_id=job, sha256=E.sha256_file(source), path='source.bin', input_sha256='input', rights='own_generated', probe={'fixture': True}, bytes=source.stat().st_size)
        write_json(bdir / 'media.json', {'0': record})
        self.qa['sources_sha256'] = E.sources_digest(self.rd, self.tl)
        self.save()
        return source

    def test_current_hashes_approve_clean_legacy_package(self):
        man = self.package()
        self.assertEqual(man['approved'], ['V01'])
        self.assertEqual(man['excluded'], [])
        self.assertTrue(man['videos'][0]['qa_pass'])

    def test_current_hashes_without_saved_ocr_do_not_approve_legacy_package(self):
        self.qa.pop('text_check')
        self.save()
        man = self.package()
        self.assertEqual(man['approved'], [])
        self.assertEqual(man['excluded'][0]['reason'], 'FAIL/UNVERIFIED')
        self.assertEqual(man['excluded'][0]['states']['text'], 'UNVERIFIED')
        self.assertFalse(man['videos'][0]['qa_pass'])
        self.assertFalse(man['videos'][0]['approved'])

    def test_current_concept_sources_approve_and_copy(self):
        self.concept()
        self.assertEqual(self.package()['approved'], ['V01'])
        self.assertTrue((self.root / 'package/videos/V01/V01.mp4').exists())

    def test_sources_digest_matches_bind_qa(self):
        from vif_assemble import bind_qa
        self.concept()
        expected = self.qa['sources_sha256']
        self.qa.pop('sources_sha256')
        self.save()
        bind_qa(self.rd)
        self.assertEqual(read_json(self.rd / 'qa.json')['sources_sha256'], expected)
        self.assertTrue(E.qa_fresh(self.rd, self.tl, read_json(self.rd / 'qa.json')))

    def test_changed_video_is_stale_and_concept_is_not_copied(self):
        self.concept()
        self.video.write_bytes(b'changed after QA')
        man = self.package()
        self.assertEqual(man['approved'], [])
        self.assertEqual(man['excluded'][0]['reason'], 'qa_stale')
        self.assertEqual(man['videos'], [])
        self.assertFalse((self.root / 'package/videos/V01').exists())

    def test_changed_timeline_or_missing_hash_is_stale(self):
        for change in ('timeline', 'video_hash', 'timeline_hash', 'source_hash'):
            with self.subTest(change=change):
                self.concept()
                if change == 'timeline': self.tl['title'] = 'edited title'
                else: self.qa.pop({'video_hash': 'video_sha256', 'timeline_hash': 'timeline_sha256', 'source_hash': 'sources_sha256'}[change])
                self.save()
                self.assertFalse(E.qa_fresh(self.rd, self.tl, self.qa))

    def test_changed_source_is_stale_without_rendering(self):
        source = self.concept()
        source.write_bytes(b'changed source')
        man = self.package()
        self.assertEqual(man['excluded'][0]['reason'], 'qa_stale')
        self.assertEqual(man['videos'], [])

    def test_stale_legacy_keeps_review_copy_but_not_approval(self):
        self.video.write_bytes(b'changed legacy')
        man = self.package()
        self.assertEqual(man['excluded'][0]['reason'], 'qa_stale')
        self.assertFalse(man['videos'][0]['approved'])
        self.assertFalse(man['videos'][0]['qa_pass'])
        self.assertTrue((self.root / 'package/videos/V01/V01.mp4').exists())

    def test_dirty_destination_exits_four_and_writes_nothing(self):
        dest = self.root / 'package'
        dest.mkdir()
        (dest / 'keep.txt').write_bytes(b'keep')
        args = argparse.Namespace(renders=str(self.rd), dest=str(dest), title='fixture', statics=None)
        err = io.StringIO()
        with contextlib.redirect_stderr(err), patch.object(E, 'probe', side_effect=AssertionError('must refuse before copying')):
            self.assertEqual(E.cmd_package(args), 4)
        self.assertEqual(err.getvalue().strip(), f'package destination is not empty: {dest}')
        self.assertEqual({p.name: p.read_bytes() for p in dest.iterdir()}, {'keep.txt': b'keep'})


class Scratch29Tests(unittest.TestCase):
    def test_preflight_defaults_outside_factory_and_honors_override(self):
        roots = []
        class Browser:
            def __init__(self, root): roots.append(Path(root))
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def measure(self, spec): return None, None, {'fixture': True}
        with patch.object(R, 'ChromiumStates', Browser), patch.object(R, 'measurement_key', return_value='fixture'), patch.dict(os.environ):
            os.environ.pop('FACTORY_SCRATCH', None)
            self.assertEqual(R.preflight([{}])[0]['status'], 'PASS')
            # The system temp root can be redirected into an isolated factory
            # staging area; assert the default mechanism, not a host path layout.
            self.assertEqual(roots[0].parent, Path(tempfile.gettempdir()))
            self.assertFalse(roots[0].exists())
            with tempfile.TemporaryDirectory() as tmp:
                os.environ['FACTORY_SCRATCH'] = tmp
                R.preflight([{}])
                self.assertEqual(roots[-1].parent, Path(tmp))


class Dossier29Tests(unittest.TestCase):
    def test_new_hook_gets_next_free_unique_id(self):
        hooks, added, _ = merge_hooks([{'id': 'H001', 'text': 'first'}, {'id': 'H003', 'text': 'third'}], [{'text': 'new'}, {'text': 'another'}])
        self.assertEqual([h['id'] for h in added], ['H002', 'H004'])
        self.assertEqual(len({h['id'] for h in hooks}), len(hooks))

    def test_real_bank_import_preserves_ids_guards_indent_and_validates(self):
        from dossier import path as dossier_path
        dossier = dossier_path()
        if not dossier.is_file():
            dossier = ROOT / 'factory/review-evidence-2026-10-02/third-pass-dossier-snapshot-20261002.md'
        self.assertTrue(dossier.is_file(), str(dossier))
        with tempfile.TemporaryDirectory() as tmp:
            bank = Path(tmp) / 'presets'
            shutil.copytree(ROOT / 'factory/presets', bank)
            original = read_json(bank / 'guardrails.json')
            indent = json_indent(bank / 'hooks.json')
            before = {p.name: p.read_bytes() for p in bank.iterdir() if p.is_file()}
            import_dossier(dossier, bank)
            self.assertEqual(before, {p.name: p.read_bytes() for p in bank.iterdir() if p.is_file()})
            import_dossier(dossier, bank, write=True)
            hooks, guards = read_json(bank / 'hooks.json'), read_json(bank / 'guardrails.json')
            self.assertTrue(all(h.get('id') for h in hooks))
            self.assertEqual(len({h['id'] for h in hooks}), len(hooks))
            self.assertEqual(C.validate_concepts(load_presets(bank)), [])
            for key, values in original.items():
                if isinstance(values, list):
                    self.assertTrue(all(v in guards[key] for v in values), key)
            self.assertEqual(guards['forbidden_words'][:len(original['forbidden_words'])], original['forbidden_words'])
            self.assertEqual(json_indent(bank / 'hooks.json'), indent)
            self.assertNotIn(b'\r', (bank / 'hooks.json').read_bytes())
            saved = {p.name: p.read_bytes() for p in bank.iterdir() if p.is_file()}
            self.assertEqual(import_dossier(dossier, bank, write=True)['diff'], '')
            self.assertEqual(saved, {p.name: p.read_bytes() for p in bank.iterdir() if p.is_file()})
