"""Fix2 regressions: synthetic OCR and offline executors; no paid calls."""
import argparse
import contextlib
import copy
import io
import json
import subprocess
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from factory.tests import test_brief36 as B

PR, core, E = B.PR, B.core, B.E


class Fix2Tests(unittest.TestCase):
    setUp = B.Brief36.setUp
    item = B.Brief36.item
    ref = B.Brief36.ref
    prepare_executor = B.Brief36.prepare_executor

    def test_failed_qa_without_ocr_stays_failed(self):
        for status in ('FAIL', 'fail'):
            result = PR.text_qa_policy({}, {'status': status, 'issues': ['bad copy']}, require_evidence=True)
            self.assertEqual(result['status'], status)
            self.assertEqual(result['issues'], ['bad copy'])
        for status in ('PASS', 'pass'):
            self.assertEqual(PR.text_qa_policy({}, {'status': status}, require_evidence=True)['status'], 'UNVERIFIED')
        for status in ('UNVERIFIED', 'unavailable'):
            self.assertEqual(PR.text_qa_policy({}, {'status': status}, require_evidence=True)['status'], status)

    def test_prototype_export_refuses_saved_fail_without_ocr(self):
        import anim
        from anim_compile import Refusal, digest, file_hash
        # Only the export gate is under test; Chromium is an explicit fixture boundary.
        with patch('anim_render.preflight',return_value=[]):
            spec = anim.plan('C02', mode='test', size=1)[0]
        spec['id'] = 'AIF_001_v1_9x16'
        batch = self.root / 'anim'
        batch.mkdir()
        media = batch / (spec['id'] + '.mp4')
        media.write_bytes(b'synthetic video; never decoded')
        checks = {k: {'status': 'PASS'} for k in ('technical', 'audio', 'layout', 'copy', 'text', 'rights')}
        checks.update(spec_sha256=digest(spec), media_sha256=file_hash(media))
        checks['text'] = {'status': 'FAIL', 'issues': ['wrong copy']}
        core.write_json(batch / 'qa.json', {spec['id']: checks})
        with patch.object(anim, 'load_pack', return_value={'batch_id': 'test', 'specs': [spec]}), \
                patch('anim_music.export_gate'):
            with self.assertRaisesRegex(Refusal, 'qa_export_gate'):
                anim.export_pack(batch, prototype=True)
        self.assertFalse((batch / 'export-prototype').exists())

    def test_windows_ocr_spellings_and_hyphenated_lines(self):
        for phrase, lines in (
                ('ai-generated', ['Al-generated']), ('ai-generated', ['AIGenerated']),
                ('ai-generated', ['AlGenerated']), ('illustrative example', ['lllustrative example']),
                ('dramatization', ['Dramat-', 'ization']), ('simulated', ['Simu-', 'lated']),
                ('illustrative example', ['Illustratve examp1e']), ('actor portrayal', ['Act0r portrayaI'])):
            with self.subTest(lines=lines):
                self.assertIn(phrase, PR.forbidden_text({}, self.p['guardrails'], {'ocr_lines': lines}))

    def test_live_hooks_have_no_false_positives(self):
        hooks = [h['text'] for h in self.p['hooks'] if h.get('use')]
        self.assertGreaterEqual(len(hooks), 10)
        for hook in hooks:
            with self.subTest(hook=hook):
                self.assertEqual(PR.forbidden_text({}, self.p['guardrails'], hook, {'ocr_lines': hook.split()}), [])

    def test_two_column_ocr_searches_only_leftover_tokens(self):
        copy_text = dict(hook='HOW TO GET RID OF SPAM CALLS', sub='We send removal requests for you.', cta='Check your email free')
        item = {'copy': copy_text}
        for a, b, phrase in [('paid', 'plan', 'paid plan'), ('lllustrative', 'example', 'illustrative example')]:
            lines = [copy_text['hook'], a, copy_text['sub'], b, copy_text['cta']]
            self.assertIn(phrase, PR.forbidden_text(item, self.p['guardrails'], {'ocr_lines': lines}))
        # Unrelated extra words must not be dropped to manufacture a phrase.
        self.assertEqual(PR.forbidden_text(item, self.p['guardrails'], {'ocr_lines': ['paid', 'ordinary notice', 'plan']}), [])

    def test_ocr_frames_and_copy_fields_remain_separate(self):
        samples = [{'ocr_lines': ['paid']}, {'ocr_lines': ['plan']}]
        self.assertEqual(PR.forbidden_text({}, self.p['guardrails'], samples, {'hook': 'paid', 'cta': 'plan'}), [])
        self.assertEqual(PR.forbidden_text({}, self.p['guardrails'], [{'ocr_lines': ['Simu-']}, {'ocr_lines': ['lated']}]), [])

    def test_two_column_video_uses_each_frames_expected_copy(self):
        checked = {'samples': [{'expected': 'We send removal requests for you.',
                                'attempts': [{'ocr_lines': ['paid', 'We send removal requests for you.', 'plan']}]}]}
        self.assertIn('paid plan', PR.forbidden_text({}, self.p['guardrails'], checked))

    def test_allow_still_explicitly_bypasses_disclosure_gate(self):
        self.assertEqual(PR.forbidden_text({'disclosure': 'allow'}, self.p['guardrails'], {'ocr_lines': ['AlGenerated', 'paid', 'plan']}), [])

    def legacy_items(self):
        return core.read_json(B.HERE / 'tests/fixtures/brief36_legacy_items.json')

    def test_fieldless_legacy_items_refused_before_either_executor(self):
        import static_exec as S
        expected = {'C02', 'C03', 'C05', 'C08', 'C09', 'C10', 'C11', 'C12', 'C13', 'C14', 'C15', 'C16', 'C22'}
        seen = set()
        for parent in self.legacy_items():
            if parent['concept_ref'] not in expected:
                continue
            seen.add(parent['concept_ref'])
            for route in ('chatgpt', 'higgsfield'):
                with self.subTest(concept=parent['concept_ref'], route=route):
                    item = copy.deepcopy(parent)
                    item.update(model='chatgpt_imagegen' if route == 'chatgpt' else 'gpt_image_2_5', est_credits=0 if route == 'chatgpt' else 1)
                    batch = dict(batch_id='legacy', created=core.now_iso(), items=[item], est_credits=item['est_credits'])
                    bdir = self.root / (parent['concept_ref'] + route)
                    core.write_json(bdir / 'batch.json', batch)
                    with patch.object(E, 'binary', side_effect=AssertionError('executor reached')), \
                            patch.object(S.H, 'recover_batch', side_effect=AssertionError('external recovery reached')):
                        with self.assertRaisesRegex(B.F.GuardrailError, r'forbidden_text.*--prompt-rev 2.*--disclosure allow'):
                            if route == 'chatgpt': E.submit_batch(bdir, self.root / 'state', 1)
                            else: S.submit_batch(bdir, self.root / 'state', 1)
                    self.assertFalse((bdir / 'jobs.json').exists())
                    self.assertFalse((bdir / 'chatgpt').exists())
        self.assertEqual(seen, expected)

    def test_gen_gate_precedes_dispatch(self):
        import static_exec as S
        item = next(i for i in self.legacy_items() if i['concept_ref'] == 'C02')
        item.update(model='chatgpt_imagegen', est_credits=0)
        bdir = self.root / 'batch'
        core.write_json(bdir / 'batch.json', dict(batch_id='old', created=core.now_iso(), items=[item], est_credits=0))
        args = argparse.Namespace(batch=str(bdir), state=str(self.root / 'state'), timeout=1, interval=0, confirm_images=1, confirm_credits=None)
        with patch.object(E, 'submit_batch', side_effect=AssertionError('dispatch reached')), contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(S.cmd_gen(args), core.EXIT_GUARDRAIL)
        self.assertIn('--prompt-rev 2', err.getvalue())

    def test_legacy_followups_accept_explicit_rev2_or_allow(self):
        for parent in self.legacy_items():
            for controls in ({'prompt_rev': 2}, {'disclosure': 'allow'}):
                with self.subTest(concept=parent['concept_ref'], controls=controls):
                    p = PR.configure(self.p, parent=parent, **controls)
                    cid, changes, _ = B.P.resolved_controls(p, parent, {})
                    with contextlib.redirect_stderr(io.StringIO()):
                        _, slot = B.P.base_slot(p, cid, changes, [parent['ratio']])
                        item = B.F.plan_items(p, [slot], 1, 'AIF', False, 'chatgpt')[0]
                    PR.check_submission([item], p['guardrails'])

    def test_custom_out_scans_existing_factory_plans_without_allocator_file(self):
        core.write_json(self.root / 'out/old/batch.json', {'items': [{'id': 'AIF_081_v1_1x1'}]})
        self.assertEqual(core.next_creative_number(self.root / 'probe-anim/x'), 82)

    def test_default_numbering_state_is_factory_not_out_parent(self):
        out = self.root / 'probe-anim/x'
        with patch.object(core, 'HERE', self.root):
            self.assertEqual(core.numbering_state(out), self.root / 'state')
            self.assertEqual(core.numbering_state(out, self.root / 'state-vif/static'), self.root / 'state')
            private = self.root / 'custom-state'
            self.assertEqual(core.numbering_state(out, private), private)

    def test_anim_custom_out_reads_factory_registry_and_reserves(self):
        import anim
        core.write_json(self.root / 'state/registry.json', {'items': {'AIF_041_v1_9x16': {}}, 'next_concept': 42})
        with patch.object(core, 'HERE', self.root), patch.object(anim, 'HERE', self.root), \
                patch('anim_render.preflight', return_value={}):
            ids = []
            for folder in ('probe-anim/x', 'another/y'):
                batch = anim.save_pack(anim.plan('C02', mode='test', size=1), self.root / folder)
                ids.append(core.read_json(batch / 'pack.json')['specs'][0]['id'])
        self.assertEqual([int(i.split('_')[1]) for i in ids], [42, 43])
        self.assertEqual(core.read_json(self.root / 'state/numbering.json')['next']['AIF'], 44)

    def test_post_spawn_permission_error_is_unknown_and_never_retried(self):
        bdir, _ = self.prepare_executor()
        process = MagicMock()
        process.__enter__.return_value = process
        process.communicate.side_effect = PermissionError('TerminateProcess denied')
        with patch.object(E, 'availability', return_value={'available': True}), \
                patch.object(E.subprocess, 'Popen', return_value=process) as spawn:
            report = E.submit_batch(bdir, self.root / 'state', 1, log=lambda _: None)
            again = E.submit_batch(bdir, self.root / 'state', 1, log=lambda _: None)
        rec = core.read_json(bdir / 'jobs.json')['jobs']['0']
        self.assertEqual(rec['status'], 'unknown')
        self.assertEqual(report['unknown'], [0])
        self.assertTrue(again['refused'])
        self.assertEqual(len(rec['attempts']), 1)
        self.assertEqual(spawn.call_count, 1)

    def test_timeout_termination_failure_is_unknown(self):
        bdir, _ = self.prepare_executor()
        process = MagicMock()
        process.__enter__.return_value = process
        process.communicate.side_effect = subprocess.TimeoutExpired('codex', 1)
        process.kill.side_effect = PermissionError('TerminateProcess denied')
        with patch.object(E, 'availability', return_value={'available': True}), patch.object(E.subprocess, 'Popen', return_value=process):
            report = E.submit_batch(bdir, self.root / 'state', 1, log=lambda _: None)
        self.assertEqual(report['unknown'], [0])
        self.assertEqual(core.read_json(bdir / 'jobs.json')['jobs']['0']['attempts'][0]['outcome'], 'unknown')

    def test_before_after_content_labels_survive_omit(self):
        labels = ['BEFORE', 'AFTER', 'Removal requested']
        self.assertEqual(self.p['formats']['before_after']['fixed_labels'], labels)
        self.assertEqual(self.p['formats']['before_after']['disclosure_fixed_labels'], ['Illustrative example'])
        combo = ('spam_calls', 'before_after', None, 'screenshot_ui', 'HOW TO GET RID OF SPAM CALLS')
        item = B.F.plan_items(PR.configure(self.p), [(combo, '1:1')], 1, 'AIF', False, 'chatgpt')[0]
        self.assertEqual(item['copy']['labels'], labels)
        self.assertEqual(PR.forbidden_text(item, self.p['guardrails'], item['copy']), [])

    def test_all_disclosure_fields_contain_only_disclosures(self):
        allowed = ['illustrative example', 'dramatization', 'actor portrayal', 'ai generated', 'simulated', 'for illustration']
        def walk(value):
            if isinstance(value, dict):
                for k, v in value.items():
                    if k.startswith('disclosure_'):
                        for s in PR.strings(v):
                            normalized = PR.normalize(s)
                            for phrase in allowed:
                                normalized = normalized.replace(phrase, '')
                            self.assertFalse(normalized.strip(), (k, s))
                    else: walk(v)
            elif isinstance(value, list):
                for v in value: walk(v)
        for name in ('formats.json', 'concepts.json', 'grids.json', 'style_examples.json', 'video/recipes.json'):
            with self.subTest(preset=name): walk(core.read_json(B.HERE / 'presets' / name))

    def test_presets_indentation_and_copycheck_lf(self):
        data = (B.HERE / 'presets/formats.json').read_text(encoding='utf-8')
        self.assertEqual(data, json.dumps(json.loads(data), ensure_ascii=False, indent=1) + '\n')
        self.assertNotIn(b'\r\n', (B.HERE / 'vif_copycheck.py').read_bytes())


if __name__ == '__main__':
    unittest.main()
