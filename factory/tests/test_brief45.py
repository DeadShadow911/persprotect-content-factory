"""BRIEF-45: lesson 5 (text on a surface) — local routes, fake transport, no network or generation."""
from copy import deepcopy
import json
import os
import re
from pathlib import Path
from unittest.mock import patch

from factory.tests.test_brief38 import Base
from core import read_json, write_json
from prompt_builder import load_presets
import surfaces as S

LONG_HOOK = 'H003'   # 20 words in the bank: the lesson asks for 3–10
TRIO = ['fridge_sticky', 'notes_app', 'wet_sand']   # household / interfaces / nature
JOB = 'cafe0001-0000-4000-8000-000000000001'
FOREIGN = 'cafe0002-0000-4000-8000-000000000002'
EVIDENCE = 'Max: прочитал все промпты целиком'
STEP_KEYS = list(S.STEPS)
FULL_ANSWERS = {'product': 'spam_calls', 'audience': 'woman_55', 'message': 'H001', 'surfaces': TRIO, 'mood': 'warm_morning',
                'material': 'default', 'ratio': '4:5', 'constraints': ['no_face']}


def payload_of(item):
    return dict(item.get('params') or {}, aspect_ratio=item['ratio'], prompt=item['prompt'])


class Brief45(Base):
    def setUp(self):
        super().setUp()
        # The catalogue carries Max's dated decisions of 19.10.2026 (closed surfaces opened): the clock must not stand before them.
        clock = patch.dict(os.environ, FACTORY_NOW='2026-10-20T12:00:00+03:00')
        clock.start()
        self.addCleanup(clock.stop)
        self.p = load_presets()

    def plan3(self, **kw):
        spec = dict(hook='H001', surfaces=list(TRIO), persona='woman_55')
        spec.update(kw)
        return S.plan(self.p, spec, self.out, self.state)

    def gate(self, item):
        """The generator gate for a surface item: all checks run, provenance is never granted, Max's review lets it through."""
        import provider_request as G
        from hf_cli import ArgError
        self.assertFalse(G.static_prompt(item))
        with self.assertRaises(ArgError):
            G.check_text(item['model'], payload_of(item), item)
        reviewed = dict(item, request_review=S.review_record(item, 'Max', EVIDENCE))
        G.check_text(item['model'], payload_of(item), reviewed)
        return True

    def test_catalogue_valid_and_covers_every_lesson_surface(self):
        'L5.2 L5.3 L5.4 L5.5 L5.6 L5.7 L5.8 L5.25'
        cat = S.catalogue()
        errors = S.validate_catalogue(cat)
        self.assertEqual(errors, [])
        ids = {r['id'] for r in cat['surfaces']}
        lesson = {'interfaces': ['notes_app', 'social_post', 'system_dialog', 'message_thread', 'push_notification'],
                  'household': ['fridge_sticky', 'store_receipt', 'food_packaging', 'polaroid_frame', 'old_newspaper', 'boarding_pass', 'torn_notebook_page'],
                  'city': ['billboard', 'road_marking', 'pole_sticker', 'shop_sign', 'sidewalk_chalk', 'protest_banner'],
                  'nature': ['wet_sand', 'sky_clouds', 'ice_surface', 'wood_carving', 'water_surface'],
                  'body': ['forearm_tattoo', 'back_skin', 'belly_skin', 'palms', 'face_skin', 'legs_skin', 'clothing_print'],
                  'unusual': ['fogged_mirror', 'snow_footprints', 'lipstick_print', 'object_assembly'],
                  'plain': ['plain_backdrop']}
        by_id = {r['id']: r for r in cat['surfaces']}
        for category, names in lesson.items():
            for name in names:
                self.assertIn(name, ids)
                self.assertEqual(by_id[name]['category'], category)
        self.assertTrue(all(e['surface'] in ids for e in cat['lesson_examples']))
        rows = S.surfaces()
        self.assertEqual(set(rows), ids)
        self.assertTrue(all(S.decision_for(cat, r) for r in rows.values() if S.blocking_risks(r)))   # every opened risk has Max's dated decision
        self.assertTrue(all(cat['categories'][r['category']]['why_ru'] for r in rows.values()))
        # Policy is code: a blocking risk can only be relaxed by a dated Max decision; prose edits never unlock a surface.
        forged = deepcopy(cat)
        forged['max_decisions'] = {}                                                       # without Max's dated decisions
        for row in forged['surfaces']:
            if row['id'] == 'face_skin':
                row['status'] = 'active'; row['risk'] = []
        self.assertTrue(any('no dated Max decision' in e for e in S.validate_catalogue(forged)))
        self.assertFalse(S.usable(forged, next(r for r in forged['surfaces'] if r['id'] == 'face_skin')))
        for bad_decision in ('99.99.9999 Max: ok', '31.12.2099 Max: ok', '09.10.2026 ok без имени'):
            forged['max_decisions'] = {'face_skin': bad_decision}
            self.assertFalse(S.usable(forged, next(r for r in forged['surfaces'] if r['id'] == 'face_skin')), bad_decision)
        forged['max_decisions'] = {'face_skin': '07.10.2026 Max: разрешаю лицо для теста'}
        self.assertEqual([e for e in S.validate_catalogue(forged) if 'face_skin' in e], [])
        for broken_patterns in (['idiot'], ['\bidiot('], []):
            forged = deepcopy(cat); forged['shame_patterns'] = broken_patterns
            self.assertTrue(any(e.startswith('shame_patterns:') for e in S.validate_catalogue(forged)), broken_patterns)
        for sid, prose in (('fridge_sticky', 'a close portrait with ink on the cheek'), ('palms', 'a close portrait with ink on the cheek'),
                           ('forearm_tattoo', 'ink on an adult thigh framed without a face'), ('clothing_print', 'a shirt framed below the chin'),
                           ('notes_app', 'a generic desktop system dialog window on a plain screen'), ('message_thread', 'a notification banner on a locked phone'),
                           ('social_post', 'a thermal receipt with prices on a plain screen')):
            relabelled = deepcopy(cat)
            for row in relabelled['surfaces']:
                if row['id'] == sid:
                    row['setting'] = prose
            self.assertTrue(any(e.startswith(sid + ':') and 'scene type' in e for e in S.validate_catalogue(relabelled)), sid)
        self.assertEqual([e for e in errors if e.startswith(('face_skin:', 'system_dialog:', 'store_receipt:', 'push_notification:'))], [])   # their own scene words stay allowed

    def test_every_usable_surface_passes_the_final_gate(self):
        'L5.2 L5.5 L5.6 L5.8 L5.11'
        from lesson_models import visible_strings
        cat = S.catalogue()
        usable = [r for r in cat['surfaces'] if S.usable(cat, r)]
        self.assertGreaterEqual(len(usable), 30)

        def through(item):
            try:
                return self.gate(item) and visible_strings(item['prompt']) == [item['hook']]
            except (ValueError, AssertionError) as exc:
                return str(exc)
        plans = [S.plan(self.p, dict(hook='H001', surfaces=[row['id']], persona=persona), self.out, self.state, write=False)
                 for row in usable for persona in (None, 'woman_55')]
        results = [(plan['items'][0]['surface_id'], plan['items'][0]['persona'], through(plan['items'][0])) for plan in plans]
        self.assertEqual(len(results), 2 * len(usable))
        self.assertEqual([r for r in results if r[2] is not True], [])

    def test_plan_three_surfaces_and_prompt_components(self):
        'L5.1 L5.11 L5.17 L5.22 L5.23'
        batch = self.plan3()
        items = batch['items']
        self.assertEqual(len(items), 3)
        self.assertEqual(len({i['category'] for i in items}), 3)
        self.assertEqual([i['copy'] for i in items], [{'hook': self.p['hooks'][0]['text']}] * 3)
        cat = S.catalogue()
        for item in items:
            row = item['effective_snapshot']['surface']['row']
            surface = item['effective_snapshot']['surface']
            prompt = item['prompt']
            rendered = S.render(self.p, item['effective_snapshot'])
            self.assertEqual(rendered, item['prompt'])
            self.assertEqual(prompt.count('"' + item['hook'] + '"'), 1)
            self.assertIn('appears once', prompt)
            self.assertIn(cat['moods'][surface['mood']]['prompt'][1:], prompt)
            for part in (row['setting'], row['text_zone'], row['interaction'], row['camera'][1:], cat['materials'][surface['material']]['prompt'],
                         cat['letterforms'][surface['letterform']], 'accurate spelling', 'strong contrast', 'focal hierarchy',
                         'realistic lighting', 'no logos', 'no watermarks', 'no AI labels', item['ratio'] + ' frame', 'Woman 60-72'):
                self.assertIn(part, prompt)
            self.assertEqual(S.framework_terms(cat, prompt), [])
            self.assertEqual(item['model'], 'chatgpt_imagegen')
            self.assertEqual(item['est_credits'], 0)
            self.assertTrue(3 <= S.word_count(item['hook']) <= 10)
            self.assertTrue(item['requires_request_review'])
        self.assertEqual(len({i['prompt'] for i in items}), 3)
        self.assertEqual(batch['surface_plan']['technique'], 'curiosity_gap')
        self.assertIn('surface review', batch['next'])
        self.assertTrue((self.out / batch['batch_id'] / 'batch.json').is_file())

    def test_long_hook_refused_with_shorter_bank_alternatives_nearest_in_meaning(self):
        'L5.1 L5.16'
        hook = S.resolve_hook(self.p, LONG_HOOK)
        self.assertGreater(S.word_count(hook['text']), 10)
        with self.assertRaisesRegex(ValueError, 'Shorter bank hooks') as ctx:
            self.plan3(hook=LONG_HOOK)
        offered = [h for h in re.findall(r'\bH\d{3}\b', str(ctx.exception)) if h != LONG_HOOK]
        shorter = S.shorter(self.p, hook)
        self.assertEqual([h['id'] for h in shorter], offered)
        self.assertTrue(1 <= len(shorter) <= 3)
        self.assertTrue(all(3 <= S.word_count(h['text']) <= 10 and h['angle'] == hook['angle'] for h in shorter))
        base = S.content_words(hook['text'])
        self.assertTrue(all(h['overlap'] == len(base & S.content_words(h['text'])) and (h['overlap'] >= 2 or (h['overlap'] >= 1 and h['type'] == hook['type'])) for h in shorter))
        overlaps = [h['overlap'] for h in shorter]
        self.assertEqual(overlaps, sorted(overlaps, reverse=True))
        self.assertTrue(all(S.plannable(self.p, h) for h in shorter))
        with self.assertRaises(ValueError):
            S.resolve_hook(self.p, 'Buy now, your data is gone forever')
        with self.assertRaisesRegex(ValueError, 'cannot be hook-only copy'):   # a shame-reading bank hook never reaches a plan or a recommendation
            self.plan3(hook='H004')
        self.assertFalse(S.plannable(self.p, S.resolve_hook(self.p, 'H004')))
        self.assertNotIn('H004', [h['id'] for h in S.bank(self.p, 'spam_calls')])
        self.assertEqual(S.tone_findings({'hook': S.resolve_hook(self.p, 'H149')['text']}), [])   # "harder to fool" is not shaming the reader
        self.assertTrue(S.plannable(self.p, S.resolve_hook(self.p, 'H149')))

    def test_three_clearly_different_surfaces(self):
        'L5.17 L5.8'
        with self.assertRaisesRegex(ValueError, 'listed twice'):
            self.plan3(surfaces=['fridge_sticky', 'fridge_sticky', 'notes_app'])
        with self.assertRaisesRegex(ValueError, 'one sample or exactly 3'):
            self.plan3(surfaces=['fridge_sticky', 'notes_app'])
        same_category = self.plan3(surfaces=['fridge_sticky', 'polaroid_frame', 'notes_app'])   # the lesson's "clearly different" is the human's judgment: noted, not refused
        self.assertEqual(len(same_category['items']), 3)
        self.assertTrue(any('share one category' in n for n in same_category['surface_plan']['notes']))
        same_tier = self.plan3(surfaces=['neon_sign', 'wet_sand', 'fogged_mirror'])
        self.assertEqual(len(same_tier['items']), 3)
        self.assertTrue(any('share one tier' in n for n in same_tier['surface_plan']['notes']))
        clean = self.plan3()
        self.assertEqual(clean['surface_plan']['notes'], [])
        sample = self.plan3(surfaces=['neon_sign'])
        self.assertEqual([i['surface_id'] for i in sample['items']], ['neon_sign'])
        mirror = self.plan3(surfaces=['fogged_mirror'])
        self.assertEqual(mirror['items'][0]['category'], 'unusual')
        self.assertIn('wiped into the condensation', mirror['items'][0]['prompt'])

    def test_incompatible_material_refused_with_three_believable_alternatives(self):
        'L5.19'
        cat = S.catalogue()
        with self.assertRaisesRegex(ValueError, 'not physically believable') as ctx:
            self.plan3(surfaces=['wood_carving'], material='digital')
        row = S.get('wood_carving')
        alternatives = S.alternatives(cat, row, 'digital')
        self.assertEqual([a['material'] for a in alternatives], ['carved', 'paint', 'marker'])
        self.assertIn('wood_carving:carved; wood_carving:paint; wood_carving:marker', str(ctx.exception))
        neon = S.alternatives(cat, S.get('neon_sign'), 'chalk')
        self.assertEqual(len(neon), 3)
        self.assertTrue(all(a['material'] in S.get(a['surface'])['materials'] for a in neon))
        with self.assertRaisesRegex(ValueError, 'letterform'):
            self.plan3(surfaces=['wood_carving'], material='carved', letterform='script')
        batch = self.plan3(surfaces=['wood_carving'], material='paint', letterform='script', texture='rough')
        surface = batch['items'][0]['effective_snapshot']['surface']
        self.assertEqual((surface['material'], surface['letterform'], surface['texture']), ('paint', 'script', 'rough'))
        per_surface = self.plan3(material={'fridge_sticky': 'pen', 'notes_app': 'digital', 'wet_sand': 'carved'})
        self.assertEqual([i['effective_snapshot']['surface']['material'] for i in per_surface['items']], ['pen', 'digital', 'carved'])
        ships = self.plan3(surfaces=['satellite_view'])
        self.assertIn('made of cargo ships', ships['items'][0]['prompt'])

    def test_ratio_default_recommendation_and_16_9_refused(self):
        'L5.20'
        batch = self.plan3()
        self.assertEqual({i['ratio'] for i in batch['items']}, {'4:5'})
        with self.assertRaisesRegex(ValueError, '16:9'):
            self.plan3(ratio='16:9')
        with self.assertRaises(ValueError):
            self.plan3(ratio='3:2')
        options = S.options_for(self.p, S.catalogue(), 'ratio', {}, self.state, self.out)
        self.assertEqual([o['value'] for o in options if o.get('recommended')], ['4:5'])
        self.assertTrue(any('Nano Banana' in o['label_ru'] for o in options if o['value'] == '16:9'))   # Max 19.10: offered, with its renderer
        vertical = self.plan3(ratio='9:16')
        self.assertTrue(all(i['id'].endswith('_9x16') for i in vertical['items']))
        forged = deepcopy(S.catalogue())
        forged['ratio']['allowed'].append('21:9')
        with self.assertRaises(ValueError):
            S.check_ratio(forged, '21:9')                                          # outside the inventory even if the catalogue lists it
        self.assertTrue(any('static inventory' in e for e in S.validate_catalogue(forged)))

    def test_constraints_reach_prompt_and_face_conflict_is_refused(self):
        'L5.21'
        batch = self.plan3(constraints=['no_face', 'clear_zone_top_right', 'warm_neutral_palette', 'no_stock_gloss'])
        prompt = batch['items'][0]['prompt']
        for part in ('No visible face anywhere in the frame', 'upper-right area clean and empty', 'Warm neutral colours', 'no polished stock-photo styling'):
            self.assertIn(part, prompt)
        with self.assertRaisesRegex(ValueError, 'unknown constraint'):
            self.plan3(constraints=['discount_badge'])
        with self.assertRaises(ValueError):
            S.check_constraints(S.catalogue(), [dict(S.get('face_skin', planning=False), status='active')], ['no_face'])
        banner = self.plan3(surfaces=['protest_banner'], constraints=['no_face'])
        self.assertEqual(banner['items'][0]['surface_id'], 'protest_banner')

    def test_needs_max_decision_surfaces_are_refused_until_decided(self):
        'L5.3 L5.4 L5.7'
        undecided = S.catalogue()
        undecided['max_decisions'] = {}
        for sid in ('system_dialog', 'push_notification', 'store_receipt', 'face_skin', 'legs_skin', 'back_skin', 'belly_skin'):
            with self.subTest(sid=sid):
                self.assertEqual(self.plan3(surfaces=[sid])['items'][0]['surface_id'], sid)        # opened by Max on 19.10.2026
                self.assertFalse(S.usable(undecided, S.get(sid, planning=False)))                # without his dated decision: closed
                future = dict(undecided, max_decisions={sid: '21.10.2026 Max: разрешаю'})
                self.assertFalse(S.usable(future, S.get(sid, planning=False)))                   # a decision dated after today does not count
        for sid in ('palms', 'clothing_print', 'forearm_tattoo', 'message_thread', 'social_post'):
            with self.subTest(sid=sid):
                self.assertEqual(self.plan3(surfaces=[sid])['items'][0]['surface_id'], sid)
        self.assertEqual(self.plan3(surfaces=['forearm_tattoo'])['items'][0]['risk_flags'], ['skin_closeup_review'])

    def test_final_gate_review_ledger_and_tampering(self):
        'L5.11 L5.12 L5.21 L5.22'
        import provider_request as G
        import concepts
        from outputs import copy_policy
        from lessons_static import validate_sources
        from hf_cli import ArgError
        import lint
        batch = self.plan3()
        bdir = self.out / batch['batch_id']
        for item in batch['items']:
            self.assertEqual(concepts.conflict_flags(self.p, item), [])
            self.assertEqual(copy_policy(item), [])
            self.gate(item)
        self.assertEqual(lint.lint_batch(batch)['blocks'], 0)
        # Nothing reaches the executors before Max's review is on the items and in the ledger.
        with self.assertRaisesRegex(ValueError, 'no matching Max review'):
            validate_sources(batch, self.out, self.state)
        for reviewer, evidence in (('Codex', EVIDENCE), ('Claude agent', EVIDENCE), ('Max', 'x'), ('Max', '   ')):
            with self.assertRaises(ValueError):
                S.review_items(bdir, self.state, reviewer, evidence)
        with patch.dict('os.environ', FACTORY_UNATTENDED='1'):
            with self.assertRaises(ValueError):
                S.review_items(bdir, self.state, 'Max', EVIDENCE)
        reviewed = S.review_items(bdir, self.state, 'Max', EVIDENCE)
        self.assertEqual(reviewed['reviewed'], [i['id'] for i in batch['items']])
        saved = read_json(bdir / 'batch.json')
        ledger = read_json(self.state / 'prompt-reviews.json')
        self.assertEqual(len(ledger), 3)
        self.assertTrue(S.verify_batch(saved, self.state))
        validate_sources(saved, self.out, self.state)
        for item in saved['items']:
            G.check_text(item['model'], payload_of(item), item)
            with self.assertRaises(ArgError):
                G.check_text(item['model'], dict(payload_of(item), prompt=item['prompt'] + ' and the words buy now'), item)
        # A review written into batch.json by hand (no ledger record, agent name, short evidence, other time) does not send.
        forged = deepcopy(saved)
        forged['items'][0]['request_review'] = S.review_record(forged['items'][0], 'Max', 'Max: подделка в batch.json без реестра')
        with self.assertRaisesRegex(ValueError, 'no matching Max review'):
            validate_sources(forged, self.out, self.state)
        forged = deepcopy(saved)
        forged['items'][0]['request_review']['reviewed_at'] = '2000-01-01T00:00:00+03:00'
        with self.assertRaisesRegex(ValueError, 'no matching Max review'):
            validate_sources(forged, self.out, self.state)
        forged = deepcopy(saved)
        forged['items'][0]['request_review']['reviewer'] = 'Codex'
        self.assertIn('surface_review', concepts.conflict_flags(self.p, forged['items'][0]))
        with self.assertRaises(ValueError):
            validate_sources(forged, self.out, self.state)
        # Ordinary batches are untouched by the ledger: no surface items, no state, corrupted drafts file.
        ordinary = dict(saved, items=[dict(i, effective_snapshot={k: v for k, v in i['effective_snapshot'].items() if k != 'surface'}) for i in saved['items']])
        self.assertTrue(S.verify_batch(ordinary, None))
        write_json(self.state / 'surface-drafts.json', {'broken': True})
        self.assertTrue(S.verify_batch(ordinary, self.state))
        with self.assertRaises(ValueError):
            S.verify_batch(saved, None)
        item = saved['items'][0]
        bad = deepcopy(item); bad['prompt'] = bad['prompt'].replace('appears once', 'appears twice')
        self.assertIn('surface_contract', concepts.conflict_flags(self.p, bad))
        with self.assertRaises(ValueError):
            G.static_prompt(bad)
        bad = deepcopy(item); bad['effective_snapshot']['surface']['row']['setting'] = 'a fridge with a note reading BONUS'
        bad['prompt'] = S.render(self.p, bad['effective_snapshot'])
        self.assertIn('surface_catalogue', concepts.conflict_flags(self.p, bad))
        bad = deepcopy(item); bad['copy'] = {'hook': item['hook'], 'cta': 'Start now'}; bad['effective_snapshot']['copy'] = deepcopy(bad['copy'])
        self.assertIn('surface_contract', concepts.conflict_flags(self.p, bad))
        bad = deepcopy(item); bad['effective_snapshot']['surface']['material'] = 'digital'
        bad['prompt'] = S.render(self.p, bad['effective_snapshot'])
        self.assertIn('surface_compatibility', concepts.conflict_flags(self.p, bad))
        bad = deepcopy(item); bad['effective_snapshot']['surface']['mood'] = 'nostalgic_film'
        bad['prompt'] = S.render(self.p, bad['effective_snapshot'])
        self.assertIn('surface_catalogue', concepts.conflict_flags(self.p, bad))
        bad = deepcopy(item); bad['prompt'] = bad['prompt'] + ' Built on the curiosity gap.'
        self.assertIn('surface_framework_terms', concepts.conflict_flags(self.p, bad))
        self.assertFalse(G.snapshot_provenance(item, self.p))
        broken = deepcopy(S.catalogue()); broken['shame_patterns'] = []
        with patch.object(S, 'catalogue', return_value=broken):            # broken tone rules close the factory instead of passing everything
            with self.assertRaisesRegex(ValueError, 'tone gate'):
                self.plan3(hook='H001')
            self.assertEqual(concepts.conflict_flags(self.p, item), ['surface_contract'])
            with self.assertRaises(ValueError):
                G.static_prompt(item)
            self.assertTrue(any(e.startswith('shame_patterns:') for e in S.validate_catalogue(broken)))
        noid = deepcopy(saved); noid['items'][0].pop('id')
        with self.assertRaisesRegex(ValueError, 'without an id'):
            S.verify_batch(noid, self.state)
        for reviewer in (None, False, 42, ''):
            with self.assertRaises(ValueError):
                S.check_reviewer(reviewer, EVIDENCE)
        with self.assertRaises(ValueError):
            S.check_reviewer('Max', None)
        # Catalogue or draft prose with dictated text, brands, authority, bodies, faces or interfaces: refused before any review.
        for setting, people in (('a yellow sticky note with BUY NOW displayed prominently', 'none'), ('a yellow sticky note bearing buy now in large type', 'none'),
                                ('a yellow sticky note decorated with buy now lettering', 'none'), ('a Gmail inbox on a yellow sticky note', 'none'),
                                ('a doctor in uniform holding a yellow sticky note', 'none'), ('a police officer holding a yellow sticky note', 'none'),
                                ('an adult face in soft light with ink on the cheek', 'none'), ('a close portrait with ink on the cheek', 'none'),
                                ('an adult thigh framed without a face', 'body'), ('a generic desktop system dialog window on a plain screen', 'none')):
            with self.subTest(setting=setting):
                forged = deepcopy(item)
                row = forged['effective_snapshot']['surface']['row']
                row['setting'] = setting; row['people'] = people
                forged['effective_snapshot']['surface']['source'] = 'draft'
                forged['effective_snapshot']['surface']['review'] = dict(reviewer='Max', reason='ok', row_sha256=S.digest(S.frozen_row(row)))
                forged['prompt'] = S.render(self.p, forged['effective_snapshot'])
                self.assertIn('surface_review', concepts.conflict_flags(self.p, forged))
                with self.assertRaises(ValueError):
                    G.static_prompt(forged)
                edited = deepcopy(item)
                edited['effective_snapshot']['surface']['row']['setting'] = setting
                edited['prompt'] = S.render(self.p, edited['effective_snapshot'])
                self.assertIn('surface_catalogue', concepts.conflict_flags(self.p, edited))
                with patch.object(S, 'catalogue', return_value=deepcopy(S.catalogue())) as fake:
                    fake.return_value['surfaces'] = [dict(r, setting=setting) if r['id'] == 'fridge_sticky' else r for r in fake.return_value['surfaces']]
                    self.assertIn('surface_catalogue', concepts.conflict_flags(self.p, edited))
        # Content-clean prose is still a scene decision: the catalogue scene is frozen in code, so an edited JSON row never plans or passes.
        clean = deepcopy(item)
        clean['effective_snapshot']['surface']['row']['setting'] = 'a quiet desk with a plain note'
        clean['prompt'] = S.render(self.p, clean['effective_snapshot'])
        self.assertIn('surface_review', concepts.conflict_flags(self.p, clean))       # Max reviewed another prompt: the review no longer holds
        clean.pop('request_review')
        self.assertIn('surface_catalogue', concepts.conflict_flags(self.p, clean))
        with patch.object(S, 'catalogue', return_value=deepcopy(S.catalogue())) as fake:
            fake.return_value['surfaces'] = [dict(r, setting='a quiet desk with a plain note') if r['id'] == 'fridge_sticky' else r for r in fake.return_value['surfaces']]
            self.assertEqual(concepts.conflict_flags(self.p, clean), ['surface_catalogue'])
            with self.assertRaises(ValueError):
                G.static_prompt(clean)
            with self.assertRaisesRegex(ValueError, 'policy snapshot'):
                S.plan(self.p, dict(hook='H001', surfaces=['fridge_sticky']), self.out, None, write=False)
            self.assertEqual(S.freeze_table()['drift'], ['fridge_sticky'])
        self.assertEqual(S.freeze_table()['drift'], [])
        for sid, change in (('forearm_tattoo', dict(setting='a close view of an adult abdomen with ink across it', people='body')),
                            ('notes_app', dict(setting='a generic desktop modal window with accept and cancel buttons')),
                            ('palms', dict(setting='no face is left unmarked by ink in this close-up')),
                            ('wet_sand', dict(setting='an adult torso lying on wet sand')), ('forearm_tattoo', dict(people='none'))):
            with self.subTest(sid=sid, change=change):
                with patch.object(S, 'catalogue', return_value=deepcopy(S.catalogue())) as fake:
                    fake.return_value['surfaces'] = [dict(r, **change) if r['id'] == sid else r for r in fake.return_value['surfaces']]
                    self.assertTrue(any(e.startswith(sid + ':') for e in S.validate_catalogue(fake.return_value)))
                    with self.assertRaises(ValueError):
                        self.plan3(surfaces=[sid])

    def test_ratios_2x3_and_16x9_by_renderer(self):
        'L5.20'
        tall = S.plan(self.p, dict(hook='H001', surfaces=['fridge_sticky'], ratio='2:3'), self.out, self.state, write=False)
        self.assertEqual((tall['items'][0]['ratio'], tall['items'][0]['model']), ('2:3', 'chatgpt_imagegen'))
        wide = S.plan(self.p, dict(hook='H001', surfaces=['fridge_sticky'], ratio='16:9', model='nano_banana_2'), self.out, self.state, write=False)
        self.assertEqual(wide['items'][0]['ratio'], '16:9')                            # Nano Banana takes 16:9 as aspect_ratio
        with self.assertRaises(ValueError):
            S.plan(self.p, dict(hook='H001', surfaces=['fridge_sticky'], ratio='16:9'), self.out, self.state, write=False)   # ChatGPT is at most 3:2
        with self.assertRaises(ValueError):
            S.plan(self.p, dict(hook='H001', surfaces=['fridge_sticky'], ratio='16:9', route='overlay'), self.out, self.state, write=False)
        with self.assertRaises(ValueError):
            S.plan(self.p, dict(hook='H001', surfaces=['fridge_sticky'], ratio='21:9'), self.out, self.state, write=False)

    def test_hook_psychology_specificity_bridge_and_loss_fit_are_read_and_gated(self):
        'L5.14'
        offered = S.hooks(self.p, 'spam_calls', 'woman_55')
        first = offered['five'][0]['psychology']
        self.assertEqual(first['specific'], ['10', 'number', 'phone'])                # H088: a number and named data make it concrete
        exposed = S.psychology(S.catalogue(), dict(id='H001', text='Getting spam calls? Check if your info was exposed', angle='spam_calls'), cta='Take the free check')
        self.assertEqual((exposed['loss'], exposed['loss_fit'], exposed['bridge_in_hook'], exposed['bridge_in_cta']),
                         (['exposed'], 'appropriate', ['check'], ['check']))         # loss names the angle's harm; the bridge is the check
        dnc = S.psychology(S.catalogue(), dict(text="Do Not Call can't stop scammers. Here's why.", angle='scammers'))
        self.assertEqual((dnc['bridge_in_hook'], dnc['bridge_negated']), ([], ['stop']))   # a negated action is pain, not the bridge
        odd = S.psychology(S.catalogue(), dict(text='Scammers check your address first', angle='scammers'))
        self.assertEqual((odd['bridge_in_hook'], odd['bridge_unknown']), ([], ['check']))  # someone else's action: left unknown
        bank = {h['id']: h for h in S.bank(self.p)}
        for hid in ('H086', 'H122', 'H124'):                                         # negation or the viewer's own futile action: not the bridge
            self.assertEqual(S.psychology(S.catalogue(), bank[hid])['bridge_in_hook'], [], hid)
        self.assertEqual(S.psychology(S.catalogue(), bank['H108'])['action_role'], 'bridge')
        cues = set(S.catalogue()['psychology_cues']['bridge'])
        unread = [h['id'] for h in S.bank(self.p) if cues & {w.lower().strip("'’,.!?-") for w in h['text'].split()}
                  and S.psychology(S.catalogue(), h)['action_role'] == 'unknown']
        self.assertEqual(unread, [])                                                 # every current bank line with an action word is reviewed
        scare = dict(id='HX', text='You could lose everything you love tonight', angle='spam_calls', type='fear_warning')
        self.assertEqual(S.psychology(S.catalogue(), scare)['loss_fit'], 'not_the_angle_harm')
        self.assertFalse(S.plannable(self.p, scare))                                 # loss aversion only when appropriate: refused
        self.assertTrue(all(h['psychology']['loss_fit'] != 'not_the_angle_harm' for t in offered['techniques'].values() for h in t['hooks']))

    def test_hooks_cover_five_techniques_fill_shortages_and_pass_the_plan_gates(self):
        'L5.14 L5.16'
        result = S.hooks(self.p, 'spam_calls', 'woman_55')
        self.assertEqual([h['technique'] for h in result['five']], ['curiosity_gap', 'pain_dream', 'value_framing', 'identity_trigger', 'pattern_disruption'])
        self.assertTrue(all(3 <= h['words'] <= 10 for h in result['five']))
        self.assertEqual(result['shortage'], [])
        self.assertTrue(all(any(h['id'] == row['id'] for h in result['techniques'][S.technique_of(S.catalogue(), row)]['hooks'])
                            for row in S.bank(self.p, 'spam_calls') if S.fits_length(S.catalogue(), row['text'])))
        for angle in self.p['angles']:
            with self.subTest(angle=angle):
                offered = S.hooks(self.p, angle)
                self.assertGreaterEqual(len(offered['five']), 3)
                for h in offered['five']:
                    plan = S.plan(self.p, dict(hook=h['id'], surfaces=['fridge_sticky']), self.out, self.state, write=False)
                    self.assertEqual(plan['items'][0]['hook_id'], h['id'])
        thin = S.hooks(self.p, 'identity_theft')
        self.assertTrue(thin['shortage'])
        self.assertIn('Нехватка строк банка', thin['note'])
        self.assertTrue(all(S.plannable(self.p, S.resolve_hook(self.p, h['id'])) for h in thin['five']))
        spam = S.hooks(self.p, 'spam_calls')
        self.assertNotIn('H004', [h['id'] for h in spam['five']] + [h['id'] for t in spam['techniques'].values() for h in t['hooks']])
        with self.assertRaises(ValueError):
            S.hooks(self.p, 'spam_calls', technique='scarcity')
        findings = S.tone_findings({'hook': 'Only an idiot ignores this'})
        self.assertEqual([f['rule'] for f in findings], ['shame_manipulation'])
        self.assertEqual([f['rule'] for f in S.tone_findings({'hook': 'F*CK SPAM CALLS'})], ['profanity'])
        self.assertEqual(S.tone_findings({'hook': "If a scammer found you, it's not your fault."}), [])
        self.assertEqual(S.tone_findings({'hook': self.p['hooks'][0]['text']}), [])
        import lint
        batch = self.plan3()
        batch['items'][0]['copy'] = {'hook': 'You are a loser without this'}
        self.assertGreater(lint.lint_batch(batch)['blocks'], 0)

    def test_surface_examples_adapt_to_the_angle_and_persona_with_the_reason(self):
        'L5.13'
        m1 = S.interview(self.p, {'product': 'spam_calls', 'audience': 'mom_38'}, self.state, self.out)['examples'][0]['value']
        guardian = S.interview(self.p, {'product': 'spam_calls', 'audience': 'mom_38', 'message': m1}, self.state, self.out)['examples']
        m2 = S.interview(self.p, {'product': 'scammers', 'audience': 'widower_62'}, self.state, self.out)['examples'][0]['value']
        night = S.interview(self.p, {'product': 'scammers', 'audience': 'widower_62', 'message': m2}, self.state, self.out)['examples']
        self.assertNotEqual([e['value'] for e in guardian], [e['value'] for e in night])
        self.assertIn('bills', guardian[0]['audience_fit'])                            # her dossier situation: sorting a parent's mail and bills
        self.assertTrue(any('night' in e['audience_fit'] for e in night))
        self.assertTrue(all(e['fit_ru'] for e in guardian))                            # every example says why (or that it is the contrast)
        self.assertEqual(len({e['tier'] for e in guardian}), 3)                       # still the three tiers of the lesson
        self.assertEqual(S.validate_catalogue(), [])

    def test_interview_eight_steps_memory_vague_answers_and_three_prompts(self):
        'L5.13 L5.15 L5.16 L5.18 L5.19'
        first = S.interview(self.p, {}, self.state, self.out)
        self.assertEqual((first['step'], first['of'], first['key'], first['done']), (1, 8, 'product', False))
        self.assertTrue(3 <= len(first['examples']) <= 6)
        self.assertTrue(all(e['benefit'] and e['promise'] and e['differentiator'] for e in first['examples']))
        ahead = S.interview(self.p, {'product': 'spam_calls', 'mood': 'warm_morning'}, self.state, self.out)
        self.assertEqual(ahead['key'], 'audience')
        self.assertEqual(ahead['remembered'], ['product', 'mood'])
        self.assertTrue(all(e['pain'] and e['identity'] and e['objection'] and e['reframe'] for e in ahead['examples']))
        doubt = S.objection_for(self.p, 'spam_calls')
        self.assertIn(doubt['objection'], [d['doubt'] for d in S.doubts()])        # a researched buyer doubt (dossier §8), not a renamed hook
        self.assertEqual((doubt['source'], doubt['doubt_id'], doubt['status'] if 'status' in doubt else 'context_only_not_approved_copy'), ('DOSSIER.md §8', 'D1', 'context_only_not_approved_copy'))
        self.assertIn(doubt['objection'], [e['objection'] for e in ahead['examples']])
        self.assertTrue(all(e['reframe'] and e['perspective'] for e in ahead['examples']))
        routed = {a: S.objection_for(self.p, a) for a in self.p['angles']}
        self.assertEqual([a for a, d in routed.items() if d is None or d.get('unrouted')], [])
        self.assertEqual(len({d['doubt_id'] for d in routed.values()}), len(routed))
        self.assertGreaterEqual(len(S.doubts()), 15)
        message = S.interview(self.p, {'product': 'spam_calls', 'audience': 'woman_55'}, self.state, self.out)
        self.assertEqual(message['key'], 'message')
        self.assertEqual([e['technique'] for e in message['examples']], ['curiosity_gap', 'pain_dream', 'value_framing', 'identity_trigger', 'pattern_disruption'])
        vague = S.interview(self.p, {'product': 'spam_calls', 'audience': 'woman_55', 'message': 'something about calls'}, self.state, self.out)
        self.assertEqual((vague['key'], len(vague['clarify'])), ('message', 3))
        too_long = S.interview(self.p, {'product': 'spam_calls', 'audience': 'woman_55', 'message': LONG_HOOK}, self.state, self.out)
        self.assertEqual([h['value'] for h in too_long['clarify']][:len(S.shorter(self.p, S.resolve_hook(self.p, LONG_HOOK)))],
                         [h['id'] for h in S.shorter(self.p, S.resolve_hook(self.p, LONG_HOOK))])
        self.assertEqual(len(too_long['clarify']), 3)
        twice = S.interview(self.p, {'product': 'spam_calls', 'audience': 'woman_55', 'message': 'H001', 'surfaces': ['fridge_sticky', 'fridge_sticky', 'notes_app']}, self.state, self.out)
        self.assertEqual(twice['key'], 'surfaces')
        self.assertEqual(len({c['value'] for c in twice['clarify']}), 3)
        surfaces_step = S.interview(self.p, {'product': 'spam_calls', 'audience': 'woman_55', 'message': 'H001'}, self.state, self.out)
        self.assertEqual(len({e['tier'] for e in surfaces_step['examples']}), 3)
        self.assertTrue(3 <= len(surfaces_step['examples']) <= 6)
        mood_step = S.interview(self.p, {'product': 'spam_calls', 'audience': 'woman_55', 'message': 'H001', 'surfaces': TRIO}, self.state, self.out)
        self.assertEqual([e['value'] for e in mood_step['examples']], list(S.catalogue()['moods']))
        material_step = S.interview(self.p, {'product': 'spam_calls', 'audience': 'woman_55', 'message': 'H001', 'surfaces': TRIO, 'mood': 'clean_ugc'}, self.state, self.out)
        self.assertTrue(3 <= len(material_step['examples']) <= 6)
        self.assertTrue(all(isinstance(e['value'], dict) for e in material_step['examples']))
        for angle in self.p['angles']:
            for step in STEP_KEYS:
                with self.subTest(angle=angle, step=step):
                    answers = {k: v for k, v in dict(FULL_ANSWERS, product=angle, message=S.hooks(self.p, angle)['five'][0]['id']).items() if STEP_KEYS.index(k) < STEP_KEYS.index(step)}
                    shown = S.interview(self.p, answers, self.state, self.out)
                    self.assertEqual(shown['key'], step)
                    self.assertTrue(3 <= len(shown['examples']) <= 6)
        # An impossible material returns three applicable answers; each applies as given and moves the interview on.
        chalk = S.interview(self.p, dict(FULL_ANSWERS, material='chalk', ratio=None), self.state, self.out)
        self.assertEqual((chalk['key'], len(chalk['clarify'])), ('material', 3))
        for option in chalk['clarify']:
            answers = dict(FULL_ANSWERS, material=option['value'])
            if option.get('surfaces'):
                answers['surfaces'] = option['surfaces']
            applied = S.interview(self.p, {k: v for k, v in answers.items() if k not in ('ratio', 'constraints')}, self.state, self.out)
            self.assertEqual(applied['key'], 'ratio', option)
        for trio in (['notes_app', 'sidewalk_chalk', 'wet_sand'], ['notes_app', 'message_thread', 'wet_sand']):
            retry = S.interview(self.p, dict(FULL_ANSWERS, surfaces=trio, material='chalk', ratio=None), self.state, self.out)
            self.assertEqual(retry['key'], 'material')
            self.assertTrue(1 <= len(retry['clarify']) <= 3)
            for option in retry['clarify']:
                answers = dict(FULL_ANSWERS, surfaces=option.get('surfaces') or trio, material=option['value'])
                self.assertEqual(len(set(answers['surfaces'])), 3, option)                 # a replacement never duplicates a chosen surface
                applied = S.interview(self.p, {k: v for k, v in answers.items() if k not in ('ratio', 'constraints')}, self.state, self.out)
                self.assertEqual(applied['key'], 'ratio', option)
        digital = S.interview(self.p, {'product': 'spam_calls', 'audience': 'woman_55', 'message': 'H001', 'surfaces': ['notes_app', 'message_thread', 'sms_thread'], 'mood': 'clean_ugc'}, self.state, self.out)
        self.assertEqual(digital['key'], 'material')
        self.assertEqual(len(digital['examples']), len({json.dumps(e['value'], sort_keys=True) for e in digital['examples']}))   # distinct; honestly fewer than three
        wide = S.interview(self.p, dict(FULL_ANSWERS, ratio='16:9'), self.state, self.out)
        self.assertEqual((wide['done'], wide['spec']['model']), (True, 'nano_banana_2'))   # chosen in the interview: planned where it renders
        self.assertIn('Nano Banana 2', wide['model_note'])
        ratio = S.interview(self.p, dict(FULL_ANSWERS, ratio='21:9'), self.state, self.out)
        self.assertEqual(ratio['key'], 'ratio')
        self.assertEqual([c['value'] for c in ratio['clarify']], ['1:1', '4:5', '9:16', '2:3', '16:9'])
        self.assertTrue(all(c['reason'] for c in ratio['clarify']))                          # the refusal says why
        done = S.interview(self.p, FULL_ANSWERS, self.state, self.out)
        self.assertTrue(done['done'])
        self.assertEqual(len(done['prompts']), 3)
        self.assertEqual(done['spec']['material'], {'fridge_sticky': 'marker', 'notes_app': 'digital', 'wet_sand': 'finger_trace'})
        self.assertEqual(sorted(self.out.glob('*/batch.json')), [])
        with self.assertRaisesRegex(ValueError, 'unknown interview keys'):
            S.interview(self.p, {'budget': 100}, self.state, self.out)

    def test_draft_idea_requires_human_approval_and_the_same_review(self):
        'L5.12'
        import concepts
        import provider_request as G
        from lessons_static import validate_sources
        idea = dict(id='kitchen_window', category='household', label_ru='Запотевшее кухонное окно', idea='текст пальцем на запотевшем окне кухни',
                    setting='a fogged kitchen window above a sink on a cold morning', text_zone='the condensation on the glass',
                    interaction='letters wiped into the condensation with drops running down', materials=['finger_trace'], camera='straight-on shot from inside the kitchen', people='none')
        row = S.draft(idea, self.state)
        self.assertEqual((row['status'], row['tier'], row['default_material']), ('draft', 'relatable_native', 'finger_trace'))
        with self.assertRaisesRegex(ValueError, 'draft'):
            self.plan3(surfaces=['kitchen_window'])
        with self.assertRaises(ValueError):
            S.approve('kitchen_window', self.state, 'Claude agent', 'looks fine enough to approve')
        with self.assertRaises(ValueError):
            S.approve('kitchen_window', self.state, 'Max', 'ok')
        with patch.dict('os.environ', FACTORY_UNATTENDED='1'):
            with self.assertRaises(ValueError):
                S.approve('kitchen_window', self.state, 'Max', 'Max: approved the window')
        approved = S.approve('kitchen_window', self.state, 'Max', 'Max: окно подходит, лица нет')
        self.assertEqual(approved['status'], 'active')
        batch = self.plan3(surfaces=['kitchen_window'])
        item = batch['items'][0]
        self.assertIn('a fogged kitchen window above a sink', item['prompt'])
        self.assertEqual(concepts.conflict_flags(self.p, item), [])
        self.gate(item)
        bdir = self.out / batch['batch_id']
        with self.assertRaisesRegex(ValueError, 'no matching Max review'):
            validate_sources(batch, self.out, self.state)
        reviewed = S.review_items(bdir, self.state, 'Max', EVIDENCE)
        self.assertEqual(reviewed['reviewed'], [item['id']])
        saved = read_json(bdir / 'batch.json')
        validate_sources(saved, self.out, self.state)
        self.assertTrue(S.verify_batch(saved, self.state))
        registry = read_json(self.state / 'surface-drafts.json')
        registry['surfaces'][0]['setting'] = 'a fogged kitchen window above a sink on a cold morning, later edited'
        write_json(self.state / 'surface-drafts.json', registry)
        with self.assertRaisesRegex(ValueError, 'not the reviewed active row'):
            validate_sources(saved, self.out, self.state)
        bad = deepcopy(item); bad['effective_snapshot']['surface']['row']['setting'] = 'a fogged window with a famous logo'
        bad['prompt'] = S.render(self.p, bad['effective_snapshot'])
        self.assertIn('surface_review', concepts.conflict_flags(self.p, bad))
        shadow = deepcopy(item); shadow['effective_snapshot']['surface']['id'] = 'fridge_sticky'; shadow['effective_snapshot']['surface']['row']['id'] = 'fridge_sticky'
        shadow['effective_snapshot']['surface']['review']['row_sha256'] = S.digest(S.frozen_row(shadow['effective_snapshot']['surface']['row']))
        shadow['prompt'] = S.render(self.p, shadow['effective_snapshot'])
        self.assertIn('surface_review', concepts.conflict_flags(self.p, shadow))
        for broken in (dict(idea, id='kitchen_window'), dict(idea, id='fridge_sticky'), dict(idea, id='branded', setting='a Gmail inbox on a fogged window'),
                       dict(idea, id='quoted', setting='a window saying "buy now"'), dict(idea, id='expert', setting='a doctor writing on a window'),
                       dict(idea, id='police', setting='a police officer by a fogged window'), dict(idea, id='shaming', idea='text for stupid people on a window'),
                       dict(idea, id='dictated', setting='a fogged window that reads STOP NOW in big letters'), dict(idea, id='bearing', setting='a fogged window bearing buy now in large type'),
                       dict(idea, id='decorated', setting='a fogged window decorated with buy now lettering'), dict(idea, id='slogan', interaction='a slogan printed with bold caps'),
                       dict(idea, id='thigh', setting='ink on an adult thigh framed without a face'), dict(idea, id='portrait', setting='a close portrait with ink on the cheek'),
                       dict(idea, id='dialog', setting='a generic desktop system dialog window'), dict(idea, id='receipt', setting='a thermal receipt with a price list')):
            with self.subTest(broken=broken['id']):
                with self.assertRaises(ValueError):
                    S.draft(broken, self.state)

    def test_overlay_route_plans_a_wave41_static_formats_batch(self):
        'L5.10'
        from static_format_render import prepare_plates
        import concepts
        concept = next(c for c in self.p['concepts'] if c.get('hook_ids') and c.get('angle'))
        hook = next(h for h in self.p['hooks'] if h['id'] == concept['hook_ids'][0])
        self.assertTrue(S.fits_length(S.catalogue(), hook['text']), 'concept hook longer than the lesson range; pick another fixture')
        result = S.plan(self.p, dict(hook=hook['id'], surfaces=TRIO, route='overlay', mood='nostalgic_film', letterform='handwritten'), self.out, self.state)
        self.assertEqual(result['mode'], 'static_formats')
        overlay = [i for i in result['items'] if i['route'] == 'overlay']
        self.assertEqual([i['surface_id'] for i in overlay], ['fridge_sticky', 'notes_app'])
        handoffs = {sid: [h for h in result['handoffs'] if h['surface'] == sid] for sid in TRIO}
        for item in overlay:
            snapshot = item['effective_snapshot']
            self.assertEqual(snapshot['static_execution'], 41)
            self.assertEqual(snapshot['hook_id'], hook['id'])
            self.assertEqual(snapshot['copy']['hook'], hook['text'])
            self.assertEqual(snapshot['typography'], 'handwritten')
            self.assertEqual(item['not_transferred'], ['material', 'texture', 'constraints'])
            self.assertEqual(item['copy_lines'][0], hook['text'])
            self.assertEqual(concepts.conflict_flags(self.p, item), [])
            if item['plate_required']:
                self.assertEqual(snapshot['render_style'], 'vintage_film')
            else:
                self.assertTrue(any('dropped' in h for h in handoffs[item['surface_id']]))
        plated = next(i for i in overlay if i['plate_required'])
        snapshot = plated['effective_snapshot']
        self.assertEqual(snapshot['render_style'], 'vintage_film')
        for item in overlay:
            self.assertEqual(item['copy_lines'], [hook['text']])                 # the lesson's rule: no unrequested extra copy
            self.assertEqual(item['effective_snapshot']['copy'], {'hook': hook['text']})
        self.assertEqual(result['plan']['copy'] if 'plan' in result else result['surface_plan']['copy'], 'hook')
        with self.assertRaisesRegex(ValueError, 'copy: hook'):
            S.plan(self.p, dict(hook=hook['id'], surfaces=TRIO, route='overlay', copy='all'), self.out, self.state, write=False)
        rich = S.plan(self.p, dict(hook=hook['id'], surfaces=TRIO, route='overlay', copy='concept'), self.out, self.state, write=False)
        self.assertTrue(all(len(i['copy_lines']) > 1 and i['copy_lines'][0] == hook['text'] for i in rich['items']))
        thread = S.plan(self.p, dict(hook=hook['id'], surfaces=['message_thread'], route='overlay'), self.out, self.state, write=False)
        self.assertEqual((thread['items'], thread['handoffs'][0]['route']), ([], 'blocked'))     # the fixture concept has one body line: F18 is blocked either way
        self.assertIn('body', thread['handoffs'][0]['reason'])
        import static_format_plan as FP
        real_validate = FP.validate

        def needs_body(presets, s):
            if s['copy'] == {'hook': hook['text']}:
                raise ValueError('template needs body lines')
            return real_validate(presets, s)
        with patch.object(FP, 'validate', side_effect=needs_body):              # a template that cannot render the hook alone: honest handoff, never silent extra copy
            alone = S.plan(self.p, dict(hook=hook['id'], surfaces=TRIO, route='overlay'), self.out, self.state, write=False)
        self.assertEqual(alone['items'], [])
        self.assertTrue(all('copy=concept' in h['reason'] for h in alone['handoffs'] if h['surface'] != 'wet_sand'))
        tampered = deepcopy(plated); tampered['copy']['cta'] = 'Check your email free.'; tampered['effective_snapshot']['copy'] = deepcopy(tampered['copy'])
        self.assertTrue(concepts.conflict_flags(self.p, tampered))
        self.assertEqual({i['format'] for i in overlay}, {'F39', 'F15'})
        self.assertEqual(handoffs['wet_sand'][0]['route'], 'generated_only')
        bdir = self.out / result['batch_id']
        self.assertTrue((bdir / 'batch.json').is_file())
        mapping = prepare_plates(bdir, self.out, self.state)      # the wave-41 pipeline accepts the batch: plates for the plated item
        self.assertEqual([r['target'] for r in mapping['items']], [plated['id']])
        unknown = S.plan(self.p, dict(hook='H001', surfaces=['fridge_sticky'], route='overlay'), self.out, self.state)
        self.assertEqual(unknown['items'], [])
        self.assertIn(unknown['handoffs'][0]['route'], ('overlay', 'blocked'))

    def test_model_routing_text_on_surface_and_credit_profiles(self):
        'L5.24'
        routing = read_json(Path(S.HERE) / 'presets/model_routing.json')
        self.assertEqual(routing['routes']['text_on_surface']['model'], 'nano_banana_pro')
        self.assertEqual(routing['routes']['text_on_surface']['alternative'], 'gpt_image_2')
        self.assertEqual(routing['default'], 'chatgpt_imagegen')
        paid = self.plan3(model='nano_banana_pro')
        self.assertEqual([i['model'] for i in paid['items']], ['nano_banana_pro'] * 3)
        self.assertEqual(paid['est_credits'], 3 * self.p['models']['default']['cost_credits'])
        lesson_name = self.plan3(model='nano_banana_2')
        self.assertEqual([i['model'] for i in lesson_name['items']], ['nano_banana_pro'] * 3)
        grid = self.plan3(model='gpt_image_2')
        self.assertEqual(grid['est_credits'], 3 * self.p['models']['grid']['cost_credits'])
        with self.assertRaises(ValueError):
            self.plan3(model='midjourney')
        free = self.plan3()
        self.assertEqual(free['est_credits'], 0)

    def test_next_prefers_untried_surfaces_from_different_tiers(self):
        'L5.9'
        result = S.next_surfaces(self.out, self.state)
        self.assertEqual(len(result['recommendations']), 3)
        self.assertEqual(len({r['tier'] for r in result['recommendations']}), 3)
        self.assertTrue(all(r['why_ru'] for r in result['recommendations']))
        first = result['recommendations'][0]['value']
        registry = {'items': {'X': dict(effective_snapshot=dict(surface=dict(id=first)))}}
        write_json(self.state / 'registry.json', registry)
        again = S.next_surfaces(self.out, self.state)
        self.assertNotIn(first, [r['value'] for r in again['recommendations']])
        self.assertEqual(S.tried(self.out, self.state)[first], 1)

    def test_lesson_rubric_adds_surface_criteria(self):
        'L5.22 L5.23'
        import lesson_rubric
        item = self.plan3()['items'][0]
        ids = lesson_rubric.applicable(item)
        self.assertEqual([i for i in ids if i.startswith('L5.')], ['L5.11', 'L5.22', 'L5.23'])
        criteria = lesson_rubric.rubric(item)
        self.assertTrue(any(c['id'] == 'L5.23' and 'urok-5' in c['source'] for c in criteria))

    def test_cli_routes(self):
        'L5.13 L5.22'
        code, out, _ = self.cli('surface', 'list', '--category', 'city')
        self.assertEqual(code, 0)
        self.assertIn('billboard', json.loads(out)['categories']['city']['surfaces'])
        code, out, _ = self.cli('surface', 'hooks', '--angle', 'spam_calls')
        self.assertEqual(code, 0)
        self.assertEqual(len(json.loads(out)['five']), 5)
        answers = self.root / 'answers.json'
        write_json(answers, dict(FULL_ANSWERS, constraints='none'))
        spec = self.root / 'spec.json'
        code, out, _ = self.cli('surface', 'interview', '--file', str(answers), '--save', str(spec))
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)['done'])
        code, out, _ = self.cli('surface', 'interview', '--file', str(answers), '--prompts-only')
        self.assertEqual(code, 0)
        paragraphs = [p for p in out.strip().split('\n\n') if p.strip()]
        self.assertEqual(len(paragraphs), 3)
        self.assertTrue(all(p.startswith('Performance ad photograph') for p in paragraphs))
        code, out, _ = self.cli('surface', 'plan', '--file', str(spec), '--constraint', 'no_face')
        self.assertEqual(code, 0)
        batch = json.loads(out)
        self.assertEqual(batch['surface_plan']['constraints'], ['no_face'])
        code, out, err = self.cli('surface', 'review', '--batch', str(self.out / batch['batch_id']), '--reviewer', 'Max', '--evidence', EVIDENCE)
        self.assertEqual(code, 0, err)
        self.assertEqual(len(json.loads(out)['reviewed']), 3)
        self.assertEqual(self.cli('surface', 'review', '--batch', str(self.out / batch['batch_id']), '--reviewer', 'Codex', '--evidence', EVIDENCE)[0], 3)
        code, out, _ = self.cli('surface', 'next')
        self.assertEqual(code, 0)
        code, _, err = self.cli('surface', 'plan', '--hook', 'H001', '--surfaces', 'face_skin', '--constraint', 'no_face')
        self.assertEqual(code, 3)                                                          # face surface vs the no-face constraint
        idea = self.root / 'idea.json'
        write_json(idea, dict(id='garden_fence', category='city', label_ru='Забор', idea='надпись на деревянном заборе', setting='a weathered wooden garden fence',
                              text_zone='the fence boards', interaction='paint soaked into the boards', materials=['paint', 'chalk'], camera='eye-level shot', people='none'))
        self.assertEqual(self.cli('surface', 'draft', '--file', str(idea))[0], 0)
        self.assertEqual(self.cli('surface', 'approve', 'garden_fence', '--reviewer', 'Max', '--reason', 'Max: забор подходит, текста нет')[0], 0)
        code, out, _ = self.cli('surface', 'plan', '--hook', 'H001', '--surfaces', 'garden_fence', '--material', 'chalk')
        self.assertEqual(code, 0)
        fence = json.loads(out)
        self.assertEqual(self.cli('surface', 'review', '--batch', str(self.out / fence['batch_id']), '--reviewer', 'Max', '--evidence', EVIDENCE)[0], 0)


