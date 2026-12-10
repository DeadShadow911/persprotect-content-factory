"""Fix8 recovery uses the real CLI dispatcher; all images and failures are local."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from factory import factory as F
from factory.tests import test_brief51_fix5 as fixture
from core import read_json, write_json, load_registry
from lesson_models import digest
import jobs as J
import outputs as O
import static_edit as E
import static_edit_composite as C
import static_edit_pixels as P


class Fix8CLI(unittest.TestCase):
    for _name in ('setUp','approved','spec','planned','ocr','engine','changed',
                  'raw_pixels','record','ingest'):
        locals()[_name] = getattr(fixture.Route, _name)

    def cli(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = F.main([*map(str, args), '--out', str(self.out), '--state', str(self.state)])
        return code, stdout.getvalue(), stderr.getvalue()

    def plan(self):
        spec = self.root/'spec.json'
        write_json(spec, self.spec('replace-text', replacement={'HEADLINE': self.hooks[1]}))
        code, output, error = self.cli('edit', 'plan', '--from', self.parent['id'], '--file', spec)
        self.assertEqual(code, 0, error)
        batch = json.loads(output)
        return Path(batch['path']).parent, batch['items'][0]

    def composite(self, bdir):
        return self.cli('edit', 'composite', '--batch', bdir)

    def interrupted(self, bdir, point='jobs'):
        if point == 'jobs':
            real = J.save_jobs
            def crash(*args, **kwargs):
                real(*args, **kwargs)
                raise OSError('synthetic crash after save_jobs')
            target, name = J, 'save_jobs'
        else:
            real = C.write_json
            def crash(path, data):
                real(path, data)
                if path == bdir/C.TRANSACTION and data['status'] == 'prepared':
                    raise OSError('synthetic crash after local transaction')
            target, name = C, 'write_json'
        with patch.object(target, name, side_effect=crash):
            code, _, error = self.composite(bdir)
        self.assertNotEqual(code, 0)
        self.assertIn('synthetic crash', error)
        tx = read_json(bdir/C.TRANSACTION)
        self.assertEqual(tx['status'], 'prepared')
        if point == 'jobs':
            self.assertEqual(read_json(self.state/C.TRANSACTION)['status'], 'prepared')
            self.assertEqual(read_json(bdir/'jobs.json')['jobs']['0']['composite_sha256'], digest(tx['evidence']))
        return tx

    def snapshot(self):
        return {p: (p.read_bytes(), p.stat().st_mtime_ns)
                for root in (self.out, self.state) for p in root.rglob('*') if p.is_file()}

    def test_main_recovers_after_actual_save_jobs(self):
        bdir, item = self.plan(); self.record(bdir, item)
        self.interrupted(bdir)
        before = self.snapshot()
        for args in (('ingest', '--batch', bdir, '--no-download'),
                     ('verdict', '--batch', bdir, '--id', item['id'], '--v', 'approve')):
            self.assertNotEqual(self.cli(*args)[0], 0)
        self.assertEqual(before, self.snapshot())
        code, _, error = self.composite(bdir)
        self.assertEqual(code, 0, error)
        self.assertEqual(read_json(bdir/C.TRANSACTION)['status'], 'committed')
        self.assertEqual(read_json(self.state/C.TRANSACTION)['status'], 'committed')
        self.assertEqual(C.evidence(bdir, item, bdir/'img'/(item['id']+'.png'))['status'], 'PASS')

    def test_main_corrupt_raw_blocks_only_batch_and_releases_other_cli_work(self):
        bdir, item = self.plan(); self.record(bdir, item)
        self.interrupted(bdir)
        (bdir/'img'/(item['id']+'.raw.png')).write_bytes(b'broken PNG')
        self.assertNotEqual(self.composite(bdir)[0], 0)
        self.assertEqual(read_json(bdir/C.TRANSACTION)['status'], 'blocked')
        self.assertTrue(load_registry(self.state)['items'][item['id']]['blocked'])
        self.assertFalse((self.state/C.TRANSACTION).exists())
        other, child = self.plan(); self.record(other, child, ingest=False)
        self.assertEqual(self.cli('ingest', '--batch', other, '--no-download')[0], 0)
        self.assertEqual(self.composite(other)[0], 0)
        E.qa(other, self.state, self.engine(child))
        code, _, error = self.cli('edit', 'verdict', '--batch', other, '--v', 'approve',
                                 '--reviewer', 'max', '--evidence', 'Synthetic other batch approval')
        self.assertEqual(code, 0, error)
        self.assertTrue(O.ready(load_registry(self.state)['items'][child['id']], other)[0])

    def test_main_foreign_pointer_refuses_without_writes_then_both_recover(self):
        first, item = self.plan(); self.record(first, item)
        self.interrupted(first, 'local')
        second, other = self.plan(); self.record(second, other)
        self.interrupted(second)
        before = self.snapshot()
        code, _, error = self.composite(first)
        self.assertNotEqual(code, 0)
        self.assertEqual(before, self.snapshot())
        self.assertIn('сначала доведите вклейку пачки', error)
        self.assertIn(str(second), error)
        self.assertEqual(self.composite(second)[0], 0)
        self.assertEqual(self.composite(first)[0], 0)
        for bdir in (first, second):
            self.assertEqual(read_json(bdir/C.TRANSACTION)['status'], 'committed')

    def test_main_foreign_local_journal_never_blocks_foreign_registry_record(self):
        other, child = self.plan(); self.record(other, child)
        foreign = self.interrupted(other, 'local')
        bdir, item = self.plan(); self.record(bdir, item)
        self.interrupted(bdir)
        write_json(bdir/C.TRANSACTION, foreign)
        (bdir/'batch.json').write_text('{broken', encoding='utf-8')
        registry = (self.state/'registry.json').read_bytes()
        foreign_files = {p: p.read_bytes() for p in other.rglob('*') if p.is_file()}
        self.assertNotEqual(self.composite(bdir)[0], 0)
        self.assertEqual((self.state/'registry.json').read_bytes(), registry)
        blocked = read_json(bdir/C.TRANSACTION)
        self.assertEqual(blocked['status'], 'blocked')
        self.assertEqual(blocked['batch_dir'], str(bdir))
        self.assertNotIn('evidence', blocked)
        self.assertFalse((self.state/C.TRANSACTION).exists())
        self.assertEqual(foreign_files, {p: p.read_bytes() for p in other.rglob('*') if p.is_file()})

    def test_main_transaction_id_must_match_readable_plan(self):
        bdir, item = self.plan(); self.record(bdir, item)
        tx = self.interrupted(bdir)
        tx['evidence']['id'] = self.parent['id']
        write_json(bdir/C.TRANSACTION, tx)
        self.path.unlink()  # preflight fails, but batch.json is still readable
        parent = deepcopy(load_registry(self.state)['items'][self.parent['id']])
        self.assertNotEqual(self.composite(bdir)[0], 0)
        self.assertEqual(load_registry(self.state)['items'][self.parent['id']], parent)
        blocked = read_json(bdir/C.TRANSACTION)
        self.assertEqual(blocked['status'], 'blocked')
        self.assertNotIn('evidence', blocked)
        self.assertTrue(load_registry(self.state)['items'][item['id']]['blocked'])
        self.assertFalse((self.state/C.TRANSACTION).exists())

    def test_main_quarantine_requires_registry_batch_and_safe_path(self):
        for fault in ('batch_id', 'local_path'):
            with self.subTest(fault=fault):
                bdir, item = self.plan(); self.record(bdir, item)
                self.interrupted(bdir)
                registry = load_registry(self.state)
                rec = registry['items'][item['id']]
                rec[fault] = self.path.parent.parent.name if fault == 'batch_id' else str(self.path)
                write_json(self.state/'registry.json', registry)
                (bdir/'img'/(item['id']+'.raw.png')).unlink()
                before = (self.state/'registry.json').read_bytes()
                self.assertNotEqual(self.composite(bdir)[0], 0)
                self.assertEqual((self.state/'registry.json').read_bytes(), before)
                self.assertEqual(read_json(bdir/C.TRANSACTION)['status'], 'blocked')
                self.assertFalse((self.state/C.TRANSACTION).exists())

    def gallery(self, bdir):
        code, _, error = self.cli('gallery', '--batch', bdir)
        self.assertEqual(code, 0, error)
        return (bdir/'gallery.html').read_text(encoding='utf-8')

    def test_gallery_hides_contract_conflicts_for_raw_seam_and_approved(self):
        for stage in ('raw', 'seam', 'approved'):
            if stage == 'seam':
                bdir, item = self.planned(self.spec('wardrobe', outfit='navy_sweater',
                    delta=[[30,55,40,25]], protected={'face':[35,30,30,20]}))
                self.record(bdir, item, pixels=fixture.paint(P.read(self.path), [30,51,40,34]))
            else:
                bdir, item = self.plan(); self.record(bdir, item)
            if stage != 'raw':
                self.assertEqual(self.composite(bdir)[0], 0)
                E.qa(bdir, self.state, self.engine(item))
            if stage == 'approved':
                E.verdict(bdir, self.state, 'approve', 'max', 'Synthetic approval')
            original = load_registry(self.state)
            for fault in ('missing_contract', 'empty_contract', 'erased_markers'):
                with self.subTest(stage=stage, fault=fault):
                    registry = deepcopy(original); rec = registry['items'][item['id']]
                    if fault == 'empty_contract': rec['static_edit'] = {}
                    else: rec.pop('static_edit')
                    if fault == 'erased_markers':
                        rec['kind'] = 'image'; rec['effective_snapshot'].pop('static_edit')
                    write_json(self.state/'registry.json', registry)
                    page = self.gallery(bdir)
                    self.assertIn('human_review_contract', page)
                    self.assertNotIn('<img ', page)

    def test_gallery_hides_raw_and_failed_seam_without_contract_conflict(self):
        bdir, item = self.plan(); self.record(bdir, item)
        self.assertNotIn('<img ', self.gallery(bdir))
        bdir, item = self.planned(self.spec('wardrobe', outfit='navy_sweater',
            delta=[[30,55,40,25]], protected={'face':[35,30,30,20]}))
        self.record(bdir, item, pixels=fixture.paint(P.read(self.path), [30,51,40,34]))
        self.assertEqual(self.composite(bdir)[0], 0)
        E.qa(bdir, self.state, self.engine(item))
        self.assertEqual(read_json(bdir/'edit-composite.json')['seam']['status'], 'FAIL')
        page = self.gallery(bdir)
        self.assertIn('static_edit_qa', page)
        self.assertNotIn('<img ', page)

    def test_gallery_keeps_clean_pending_and_approved_edits_but_hides_stale_decision(self):
        bdir, item = self.plan(); self.record(bdir, item)
        self.assertEqual(self.composite(bdir)[0], 0)
        E.qa(bdir, self.state, self.engine(item))
        self.assertIn('<img ', self.gallery(bdir))
        E.verdict(bdir, self.state, 'approve', 'max', 'Synthetic approval')
        self.assertIn('<img ', self.gallery(bdir))
        registry = load_registry(self.state)
        registry['items'][item['id']]['edit_human']['file_sha256'] = 'stale'
        write_json(self.state/'registry.json', registry)
        self.assertNotIn('<img ', self.gallery(bdir))

    def test_gallery_keeps_ordinary_cp_without_edit_gate(self):
        with patch.object(E, 'gate', side_effect=AssertionError('CP must not enter edit gate')):
            self.assertIn('<img ', self.gallery(self.path.parent.parent))
