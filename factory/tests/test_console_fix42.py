"""REVIEW-42-r1 regressions: stale consent, render lifetime, media roots, busy port."""
import contextlib
import errno
import io
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from factory.tests import test_console as C
from console.backend import Backend, Refused, Result
from console import server as HTTP
import studio as S


class ConsentTests(unittest.TestCase):
    # Reuse the real CLI + private fixtures, without running inherited tests twice.
    for _name in ('setUp', 'close', 'runner', 'request', 'api', 'ready', 'prepared', 'wait_task'):
        locals()[_name] = getattr(C.ConsoleTests, _name)

    def generated(self):
        oid = self.prepared()
        offer = self.api('offer', order=oid, stage='sample')
        self.wait_task(self.api('generate', order=oid, stage='sample', offer_id=offer['offer_id']))
        return oid

    def test_card_change_between_backend_check_and_cli_approval(self):
        oid = self.ready()
        shown = self.api('card', order=oid)
        def race(script, argv):
            if argv[:2] == ['studio', 'approve']:
                self.backend.studio('set', '--order', oid, '--set', 'brand=off')
                self.backend.studio('set', '--order', oid, '--set', 'pack_axis=emotion', '--set', 'pack_size=4')
            return self.runner(script, argv)
        self.backend.runner = race
        result = self.api('approve_card', order=oid, version=shown['version'],
                          card_sha256=shown['card_sha256'], expected=422)
        self.assertIn('Карточка изменилась', result['error'])
        self.assertFalse(self.backend.order(oid)['approvals'].get('card'))

    def test_pack_hash_change_at_same_version_before_cli_approval(self):
        oid = self.generated()
        self.backend.studio('review', '--order', oid, '--v', 'approve', '--evidence', 'Max: образец ок')
        shown = self.api('card', order=oid)
        original = S.build_card
        def changed(ctx):
            card = original(ctx)
            card['card_sha256'] = 'f' * 64  # another current plan, same version/price
            return card
        def race(script, argv):
            if argv[:2] == ['studio', 'approve']:
                with patch.object(S, 'build_card', changed):
                    return self.runner(script, argv)
            return self.runner(script, argv)
        self.backend.runner = race
        result = self.api('approve_pack', order=oid, version=shown['version'],
                          card_sha256=shown['card_sha256'], expected=422)
        self.assertIn('Карточка изменилась', result['error'])
        self.assertFalse(self.backend.order(oid)['approvals'].get('pack'))

    def test_stale_sample_sha_is_refused_by_real_cli(self):
        oid = self.generated()
        ctx = S.Ctx(self.backend.order(oid), self.root / 'out', self.root / 'state', self.root / 'out-studio')
        path, sha = S.sample_artifact(ctx)
        C.png(path, 64, 64, shade=80)
        result = self.backend.studio('review', '--order', oid, '--v', 'approve', '--evidence', 'Max: X',
                                     '--expect-version', str(ctx.order['version']), '--expect-file', str(path),
                                     '--expect-sha', sha, raw=True)
        self.assertNotEqual(result.code, 0)
        self.assertIn('образец изменился, обновите', result.stderr)
        self.assertFalse(self.backend.order(oid)['approvals'].get('sample_review'))

    def test_console_review_requires_viewed_identity(self):
        oid = self.generated()
        self.api('review', order=oid, verdict='approve', reason='Max: вижу X', expected=400)
        self.assertFalse(self.backend.order(oid)['approvals'].get('sample_review'))

    def test_preview_media_and_verdict_share_identity_even_if_file_changes(self):
        oid = self.generated()
        shown = self.api('preview', order=oid)
        file = shown['files'][0]
        from urllib.parse import urlencode
        url = '/media?' + urlencode({'path': file['media_path'], 'sha256': file['sha256']})
        self.assertEqual(self.request('GET', url)[0], 200)
        self.assertEqual(self.request('GET', url, headers={'Range': 'bytes=0-7'})[2], b'\x89PNG\r\n\x1a\n')
        C.png(Path(file['file']), 64, 64, shade=80)
        self.assertEqual(self.request('GET', url)[0], 409)
        for verdict in ('approve', 'rework', 'reject'):
            result = self.api('review', order=oid, version=shown['version'], file=file['media_path'],
                              sha256=shown['sha256'], verdict=verdict, reason='Max: X', expected=422)
            self.assertIn('образец изменился, обновите', result['error'])
        fresh = self.api('preview', order=oid)
        accepted = self.api('review', order=oid, version=fresh['version'], file=fresh['files'][0]['media_path'],
                            sha256=fresh['sha256'], verdict='approve', reason='Max: Y')
        self.assertEqual(accepted['file_sha256'], fresh['sha256'])

    def test_approval_checks_and_save_run_under_one_order_lock(self):
        oid = self.ready()
        shown = self.api('card_text', order=oid)
        self.assertIn('text', shown)
        self.assertEqual(shown['card_sha256'], self.api('card', order=oid)['card_sha256'])
        import studio_lock
        held = []
        original_lock, original_check, original_save = studio_lock.order_update_lock, S.check_card_expectations, S.save_order
        @contextlib.contextmanager
        def locked(*args, **kwargs):
            with original_lock(*args, **kwargs):
                held.append(True)
                try:
                    yield
                finally:
                    held.pop()
        def check(*args, **kwargs):
            self.assertTrue(held)
            return original_check(*args, **kwargs)
        def save(*args, **kwargs):
            self.assertTrue(held)
            return original_save(*args, **kwargs)
        with patch.object(studio_lock, 'order_update_lock', locked), patch.object(S, 'check_card_expectations', check), \
             patch.object(S, 'save_order', save):
            self.api('approve_card', order=oid, version=shown['version'], card_sha256=shown['card_sha256'])
        self.assertFalse(held)


class StudioIdentityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=C.HERE / 'tests')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.path = self.root / 'X.png'
        C.png(self.path, 32, 32)
        self.sha = S.file_sha(self.path)
        self.ctx = SimpleNamespace(order=dict(id='STU-20261008-001', media='animated', version=1, history=[], approvals={},
                                            runs={'images': {'base': dict(path=str(self.path), sha256=self.sha)}}))

    def test_image_replacement_path_sha_and_version_are_independently_checked(self):
        shown = S.preview(self.ctx, 'image')
        expected = dict(expect_version=shown['version'], expect_file=[shown['files'][0]['file']], expect_sha=shown['sha256'])
        other = self.root / 'Y.png'
        other.write_bytes(self.path.read_bytes())
        # Same bytes in a different attached file still require a fresh review.
        image = self.ctx.order['runs']['images']['base']
        image['path'] = str(other)
        for verdict in ('approve', 'rework', 'reject'):
            with self.assertRaisesRegex(S.Refusal, 'образец изменился, обновите'):
                S.review(self.ctx, verdict, 'Max: X', 'image', **expected)
        image['path'] = str(self.path)
        C.png(self.path, 32, 32, shade=40)
        image['sha256'] = S.file_sha(self.path)
        with self.assertRaisesRegex(S.Refusal, 'образец изменился, обновите'):
            S.review(self.ctx, 'approve', 'Max: X', 'image', **expected)
        expected['expect_sha'] = image['sha256']
        self.ctx.order['version'] = 2
        with self.assertRaisesRegex(S.Refusal, 'образец изменился, обновите'):
            S.review(self.ctx, 'approve', 'Max: X', 'image', **expected)
        self.assertEqual(self.ctx.order['approvals'], {})
        expected['expect_version'] = 2
        result = S.review(self.ctx, 'approve', 'Max: новая картинка', 'image', **expected)
        self.assertEqual(result['file'], str(self.path))
        self.assertEqual(result['sha256'], image['sha256'])
        # Optional flags preserve the previous CLI/function contract.
        self.assertEqual(S.review(self.ctx, 'approve', 'Max: legacy', 'image')['version'], 2)

    def test_explore_card_pack_and_all_sample_files_check_expectations(self):
        import studio_explore as E
        self.ctx.order.update(mode='explore', media='static')
        card = dict(version=1, card_sha256='a'*64, plan_sha256='p', pack={'plan_sha256': 'pack'})
        files = [dict(id='S'+str(i), path=str(self.root / f'{i}.png'), sha256=str(i)*64) for i in range(4)]
        with patch.object(E, 'card', return_value=card), patch.object(S, 'require_card'), \
             patch.object(S, 'check_review', return_value={'file_sha256': 'b'*64}), \
             patch.object(E, 'remaining', return_value=[{}]*4), patch.object(E, 'artifact', return_value=(files, 'b'*64)):
            for what in ('card', 'pack'):
                for expected in (dict(expect_version=2), dict(expect_card_sha256='c'*64)):
                    with self.assertRaisesRegex(S.Refusal, 'Карточка изменилась'):
                        S.approve(self.ctx, what, 'Max: старый снимок', 0, 4, **expected)
                result = S.approve(self.ctx, what, 'Max: новый снимок', 0, 4,
                                   expect_version=1, expect_card_sha256='a'*64)
                self.assertEqual(result['card_sha256'], 'a'*64)
            self.assertEqual(S.preview(self.ctx)['files'][0]['file'], files[0]['path'])
            paths = [f['path'] for f in files]
            for expected in (dict(expect_file=paths[:-1]), dict(expect_file=list(reversed(paths))),
                             dict(expect_sha='c'*64), dict(expect_version=2)):
                with self.assertRaisesRegex(S.Refusal, 'образец изменился, обновите'):
                    S.review(self.ctx, 'approve', 'Max: старые PNG', **expected)
            accepted = S.review(self.ctx, 'approve', 'Max: четыре PNG', expect_file=paths,
                                expect_sha='b'*64, expect_version=1)
            self.assertEqual(accepted['files'], files)

    def test_cli_review_reads_checks_and_saves_under_same_lock(self):
        import studio_lock
        held, phases = [], []
        ctx = self.ctx
        ctx.check_pin = lambda: None
        ctx.order['media'] = 'static'
        S.save_order(self.root, ctx.order)
        original_lock = studio_lock.order_update_lock
        @contextlib.contextmanager
        def locked(*args, **kwargs):
            with original_lock(*args, **kwargs):
                held.append(True)
                try:
                    yield
                finally:
                    held.pop()
        def phase(name, result=None):
            def run(*args, **kwargs):
                self.assertTrue(held)
                phases.append(name)
                return result
            return run
        check = S.check_review_expectations
        def checked(*args, **kwargs):
            phase('check')()
            return check(*args, **kwargs)
        out, err = io.StringIO(), io.StringIO()
        with patch.object(studio_lock, 'order_update_lock', locked), patch.object(S, 'Ctx', return_value=ctx), \
             patch.object(S, 'load_order', side_effect=phase('load', ctx.order)), \
             patch.object(S, 'sample_artifact', side_effect=phase('artifact', (self.path, self.sha))), \
             patch.object(S, 'check_review_expectations', checked), patch.object(S, 'save_order', side_effect=phase('save')), \
             contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = C.F.main(['studio', 'review', '--orders', str(self.root), '--order', ctx.order['id'], '--v', 'approve',
                             '--evidence', 'Max: X', '--expect-file', str(self.path), '--expect-sha', self.sha,
                             '--expect-version', '1', '--json'])
        self.assertEqual(code, 0, out.getvalue() + err.getvalue())
        self.assertEqual(phases, ['load', 'artifact', 'check', 'save'])
        self.assertFalse(held)


