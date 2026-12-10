"""BRIEF-40a: offline contracts and real subprocesses running only fake Codex."""
import copy
import contextlib
import hashlib
import io
import json
import math
import os
from pathlib import Path
import shutil
import sys
import tempfile
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from factory.tests import test_chatgpt_exec as old
from factory.tests import test_tixu_zoom as old_zoom
from core import read_json, write_json
from executors import chatgpt_codex as E
import cp_runtime as CP
import jobs as J
import studio as S

Z = old_zoom.api()


def zoom(profile='breathe', **changes):
    return dict(dict(profile=profile, amount_percent=5, anchor_x=.2, anchor_y=.8,
                     fps=30, width=360, height=640, duration_s=3), **changes)


class ZoomContracts(unittest.TestCase):
    def test_filter_engines_anchors_frames_and_endpoints(self):
        for profile, frequency in [('breathe', 2), ('push', 1)]:
            v = Z.video_filter(zoom(profile))
            self.assertTrue(v.startswith('scale=360:640:flags=lanczos,format=yuv444p,loop=loop=89:size=1:start=0'))
            self.assertIn('setpts=N/30/TB', v)
            self.assertIn(f'{frequency}*PI*in/89', v)
            self.assertIn(')*0.2', v); self.assertIn(')*0.8', v)
            self.assertIn('interpolation=cubic:eval=frame', v)
            self.assertNotIn('zoompan', v)
            scales = [Z.zoom_scale(profile, 5, n, 89) for n in range(90)]
            self.assertEqual(scales[0], 1)
            self.assertAlmostEqual(scales[-1], 1 if profile == 'breathe' else 1.05)
        old_filter = Z.video_filter(zoom(), 'zoompan4x')
        self.assertIn('scale=1440:2560', old_filter)
        self.assertIn('2*PI*on/89', old_filter)
        self.assertIn(':d=90:s=720x1280:fps=30', old_filter)

    def test_engine_env_and_invalid_before_writes(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(Z.selected_engine(), 'perspective_v2')
        with patch.dict(os.environ, TIXU_ZOOM_ENGINE='zoompan4x'):
            self.assertEqual(Z.selected_engine(), 'zoompan4x')
            self.assertEqual(Z.selected_engine('perspective_v2'), 'perspective_v2')
        with patch.dict(os.environ, TIXU_ZOOM_ENGINE='typo'):
            with self.assertRaisesRegex(ValueError, 'Unknown zoom engine'):
                Z.render({}, ROOT/'never-created-40a', True)
        with self.assertRaises(ValueError): Z.video_filter(zoom(), 'bad')

    def test_motion_series_gates_zero_boundary_and_bad_measurements(self):
        for values in ([0, 0, 0], [1, 1, 1], [1, 1.1, 1.2, 1.1, 1]):
            metrics = Z.motion_metrics(values)
            Z.check_motion(metrics)
            self.assertLessEqual(metrics['motion_roughness'], .25)
        metrics = Z.motion_metrics([1, 2, 1, 2])
        self.assertEqual(metrics['motion_mean_diff'], 1.5)
        self.assertEqual(metrics['motion_max_d2'], 2)
        self.assertAlmostEqual(metrics['motion_roughness'], 2/1.5)
        self.assertEqual(Z.motion_metrics([1, 2, 3, 4])['motion_roughness'], 0)
        with self.assertRaisesRegex(ValueError, 'рывки зума'): Z.check_motion(metrics)
        Z.check_motion(dict(motion_roughness=.25, motion_mean_d2=1))
        with self.assertRaises(ValueError): Z.check_motion(dict(motion_roughness=.250001, motion_mean_d2=.150001))
        # Near-flat content: high ratio from encoder noise, invisible absolute jitter (synthetic fixture 0.368 / 0.021) passes.
        Z.check_motion(dict(motion_roughness=.368, motion_mean_d2=.021))
        # Real photo with the old engine (0.56 / 0.428) fails.
        with self.assertRaises(ValueError): Z.check_motion(dict(motion_roughness=.56, motion_mean_d2=.428))
        for invalid in ([], [0], [1, 2], [math.nan, 1, 2], [-1, 0, 1]):
            with self.assertRaises(ValueError): Z.motion_metrics(invalid)

    def test_qa_one_full_decode_psnr_silence_and_legacy_fields(self):
        video = dict(codec_type='video', width=360, height=640, avg_frame_rate='30/1', nb_frames='90',
                     codec_name='h264', pix_fmt='yuv420p', duration='3')
        data = dict(streams=[video, dict(codec_type='audio', duration='3', codec_name='aac')])
        measurements = '\n'.join(['lavfi.signalstats.YAVG=1']*89 + ['lavfi.psnr.psnr_avg=40'])
        with patch.object(Z, 'probe', return_value=data), patch.object(Z, 'tool', return_value='fakeffmpeg'), \
             patch.object(Z, 'run', return_value=measurements) as run, patch.object(Z, 'max_volume_db', return_value=-91):
            qa = Z.qa_video('fake.mp4', zoom(), silent_track=True)
            self.assertEqual(run.call_count, 1)
            cmd = run.call_args.args[0]
            self.assertIn('-xerror', cmd)
            self.assertEqual(cmd.count('-i'), 1)
            self.assertIn('tblend=all_mode=difference,signalstats', cmd[cmd.index('-filter_complex')+1])
            self.assertIn('trim=start_frame=89:end_frame=90', cmd[cmd.index('-filter_complex')+1])
            self.assertEqual(qa['loop_psnr_db'], 40)
            self.assertEqual(qa['max_volume_db'], -91)
            self.assertTrue(qa['full_decode_passed']); self.assertTrue(qa['audio_present'])
            self.assertTrue(qa['human_visual_review_required'])
            run.return_value = measurements.replace('psnr_avg=40', 'psnr_avg=39.99')
            with self.assertRaisesRegex(ValueError, 'PSNR'): Z.qa_video('fake', zoom())
            run.return_value = measurements.replace('psnr_avg=40', 'psnr_avg=inf')
            self.assertEqual(Z.qa_video('fake', zoom())['loop_psnr_db'], 'inf')
            run.return_value = measurements.replace('lavfi.psnr.psnr_avg=40', '')
            Z.qa_video('fake', zoom('push'))
            with patch.object(Z, 'max_volume_db', return_value=-30):
                with self.assertRaisesRegex(ValueError, 'digital silence'): Z.qa_video('fake', zoom('push'), True)

    def test_render_engine_manifest_timings_spec_hash_and_frame_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); source = root/'source.png'; source.write_bytes(b'fixture')
            spec = dict(zoom=zoom(), music=dict(mode='none'),
                        static_source=dict(path=str(source), sha256=Z.sha256(source), approval_evidence='test',
                                           copy_review_evidence='test', crop_review_evidence='test'))
            expected = hashlib.sha256(json.dumps(spec, sort_keys=True, allow_nan=False).encode('utf8')).hexdigest()
            def run(cmd, **kwargs): Path(cmd[-1]).write_bytes(b'fake mp4')
            with patch.object(Z, 'validate_spec', return_value=[]), patch.object(Z, 'tool', return_value='fake'), \
                 patch.object(Z, 'run', side_effect=run), patch.object(Z, 'qa_video', return_value={}), \
                 patch.dict(os.environ, TIXU_ZOOM_ENGINE='zoompan4x'):
                man = Z.render(spec, root/'out', True, True)
            self.assertEqual(man['engine'], 'zoompan4x')
            self.assertEqual(man['spec_sha256'], expected)
            self.assertEqual(set(man['timings']), {'render_s', 'qa_s', 'total_s'})
            self.assertTrue(all(v >= 0 for v in man['timings'].values()))
            self.assertEqual(man['command'][man['command'].index('-frames:v')+1], '90')
            self.assertEqual(man['command'][man['command'].index('-framerate')+1], '30')
            self.assertNotIn('-loop', man['command'])
            self.assertEqual(read_json(root/'out/manifest.json'), man)

    def test_bench_cli_does_not_require_consent_and_labels_output(self):
        with patch.object(Z, 'bench', return_value=dict(bench_only=True, engines=[])) as bench, contextlib.redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(Z.main(['bench', '--source', 'test.png', '--duration', '3']), 0)
        bench.assert_called_once_with('test.png', 'perspective_v2,zoompan4x', 3)
        self.assertTrue(json.loads(buf.getvalue())['bench_only'])

    def test_bench_refuses_temp_inside_factory_before_creating_anything(self):
        source = dict(path='test.png', sha256='0'*64, width=360, height=640)
        with patch.object(Z, 'inspect_source', return_value=source), \
             patch.object(Z.tempfile, 'gettempdir', return_value=str(ROOT)), \
             patch.object(Z.tempfile, 'TemporaryDirectory', side_effect=AssertionError('no factory writes')):
            with self.assertRaisesRegex(ValueError, 'outside factory'): Z.bench('test.png')


