"""Lesson 8A behavioral contracts and the critic's explicit overclaim refusals.

All files are private to this workspace. No live model, network or money call.
"""
from copy import deepcopy
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from core import read_json as core_read_json, write_json
from lesson_models import digest, sha
from factory.tests.test_imagecheck import png
import ugc_story as U
import ugc_refs as R
import ugc_prompts as P
import ugc_timing as T
import ugc_assemble as A


def read_json(path):
    return core_read_json(Path(path))


class Brief51UGC(unittest.TestCase):
    def setUp(self):
        scratch = R.ROOT / '.test51'
        scratch.mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.out, self.state = self.root/'out', self.root/'state'
        self.manifest = self.root/'refs.json'

    def brief(self, models=('kling_o3_image_reference', 'seedance_2_0'), mode='split'):
        body = 'We re-check every 30 days.'
        cta = 'Take the free check'
        delivery = 'VOICEOVER' if mode == 'voiceover' else 'ON CAMERA'
        segments = [dict(text=body+' ', role='body', delivery=delivery), dict(text=cta, role='cta', delivery=delivery)]
        if mode == 'short':
            segments = [dict(text=cta, role='cta', delivery=delivery)]
        return dict(product=dict(name='PersProtect', type='web_service', story_status='synthetic_demonstrator',
                                 basis='Synthetic demonstration of the selected web interface, no customer history.',
                                 benefit='Removal requests filed for you, no opt-out forms', funnel='identity-b', promise='What brings you here today?'),
                    audience=dict(situation='desk_check', angle='leaks'), concept='desk_demo',
                    models=[dict(model=m, surface='higgsfield', ratio='9:16') for m in models],
                    speech=dict(text=''.join(r['text'] for r in segments), segments=segments, mode=mode, language='en', delivery='natural'),
                    scale=dict(locations=1, angles=1, actions=1), references='missing', recording=dict(structure='continuous'))

    def card(self, **kw):
        return U.build_story(self.brief(**kw))

    def refs(self, card, frame=False, extra=()):
        roles = [('hero', 'CHARACTER'), ('ui', 'UI'), *extra]
        if frame:
            roles.append(('frame', 'START FRAME'))
        assets = []
        for i, (iid, role) in enumerate(roles):
            file = self.root/(iid+'.png')
            file.write_bytes(png(90 if role == 'START FRAME' else 80+i, 160 if role == 'START FRAME' else 100))
            controls = {'face': 'synthetic-A', 'wardrobe': 'plain shirt'} if role.startswith('CHARACTER') else {'layout': 'table'}
            if role == 'UI':
                controls = dict(funnel=card['product']['funnel'], screen_sha256=card['product']['first_screen_sha256'])
            qa = dict(sha256=sha(file), reviewer='human', evidence='test fixture content inspection', status='pass',
                      observations=['face/UI visible; no occlusion, mirror, filter or unwanted text'],
                      checks=dict.fromkeys(R.CHECKS, True), exact_text=[card['product']['promise'], *card['product']['first_screen'].get('options', [])])
            qa['checks'].update(phone_ugc=True, exact_ui=True)
            qa_file = self.root/(iid+'-qa.json')
            write_json(qa_file, qa)
            asset = dict(id=iid, file=file.name, role=role, sha256=sha(file), subject='hero' if role.startswith('CHARACTER') else iid,
                         controls=controls, preserve=list(controls), ignore=['unrelated background'], parts=['*'],
                         origin=dict(source='own:test-fixture', evidence='synthetic fixture'),
                         approval=dict(reviewer='human', verdict='approved', sha256=sha(file), evidence='test human decision'),
                         qa_file=qa_file.name, qa_sha256=sha(qa_file))
            if role == 'START FRAME':
                asset['derived_from'] = {a['id']: a['sha256'] for a in assets if a['id'] in ('hero', 'ui')}
            assets.append(asset)
        clips = {str(p['number']): dict(start_frame=dict(status='APPROVED IMAGE', asset='frame', reason='standard I2V identity') if frame
                                       else dict(status='OMITTED', reason='two anchors and direct opening description suffice')) for p in card['parts']}
        if frame:
            for c in clips.values():
                c['extra_reason'] = 'exact first-frame composition required by standard I2V'
        write_json(self.manifest, dict(version=1, assets=assets, clips=clips))
        return self.manifest

    def mutate(self, function):
        value = read_json(self.manifest)
        function(value)
        write_json(self.manifest, value)

    def approved_speech(self, brief, text, delivery='ON CAMERA', role='body'):
        brief['speech'].update(text=text, segments=[dict(text=text, role=role, delivery=delivery)])
        copy = {'story' if role == 'body' else role: text.strip()}
        brief['speech']['copy_approval'] = dict(reviewer='max', copy=copy, sha256=digest(copy), evidence='test explicit copy approval')
        return brief

    def review(self, pack):
        return {r['id']: dict(read_json(r['request_preview']), reviewed_by='max', evidence='test exact directions review') for r in pack['clips']}

    def schema(self, request):
        fields = dict(prompt='string', duration='integer', aspect_ratio='string', mode='string', sound='string',
                      generate_audio='boolean', resolution='string', start_image='string', image_references='array', audio_references='array')
        return dict(job_type=request['model'], params=[dict(name=k, type=v) for k, v in fields.items()])

    def wire(self, request):
        from provider_request import planned_payload
        return planned_payload(request, {}, self.root)

    def final(self, batch, payload=None):
        from provider_request import validate
        item = batch['items'][0]
        payload = payload or self.wire(item)
        args = [v for key, value in payload.items() for v in ('--'+key, json.dumps(value, ensure_ascii=False) if isinstance(value, (list, dict, bool)) else str(value))]
        return validate(item['model'], args, self.schema(item), batch, item, Path(batch['path']).parent)

    def test_l8_1_one_unanswered_question_and_answers_ahead(self):
        'L8.1'
        state = U.interview(answers={'speech': self.brief()['speech']})
        self.assertEqual(state['question']['field'], 'product')
        self.assertEqual(len([state['question']]), 1)
        state = U.interview(state, {'product': self.brief()['product'], 'audience': self.brief()['audience']})
        self.assertEqual(state['question']['field'], 'concept')
        self.assertEqual(state['answers']['speech'], self.brief()['speech'])
        with self.assertRaises(ValueError):
            U.interview(answers={'automatic_approve': True})

    def test_l8_2_complete_brief_only_staging_is_automatic(self):
        'L8.2'
        brief = self.brief()
        brief.update(concept='decide', scale='decide', recording='decide')
        card = U.build_story(brief)
        self.assertEqual((card['status'], card['automatic_spend']), ('awaiting_references', False))
        self.assertEqual(card['speech'], brief['speech'])
        self.assertIsNone(U.interview(answers=brief)['question'])
        self.assertNotIn('approval', card)
        with self.assertRaises((ValueError, OSError, TypeError)):
            U.package(card, self.manifest, self.out, self.state)

    def test_l8_3_funnel_first_screen_and_supported_claims(self):
        'L8.3'
        card = self.card()
        self.assertEqual(card['product']['mode'], 'SCREEN / UI ANCHOR')
        self.assertEqual(card['product']['first_screen_sha256'], digest(card['product']['first_screen']))
        self.assertTrue(card['product']['captured_at'])
        for key, value in [('funnel', 'identity-a'), ('promise', 'Instant removal'), ('benefit', 'Guaranteed protection')]:
            brief = self.brief(); brief['product'][key] = value
            with self.assertRaises(ValueError):
                U.build_story(brief)

    def test_l8_4_observable_situation_changes_casting_and_action(self):
        'L8.4'
        choices = U.concepts(dict(situation='message_pause', angle='fake_sites'))
        self.assertEqual(choices[0]['persona'], 'mom_38')
        self.assertIn('pauses', choices[0]['situation_action'])
        with self.assertRaises(ValueError):
            U.concepts(dict(situation='women_over_60', angle='leaks'))
        with self.assertRaises(ValueError):
            U.concepts(dict(situation='desk_check', angle='leaks', diagnosis='vulnerable'))

    def test_l8_5_visible_concepts_not_renamed_duplicates(self):
        'L8.5'
        choices = U.concepts(self.brief()['audience'])
        self.assertEqual(len({(r['scene'], r['action']) for r in choices}), 3)
        bad = R.catalogue(); bad['concepts'] = [bad['concepts'][0]]*3
        with patch.object(U, 'catalogue', return_value=bad), self.assertRaises(ValueError):
            U.concepts(self.brief()['audience'])

    def test_l8_6_surface_params_do_not_cross_platforms(self):
        'L8.6'
        models = U.model_contract([dict(model='kling3_0', surface='fal', ratio='9:16')])
        self.assertIn('preview only', models[0]['preview_reason'])
        for change in (dict(duration=11), dict(cfg_scale=0.5), dict(ratio='4:5')):
            with self.assertRaises(ValueError):
                U.model_contract([dict(model='kling3_0', surface='higgsfield', **change)])

    def test_l8_7_four_speech_modes_keep_exact_words(self):
        'L8.7'
        for mode in ('short', 'split', 'voiceover', 'mixed'):
            brief = self.brief(mode=mode)
            if mode == 'mixed':
                brief['speech']['segments'][1]['delivery'] = 'VOICEOVER'
            card = U.build_story(brief)
            self.assertEqual(''.join(p['text'] for p in card['parts']), brief['speech']['text'])
        brief = self.brief(mode='voiceover'); brief['speech']['segments'][0]['delivery'] = 'ON CAMERA'
        with self.assertRaises(ValueError):
            U.build_story(brief)

    def test_l8_8_reference_scale_follows_story_not_file_count(self):
        'L8.8'
        plan = U.reference_plan([{}, {}], {})
        self.assertEqual(plan['character_mode'], 'QUICK')
        for parts, scale in (([{}, {}, {}], {}), ([{}], {'recurring': True}), ([{}], {'locations': 2}), ([{}], {'profile_or_back': True})):
            self.assertEqual(U.reference_plan(parts, scale)['character_mode'], 'EXTENDED')
        with self.assertRaises(ValueError):
            U.reference_plan([{}], {'files': 1})
        brief = self.brief()
        extra = dict(text='We re-check every 30 days. ', role='body', delivery='ON CAMERA')
        brief['speech']['segments'].insert(1, extra)
        brief['speech']['text'] = ''.join(r['text'] for r in brief['speech']['segments'])
        card = U.build_story(brief); self.refs(card)
        with self.assertRaisesRegex(ValueError, 'approved board'):
            P.packages(card, self.manifest)
        import ugc_images as I
        from factory.tests.test_brief51_ugc_b import Brief51UGCB
        fixture=Brief51UGCB(); fixture.root=self.root
        plan=I.plan(card)
        assets=fixture.approve(plan,{},'hero-board')
        cropped=I.derive(plan,assets,'hero-face',self.root/'face.png')
        assets=fixture.approve(plan,assets,'hero-face',Path(cropped['file']))
        assets=fixture.approve(plan,assets,'ui-first')
        I.export_manifest(plan,assets,self.manifest)
        rows = P.packages(card, self.manifest)
        self.assertIn('hero-board', rows[0]['continuity_masters'])
        self.assertEqual([r['asset'] for r in rows[0]['input_map']['direct']], ['hero-face', 'ui-first'])

    def test_l8_9_png_is_not_content_inspection(self):
        'L8.9'
        self.refs(self.card())
        inspected = R.inspect_manifest(self.manifest)
        self.assertEqual([r['role'] for r in inspected['assets']], ['CHARACTER', 'UI'])
        qa = self.root/'hero-qa.json'
        value = read_json(qa); value['unresolved_details'] = ['face occluded']; write_json(qa, value)
        self.mutate(lambda m: m['assets'][0].update(qa_sha256=sha(qa)))
        with self.assertRaisesRegex(ValueError, 'occluded'):
            R.inspect_manifest(self.manifest)

    def test_l8_10_structures_and_default_no_separate_broll(self):
        'L8.10'
        for structure in R.catalogue()['structures']:
            brief = self.brief(); brief['recording']['structure'] = structure
            card = U.build_story(brief)
            self.assertEqual(card['recording']['structure'], structure)
            self.assertFalse(card['recording'].get('broll', False))
        brief['recording']['structure'] = 'sandwich'
        with self.assertRaises(ValueError):
            U.build_story(brief)

    def test_l8_11_english_instructions_and_unchanged_other_language(self):
        'L8.11'
        brief = self.approved_speech(self.brief(models=('seedance_2_0',)), 'Откройте страницу сервиса.')
        brief['speech']['language'] = 'ru'
        card = U.build_story(brief); self.refs(card)
        rows = P.packages(card, self.manifest)
        self.assertIn('Откройте страницу сервиса.', rows[0]['prompt'])
        self.assertIn('Dialogue — the demonstrator', rows[0]['prompt'])
        self.assertEqual(rows[0]['speech'], brief['speech']['text'])
        brief['models'][0]['model'] = 'kling_o3_image_reference'
        with self.assertRaisesRegex(ValueError, 'risk acceptance'):
            U.build_story(brief)
        changed = deepcopy(card); changed['speech']['text'] = 'Open the service.'
        with self.assertRaises(ValueError):
            U.verify_card(changed)

    def test_l8_12_synthetic_marker_never_licenses_a_testimonial(self):
        'L8.12'
        card = self.card()
        self.assertEqual(card['product']['visible_disclosure'], '')
        for text in ('I found a service that files removal requests.', 'Guaranteed protection.', 'We helped 99% of customers.', 'An expert review.'):
            with self.assertRaises(ValueError):
                U.build_story(self.approved_speech(self.brief(), text))
        brief = self.brief(); brief['speech']['segments'][-1]['role'] = 'body'
        with self.assertRaises(ValueError):
            U.build_story(brief)

    def test_l8_13_image_only_plan_and_expanded_wire_refuse_audio(self):
        'L8.13'
        card = self.card(models=('seedance_2_0',)); self.refs(card)
        pack = U.package(card, self.manifest, self.out, self.state)
        reviewed = U.package(card, self.manifest, self.out, self.state, self.review(pack))
        batch = read_json(reviewed['clips'][0]['batch']); batch['path'] = reviewed['clips'][0]['batch']
        result = self.final(batch)
        self.assertEqual(len(result), 64)
        for key in ('audio_references', 'video_references', 'motion_reference', 'voice_reference_audio'):
            brief = self.brief(); brief['references'] = {key: ['x']}
            with self.assertRaises(ValueError):
                U.build_story(brief)
        payload = self.wire(batch['items'][0]); payload['audio_references'] = [str(self.root/'hero.png')]
        with self.assertRaisesRegex(ValueError, 'image-only'):
            self.final(batch, payload)
        # The same refusal happens after recursive @JSON expansion at the wire.
        audio_file = self.root/'hidden-input.json'
        write_json(audio_file, [str(self.root/'hero.png')])
        from provider_request import validate
        wire = self.wire(batch['items'][0])
        argv = [v for key, value in wire.items() for v in ('--'+key, json.dumps(value) if isinstance(value, (list, bool)) else str(value))]
        argv += ['--audio-references', '@'+str(audio_file)]
        with self.assertRaisesRegex(ValueError, 'image-only'):
            validate(batch['items'][0]['model'], argv, self.schema(batch['items'][0]), batch, batch['items'][0], Path(batch['path']).parent)
        import lesson_models as M
        spec = deepcopy(pack['clips'][0]['request']); spec['media']['audio_references'] = [str(self.root/'hero.png')]
        with self.assertRaises(ValueError):
            M.plan(spec, self.out, self.state)

    def test_l8_14_lossless_natural_split_and_no_word_chopping(self):
        'L8.14'
        text = 'We show the selected screen, and explain the next step with a calm voice; then the demonstrator holds the phone beside the table and rests both hands.'
        parts = T.split_exact(text)
        self.assertEqual(''.join(parts), text)
        self.assertGreater(len(parts), 1)
        self.assertTrue(all(T.words(p) <= 24 for p in parts))
        self.assertTrue(all(T.boundary_kind(text, len(''.join(parts[:n]))) for n in range(1, len(parts))))
        with self.assertRaisesRegex(ValueError, 'natural clause'):
            T.split_exact(' '.join(['word']*25))

    def test_l8_15_builder_table_is_separate_from_lesson6(self):
        'L8.15'
        durations = [T.kling_duration(n) for n in (7, 8, 24)]
        self.assertEqual(durations, [3, 4, 10])
        with self.assertRaises(ValueError):
            T.kling_duration(25)
        text = ' '.join(['word']*12) + ', ' + ' '.join(['word']*13) + '.'
        pieces = T.split_exact(text)
        self.assertEqual(T.words(text), 25)
        self.assertEqual(''.join(pieces), text)
        self.assertTrue(all(T.words(piece) <= 24 for piece in pieces))
        with self.assertRaises(ValueError):
            T.kling_duration(24, 1)
        import kling_route
        self.assertEqual(kling_route.duration_for(25), 11)
        self.assertEqual(T.words("Don't count twenty-one twice."), 4)
        card = self.card(); self.refs(card)
        self.assertIn('Speech starts at 0:00.', P.packages(card, self.manifest)[0]['prompt'])

    def test_l8_16_seedance_rate_and_entrance_exit(self):
        'L8.16'
        text = ' '.join(['word']*24)
        timings = [T.seedance_duration(text, d) for d in ('reflective', 'natural', 'energetic')]
        self.assertEqual([t['duration'] for t in timings], [15, 13, 12])
        self.assertTrue(all(t['speech_start'] >= .5 and t['speech_end'] < t['duration'] for t in timings))
        with self.assertRaises(ValueError):
            T.seedance_duration(' '.join(['word']*25), 'reflective')
        with self.assertRaises(ValueError):
            T.seedance_duration(text, lead=0)

    def test_l8_17_shared_split_separate_model_prompts(self):
        'L8.17'
        card = self.card(); self.refs(card)
        rows = P.packages(card, self.manifest)
        kling = [r for r in rows if r['model'].startswith('kling')]
        seedance = [r for r in rows if r['model'].startswith('seedance')]
        self.assertEqual([r['speech'] for r in kling], [r['speech'] for r in seedance])
        self.assertEqual(''.join(r['speech'] for r in kling), card['speech']['text'])
        self.assertNotEqual(kling[0]['prompt'], seedance[0]['prompt'])
        self.assertTrue(all(T.words(r['speech']) <= 24 for r in rows))
        brief = self.brief(); brief['models'][1]['ratio'] = '1:1'
        with self.assertRaises(ValueError):
            U.build_story(brief)

    def test_l8_18_mixed_delivery_has_physical_lip_constraint(self):
        'L8.18'
        brief = self.brief(mode='mixed'); brief['speech']['segments'][1]['delivery'] = 'VOICEOVER'
        card = U.build_story(brief); self.refs(card)
        rows = P.packages(card, self.manifest)
        self.assertEqual([p['mouth'] for p in card['parts']], ['speaking', 'closed'])
        self.assertIn('Visible lips remain naturally closed', rows[-1]['prompt'])
        speech = dict(mode='mixed', text='A sentence changes halfway.', segments=[dict(text='A sentence ', role='body', delivery='ON CAMERA'),
                     dict(text='changes halfway.', role='body', delivery='VOICEOVER')])
        with self.assertRaisesRegex(ValueError, 'mid-sentence'):
            T.split_speech(speech, ['kling3_0'])

    def test_l8_29_reference_priority_and_equal_conflict(self):
        'L8.29'
        rows = [dict(id='master', role='CHARACTER', subject='hero', controls={'face':'A'}, preserve=['face']),
                dict(id='style', role='STYLE', subject='hero', controls={'face':'B'}, preserve=['face'])]
        resolved = R.resolve_controls(rows)
        self.assertEqual(resolved['hero:face']['value'], 'A')
        rows[1]['role'] = 'CHARACTER'
        with self.assertRaisesRegex(ValueError, 'equal-priority'):
            R.resolve_controls(rows)

    def test_l8_30_smallest_subset_not_whole_archive_or_seven(self):
        'L8.30'
        card = self.card(); self.refs(card, extra=[('location', 'LOCATION'), ('style', 'STYLE'), ('outfit', 'WARDROBE')])
        selected = R.select(self.manifest, card['parts'][0], 'kling_o3_image_reference', '9:16')
        self.assertEqual([a['asset'] for a in selected['direct']], ['hero', 'ui'])
        self.mutate(lambda m: m['clips']['1'].update(references=['hero','ui','location']))
        with self.assertRaisesRegex(ValueError, 'material reason'):
            R.select(self.manifest, card['parts'][0], 'kling_o3_image_reference', '9:16')
        self.mutate(lambda m: m['clips']['1'].update(references=['hero','ui','location','style','outfit'], extra_reason='all are wanted'))
        with self.assertRaisesRegex(ValueError, 'maximum is four'):
            R.select(self.manifest, card['parts'][0], 'kling_o3_image_reference', '9:16')

    def test_l8_31_omitted_first_frame_is_real_omission(self):
        'L8.31'
        card = self.card(); self.refs(card)
        refs = R.select(self.manifest, card['parts'][0], 'seedance_2_0', '9:16')
        self.assertEqual(refs['first_frame']['status'], 'OMITTED')
        self.assertNotIn('START FRAME', [r['role'] for r in refs['direct']])
        with self.assertRaisesRegex(ValueError, 'I2V first frame'):
            R.select(self.manifest, card['parts'][0], 'kling3_0', '9:16')
        self.mutate(lambda m: m['clips']['1']['start_frame'].update(asset='imaginary'))
        with self.assertRaises(ValueError):
            R.select(self.manifest, card['parts'][0], 'seedance_2_0', '9:16')

    def test_l8_37_sha_gate_rejects_file_qa_and_approval_changes(self):
        'L8.37'
        card = self.card(); self.refs(card)
        selected = R.select(self.manifest, card['parts'][0], 'seedance_2_0', '9:16')
        self.assertEqual(selected['manifest_sha256'], sha(self.manifest))
        (self.root/'hero.png').write_bytes(png(30, 30))
        with self.assertRaisesRegex(ValueError, 'SHA changed'):
            R.inspect_manifest(self.manifest)
        self.refs(card)
        self.mutate(lambda m: m['assets'][0].update(approval={'approved':True}))
        with self.assertRaisesRegex(ValueError, 'human SHA'):
            R.inspect_manifest(self.manifest)
        self.refs(card)
        (self.root/'hero-qa.json').write_text('{}', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'QA artifact'):
            R.inspect_manifest(self.manifest)

    def test_l8_38_bound_fields_no_fictitious_tags_or_elements(self):
        'L8.38'
        card = self.card(models=('kling3_0',)); self.refs(card, frame=True)
        rows = P.packages(card, self.manifest)
        self.assertEqual(list(rows[0]['request']['media']), ['start_image'])
        self.assertNotIn('negative_prompt', rows[0]['request']['params'])
        self.assertNotIn('Opening:', rows[0]['prompt'])  # I2V golden rule
        for tag in ('@Element1', '@Image1', '<<<element_1>>>'):
            with self.assertRaises(ValueError):
                P.check_length(rows[0]['prompt'] + tag, 'kling3_0')
        brief = self.brief(); brief['models'][0]['shots'] = 'custom'
        preview = U.build_story(brief); self.refs(preview)
        self.assertIn('not captured', P.packages(preview, self.manifest)[0]['preview_reason'])

    def test_l8_39_complete_prompt_2000_and_2001_and_lossless_resplit(self):
        'L8.39'
        self.assertEqual(P.check_length('x'*2000, 'seedance_2_0'), 2000)
        with self.assertRaises(ValueError):
            P.check_length('x'*2001, 'seedance_2_0')
        # Long but approved words force the character limit before the word limit.
        text = ('A' * 650 + '. ') * 2
        brief = self.approved_speech(self.brief(), text)
        card = U.build_story(brief); self.refs(card)
        rows = P.packages(card, self.manifest)
        seedance = [r for r in rows if r['model']=='seedance_2_0']
        self.assertEqual(''.join(r['speech'] for r in seedance), text)
        self.assertGreater(len(seedance), 1)
        self.assertTrue(all(r['prompt_length']==len(r['prompt']) <= 2000 for r in seedance))

    def test_l8_40_motivated_cuts_and_custom_limits(self):
        'L8.40'
        shots = [dict(action='Hold the phone.', camera='static phone', information='introduce screen', text='Take the free check'),
                 dict(action='Point beside the screen.', camera='static phone', information='show UI detail'),
                 dict(action='Rest both hands.', camera='static phone', information='finish gesture')]
        custom = P.custom_multishot(shots)
        self.assertEqual(custom['duration'], sum(s['duration'] for s in custom['multi_prompt']))
        self.assertNotIn('prompt', custom)
        self.assertNotIn('No cuts.', custom['multi_prompt'][0]['prompt'])
        with self.assertRaises(ValueError):
            P.custom_multishot([shots[0]]*3)
        shots[1]['action'] = 'x'*512
        with self.assertRaisesRegex(ValueError, '512'):
            P.custom_multishot(shots)
        brief = self.brief(); brief['recording']['structure'] = 'action_progression'
        card = U.build_story(brief)
        self.assertNotEqual(card['parts'][0]['visual']['action'], card['parts'][1]['visual']['action'])
        self.assertNotEqual(card['parts'][0]['visual']['information'], card['parts'][1]['visual']['information'])
        brief['recording']['beats'] = ['establish', 'establish']
        with self.assertRaisesRegex(ValueError, 'distinct informative'):
            U.build_story(brief)

    def clips(self, pack):
        clips=[]
        for row in pack['clips']:
            if row['model'] != 'seedance_2_0' or row['broll']:
                continue
            file=self.root/(row['id']+'.mp4'); file.write_bytes(b'fake-local-probe:'+row['id'].encode())
            qa=dict(sha256=sha(file), reviewer='human', evidence='inspected actual fixture clip', request_sha256=row['request_sha256'],
                    speech=row['speech'], delivery=row['delivery'], no_extra_speech=True, phrase_complete=True,
                    speech_start=.75, speech_end=row['duration']-.75, continuity=True, ui_exact=True, no_extra_text=True, visible_lips_closed=True)
            qp=self.root/(row['id']+'-qa.json'); write_json(qp,qa)
            clips.append(dict(id=row['id'],path=str(file),sha256=sha(file),qa_file=str(qp)))
        return clips

    def test_l8_41_existing_montage_preserves_order_duration_and_audio(self):
        'L8.41'
        import vif_edit as E
        card=self.card(models=('seedance_2_0',)); self.refs(card)
        pack=U.package(card,self.manifest,self.out,self.state); clips=self.clips(pack)
        durations={Path(c['path']).name:r['duration'] for c,r in zip(clips,pack['clips'])}
        def probe(file):
            return dict(duration=durations[Path(file).name],video=dict(width=90,height=160),audio=dict(duration=durations[Path(file).name]))
        with patch.object(E,'probe',side_effect=probe):
            result=A.assemble(pack,clips,'seedance_2_0',self.out)
        self.assertEqual(result['duration'], sum(durations.values()))
        timeline=read_json(result['timeline'])
        self.assertEqual([timeline['sources'][v['src']]['path'] for v in timeline['video']], [c['path'] for c in clips])
        self.assertEqual(len(timeline['audio']), len(clips))
        self.assertEqual(timeline['audio'][1]['at'], pack['clips'][0]['duration'])
        self.assertEqual(timeline['overlays'], [])
        with self.assertRaisesRegex(ValueError, 'order'):
            A.assemble(pack,list(reversed(clips)),'seedance_2_0',self.out)
        with patch.object(E,'probe',return_value=dict(duration=pack['clips'][0]['duration'],video=True,audio=None)), self.assertRaisesRegex(ValueError,'native audio'):
            A.assemble(pack,clips,'seedance_2_0',self.out)
        qa=read_json(clips[0]['qa_file']); qa['speech_end']=pack['clips'][0]['duration']; write_json(Path(clips[0]['qa_file']),qa)
        with patch.object(E,'probe',side_effect=probe), self.assertRaisesRegex(ValueError,'before the cut'):
            A.assemble(pack,clips,'seedance_2_0',self.out)

    def test_l8_42_separate_silent_broll_with_same_references(self):
        'L8.42'
        brief=self.brief(); brief['recording']['broll']=True
        card=U.build_story(brief); self.refs(card)
        rows=P.packages(card,self.manifest)
        self.assertEqual(rows[1]['speech'], '')
        self.assertNotEqual(rows[0]['id'], rows[1]['id'])
        self.assertEqual(rows[0]['input_map'], rows[1]['input_map'])
        self.assertEqual(rows[1]['request']['params']['sound'], 'off')
        self.assertIn('lips remain naturally closed', rows[1]['prompt'])
        import lesson_models as M
        spec=deepcopy(rows[1]['request']); spec['params']['sound']='on'
        with self.assertRaises(ValueError):
            M.plan(spec,self.out,self.state)

    def test_l8_43_package_matches_actual_request_and_requires_review(self):
        'L8.43'
        card=self.card(models=('seedance_2_0',)); self.refs(card)
        pack=U.package(card,self.manifest,self.out,self.state)
        row=pack['clips'][0]; batch=read_json(row['batch']); batch['path']=row['batch']
        self.assertEqual(row['prompt'], batch['items'][0]['prompt'])
        self.assertEqual(row['prompt_length'], len(row['request']['prompt']))
        self.assertEqual(batch['planning_status'], 'quote_required')
        self.assertIsNone(batch['est_credits'])
        with self.assertRaisesRegex(ValueError, 'request_review'):
            self.final(batch)
        import lesson_models as M
        spec=deepcopy(row['request']); spec['prompt'] += ' Add a visible AI label.'
        with self.assertRaisesRegex(ValueError, 'differs'):
            M.plan(spec,self.out,self.state)

    def test_final_gate_rechecks_sha_approval_and_complete_package(self):
        card=self.card(models=('seedance_2_0',)); self.refs(card)
        initial=U.package(card,self.manifest,self.out,self.state)
        pack=U.package(card,self.manifest,self.out,self.state,self.review(initial))
        row=pack['clips'][0]; batch=read_json(row['batch']); batch['path']=row['batch']
        self.assertEqual(len(self.final(batch)),64)
        self.mutate(lambda m:m['assets'][0]['approval'].update(verdict='blocked'))
        with self.assertRaises(ValueError):
            self.final(batch)
        self.refs(card)
        # Stripping route flags cannot erase the on-disk request contract.
        bad=deepcopy(batch); bad['items'][0].pop('ugc_contract'); bad['items'][0].pop('recipe')
        from provider_request import plan_hash
        bad['items'][0]['request_plan_sha256']=plan_hash(bad['items'][0])
        with self.assertRaisesRegex(ValueError, 'complete story contract'):
            self.final(bad)

    def test_cli_interview_plan_and_package(self):
        import vif
        brief=self.root/'brief.json'; write_json(brief,self.brief(models=('seedance_2_0',)))
        def cli(*args):
            with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
                code=vif.main(['ugc-story',*args,'--out',str(self.out),'--state',str(self.state)])
            return code, json.loads(out.getvalue()) if code==0 else None
        code,state=cli('interview','--file',str(self.root/'session.json'))
        self.assertEqual((code,state['question']['field']),(0,'product'))
        code,card=cli('plan','--brief',str(brief)); self.assertEqual(code,0)
        frozen=read_json(card['path']); self.refs(frozen)
        code,pack=cli('package','--file',card['path'],'--manifest',str(self.manifest))
        self.assertEqual((code,len(pack['clips'])),(0,2))

    def test_seed_is_idempotent_and_evidence_is_behavioral(self):
        from factory.tests.seed_lessons51_l8a import mark, ROWS
        from lesson_evidence import check
        import lessons
        original = lessons.registry()
        updated = mark(deepcopy(original))
        self.assertEqual(mark(deepcopy(updated)), updated)
        ids = {f'L8.{n}' for n, *_ in ROWS}
        self.assertEqual(len(ids), 28)
        self.assertEqual([r for r in updated['items'] if r['id'] not in ids], [r for r in original['items'] if r['id'] not in ids])
        self.assertEqual({r['id']: check(r) for r in updated['items'] if r['id'] in ids}, {iid: [] for iid in ids})

    def test_standard_and_omni_use_existing_lesson_adapter_and_final_gate(self):
        for model in ('kling3_0', 'kling_o3_image_reference'):
            card = self.card(models=(model,)); self.refs(card, frame=model=='kling3_0')
            initial = U.package(card, self.manifest, self.out, self.state)
            reviewed = U.package(card, self.manifest, self.out, self.state, self.review(initial))
            path = reviewed['clips'][0]['batch']; batch = read_json(path); batch['path'] = path
            self.assertEqual(len(self.final(batch)), 64)
        altered = deepcopy(batch)
        altered['items'][0]['params']['duration'] = 15
        from provider_request import plan_hash
        altered['items'][0]['request_plan_sha256'] = plan_hash(altered['items'][0])
        with self.assertRaisesRegex(ValueError, 'differs'):
            self.final(altered)

    def test_real_broll_observations_reject_speech_and_moving_lips(self):
        import vif_edit as E
        brief = self.brief(models=('seedance_2_0',)); brief['recording']['broll'] = True
        card = U.build_story(brief); self.refs(card)
        pack = U.package(card, self.manifest, self.out, self.state)
        row = next(r for r in pack['clips'] if r['broll'])
        file = self.root/'broll.mp4'; file.write_bytes(b'fake-probed-broll')
        qa = dict(sha256=sha(file), reviewer='human', evidence='test content inspection', request_sha256=row['request_sha256'],
                  speech='', delivery='SILENT', no_extra_speech=True, continuity=True, ui_exact=True, no_extra_text=True,
                  visible_lips_closed=True, audio_silent=True)
        qp = self.root/'broll-qa.json'; write_json(qp, qa)
        clip = dict(id=row['id'], path=str(file), sha256=sha(file), qa_file=str(qp))
        with patch.object(E, 'probe', return_value=dict(duration=row['duration'], video={'width':90,'height':160}, audio=None)):
            self.assertEqual(A.check_clip(row, clip)['id'], row['id'])
            for field, value in [('speech', 'Extra dialogue'), ('visible_lips_closed', False), ('audio_silent', False)]:
                write_json(qp, dict(qa, **{field:value}))
                with self.assertRaises(ValueError):
                    A.check_clip(row, clip)

    @unittest.skipUnless(os.environ.get('FACTORY_TEST_FFMPEG') == '1' and shutil.which('ffmpeg') and shutil.which('ffprobe'),
                         'ffmpeg/ffprobe unavailable in offline w8; Claude enables FACTORY_TEST_FFMPEG=1 for real MP4 integration')
    def test_real_mp4_assembly(self):
        card=self.card(models=('seedance_2_0',)); self.refs(card)
        pack=U.package(card,self.manifest,self.out,self.state); clips=self.clips(pack)
        for i, (clip,row) in enumerate(zip(clips,pack['clips'])):
            duration=row['duration']
            subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i',f'color=c={"red" if i==0 else "blue"}:s=90x160:r=30',
                            '-f','lavfi','-i',f'sine=frequency={440+i*440}:sample_rate=48000','-t',str(duration),
                            '-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac',clip['path']],check=True,capture_output=True)
            clip['sha256']=sha(clip['path'])
            qa=read_json(clip['qa_file']); qa['sha256']=clip['sha256']; write_json(Path(clip['qa_file']),qa)
        result=A.assemble(pack,clips,'seedance_2_0',self.out,render=True)
        self.assertTrue(result['rendered'])
        self.assertEqual(result['duration'],sum(r['duration'] for r in pack['clips']))
        samples=[]
        for second in (1,pack['clips'][0]['duration']+1):
            raw=subprocess.run(['ffmpeg','-v','error','-ss',str(second),'-i',result['video'],'-frames:v','1',
                                '-vf','scale=1:1','-pix_fmt','rgb24','-f','rawvideo','pipe:1'],check=True,capture_output=True).stdout
            samples.append(raw[:3])
        self.assertGreater(samples[0][0],samples[0][2])
        self.assertGreater(samples[1][2],samples[1][0])


if __name__ == '__main__':
    unittest.main()
