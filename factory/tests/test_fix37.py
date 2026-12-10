"""Regression coverage for BRIEF-37-fix; no live services or generation."""
import copy
import datetime as dt
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from factory.tests import test_brief37 as base

cp, runtime, commands = base.cp, base.runtime, base.commands
refs, pack, textcheck, critic = base.refs, base.pack, base.textcheck, base.critic
read_json, write_json = base.read_json, base.write_json


class Fix37Tests(unittest.TestCase):
    setUp = base.CPTests.setUp
    context = base.CPTests.context
    bet = base.CPTests.bet
    save_bets = base.CPTests.save_bets
    planned = base.CPTests.planned
    fake = base.CPTests.fake
    answer = base.CPTests.answer

    def test_a1_lock_signature_and_success_json(self):
        for text in ('LOCKED OUT OF YOUR OWN EMAIL?', '1909.5 purchases', 'error 1909'):
            self.assertFalse(runtime.sandbox_locked(text), text)
        self.assertTrue(runtime.sandbox_locked('CreateProcessWithLogonW failed: 1909'))
        script = self.root / 'text.py'
        script.write_text("import sys\nfrom pathlib import Path\nprint('1909.5 LOCKED OUT')\nPath(sys.argv[sys.argv.index('-o')+1]).write_text('{\"value\":1909.5}')\n", encoding='utf-8')
        with patch.dict(os.environ, FACTORY_CODEX_BIN=str(script)):
            from factory.tests.offline_support38 import register_script
            register_script(script)
            self.assertEqual(runtime.codex_json('test', [], self.state)['value'], 1909.5)

    def test_a1_image_result_wins_and_spawned_failure_spends(self):
        script = self.fake()
        script.write_text(script.read_text(encoding='utf-8') + "\nprint('LOCKED OUT OF YOUR OWN EMAIL? 1909.5')\n", encoding='utf-8')
        from factory.tests.offline_support38 import register_script
        register_script(script)
        bdir, batch, _ = self.planned()
        with patch.object(base.executor.shutil, 'which', return_value=None):
            result = base.executor.submit_batch(bdir, self.state, confirm_images=3)
        self.assertFalse(result['unknown'])
        self.assertTrue(all(r['status'] == 'completed' for r in base.jobs.load_jobs(bdir, batch)['jobs'].values()))

    def test_a1_spawned_lock_never_refunds(self):
        self.fake('locked')
        bdir, batch, _ = self.planned()
        result = base.executor.submit_batch(bdir, self.state, quota='cp', max_images=1)
        self.assertEqual(result['unknown'], [0])
        self.assertEqual(runtime.quota_snapshot(self.state)['used'], 1)
        self.assertEqual(base.jobs.load_jobs(bdir, batch)['jobs']['0']['status'], 'unknown')

    def test_a1_valid_png_survives_nonzero_exit_and_lock_text(self):
        script = self.fake()
        script.write_text(script.read_text(encoding='utf-8') + "\nprint('CreateProcessWithLogonW failed: 1909')\nraise SystemExit(1)\n", encoding='utf-8')
        from factory.tests.offline_support38 import register_script
        register_script(script)
        bdir, batch, _ = self.planned()
        with patch.object(base.executor.shutil, 'which', return_value=None):
            result = base.executor.submit_batch(bdir, self.state, quota='cp', max_images=1)
        self.assertFalse(result['unknown'])
        self.assertNotIn('status', result)
        self.assertEqual(base.jobs.load_jobs(bdir, batch)['jobs']['0']['status'], 'completed')

    def test_a1_valid_json_with_launch_signature_is_not_an_error(self):
        script = self.root / 'json.py'
        script.write_text("import sys\nfrom pathlib import Path\nprint('CreateProcessWithLogonW failed: 1909')\nPath(sys.argv[sys.argv.index('-o')+1]).write_text('{\"ok\":true}')\n", encoding='utf-8')
        with patch.dict(os.environ, FACTORY_CODEX_BIN=str(script)):
            from factory.tests.offline_support38 import register_script
            register_script(script)
            self.assertEqual(runtime.codex_json('test', [], self.state), {'ok': True})

    def test_a2_signature_and_meaningful_evidence(self):
        bet = self.bet()
        changed = copy.deepcopy(bet)
        changed.update(ratio='1:1', values=['H002', 'H020', 'H069'])
        self.assertEqual(cp.signature_of(bet), cp.signature_of(changed))
        changed['source']['refs'] *= 2
        changed['source']['files'] *= 2
        self.assertEqual(cp.signature_of(bet), cp.signature_of(changed))
        doc = self.save_bets([bet])
        doc['bets'][0]['human_verdict'] = 'reject'
        write_json(self.state / 'cp/weeks' / doc['week'] / 'bets.json', doc)
        ctx = self.context()
        ctx['own'][0]['spend'] += .01
        bet['new_evidence'] = 'Изменились факты'
        with self.assertRaisesRegex(ValueError, 'without new evidence'):
            cp.validate_bet(bet, ctx, self.state, self.out, self.root)
        ctx['own'][0]['purchases'] += 1
        bet['source']['numbers'] = 'CPA $80'
        self.assertEqual(cp.validate_bet(bet, ctx, self.state, self.out, self.root)['status'], 'ready')

    def test_a3_all_narrative_fields_and_summary(self):
        ctx = self.context()
        for key in ('hypothesis_ru', 'keep', 'next_if_win_ru', 'next_if_lose_ru', 'new_evidence'):
            bet = self.bet()
            bet[key] = ['79 покупок по $20'] if key == 'keep' else '79 покупок по $20'
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'numbers'):
                cp.validate_bet(bet, ctx, self.state, self.out, self.root)
        # Claude 06.10: an unsupported number in the summary marks the summary (fail closed on the text), it does not drop the bets.
        doc = cp.validate_week(dict(week=ctx['week'], summary_ru='$5000', bets=[self.bet()]), ctx, self.state, self.out, self.root)
        self.assertTrue(doc['summary_ru'].startswith('⚠'))
        self.assertTrue(any('summary_ru' in w for w in doc['warnings']))

    def test_a4_own_source_ref_and_hook_on_every_axis(self):
        ctx = self.context()
        bet = self.bet()
        bet['source']['refs'].append(self.comp['id'])
        bet['refs'] = [dict(id=self.comp['id'], role='layout')]
        with self.assertRaisesRegex(ValueError, 'own.*ref'):
            cp.validate_bet(bet, ctx, self.state, self.out, self.root)
        for axis in ('persona', 'scene', 'cta'):
            bet = self.bet()
            bet.update(vary=axis, hook_ids=['H003'], values=['x', 'y', 'z'])
            with self.subTest(axis=axis), self.assertRaisesRegex(ValueError, 'unchanged selling'):
                cp.validate_bet(bet, ctx, self.state, self.out, self.root)

    def test_a5_competitor_identity_and_unattributed_own_identity(self):
        for rid in (self.comp['id'], self.own['id']):
            data = refs.registry(self.root)
            row = next(r for r in data['items'] if r['id'] == rid)
            row['allowed_roles'].append('identity')
            if rid == self.comp['id']:
                row['roles_by'] = 'human'
            write_json(self.root / 'assets/refs/registry.json', data)
            with self.subTest(rid=rid), self.assertRaisesRegex(ValueError, 'identity'):
                refs.resolve([rid + ':identity'], root=self.root)
        refs.set_roles(self.own['id'], 'identity,layout', self.root)
        self.assertEqual(refs.resolve([self.own['id'] + ':identity'], root=self.root)[0]['role'], 'identity')

    def test_a6_unattended_human_gates(self):
        hook = commands.draft_hook('Why do unknown callers keep ringing?', 'spam_calls', root=self.root)
        with patch.dict(os.environ, FACTORY_UNATTENDED='1'):
            with self.assertRaisesRegex(ValueError, 'human|unattended'):
                commands.approve_hook(hook['id'], 'max', self.root)
            with self.assertRaisesRegex(ValueError, 'human|unattended'):
                refs.set_roles(self.own['id'], 'identity', self.root)
        self.assertFalse(next(h for h in base.load_presets(self.root / 'presets')['hooks'] if h['id'] == hook['id'])['use'])

    def test_a7_dossierless_persona_is_explicit_and_untagged_only(self):
        commands.add_persona('custom_adult', 'Герой', 'An adult man with glasses', root=self.root)
        p = base.load_presets(self.root / 'presets')
        tagged = next(h for h in p['hooks'] if h.get('personas'))
        self.assertFalse(base.F.persona_matches(p, tagged['text'], 'custom_adult'))
        untagged = next(h for h in p['hooks'] if not h.get('personas'))
        self.assertTrue(base.F.persona_matches(p, untagged['text'], 'custom_adult'))
        with self.assertRaises(SystemExit):
            pack.plan_pack(p, 'C01', {}, '9:16', 3, vary='persona', out=self.out, state=self.state, write=False)
        explicit = pack.plan_pack(p, 'C01', {}, '9:16', 3, vary='persona',
                                  values=['woman_55','grandpa_68','custom_adult'], out=self.out, state=self.state, write=False)
        self.assertEqual(explicit['batch']['items'][-1]['persona'], 'custom_adult')

    def close_fixture(self, spend=400, purchases=5, stale=False):
        bdir, batch, bet = self.planned()
        ids = [i['id'] for i in batch['items']]
        write_json(bdir / 'export/manifest.json', dict(exported_at='2026-10-04T12:00:00+03:00', files=[dict(id=i, file=i+'.png') for i in ids]))
        snap = base.snapshot([base.ad(ids[0]+'.png', spend, purchases, first='2026-10-04', last='2026-10-05')], date='2026-09-01' if stale else '2026-10-05')
        snap['sources']['posthog']['check'] = {'ok': True}
        write_json(self.state / 'learn/latest.json', snap)
        return bdir, ids, snap

    def test_a8_reused_base_and_preexport_spend_excluded(self):
        bdir, ids, snap = self.close_fixture()
        path = self.state / 'cp/weeks/2026-W41/bets.json'
        doc = read_json(path)
        doc['bets'][0]['runs'][0]['base_ref'] = ids[0]
        write_json(path, doc)
        result = cp.close(self.state, root=self.root)['2026-W41/own']
        self.assertIsNone(result['spend'])
        self.assertIn('база не учтена', result['scope_note'])
        snap['ads'] = [base.ad(ids[1]+'.png', 800, 10, first='2026-09-01', last='2026-10-05')]
        write_json(self.state / 'learn/latest.json', snap)
        result = cp.close(self.state, root=self.root)['2026-W41/own']
        self.assertNotIn(result['outcome'], ('win', 'kill'))
        self.assertIsNone(result['spend'])

    def test_a9_ocr_ambiguous_letters_and_symbols(self):
        for wanted, seen in [('THIS IS A CALL', 'THIS ISAA CALL'), ('SPAM CALLS', 'SPAM CALLE'), ('$80', '80'), ('80%', '80')]:
            with self.subTest(seen=seen):
                self.assertFalse(textcheck.recoverable_ocr([wanted], [seen]))
                self.assertFalse(textcheck.exact_text([wanted], [seen]))
        self.assertTrue(textcheck.recoverable_ocr(['HOW TO GET RID'], ['HOWTOGET RID']))

    def test_a9_blind_transcript_prompt(self):
        self.fake()
        bdir, batch, _ = self.planned()
        with patch.object(base.executor.shutil, 'which', return_value=None):
            base.executor.submit_batch(bdir, self.state, quota='cp', max_images=1)
        args = base.argparse.Namespace(batch=str(bdir), state=str(self.state), out=str(self.out), no_download=True, results=None)
        base.jobs.cmd_results(args)
        base.outputs.cmd_ingest(args)
        item = batch['items'][0]
        wanted = textcheck.expected_strings(item)
        registry = base.load_registry(self.state)
        registry['items'][item['id']]['text_check'] = dict(status='fail', retry_used=True, ocr_lines=[s.replace('HOW TO', 'HOWTO') for s in wanted])
        write_json(self.state / 'registry.json', registry)
        calls = []
        def runner(prompt, images, state, **kwargs):
            calls.append(prompt)
            if len(calls) == 1:
                for line in wanted:
                    self.assertNotIn(line, prompt)
                self.assertEqual(len(images), 1)
                return dict(transcript=wanted, extra_text=[])
            return self.answer(wanted)
        critic.critic(bdir, self.state, self.root, runner=runner)
        self.assertEqual(len(calls), 2)

    def test_a10_draft_excluded_even_with_include_losers(self):
        draft = commands.draft_hook('Why do unknown callers keep ringing?', 'spam_calls', root=self.root)
        p = base.load_presets(self.root / 'presets')
        self.assertNotIn(draft['id'], [h['id'] for h in base.F._hooks_for(p, 'spam_calls', True)])
        with patch.object(base.F, 'load_presets', return_value=p):
            code = base.F.main(['plan', '--hook-id', draft['id'], '--include-losers', '--angle', 'spam_calls',
                                '--format', 'character_text', '--persona', 'woman_55', '--n', '1',
                                '--out', str(self.out), '--state', str(self.state)])
        self.assertNotEqual(code, 0)
        self.assertFalse(self.out.exists())

    def test_a11_quota_shared_and_real_clock(self):
        runtime.reserve(self.state, 'bet', 'batch:item:a1', self.root)
        with patch.dict(os.environ, FACTORY_NOW='2039-01-01T00:00:00+03:00'):
            other = runtime.quota_snapshot(self.root / 'another-state')
            self.assertEqual(other['used'], 1)
            self.assertEqual(other['week'], runtime.iso_week(dt.datetime.now(dt.timezone.utc).isoformat()))

    def test_a12_pp056_drafts_checked_and_week_transaction(self):
        ctx = self.context()
        ctx['own'][0]['name'] = 'PP_056_v2.png'
        bet = self.bet()
        bet['source']['files'] = ['PP_056_v2.png']
        bet['keep'].append('verbatim text')
        bet['draft_hooks'] = [dict(text='Free spam protection', angle='spam_calls')]
        with self.assertRaises(ValueError):
            cp.validate_bet(bet, ctx, self.state, self.out, self.root)
        bet = self.bet()
        text = 'Why do unknown callers keep ringing?'
        bet.update(draft_hooks=[dict(text=text, angle='spam_calls')], values=['H002','H003',text], hook_ids=['H002','H003'])
        raw = dict(week='2026-W41', summary_ru='Черновик', bets=[bet])
        before = (self.root / 'presets/hooks.json').read_bytes()
        real_write = cp.write_json
        def interrupted(path, data):
            if Path(path).name == 'bets.json':
                raise OSError('simulated interrupted save')
            return real_write(path, data)
        with patch.object(cp, 'write_json', side_effect=interrupted), self.assertRaises(OSError):
            cp.week(self.state, self.out, n=1, root=self.root, runner=lambda *a, **k: raw)
        self.assertEqual((self.root / 'presets/hooks.json').read_bytes(), before)
        self.assertFalse((self.state / 'cp/weeks/2026-W41').exists())
        doc = cp.week(self.state, self.out, n=1, root=self.root, runner=lambda *a, **k: raw)
        self.assertTrue(doc['bets'][0]['draft_hook_ids'])

    def test_a13_normal_gen_and_studio_share_lock_and_cooldown(self):
        runtime.mark_locked(self.state)
        with patch.object(base.executor.subprocess, 'run', side_effect=AssertionError('must not probe')):
            self.assertEqual(base.executor.availability()['status'], 'sandbox_locked')
        with patch.object(base.executor, '_submit_batch', side_effect=AssertionError('must not submit')):
            with self.assertRaises(runtime.SandboxLocked):
                base.executor.submit_batch(self.out, self.root / 'other-state', confirm_images=1)
        # Studio uses this same executor entry point.
        with patch.object(runtime, 'check_sandbox'), patch.object(runtime, 'codex_lock') as lock, patch.object(base.executor, '_submit_batch', return_value={}) as send:
            base.executor.submit_batch(self.out, self.state, confirm_images=1)
            lock.assert_called_once()
            send.assert_called_once()

    def test_a14_paid_loser_and_stale_snapshot(self):
        self.close_fixture(spend=302, purchases=2)
        self.assertEqual(cp.close(self.state, root=self.root)['2026-W41/own']['outcome'], 'kill')
        snap = read_json(self.state / 'learn/latest.json')
        snap['date'] = '2026-09-01'
        write_json(self.state / 'learn/latest.json', snap)
        self.assertEqual(cp.close(self.state, root=self.root)['2026-W41/own']['outcome'], 'идёт')

    def test_a14_cpa_boundary_and_stale_win(self):
        _, _, snap = self.close_fixture(spend=300, purchases=2)
        self.assertEqual(cp.close(self.state, root=self.root)['2026-W41/own']['outcome'], 'идёт')
        snap['ads'][0].update(spend=400, purchases=5)
        snap['date'] = '2026-09-01'
        write_json(self.state / 'learn/latest.json', snap)
        result = cp.close(self.state, root=self.root)['2026-W41/own']
        self.assertEqual(result['cpa'], 80)
        self.assertEqual(result['outcome'], 'идёт')

    def test_a12_shared_draft_and_publish_failure_are_replayable(self):
        text = 'Why do unknown callers keep ringing?'
        commands.draft_hook(text, 'spam_calls', root=self.root)
        bets = [self.bet('one'), self.bet('two'), self.bet('comp', 'competitor')]
        for bet in bets:
            bet.update(draft_hooks=[dict(text=text, angle='spam_calls')], values=['H002','H003',text], hook_ids=['H002','H003'])
        raw = dict(week='2026-W41', summary_ru='Черновики', bets=bets)
        before = read_json(self.root / 'presets/hooks.json')
        with patch.object(Path, 'rename', side_effect=OSError('publish interrupted')), self.assertRaises(OSError):
            cp.week(self.state, self.out, n=3, root=self.root, runner=lambda *a, **k: raw)
        self.assertEqual(read_json(self.root / 'presets/hooks.json'), before)
        self.assertFalse((self.state / 'cp/weeks/2026-W41/bets.json').exists())
        doc = cp.week(self.state, self.out, n=3, root=self.root, runner=lambda *a, **k: raw)
        self.assertFalse(doc['rejected'])
        self.assertEqual(len({b['draft_hook_ids'][0] for b in doc['bets']}), 1)

    def test_a2_new_related_outcome_is_evidence_not_the_kill_itself(self):
        doc = self.save_bets([self.bet()])
        first = doc['bets'][0]
        first['human_verdict'] = 'reject'
        write_json(self.state / 'cp/weeks/2026-W41/bets.json', doc)
        bet = self.bet('retry')
        bet['new_evidence'] = 'Появился новый исход связанной ставки'
        with self.assertRaisesRegex(ValueError, 'without new evidence'):
            cp.validate_bet(bet, self.context(), self.state, self.out, self.root)
        second = copy.deepcopy(first)
        second.update(id='related', human_verdict=None, vary='scene')
        write_json(self.state / 'cp/weeks/2026-W40/bets.json', dict(week='2026-W40', bets=[second]))
        write_json(self.state / 'cp/outcomes.json', dict(bets={'2026-W40/related':dict(outcome='win', stale=False)}))
        self.assertEqual(cp.validate_bet(bet, self.context(), self.state, self.out, self.root)['status'], 'ready')

    def test_b_numeric_rounding_identifiers_hook_stats_and_move_b(self):
        ctx = self.context()
        ctx['hooks'].append(dict(id='H002', cpa=92.34, purchases=17))
        bet = self.bet()
        bet['hypothesis_ru'] = 'R156 H020 PP_036_v3.mp4: CPA $92.3, 17 покупок'
        cp.validate_bet(bet, ctx, self.state, self.out, self.root)
        bet = self.bet('comp', 'competitor')
        bet['source']['refs'].append(self.own['id'])
        bet['source']['files'] = ['PP_036_v3.mp4']
        cp.validate_bet(bet, ctx, self.state, self.out, self.root)
        cfg = runtime.config(self.root)
        self.assertEqual((cfg['strategist_effort'], cfg['critic_effort']), ('high','medium'))

    def test_b3_hook_cpa_context_is_cents_and_source_numbers_are_numeric(self):
        self.snap['ads'][0].update(spend=1000, purchases=7)
        write_json(self.state / 'learn/latest.json', self.snap)
        ctx = self.context()
        hook = next(h for h in ctx['hooks'] if h['id'] == 'H002')
        self.assertEqual(hook['cpa'], 142.86)
        bet = self.bet()
        bet['source']['numbers'] = 'R156 H020 PP_036_v3.mp4: 7 purchases, CPA $142.9, spend $1,000.00'
        self.assertEqual(cp.validate_bet(bet, ctx, self.state, self.out, self.root)['status'], 'ready')

    def test_c_carriers_are_real_menu_and_explicit_bad_id_has_hint(self):
        ctx = self.context()
        self.assertLessEqual(len(base.cp_context.compact(ctx).encode('utf-8')), 40000)
        carrier = next(c for c in ctx['carriers'] if c['id'] == 'C01')
        p = base.load_presets(self.root / 'presets')
        menu = pack.menu(p, 'C01', companions=False)[0]
        for axis in ('hook', 'persona', 'scene'):
            e = next(e for e in menu['elements'] if e['axis'] == axis)
            expected = [e['current']['id']] + [v['id'] for v in e['alternatives']]
            self.assertEqual(carrier['values'][axis], list(dict.fromkeys(expected)))
        bet = self.bet(values=carrier['values']['hook'][:3])
        cp.plan_bet(bet, self.state, self.out, self.root)
        for index in (0, -1):
            bad = copy.deepcopy(bet)
            bad['values'][index] = 'H999'
            with self.subTest(index=index), self.assertRaisesRegex(ValueError, 'allowed.*H'):
                cp.plan_bet(bad, self.state, self.out, self.root)


if __name__ == '__main__':
    unittest.main()
