# -*- coding: utf-8 -*-
"""BRIEF-21b: reusable bases, executable companion menus and button lists."""
import json
import os
import sys
from unittest.mock import patch

from factory.tests.test_pack_planning import PackBase, ROOT
from factory.tests.test_imagecheck import png
import concepts as C
import hf_cli as H
import jobs as J
import outputs as O
import pack as P
import static_exec as S
import textcheck as T
from production import visible_policy_version
from core import read_json, write_json, validate_batch
from prompt_builder import load_presets


class ReusableBaseTests(PackBase):
    def cli(self, *args):
        # These historical journal/cap tests exercise Higgsfield, not subscription quota.
        if args[0] == 'pack' and '--model' not in args:
            args = (*args, '--model', 'default')
        return super().cli(*args)

    def complete(self, bdir, batch):
        journal = J.load_jobs(bdir, batch)
        valid = {it['index'] for it in batch['items']}
        _, aid = J.register_attempt(journal, sorted(valid), J.evidence_map(batch, {}, None))
        rows = [dict(index=it['index'], job_id=f"{int(bdir.name.rsplit('-', 1)[1]):04x}{it['index']:04x}-0000-4000-8000-000000000000", status='completed',
                     url=f"https://example.test/{it['index']}.png") for it in batch['items']]
        self.assertEqual(J.merge_rows(journal, rows, valid, for_attempt=aid)['merged'], len(valid))
        J.save_jobs(bdir, journal, valid)
        self.assertEqual(self.cli('results', '--batch', str(bdir))[0], 0)
        with patch.object(O.urllib.request, 'urlretrieve', side_effect=lambda url, dest: dest.write_bytes(png(2, 2))), \
                patch.object(O, 'check_item', side_effect=lambda item, path: dict(
                    T.compare(T.expected_strings(item), T.expected_strings(item)),
                    engine='synthetic OCR fixture', visible_policy_version=visible_policy_version())):
            self.assertEqual(self.cli('ingest', '--batch', str(bdir))[0], 0)

    def test_planned_base_is_referenced_only_variations_paid_and_cap_uses_new_items(self):
        source_dir, source = self.plan('--vary', 'emotion')
        bdir, batch = self.plan('--mix', 'hook,scene,formula', '--max-credits', '6')
        self.assertEqual(batch['pack']['base_ref'], source['items'][0]['id'])
        self.assertEqual(batch['pack']['base_batch'], source_dir.name)
        self.assertEqual(batch['pack']['size'], 4)
        self.assertEqual(batch['est_credits'], 6)
        self.assertEqual(len(batch['items']), 3)
        validate_batch(batch)
        for item, axis in zip(batch['items'], ('hook', 'scene', 'formula')):
            self.assertEqual(item['base_ref'], source['items'][0]['id'])
            self.assertEqual(set(item['changed']), {axis})
            self.assertEqual(C.attribution_flags(source['items'][0], item), [])
        self.assertEqual(read_json(source_dir / 'batch.json'), source)
        data = P.album(bdir, self.state)
        self.assertEqual(data['blocked'][0]['caption_ru'], 'база (не готова)')
        self.assertEqual(data['blocked'][0]['id'], source['items'][0]['id'])

    def test_completed_base_first_in_album_and_verdict_binds_to_source(self):
        source_dir, source = self.plan('--vary', 'emotion')
        self.complete(source_dir, source)
        bdir, batch = self.plan('--mix', 'hook,scene,formula')
        self.complete(bdir, batch)
        data = P.album(bdir, self.state)
        self.assertEqual(data['batch_id'], batch['batch_id'])
        self.assertEqual(data['blocked'], [])
        self.assertEqual([row['id'] for row in data['items']],
                         [source['items'][0]['id']] + [it['id'] for it in batch['items']])
        base = data['items'][0]
        self.assertEqual(base['caption_ru'], 'база (уже есть)')
        self.assertEqual(base['path'], P.album(source_dir, self.state)['items'][0]['path'])
        iid = base['id']
        code, out, err = self.cli('verdict', '--batch', str(bdir), '--id', iid, '--v', 'approve')
        self.assertEqual(code, 0, out + err)
        verdict = read_json(source_dir / 'verdicts.json')['verdicts'][iid]
        self.assertEqual(verdict['job'], J.load_jobs(source_dir, source)['jobs']['0']['job_id'])
        self.assertFalse((bdir / 'verdicts.json').exists())

    def test_failed_base_warns_and_rebase_has_new_id_and_is_paid(self):
        source_dir, source = self.plan('--vary', 'emotion')
        iid = source['items'][0]['id']
        for issue in ('text_fail', 'image_error'):
            with self.subTest(issue=issue):
                record = {'risk_flags': [issue], 'text_check': {'status': 'fail' if issue == 'text_fail' else 'pass'}}
                write_json(self.state / 'registry.json', {'items': {iid: record}, 'next_concept': 1})
                code, out, err = self.cli('pack', '--concept', 'C01', '--mix', 'hook,scene,formula')
                self.assertEqual(code, 0, out + err)
                self.assertIn(issue, err)
                self.assertIn('--rebase', err)
                self.assertIn('база (уже есть)', out)
                # Use a separate output root per subtest to keep duplicate variation protection.
                self.out = self.root / issue
                self.out.mkdir()
                write_json(self.out / source_dir.name / 'batch.json', source)
        bdir, batch = self.plan('--mix', 'hook,scene,formula', '--rebase')
        self.assertEqual(len(batch['items']), 4)
        self.assertEqual(batch['est_credits'], 8)
        self.assertNotIn('base_ref', batch['pack'])
        base = batch['items'][0]
        self.assertNotEqual(base['id'], iid)
        self.assertTrue(base['reroll'])
        self.assertEqual(base['prompt'], source['items'][0]['prompt'])
        self.assertEqual(base['parent_id'], iid)
        self.assertTrue(all(it['base_ref'] == base['id'] for it in batch['items'][1:]))
        validate_batch(batch)

    def test_reused_base_preserves_stale_and_unsafe_path_blocks(self):
        source_dir, source = self.plan('--vary', 'emotion')
        self.complete(source_dir, source)
        bdir, batch = self.plan('--mix', 'hook,scene,formula')
        registry = read_json(self.state / 'registry.json')
        rec = registry['items'][source['items'][0]['id']]
        for field, value, reason in [('job_id', 'stale', 'conflicting sources'),
                                     ('local_path', '../../escape.png', 'no safe PNG')]:
            with self.subTest(field=field):
                original = rec[field]
                try:
                    rec[field] = value
                    write_json(self.state / 'registry.json', registry)
                    data = P.album(bdir, self.state)
                    self.assertIn(reason, data['blocked'][0]['blocked_reason'])
                    self.assertIsNone(data['blocked'][0]['path'])
                finally:
                    rec[field] = original

    def test_fake_executor_submits_three_variations_and_leaves_original_journal(self):
        source_dir, source = self.plan('--vary', 'emotion')
        self.complete(source_dir, source)
        before = (source_dir / 'jobs.json').read_bytes()
        bdir, batch = self.plan('--mix', 'hook,scene,formula')
        fake = self.root / 'fake'
        fake.mkdir()
        with patch.dict(os.environ, FAKE_HF_DIR=str(fake),
                        VIF_HF_CLI=json.dumps([sys.executable, str(ROOT / 'factory/tests/fake_higgsfield.py')])):
            report = S.submit_batch(bdir, self.state, 6, log=lambda _: None)
            self.assertEqual(report['submitted'], [0, 1, 2])
            self.assertEqual(H.wait_batch(bdir, self.state, timeout_s=5, interval_s=0, log=lambda _: None)['completed'], [0, 1, 2])
        calls = [json.loads(line) for line in (fake / 'calls.jsonl').read_text().splitlines()]
        self.assertEqual(sum(row['argv'][:2] == ['generate', 'create'] for row in calls), 3)
        self.assertEqual((source_dir / 'jobs.json').read_bytes(), before)
        self.assertNotIn(source['items'][0]['id'], [it['id'] for it in batch['items']])