class Canvas45(Base):
    """BRIEF-44b: L1.24 — live-verified Canvas quote, durable submit, merge, fetch and a separate human verdict."""

    def planned(self):
        import lesson_presets as P
        from factory.tests import test_fix40b as fix_fixture
        spec = fix_fixture.Fix40.canvas_spec(self)
        result = P.plan(spec, self.out, self.state)
        return spec, result, Path(result['plan_dir'])

    def test_canvas_plan_is_priced_by_the_live_verified_formula(self):
        'L1.24'
        import lesson_presets as P
        spec, result, bdir = self.planned()
        self.assertEqual(result['est_credits'], 6 * 8 * 2)
        self.assertEqual((result['planning_status'], result['execution_blocker']), ('priced', None))
        self.assertTrue(result['quote_contract']['transport_verified'] and result['result_contract']['transport_verified'])
        self.assertEqual(result['uncaptured'], ['image_generator_preset_schema'])
        self.assertTrue((bdir / 'preset-plan.json').is_file())
        live = P.live_facts()
        self.assertEqual(live['cost']['charged_credits'], 8.0)
        captured = P.catalog()
        self.assertEqual([r['schema_status'] for r in captured['items']].count('captured'), 1)

    def test_submit_requires_exact_amount_registers_attempt_before_transport_and_never_resubmits(self):
        'L1.24'
        import lesson_presets as P
        import jobs, hf_cli
        spec, result, bdir = self.planned()
        for bad in (95, 97, 'много', None):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    P.submit(bdir, self.state, bad, 'Max: go 96')
        with self.assertRaises(ValueError):
            P.submit(bdir, self.state, 96, '   ')
        with patch.dict('os.environ', FACTORY_UNATTENDED='1'):
            with self.assertRaises(ValueError):
                P.submit(bdir, self.state, 96, 'Max: go 96')
        self.assertFalse((bdir / 'jobs.json').exists())
        seen = []

        def transport(args):
            # The attempt is already durable when the transport runs: a crash here leaves an unknown outcome, not a resend.
            journal = jobs.load_jobs(bdir, hf_cli._mini(read_json(bdir / 'batch.json')))
            seen.append((journal['jobs']['0']['status'], journal['jobs']['0']['attempts'][-1]['id'], args))
            return {'job_ids': [JOB]}
        sent = P.submit(bdir, self.state, 96, 'Max: go 96', transport=transport)
        self.assertEqual(sent['attempt'], 'a1')
        self.assertEqual(seen, [('submitting', 'a1', result['request'])])
        self.assertEqual(sent['merged']['jobs']['0']['job_id'], JOB)
        self.assertEqual(read_json(bdir / 'mcp-request.json')['tool'], 'execute_preset')
        self.assertEqual(read_json(bdir / 'preset-approvals.json')[0]['credits'], 96)
        with self.assertRaisesRegex(ValueError, 'attempt refused'):
            P.submit(bdir, self.state, 96, 'Max: go again', transport=lambda args: {'job_ids': [JOB]})
        spec2 = dict(spec, config=dict(spec['config'], target_fps=4))
        second = P.plan(spec2, self.out, self.state)
        bdir2 = Path(second['plan_dir'])
        self.assertEqual(second['est_credits'], 48)

        def broken(args):
            raise RuntimeError('socket closed; token=secret')
        unknown = P.submit(bdir2, self.state, 48, 'Max: go 48', transport=broken)
        self.assertEqual(unknown['status'], 'unknown')
        self.assertNotIn('secret', json.dumps(unknown))
        with self.assertRaisesRegex(ValueError, 'attempt refused'):
            P.submit(bdir2, self.state, 48, 'Max: go 48 again', transport=lambda args: {'job_ids': [JOB]})
        journal = jobs.load_jobs(bdir2, hf_cli._mini(read_json(bdir2 / 'batch.json')))
        self.assertEqual(journal['jobs']['0']['status'], 'submitting')

    def test_merge_binds_only_the_plans_own_job(self):
        'L1.24'
        import lesson_presets as P
        spec, result, bdir = self.planned()
        waited_foreign = {'jobs': [{'id': FOREIGN, 'status': 'completed', 'result_url': f'https://cdn.higgsfield.ai/stitched/job/{FOREIGN}/video.mp4'}]}
        with self.assertRaisesRegex(ValueError, 'describes no job of this plan'):
            P.merge_response(bdir, waited_foreign)                      # nothing submitted yet: nothing to describe
        sent = P.submit(bdir, self.state, 96, 'Max: go 96', transport=None)   # attempt a1 open, no job yet
        self.assertEqual(sent['attempt'], 'a1')
        with self.assertRaisesRegex(ValueError, 'cannot bind a job'):
            P.merge_response(bdir, waited_foreign, for_attempt='a1')    # a jobs_wait answer never binds, even to an open attempt
        with self.assertRaisesRegex(ValueError, 'describes no job of this plan'):
            P.merge_response(bdir, waited_foreign)                      # no bound job to describe
        with self.assertRaisesRegex(ValueError, 'only with --for-attempt'):
            P.merge_response(bdir, {'job_ids': [JOB]})                  # a submission answer needs its attempt
        merged = P.merge_response(bdir, {'job_ids': [JOB]}, for_attempt='a1')
        self.assertEqual(merged['jobs']['0']['job_id'], JOB)
        with self.assertRaisesRegex(ValueError, 'describes no job of this plan'):
            P.merge_response(bdir, waited_foreign)                      # foreign UUID after binding
        with self.assertRaisesRegex(ValueError, 'not the open attempt'):
            P.merge_response(bdir, {'job_ids': [FOREIGN]}, for_attempt='a1')   # a1 is closed by the first job
        done = P.merge_response(bdir, {'jobs': [{'id': JOB, 'status': 'completed'}]})
        self.assertEqual(done['jobs']['0']['status'], 'completed')
        self.assertIn(JOB, done['jobs']['0']['url'])
        again = P.merge_response(bdir, {'jobs': [{'id': JOB, 'status': 'failed'}]})
        self.assertEqual(again['jobs']['0']['status'], 'completed')     # terminal status never overwritten

    def test_merge_fetch_review_chain_feeds_the_next_pass(self):
        'L1.24'
        import lesson_presets as P
        spec, result, bdir = self.planned()
        sent = P.submit(bdir, self.state, 96, 'Max: go 96', transport=lambda args: {'job_ids': [JOB]})
        waited = {'jobs': [{'id': JOB, 'status': 'completed', 'result_url': f'https://cdn.higgsfield.ai/stitched/job/{JOB}/video.mp4'}]}
        merged = P.merge_response(bdir, waited)
        self.assertEqual(merged['jobs']['0']['status'], 'completed')
        self.assertEqual(merged['jobs']['0']['url'], waited['jobs'][0]['result_url'])
        payload = b'canvas result bytes'
        downloads = []

        def download(url, dest):
            self.assertEqual(url, waited['jobs'][0]['result_url'])
            downloads.append(url)
            Path(dest).write_bytes(payload)
        write_json(bdir / 'media.json', {'0': dict(job_id=JOB, path='batch.json')})
        with patch('hf_cli.ffprobe', return_value={'format': 'mp4', 'duration': 6.0, 'video': {'codec': 'h264'}}), patch('hf_cli.decodes', return_value=(True, '')):
            fetched = P.fetch_result(bdir, self.state, download=download)
        self.assertEqual(len(downloads), 1)
        self.assertEqual(fetched['report']['fetched'], 1)
        self.assertEqual(fetched['media']['0']['sha256'], P.sha(bdir / fetched['media']['0']['path']))
        self.assertEqual(fetched['media']['0']['probe']['duration'], 6.0)
        self.assertEqual(fetched['media']['0']['rights'], 'own_generated')
        write_json(bdir / 'media.json', {})
        with patch('hf_cli.ffprobe', return_value=None):
            rejected = P.fetch_result(bdir, self.state, download=download)
        self.assertEqual(len(rejected['report']['rejected']), 1)
        self.assertNotIn('0', rejected['media'])
        with self.assertRaises(Exception):
            P.review_result(bdir, 'approve', 'Max', 'Max: nothing fetched')
        with self.assertRaises(ValueError):
            P.review_result(bdir, 'approve', 'Claude', 'looks fine')
        with self.assertRaises(ValueError):
            P.review_result(bdir, 'maybe', 'Max', 'hm')
        with patch('hf_cli.ffprobe', return_value={'format': 'mp4', 'duration': 6.0, 'video': {'codec': 'h264'}}), patch('hf_cli.decodes', return_value=(True, '')):
            fetched = P.fetch_result(bdir, self.state, download=download)
        review = P.review_result(bdir, 'approve', 'Max', 'Max: ролик смотрел целиком, подходит')
        self.assertEqual(review['verdict'], 'approve')
        self.assertEqual(review['video_sha256'], fetched['media']['0']['sha256'])
        self.assertEqual(read_json(bdir / 'preset-review.json')['job_id'], JOB)
        (bdir / fetched['media']['0']['path']).write_bytes(b'changed bytes')
        with self.assertRaises(Exception):
            P.review_result(bdir, 'approve', 'Max', 'Max: again')
        (bdir / fetched['media']['0']['path']).write_bytes(payload)
        chained = P.plan(dict(spec, source=dict(batch=str(bdir), index=0, review=review), config=dict(spec['config'], end_seconds=3)), self.out, self.state)
        self.assertEqual(chained['source']['media_id'], JOB)
        self.assertEqual(chained['est_credits'], 48)
        status = P.status(bdir)
        self.assertEqual(status['review']['verdict'], 'approve')
        self.assertEqual(status['journal']['completed'], [0])
        self.assertNotEqual(sent['attempt'], None)

    def test_style_preset_cli(self):
        'L1.24'
        spec, result, bdir = self.planned()
        code, out, err = self.cli('style-preset', 'submit', '--plan', str(bdir), '--confirm-credits', '96', '--evidence', 'Max: go 96')
        self.assertEqual(code, 0, err)
        printed = json.loads(out)
        self.assertEqual(printed['request']['tool'], 'execute_preset')
        response = self.root / 'response.json'
        write_json(response, {'job_ids': [JOB]})
        code, out, err = self.cli('style-preset', 'merge', '--plan', str(bdir), '--file', str(response), '--for-attempt', printed['attempt'])
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)['jobs']['0']['job_id'], JOB)
        code, _, err = self.cli('style-preset', 'submit', '--plan', str(bdir), '--confirm-credits', '96', '--evidence', 'Max: again')
        self.assertEqual(code, 3)
        self.assertIn('attempt refused', err)
        code, out, _ = self.cli('style-preset', 'status', '--plan', str(bdir))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)['jobs']['0']['job_id'], JOB)


if __name__ == '__main__':
    import unittest
    unittest.main()