class RenderPack(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.ctx = SimpleNamespace(order=dict(id='STU-20261008-001', version=1, approvals=dict(pack=dict(version=1)),
                                             runs=dict(images={k: {} for k in ('base', 'v1', 'v2')})), orders_root=self.root)
        self.main = threading.get_ident()
        self.events = []
        self.barrier = threading.Barrier(3)
        self.failed = set()
        self.calls = []
        def fake_render(spec, out, **kwargs):
            k = spec['key']; self.calls.append(k)
            self.assertNotEqual(threading.get_ident(), self.main)
            self.barrier.wait(timeout=5)
            time.sleep({'base': .08, 'v1': .04, 'v2': 0}[k])
            if k in self.failed: raise ValueError('synthetic render failure')
            out.mkdir(parents=True); output = out/'video.mp4'; output.write_bytes(k.encode())
            man = dict(status='complete', output=str(output), output_sha256=S.file_sha(output), spec_sha256=S.spec_hash(spec))
            write_json(out/'manifest.json', man)
            return man
        def event(order, kind, **kw):
            self.assertEqual(threading.get_ident(), self.main)
            self.events.append(kw)
        self.stack = contextlib.ExitStack(); self.addCleanup(self.stack.close)
        for p in (patch.object(S, 'tixu', return_value=SimpleNamespace(render=fake_render)),
                  patch.object(S, 'current_image', return_value=dict(text=dict(status='pass'))),
                  patch.object(S, 'image_evidence', return_value='approved'),
                  patch.object(S, 'zoom_spec', side_effect=lambda ctx, k, *args: (dict(key=k), True)),
                  patch.object(S, 'event', side_effect=event), patch.dict(os.environ, STUDIO_RENDER_JOBS='3')):
            self.stack.enter_context(p)

    def test_parallel_order_and_reuse(self):
        with contextlib.redirect_stdout(io.StringIO()) as stdout, contextlib.redirect_stderr(io.StringIO()) as stderr:
            result = S.go_render(self.ctx)
        self.assertEqual(stdout.getvalue(), '', 'timing progress must not corrupt studio --json')
        self.assertIn('Рендер: всего', stderr.getvalue())
        self.assertEqual(list(result['renders']), ['base', 'v1', 'v2'])
        self.assertEqual(list(result['targets_s']), ['base', 'v1', 'v2'])
        self.assertEqual(self.events[-1]['items'], ['base', 'v1', 'v2'])
        self.assertGreater(result['total_s'], 0)
        S.go_render(self.ctx)
        self.assertEqual(len(self.calls), 3)

    def test_partial_failure_records_successes_before_refusal(self):
        self.failed.add('v1')
        with self.assertRaisesRegex(S.Refusal, 'v1: synthetic render failure'): S.go_render(self.ctx)
        stored = read_json(self.root/self.ctx.order['id']/'order.json')
        self.assertEqual(list(stored['runs']['renders']), ['base', 'v2'])
        self.assertEqual(self.events[-1]['items'], ['base', 'v2'])
        self.assertEqual(list(self.events[-1]['failures']), ['v1'])

    def test_worker_count_and_explicit_sequential(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(S.os, 'cpu_count', return_value=16):
            self.assertEqual(S.render_jobs(8), 4); self.assertEqual(S.render_jobs(2), 2)
        with patch.dict(os.environ, {}, clear=True), patch.object(S.os, 'cpu_count', return_value=None):
            self.assertEqual(S.render_jobs(8), 1)
        with patch.dict(os.environ, STUDIO_RENDER_JOBS='1'):
            self.assertEqual(S.render_jobs(3), 1)
            self.barrier = threading.Barrier(1)
            S.go_render(self.ctx)
            self.assertEqual(self.calls, ['base', 'v1', 'v2'])
        for bad in ('0', '-1', 'bad'):
            with patch.dict(os.environ, STUDIO_RENDER_JOBS=bad), self.assertRaises(S.Refusal): S.render_jobs(3)

    def test_fix1_selected_retry_render_preserves_approved_sample(self):
        self.ctx.order['runs']['images'] = {'base': {}}
        spec_sha = S.spec_hash(dict(key='base'))
        canonical = self.root/self.ctx.order['id']/'renders'/f'base-{spec_sha[:12]}'
        write_json(canonical/'manifest.json', dict(status='failed_or_unknown'))
        selected = canonical.with_name(canonical.name+'-123456')
        selected.mkdir(); output = selected/'video.mp4'; output.write_bytes(b'approved retry')
        manifest = dict(status='complete', spec_sha256=spec_sha, output=str(output), output_sha256=S.file_sha(output))
        write_json(selected/'manifest.json', manifest)
        self.ctx.order['runs']['renders'] = dict(base=dict(manifest, out=str(selected)))
        approval = dict(v='approve', version=1, file=str(output), file_sha256=S.file_sha(output), evidence='Max approved')
        self.ctx.order['approvals']['sample_review'] = copy.deepcopy(approval)
        with patch.object(S, 'tixu', return_value=SimpleNamespace(render=unittest.mock.Mock(side_effect=AssertionError('approved sample redrawn')))):
            result = S.go_render(self.ctx)
        self.assertEqual(result['renders']['base']['out'], str(selected))
        self.assertEqual(result['renders']['base']['output_sha256'], approval['file_sha256'])
        self.assertEqual(self.ctx.order['approvals']['sample_review'], approval)
        # An approved but changed file/spec must refuse, never redraw quietly.
        for damage in ('file', 'spec', 'manifest_hash', 'order_hash'):
            with self.subTest(damage=damage):
                output.write_bytes(b'changed' if damage == 'file' else b'approved retry')
                damaged = dict(manifest)
                if damage == 'spec': damaged['spec_sha256'] = 'bad'
                if damage == 'manifest_hash': damaged['output_sha256'] = 'bad'
                write_json(selected/'manifest.json', damaged)
                self.ctx.order['runs']['renders']['base'] = dict(manifest, out=str(selected))
                if damage == 'order_hash': self.ctx.order['runs']['renders']['base']['output_sha256'] = 'bad'
                with patch.object(S, 'tixu') as tixu, self.assertRaisesRegex(S.Refusal, 'повторное согласование'):
                    S.go_render(self.ctx)
                tixu.return_value.render.assert_not_called()
                self.assertEqual(self.ctx.order['approvals']['sample_review'], approval)


FAKE_PARALLEL = r'''
import json,os,sys,time,struct,zlib
from pathlib import Path
if sys.argv[1:]==['login','status']:
 print('Logged in using ChatGPT');sys.exit(0)
p=Path.cwd(); batch=Path(os.environ['FAKE_BATCH'])
items=json.loads(batch.read_text('utf-8'))['items']
item=next(it for it in items if it['id']==p.parent.name)
j=json.loads((batch.parent/'jobs.json').read_text('utf-8'))
assert len(j['jobs'])==len(items), 'all durable intents before any process'
assert j['jobs'][str(item['index'])]['status']=='submitting'
assert (p/'prompt.txt').read_bytes()==item['prompt'].encode('utf-8')
assert sys.stdin.read()==''
counter=Path(os.environ['FAKE_COUNTER']);counter.mkdir(exist_ok=True)
(counter/str(item['index'])).open('x').write('sent exactly once')
quota=os.environ.get('FAKE_QUOTA')
if quota:
 q=json.loads(Path(quota).read_text('utf-8'))
 assert sum(w['used'] for w in q['weeks'].values())==len(items), 'reserve before send'
peers=int(os.environ.get('FAKE_PEERS','2'))
if item['index']<peers:
 deadline=time.monotonic()+8
 while len(list(counter.iterdir()))<peers and time.monotonic()<deadline:time.sleep(.01)
 assert len(list(counter.iterdir()))>=peers, 'processes did not overlap'
time.sleep(.05 if item['index']==0 else .15)
mode=json.loads(os.environ.get('FAKE_MODES','{}')).get(str(item['index']),'success')
if mode=='unknown':sys.exit(1)
if mode=='locked':print('CreateProcessWithLogonW failed: 1909');sys.exit(1)
if mode=='setup':print('setup refresh had errors helper_unknown_error');sys.exit(1)
if mode=='failed':sys.exit(0)
w,h={'9:16':(90,160),'4:5':(80,100),'1:1':(100,100)}[item['ratio']]
raw=b''.join(b'\0'+bytes([120,150,180])*w for _ in range(h))
def chunk(name,data):return struct.pack('>I',len(data))+name+data+struct.pack('>I',zlib.crc32(name+data)&0xffffffff)
b=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b'')
(p/'result.png').write_bytes(b)
'''


class ParallelImages(unittest.TestCase):
    def setUp(self):
        old.ChatGPTTests.setUp(self)
        item = self.batch['items'][0]
        self.batch['items'] = [dict(copy.deepcopy(item), index=i, id=f'AIF_{i+1:03}_v1_9x16') for i in range(4)]
        write_json(self.bdir/'batch.json', self.batch)
        self.fake.write_text(FAKE_PARALLEL, encoding='utf8')
        from factory.tests.offline_support38 import register_script
        register_script(self.fake)
        self.stack = contextlib.ExitStack(); self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(CP, 'SERIAL_ROOT', self.root/'cp/codex'))
        self.stack.enter_context(patch.object(E.shutil, 'which', return_value=None))
        self.stack.enter_context(patch.dict(os.environ, FAKE_PEERS='2', FAKE_MODES='{}', FAKE_QUOTA=''))

    def submit(self, n=4, **kwargs):
        return E.submit_batch(self.bdir, self.state, n, log=lambda text: None, parallel=kwargs.pop('parallel', 2), **kwargs)

    def journal(self): return J.load_jobs(self.bdir, self.batch)
    def sent(self): return sorted(int(p.name) for p in self.counter.iterdir()) if self.counter.exists() else []

    def test_overlap_durable_intents_no_state_lock_during_process_and_locked_writes(self):
        local = threading.local(); real_lock, real_save, real_run = E.state_lock, J.save_jobs, E.run_item
        @contextlib.contextmanager
        def tracking(path, *args, **kwargs):
            with real_lock(path, *args, **kwargs):
                held = getattr(local, 'held', set()); local.held = held | {Path(path)}
                try: yield
                finally: local.held = held
        def save(*args, **kwargs):
            self.assertTrue({self.bdir, self.state} <= local.held)
            return real_save(*args, **kwargs)
        def run(*args, **kwargs):
            self.assertFalse(getattr(local, 'held', set()))
            with real_lock(self.state), real_lock(self.bdir): pass
            return real_run(*args, **kwargs)
        with patch.object(E, 'state_lock', side_effect=tracking), patch.object(J, 'save_jobs', side_effect=save), patch.object(E, 'run_item', side_effect=run):
            report = self.submit()
        self.assertEqual(report['submitted'], [0, 1, 2, 3]); self.assertEqual(report['status'], 'completed')
        self.assertEqual(self.sent(), [0, 1, 2, 3])
        self.assertTrue(all(r['status']=='completed' and len(r['attempts'])==1 for r in self.journal()['jobs'].values()))
        self.submit(0)
        self.assertEqual(self.sent(), [0, 1, 2, 3])

    def test_confirmation_and_parallel_range_refuse_before_intents(self):
        for count in (None, 0, 3, 5):
            with self.assertRaises(Exception): self.submit(count)
        for parallel in (0, 5, True, 1.5, '2'):
            with self.assertRaises(Exception): self.submit(parallel=parallel)
        self.assertFalse((self.bdir/'jobs.json').exists()); self.assertEqual(self.sent(), [])

    def test_concurrent_callers_never_send_one_item_twice(self):
        from concurrent.futures import ThreadPoolExecutor
        def caller():
            try: return self.submit()
            except E.H.ArgError as exc: return str(exc)
        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = pool.submit(caller), pool.submit(caller)
            results = [first.result(), second.result()]
        self.assertEqual(sum(isinstance(r, dict) and r.get('status')=='completed' for r in results), 1)
        self.assertTrue(any(isinstance(r, str) and '--confirm-images' in r for r in results))
        self.assertEqual(self.sent(), [0, 1, 2, 3])
        self.assertTrue(all(len(r['attempts'])==1 for r in self.journal()['jobs'].values()))

    def assert_stop(self, mode, status):
        os.environ['FAKE_MODES'] = json.dumps({'0': mode})
        result = self.submit()
        self.assertEqual(self.sent(), [0, 1])
        records = self.journal()['jobs']
        self.assertEqual(records['0']['status'], status)
        self.assertEqual(records['1']['status'], 'completed')
        self.assertEqual(records['2']['status'], 'submission_failed')
        self.assertEqual(records['3']['status'], 'submission_failed')
        self.assertTrue(result['refused'])
        return result

    def test_unknown_stops_new_sends_and_no_resend(self):
        self.assert_stop('unknown', 'unknown')
        self.assertTrue(self.submit()['refused']); self.assertEqual(self.sent(), [0, 1])

    def test_failed_stops_new_sends(self):
        self.assert_stop('failed', 'failed')
        self.assertTrue(self.submit()['refused']); self.assertEqual(self.sent(), [0, 1])

    def test_sandbox_locked_stops_and_marks_pack(self):
        self.assertEqual(self.assert_stop('locked', 'unknown')['status'], 'sandbox_locked')
        self.assertEqual(read_json(self.state/'cp/sandbox.json')['status'], 'sandbox_locked')
        with self.assertRaises(CP.SandboxLocked): self.submit()

    def test_sandbox_setup_failed_stops_and_marks_pack(self):
        self.assertEqual(self.assert_stop('setup', 'submission_failed')['status'], 'sandbox_setup_failed')

    def test_crash_after_intent_is_unknown_and_never_resent(self):
        with patch.object(E, 'run_item', side_effect=SystemExit('simulated process death')):
            with self.assertRaises(SystemExit): self.submit()
        self.assertEqual(J.batch_status(self.batch, self.journal())['unknown'], [0, 1, 2, 3])
        self.assertTrue(self.submit()['refused']); self.assertEqual(self.sent(), [])

    def test_exception_after_start_is_unknown_and_other_success_is_saved(self):
        original = E.run_item
        barrier = threading.Barrier(2)
        def run(exe, bdir, item, *args):
            barrier.wait(timeout=5)
            if item['index'] == 0: raise OSError('lost log after spawn')
            with patch.dict(os.environ, FAKE_PEERS='1'):
                return original(exe, bdir, item, *args)
        with patch.object(E, 'run_item', side_effect=run): result = self.submit()
        self.assertEqual(result['unknown'], [0])
        self.assertEqual(self.journal()['jobs']['1']['status'], 'completed')

    def test_consent_rechecked_before_send_cancels_without_start(self):
        import studio_explore
        calls = 0
        def authorize(*args):
            nonlocal calls
            calls += 1
            if calls > 1+2*len(self.batch['items']): raise E.H.ArgError('consent revoked')
        with patch.object(studio_explore, 'authorize_batch', side_effect=authorize): result = self.submit()
        self.assertEqual(self.sent(), [])
        self.assertTrue(result['refused'])
        self.assertTrue(all(r['status']=='submission_failed' for r in self.journal()['jobs'].values()))

    def test_parallel_three_has_three_overlapping_processes(self):
        os.environ['FAKE_PEERS'] = '3'
        self.assertEqual(self.submit(parallel=3)['submitted'], [0, 1, 2, 3])

    def test_shared_order_consent_lock_can_serialize_without_spurious_timeout(self):
        import studio_lock
        observed = []
        @contextlib.contextmanager
        def order_lock(batch, image, timeout_s=10):
            observed.append(timeout_s)
            with E.state_lock(self.root/'order-lock', timeout_s=timeout_s): yield
        os.environ['FAKE_PEERS'] = '1'
        with patch.object(studio_lock, 'order_image_lock', side_effect=order_lock): result = self.submit(timeout=30)
        self.assertEqual(result['submitted'], [0, 1, 2, 3])
        self.assertEqual(observed.count(40), 4)

    def test_parallel_one_uses_unchanged_sequential_branch(self):
        self.batch['items'] = self.batch['items'][:1]; write_json(self.bdir/'batch.json', self.batch)
        self.fake.write_text(old.FAKE, encoding='utf8')
        from factory.tests.offline_support38 import register_script
        register_script(self.fake)
        with patch.object(E, '_parallel_submit', side_effect=AssertionError('sequential path changed')):
            self.assertEqual(self.submit(1, parallel=1), dict(submitted=[0], unknown=[], rejected=[], refused=[]))
        self.assertEqual(self.counter.read_text(), '1')

    def setup_cp(self):
        import pack
        batch = pack.plan_pack(old.load_presets(), 'C01', {}, '9:16', 3, vary='hook', model='chatgpt',
                               values=['H002', 'H003', 'H020'], out=self.root/'out', state=self.state, write=False)['batch']
        self.batch = batch; write_json(self.bdir/'batch.json', batch)
        self.stack.enter_context(patch.object(CP, 'authorize_batch', return_value='2026-W41/test'))
        os.environ['FAKE_QUOTA'] = str(CP.quota_root()/'quota.json')

    def test_cp_reserves_all_before_sends_refunds_only_submission_failed(self):
        self.setup_cp(); os.environ['FAKE_MODES'] = json.dumps({'0': 'setup'})
        result = self.submit(None, quota='cp')
        self.assertEqual(result['status'], 'sandbox_setup_failed')
        snapshot = CP.quota_snapshot(self.state)
        rows = list(snapshot['weeks'][snapshot['week']]['reservations'].values())
        self.assertEqual(snapshot['used'], 1)
        self.assertEqual(sum(bool(r.get('refunded')) for r in rows), 2)
        for row in rows:
            if row.get('refunded'): self.assertEqual(row['status'], 'submission_failed')

    def test_cp_unknown_keeps_reservation_and_no_resend(self):
        self.setup_cp(); os.environ['FAKE_MODES'] = json.dumps({'0': 'unknown'})
        self.submit(None, quota='cp')
        self.assertEqual(CP.quota_snapshot(self.state)['used'], 2)
        self.assertTrue(self.submit(None, quota='cp')['refused'])
        self.assertEqual(self.sent(), [0, 1])

    def test_cp_process_death_keeps_all_intents_and_reservations(self):
        self.setup_cp()
        with patch.object(E, 'run_item', side_effect=SystemExit('process death after intent')):
            with self.assertRaises(SystemExit): self.submit(None, quota='cp')
        self.assertEqual(CP.quota_snapshot(self.state)['used'], 3)
        self.assertEqual(J.batch_status(self.batch, self.journal())['unknown'], [0, 1, 2])
        self.assertTrue(self.submit(None, quota='cp')['refused']); self.assertEqual(self.sent(), [])

    def test_cp_capacity_refused_before_any_send(self):
        self.setup_cp()
        with patch.object(CP, 'check_capacity', side_effect=ValueError('quota exhausted')):
            with self.assertRaisesRegex(ValueError, 'quota exhausted'): self.submit(None, quota='cp')
        self.assertFalse((self.bdir/'jobs.json').exists()); self.assertEqual(self.sent(), [])

    def test_fix1_release_during_live_send_after_neighbor_commit(self):
        self.batch['items'] = self.batch['items'][:2]; write_json(self.bdir/'batch.json', self.batch)
        committed = threading.Event(); barrier = threading.Barrier(2)
        sent, refusals, markers = [], [], []
        save = J.save_jobs
        def saving(bdir, journal, valid):
            save(bdir, journal, valid)
            if journal['jobs'].get('1', {}).get('status') == 'completed': committed.set()
        def run(exe, bdir, item, *args):
            sent.append(item['index']); barrier.wait(timeout=5)
            if item['index'] == 0:
                self.assertTrue(committed.wait(5))
                with E.state_lock(self.bdir), E.state_lock(self.state):
                    journal = self.journal()
                    markers.append(copy.deepcopy(journal['jobs']['0']['attempts'][-1].get('active_send')))
                    refusals.extend(J.release(journal, [0], 'concurrent recovery', {}))
                    J.save_jobs(self.bdir, journal, {0, 1})
            return 'completed', {}
        with patch.object(E, 'run_item', side_effect=run), patch.object(J, 'save_jobs', side_effect=saving):
            try: result = self.submit(2)
            except Exception as exc: result = exc
        self.assertTrue(refusals, 'release must refuse while run_item is active')
        self.assertIn('active', refusals[0][1]); self.assertIn(str(os.getpid()), refusals[0][1])
        self.assertEqual(markers[0]['pid'], os.getpid()); self.assertTrue(markers[0]['started_at'])
        self.assertIsInstance(result, dict)
        self.assertEqual(result['submitted'], [0, 1])
        self.submit(0)
        self.assertEqual(sorted(sent), [0, 1])

    def test_fix1_settlement_error_preserves_neighbors_and_refunds_unsent(self):
        self.setup_cp()
        fourth = dict(copy.deepcopy(self.batch['items'][-1]), index=3, id='AIF_004_v1_9x16')
        self.batch['items'].append(fourth); write_json(self.bdir/'batch.json', self.batch)
        barrier = threading.Barrier(2); sent = []; faults = []
        settle = CP.settle
        def run(exe, bdir, item, *args):
            sent.append(item['index']); barrier.wait(timeout=5)
            return 'completed', {}
        def settling(*args, **kwargs):
            if not faults:
                faults.append(args[2]); raise OSError('injected settle failure')
            return settle(*args, **kwargs)
        with patch.object(E, 'run_item', side_effect=run), patch.object(CP, 'settle', side_effect=settling):
            result = self.submit(None, quota='cp')
        self.assertEqual(sorted(sent), [0, 1])
        records = self.journal()['jobs']
        self.assertEqual([records[str(i)]['status'] for i in range(4)], ['completed', 'completed', 'submission_failed', 'submission_failed'])
        snapshot = CP.quota_snapshot(self.state)
        self.assertEqual(snapshot['used'], 2)
        rows = snapshot['weeks'][snapshot['week']]['reservations'].values()
        self.assertEqual(sum(bool(r.get('refunded')) for r in rows), 2)
        self.assertTrue(result['persistence_errors'])
        self.assertIn('injected settle failure', str(result['persistence_errors']))

    def test_fix1_release_before_send_cancels_without_consuming_attempt(self):
        self.batch['items'] = self.batch['items'][:2]; write_json(self.bdir/'batch.json', self.batch)
        sent, released = [], []
        save = J.save_jobs
        def saving(bdir, journal, valid):
            save(bdir, journal, valid)
            if len(journal['jobs']) == 2 and not released:
                released.append(True)
                self.assertEqual(J.release(journal, [0], 'before any send', {}), [])
                save(bdir, journal, valid)
        def run(exe, bdir, item, *args):
            sent.append(item['index']); return 'completed', {}
        with patch.object(J, 'save_jobs', side_effect=saving), patch.object(E, 'run_item', side_effect=run):
            result = self.submit(2)
        self.assertNotIn(0, sent)
        self.assertFalse(self.journal()['jobs']['0']['attempts'][0]['attempt_used'])
        self.assertFalse(result.get('persistence_errors'))
        with patch.object(E, 'run_item', side_effect=run): self.submit(2-len(sent))
        self.assertEqual(sorted(sent), [0, 1])

    def test_fix1_dead_owner_stays_unknown_until_explicit_release(self):
        journal = self.journal()
        _, aid = J.register_attempt(journal, [0], {})
        # Exercise the native Windows/Unix PID probe against a real local child,
        # without any generator: it only waits for stdin to close.
        self.fake.write_text('import sys\nsys.stdin.read()\n', encoding='utf8')
        from factory.tests.offline_support38 import register_script
        register_script(self.fake)
        child = E.subprocess.Popen([sys.executable, str(self.fake), 'exec'], stdin=E.subprocess.PIPE,
                                   stdout=E.subprocess.PIPE, stderr=E.subprocess.PIPE, text=True)
        try:
            journal['jobs']['0']['attempts'][-1]['active_send'] = dict(
                pid=child.pid, started_at='2026-10-08T12:00:00Z', generator=J.process_identity(child.pid))
            self.assertTrue(J.process_alive(child.pid))
            self.assertIn('active send', J.release(journal, [0], 'still running', {})[0][1])
        finally:
            child.communicate('', timeout=5)
        self.assertEqual(child.returncode, 0)
        self.assertFalse(J.process_alive(child.pid))
        with self.subTest(owner='dead'):
            self.assertIn(0, J.batch_status(self.batch, journal)['unknown'])
            self.assertEqual(J.attempt_allowed(journal['jobs']['0'], dict(status='unsubmitted', jobs=[])), 'submitting')
            self.assertEqual(J.release(journal, [0], 'checked: no job exists', {}), [])
        self.assertEqual(journal['jobs']['0']['attempts'][-1]['id'], aid)
        self.assertEqual(J.used_attempts(journal['jobs']['0']), 1)
        self.assertIsNone(J.attempt_allowed(journal['jobs']['0'], dict(status='unsubmitted', jobs=[])))
        self.assertTrue(J.process_alive(os.getpid()))
        self.assertTrue(J.process_alive(None), 'invalid owner must fail closed')

    def fix2_child(self):
        """A real local child stands in for Codex; it only waits for stdin EOF."""
        self.batch['items'] = self.batch['items'][:1]
        write_json(self.bdir/'batch.json', self.batch)
        self.fake.write_text('import sys\nsys.stdin.read()\n', encoding='utf8')
        from factory.tests.offline_support38 import register_script
        register_script(self.fake)
        child = E.subprocess.Popen([sys.executable, str(self.fake), 'exec'], stdin=E.subprocess.PIPE,
                                   stdout=E.subprocess.PIPE, stderr=E.subprocess.PIPE, text=True)
        self.addCleanup(lambda: child.communicate('', timeout=5))
        self.stack.enter_context(patch.object(E, 'availability', return_value=dict(available=True)))
        return child

    def fix2_process(self, child, crash=False):
        class Process:
            pid = child.pid
            returncode = None

            def communicate(self, timeout):
                if crash:
                    raise SystemExit('controller died while child is still running')
                raise E.subprocess.TimeoutExpired('fake codex', timeout)

            def kill(self):
                raise OSError('injected kill failure: child still running')

            def poll(self):
                return child.poll()
        return Process()

    def test_fix2_timeout_failed_kill_live_child_blocks_release_and_duplicate(self):
        child = self.fix2_child()
        with patch.object(E.subprocess, 'Popen', return_value=self.fix2_process(child)) as spawn:
            self.assertEqual(self.submit(1, timeout=.01)['unknown'], [0])
            self.assertTrue(self.submit(1)['refused'])
            journal = self.journal()
            refused = J.release(journal, [0], 'recovery after timeout', {})
            J.save_jobs(self.bdir, journal, {0})
            self.assertTrue(self.submit(1)['refused'])
            self.assertEqual(spawn.call_count, 1, 'release must not permit a second generator')
        self.assertTrue(refused)
        self.assertIn('active send', refused[0][1])
        self.assertIn(str(child.pid), refused[0][1])
        marker = journal['jobs']['0']['attempts'][-1]['active_send']
        self.assertEqual(marker['generator']['pid'], child.pid)
        self.assertTrue(marker['generator']['start_time'])
        self.assertIsNone(child.poll())
        child.communicate('', timeout=5)
        journal = self.journal()
        self.assertEqual(journal['jobs']['0']['status'], 'unknown')
        self.assertTrue(self.submit(1)['refused'])
        self.assertEqual(J.release(journal, [0], 'child exited; no job exists', {}), [])
        self.assertNotIn('active_send', journal['jobs']['0']['attempts'][-1])

    def test_fix2_dead_parent_live_child_blocks_release(self):
        child = self.fix2_child()
        with patch.object(E.subprocess, 'Popen', return_value=self.fix2_process(child, crash=True)):
            with self.assertRaises(SystemExit): self.submit(1)
        journal = self.journal()
        alive = J.process_alive
        # Model death of the controller without killing the test runner.
        def parent_dead(pid, *args):
            return False if pid == os.getpid() else alive(pid, *args)
        with patch.object(J, 'process_alive', side_effect=parent_dead):
            refused = J.release(journal, [0], 'parent no longer exists', {})
        self.assertTrue(refused, 'a dead controller says nothing about its live child')
        self.assertIn(str(child.pid), refused[0][1])
        self.assertEqual(journal['jobs']['0']['status'], 'submitting')
        self.assertTrue(self.submit(1)['refused'])

    def test_fix2_exited_child_keeps_unknown_until_explicit_release(self):
        child = self.fix2_child()
        with patch.object(E.subprocess, 'Popen', return_value=self.fix2_process(child, crash=True)):
            with self.assertRaises(SystemExit): self.submit(1)
        child.communicate('', timeout=5)
        journal = self.journal()
        self.assertEqual(J.batch_status(self.batch, journal)['unknown'], [0])
        self.assertTrue(self.submit(1)['refused'])
        alive = J.process_alive
        with patch.object(J, 'process_alive', side_effect=lambda pid, *args: False if pid == os.getpid() else alive(pid, *args)):
            self.assertEqual(J.release(journal, [0], 'parent and child exited; checked no job exists', {}), [])
        self.assertNotIn('active_send', journal['jobs']['0']['attempts'][-1])
        self.assertEqual(J.used_attempts(journal['jobs']['0']), 1)
        self.assertIsNone(J.attempt_allowed(journal['jobs']['0'], dict(status='unsubmitted', jobs=[])))

    def test_fix2_creation_identity_reused_pid_and_inaccessible_probe(self):
        child = self.fix2_child()
        identity = J.process_identity(child.pid)
        self.assertTrue(identity['start_time'])
        self.assertTrue(J.process_alive(**identity))
        self.assertFalse(J.process_alive(child.pid, identity['start_time'] + '-previous-process'))
        journal = self.journal()
        J.register_attempt(journal, [0], {})
        rec = journal['jobs']['0']; rec['status'] = 'unknown'
        rec['attempts'][-1]['active_send'] = dict(pid=os.getpid(), generator=identity)
        with patch.object(J, '_process_snapshot', return_value=(True, None)):
            self.assertTrue(J.process_alive(**identity), 'inaccessible creation time is not proof of exit')
            self.assertTrue(J.release(journal, [0], 'probe unavailable', {}))
        rec['attempts'][-1]['active_send']['generator'] = dict(identity, start_time=identity['start_time']+'-old')
        self.assertEqual(J.release(journal, [0], 'original child exited; PID reused; no job exists', {}), [])
        self.assertIsNone(child.poll(), 'identity probe must never signal the unrelated process')

    def test_fix2_exited_child_still_blocks_while_controller_saves_result(self):
        child = self.fix2_child()
        journal = self.journal(); J.register_attempt(journal, [0], {})
        journal['jobs']['0']['attempts'][-1]['active_send'] = dict(
            pid=os.getpid(), owner_start_time=J.process_identity(os.getpid())['start_time'],
            generator=J.process_identity(child.pid))
        child.communicate('', timeout=5)
        refused = J.release(journal, [0], 'generator exited before log/image save', {})
        self.assertTrue(refused)
        self.assertIn('processing the outcome', refused[0][1])
        self.assertIn('active_send', journal['jobs']['0']['attempts'][-1])

    def test_fix2_successful_kill_confirms_exit_clears_marker_but_keeps_unknown(self):
        child = self.fix2_child(); process = self.fix2_process(child)
        calls = []
        def communicate(timeout):
            calls.append(timeout)
            if len(calls) == 1: raise E.subprocess.TimeoutExpired('fake codex', timeout)
            return child.communicate('', timeout=timeout)
        process.communicate = communicate; process.kill = child.kill
        with patch.object(E.subprocess, 'Popen', return_value=process) as spawn:
            self.assertEqual(self.submit(1, timeout=.01)['unknown'], [0])
            self.assertTrue(self.submit(1)['refused'])
            self.assertEqual(spawn.call_count, 1)
        self.assertIsNotNone(child.poll())
        journal = self.journal()
        self.assertNotIn('active_send', journal['jobs']['0']['attempts'][-1])
        self.assertEqual(J.release(journal, [0], 'no job exists', {}), [])

    def test_fix2_child_identity_save_failure_keeps_guard_after_parent_death(self):
        child = self.fix2_child(); save = J.save_jobs
        def saving(bdir, journal, valid):
            if journal['jobs']['0']['attempts'][-1].get('active_send', {}).get('generator'):
                raise OSError('injected generator identity save failure')
            return save(bdir, journal, valid)
        with patch.object(E.subprocess, 'Popen', return_value=self.fix2_process(child)) as spawn, \
             patch.object(J, 'save_jobs', side_effect=saving):
            self.assertEqual(self.submit(1)['unknown'], [0])
            journal = self.journal()
            self.assertIn('generator identity save failure', journal['jobs']['0']['error'])
            with patch.object(J, 'process_alive', return_value=False):
                self.assertIn('completion unconfirmed', J.release(journal, [0], 'parent died', {})[0][1])
            self.assertTrue(self.submit(1)['refused'])
            self.assertEqual(spawn.call_count, 1)

    def test_fix2_owner_only_marker_never_proves_child_exit(self):
        journal = self.journal(); J.register_attempt(journal, [0], {})
        journal['jobs']['0']['attempts'][-1]['active_send'] = dict(pid=123, started_at='before crash')
        with patch.object(J, 'process_alive', return_value=False):
            self.assertIn('completion unconfirmed', J.release(journal, [0], 'old parent died', {})[0][1])

    def test_fix2_spawn_failure_has_no_live_generator_to_guard(self):
        self.fix2_child()
        with patch.object(E.subprocess, 'Popen', side_effect=OSError('injected spawn failure')):
            self.assertTrue(self.submit(1)['refused'])
        rec = self.journal()['jobs']['0']
        self.assertEqual(rec['status'], 'submission_failed')
        self.assertNotIn('active_send', rec['attempts'][-1])

    def test_fix2_timeout_partial_log_does_not_override_unknown(self):
        child = self.fix2_child(); process = self.fix2_process(child)
        def communicate(timeout):
            raise E.subprocess.TimeoutExpired('fake codex', timeout, output='Saved output/imagegen/test.png')
        process.communicate = communicate
        with patch.object(E.subprocess, 'Popen', return_value=process):
            self.assertEqual(self.submit(1, timeout=.01)['unknown'], [0])
        journal = self.journal()
        self.assertEqual(journal['jobs']['0']['status'], 'unknown')
        self.assertIn('active send', J.release(journal, [0], 'partial output after timeout', {})[0][1])

    def persistent_write_failure(self, phase):
        self.setup_cp()
        self.batch['items'].append(dict(copy.deepcopy(self.batch['items'][-1]), index=3, id='AIF_004_v1_9x16'))
        write_json(self.bdir/'batch.json', self.batch)
        barrier = threading.Barrier(2); sent, messages = [], []
        save, settle = J.save_jobs, CP.settle
        def run(exe, bdir, item, *args):
            sent.append(item['index']); barrier.wait(timeout=5); return 'completed', {}
        def saving(bdir, journal, valid):
            if phase == 'save_jobs' and journal['jobs'].get('0', {}).get('status') == 'completed':
                raise OSError('persistent journal failure')
            return save(bdir, journal, valid)
        def settling(state, week, key, status, **kwargs):
            if phase == 'settle' and ':'+self.batch['items'][0]['id']+':' in key:
                raise OSError('persistent quota failure')
            return settle(state, week, key, status, **kwargs)
        with patch.object(E, 'run_item', side_effect=run), patch.object(J, 'save_jobs', side_effect=saving), \
             patch.object(CP, 'settle', side_effect=settling):
            result = E.submit_batch(self.bdir, self.state, quota='cp', parallel=2, log=messages.append)
        self.assertEqual(sorted(sent), [0, 1])
        records = self.journal()['jobs']
        self.assertEqual(records['1']['status'], 'completed')
        self.assertEqual([records[str(i)]['status'] for i in (2, 3)], ['submission_failed']*2)
        self.assertEqual(CP.quota_snapshot(self.state)['used'], 2)
        self.assertEqual(result['submitted'], [0, 1])
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(len(result['persistence_errors']), 1)
        self.assertEqual(result['persistence_errors'][0]['phase'], phase)
        self.assertFalse(result['persistence_errors'][0]['recovered'])
        self.assertTrue(any('persistence error' in message for message in messages))
        if phase == 'save_jobs':
            self.assertEqual(result['unknown'], [0])
            self.assertEqual(records['0']['status'], 'submitting')
            self.assertTrue(self.submit(None, quota='cp')['refused'])
        else:
            self.assertEqual(records['0']['status'], 'completed')

    def test_fix1_persistent_journal_error_keeps_unknown_and_saves_neighbors(self):
        self.persistent_write_failure('save_jobs')

    def test_fix1_persistent_quota_error_does_not_lose_other_settlements(self):
        self.persistent_write_failure('settle')

    def test_fix1_cancelled_intents_do_not_exhaust_unsent_items(self):
        barrier = threading.Barrier(2); sent = []
        def run(exe, bdir, item, *args):
            sent.append(item['index']); barrier.wait(timeout=5)
            args[-1]['generator_finished'] = True  # as the real run_item after the child exits
            return 'submission_failed', dict(error='codex_sandbox_setup_failed: fixture')
        with patch.object(E, 'run_item', side_effect=run):
            for _ in range(3): self.submit()
        self.assertEqual(sorted(sent), [0, 0, 0, 1, 1, 1])
        journal = self.journal()
        for i in (2, 3):
            record = journal['jobs'][str(i)]
            self.assertEqual(len(record['attempts']), 3, 'keep cancelled intent history')
            self.assertIsNone(J.attempt_allowed(record, dict(status='unsubmitted', jobs=[])))
            self.assertTrue(all(a['attempt_used'] is False for a in record['attempts']))
        self.assertEqual(J.release(journal, [2, 3], 'never sent', {}), [])
        sent.clear()
        with patch.object(E, 'run_item', side_effect=lambda exe, bdir, item, *a: (sent.append(item['index']) or 'completed', {})):
            result = self.submit(2)
        self.assertEqual(sorted(sent), [2, 3]); self.assertEqual(result['submitted'], [2, 3])

    def test_fix1_explore_three_items_never_wait_behind_two_generations(self):
        import studio_lock
        import studio_explore
        self.batch.update(mode='explore', studio_order='STU-20261008-001', studio_orders=str(self.root/'orders'))
        self.batch['items'] = self.batch['items'][:3]; write_json(self.bdir/'batch.json', self.batch)
        mutex = threading.Lock(); sent = []
        @contextlib.contextmanager
        def accelerated_order_lock(batch, image, timeout_s=10):
            # Critic's 25 s generation / 40 s wait, scaled by 100.
            if not mutex.acquire(timeout=timeout_s/100): raise TimeoutError('lock timeout')
            try: yield
            finally: mutex.release()
        def run(exe, bdir, item, *args):
            sent.append(item['index']); time.sleep(.25)
            return 'completed', {}
        with patch.object(studio_lock, 'order_image_lock', side_effect=accelerated_order_lock), \
             patch.object(studio_explore, 'authorize_batch'), patch.object(E, 'run_item', side_effect=run):
            result = self.submit(3, parallel=3, timeout=30)
        self.assertEqual(result['submitted'], [0, 1, 2])
        self.assertEqual(result['refused'], [])
        self.assertEqual(sorted(sent), [0, 1, 2])


def ffmpeg_available():
    return bool(shutil.which('ffmpeg') and shutil.which('ffprobe')) and os.environ.get('FACTORY_TEST_ROOT') is None


@unittest.skipUnless(ffmpeg_available(), 'ffmpeg/ffprobe unavailable or disabled by offline staging; Claude runs real 3-second integration')
class FFmpegIntegration(unittest.TestCase):
    def test_three_seconds_v2_passes_and_smoother_than_zoompan(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(old_zoom, 'DIR', Path(tmp)):
            spec = old_zoom.spec_for(Z)
            spec['zoom']['duration_s'] = 3
            spec['music'] = dict(mode='none', approved=True, approval_evidence='TEST ONLY')
            with patch.dict(os.environ, TIXU_ZOOM_ENGINE='perspective_v2'):
                v2 = Z.render(spec, Path(tmp)/'v2', True, True)
            old_man = Z._render(spec, Path(tmp)/'old', True, True, 'zoompan4x', bench_only=True)
            self.assertEqual(v2['engine'], 'perspective_v2')
            self.assertEqual(v2['qa']['frame_count'], 90)
            self.assertLess(v2['qa']['motion_roughness'], .25)
            self.assertGreaterEqual(float(v2['qa']['loop_psnr_db']), 40)
            self.assertGreater(old_man['qa']['motion_roughness'], v2['qa']['motion_roughness'])


if __name__ == '__main__': unittest.main()


@unittest.skipUnless(os.name == 'nt', 'Windows process liveness')
class ExitCode259(unittest.TestCase):
    """Critic r3 (08.10.2026): a child that exits with 259 (STILL_ACTIVE) while a handle stays open is not alive."""
    def test_exited_with_259_and_open_handle_is_not_alive(self):
        import subprocess, sys
        import jobs
        from factory.tests.offline_support38 import allow_command
        argv = [sys.executable, '-c', 'import os; os._exit(259)']
        with allow_command(argv):
            child = subprocess.Popen(argv)
        child.wait(timeout=30)                    # Popen keeps its process handle open until the object is collected
        self.assertEqual(child.returncode, 259)
        alive, _ = jobs._process_snapshot(child.pid)
        self.assertFalse(alive)
        argv = [sys.executable, '-c', 'import time; time.sleep(30)']
        with allow_command(argv):
            running = subprocess.Popen(argv)
        try:
            self.assertTrue(jobs._process_snapshot(running.pid)[0])
        finally:
            running.kill(); running.wait(timeout=30)
