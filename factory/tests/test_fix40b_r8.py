"""Fix-5: serialized snapshot contracts at the final subscription boundary."""
from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock, patch

from factory.tests.test_brief38 import Base
from factory.tests.test_imagecheck import png
from core import read_json
from prompt_builder import build_concept_prompt, load_presets
from executors import chatgpt_codex as E
import explore
import hf_cli as H
import physical_hook as P
import provider_request as G
import refs


class FixR8(Base):
    def saved(self, plan):
        saved = explore.save_plan(plan, self.out, self.state)
        bdir = self.out / saved['batch_id']
        batch, _ = H.load_gen_batch(bdir)
        return bdir, batch

    def fake_process(self):
        # A boundary double only: no generated image and no executable launch.
        return Mock(returncode=0, communicate=Mock(return_value=('', '')))

    def bad_copy(self, text):
        plan = self.plan(4, no_refs=True)
        item = plan['items'][0]
        item['effective_snapshot']['copy'] = deepcopy(item['copy'])
        self.assertIsNot(item['copy'], item['effective_snapshot']['copy'])
        item['effective_snapshot']['copy']['sub'] = text
        item['prompt'] = build_concept_prompt(load_presets(), item['effective_snapshot'])
        self.assertIn(text, item['prompt'])
        self.assertNotEqual(item['copy'], item['effective_snapshot']['copy'])
        bdir, batch = self.saved(plan)
        item = batch['items'][0]
        self.assertIsNot(item['copy'], item['effective_snapshot']['copy'])
        self.assertIn(text, item['prompt'])
        self.assertNotIn('request_review', item)
        return bdir, batch

    def test_snapshot_copy_mismatch_rejected_by_run_item_after_save(self):
        for text in ('Stops 99.9% of scam calls', 'Guaranteed to stop every call'):
            with self.subTest(text=text):
                bdir, batch = self.bad_copy(text)
                item = batch['items'][0]
                prepared = E.prepare_item(bdir, item)
                with patch.object(E.subprocess, 'Popen', return_value=self.fake_process()) as create:
                    with self.assertRaisesRegex(H.ArgError, 'final provider gate:.*snapshot copy mismatch'):
                        E.run_item(Path('fixture.exe'), bdir, item, 'a1', 5, prepared)
                    self.assertEqual(create.call_count, 0)

    def test_snapshot_copy_mismatch_rejected_by_full_submit_after_save(self):
        for text in ('Stops 99.9% of scam calls', 'Guaranteed to stop every call'):
            with self.subTest(text=text):
                bdir, batch = self.bad_copy(text)
                with patch.object(E, 'binary', return_value=Path('fixture.exe')), \
                     patch.object(E, 'availability', return_value={'available': True}), \
                     patch.object(E.subprocess, 'Popen', return_value=self.fake_process()) as create:
                    with self.assertRaisesRegex(H.ArgError, 'final provider gate:.*snapshot copy mismatch'):
                        E._submit_batch(bdir, self.state, len(batch['items']), None, 5, lambda *a: None, None, None)
                    self.assertEqual(create.call_count, 0)
                journal = read_json(bdir / 'jobs.json')
                self.assertFalse(any(row.get('attempts') for row in journal['jobs'].values()))

    def reference_plan(self):
        frame = self.root / 'lesson.png'
        other = self.root / 'layout.png'
        frame.write_bytes(png(9, 16))
        other.write_bytes(png(4, 5))
        face = refs.add(frame, ['style'], 'lesson:urok-1/face.png')
        layout = refs.add(other, ['style'], 'lesson:urok-1/layout.png')
        plan = self.plan(4, no_refs=True)
        item = next(it for it in plan['items'] if it.get('persona'))
        plan['items'] = [item]
        item['refs'] = refs.resolve([face['id'] + ':style', layout['id'] + ':style'])
        item['effective_snapshot']['refs'] = deepcopy(item['refs'])
        return plan

    def test_snapshot_refs_role_sha_order_rejected_by_run_item(self):
        with patch.object(refs, 'HERE', self.root):
            source = self.reference_plan()
            for change in ('role', 'sha256', 'order', 'missing'):
                with self.subTest(change=change):
                    plan = deepcopy(source)
                    item = plan['items'][0]
                    snapshot = item['effective_snapshot']
                    self.assertIsNot(item['refs'], snapshot['refs'])
                    if change == 'role':
                        snapshot['refs'][0]['role'] = 'identity'
                    elif change == 'sha256':
                        snapshot['refs'][0]['sha256'] = '0' * 64
                    elif change == 'order':
                        snapshot['refs'].reverse()
                    else:
                        snapshot['refs'] = []
                    item['prompt'] = build_concept_prompt(load_presets(), snapshot)
                    bdir, batch = self.saved(plan)
                    item = batch['items'][0]
                    self.assertNotEqual(item['refs'], item['effective_snapshot']['refs'])
                    self.assertNotIn('request_review', item)
                    prepared = E.prepare_item(bdir, item)
                    with patch.object(E.subprocess, 'Popen', return_value=self.fake_process()) as create:
                        with self.assertRaisesRegex(H.ArgError, 'final provider gate:.*snapshot refs mismatch'):
                            E.run_item(Path('fixture.exe'), bdir, item, 'a1', 5, prepared)
                        self.assertEqual(create.call_count, 0)

    def test_matching_snapshot_copy_and_refs_reach_run_item_transport(self):
        with patch.object(refs, 'HERE', self.root):
            plan = self.reference_plan()
            item = plan['items'][0]
            item['prompt'] = build_concept_prompt(load_presets(), item['effective_snapshot'])
            bdir, batch = self.saved(plan)
            item = batch['items'][0]
            self.assertTrue(G.static_prompt(item))
            prepared = E.prepare_item(bdir, item)
            with patch.object(E.subprocess, 'Popen', return_value=self.fake_process()) as create:
                E.run_item(Path('fixture.exe'), bdir, item, 'a1', 5, prepared)
                self.assertEqual(create.call_count, 1)

    def test_all_catalog_systems_reach_keyframe_with_bank_copy(self):
        for system in P.SYSTEMS:
            with self.subTest(system=system):
                angle = next(a for a, (_, _, systems) in P.TRIGGERS.items() if system in systems and P.bank(a))
                card = P.lock(angle, P.bank(angle)[0]['id'], system)
                self.assertEqual(card['grade'], 'GREEN')
                self.assertEqual(P.grade(card)['grade'], 'GREEN')
                prompt = P.image_prompt(card)
                self.assertIn(card['motion_contract']['vector'], prompt)
                saved = P.keyframe(card, self.out, self.state)
                bdir = self.out / saved['batch_id']
                batch, _ = H.load_gen_batch(bdir)
                item = batch['items'][0]
                self.assertEqual(item['prompt'], prompt)
                self.assertTrue(G.static_prompt(item))
                prepared = E.prepare_item(bdir, item)
                with patch.object(E.subprocess, 'Popen', return_value=self.fake_process()) as create:
                    E.run_item(Path('fixture.exe'), bdir, item, 'a1', 5, prepared)
                    self.assertEqual(create.call_count, 1)

    def test_catalog_vectors_with_second_action_or_negation_stay_red(self):
        for system in P.SYSTEMS:
            angle = next(a for a, (_, _, systems) in P.TRIGGERS.items() if system in systems and P.bank(a))
            card = P.lock(angle, P.bank(angle)[0]['id'], system)
            for suffix in (' then upward', ' and then diagonally left', ' without applying any downward force'):
                with self.subTest(system=system, suffix=suffix):
                    bad = deepcopy(card)
                    bad['motion_contract']['vector'] += suffix
                    self.assertEqual(P.grade(bad)['grade'], 'RED')
                    with self.assertRaisesRegex(ValueError, 'RED blocked'):
                        P.image_prompt(bad)