class CompanionMenuTests(PackBase):
    def test_real_values_and_executable_companions_or_concrete_reasons(self):
        expected = {'text_density': {'hook', 'hook_sub', 'hook_sub_cta', 'explainer', 'story'},
                    'text_side': {'left', 'right', 'top', 'bottom'},
                    'framing': {'headshot', 'half_body', 'full_body'},
                    'vibe': set(P.LABELS['vibe'])}
        presets = load_presets()
        for cid in ('C01', 'C02', 'C10'):
            data, card, slot, _ = P.menu(presets, cid)
            base = slot[2]['effective_snapshot']
            for el in data['elements']:
                with self.subTest(concept=cid, axis=el['axis']):
                    if el['axis'] in expected:
                        values = {v['id'] for v in el['alternatives'] + el['refused']}
                        self.assertEqual(values | {el['current']['id']} - {None}, expected[el['axis']])
                    self.assertTrue(all(v['reason'] and v['reason'] != 'attribution_truth' for v in el['refused']))
                    for record in el['alternatives']:
                        with self.subTest(target=record['id']):
                            changed = C._slots(presets, card, base, 1, None, [base['ratio']], record['change'])[0]
                            item = P.planner().plan_items(presets, [changed], 1, 'AIF', False, None)[0]
                            self.assertEqual(C.conflict_flags(presets, item), [])
                            self.assertEqual(P.planner().lint_items([item], presets, False)[1], [])
                            diff = C.snapshot_diff(base, changed[2]['effective_snapshot'])
                            self.assertEqual(set(record['companion_changes']), set(diff) - {el['axis']})
                            target = record.get('text', record['id'])
                            self.assertEqual(changed[2]['effective_snapshot'][el['axis']], target)
            if cid == 'C01':
                archetype = next(e for e in data['elements'] if e['axis'] == 'archetype')
                expert = next(v for v in archetype['alternatives'] if v['id'] == 'expert')
                self.assertIn('emotion', expert['companion_changes'])

    def test_text_menu_prints_exact_changes_and_unavailable_reasons(self):
        code, out, err = self.cli('pack', 'options', 'C01', '--axis', 'archetype', '--all')
        self.assertEqual(code, 0, out + err)
        self.assertIn('expert: Эксперт — вместе с', out)
        self.assertIn('--change archetype=expert', out)
        self.assertIn('--change emotion=', out)
        self.assertIn('object: Предмет — недоступно:', out)
        self.assertNotIn('нет однофакторных альтернатив', out)

    def test_json_top_counts_axis_filter_and_all(self):
        for args in [(), ('--axis', 'hook'), ('--axis', 'hook', '--all')]:
            code, out, err = self.cli('pack', 'options', 'C01', '--json', *args)
            self.assertEqual(code, 0, err)
            data = json.loads(out)
            if args:
                self.assertEqual([el['axis'] for el in data['elements']], ['hook'])
            for el in data['elements']:
                self.assertLessEqual(len(el['top']), 5)
                self.assertEqual(el['top'], el['alternatives'][:5])
                self.assertEqual(el['more_count'], len(el['alternatives']) - len(el['top']))
            hook = next(el for el in data['elements'] if el['axis'] == 'hook')
            self.assertGreater(len(hook['alternatives']), 5)
        self.assertNotEqual(self.cli('pack', '--concept', 'C01', '--all')[0], 0)

    def test_hooks_use_actual_queue_priority_and_other_axes_prefer_single_factor(self):
        presets = load_presets()
        eligible = P.alternatives(presets, *P.base_slot(presets, 'C01'), 'hook')[0]
        promote = eligible[-1][0]['id']
        for hook in presets['hooks']:
            hook['signal'] = 'winner' if hook['id'] == promote else 'dossier'
        data, _, _, _ = P.menu(presets, 'C01')
        self.assertEqual(next(el for el in data['elements'] if el['axis'] == 'hook')['top'][0]['id'], promote)
        for el in data['elements']:
            if el['axis'] != 'hook':
                flags = [bool(v['companion_changes']) for v in el['alternatives']]
                self.assertEqual(flags, sorted(flags))
