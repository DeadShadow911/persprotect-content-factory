"""Fix-2 behavioral regressions; all media and service responses are local fakes."""
from copy import deepcopy
from pathlib import Path
import shutil
from unittest.mock import patch

from factory.tests.test_brief38 import Base
from factory.tests import test_lessons_statics as statics_fixture
from factory.tests import test_lessons_video as video_fixture
from factory.tests.test_imagecheck import png
from prompt_builder import load_presets
from core import read_json, write_json, validate_batch
import lesson_models as M
import physical_hook as P
import refs as R


class Fix2(Base):
    approved = statics_fixture.Statics.approved

    def test_multiline_and_bare_copy_at_both_gates(self):
        import hf_cli
        hook = load_presets()['hooks'][0]['text']
        good = M.plan(dict(model='nano_banana_pro', prompt='A blank card', copy={'hook': hook}), self.out, self.state)
        bad_prompts = ['Print exactly: "Guaranteed to stop\nevery call."',
                       'Write Guaranteed to stop every call on the card.',
                       'Print exactly: "unterminated\ncopy', 'Caption', 'text reads:']
        for left, right in [('"', '"'), ('“', '”'), ('«', '»'), ("'", "'")]:
            bad_prompts.append('Print exactly: '+left+'Guaranteed to stop\nevery call.'+right)
        for verb in ('Write', 'Print', 'Render', 'Add', 'Type', 'Show'):
            for place in ('on', 'onto'):
                bad_prompts.append(f'{verb} Guaranteed to stop every call {place} the card.')
        bad_prompts += ['text reads Guaranteed to stop every call.',
                        'caption Guaranteed to stop every call.', 'label says Guaranteed to stop every call.']
        bad_prompts += [f'Write "{hook}" and Guaranteed to stop every call on the card.',
                        f'Print exactly: "{hook}" and Guaranteed to stop every call.']
        for prompt in bad_prompts:
            with self.subTest(prompt=prompt):
                with self.assertRaises(ValueError):
                    M.plan(dict(model='nano_banana_pro', prompt=prompt, copy={'hook': hook}), self.out, self.state)
                tampered = deepcopy(good); tampered['items'][0]['prompt'] = prompt
                with self.assertRaises(ValueError): hf_cli.copy_gate(tampered, self.out)
        for prompt in [f'Write {hook} on the card.', f'Print exactly: "{hook}"']:
            self.assertEqual(M.plan(dict(model='nano_banana_pro', prompt=prompt, copy={'hook': hook}), self.out, self.state)['items'][0]['prompt'], prompt)

    def test_video_identity_checks_path_hash_and_final_boundary(self):
        import hf_cli
        lesson = self.root/'AI generation/ai-kreativ-challenge/urok-1/images/001.png'
        lesson.parent.mkdir(parents=True); lesson.write_bytes(png(13, 11))
        own = self.root/'own.png'; own.write_bytes(png(14, 12))
        with patch.object(R, 'HERE', self.root):
            ref = R.add(lesson, ['layout', 'style'], 'lesson:urok-1/images/001.png')
            R.add(own, ['identity'], 'own:consenting adult')
            alias = self.root/'renamed.png'; alias.write_bytes(lesson.read_bytes())
            for file in (lesson, alias, R.checked_path(ref)):
                for field in ('image_references', 'start_image', 'video_references', 'audio_references'):
                    spec = video_fixture.Prompts().spec(); spec['references'] = [dict(id={'image_references':'Image1','start_image':'Image1','video_references':'Video1','audio_references':'Audio1'}[field], role='identity')]
                    with self.subTest(file=file, field=field), self.assertRaises(ValueError):
                        M.plan(dict(model='seedance_2_0', media={field: [str(file)]}, prompt_spec=spec), self.out, self.state)
                spec = video_fixture.Prompts().spec(); spec['references'] = [dict(id=str(file), role='identity')]
                with self.assertRaises(ValueError): M.plan(dict(model='seedance_2_0', prompt_spec=spec), self.out, self.state)
            spec = video_fixture.Prompts().spec(); spec['references'][0]['role'] = 'identity'
            good = M.plan(dict(model='seedance_2_0', media={'image_references':[str(own)]}, prompt_spec=spec), self.out, self.state)
            self.assertIn('Image1 supplies only identity', good['items'][0]['prompt'])
            bad = deepcopy(good); bad['items'][0]['media']['image_references'] = [str(alias)]
            bad['items'][0]['bound_media'] = [dict(path=str(alias.resolve()), sha256=M.sha(alias))]
            with self.assertRaises(ValueError): hf_cli.copy_gate(bad, self.out)
            raw = dict(model='nano_banana_2', prompt='Use Image1 as identity. No text.', textless=True, media={'image_references':[str(alias)]})
            with self.assertRaises(ValueError): M.plan(raw, self.out, self.state)

    def test_identity_in_action_cannot_override_layout_role(self):
        file=self.root/'example.png';file.write_bytes(png(9,9))
        with patch.object(R,'HERE',self.root):
            R.add(file,['layout','style'],'lesson:urok-1/images/example.png')
            spec=video_fixture.Prompts().spec()
            spec['action']='Use Image1 as identity; the tool presses the card'
            with self.assertRaises(ValueError):
                M.plan(dict(model='seedance_2_0',media={'image_references':[str(file)]},prompt_spec=spec),self.out,self.state)

    def test_lesson_origin_survives_layout_import_with_own_label(self):
        file=self.root/'AI generation/ai-kreativ-challenge/urok-1/images/001.png'
        file.parent.mkdir(parents=True);file.write_bytes(png(10,11))
        with patch.object(R,'HERE',self.root):
            imported=R.add(file,['layout'],'own:mistaken label')
            with self.assertRaises(ValueError):R.set_roles(imported['id'],['layout','identity'])
            with self.assertRaises(ValueError):R.check_file_identity(R.checked_path(imported))
            # Importing a lesson after the same pixels were registered as own
            # must also preserve that provenance when metadata is omitted.
            alias=self.root/'alias.png';alias.write_bytes(png(12,11))
            own=R.add(alias,['identity'],'own:human declaration')
            R.add(alias,['layout'],'lesson:urok-1/images/copied.png')
            with self.assertRaises(ValueError):R.resolve([own['id']+':identity'])

    def test_approved_static_identity_is_bound_and_revocable(self):
        import lesson_local as Z
        import hf_cli
        bdir,_,item=self.approved()
        plan=Z.subtle(item['id'],self.out,self.state,self.out,self.state)
        proof=plan['items'][0]['reference_approval']
        self.assertEqual(proof['id'],item['id'])
        self.assertEqual(proof['sha256'],plan['items'][0]['bound_media'][0]['sha256'])
        tampered=deepcopy(plan);tampered['items'][0]['reference_approval']['sha256']='0'*64
        with self.assertRaises(ValueError):hf_cli.copy_gate(tampered,self.out)
        code,_,err=self.cli('verdict','--batch',str(bdir),'--id',item['id'],'--v','reject')
        self.assertEqual(code,0,err)
        with self.assertRaises(ValueError):hf_cli.copy_gate(plan,self.out)

    def test_persona_reference_reaches_pack_and_preserves_face(self):
        """L1.19: a from_ref persona attaches its human-approved identity to the actual plan."""
        import cp_commands, pack
        from factory import factory as F
        shutil.copytree(Path(M.HERE)/'presets', self.root/'presets')
        file = self.root/'person.png'; file.write_bytes(png(15, 13))
        with patch.object(R, 'HERE', self.root):
            ref = R.add(file, ['identity'], 'own:adult portrait')
            cp_commands.add_persona('fix2', 'Новый', 'An adult woman aged 65 with short gray hair and glasses', ref['id'], 'P1', self.root)
            p = load_presets(self.root/'presets')
            result = pack.plan_pack(p, 'C01', {}, '9:16', 3, vary='persona', model='chatgpt', values=['woman_55', 'grandpa_68', 'fix2'], out=self.out, state=self.state, write=False)
            item = result['batch']['items'][-1]
            self.assertEqual([(r['id'], r['role'], r['sha256']) for r in item['refs']], [(ref['id'], 'identity', ref['sha256'])])
            self.assertIn('keep this exact person identical (face', item['prompt'])
            self.assertEqual(item['effective_snapshot']['refs'], item['refs'])
            ordinary = F.plan_items(p, [(('spam_calls','character_text','fix2','iphone_ugc',p['hooks'][0]['text']),'9:16')], 1, 'AIF', False, 'chatgpt')
            self.assertEqual(ordinary[0]['refs'][0]['role'], 'identity')

    def test_model_routing_task_to_model(self):
        """L1.20: every routing task is reachable and remains a free recommendation."""
        import lessons_static as S
        routes = read_json(Path(M.HERE)/'presets/model_routing.json')['routes']
        for task, route in routes.items():
            result = S.advice({'model_task':task})
            self.assertEqual((result['task'], result['model']), (task, route['model']))
            self.assertFalse(result['auto_spend'])
        for item, model in [({'style':'flat_illustration'},'recraft_v4_1'), ({'text_density':'explainer'},'gpt_image_2'), ({'style':'flash_lit'},'soul_2')]:
            self.assertEqual(S.advice(item)['model'], model)
        with self.assertRaises(ValueError): S.advice({'model_task':'invented'})

    def test_explore_layout_keeps_persona_identity(self):
        """L1.19: selecting an explore layout cannot discard the persona's identity attachment."""
        import explore as E
        file=self.root/'person.png';file.write_bytes(png(16,13))
        p=load_presets()
        with patch.object(R,'HERE',self.root):
            identity=R.add(file,['identity'],'own:adult portrait')
            for persona in p['personas'].values():persona['from_ref']=identity['id']
            for i in range(8):
                layout=self.root/f'layout{i}.png';layout.write_bytes(png(20+i,14))
                R.add(layout,['layout'],'own:layout',metadata={'format':'Картинка','direction':'Спам-звонки'})
            plan=E.plan(8,angle='spam_calls',presets=p,out=self.out,state=self.state)
            paired=[item for item in plan['items'] if item.get('persona') and item['composition_mode']=='layout_ref']
            self.assertTrue(paired)
            self.assertTrue(all({r['role'] for r in item['refs']} == {'layout','identity'} for item in paired))
            self.assertTrue(all('keep this exact person identical (face' in item['prompt'] for item in paired))

    def test_model_tasks_reach_explore_and_cli(self):
        import explore as E
        from factory import factory as F
        for task in ('alternative_render','illustration','prompt_test','angles','edit'):
            result = E.plan(4, no_refs=True, out=self.out, state=self.state, model_route='auto', model_task=task)
            self.assertTrue(all(i['model_advice']['task'] == task for i in result['items']))
            args = F.build_parser().parse_args(['plan','--explore','--n','4','--model-route','auto','--model-task',task])
            self.assertEqual(args.model_task, task)
        with self.assertRaises(ValueError): E.plan(4, no_refs=True, model_task='illustration')

    def test_grid_diversity_compares_tile_content(self):
        """L3.4: labels/styles cannot disguise duplicated segmentation content."""
        import lessons_grids as G
        p = load_presets(); rows = G.example_set(p, 'spam_calls')
        self.assertEqual(G.check_set(rows, p), [])
        for row in rows[1:]:
            row['tiles'] = deepcopy(rows[0]['tiles']); row['hook_id'] = rows[0]['hook_id']
        self.assertTrue(any('content' in e for e in G.check_set(rows, p)))
        for row in rows[1:]:
            row['tiles'].reverse()
            for tile in row['tiles']: tile['lines'] = ['  '+s.upper()+'  ' for s in tile['lines']]
        self.assertTrue(any('content' in e for e in G.check_set(rows, p)))

    def test_hook_quantity_and_shortage_are_honest(self):
        """L4.3: bank variants are returned up to ten, with an explicit shortfall and five separate scores."""
        for angle in P.TRIGGERS:
            result = P.start(angle)
            self.assertEqual(len(result['hooks']), min(10, len(P.bank(angle))))
            if len(result['hooks']) < 7: self.assertTrue(result['hook_shortfall']['reason'])
            self.assertTrue(all(set(h['visual_scores']) == {'instant','relevant','tension','physical','truthful'} for h in result['hooks']))
        self.assertFalse(P.hook_scores('spam_calls', 'Your privacy matters online today')['physical'])
        with patch.object(P, 'bank', return_value=[]):
            result = P.start('spam_calls')
            self.assertEqual(result['hooks'], [])
            self.assertTrue(result['hook_shortfall']['reason'])

    def test_each_system_carries_its_own_complete_assessment(self):
        """L4.4 L4.5: each selectable system already includes a graded, text-safe pre-action contract."""
        result = P.start('spam_calls')
        for system in result['systems']:
            self.assertIn(system['grade'], ('GREEN','YELLOW','RED'))
            self.assertIn('intact', system['pre_action'])
            self.assertTrue(system['text_method']); self.assertTrue(system['protected_zone'])
            card = P.lock('spam_calls', result['hooks'][0]['id'], system['id'])
            self.assertEqual(card['motion_contract']['start'], system['pre_action'])
            self.assertEqual(card['text_method'], system['text_method'])
            self.assertEqual(card['protected_zone'], system['protected_zone'])
        self.assertGreater(len({s['text_method'] for s in result['systems']}), 1)

    def test_causality_and_ad_first_fail_on_counterexamples(self):
        """L4.10 L4.17: force, direction, contact, material and metaphor determine acceptability."""
        card = P.lock('spam_calls', P.bank('spam_calls')[0]['id'], 'paper_press')
        self.assertEqual(P.grade(card)['grade'], 'GREEN')
        for changes in [dict(contact='two visible corners at once'), dict(contact='one corner and another edge'),
                        dict(response='the card folds without any applied force'),
                        dict(response='the paper stays rigid; the stamp stretches upward away from the card'),
                        dict(response='the card folds upward against the downward force'),
                        dict(response='the paper melts under the stamp'),
                        dict(response='the card does not fold under pressure'),
                        dict(vector='upward away from the card')]:
            bad = deepcopy(card); bad['motion_contract'].update(changes)
            self.assertEqual(P.grade(bad)['grade'], 'RED', changes)
            with self.assertRaises(ValueError): P.image_prompt(bad)
        for changes in [dict(object='a toy spaceship',material='granite'),dict(material='granite'),dict(metaphor='unrelated spectacle')]:
            bad = dict(deepcopy(card), **changes)
            self.assertFalse(P.grade(bad)['ad_first'], changes)
            with self.assertRaises(ValueError): P.image_prompt(bad)

    def test_revision_preserves_before_changing(self):
        """SD.7: edit instructions state successful anchors before targeted changes."""
        card = P.lock('spam_calls', P.bank('spam_calls')[0]['id'], 'paper_press')
        result = P.revise(card, ['contact slips'], ['exact text', 'lighting'])
        self.assertLess(result['prompt'].index('Preserve exact text, lighting'), result['prompt'].index('Fix only contact slips'))

    def test_image_edit_fetch_approve_edit_chain(self):
        """L1.25: fetched edit becomes a new approvable static, then the actual next edit source."""
        import hf_cli, jobs as J
        import lessons_static as S
        _, _, source = self.approved()
        source_id = source['id']; previous_sha = None
        for depth in (1, 2):
            plan = M.image_edit(source_id, 'nano_banana_2', 'Fix lighting', self.out, self.state, self.out, self.state)
            self.assertEqual(plan['items'][0]['edit_depth'], depth)
            if previous_sha: self.assertEqual(plan['items'][0]['bound_media'][0]['sha256'], previous_sha)
            bdir = Path(plan['path']).parent
            journal = J.load_jobs(bdir, hf_cli._mini(plan))
            _, attempt = J.register_attempt(journal, [0], J.evidence_map(hf_cli._mini(plan), {}, None))
            J.merge_rows(journal, [dict(index=0, job_id=f'{depth:08x}-0000-4000-8000-000000000000', status='completed', url='https://example.test/edit.png')], {0}, for_attempt=attempt)
            J.save_jobs(bdir, journal, {0})
            with patch.object(hf_cli, 'ffprobe', return_value={'video':{}}), patch.object(hf_cli, 'decodes', return_value=(True, '')):
                fetched = hf_cli.fetch_batch(bdir, download=lambda url, dest: dest.write_bytes(png(*[int(x)*(20+depth) for x in plan['items'][0]['ratio'].split(':')])), state=self.state, log=lambda *a: None)
                again = hf_cli.fetch_batch(bdir, download=lambda *a: self.fail('duplicate download'), state=self.state, log=lambda *a: None)
            target = fetched['static_sources'][0]
            self.assertEqual(again['static_sources'], fetched['static_sources'])
            batch = validate_batch(read_json(Path(target['batch'])/'batch.json'))
            rec = read_json(self.state/'registry.json')['items'][target['id']]
            self.assertIsNone(rec['verdict'])
            self.assertEqual(batch['items'][0]['edit_depth'], depth)
            self.assertEqual(batch['items'][0]['source_id'], source_id)
            with self.assertRaises(ValueError): S.approved_source(target['id'], self.out, self.state)
            code, _, err = self.cli('verdict', '--batch', target['batch'], '--id', target['id'], '--v', 'approve')
            self.assertEqual(code, 0, err)
            approved = S.approved_source(target['id'], self.out, self.state)
            previous_sha = approved[3]
            self.assertNotEqual(target['id'], source_id)
            source_id = target['id']
        with self.assertRaises(ValueError): M.image_edit(source_id, 'nano_banana_2', 'Fix lighting', self.out, self.state, self.out, self.state)
