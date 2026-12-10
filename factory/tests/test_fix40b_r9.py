"""Fix-6: r9 reproductions at the real planners and intercepted send boundaries."""
from copy import deepcopy
import json
from pathlib import Path
from unittest.mock import patch

from factory.tests.test_brief38 import Base
from factory.tests import test_fix40b_r7 as r7, test_fix40b_r8 as r8
from factory.tests.test_imagecheck import png
from core import read_json, write_json
from prompt_builder import build_concept_prompt, load_presets
from executors import chatgpt_codex as E
import hf_cli as H
import lesson_models as M
import physical_hook as P
import provider_request as G
import refs
import vif_ledger as L


class FixR9(Base):
    approved = r7.FixR7.approved
    vcli = r7.FixR7.vcli
    reviewed = r7.FixR7.reviewed
    saved = r8.FixR8.saved
    fake_process = r8.FixR8.fake_process

    def submit(self, plan):
        item = plan['items'][0]
        schema = dict(params=[dict(name=n) for n in ['prompt', *item['params'], *item['media']]])
        if not (self.state / 'ledger/ledger.json').exists():
            L.init(self.state, 100, 'fixture cap')
        response = json.dumps({'id': 'aaaaaaaa-0000-4000-8000-' + plan['batch_id'][-12:]})
        with patch.object(H, 'schema', return_value=schema), patch.object(H, 'quote', return_value=2), \
             patch.object(H, 'run_cli', return_value=(0, response, '')) as create:
            result = H.submit_batch(Path(plan['path']).parent, self.state, confirm_credits=2,
                                    note='Fixture explicit Max go for 2 credits', log=lambda *a: None)
            self.assertEqual(result['submitted'], [0])
            create.assert_called_once()
        return result

    def changed_copy(self, text, approval=False):
        plan = self.plan(4, no_refs=True)
        item = plan['items'][0]
        item['copy']['sub'] = text
        item['effective_snapshot']['copy'] = deepcopy(item['copy'])
        if approval:
            item['copy_approval'] = self.approval({'sub': text})
        item['prompt'] = build_concept_prompt(load_presets(), item['effective_snapshot'])
        bdir, batch = self.saved(plan)
        self.assertIsNot(batch['items'][0]['copy'], batch['items'][0]['effective_snapshot']['copy'])
        return bdir, batch

    def approval(self, copy):
        return dict(copy=deepcopy(copy), sha256=M.digest(copy), reviewer='max',
                    evidence='Fixture explicit Max approval of these exact words')

    def test_matching_unapproved_copies_block_direct_and_full_subscription(self):
        for text in ('No caller can bother you anymore.', 'Private information disappears from every database.'):
            for route in ('direct', 'full'):
                with self.subTest(text=text, route=route):
                    bdir, batch = self.changed_copy(text)
                    item = batch['items'][0]
                    with patch.object(E, 'binary', return_value=Path('fixture.exe')), \
                         patch.object(E, 'availability', return_value={'available': True}), \
                         patch.object(E.subprocess, 'Popen', return_value=self.fake_process()) as create:
                        with self.assertRaisesRegex((H.ArgError, ValueError), 'copy.*(?:bank|approv)'):
                            if route == 'direct':
                                prepared = E.prepare_item(bdir, item)
                                E.run_item(Path('fixture.exe'), bdir, item, 'a1', 5, prepared)
                            else:
                                E._submit_batch(bdir, self.state, 4, None, 5, lambda *a: None, None, None)
                        self.assertEqual(create.call_count, 0)
                    if route == 'full':
                        journal = read_json(bdir / 'jobs.json')
                        self.assertFalse(any(r.get('attempts') for r in journal['jobs'].values()))

    def test_exact_max_copy_approval_reaches_subscription(self):
        bdir, batch = self.changed_copy('Enjoy quiet mornings again.', approval=True)
        item = batch['items'][0]
        self.assertTrue(G.static_prompt(item))
        prepared = E.prepare_item(bdir, item)
        with patch.object(E.subprocess, 'Popen', return_value=self.fake_process()) as create:
            E.run_item(Path('fixture.exe'), bdir, item, 'a1', 5, prepared)
            self.assertEqual(create.call_count, 1)

    def test_formula_pack_copy_is_recompiled_from_presets(self):
        import pack
        from copy_bank import allowed_copy, copy_strings
        plan = pack.plan_pack(load_presets(), 'C01', {}, '9:16', 3, vary='hook',
                              values=['H002', 'H003', 'H020'], model='chatgpt',
                              out=self.out, state=self.state, write=False)
        for item in plan['batch']['items']:
            with self.subTest(hook=item['hook_id']):
                self.assertTrue(item['effective_snapshot']['_static_formula'])
                self.assertLessEqual(copy_strings(item['copy']), allowed_copy(item))
                self.assertTrue(G.static_prompt(item))
                for field in ('hook', 'sub', 'cta', 'story', 'labels'):
                    bad = deepcopy(item)
                    bad['copy'][field] = 'No caller can bother you anymore.'
                    bad['effective_snapshot']['copy'] = deepcopy(bad['copy'])
                    with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'copy.*bank'):
                        allowed_copy(bad)

    def model_spec(self):
        copy = dict(hook=load_presets()['hooks'][0]['text'], sub='Enjoy quiet mornings again.')
        return dict(model='nano_banana_pro', copy=copy, copy_approval=self.approval(copy),
                    prompt='A calm morning photograph.\nPrint exactly: '+json.dumps(copy['hook'])+
                    '\nPrint exactly: '+json.dumps(copy['sub']))

    def test_model_plan_exact_copy_approval_and_review_reach_create(self):
        spec = self.model_spec()
        file = self.root / 'model.json'
        write_json(file, spec)
        code, out, err = self.vcli('model-plan', '--file', str(file))
        self.assertEqual(code, 0, err)
        spec['request_review'] = self.reviewed(json.loads(out))
        write_json(file, spec)
        code, out, err = self.vcli('model-plan', '--file', str(file))
        self.assertEqual(code, 0, err)
        result = self.submit(json.loads(out))
        self.assertEqual(result['submitted'], [0])

    def test_copy_approval_is_exact_at_planning_and_final_gate(self):
        good = self.model_spec()
        first = M.plan(good, self.out, self.state)
        good['request_review'] = self.reviewed(first)
        for change in ('absent', 'sha', 'text', 'reviewer', 'missing_reviewer', 'evidence', 'extra_copy'):
            with self.subTest(change=change):
                bad = deepcopy(good)
                if change == 'absent':
                    bad.pop('copy_approval')
                elif change == 'sha':
                    bad['copy_approval']['sha256'] = '0' * 64
                elif change == 'text':
                    bad['copy_approval'] = self.approval({'sub': 'A different line.'})
                elif change == 'reviewer':
                    bad['copy_approval']['reviewer'] = 'agent'
                elif change == 'missing_reviewer':
                    bad['copy_approval'].pop('reviewer')
                elif change == 'evidence':
                    bad['copy_approval']['evidence'] = ' '
                else:
                    bad['copy']['cta'] = 'A different line.'
                with self.assertRaises((ValueError, H.ArgError)):
                    M.plan(bad, self.out, self.state)
                item = deepcopy(first['items'][0])
                item.update(copy=bad['copy'], copy_approval=bad.get('copy_approval'), request_review=good['request_review'])
                payload = G.planned_payload(item, first, Path(first['path']).parent)
                with self.assertRaises((ValueError, H.ArgError)):
                    G.check_text(item['model'], payload, item)

    def test_image_edit_style_cli_roles_reach_create_and_reject_identity(self):
        _, _, source = self.approved()
        style = self.root / 'lesson-style.png'
        style.write_bytes(png(4, 5))
        with patch.object(refs, 'HERE', self.root):
            refs.add(style, ['style'], 'lesson:urok-1/style.png')
            args = ['image-edit', '--from', source['id'], '--model', 'nano_banana_2',
                    '--instruction', 'Adjust the palette', '--style-file', str(style),
                    '--source-out', str(self.out), '--source-state', str(self.state)]
            code, out, err = self.vcli(*args)
            self.assertEqual(code, 0, err)
            review = self.reviewed(json.loads(out))
            self.assertEqual(review['reference_roles'], {'Image1': 'identity', 'Image2': 'style'})
            file = self.root / 'review.json'
            write_json(file, review)
            code, out, err = self.vcli(*args, '--request-review', str(file))
            self.assertEqual(code, 0, err)
            plan = json.loads(out)
            result = self.submit(plan)
            self.assertEqual(result['submitted'], [0])
            item = deepcopy(plan['items'][0])
            payload = G.planned_payload(item, plan, Path(plan['path']).parent)
            for origin in ('lesson:urok-1/style.png', 'competitor:fixture'):
                with self.subTest(origin=origin), patch.object(refs, 'registry', return_value={
                        'items': [dict(sha256=M.sha(style), source=origin)]}):
                    bad = deepcopy(item)
                    bad['reference_roles']['Image2'] = 'identity'
                    with self.assertRaisesRegex(ValueError, 'identity forbidden'):
                        G.media_check(payload, bad, plan, Path(plan['path']).parent)
            for roles in ({'Image1': 'style', 'Image2': 'identity'}, {'Image1': 'identity'}):
                bad = deepcopy(review)
                bad['reference_roles'] = roles
                write_json(file, bad)
                code, _, _ = self.vcli(*args, '--request-review', str(file))
                self.assertEqual(code, 3)

    def test_all_physical_keyframe_models_and_mechanisms_reach_create(self):
        for system in P.SYSTEMS:
            angle = next(a for a, (_, _, systems) in P.TRIGGERS.items() if system in systems and P.bank(a))
            card = P.lock(angle, P.bank(angle)[0]['id'], system)
            self.assertEqual(card['grade'], 'GREEN')
            for model in ('nano_banana_2', 'nano_banana_pro', 'gpt_image_2'):
                with self.subTest(system=system, model=model):
                    file = self.root / 'card.json'
                    write_json(file, card)
                    code, out, err = self.vcli('physical-hook', 'keyframe', '--file', str(file), '--model', model)
                    self.assertEqual(code, 0, err)
                    plan = json.loads(out)
                    self.assertEqual(plan['items'][0]['prompt'], P.image_prompt(card))
                    self.assertFalse(plan['request_review_required'])
                    result = self.submit(plan)
                    self.assertEqual(result['submitted'], [0])

    def test_physical_extraction_stays_within_sections_and_contract_rejects_free_prose(self):
        card = P.lock('spam_calls', P.bank('spam_calls')[0]['id'], 'paper_press')
        self.assertEqual(M.visible_strings(P.image_prompt(card)), [card['hook']])
        for text in ('Write Unapproved line on the sign.', 'Print exactly:\nUnapproved line.'):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    M.plan(dict(model='nano_banana_pro', prompt=text, copy={'hook': card['hook']}), self.out, self.state)
        file = self.root / 'card.json'
        write_json(file, card)
        code, out, err = self.vcli('physical-hook', 'keyframe', '--file', str(file), '--model', 'nano_banana_pro')
        self.assertEqual(code, 0, err)
        plan = json.loads(out)
        for change in ('prompt', 'card', 'copy'):
            item = deepcopy(plan['items'][0])
            if change == 'prompt':
                item['prompt'] += '\nPaint an unapproved promise on the object.'
            elif change == 'card':
                item['keyframe_card']['camera'] += '. Paint an unapproved promise'
                item['prompt'] = P.image_prompt(item['keyframe_card'])
            else:
                item['copy']['sub'] = 'Enjoy quiet mornings again.'
            with self.subTest(change=change), self.assertRaises((ValueError, H.ArgError)):
                G.check_text(item['model'], G.planned_payload(item, plan, Path(plan['path']).parent), item)
