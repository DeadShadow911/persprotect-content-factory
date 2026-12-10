"""Failing-first regressions from BRIEF-38-fix2, using private real-data copies."""
from contextlib import redirect_stderr
from copy import deepcopy
import hashlib
import io
import json
import os
import shutil
import threading
import time
from unittest.mock import patch

from factory.tests.test_brief38 import Base, ROOT, F, S, O, read_json, write_json
from factory.tests import test_fix38 as previous
from verdict_tx import commit, recover


class Fix2(Base):
    ctx = previous.Findings.ctx
    sample = previous.Findings.sample
    pack = previous.Findings.pack

    def real(self, iid='AIF_049_v1_9x16'):
        # Frozen copies of real pre-wave-38 records (BRIEF-38-fix3 item 4): independent of the live
        # registry, so the tests still hold after a supported `bind-legacy` migration.
        fixture = ROOT/'tests/fixtures/legacy38'
        registry = read_json(fixture/'registry.json')
        rec = registry['items'][iid]
        self.assertNotIn('artifact_binding', rec)
        src = fixture/'out'/rec['batch_id']
        bdir = self.out/rec['batch_id']
        bdir.mkdir(parents=True)
        for name in ('batch.json', 'jobs.json', 'results.json'):
            shutil.copyfile(src/name, bdir/name)
        batch = read_json(bdir/'batch.json')
        records = {it['id']: deepcopy(registry['items'][it['id']]) for it in batch['items']}
        for record in records.values():
            path = bdir/record['local_path']
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src/record['local_path'], path)
        write_json(self.state/'registry.json', dict(registry, items=records))
        self.assertEqual(read_json(self.state/'registry.json')['items'][iid], rec)
        return bdir, batch, list(records)

    def test_r2_01_revoke_inside_prepare_never_sends(self):
        from executors import chatgpt_codex as exe
        import hf_cli as H
        ctx, bdir = self.pack()
        def prepare(*args):
            ctx.order['approvals']['pack'] = None
            S.save_order(self.orders, ctx.order)
            return dict(copies=[])
        with patch.object(exe, 'binary', return_value=ROOT/'tests/fake_higgsfield.py'), patch.object(exe, 'availability', return_value={'available': True}), patch.object(exe, 'prepare_item', side_effect=prepare), patch.object(exe, 'run_item', return_value=('submission_failed', {'error': 'fake'})) as send:
            with self.assertRaisesRegex(H.ArgError, 'consent'):
                exe.submit_batch(bdir, self.state, 8)
            send.assert_not_called()

    def test_r2_01_revoke_during_send_waits_and_stops_next_image(self):
        from executors import chatgpt_codex as exe
        import hf_cli as H
        ctx, bdir = self.pack()
        started, done = threading.Event(), threading.Event()
        result, failures = [], []
        args = F.build_parser().parse_args(['studio', 'review', '--v', 'reject', '--evidence', 'TEST revoke', '--order', ctx.order['id'], '--orders', str(self.orders), '--out', str(self.out), '--state', str(self.state)])
        def revoke():
            started.set()
            try:
                result.append(S.cmd_studio(args))
            except BaseException as exc:
                failures.append(exc)
            finally:
                done.set()
        worker = threading.Thread(target=revoke)
        def run(*args):
            worker.start()
            self.assertTrue(started.wait(2))
            self.assertFalse(done.wait(.3), 'revocation must wait while run_item holds the order lock')
            self.assertIsNotNone(S.load_order(self.orders, ctx.order['id'])['approvals']['pack'])
            return 'completed', {}
        stderr = io.StringIO()
        try:
            with redirect_stderr(stderr), patch.object(exe, 'binary', return_value=ROOT/'tests/fake_higgsfield.py'), patch.object(exe, 'availability', return_value={'available': True}), patch.object(exe, 'prepare_item', return_value=dict(copies=[])), patch.object(exe, 'run_item', side_effect=run) as send:
                with self.assertRaisesRegex(H.ArgError, 'consent'):
                    exe.submit_batch(bdir, self.state, 8)
                self.assertEqual(send.call_count, 1)
        finally:
            if worker.ident:
                worker.join(12)
        self.assertFalse(worker.is_alive())
        self.assertEqual(failures, [])
        self.assertEqual(result, [0])
        self.assertIn('идёт генерация картинки 1, согласие изменится после неё', stderr.getvalue())

    def test_r2_02_real_049_single_verdict_binds_legacy_atomically(self):
        bdir, batch, ids = self.real()
        iid = 'AIF_049_v1_9x16'
        sha = hashlib.sha256((bdir/'img'/f'{iid}.png').read_bytes()).hexdigest()
        commit(batch, bdir, self.state, [iid], 'approve', 'TEST', 'max')
        rec = read_json(self.state/'registry.json')['items'][iid]
        self.assertEqual(rec['artifact_binding']['origin'], 'legacy_at_verdict')
        self.assertEqual(rec['artifact_binding']['sha256'], sha)
        self.assertTrue(rec['artifact_binding']['at'])
        self.assertEqual(rec['verdict_file_sha256'], sha)
        self.assertEqual(O.bound_artifact(batch, bdir, rec, read_json(bdir/'jobs.json')['jobs'][str(rec['index'])], read_json(bdir/'results.json'))[1], sha)

    def test_r2_02_real_051_054_group_wal_contains_legacy_bindings(self):
        bdir, batch, ids = self.real('AIF_051_v1_1x1')
        self.assertEqual(ids, [f'AIF_{i:03}_v1_1x1' for i in range(51, 55)])
        before = (self.state/'registry.json').read_bytes()
        def crash():
            raise RuntimeError('TEST crash after WAL')
        with self.assertRaisesRegex(RuntimeError, 'TEST crash'):
            commit(batch, bdir, self.state, ids, 'approve', 'TEST', 'max', checkpoint=crash)
        self.assertEqual((self.state/'registry.json').read_bytes(), before)
        tx = read_json(self.state/'verdict-transaction.json')
        for iid in ids:
            self.assertEqual(tx['records'][iid]['artifact_binding']['origin'], 'legacy_at_verdict')
        recover(self.state, bdir)
        for rec in read_json(self.state/'registry.json')['items'].values():
            self.assertEqual(rec['artifact_binding']['sha256'], rec['verdict_file_sha256'])
            self.assertEqual(rec['verdict'], 'approve')

    def test_r2_02_bind_legacy_dry_report_and_idempotent_migration(self):
        bdir, batch, ids = self.real('AIF_051_v1_1x1')
        before = (self.state/'registry.json').read_bytes()
        code, out, err = self.cli('bind-legacy', '--batch', str(bdir), '--dry')
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertEqual(report['bound'], 4)
        self.assertTrue(report['dry'])
        self.assertEqual((self.state/'registry.json').read_bytes(), before)
        self.assertFalse((self.state/'verdict-transaction.json').exists())
        code, out, err = self.cli('bind-legacy', '--batch', str(bdir))
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)['bound'], 4)
        reg = read_json(self.state/'registry.json')
        for iid in ids:
            self.assertEqual(reg['items'][iid]['artifact_binding']['origin'], 'legacy_bind')
            self.assertIsNone(reg['items'][iid]['verdict'])
        stable = (self.state/'registry.json').read_bytes()
        self.assertEqual(self.cli('bind-legacy', '--batch', str(bdir))[0], 0)
        self.assertEqual((self.state/'registry.json').read_bytes(), stable)

    def test_r2_03_real_record_failed_with_existing_png_negative_verdicts(self):
        # Snapshot has 65 completed and zero failed records. Reproduce review's
        # failed copy by changing ONLY the status in all three evidence sources.
        bdir, batch, ids = self.real()
        iid = 'AIF_049_v1_9x16'
        registry = read_json(self.state/'registry.json')
        jobs, rows = read_json(bdir/'jobs.json'), read_json(bdir/'results.json')
        registry['items'][iid]['status'] = 'failed'
        index = registry['items'][iid]['index']
        jobs['jobs'][str(index)]['status'] = 'failed'
        next(row for row in rows if row['index'] == index)['status'] = 'failed'
        write_json(self.state/'registry.json', registry)
        write_json(bdir/'jobs.json', jobs)
        write_json(bdir/'results.json', rows)
        before = (self.state/'registry.json').read_bytes()
        with self.assertRaises(ValueError):
            commit(batch, bdir, self.state, [iid], 'approve', 'TEST', 'max')
        self.assertEqual((self.state/'registry.json').read_bytes(), before)
        self.assertFalse((self.state/'verdict-transaction.json').exists())
        for v in ('reject', 'rework'):
            commit(batch, bdir, self.state, [iid], v, 'TEST', 'max')
            rec = read_json(self.state/'registry.json')['items'][iid]
            self.assertEqual(rec['verdict'], v)
            self.assertEqual(rec['verdict_file_sha256'], hashlib.sha256((bdir/rec['local_path']).read_bytes()).hexdigest())

    def test_r2_04_legacy_transition_documented(self):
        for path in ('docs/qa.md', 'HERMES.md'):
            text = (ROOT/path).read_text(encoding='utf-8')
            self.assertIn('bind-legacy', text)
            self.assertIn('legacy_at_verdict', text)

    def test_r2_01_studio_timeout_preserves_consent_and_cleans_waiter(self):
        from core import state_lock
        from studio_lock import order_update_lock
        ctx, _ = self.pack()
        directory = self.orders/ctx.order['id']
        before = (directory/'order.json').read_bytes()
        with state_lock(directory):
            write_json(directory/'.generation.json', dict(image=7))
            with redirect_stderr(io.StringIO()) as stderr:
                with self.assertRaisesRegex(TimeoutError, 'согласие не изменено'):
                    with order_update_lock(directory, timeout_s=.05):
                        self.fail('must not acquire another order lock')
                self.assertIn('картинки 7', stderr.getvalue())
        self.assertEqual((directory/'order.json').read_bytes(), before)
        self.assertEqual(list(directory.glob('.studio-wait-*.json')), [])

    def test_r2_01_removed_waiter_is_safe_during_lock_handoff(self):
        import studio_lock as locks
        directory = self.orders/'handoff'
        write_json(directory/'.studio-wait-test.json', dict(until=time.time()+10))
        # A command may remove its waiter between glob/exists and open.
        with patch.object(locks, 'read_json', side_effect=FileNotFoundError):
            self.assertFalse(locks._waiting(directory))

    def test_r2_02_legacy_group_rejects_neighbor_without_any_transaction(self):
        bdir, batch, ids = self.real('AIF_051_v1_1x1')
        reg = read_json(self.state/'registry.json')
        reg['items'][ids[-1]]['local_path'] = reg['items'][ids[0]]['local_path']
        write_json(self.state/'registry.json', reg)
        before = (self.state/'registry.json').read_bytes()
        with self.assertRaisesRegex(ValueError, 'artifact'):
            commit(batch, bdir, self.state, ids, 'approve', 'TEST', 'max')
        self.assertEqual((self.state/'registry.json').read_bytes(), before)
        self.assertFalse((self.state/'verdict-transaction.json').exists())
        self.assertFalse((bdir/'verdicts.json').exists())

    def test_r2_02_legacy_rejects_reused_file_and_corrupt_png(self):
        bdir, batch, ids = self.real('AIF_051_v1_1x1')
        reg = read_json(self.state/'registry.json')
        first, second = (bdir/reg['items'][iid]['local_path'] for iid in ids[:2])
        original = first.read_bytes()
        first.unlink()
        os.link(second, first)
        before = (self.state/'registry.json').read_bytes()
        with self.assertRaisesRegex(ValueError, 'reused'):
            commit(batch, bdir, self.state, [ids[0]], 'reject', 'TEST', 'max')
        self.assertEqual((self.state/'registry.json').read_bytes(), before)
        first.unlink()
        first.write_bytes(original[:100])
        with self.assertRaisesRegex(ValueError, 'PNG'):
            commit(batch, bdir, self.state, [ids[0]], 'reject', 'TEST', 'max')
        self.assertEqual((self.state/'registry.json').read_bytes(), before)

    def test_r2_02_cli_single_and_group_use_legacy_transaction(self):
        bdir, batch, ids = self.real('AIF_051_v1_1x1')
        with patch.object(O, '_regenerate'):
            code, _, err = self.cli('verdict', '--batch', str(bdir), '--id', ids[0], '--v', 'reject')
            self.assertEqual(code, 0, err)
            code, _, err = self.cli('verdict', '--batch', str(bdir), '--ids', ','.join(ids[1:]), '--v', 'rework')
            self.assertEqual(code, 0, err)
        for iid in ids:
            rec = read_json(self.state/'registry.json')['items'][iid]
            self.assertEqual(rec['artifact_binding']['origin'], 'legacy_at_verdict')
            self.assertEqual(rec['artifact_binding']['sha256'], rec['verdict_file_sha256'])

    def test_r2_02_migration_reports_bad_job_and_does_not_touch_it(self):
        bdir, batch, ids = self.real('AIF_051_v1_1x1')
        reg = read_json(self.state/'registry.json')
        reg['items'][ids[-1]]['job_id'] = 'stale'
        bad = deepcopy(reg['items'][ids[-1]])
        write_json(self.state/'registry.json', reg)
        code, out, _ = self.cli('bind-legacy', '--batch', str(bdir))
        report = json.loads(out)
        self.assertEqual(code, 4)
        self.assertEqual((report['bound'], report['refused']), (3, 1))
        self.assertEqual(report['items'][-1]['status'], 'refused')
        self.assertEqual(read_json(self.state/'registry.json')['items'][ids[-1]], bad)

    def test_r2_02_dry_migration_never_recovers_pending_wal(self):
        bdir, batch, ids = self.real()
        def crash():
            raise RuntimeError('TEST pending WAL')
        with self.assertRaisesRegex(RuntimeError, 'TEST pending WAL'):
            commit(batch, bdir, self.state, ids, 'reject', 'TEST', 'max', checkpoint=crash)
        paths = [self.state/'registry.json', self.state/'verdict-transaction.json', bdir/'verdicts.json']
        before = [path.read_bytes() for path in paths]
        code, _, _ = self.cli('bind-legacy', '--batch', str(bdir), '--dry')
        self.assertEqual([path.read_bytes() for path in paths], before, '--dry must not recover/write a pending transaction')
        self.assertEqual(code, 4)
