"""REVIEW-42-r2: pack consent binds the reviewed files, not just review status."""
import contextlib
from unittest.mock import patch

from factory.tests import test_studio as T
from factory.tests import test_brief38 as B
import studio as S
import studio_explore as X
import studio_lock
from core import read_json, write_json


class PackIdentityTests(T.StudioBase):
    def assert_stale_pack_refused(self, oid, shown):
        fresh = self.js('card', '--order', oid)
        self.assertEqual(fresh['version'], shown['version'])
        self.assertEqual(fresh['plan_sha256'], shown['plan_sha256'])
        self.assertEqual(fresh['pack'], shown['pack'])
        before = (self.orders / oid / 'order.json').read_bytes()
        held, phases = [], []
        original_lock = studio_lock.order_update_lock
        original_card, original_check, original_save = S.build_card, S.check_card_expectations, S.save_order
        original_explore_card = X.card

        @contextlib.contextmanager
        def locked(*args, **kwargs):
            with original_lock(*args, **kwargs):
                held.append(True)
                try:
                    yield
                finally:
                    held.pop()

        def observe(name, fn):
            def run(*args, **kwargs):
                self.assertTrue(held, name + ' outside order lock')
                phases.append(name)
                return fn(*args, **kwargs)
            return run

        args = ('approve', '--order', oid, '--pack', '--credits', str(fresh['pack']['credits']),
                '--images', str(fresh['pack']['images']), '--evidence', 'Max: пак для X')
        with patch.object(studio_lock, 'order_update_lock', locked), \
             patch.object(S, 'build_card', observe('card', original_card)), \
             patch.object(X, 'card', observe('card', original_explore_card)), \
             patch.object(S, 'check_card_expectations', observe('check', original_check)), \
             patch.object(S, 'save_order', observe('save', original_save)):
            code, out, err = self.cli(*args, '--expect-version', str(shown['version']),
                                      '--expect-card-sha256', shown['card_sha256'], ok=None)
        self.assertNotEqual(code, 0, 'stale tab approved a different reviewed sample: ' + out)
        self.assertIn('Карточка изменилась; обновите', err)
        self.assertIn('card', phases)
        self.assertIn('check', phases)
        self.assertNotIn('save', phases)
        self.assertFalse(held)
        self.assertEqual((self.orders / oid / 'order.json').read_bytes(), before)
        self.assertNotEqual(shown['card_sha256'], fresh['card_sha256'])
        accepted = self.js(*args, '--expect-version', str(fresh['version']),
                           '--expect-card-sha256', fresh['card_sha256'])
        self.assertEqual(accepted['card_sha256'], fresh['card_sha256'])
        # Hermes callers without expectation flags retain their old behavior.
        legacy = self.js(*args)
        self.assertEqual(legacy['sample_sha256'], self.order(oid)['approvals']['sample_review']['file_sha256'])

    def ordinary(self, change_path):
        oid = self.static_order()
        self.js('approve', '--order', oid, '--card', '--evidence', 'Max: карточка')
        self.js('go', '--order', oid, '--sample')
        path = self.generate_sample(oid)
        self.js('review', '--order', oid, '--v', 'approve', '--evidence', 'Max: X')
        shown = self.js('card', '--order', oid)
        if change_path:
            other = path.with_name('Y.PNG')
            other.write_bytes(path.read_bytes())
            reg = read_json(self.state / 'registry.json')
            item = self.order(oid)['runs']['sample']['item']
            reg['items'][item]['local_path'] = 'img/Y.PNG'
            write_json(self.state / 'registry.json', reg)
        else:
            T.png(path, 64, 64, shade=80)
        self.js('review', '--order', oid, '--v', 'approve', '--evidence', 'Max: Y')
        self.assert_stale_pack_refused(oid, shown)

    def test_ordinary_reapproved_bytes_at_same_path(self):
        self.ordinary(False)

    def test_ordinary_reapproved_path_with_same_bytes(self):
        self.ordinary(True)

    def explore(self, change_path):
        ctx = B.Studio.ctx(self, 8)
        # Existing fake delivery creates four real PNGs plus their job bindings.
        self.delivered = lambda *args: B.Base.delivered(self, *args)
        run, batch = B.Studio.sample(self, ctx)
        S.save_order(self.orders, ctx.order)
        oid = ctx.order['id']
        for slot, item in enumerate(batch['items']):
            with self.subTest(slot=slot, change_path=change_path):
                self.js('review', '--order', oid, '--v', 'approve', '--evidence', 'Max: X')
                shown = self.js('card', '--order', oid)
                bdir = self.out / run['batch']
                reg = read_json(self.state / 'registry.json')
                journal = read_json(bdir / 'jobs.json')
                rows = read_json(bdir / 'results.json')
                rec = reg['items'][item['id']]
                path = bdir / rec['local_path']
                old_sha = S.file_sha(path)
                if change_path:
                    other = path.parent / f'Y-{slot}' / path.name
                    other.parent.mkdir()
                    other.write_bytes(path.read_bytes())
                    path = other
                else:
                    T.png(path, 32, 32, shade=80 + slot)
                sha, rel = S.file_sha(path), path.relative_to(bdir).as_posix()
                self.assertEqual(sha == old_sha, change_path)
                # Fixture replacement models a separately delivered and reviewed Y.
                rec.update(local_path=rel, artifact_binding=dict(job=rec['job_id'], path=rel, sha256=sha))
                journal['jobs'][str(item['index'])].update(native_path=rel, native_sha256=sha)
                next(r for r in rows if r['index'] == item['index']).update(native_path=rel, native_sha256=sha)
                write_json(self.state / 'registry.json', reg)
                write_json(bdir / 'jobs.json', journal)
                write_json(bdir / 'results.json', rows)
                self.js('review', '--order', oid, '--v', 'approve', '--evidence', 'Max: Y')
                self.assert_stale_pack_refused(oid, shown)

    def test_explore_reapproved_bytes_in_each_sample_slot(self):
        self.explore(False)

    def test_explore_reapproved_path_in_each_sample_slot(self):
        self.explore(True)
