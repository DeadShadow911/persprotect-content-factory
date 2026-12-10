"""BRIEF-42: real random-port HTTP and real factory commands; only the generator is fake."""
import contextlib
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from factory import factory as F
from console.backend import Backend, Result, Runner
from console.server import Server
from core import read_json, write_json
import cp_commands
import learn
import prompt_builder
import studio
from factory.tests.test_studio import fake_snapshot, png


def local_port(port):
    guard = sys.modules.get('offline38')
    return guard.allow_loopback(port) if guard else contextlib.nullcontext()


class ConsoleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        shutil.copytree(HERE / 'presets', self.root / 'presets')
        self.addCleanup(patch.stopall)
        patch.dict(os.environ, FACTORY_NOW='2026-10-05T12:00:00+03:00', VIF_HF_CLI='__disabled__',
                   FACTORY_CODEX_BIN='__disabled__', FACTORY_UNATTENDED='0').start()
        original = prompt_builder.load_presets
        loader = lambda *args: original(self.root / 'presets')
        for module in (F, studio, cp_commands):
            patch.object(module, 'load_presets', loader).start()
        original_draft, original_approve = cp_commands.draft_hook, cp_commands.approve_hook
        patch.object(cp_commands, 'draft_hook', lambda t, a, s=None: original_draft(t, a, s, root=self.root)).start()
        patch.object(cp_commands, 'approve_hook', lambda h, b, evidence=None, expected_text=None:
                     original_approve(h, b, root=self.root, evidence=evidence, expected_text=expected_text)).start()
        learn.save_snapshot(self.root / 'state', fake_snapshot())
        self.calls, self.sends = [], 0
        self.unknown = False
        self.runner_lock = threading.Lock()
        self.backend = Backend(self.root, self.runner)
        with local_port(0):
            self.server = Server(0, self.backend)
        self.port_context = local_port(self.server.server_port)
        self.port_context.__enter__()
        self.addCleanup(self.port_context.__exit__, None, None, None)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.close)
        status, headers, body = self.request('GET', '/?token=' + self.server.launch_token, auth=False)
        self.assertEqual(status, 303)
        self.cookie = headers['Set-Cookie'].split(';')[0]

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)

    def runner(self, script, argv):
        self.calls.append((script, list(argv)))
        if argv[0] == 'gen':
            self.sends += 1
            # Same fake artifact approach as test_studio; these writes are test fixtures only.
            folder = Path(argv[argv.index('--batch') + 1])
            batch = read_json(folder / 'batch.json')
            if self.unknown:
                journal = {'schema': 1, 'batch_id': batch['batch_id'], 'jobs': {}}
                for it in batch['items']:
                    journal['jobs'][str(it['index'])] = dict(status='unknown', job_id=None, url=None, attempts=[])
                write_json(folder / 'jobs.json', journal)
                raise TimeoutError('fake: unknown outcome')
            registry = read_json(self.root / 'state/registry.json', {'items': {}, 'next_concept': 99})
            for item in batch['items']:
                path = f"img/{item['id']}.png"
                png(folder / path, 64, 64)
                registry['items'][item['id']] = dict(item, status='completed', batch_id=batch['batch_id'], local_path=path)
            write_json(self.root / 'state/registry.json', registry)
            return Result(0, {'fake': True})
        with self.runner_lock:
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                try:
                    if script == 'vif.py':
                        import vif
                        code = vif.main(argv)
                    else:
                        code = F.main(argv)
                except SystemExit as exc:
                    code = exc.code or 0
            try:
                data = json.loads(out.getvalue())
            except ValueError:
                data = None
            return Result(code, data, out.getvalue(), err.getvalue())

    def request(self, method, path='/api/command', data=None, auth=True, headers=None):
        h = {'Content-Type': 'application/json'}
        if auth:
            h.update(Cookie=self.cookie, **{'X-Console-Token': self.server.csrf, 'Origin': self.server.origin})
        h.update(headers or {})
        conn = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=30)
        try:
            conn.request(method, path, None if data is None else json.dumps(data).encode(), h)
            r = conn.getresponse()
            body = r.read()
            return r.status, dict(r.getheaders()), body
        finally:
            conn.close()

    def api(self, op, expected=200, **args):
        status, _, body = self.request('POST', data=dict(op=op, **args))
        self.assertEqual(status, expected, body.decode())
        return json.loads(body)

    def ready(self, source='higgsfield'):
        r = self.api('new', media='static')
        oid = r['order']
        for answers in [dict(basis='own:PP_036'), dict(image_source=source), dict(format='character_text', ratio='1:1'),
                        dict(hook='H002', persona='woman_55', scene='S11', emotion='tired_knowing', brand='on'),
                        dict(pack_axis='emotion', pack_size='4')]:
            r = self.api('set', order=oid, answers=answers)
        self.assertTrue(r['done'])
        return oid

    def prepared(self, source='higgsfield'):
        oid = self.ready(source)
        card = self.api('card', order=oid)
        self.api('approve_card', order=oid, version=card['version'], card_sha256=card['card_sha256'])
        self.api('plan', order=oid, stage='sample')
        return oid

    def wait_task(self, task):
        for _ in range(150):
            status, _, data = self.request('GET', '/api/tasks/' + task['id'])
            self.assertEqual(status, 200)
            data = json.loads(data)
            if data['state'] != 'running':
                return data
            time.sleep(.02)
        self.fail('background task did not finish')

    def test_auth_one_time_csrf_origin_host_and_command_whitelist(self):
        self.assertEqual(self.server.server_address[0], '127.0.0.1')
        self.assertEqual(self.request('GET', '/?token=' + self.server.launch_token)[0], 403)
        self.assertEqual(self.request('POST', data={'op': 'list'}, auth=False)[0], 403)
        self.assertEqual(self.request('POST', data={'op': 'list'}, headers={'X-Console-Token': ''})[0], 403)
        self.assertEqual(self.request('POST', data={'op': 'list'}, headers={'Origin': 'https://evil.test'})[0], 403)
        self.assertEqual(self.request('POST', data={'op': 'list'}, headers={'Host': 'evil.test'})[0], 403)
        self.assertEqual(self.request('GET', '/', headers={'Sec-Fetch-Site': 'cross-site'})[0], 403)
        before = len(self.calls)
        for op in ('gen', 'shell', 'learn sync', 'jobs', 'cp', 'exec', 'hooks refresh'):
            self.api(op, expected=400)
        self.api('new', media='static', argv=['--allow-risky'], expected=400)
        self.api('approve_hook', id='H001', reviewer='agent', expected=400)
        self.assertEqual(len(self.calls), before)
        status, headers, html = self.request('GET', '/')
        self.assertEqual(status, 200)
        self.assertIn('frame-ancestors', headers['Content-Security-Policy'])
        self.assertNotIn(b'__NONCE__', html)
        self.assertNotIn(b'innerHTML', html)

    def test_media_range_traversal_and_symlink(self):
        folder = self.root / 'out/demo'
        folder.mkdir(parents=True)
        (folder / 'clip.mp4').write_bytes(b'0123456789')
        from urllib.parse import quote
        for name in ('../presets/hooks.json', 'out/../presets/hooks.json', 'C:/Windows/a.png',
                     'out/demo/../../secret.png', 'out/demo/a.png:secret', 'presets/hooks.json', 'out\\..\\secret.png'):
            self.assertEqual(self.request('GET', '/media?path=' + quote(name))[0], 400, name)
        self.assertEqual(self.request('GET', '/media?path=out/demo/clip.mp4', auth=False)[0], 403)
        status, headers, body = self.request('GET', '/media?path=out/demo/clip.mp4', headers={'Range': 'bytes=2-5'})
        self.assertEqual((status, body), (206, b'2345'))
        self.assertEqual(headers['Content-Range'], 'bytes 2-5/10')
        # Resolve-path branch is deterministic on Windows without symlink privilege.
        original = Path.resolve
        def escaped(path, *a, **kw):
            if path == folder / 'clip.mp4':
                return self.root / 'presets/secret.mp4'
            return original(path, *a, **kw)
        with patch.object(Path, 'resolve', escaped):
            self.assertEqual(self.request('GET', '/media?path=out/demo/clip.mp4')[0], 400)

    def test_rejected_post_reads_bounded_body_before_reply_without_executing(self):
        conn = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=10)
        self.addCleanup(conn.close)
        body = json.dumps({'op': 'new', 'media': 'static'}).encode()
        conn.putrequest('POST', '/api/command', skip_host=True)
        conn.putheader('Host', 'evil.test')
        conn.putheader('Content-Type', 'application/json')
        conn.putheader('Content-Length', str(len(body)))
        conn.putheader('Cookie', self.cookie)
        conn.putheader('X-Console-Token', self.server.csrf)
        conn.endheaders()
        conn.sock.settimeout(.2)
        with self.assertRaises(TimeoutError):
            conn.sock.recv(1, socket.MSG_PEEK)
        conn.sock.settimeout(10)
        conn.send(body)
        response = conn.getresponse()
        self.assertEqual(response.status, 403)
        self.assertIn('error', json.loads(response.read()))
        self.assertFalse(self.calls)
        self.assertFalse((self.root / 'out-studio').exists())

    def test_real_static_flow_custom_text_approval_generation_sha_and_pack(self):
        oid = self.ready()
        self.api('draft_hook', text='Get free protection', angle='spam_calls', expected=422)
        draft = self.api('draft_hook', text='Why do unknown callers have your number?', angle='spam_calls')
        self.assertFalse(draft['use'])
        self.api('set', order=oid, answers={'hook': draft['id']}, expected=422)
        self.api('approve_hook', id=draft['id'], text='Different unseen text', evidence='да', expected=422)
        approved = self.api('approve_hook', id=draft['id'], text=draft['text'], evidence='утверждаю этот текст: ' + draft['text'])
        self.assertEqual(approved['reviewer'], 'max')
        self.assertTrue(approved['evidence'].startswith('Max (пульт):'))
        self.api('set', order=oid, answers={'hook': draft['id']})
        # Changing text clears dependent pack controls; studio owns that decision.
        self.api('set', order=oid, answers={'pack_axis': 'emotion', 'pack_size': '4'})
        card = self.api('card', order=oid)
        self.assertIn(draft['text'], self.api('card_text', order=oid)['text'])
        self.api('approve_card', order=oid, version=card['version'] - 1, expected=400)
        self.api('approve_card', order=oid, version=card['version'], card_sha256='stale', expected=400)
        self.api('approve_card', order=oid, version=card['version'], card_sha256=card['card_sha256'])
        self.api('plan', order=oid, stage='sample')
        offer = self.api('offer', order=oid, stage='sample')
        self.assertIn('2 кр.', offer['label'])
        task = self.api('generate', order=oid, stage='sample', offer_id=offer['offer_id'])
        self.assertEqual(self.wait_task(task)['state'], 'finished')
        gallery = self.api('gallery', order=oid)
        self.assertTrue(gallery['files'])
        preview = self.api('preview', order=oid)
        review = self.api('review', order=oid, verdict='approve', reason='Одобряю этот образец',
                          version=preview['version'], file=preview['files'][0]['media_path'], sha256=preview['sha256'])
        self.assertEqual(review['file_sha256'], hashlib.sha256(Path(review['file']).read_bytes()).hexdigest())
        card = self.api('card', order=oid)
        self.api('approve_pack', order=oid, version=card['version'], card_sha256=card['card_sha256'])
        self.api('plan', order=oid, stage='pack')
        pack = self.api('offer', order=oid, stage='pack')
        self.assertIn('5 кр.', pack['label'])
        self.assertEqual(self.sends, 1)

    def test_unknown_blocks_repeated_send_across_requests_and_backend_restart(self):
        oid = self.prepared()
        offer = self.api('offer', order=oid, stage='sample')
        self.unknown = True
        task = self.api('generate', order=oid, stage='sample', offer_id=offer['offer_id'])
        self.assertEqual(self.wait_task(task)['state'], 'unknown')
        again = self.api('generate', order=oid, stage='sample', offer_id=offer['offer_id'])
        self.assertEqual(again['id'], task['id'])
        self.assertTrue(self.api('offer', order=oid, stage='sample')['blocked'])
        self.server.backend = Backend(self.root, self.runner)
        self.assertTrue(self.api('offer', order=oid, stage='sample')['blocked'])
        self.assertEqual(self.sends, 1)

    def test_subscription_exact_command_and_concurrent_double_click(self):
        oid = self.prepared('chatgpt')
        offer = self.api('offer', order=oid, stage='sample')
        self.assertIn('0 кр.', offer['label'])
        results = []
        def click():
            results.append(self.api('generate', order=oid, stage='sample', offer_id=offer['offer_id']))
        threads = [threading.Thread(target=click) for _ in range(2)]
        for t in threads:t.start()
        for t in threads:t.join()
        self.assertEqual(results[0]['id'], results[1]['id'])
        self.wait_task(results[0])
        self.assertEqual(self.sends, 1)
        argv = next(a for s, a in self.calls if a[0] == 'gen')
        self.assertEqual(argv[argv.index('--confirm-images')+1], '1')
        self.assertNotIn('--confirm-credits', argv)

    def test_json_contract_and_read_only_optional_capabilities(self):
        oid = self.ready()
        actual = self.api('card', order=oid)
        direct = self.backend.studio('card', '--order', oid)
        self.assertEqual(actual, direct)
        self.assertEqual(self.api('list'), self.backend.studio('list'))
        self.assertIn('recipes', self.api('recipes'))
        self.assertIn('own', self.api('learn_next'))
        self.assertIsNot(self.api('formats_next').get('available'), False)  # BRIEF-41 installed

    def test_video_and_animated_forms_use_studio_and_video_status_uses_nested_batch(self):
        for media in ('animated', 'video'):
            with self.subTest(media=media):
                r = self.api('new', media=media)
                oid = r['order']
                for _ in range(12):
                    if r['done']:
                        break
                    answers = {}
                    for q in r['questions']:
                        opts = self.api('options', order=oid, key=q['key'])['options']
                        if opts:
                            answers[q['key']] = next((o['value'] for o in opts if o.get('recommended')), opts[0]['value'])
                    r = self.api('set', order=oid, answers=answers)
                self.assertTrue(r['done'])
                card = self.api('card', order=oid)
                self.assertEqual(card['media'], media)
                self.api('approve_card', order=oid, version=card['version'], card_sha256=card['card_sha256'])
                plan = self.api('plan', order=oid, stage='sample')
                if media == 'video':
                    self.assertEqual(plan['run']['route'], 'vif')
                    self.assertTrue((self.root / 'out-vif/video' / plan['run']['batch'] / 'batch.json').exists())
                    status = self.api('status', order=oid, stage='sample')
                    self.assertIn('items', status)
                    refusal = self.api('offer', order=oid, stage='sample', expected=400)
                    self.assertIn('план видео', refusal['error'])
                else:
                    self.assertIn('motion', card)
                    self.assertFalse(self.api('offer', order=oid, stage='sample')['blocked'])
        self.assertEqual(self.sends, 0)

    def test_untrusted_confirmation_and_file_override_never_reach_runner(self):
        oid = self.prepared()
        self.api('generate', order=oid, stage='sample', offer_id='forged', expected=400)
        self.api('generate', order=oid, stage='sample', offer_id='x', confirm_credits=999, expected=400)
        self.api('attach', order=oid, file='../outside.png', expected=400)
        self.assertEqual(self.sends, 0)


class SubprocessContract(unittest.TestCase):
    def test_actual_ui_script_and_unknown_button(self):
        from factory.tests.offline_support38 import allow_command
        node = shutil.which('node')
        self.assertIsNotNone(node, 'Node required for deterministic UI contract (no browser)')
        argv = [node, str(HERE / 'tests/console_dom42.js'), str(HERE / 'console/index.html')]
        with allow_command(argv):
            result = subprocess.run(argv, capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('PASS:', result.stdout)

    def test_runner_calls_real_local_cli(self):
        result = Runner(HERE)('factory.py', ['studio', 'list', '--json'])
        self.assertEqual(result.code, 0, result.stderr)
        self.assertIsInstance(result.data, list)
