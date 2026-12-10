"""BRIEF-19 regressions. Fake HF only; REVIEW-18 fixtures/fault boundaries reused.
Run: python -B -m unittest factory.tests.test_vif_preflight_safety -v
"""
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import uuid

FACTORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FACTORY))
import hf_cli as H
import vif_assemble as A
import vif_exec as X
import vif_ledger as L
import vif_plan as P
from core import read_json, write_json
from vif_assets import digest

ROWS = read_json(FACTORY / 'tests/fixtures/review18/rows.json')
MANIFEST = read_json(FACTORY / 'tests/fixtures/review18/fixtures/manifest.json')['records']


class Safety(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.state, self.out = self.root / 'state', self.root / 'out'
        self.fake = self.root / 'fake'; self.fake.mkdir()
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', VIF_HF_CLI=json.dumps(
            [sys.executable, '-B', str(FACTORY / 'tests/fake_higgsfield.py')]), FAKE_HF_DIR=str(self.fake))
        write_json(self.fake / 'scenario.json', dict(finish_after=1, cost_credits=dict(nano_banana_pro=2, elevenlabs_v4=.1, wan2_7=1)))
        self.assertEqual(self.cli('plan', '--from-file', str(FACTORY / 'tests/fixtures/review18/rows.json'), '--budget-credits', '40', '--research', 'none').returncode, 0)
        self.bd = next((self.out / 'video').iterdir())
        self.b = read_json(self.bd / 'batch.json')
        self.outputs = read_json(self.bd / 'outputs.json')
        L.init(self.state, 100, 'unit tests only, no paid approval')
        L.add_budget(self.state, 'C01-ABC-2026-10-03', 40, 'fake unit test only')
        self.name = 'C01-ABC-2026-10-03'
        self.env_patch = patch.dict(os.environ, self.env); self.env_patch.start()

    def tearDown(self):
        self.env_patch.stop(); self.tmp.cleanup()

    def cli(self, *args):
        return subprocess.run([sys.executable, '-B', str(FACTORY / 'vif.py'), *args, '--state', str(self.state), '--out', str(self.out)],
                              env=self.env, capture_output=True, text=True, encoding='utf-8')

    def submit(self, indexes=None, **kw):
        return H.submit_batch(self.bd, self.state, indexes=indexes, budget_name=self.name, log=lambda _: None, **kw)

    def calls(self):
        p = self.fake / 'calls.jsonl'
        return [r['argv'] for r in map(json.loads, p.read_text().splitlines()) if r.get('argv', [])[:2] == ['generate', 'create']] if p.exists() else []

    def journal(self):
        return H.J.load_jobs(self.bd, H._mini(self.b))

    def seed(self, indexes):
        journal = self.journal(); media = read_json(self.bd / 'media.json', {})
        for index in indexes:
            it = self.b['items'][index]
            fixture = MANIFEST[it['stage']]
            source = Path(fixture['fixture_path'])
            if not source.exists(): source = FACTORY / 'tests/fixtures/review18/fixtures' / source.name
            target = self.bd / (it['id'] + source.suffix)
            shutil.copyfile(source, target)
            jid = str(uuid.uuid4())
            journal['jobs'][str(index)] = dict(status='completed', job_id=jid, url='https://cdn.example.test/fixture', attempts=[], media_sha256=H._sha(target))
            media[str(index)] = dict(path=target.name, job_id=jid, sha256=H._sha(target), bytes=target.stat().st_size,
                input_sha256=it['input_sha256'], rights='own_generated', probe=fixture['probe'],
                identity_approval=dict(sha256=H._sha(target),source='own:fixture',roles_by='human',allowed_roles=['identity'],evidence='Fixture human identity review'))
        H.J.save_jobs(self.bd, journal, set(range(27))); write_json(self.bd / 'media.json', media)
        return media

    def probe(self, path):
        stage = next(s for s in MANIFEST if '.' + s + '.' in Path(path).name)
        return MANIFEST[stage]['probe']

    def download(self, url, target):
        stage = next(s for s in MANIFEST if '.' + s + '.' in Path(target).name)
        source = Path(MANIFEST[stage]['fixture_path'])
        if not source.exists(): source = FACTORY / 'tests/fixtures/review18/fixtures' / source.name
        shutil.copyfile(source, target)

    def qa_a(self, states=None):
        # Gate fixture only, explicitly NOT a real raster/copy PASS.
        rd = self.bd / 'renders' / self.outputs[0]['id']; rd.mkdir(parents=True, exist_ok=True)
        tl = dict(id=self.outputs[0]['id'], concept_output=self.outputs[0], fixture='unit gate only')
        write_json(rd / 'timeline.json', tl)
        (rd / (self.outputs[0]['id'] + '.mp4')).write_bytes(b'UNIT GATE FIXTURE, NOT VIDEO')
        write_json(rd / 'qa.json', dict(states=states or dict(technical='PASS', copy='PASS', text='PASS')))
        A.bind_qa(rd)
        return rd

    def unknown(self, index):
        write_json(self.fake / 'scenario.json', dict(create='crash', finish_after=1))
        with patch.object(H, 'ffprobe', side_effect=self.probe),patch.object(H,'decodes',return_value=(True,'OFFLINE DECODE DOUBLE')):
            self.assertEqual(self.submit([index])['unknown'], [index])
        db = read_json(self.fake / 'jobs.json')
        jid = next(reversed(db))
        rec = self.journal()['jobs'][str(index)]
        fp = rec['attempts'][-1]['request_fingerprint']
        params = copy.deepcopy(fp['params'])
        for k in H.MEDIA_PARAMS & params.keys():
            params[k] = [v for v in params[k]]  # full content/source identity, not paths alone
        db[jid].update(params=params, created_at=rec['attempts'][-1]['at'])
        write_json(self.fake / 'jobs.json', db)
        return jid, fp

    def test_plan_budget_and_rows_validation(self):
        self.assertEqual(read_json(self.state / 'queue.json')['requests'][self.b['request_id']]['budget_credits'], 40)
        self.assertEqual(self.b['budget_credits'], 40)
        from vif_concepts import validate_rows
        self.assertEqual(validate_rows([dict(ROWS[0], budget_credits=40)])[0]['budget_credits'], 40)
        for v in (True, 0, -1, float('inf'), '40'):
            with self.assertRaises(ValueError): validate_rows([dict(ROWS[0], budget_credits=v)])
        result = self.cli('plan', '--from-file', str(FACTORY / 'tests/fixtures/review18/rows.json'), '--budget-credits', 'nan', '--research', 'none')
        self.assertNotEqual(result.returncode, 0)

    def test_budget_line_does_not_rewrite_prior_tasks(self):
        L.reserve(self.state, key='old', request_id='other', batch_id='old', index=0, item_id='old', model='x', quote=2, hint=2, request_budget=None)
        L.commit(self.state, 'old', str(uuid.uuid4()))
        before = L._load(self.state)
        result = self.cli('ledger', 'budget', 'add', '--name', 'second', '--credits', '20', '--approval', 'unit only')
        self.assertEqual(result.returncode, 0, result.stderr)
        after = L._load(self.state)
        self.assertEqual(before['entries'], after['entries'])
        self.assertEqual(before['cap_history'], after['cap_history'])
        with self.assertRaises(L.BudgetError): L.add_budget(self.state, 'second', 100, 'replace')

    def test_submit_missing_plan_budget_or_line_refused(self):
        for mutate in ('budget', 'line'):
            with self.subTest(mutate=mutate):
                q = read_json(self.state / 'queue.json')
                original = copy.deepcopy(q)
                if mutate == 'budget': q['requests'][self.b['request_id']]['budget_credits'] = None
                write_json(self.state / 'queue.json', q)
                with self.assertRaises(L.BudgetError):
                    H.submit_batch(self.bd, self.state, indexes=[0], budget_name=self.name if mutate == 'budget' else 'missing')
                write_json(self.state / 'queue.json', original)
        self.assertEqual(self.calls(), [])
        self.assertEqual(L.summary(self.state)['held'], 0)

    def test_projection_refuses_entire_ready_wave(self):
        write_json(self.fake / 'scenario.json', dict(cost_credits=dict(nano_banana_pro=10)))
        with self.assertRaisesRegex(L.BudgetError, 'projected'):
            self.submit([0, 1, 2, 3, 6, 7, 8])
        self.assertEqual(self.calls(), [])
        self.assertEqual(L.summary(self.state)['held'], 0)

    def test_fingerprint_every_param_voice_duration_resolution_and_media(self):
        image = self.root / 'image'; image.write_bytes(b'IMAGE')
        audio = self.root / 'audio'; audio.write_bytes(b'AUDIO')
        args = ['--prompt','same   prompt', '--duration','3', '--resolution','720p', '--voice','sterling',
                '--start-image',str(image), '--audio-references',str(audio), '--stability','0.5']
        fp = H.request_fingerprint('wan2_7', args)
        candidate = dict(job_type='wan2_7', params=copy.deepcopy(fp['params']))
        self.assertTrue(H.candidate_matches(candidate, fp))
        for field, value in [('duration',15),('resolution','1080p'),('voice','other'),('stability',.6),('prompt','different')]:
            wrong = copy.deepcopy(candidate); wrong['params'][field] = value
            self.assertFalse(H.candidate_matches(wrong, fp), field)
        wrong = copy.deepcopy(candidate); wrong['params']['audio_references'] = [{'sha256':'OTHER'}]
        self.assertFalse(H.candidate_matches(wrong, fp))
        wrong = copy.deepcopy(candidate); wrong['params']['start_image'] = [{'job_id':str(uuid.uuid4())}]
        self.assertFalse(H.candidate_matches(wrong, fp))
        del candidate['params']['stability']; self.assertFalse(H.candidate_matches(candidate, fp))
        typed = H.request_fingerprint('wan2_7', ['--duration', '1', '--stability', '0'])
        self.assertFalse(H.candidate_matches(dict(job_type='wan2_7', params=dict(duration=True, stability=0)), typed))
        self.assertFalse(H.candidate_matches(dict(job_type='wan2_7', params=dict(duration=1, stability=False)), typed))

    def test_completed_candidate_without_url_is_not_committed(self):
        self.unknown(0)
        real = H.run_cli
        def missing_url(args, **kwargs):
            result = real(args, **kwargs)
            if args[:2] == ['generate','get']:
                detail = json.loads(result[1]); detail['result_url'] = None
                return 0, json.dumps(detail), ''
            return result
        with patch.object(H, 'run_cli', side_effect=missing_url):
            self.assertEqual(H.recover_batch(self.bd, self.state, adopt=True, log=lambda _:None)['adopted'], [])
        self.assertEqual(self.journal()['jobs']['0']['status'], 'unknown')
        self.assertGreater(L.summary(self.state)['unknown'], 0)

    def test_registered_reservation_is_never_an_orphan(self):
        L.reserve(self.state, key='registered', request_id=self.b['request_id'], batch_id=self.b['batch_id'], index=0,
                  item_id=self.b['items'][0]['id'], model='x', quote=2, hint=2, request_budget=40)
        j = self.journal()
        _, aid = H.J.register_attempt(j, [0], H._evidence(self.b, 'video', self.bd, self.state))
        j['jobs']['0']['attempts'][-1]['ledger_key'] = 'registered'
        H.J.save_jobs(self.bd, j, set(range(27)))
        H.batch_status(self.bd, self.state)
        self.assertEqual(L._load(self.state)['entries']['registered']['status'], 'reserved')
        H.recover_batch(self.bd, self.state, log=lambda _:None)
        self.assertEqual(L._load(self.state)['entries']['registered']['status'], 'unknown')
        self.assertEqual(self.calls(), [])

    def test_wrong_params_prompt_only_candidate_never_adopted(self):
        jid, fp = self.unknown(0)
        for params in ({'prompt': fp['params']['prompt']}, dict(fp['params'], resolution='4k'), dict(fp['params'], extra=1)):
            db = read_json(self.fake / 'jobs.json'); db[jid]['params'] = params; write_json(self.fake / 'jobs.json', db)
            rep = H.recover_batch(self.bd, self.state, adopt=True, log=lambda _: None)
            self.assertEqual(rep['adopted'], [])
            self.assertEqual(len(rep['candidates'][0]), 1)
        self.assertEqual(self.journal()['jobs']['0']['status'], 'unknown')
        self.assertEqual(len(self.calls()), 1)

    def test_A_lipsync_cannot_adopt_B_audio_same_prompt(self):
        media = self.seed([0, 1, 2, 3, 6, 7, 8, 10])
        self.assertEqual(self.b['items'][4]['prompt'], self.b['items'][13]['prompt'])
        # Distinct synthetic B audio bytes; probes stay explicit historical doubles.
        b_audio = self.bd / media['10']['path']
        b_audio.write_bytes(b'B HOOK AUDIO - DIFFERENT CONTENT, PROTOCOL TEST ONLY')
        media['10'].update(sha256=H._sha(b_audio), bytes=b_audio.stat().st_size)
        self.assertNotEqual(media['1']['sha256'], media['10']['sha256'])
        write_json(self.bd / 'media.json', media)
        j = self.journal(); j['jobs']['10']['media_sha256'] = media['10']['sha256']
        H.J.save_jobs(self.bd, j, set(range(27)))
        jid, fp = self.unknown(4)
        db = read_json(self.fake / 'jobs.json')
        db[jid]['params']['audio_references'] = [dict(sha256=media['10']['sha256'], job_id=media['10']['job_id'])]
        write_json(self.fake / 'jobs.json', db)
        rep = H.recover_batch(self.bd, self.state, adopt=True, log=lambda _: None)
        self.assertEqual(rep['adopted'], [])
        self.assertEqual(self.journal()['jobs']['4']['status'], 'unknown')
        self.assertTrue(rep['candidates'][4])

    def test_completed_adoption_gets_url_wait_fetch_work(self):
        jid, fp = self.unknown(0)
        rep = H.recover_batch(self.bd, self.state, adopt=True, log=lambda _: None)
        self.assertEqual(rep['adopted'], [0])
        rec = self.journal()['jobs']['0']
        self.assertEqual(rec['status'], 'completed'); self.assertTrue(rec['url'].startswith('https://'))
        self.assertEqual(H.wait_batch(self.bd, self.state, indexes=[0], timeout_s=0)['incomplete'], [])
        with patch.object(H, 'ffprobe', side_effect=self.probe), patch.object(H, 'decodes', return_value=(True, '')):
            fetched = H.fetch_batch(self.bd, state=self.state, indexes=[0], download=self.download)
        self.assertEqual(fetched['fetched'], 1)
        self.assertEqual(L.summary(self.state)['unknown'], 0)

    def test_queued_exact_adoption_is_pollable(self):
        jid, fp = self.unknown(0)
        write_json(self.fake / 'scenario.json', dict(never_finish=True))
        self.assertEqual(H.recover_batch(self.bd, self.state, adopt=True, log=lambda _: None)['adopted'], [0])
        self.assertIn(self.journal()['jobs']['0']['status'], H.J.WAITING)
        self.assertEqual(H.wait_batch(self.bd, self.state, indexes=[0], timeout_s=0)['waiting'], [0])

    def test_recovery_transition_crash_unknown_and_release_idempotent(self):
        # Same save boundary as _review18/adversarial.py crash_save.
        real_save = H.J.save_jobs
        for mode, target in [('crash', 'unknown'), ('validation', 'submission_failed')]:
            index = 0 if mode == 'crash' else 6
            write_json(self.fake / 'scenario.json', dict(create=mode))
            def crash_save(bd, journal, valid):
                if journal['jobs'].get(str(index), {}).get('status') == target:
                    raise RuntimeError('INJECTED after ledger transition, before jobs save')
                return real_save(bd, journal, valid)
            with patch.object(H.J, 'save_jobs', side_effect=crash_save):
                with self.assertRaisesRegex(RuntimeError, 'INJECTED'): self.submit([index])
            before = len((self.state / 'ledger/ledger_log.jsonl').read_text().splitlines())
            for _ in range(2): H.recover_batch(self.bd, self.state, log=lambda _: None)
            self.assertEqual(self.journal()['jobs'][str(index)]['status'], target)
            self.assertEqual(before, len((self.state / 'ledger/ledger_log.jsonl').read_text().splitlines()))
        self.assertEqual(len(self.calls()), 2)

    def test_adopt_commit_crash_replay_converges(self):
        jid, fp = self.unknown(0)
        real_save = H.J.save_jobs
        def crash(bd, j, valid):
            if j['jobs']['0'].get('job_id'): raise RuntimeError('adopt ledger committed, jobs unsaved')
            return real_save(bd, j, valid)
        with patch.object(H.J, 'save_jobs', side_effect=crash):
            with self.assertRaises(RuntimeError): H.recover_batch(self.bd, self.state, adopt=True)
        self.assertEqual(L.summary(self.state)['unknown'], 0)
        self.assertEqual(H.recover_batch(self.bd, self.state, adopt=True)['adopted'], [0])
        self.assertEqual(len(self.calls()), 1)

    def test_source_blocked_disputed_unknown_gates_create_and_assemble(self):
        self.seed(range(9)); self.qa_a()
        original = self.journal()
        for change in ('blocked', 'disputed', 'unknown'):
            j = copy.deepcopy(original)
            if change == 'blocked': j['jobs']['0']['blocked'] = 'REVIEW18 injected conflict'
            if change == 'disputed': j['disputed_jobs'] = [j['jobs']['0']['job_id']]
            if change == 'unknown': j['jobs']['0'].update(status='unknown', url=None)
            H.J.save_jobs(self.bd, j, set(range(27)))
            self.assertFalse(H.deps_ready(self.b, j, self.b['items'][13]))
            with self.assertRaises(H.PhaseError): self.submit([10])
            with self.assertRaises(A.AssembleError): A.build_inputs(self.bd, self.outputs[2])
            with self.assertRaises(H.ArgError):
                H.build_args(self.b, self.bd, j, self.b['items'][4], H.schema(self.state, 'wan2_7'), read_json(self.bd / 'media.json'))
            fetched = H.fetch_batch(self.bd, state=self.state, indexes=[18], download=self.download)
            self.assertTrue(fetched['rejected'])
        self.assertEqual(self.calls(), [])

    def test_wave_price_rise_refuses_before_any_lipsync_create(self):
        self.seed([0,1,2,3,6,7,8])
        # Seed a known held amount for already created/fetched A roots.
        L.reserve(self.state, key='roots', request_id=self.b['request_id'], batch_id=self.b['batch_id'],
                  index=0, item_id='roots', model='test', quote=9.76, hint=9.76, request_budget=40)
        L.commit(self.state, 'roots', self.journal()['jobs']['0']['job_id'])
        write_json(self.fake / 'scenario.json', dict(cost_credits=dict(wan2_7=20)))
        with patch.object(H, 'ffprobe', side_effect=self.probe):
            with self.assertRaisesRegex(L.BudgetError, 'projected'): self.submit([4,5])
        self.assertEqual(self.calls(), [])
        self.assertEqual(L.summary(self.state)['held'], 9.76)

    def test_current_journal_sha_blocks_replaced_file_and_manifest(self):
        media = self.seed(range(9))
        file = self.bd / media['0']['path']
        file.write_bytes(b'REPLACED BYTES WITH SAME JOB ID')
        media['0'].update(sha256=H._sha(file), bytes=file.stat().st_size)
        write_json(self.bd / 'media.json', media)
        with self.assertRaisesRegex(A.AssembleError, 'SHA'): A.build_inputs(self.bd, self.outputs[2])
        fetched = H.fetch_batch(self.bd, state=self.state, indexes=[0], download=self.download)
        self.assertTrue(fetched['rejected'])
        self.assertEqual(fetched['fetched'], 0)

    def test_assemble_checks_current_source_job_and_sha(self):
        self.seed(range(9))
        media = read_json(self.bd / 'media.json')
        original = copy.deepcopy(media)
        for mutate in ('job', 'sha'):
            media = copy.deepcopy(original)
            media['0']['job_id' if mutate == 'job' else 'sha256'] = str(uuid.uuid4())
            write_json(self.bd / 'media.json', media)
            with self.assertRaises(A.AssembleError): A.build_inputs(self.bd, self.outputs[2])

    def test_phase_order_qa_and_override_note(self):
        with self.assertRaises(H.PhaseError): self.submit([10])
        self.seed(range(9))
        for state in ('FAIL', 'UNVERIFIED'):
            self.qa_a(dict(technical=state, copy='PASS', text='PASS'))
            with self.assertRaises(H.PhaseError): self.submit([10])
        rd = self.qa_a()
        (rd / 'VIV_001.mp4').write_bytes(b'changed video')
        with self.assertRaises(H.PhaseError): self.submit([10])
        with self.assertRaises(H.ArgError): self.submit([10], override_order=True)
        rep = self.submit([10], override_order=True, note='unit fixture; explicit order override')
        self.assertEqual(rep['submitted'], [10])
        self.assertEqual(self.journal()['jobs']['10']['attempts'][-1]['order_override']['note'], 'unit fixture; explicit order override')

    def test_live_reservation_lease_survives_status_then_orphan_releases(self):
        key = 'live-before-attempt'
        with L.reservation_guard(self.state, key):
            L.reserve(self.state, key=key, request_id=self.b['request_id'], batch_id=self.b['batch_id'],
                      index=0, item_id='live', model='x', quote=2, hint=2, request_budget=40)
            H.batch_status(self.bd, self.state)
            self.assertEqual(L._load(self.state)['entries'][key]['status'], 'reserved')
            # A second process sees the OS lease too, not merely a Python flag.
            result = self.cli('status', '--batch', str(self.bd), '--json')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(L._load(self.state)['entries'][key]['status'], 'reserved')
        H.batch_status(self.bd, self.state)
        self.assertEqual(L._load(self.state)['entries'][key]['status'], 'released')
        self.assertEqual(self.calls(), [])

    def test_orphan_released_on_status_and_submit(self):
        for action in ('status', 'submit'):
            key = 'orphan-' + action
            L.reserve(self.state, key=key, request_id=self.b['request_id'], batch_id=self.b['batch_id'], index=0, item_id='orphan', model='x', quote=2, hint=2, request_budget=40)
            if action == 'status': H.batch_status(self.bd, self.state)
            else: self.submit([0])
            self.assertEqual(L._load(self.state)['entries'][key]['status'], 'released')
        self.assertEqual(len(self.calls()), 1)
        self.assertEqual(L.summary(self.state)['reserved'], 0)

    def test_phase_outputs_selection_and_exit_contract(self):
        self.assertEqual(H.selected_indexes(self.b, self.bd, phase='A'), set(range(9)))
        self.assertEqual(H.selected_indexes(self.b, self.bd, outputs='VIV_002'), set(range(9, 18)))
        with self.assertRaises(H.ArgError): H.selected_indexes(self.b, self.bd, phase='missing')
        self.assertEqual(self.cli('fetch', '--batch', str(self.bd), '--phase', 'A').returncode, X.EXIT_NOT_READY)
        self.assertEqual(self.cli('wait', '--batch', str(self.bd), '--phase', 'A', '--timeout', '0').returncode, X.EXIT_NOT_READY)
        self.assertEqual(self.cli('submit', '--batch', str(self.bd), '--phase', 'B', '--budget-name', self.name).returncode, X.EXIT_REFUSED)
        self.assertEqual(self.cli('submit', '--batch', str(self.bd), '--phase', 'C', '--budget-name', self.name).returncode, X.EXIT_NO_CREATE)
        write_json(self.fake / 'scenario.json', dict(create='crash'))
        self.assertEqual(self.cli('submit', '--batch', str(self.bd), '--index', '0', '--budget-name', self.name).returncode, X.EXIT_UNKNOWN)
        write_json(self.fake / 'scenario.json', dict(create='validation'))
        self.assertEqual(self.cli('submit', '--batch', str(self.bd), '--index', '6', '--budget-name', self.name).returncode, X.EXIT_REJECTED)

    def test_exit_partial_and_argument_errors(self):
        a = SimpleNamespace(batch=self.bd, state=self.state, index='0', limit=None)
        base = dict(submitted=[0], rejected=[], unknown=[], arg_errors=['bad argument'], refused=[], pending=[])
        with patch.object(H, 'submit_batch', return_value=base): self.assertEqual(X.cmd_submit(a), X.EXIT_PARTIAL)
        with patch.object(H, 'submit_batch', return_value=dict(base, submitted=[])): self.assertEqual(X.cmd_submit(a), X.EXIT_ARGS)
        with patch.object(H, 'submit_batch', return_value=dict(base, arg_errors=[], submitted=[], refused=[(0, 'blocked')])):
            self.assertEqual(X.cmd_submit(a), X.EXIT_REFUSED)

    def test_preview_orchestration_raster_call_and_no_packaging(self):
        before = {p.name:p.read_bytes() for p in self.bd.iterdir() if p.is_file()}
        ledger_before = L._load(self.state)
        def render(tl, rd):
            video = Path(rd) / (tl['id'] + '.mp4')
            video.write_bytes(b'UNIT PREVIEW RENDER DOUBLE')
            write_json(Path(rd) / 'timeline.json', tl)
            return {'video':str(video)}
        def ff(args, cwd=None):
            dest = Path(args[-1]); dest = Path(cwd) / dest if cwd else dest
            dest.write_bytes(b'UNIT PREVIEW WATERMARK DOUBLE')
        with patch.object(H, 'run_cli', side_effect=AssertionError('preflight cannot call HF')), \
             patch.object(H, 'ffprobe', side_effect=self.probe), patch.object(A.E, 'probe', side_effect=self.probe), \
             patch.object(A.E, 'render', side_effect=render), patch.object(A, '_offline_ffmpeg', side_effect=ff), \
             patch.object(A.Q, 'rendered_text', return_value={'status':'PASS','overlays':[],'sources':[]}) as ocr:
            result = A.preflight(self.bd, outputs='VIV_003', fixtures=FACTORY / 'tests/fixtures/review18/fixtures/manifest.json')
        self.assertEqual(result[0]['text'], 'PASS')
        self.assertTrue(result[0]['preview']); ocr.assert_called_once()
        tl = ocr.call_args.args[1]
        self.assertTrue(tl['preflight']); self.assertTrue(tl['rehearsal'])
        self.assertEqual(tl['speech_check']['status'], 'UNVERIFIED')
        self.assertTrue(all(o.get('roi') for o in tl['overlays']))
        self.assertEqual(tl['brand_render']['palette']['accent'], '#0E93B8')
        rd = Path(result[0]['video']).parent
        self.assertIn('PREVIEW - LOCAL FIXTURES', (rd / 'preview.ass').read_text())
        self.assertFalse(read_json(rd / 'qa.json')['approved'])
        self.assertEqual(self.cli('package', '--renders', str(rd), '--dest', str(self.root / 'package'), '--title', 'preview').returncode, 4)
        self.assertEqual(self.cli('qa', '--render', str(rd)).returncode, 4)
        self.assertEqual(before, {p.name:p.read_bytes() for p in self.bd.iterdir() if p.is_file()})
        self.assertEqual(ledger_before, L._load(self.state))
        self.assertEqual(self.calls(), [])

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'ffmpeg/ffprobe unavailable in sandbox')
    def test_preview_real_raster_ocr(self):
        result = A.preflight(self.bd, outputs='VIV_003')
        self.assertTrue(Path(result[0]['video']).is_file())
        qa = read_json(Path(result[0]['video']).parent / 'qa.json')
        self.assertTrue(qa['text_check']['overlays'])
        self.assertEqual(qa['text_check']['status'], 'PASS', qa['text_check'])
        self.assertFalse(qa['approved'])

    def test_review18_exact_A9_B2_C0_with_fixtures(self):
        # REVIEW-18 exact_sequence.py input/index order and immutable fixture bytes.
        # Full render/ASR remains separate from this protocol test's gate fixtures.
        counts = {}; waves = {}
        with patch.object(H, 'ffprobe', side_effect=self.probe), patch.object(H, 'decodes', return_value=(True, 'OFFLINE DECODE DOUBLE')):
            for label, groups in [('A', [[0,1,2,3,6,7,8], [4,5]]), ('B', [[10], [13]])]:
                before = len(self.calls())
                for indices in groups:
                    rep = self.submit(indices)
                    self.assertEqual(rep['submitted'], indices)
                    wait = H.wait_batch(self.bd, self.state, indexes=indices, timeout_s=2, interval_s=0)
                    self.assertEqual(wait['incomplete'], [])
                    fetched = H.fetch_batch(self.bd, download=self.download, state=self.state, indexes=indices)
                    self.assertEqual(fetched['fetched'], len(indices))
                    self.assertFalse(fetched['rejected'])
                    H.review_media(self.bd,indices,'max','Fixture Max identity review after fetch')
                    waves[str(indices)] = L.summary(self.state)['held']
                counts[label] = len(self.calls()) - before
                if label == 'A': self.qa_a()  # clearly marked synthetic gate fixture
            before = len(self.calls())
            self.assertEqual(self.submit(list(range(18,27)))['submitted'], [])
            self.assertEqual(H.fetch_batch(self.bd, state=self.state, phase='C')['kept'], 9)
            counts['C'] = len(self.calls()) - before
            with patch.object(A.E, 'probe', side_effect=self.probe):
                for output in self.outputs:
                    tpl, inputs = A.build_inputs(self.bd, output)
                    self.assertEqual(tpl, 'sandwich')
                    self.assertEqual(len(inputs['segments']), 3)
        self.assertEqual(counts, {'A':9,'B':2,'C':0})
        summary = L.summary(self.state)
        line = summary['budgets'][self.name]
        self.assertEqual(summary['held'], 34.01)
        self.assertEqual(line['held'], 34.01); self.assertEqual(line['credits'], 40)
        self.assertEqual(summary['reserved'], 0)
        # Complete command list is in VIDEO.md; this print is the repeatable dry evidence.
        evidence = dict(creates_per_phase=counts, holds=summary['held'], budget_line=line, waves=waves,
                        warning='fake only; ffprobe/decode and A QA gate are doubles, not creative/ASR/raster approval')
        print('REVIEW18_EXACT', json.dumps(evidence, ensure_ascii=False))
        directory = os.environ.get('VIF_PREFLIGHT_EVIDENCE_DIR')
        if directory:
            write_json(Path(directory) / 'exact19.json', evidence)


if __name__ == '__main__': unittest.main()