class TransportTests(unittest.TestCase):
    def test_render_retries_after_success_or_failure_and_deduplicates_running(self):
        backend = Backend(C.HERE, lambda *_: Result(0, {}))
        release, entered = threading.Event(), threading.Event()
        calls = []
        def render(*args, **kwargs):
            calls.append(args)
            entered.set()
            if not release.wait(5):
                raise AssertionError('render was not released')
            if len(calls) == 1:
                raise Refused('attach missing')
            return {'targets': len(calls)}
        with patch.object(backend, 'order', return_value={}), patch.object(backend, 'studio', render):
            first = backend.dispatch({'op': 'render', 'order': 'STU-20261008-001'})
            self.assertTrue(entered.wait(5))
            second = backend.dispatch({'op': 'render', 'order': 'STU-20261008-001'})
            self.assertEqual(first['id'], second['id'])
            release.set()
            for _ in range(100):
                if backend.task(first['id'])['state'] != 'running':
                    break
                threading.Event().wait(.01)
            second = backend.dispatch({'op': 'render', 'order': 'STU-20261008-001'})
            self.assertNotEqual(first['id'], second['id'])
            for _ in range(100):
                if backend.task(second['id'])['state'] != 'running':
                    break
                threading.Event().wait(.01)
            third = backend.dispatch({'op': 'render', 'order': 'STU-20261008-001'})
            self.assertNotEqual(second['id'], third['id'])
            for _ in range(100):
                if backend.task(third['id'])['state'] != 'running':
                    break
                threading.Event().wait(.01)
        self.assertEqual(len(calls), 3)

    def test_top_level_out_alias_cannot_authorize_assets_presets_or_root(self):
        backend = Backend(C.HERE)
        root = backend.root
        original = Path.resolve
        for target in (root / 'assets', root / 'presets', root):
            with self.subTest(target=target):
                def redirected(path, *args, **kwargs):
                    if path == root / 'out-media':
                        return target
                    if path == root / 'out-media/x.png':
                        return target / 'x.png'
                    return original(path, *args, **kwargs)
                with patch.object(Path, 'resolve', redirected), patch.object(Path, 'is_file', return_value=True):
                    with self.assertRaises(Refused):
                        backend.media_path('out-media/x.png')

    def test_occupied_port_falls_back_to_real_loopback_port(self):
        with C.local_port(0):
            occupied = HTTP.Server(0)
        self.addCleanup(occupied.server_close)
        servers = []
        original = HTTP.Server
        def make(port):
            result = original(port)
            servers.append(result)
            return result
        output = io.StringIO()
        with C.local_port(occupied.server_port), C.local_port(0), patch.object(HTTP, 'Server', make), \
             patch.object(original, 'serve_forever', side_effect=KeyboardInterrupt), \
             patch.object(HTTP.webbrowser, 'open') as browser, contextlib.redirect_stdout(output):
            self.assertEqual(HTTP.serve(occupied.server_port, no_browser=True), 0)
        self.assertEqual(len(servers), 1)
        self.assertNotEqual(servers[0].server_port, occupied.server_port)
        self.assertEqual(servers[0].server_address[0], '127.0.0.1')
        self.assertIn('занят', output.getvalue())
        self.assertIn(servers[0].origin, output.getvalue())
        browser.assert_not_called()

    def test_other_bind_error_is_not_hidden_by_fallback(self):
        with patch.object(HTTP, 'Server', side_effect=OSError(errno.EACCES, 'denied')) as constructor:
            with self.assertRaises(OSError):
                HTTP.serve(8765, no_browser=True)
        constructor.assert_called_once_with(8765)
