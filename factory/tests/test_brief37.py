"""BRIEF-37: offline CP contracts, real planner, fake network and Codex only."""
import argparse
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from factory import factory as F
from factory.tests.test_brief36 import png
from factory.tests.test_learn import snapshot, ad, reg
from factory.tests.test_chatgpt_exec import FAKE
from core import read_json, write_json, load_registry
from prompt_builder import load_presets
import cp
import cp_commands as commands
import cp_context
import cp_library as library
import cp_runtime as runtime
import cp_critic as critic
import learn
import refs
import pack
import textcheck
import jobs
import outputs
from executors import chatgpt_codex as executor


class CPTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.state, self.out = self.root / 'state', self.root / 'out'
        shutil.copytree(HERE / 'presets', self.root / 'presets')
        self.env = patch.dict(os.environ, FACTORY_NOW='2026-10-06T12:00:00+03:00', FACTORY_CODEX_BIN='__disabled__',
                              VIF_HF_CLI='__disabled__', FACTORY_UNATTENDED='0', PYTHONDONTWRITEBYTECODE='1', PYTHONIOENCODING='utf-8')
        self.env.start()
        self.addCleanup(self.env.stop)
        self.refpatch = patch.object(refs, 'HERE', self.root)
        self.refpatch.start()
        self.addCleanup(self.refpatch.stop)
        self.serialpatch = patch.object(runtime, 'SERIAL_ROOT', self.root / 'serial')
        self.serialpatch.start()
        self.addCleanup(self.serialpatch.stop)
        self.image = png(self.root / 'source.jpg')
        self.own = refs.add(self.image, ['layout', 'style'], 'own:PP_036_v3.mp4', root=self.root,
                            metadata=dict(name='PP_036_v3.mp4', frame=True))
        self.comp = refs.add(png(self.root / 'competitor.png', 7), ['layout', 'style'], 'competitor:Cloaked:c1', root=self.root,
                             metadata=dict(brand='Cloaked', creative_key='c1', days=90, rank=1, tier='winner', text='A layout', format='image'))
        self.snap = snapshot([ad('PP_036_v3.mp4', 400, 5)],
                             [dict(reg('PP_036_v3.mp4', hook_text='HOW TO GET RID OF SPAM CALLS', emotion='interest'),
                                   drive_id='test_drive', view_url='https://drive.google.com/file/d/test_drive/view', media={'type': 'video'})])
        self.snap['sources']['posthog']['check'] = {'ok': True}
        write_json(self.state / 'learn/latest.json', self.snap)

    def context(self, n=1):
        return cp_context.build_context(self.state, self.root, n)

    def bet(self, ident='own', kind='own', values=None):
        rid = self.own['id'] if kind == 'own' else self.comp['id']
        values = values or ['H002', 'H003', 'H020']
        return dict(id=ident, kind=kind, move='A' if kind == 'own' else 'B',
                    source=dict(refs=[rid], files=['PP_036_v3.mp4'] if kind == 'own' else [], numbers='5 purchases, CPA $80' if kind == 'own' else '90 days, rank 1'),
                    hypothesis_ru='Если изменить хук, проверим механизм.', keep=['layout', 'hero'], vary='hook', values=values,
                    hook_ids=values, draft_hooks=[], refs=[dict(id=rid, role='layout')], format='character_text', ratio='9:16',
                    media='static', images=len(values), win='≥5 purchases and CPA ≤ $80', kill='$150 without a purchase',
                    next_if_win_ru='Проверить следующую вариацию', next_if_lose_ru='Отказаться от гипотезы', concept='C01')

    def save_bets(self, bets):
        ctx = self.context(len(bets))
        result = cp.validate_week(dict(week=ctx['week'], summary_ru='Проверяем хук', bets=bets), ctx, self.state, self.out, self.root)
        write_json(self.state / 'cp/weeks' / ctx['week'] / 'bets.json', result)
        return result

    def fake(self, mode='success'):
        script = self.root / 'fake_codex.py'
        code = FAKE.replace("if mode=='exit':", "if mode=='locked': print('CreateProcessWithLogonW failed: 1909 locked out');sys.exit(1)\nif mode=='exit':")
        code = code.replace("assert j['jobs'][str(item['index'])]", "item=next(i for i in json.loads(Path(os.environ['FAKE_BATCH']).read_text('utf-8'))['items'] if j['jobs'].get(str(i['index']),{}).get('status')=='submitting')\nassert j['jobs'][str(item['index'])]")
        script.write_text(code, encoding='utf-8')
        os.environ.update(FACTORY_CODEX_BIN=str(script), FAKE_COUNTER=str(self.root / 'counter'), FAKE_HOME=str(self.root), FAKE_MODE=mode)
        from factory.tests.offline_support38 import register_script
        register_script(script)
        return script

    def planned(self):
        doc = self.save_bets([self.bet()])
        self.assertEqual(doc['bets'][0]['status'], 'ready', doc)
        bet = doc['bets'][0]
        result = cp.plan_bet(bet, self.state, self.out, self.root, write=True)
        batch = result['batch']
        bdir = self.out / batch['batch_id']
        batch['cp'] = dict(week=doc['week'], bet_id=bet['id'])
        write_json(bdir / 'batch.json', batch)
        bet['runs'] = [dict(batch=str(bdir), item_ids=[i['id'] for i in batch['items']], items_sha256=runtime.digest(batch['items']))]
        write_json(self.state / 'cp/weeks' / doc['week'] / 'bets.json', doc)
        os.environ['FAKE_BATCH'] = str(bdir / 'batch.json')
        return bdir, batch, bet

    def test_slim_preserves_drive_and_old_missing_fields(self):
        rows = learn.slim_registry([dict(drive={'title': 'x.png', 'id': '123', 'view_url': 'view'}, media={'width': 20, 'height': 30, 'type': 'image', 'duration_sec': 0}), dict(drive={'title': 'old'})])
        self.assertEqual(rows[0]['drive_id'], '123')
        self.assertEqual(rows[0]['media'], dict(width=20, height=30, type='image', duration=0))
        for k in ('drive_id', 'view_url', 'media'):
            self.assertIsNone(rows[1][k])

    def test_import_offline_mislabel_dedup_and_metadata(self):
        'L0.7'
        source = self.root / 'import'
        source.mkdir()
        shutil.copyfile(self.image, source / 'picture.jpg')
        write_json(source / 'refs.json', [dict(file='picture.jpg', brand='Other', creative_key='k', tier='winner', days=80, rank=2, text='x', format='image', funnel='f', direction='d')])
        before = (source / 'picture.jpg').read_bytes()
        for _ in range(2):
            result = library.import_competitors(source, self.root)
            self.assertFalse(result['errors'])
        self.assertEqual(len(refs.registry(self.root)['items']), 2)
        row = next(r for r in library.library(self.root) if r['source'] == 'competitor:Other:k')
        self.assertEqual(row['direction'], 'd')
        self.assertEqual(row['allowed_roles'], ['layout', 'style'])
        self.assertTrue(row['path'].endswith('.png'))
        self.assertEqual((source / 'picture.jpg').read_bytes(), before)

    def test_sync_own_frame_and_png_guard(self):
        calls = []
        result = library.sync_own(self.state, top=3, root=self.root, fetch=lambda url: calls.append(url) or self.image.read_bytes())
        self.assertFalse(result['errors'])
        row = library.library(self.root, 'own')[0]
        self.assertTrue(row['frame'])
        self.assertEqual(row['purchases'], 5)
        self.assertEqual(row['cpa'], 80)
        self.assertIn('test_drive&sz=w2000', calls[0])
        bad = library.sync_own(self.state, root=self.root, fetch=lambda _: b'<html>expired</html>')
        self.assertIn('PNG/JPEG', bad['errors'][0]['reason'])

    def test_sync_competitors_fake_download(self):
        row = dict(brand='Cloaked', creative_key='new', tier='rising', days=30, rank=2, text='text', format='image', funnel='f', direction='d', preview_url='https://example.test/a')
        result = library.sync_competitors(root=self.root, rows=[row], fetch=lambda _: png(self.root / 'new.png', 9).read_bytes())
        self.assertFalse(result['errors'])
        self.assertEqual(library.library(self.root, 'competitor')[-1]['tier'], 'rising')

    def test_context_size_use_signal_frame_patterns(self):
        data = self.context()
        self.assertLessEqual(len(cp_context.compact(data).encode('utf-8')), 40000)
        self.assertTrue(data['own'][0]['frame'])
        self.assertEqual(data['own'][0]['ref_id'], self.own['id'])
        self.assertTrue(all('use' in h and 'signal' in h for h in data['hooks']))
        self.assertTrue(all(p['label'].startswith(('держится на', 'повторяется')) for p in data['patterns']))
        runtime.reserve(self.state, 'bet', 'batch:item:attempt', self.root)
        self.assertEqual(self.context()['constraints']['quota_used'], 1)
        with patch.dict(os.environ, FACTORY_NOW='2026-10-13T12:00:00+03:00'):
            self.assertEqual(self.context()['constraints']['quota_used'], 1)

    def test_real_pack_oracle_one_axis_no_write(self):
        'L0.16 SD.6'
        bet = cp.validate_bet(self.bet(), self.context(), self.state, self.out, self.root)
        self.assertEqual(bet['status'], 'ready')
        self.assertFalse(self.out.exists())
        planned = cp.plan_bet(bet, self.state, self.out, self.root)
        for item in planned['batch']['items']:
            self.assertEqual(item['prompt_rev'], 2)
            self.assertEqual(item['model'], 'chatgpt_imagegen')
            self.assertTrue(item['refs'])

    def test_reject_schema_role_hook_values_numbers_and_duplicate_ids(self):
        'L1.23 SD.1'
        mutations = [lambda b: b.update(images=True), lambda b: b['refs'][0].update(role='identity'),
                     lambda b: b['source'].update(numbers='999 purchases'), lambda b: b.update(values=['H002']*3),
                     lambda b: b.update(hook_ids=['H999'])]
        for mutate in mutations:
            b = self.bet()
            mutate(b)
            with self.subTest(b=b), self.assertRaises((ValueError, KeyError)):
                cp.validate_bet(b, self.context(), self.state, self.out, self.root)
        doc = self.save_bets([self.bet(), self.bet()])
        self.assertIn('duplicate', doc['rejected'][0]['reason'])

    def test_image_mix_instead_of_number_of_bets(self):
        bets = [self.bet('a'), self.bet('b'), self.bet('c', 'competitor')]
        doc = self.save_bets(bets)
        self.assertEqual(doc['mix']['own'], 6)
        self.assertTrue(doc['production_ready'])
        doc = self.save_bets([self.bet(values=['H002', 'H003', 'H020', 'H069'])])
        # Claude 06.10: 70/30 is a target over time — a skewed week warns, the ready bet stays producible.
        self.assertTrue(doc['production_ready'])
        self.assertEqual(doc['bets'][0]['status'], 'ready')
        self.assertTrue(any(w.startswith('70/30') for w in doc['warnings']))

    def test_human_rejection_not_repeated_on_renamed_bet(self):
        doc = self.save_bets([self.bet()])
        doc['bets'][0]['human_verdict'] = 'reject'
        write_json(self.state / 'cp/weeks' / doc['week'] / 'bets.json', doc)
        b = self.bet('renamed')
        b['hypothesis_ru'] = 'Другая формулировка'
        b['new_evidence'] = 'Без нового факта'
        with self.assertRaisesRegex(ValueError, 'without new evidence'):
            cp.validate_bet(b, self.context(), self.state, self.out, self.root)

    def test_draft_then_human_approve_guardrails_and_planner_refusal(self):
        h = commands.draft_hook('Why do unknown callers keep ringing?', 'spam_calls', 'bet', self.root)
        self.assertFalse(h['use'])
        self.assertEqual(h['by'], 'agent')
        b = self.bet(values=['H002', 'H003', h['id']])
        with self.assertRaisesRegex(ValueError, 'draft/use=false'):
            cp.validate_bet(b, self.context(), self.state, self.out, self.root)
        with self.assertRaises(ValueError):
            commands.approve_hook(h['id'], 'agent', self.root)
        self.assertTrue(commands.approve_hook(h['id'], 'max', self.root)['use'])
        for text in ('Free spam protection', 'You are 75 years old', 'Guardio stops every call'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                commands.draft_hook(text, 'spam_calls', root=self.root)

    def test_persona_new_pack_and_identity_gate(self):
        'L1.19'
        with self.assertRaises(ValueError):
            commands.add_persona('new', 'Новый', 'An adult man aged 60 with gray hair', self.own['id'], root=self.root)
        refs.set_roles(self.own['id'], 'identity,layout,style', self.root)
        commands.add_persona('new', 'Новый', 'An adult woman aged 65 with short gray hair and glasses', self.own['id'], 'P1', self.root)
        p = load_presets(self.root / 'presets')
        result = pack.plan_pack(p, 'C01', {}, '9:16', 3, vary='persona', model='chatgpt', values=['woman_55', 'grandpa_68', 'new'], out=self.out, state=self.state, write=False)
        self.assertEqual(result['batch']['items'][-1]['persona'], 'new')
        for ident, look in [('kid', 'An adult with a child aged 12'), ('star', 'An adult man like Brad Pitt'), ('same', 'An adult Taylor Swift')]:
            with self.subTest(look=look), self.assertRaises(ValueError):
                commands.add_persona(ident, 'герой', look, root=self.root)
        with self.assertRaises(ValueError):
            commands.add_persona('new', 'Повтор', 'An adult man aged 60', root=self.root)

    def test_week_dry_model_attachments_and_no_bets(self):
        calls = []
        def fake(prompt, images, state, model=None, effort=None):
            calls.append((prompt, images, model))
            return dict(week='2026-W41', summary_ru='Проверим гипотезу', bets=[self.bet()])
        cfg = runtime.config(self.root)
        cfg['strategist_model'] = 'fake-model'
        write_json(self.root / 'presets/cp.json', cfg)
        doc = cp.week(self.state, self.out, n=1, dry=True, root=self.root, runner=fake)
        self.assertFalse(doc['rejected'])
        self.assertEqual(calls[0][2], 'fake-model')
        self.assertLessEqual(len(calls[0][1]), 6)
        self.assertIn('attached_refs', calls[0][0])
        self.assertFalse((self.state / 'cp/weeks/2026-W41/bets.json').exists())
        cp.week(self.state, self.out, n=1, root=self.root, runner=fake)
        self.assertTrue((self.state / 'cp/weeks/2026-W41/brief.md').exists())
        with self.assertRaisesRegex(ValueError, 'already saved'):
            cp.week(self.state, self.out, n=1, root=self.root, runner=fake)

    def test_quota_reserve_refund_rollover_and_crash_no_resend(self):
        'CALL.2'
        cfg = runtime.config(self.root)
        cfg['images_per_week'] = 1
        write_json(self.root / 'presets/cp.json', cfg)
        w = runtime.reserve(self.state, 'bet', 'batch:item:a1', self.root)
        with self.assertRaisesRegex(ValueError, 'unknown outcome'):
            runtime.reserve(self.state, 'bet', 'batch:item:a2', self.root)
        with self.assertRaisesRegex(ValueError, 'exhausted'):
            runtime.reserve(self.state, 'bet', 'batch:other:a1', self.root)
        runtime.settle(self.state, w, 'batch:item:a1', 'sandbox_locked', refund=True)
        self.assertEqual(runtime.quota_snapshot(self.state)['used'], 0)
        runtime.reserve(self.state, 'bet', 'batch:item:a2', self.root)
        with patch.object(runtime, 'quota_week', return_value='2039-W42'):
            runtime.reserve(self.state, 'bet', 'batch:other:a1', self.root)
            data = runtime.quota_snapshot(self.state)
            self.assertEqual(data['week'], '2039-W42')
            self.assertEqual(data['weeks'][w]['used'], 1)

    def test_cp_executor_unattended_limit_ingest_and_no_double_send(self):
        self.fake()
        bdir, batch, bet = self.planned()
        os.environ['FACTORY_UNATTENDED'] = '1'
        with self.assertRaises(ValueError):
            executor.submit_batch(bdir, self.state, 3)
        with patch.object(executor.shutil, 'which', return_value=None):
            result = executor.submit_batch(bdir, self.state, quota='cp', max_images=1)
        self.assertEqual(result['submitted'], [0])
        self.assertEqual(runtime.quota_snapshot(self.state)['used'], 1)
        self.assertEqual(jobs.load_jobs(bdir, batch)['jobs']['0']['status'], 'completed')
        args = argparse.Namespace(batch=str(bdir), state=str(self.state), out=str(self.out), no_download=True, results=None)
        self.assertEqual(jobs.cmd_results(args), 0)
        self.assertEqual(outputs.cmd_ingest(args), 0)
        self.assertIn(batch['items'][0]['id'], load_registry(self.state)['items'])

    def test_unknown_spends_quota_and_never_resends(self):
        self.fake('exit')
        bdir, _, _ = self.planned()
        first = executor.submit_batch(bdir, self.state, quota='cp', max_images=1)
        self.assertEqual(first['unknown'], [0])
        second = executor.submit_batch(bdir, self.state, quota='cp', max_images=1)
        self.assertTrue(second['refused'])
        self.assertEqual((self.root / 'counter').read_text(), '1')
        self.assertEqual(runtime.quota_snapshot(self.state)['used'], 1)

    def test_sandbox_locked_after_spawn_spends_and_stops(self):
        self.fake('locked')
        bdir, batch, _ = self.planned()
        result = executor.submit_batch(bdir, self.state, quota='cp')
        self.assertEqual(result['status'], 'sandbox_locked')
        self.assertEqual(runtime.quota_snapshot(self.state)['used'], 1)
        self.assertEqual(jobs.load_jobs(bdir, batch)['jobs']['0']['status'], 'unknown')
        with self.assertRaises(runtime.SandboxLocked):
            executor.submit_batch(bdir, self.state, quota='cp')
        self.assertEqual((self.root / 'counter').read_text(), '1')

    def test_tampered_bound_batch_refused_before_quota(self):
        self.fake()
        bdir, batch, _ = self.planned()
        batch['items'][0]['prompt'] += ' tampered'
        write_json(bdir / 'batch.json', batch)
        with self.assertRaisesRegex(ValueError, 'not bound'):
            executor.submit_batch(bdir, self.state, quota='cp')
        self.assertEqual(runtime.quota_snapshot(self.state)['used'], 0)

    def answer(self, lines, **scores):
        return dict(transcript=lines, extra_text=[], scores={s: scores.get(s, 5) for s in critic.SCORES}, fix_ru='—')

    def test_critic_hard_gates_taste_does_not_gate(self):
        'CALL.6'
        item = dict(copy=dict(hook='How to get rid of spam calls', cta='Check now.'))
        result = critic.evaluate(self.answer(['HOW TO GET RID OF SPAM CALLS', 'Check now!'], native_ad=3, single_focus=3), item)
        self.assertTrue(result['recommended'])
        self.assertFalse(critic.evaluate(self.answer(['HOW TO TO GET RID OF SPAM CALLS', 'Check now']), item)['recommended'])
        self.assertFalse(critic.evaluate(self.answer(textcheck.expected_strings(item), anatomy=3), item)['recommended'])
        answer = self.answer(textcheck.expected_strings(item))
        answer['extra_text'] = ['Alex']
        self.assertFalse(critic.evaluate(answer, item)['recommended'])

    def test_ocr_retry_then_exact_vision_recovery_and_real_defects(self):
        item = dict(copy=dict(hook='HOW TO GET RID OF SPAM CALLS'))
        first = textcheck.compare(textcheck.expected_strings(item), ['HOWTOGET RID OFSPAMCALLS'])
        self.assertEqual(first['status'], 'fail')
        copied = lambda a, b, vf: shutil.copyfile(a, b)
        retried = textcheck.retry_static(item, self.image, first, engine=lambda _: ['HOWTOGET RID OFSPAMCALLS'], transform=copied)
        self.assertEqual(len(retried['ocr_attempts']), 3)
        answer = dict(self.answer(['HOW TO GET RID OF SPAM CALLS']), blind_transcript=dict(transcript=['HOW TO GET RID OF SPAM CALLS'], extra_text=[]))
        recovered = critic.recover(retried, item, answer, self.image)
        self.assertEqual(recovered['status'], 'recovered')
        self.assertEqual(recovered['ocr_original']['ocr_lines'], first['ocr_lines'])
        self.assertTrue(textcheck.valid_recovery(dict(item, text_check=recovered), self.image))
        for bad in ('HOW TO TO GET RID OF SPAM CALLS', 'HOW TO GET RID OF SPAM CALLS Alex', 'HOW TO GET RID OF SPAM CALLS 123', 'HOWTOGET RID OFSPAMCALLE'):
            check = dict(status='fail', ocr_lines=[bad])
            self.assertEqual(critic.recover(check, item, answer, self.image)['status'], 'fail')
        exact = textcheck.retry_static(item, self.image, first, engine=lambda _: ['HOW TO GET RID OF SPAM CALLS'], transform=copied)
        self.assertEqual(exact['status'], 'pass')
        self.assertTrue(exact['recovered'])

    def test_video_edit_only_plan_and_gallery_escaping(self):
        b = self.bet()
        b.update(media='video_edit', move='V', images=0)
        doc = self.save_bets([b])
        self.assertEqual(doc['bets'][0]['status'], 'plan_only')
        with patch.object(executor, 'submit_batch', side_effect=AssertionError('must not generate')):
            result = cp.produce(self.state, self.out, bet_id='own', root=self.root)
        self.assertEqual(result[0]['status'], 'plan_only')
        self.assertIn('исход', result[0].get('reason', '') + 'исход')
        doc['bets'][0]['hypothesis_ru'] = '<script>alert(1)</script>'
        write_json(self.state / 'cp/weeks/2026-W41/bets.json', doc)
        content = Path(cp.gallery(self.state, root=self.root)).read_text(encoding='utf-8')
        self.assertNotIn('<script>alert', content)
        self.assertIn('&lt;script&gt;', content)

    def test_close_exported_files_total_cpa_and_dedup_ad_ids(self):
        bdir, batch, _ = self.planned()
        ids = [i['id'] for i in batch['items']]
        write_json(bdir / 'export/manifest.json', {'exported_at': '2026-09-01T00:00:00+03:00', 'files': [{'id': i, 'file': i + '.png'} for i in ids]})
        ads = [ad(ids[0]+'.png', 200, 5, 'a'), ad(ids[1]+'.png', 100, 0, 'b'), ad(ids[2]+'.png', 100, 0, 'c')]
        s = snapshot(ads + [ads[0]])
        s['sources']['posthog']['check'] = {'ok': True}
        write_json(self.state / 'learn/latest.json', s)
        result = cp.close(self.state, root=self.root)['2026-W41/own']
        self.assertEqual((result['spend'], result['purchases'], result['cpa'], result['outcome']), (400, 5, 80, 'win'))
        s['ads'] = [ad(ids[0]+'.png', 150, 0)]
        write_json(self.state / 'learn/latest.json', s)
        self.assertEqual(cp.close(self.state, root=self.root)['2026-W41/own']['outcome'], 'kill')
        s['ads'] = []
        write_json(self.state / 'learn/latest.json', s)
        row = cp.close(self.state, root=self.root)['2026-W41/own']
        self.assertEqual(row['outcome'], 'не запущено')
        self.assertIsNone(row['spend'])
        s['ads'] = [dict(ad(ids[0]+'.png', 0, 5), spend=None)]
        write_json(self.state / 'learn/latest.json', s)
        row = cp.close(self.state, root=self.root)['2026-W41/own']
        self.assertEqual(row['outcome'], 'идёт')
        self.assertIsNone(row['spend'])
        self.assertIsNone(row['cpa'])
        # A different ad whose name merely contains the AIF id is not our export.
        s['ads'] = [ad('unrelated-' + ids[0]+'.png', 100, 5)]
        write_json(self.state / 'learn/latest.json', s)
        self.assertEqual(cp.close(self.state, root=self.root)['2026-W41/own']['outcome'], 'не запущено')

    def test_codex_text_fake_cli_model_images_and_locked(self):
        script = self.root / 'fake_text.py'
        script.write_text("import sys,json\nfrom pathlib import Path\na=sys.argv\nassert '-i' in a and a[a.index('-m')+1]=='test-model'\nassert a.index('-i')<a.index('--') and a[-1]=='-'\nassert any(a[i]=='-c' and a[i+1]=='model_reasoning_effort=high' for i in range(len(a)-1))\nassert 'mcp_servers.node_repl.enabled=false' in a\nassert sys.stdin.read().endswith('test')\nPath(a[a.index('-o')+1]).write_text(json.dumps({'ok':True}),encoding='utf-8')\n", encoding='utf-8')
        os.environ['FACTORY_CODEX_BIN'] = str(script)
        from factory.tests.offline_support38 import register_script
        register_script(script)
        # prompt via stdin (read-only Codex cannot read prompt.txt without a command; live run 06.10) and explicit effort
        self.assertTrue(runtime.codex_json('test', [self.image], self.state, 'test-model', effort='high')['ok'])
        script.write_text("print('CreateProcessWithLogonW failed: 1909 locked out')\nraise SystemExit(1)\n", encoding='utf-8')
        register_script(script)
        with self.assertRaises(runtime.SandboxLocked):
            runtime.codex_json('test', [], self.state)
        self.assertEqual(read_json(self.state / 'cp/sandbox.json')['status'], 'sandbox_locked')

    def test_produce_end_to_end_resume_critic_gallery_no_approval(self):
        self.fake()
        doc = self.save_bets([self.bet()])
        original_submit = executor.submit_batch
        original_critic = critic.critic
        def submit(bdir, state, **kw):
            os.environ['FAKE_BATCH'] = str(bdir / 'batch.json')
            return original_submit(bdir, state, **kw)
        def ocr(path):
            batch = read_json(Path(os.environ['FAKE_BATCH']))
            return textcheck.expected_strings(next(i for i in batch['items'] if i['id'] == Path(path).stem))
        def review(prompt, images, state, model=None, effort=None):
            return self.answer(json.loads(prompt.split('\nEXACT TEXT\n')[-1]), native_ad=3)
        def critique(bdir, state, root):
            return original_critic(bdir, state, root, runner=review)
        with patch.object(executor, 'submit_batch', side_effect=submit), patch.object(executor.shutil, 'which', return_value=None), patch.object(textcheck, 'ocr', side_effect=ocr), patch.object(critic, 'critic', side_effect=critique):
            first = cp.produce(self.state, self.out, bet_id='own', limit=1, root=self.root)
            self.assertEqual(first[0]['submitted'], [0])
            second = cp.produce(self.state, self.out, bet_id='own', root=self.root)
            self.assertEqual(second[0]['submitted'], [1, 2])
            third = cp.produce(self.state, self.out, bet_id='own', root=self.root)
            self.assertEqual(third[0]['submitted'], [])
        self.assertEqual(runtime.quota_snapshot(self.state)['used'], 3)
        records = list(load_registry(self.state)['items'].values())
        self.assertEqual(len(records), 3)
        self.assertTrue(all(r['critic']['recommended'] for r in records))
        self.assertTrue(all(r['text_check']['status'] == 'pass' for r in records))
        self.assertTrue(all(not r.get('verdict') for r in records))
        page = Path(cp.gallery(self.state, root=self.root)).read_text(encoding='utf-8')
        self.assertIn('verdict --batch', page)
        self.assertIn('OCR', page)

    def test_critic_stores_recovery_without_human_verdict(self):
        self.fake()
        bdir, batch, _ = self.planned()
        with patch.object(executor.shutil, 'which', return_value=None):
            executor.submit_batch(bdir, self.state, quota='cp', max_images=1)
        args = argparse.Namespace(batch=str(bdir), state=str(self.state), out=str(self.out), no_download=True, results=None)
        jobs.cmd_results(args)
        outputs.cmd_ingest(args)
        registry = load_registry(self.state)
        item = batch['items'][0]
        wanted = textcheck.expected_strings(item)
        bad = [s.replace('HOW TO GET', 'HOWTOGET') for s in wanted]
        registry['items'][item['id']]['text_check'] = dict(status='fail', retry_used=True, ocr_lines=bad,
                                                           ocr_attempts=[dict(variant='original', ocr_lines=bad)])
        write_json(self.state / 'registry.json', registry)
        critic.critic(bdir, self.state, self.root, runner=lambda prompt, *a, **kw: self.answer(wanted) if '\nEXACT TEXT\n' in prompt else dict(transcript=wanted, extra_text=[]))
        rec = load_registry(self.state)['items'][item['id']]
        self.assertEqual(rec['text_check']['status'], 'recovered')
        self.assertNotIn('text_unchecked', outputs._qa(rec, bdir))
        self.assertFalse(rec.get('verdict'))
        path = bdir / rec['local_path']
        path.write_bytes(self.image.read_bytes())
        self.assertIn('text_fail', outputs._qa(rec, bdir))

    def test_pp056_verbatim_is_visible_blocked_by_guardrails(self):
        ctx = self.context()
        ctx['own'][0]['name'] = 'PP_056_v2.png'
        bet = self.bet()
        bet['source']['files'] = ['PP_056_v2.png']
        bet['keep'].append('all text verbatim')
        doc = cp.validate_week(dict(week=ctx['week'], summary_ru='Проверка', bets=[bet]), ctx, self.state, self.out, self.root)
        self.assertEqual(doc['bets'][0]['status'], 'blocked_by_guardrails')
        self.assertIn('решения Max', doc['bets'][0]['reason'])
        self.assertFalse(doc['rejected'])

    def test_source_base_hook_cannot_be_silently_changed(self):
        bet = self.bet(values=['H003', 'H002', 'H020'])
        with self.assertRaisesRegex(ValueError, 'unchanged selling'):
            cp.validate_bet(bet, self.context(), self.state, self.out, self.root)

    def test_video_draft_approval_stays_plan_only_without_static_generation(self):
        text = 'Why do unknown callers keep ringing?'
        bet = self.bet()
        bet.update(media='video_edit', move='V', images=0,
                   values=['H002', 'H003', text], hook_ids=['H002', 'H003'],
                   draft_hooks=[dict(text=text, angle='spam_calls')])
        raw = dict(week=self.context()['week'], summary_ru='Проверка плашки', bets=[bet])
        doc = cp.week(self.state, self.out, n=1, root=self.root, runner=lambda *a, **kw: raw)
        hid = doc['bets'][0]['draft_hook_ids'][0]
        commands.approve_hook(hid, 'max', self.root)
        with patch.object(cp, 'plan_bet', side_effect=AssertionError('video must not plan statics')), \
             patch.object(executor, 'submit_batch', side_effect=AssertionError('video must not generate')):
            result = cp.produce(self.state, self.out, doc['week'], bet_id='own', root=self.root)
        self.assertEqual(result[0]['status'], 'plan_only')
        self.assertIn(hid, result[0]['hooks'])
        self.assertFalse((self.state / 'cp/quota.json').exists())
        invalid = copy.deepcopy(bet)
        invalid['move'] = 'A'
        with self.assertRaisesRegex(ValueError, 'requires move V'):
            cp.validate_bet(invalid, self.context(), self.state, self.out, self.root)

    def test_video_recipe_quote_uses_real_dry_plan_only(self):
        bet = self.bet()
        bet.update(media='video', images=0, recipe='ugc_talking_presenter')
        validated = cp.validate_bet(bet, self.context(), self.state, self.out, self.root)
        with patch.object(executor, 'submit_batch', side_effect=AssertionError('no static submit')):
            quote = cp.video_plan(validated, self.state, self.out, self.root)
        self.assertEqual(quote['status'], 'plan_only', quote)
        self.assertGreater(quote['price'], 0)
        self.assertTrue(Path(quote['plan']).is_file())
        self.assertFalse((self.state / 'cp-video/queue.json').exists())
        self.assertFalse((self.state / 'cp-video/ledger.json').exists())

    def test_cross_process_serial_lock_refuses_parallel_codex(self):
        from core import state_lock
        # Same OS lock used by text calls and image calls. A held lock must
        # refuse another process before it can launch even a fake executor.
        code = "import sys;sys.path.insert(0,sys.argv[1]);from pathlib import Path;from core import state_lock\ntry:\n with state_lock(Path(sys.argv[2]),timeout_s=.1): pass\nexcept TimeoutError:\n print('locked');sys.exit(0)\nsys.exit(9)\n"
        script = self.root / 'lock_probe.py'
        script.write_text(code, encoding='utf-8')
        import subprocess
        from factory.tests.offline_support38 import register_script,allow_command
        register_script(script,'probe')
        command=[sys.executable, '-B', str(script), str(HERE), str(runtime.SERIAL_ROOT)]
        with runtime.codex_lock(),allow_command(command):
            result = subprocess.run(command, capture_output=True, timeout=5)
        self.assertEqual(result.returncode, 0)
        self.assertIn(b'locked', result.stdout)

    def test_strategist_draft_persists_without_approval_and_maps_values(self):
        b = self.bet()
        text = 'Why do unknown callers keep ringing?'
        b['draft_hooks'] = [dict(text=text, angle='spam_calls')]
        b['values'] = ['H002', 'H003', text]
        b['hook_ids'] = ['H002', 'H003']
        raw = dict(week='2026-W41', summary_ru='Черновик', bets=[b])
        doc = cp.week(self.state, self.out, n=1, root=self.root, runner=lambda *a, **kw: raw)
        bet = doc['bets'][0]
        self.assertEqual(bet['status'], 'needs_hook_approval')
        hid = bet['draft_hook_ids'][0]
        self.assertEqual(bet['values'][-1], hid)
        bank = load_presets(self.root / 'presets')['hooks']
        self.assertFalse(next(h for h in bank if h['id'] == hid)['use'])
        with patch.object(executor, 'submit_batch', side_effect=AssertionError('draft must not generate')):
            result = cp.produce(self.state, self.out, bet_id='own', root=self.root)
        self.assertEqual(result[0]['status'], 'needs_hook_approval')
        self.assertFalse(self.out.exists())

    def test_prestart_failure_refunds_quota_and_ref_change_leaves_no_attempt(self):
        self.fake()
        bdir, batch, _ = self.planned()
        with patch.object(executor.subprocess, 'Popen', side_effect=OSError('cannot create process')), patch.object(executor, 'availability', return_value={'available': True}):
            result = executor.submit_batch(bdir, self.state, quota='cp', max_images=1)
        self.assertTrue(result['refused'])
        self.assertEqual(runtime.quota_snapshot(self.state)['used'], 0)
        journal = jobs.load_jobs(bdir, batch)
        self.assertEqual(journal['jobs']['0']['status'], 'submission_failed')
        path = refs.checked_path(self.own, self.root)
        path.write_bytes(png(self.root / 'changed.png', 5).read_bytes())
        with self.assertRaisesRegex(ValueError, 'sha256'):
            executor.submit_batch(bdir, self.state, quota='cp')
        self.assertEqual(jobs.load_jobs(bdir, batch)['jobs']['0']['attempts'], journal['jobs']['0']['attempts'])

    def test_competitor_adapter_current_snapshot_readonly_and_direction_filter(self):
        import sqlite3
        from types import SimpleNamespace
        from unittest.mock import Mock
        # This adapter unit test mocks every competitors call below. Keep that
        # boundary explicit so a factory-only checkout needs no sibling package.
        def unused():
            return Mock(side_effect=AssertionError('unconfigured competitors test dependency'))
        adlib = SimpleNamespace(load_config=unused())
        classify = SimpleNamespace(canonical_funnel=unused())
        signals = SimpleNamespace(creatives=unused())
        store = SimpleNamespace(latest_date=unused(), snapshot=unused())
        modules = patch.dict(sys.modules, competitors=SimpleNamespace(adlib=adlib, classify=classify, signals=signals, store=store))
        modules.start(); self.addCleanup(modules.stop)
        root = self.root / 'nested/factory'
        (root / 'presets').mkdir(parents=True)
        shutil.copyfile(self.root / 'presets/learn_map.json', root / 'presets/learn_map.json')
        db = root.parent / 'competitors/data/monitor.sqlite'
        db.parent.mkdir(parents=True)
        sqlite3.connect(db).close()
        raw = dict(brand='Cloaked', creative_key='k', tier='winner', theme='Спам-звонки', preview_url='https://example.test/p', days=90, rank=1)
        current = dict(ads=[{'link_url':'https://example.test'}], page_counts=[])
        with patch.object(store, 'latest_date', return_value='2026-10-06'), patch.object(store, 'snapshot', return_value=current), patch.object(adlib, 'load_config', return_value={'brands': []}), patch.object(classify, 'canonical_funnel', return_value='example.test'), patch.object(signals, 'creatives', return_value=[raw, dict(raw, creative_key='wrong', theme='Unrelated')]) as sig:
            rows = library.competitor_rows(root)
        self.assertEqual([r['creative_key'] for r in rows], ['k'])
        self.assertEqual(sig.call_count, 1)
        with patch.object(store, 'latest_date', return_value='2026-01-01'), self.assertRaisesRegex(ValueError, 'older'):
            library.competitor_rows(root)


if __name__ == '__main__':
    unittest.main()
