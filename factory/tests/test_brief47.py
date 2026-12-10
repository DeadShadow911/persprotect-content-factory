"""Wave 47: lesson 7 (diagnostic / calculator preview statics) — quiz grounding, interview, compiler, gates, local render.
Offline except the LiveRender class (local Chromium + Windows OCR; skipped without them or with FACTORY_SKIP_LIVE=1)."""
from copy import deepcopy
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from factory.tests.test_brief38 import Base
from factory.tests.test_brief30 import write_png
from core import read_json
from prompt_builder import load_presets
import diagnostics as D
import diagnostic_quiz as Q
import diagnostic_render as R

FIX = Path(__file__).resolve().parent / 'fixtures'
EVIDENCE = 'Max: прочитал промпт целиком, ок'
FULL = {'niche': 'spam calls and privacy', 'subniche': 'spam_calls', 'audience': 'woman_55', 'problem': 'H088',
        'parameters': 'spam-b:q1,q3,q4', 'cta': 'Take the free check', 'style': 'selector_matrix', 'constraints': ['max_four_rows'],
        'language': 'en-US', 'placement': 'meta_feed_4x5'}
SPEC = dict(subniche=['spam_calls'], persona='woman_55', hook='H088', funnel='spam-b', parameters=['q1', 'q3', 'q4'],
            cta='Take the free check', style='selector_matrix', constraints=['max_four_rows'], language='en-US', placement='meta_feed_4x5')


def interview_to(p, upto):
    return D.interview(p, {k: FULL[k] for k in D.STEPS[:D.STEPS.index(upto)]})


class Brief47(Base):
    def setUp(self):
        super().setUp()
        self.p = load_presets()

    # ------------------------------------------------------------ quiz grounding

    def test_quiz_bundle_parses_spreads_variants_placeholders_and_intros(self):
        'L7.1 L7.8'
        snap = Q.parse((FIX / 'quiz_bundle_sample.js').read_text(encoding='utf-8'), 'https://example.test/bundle.js', '2026-10-19T12:00:00+03:00')
        self.assertEqual(sorted(snap['funnels']), ['demo-a', 'demo-b', 'demo-c'])
        a = snap['funnels']['demo-a']
        self.assertEqual([q['id'] for q in a['questions']], ['q1', 'q2', 'q3', 'q4'])
        self.assertEqual(a['questions'][0]['options'], ['The calls won’t stop', 'Just checking'])
        self.assertEqual(a['questions'][1]['text'], "How many calls a week? It's fine")          # single quotes, escaped apostrophe
        self.assertEqual(a['questions'][1]['options'], ['None', 'A few', '10+'])                 # variants never leak into options
        self.assertEqual(a['questions'][1]['variants'], ['parents'])
        self.assertTrue(a['questions'][2]['multi'] and a['questions'][3]['placeholder'])
        self.assertEqual(snap['funnels']['demo-b']['questions'], a['questions'])                # {...A} inherits the questions
        self.assertFalse(snap['funnels']['demo-c']['no_intro'])
        self.assertIn('SHOW MY RESULTS', a['buttons'])

    def test_live_snapshot_is_the_parse_of_the_saved_bundle_and_is_pinned(self):
        'L7.1'
        js = (FIX / 'quiz_bundle_7825.js').read_text(encoding='utf-8')
        fresh = Q.parse(js, 'x', 'y')
        live = Q.snapshot()
        self.assertEqual(fresh['funnels'], live['funnels'])
        self.assertEqual(Q.content_digest(live), Q.REVIEWED)
        self.assertEqual(live['funnels']['spam-aa']['questions'], live['funnels']['spam-a']['questions'])   # spam-aa = {...spam-a}
        # independent of the parser: the raw bundle text carries these exact first screens
        self.assertIn('text:"Ever ignored a call because you didn’t know the number?",banner:', js)
        self.assertIn('options:[{text:"Yes"', js[js.index('Ever ignored a call because'):])
        self.assertIn('{text:"I lost money to a scam"', js)
        self.assertEqual(Q.first_screen('spam-b')['options'], ['Yes', 'No', 'Not sure'])
        self.assertIsNone(Q.first_screen('identity-a'))                                     # an intro screen comes first there
        tampered = deepcopy(read_json(Q.SNAPSHOT))
        tampered['funnels']['spam-b']['questions'][0]['text'] = 'Purple marmalade'
        tmp = self.root / 'quiz_snapshot.json'
        tmp.write_text(json.dumps(tampered), encoding='utf-8')
        with patch.object(Q, 'SNAPSHOT', tmp):
            with self.assertRaises(ValueError):
                Q.snapshot()
            with self.assertRaises(ValueError):
                D.plan(self.p, dict(SPEC), self.out, self.state, write=False)

    def test_quiz_import_only_diffs_and_never_writes_presets(self):
        'L7.1'
        before = Q.SNAPSHOT.read_bytes()
        result = Q.import_file(FIX / 'quiz_bundle_sample.js', 'https://example.test/bundle.js', '2026-10-19T12:00:00+03:00')
        self.assertEqual(Q.SNAPSHOT.read_bytes(), before)
        self.assertEqual((result['diff']['demo-a'], result['diff']['spam-b']), ('added', 'removed'))

    # ------------------------------------------------------------ the interview (meta-prompt state machine)

    def test_interview_one_question_adapted_options_and_final_single_prompt(self):
        'L7.2 L7.3 L7.5 L7.14'
        first = D.interview(self.p, {})
        self.assertEqual((first['key'], first['options']), ('niche', []))          # no examples before the first answer
        self.assertNotIn('prompt', first)
        sub = D.interview(self.p, {'niche': FULL['niche']})
        self.assertEqual(sub['key'], 'subniche')
        self.assertEqual([o['value'] for o in sub['options']], ['spam_calls', 'data_brokers', 'identity_theft', 'scammers', 'fake_sites'])
        self.assertEqual(sub['unavailable'], [])                                    # Max 19.10: «just» allowed in verbatim quiz strings
        more = D.interview(self.p, {'niche': FULL['niche'], 'subniche': 'more', '_offered': sub['offered']})
        self.assertEqual([o['value'] for o in more['options']], ['leaks'])          # the sixth subniche on the next page
        self.assertTrue(more['exhausted_reason'])
        self.assertTrue(sub['ack'].startswith('Принято'))
        last = D.interview(self.p, {'niche': FULL['niche'], 'subniche': 'more', '_offered': more['offered']})
        self.assertEqual(last['options'], [])                                      # nothing invented to fill the page
        for step in D.STEPS[2:]:
            res = interview_to(self.p, step)
            self.assertEqual(res['key'], step)
            self.assertTrue(1 <= len(res['options']) <= 5, step)
            self.assertTrue(len(res['options']) == 5 or res['exhausted_reason'], step)
            self.assertNotIn('prompt', res)
            for later in D.STEPS[D.STEPS.index(step) + 1:]:
                self.assertNotIn(D.QUESTIONS[later][1], json.dumps(res, ensure_ascii=False))
        done = D.interview(self.p, dict(FULL))
        self.assertTrue(done['done'])
        self.assertEqual(done['prompt'].count('\n'), 0)
        self.assertNotRegex(done['prompt'], r'(?i)final prompt|^#|\*\*')

    def test_interview_finishes_for_every_offered_subniche_and_audience(self):
        'L7.1 L7.4 L7.17'
        done = 0
        for sub in [o['value'] for o in D.interview(self.p, {'niche': 'privacy'})['options']]:
            ask, people = dict(niche='privacy', subniche=sub), []
            r = D.interview(self.p, ask)
            while r.get('key') == 'audience' and r['options']:                 # every audience the interview offers, page by page
                people += [o['value'] for o in r['options']]
                r = D.interview(self.p, dict(ask, audience='more', _offered=r['offered']))
            for per in people:
                end = D.interview(self.p, dict(niche='privacy', subniche=sub, audience=per, problem='skip', parameters='skip', cta='skip', style='skip',
                                               constraints=[], language='en-US', placement='skip'))
                self.assertTrue(end['done'], (sub, per, end.get('key')))
                who = end['prompt'].split('quiz for ', 1)[1].split('. Reading order', 1)[0]
                self.assertNotRegex(who, r"(?<!\w)['\"]")                          # persona prose carries no quoted strings
                done += 1
        self.assertGreaterEqual(done, 21)
        grandpa = dict(niche='privacy', subniche='spam_calls', audience='grandpa_68', problem='skip', parameters='skip', cta='skip')
        for style in ('photo_selectors', ['photo_selectors', 'plan_grid'], {'base': 'photo_selectors'}):
            r = D.interview(self.p, dict(grandpa, style=style))
            self.assertEqual((r['done'], r['key']), (False, 'style'))                   # an unavailable style is asked again, not a crash
            self.assertNotIn('photo_selectors', [o['value'] for o in r['clarify']])

    def test_answers_select_combine_modify_custom_skip_and_clarify(self):
        'L7.4 L7.5'
        out = D.interview(self.p, {'niche': 'weight loss and fitness'})
        self.assertEqual(out['key'], 'niche')
        self.assertIn('PersProtect', out['reason'])
        both = D.interview(self.p, {'niche': 'privacy', 'subniche': ['spam_calls', 'scammers']})
        self.assertTrue(any('комбинация' in a['assumption'] for a in both['assumptions']))
        brokers = D.interview(self.p, {'niche': 'privacy', 'subniche': 'data_brokers'})
        self.assertEqual(brokers['key'], 'audience')                               # available since Max's decision of 19.10
        custom = D.interview(self.p, {'niche': 'privacy', 'subniche': 'robocalls on my phone'})
        self.assertTrue(any('→ spam_calls' in a['assumption'] for a in custom['assumptions']))
        two = D.interview(self.p, {'niche': 'privacy', 'subniche': 'spam_calls', 'audience': ['woman_55', 'man_48']})
        self.assertEqual(two['key'], 'audience')
        self.assertIn('одну персону', two['reason'])
        base = {k: FULL[k] for k in D.STEPS[:4]}
        skip = D.interview(self.p, dict(base, parameters='skip'))
        self.assertTrue(any(a['step'] == 'parameters' for a in skip['assumptions']))
        modified = D.interview(self.p, dict(base, parameters={'base': 'spam-b:q1,q3,q4', 'add': ['q5'], 'remove': ['q4']}))
        self.assertEqual(modified['key'], 'cta')
        self.assertIn('spam-b:q1,q3,q5', modified['ack'])
        reordered = D.interview(self.p, dict(base, parameters='spam-b:q4,q3'))
        self.assertTrue(any('первым поставлен первый экран' in a['assumption'] for a in reordered['assumptions']))
        headline = D.interview(self.p, dict({k: FULL[k] for k in D.STEPS[:3]}, problem='same phone number for many years'))
        self.assertTrue(any('свой текст не из банка' in a['assumption'] for a in headline['assumptions']))
        conflict = D.interview(self.p, dict({k: FULL[k] for k in D.STEPS[:7]}, constraints=['high_contrast', 'brand_colors']))
        self.assertEqual(conflict['key'], 'constraints')
        brand = D.interview(self.p, dict({k: FULL[k] for k in D.STEPS[:7]}, cta='Take the free check with PersProtect.', constraints=['no_logo']))
        self.assertEqual(brand['key'], 'constraints')

    def test_options_adapt_to_every_previous_answer(self):
        'L7.3 L7.6 L7.7 L7.10 L7.11 L7.13'
        n = {'niche_text': 'privacy', 'subniche': ['spam_calls']}
        spam = [o['value'] for o in D.candidates(self.p, 'audience', n)]
        scam = [o['value'] for o in D.candidates(self.p, 'audience', dict(n, subniche=['scammers']))]
        self.assertNotEqual(spam[:5], scam[:5])
        a = [o['value'] for o in D.candidates(self.p, 'problem', dict(n, audience='woman_55'))]
        b = [o['value'] for o in D.candidates(self.p, 'problem', dict(n, audience='man_48'))]
        self.assertNotEqual(a[:5], b[:5])
        n2 = dict(n, audience='woman_55', problem='H088', parameters={'funnel': 'spam-b', 'ids': ['q1', 'q3', 'q4']}, cta='Take the free check')
        styles = [o['value'] for o in D.candidates(self.p, 'style', n2)]
        self.assertNotEqual(styles, [o['value'] for o in D.candidates(self.p, 'style', dict(n2, audience='man_48'))])
        grandpa = {o['value']: o for o in D.candidates(self.p, 'style', dict(n2, audience='grandpa_68'))}
        self.assertFalse(grandpa['photo_selectors']['available'])                 # no photo of this persona in the art registry
        long = {o['value']: o for o in D.candidates(self.p, 'style', dict(n2, parameters={'funnel': 'spam-b', 'ids': ['q1', 'q3', 'q4', 'q5', 'q7']}))}
        self.assertFalse(long['plan_grid']['available'])                           # five rows exceed the grid's four
        c1 = [o['value'] for o in D.candidates(self.p, 'constraints', dict(n2, style={'id': 'photo_selectors'}))]
        c2 = [o['value'] for o in D.candidates(self.p, 'constraints', dict(n2, style={'id': 'plan_grid'}))]
        self.assertNotEqual(c1, c2)
        pl = {o['value']: o['available'] for o in D.candidates(self.p, 'placement', dict(n2, style={'id': 'plan_grid'}))}
        self.assertFalse(pl['reels_stories_9x16'])
        self.assertTrue(pl['landing_16x9'])                                        # Max 19.10: 16:9 for the plan grid
        aud = D.candidates(self.p, 'audience', n)[0]
        self.assertTrue(all(aud.get(k) for k in ('situation', 'awareness', 'motivation')))

    def test_parameter_sets_are_whole_quiz_questions_never_nested_and_open_with_the_first_screen(self):
        'L7.1 L7.8 L7.16'
        hook = next(h for h in self.p['hooks'] if h['id'] == 'H160')
        sets = D.parameter_sets(self.p, ['scammers'], 'grandma_74', hook)
        self.assertGreaterEqual(len(sets), 3)
        follows = []
        for s in sets:
            self.assertTrue(3 <= len(s['rows']) <= 7)
            self.assertEqual(s['rows'][0]['id'], Q.first_screen(s['funnel'])['id'])
            for r in s['rows']:
                q = Q.question(s['funnel'], r['id'])
                self.assertEqual((r['text'], r['options']), (q['text'], q['options']))   # shown whole, never trimmed
            follows.append({r['text'] for r in s['rows'][1:]})
        self.assertFalse(any(a <= b for i, a in enumerate(follows) for j, b in enumerate(follows) if i != j))
        with self.assertRaises(ValueError):
            D.rows_for(self.p, 'spam-b', ['q3', 'q4', 'q5'])                          # not the first screen first
        with self.assertRaises(ValueError):
            D.rows_for(self.p, 'spam-b', ['q1', 'q2', 'q3'])                          # q2 has six options: cannot be shown whole
        self.assertEqual(D.rows_for(self.p, 'spam-a', ['q1', 'q3', 'q4'])[0]['id'], 'q1')   # «just» in the verbatim first screen: allowed (Max 19.10)

    def test_five_parameter_sets_even_from_a_short_quiz(self):
        'L7.8'
        for niche in ('spam_calls', 'scammers', 'fake_sites'):
            offered = D.parameter_sets(self.p, [niche], 'woman_55')
            self.assertGreaterEqual(len(offered), 5, niche)
            tails = [{row['text'] for row in item['rows'][1:]} for item in offered]
            self.assertFalse(any(x <= y for i, x in enumerate(tails) for j, y in enumerate(tails) if i != j), niche)

    def test_editorial_2x3_and_banner_16x9_placements(self):
        'L7.13'
        tall = D.item_for(self.p, D.snapshot_for(self.p, dict(SPEC, placement='editorial_2x3', style='plan_grid')), 'local', 'chatgpt')
        self.assertEqual(tall['ratio'], '2:3')
        self.assertIn('<html', R.html_document(tall))
        wide = D.snapshot_for(self.p, dict(SPEC, placement='landing_16x9', style='plan_grid'))
        self.assertEqual(D.item_for(self.p, wide, 'generated', 'nano_banana_2')['ratio'], '16:9')
        with self.assertRaises(ValueError):
            D.item_for(self.p, wide, 'generated', 'chatgpt')                          # ChatGPT cannot draw 16:9 exactly
        with self.assertRaises(ValueError):
            D.snapshot_for(self.p, dict(SPEC, placement='landing_16x9', style='selector_matrix'))   # the pill column does not fit a banner

    def test_cta_is_a_bank_cta_or_a_check_button_of_the_chosen_funnel(self):
        'L7.9'
        pool = D.cta_pool(self.p, ['spam-b'])
        self.assertTrue(all(r['source'] in ('bank', 'quiz:spam-b') for r in pool))
        self.assertNotIn('Try it, 30-day money-back', [r['value'] for r in pool])
        self.assertNotIn('Continue to my plan', [r['value'] for r in pool])
        with self.assertRaises(ValueError):
            D.snapshot_for(self.p, dict(SPEC, cta='Scan your phone now'))
        s = D.snapshot_for(self.p, dict(SPEC))
        s['diagnostic']['cta'] = 'Purple marmalade'
        with self.assertRaises(ValueError):
            D.compile_copy(self.p, s)

    # ------------------------------------------------------------ the single English prompt

    def test_prompt_carries_every_selected_element_and_nothing_else(self):
        'L7.14 L7.15 L7.16 L7.17 L7.18 L7.10 L7.11 L7.20'
        s = D.snapshot_for(self.p, dict(SPEC, constraints=['max_four_rows', 'no_result_values', 'no_badges']))
        prompt = D.render(self.p, s)
        from lesson_models import visible_strings
        from copy_bank import copy_strings
        quoted = visible_strings(prompt)
        self.assertEqual(sorted(set(quoted)), sorted(copy_strings(s['copy'])))
        st = D.catalogue()['styles']['selector_matrix']
        for field in ('typography', 'palette', 'grid', 'cards', 'iconography', 'dataviz', 'imagery', 'mood'):
            self.assertIn(st[field], prompt)
        self.assertIn('empty selection matrix', prompt)
        self.assertIn('Static 4:5 advertisement', prompt)
        self.assertIn('Reading order and hierarchy', prompt)
        self.assertIn('result area is visibly empty', prompt)
        self.assertIn('no scores, no percentages', prompt)
        self.assertIn('No other text, no extra claims, statistics, badges, logos, brand names', prompt)
        mixed = D.render(self.p, D.snapshot_for(self.p, dict(SPEC, palette_from='printed_sheet')))
        self.assertIn(D.catalogue()['styles']['printed_sheet']['palette'], mixed)

    def test_language_placement_and_constraints_are_enforced(self):
        'L7.12 L7.13 L7.11'
        with self.assertRaises(ValueError):
            D.snapshot_for(self.p, dict(SPEC, language='es-US'))
        with self.assertRaises(ValueError):
            D.snapshot_for(self.p, dict(SPEC, placement='landing_16x9'))
        with self.assertRaises(ValueError):
            D.snapshot_for(self.p, dict(SPEC, parameters=['q1', 'q3', 'q4', 'q5', 'q7']))       # max_four_rows
        with self.assertRaises(ValueError):
            D.snapshot_for(self.p, dict(SPEC, constraints=['high_contrast', 'brand_colors']))
        with self.assertRaises(ValueError):
            D.snapshot_for(self.p, dict(SPEC, cta='Take the free check with PersProtect.', constraints=['no_logo']))
        s = D.snapshot_for(self.p, dict(SPEC, placement='reels_stories_9x16'))
        self.assertEqual(s['ratio'], '9:16')
        res = D.interview(self.p, dict({k: FULL[k] for k in D.STEPS[:8]}, language='es-US'))
        self.assertEqual(res['key'], 'language')
        self.assertTrue(res['clarify'])

    # ------------------------------------------------------------ gates

    def test_final_gate_catches_tampering_and_generated_items_need_max_review(self):
        'L7.14 L7.17 L7.18 L7.1'
        batch = D.plan(self.p, dict(SPEC, route='generated'), self.out, self.state)
        item = batch['items'][0]
        self.assertEqual(D.flags(self.p, item), [])
        import provider_request as G
        self.assertFalse(G.snapshot_provenance(item, self.p))
        G.static_prompt(item)                                                          # quiz answers like "10+" pass the copy policy
        for mutate in (lambda i: i['copy'].update(cta='Scan now'), lambda i: i.update(prompt=i['prompt'] + ' Add a "Trusted" badge.'),
                       lambda i: i['effective_snapshot']['diagnostic']['rows'].reverse(),
                       lambda i: i['effective_snapshot']['diagnostic'].update(quiz_js_sha256='0' * 64)):
            bad = deepcopy(item)
            mutate(bad)
            self.assertTrue(D.flags(self.p, bad))
        bdir = self.out / batch['batch_id']
        manifest = read_json(bdir / 'batch.json')
        with self.assertRaises(ValueError):
            D.verify_batch(manifest, self.state)
        with self.assertRaises(ValueError):
            D.review_items(bdir, self.state, 'Claude', EVIDENCE)
        D.review_items(bdir, self.state, 'Max', EVIDENCE)
        self.assertTrue(D.verify_batch(read_json(bdir / 'batch.json'), self.state))
        local = D.plan(self.p, dict(SPEC), self.out, self.state)
        with self.assertRaises(ValueError):
            D.verify_batch(read_json(self.out / local['batch_id'] / 'batch.json'), self.state)

    def test_every_subniche_plans_reviews_and_passes_the_send_gate(self):
        'L7.5 L7.18'
        import provider_request as G
        from outputs import copy_policy
        import lint
        for niche in ('spam_calls', 'data_brokers', 'identity_theft', 'scammers', 'fake_sites', 'leaks'):
            with self.subTest(niche=niche):
                end = D.interview(self.p, dict(niche='privacy', subniche=niche, audience='skip', problem='skip', parameters='skip', cta='skip',
                                               style='skip', constraints=[], language='en-US', placement='skip'))
                batch = D.plan(self.p, dict(end['spec'], route='generated'), self.out, self.state)
                bdir = self.out / batch['batch_id']
                self.assertEqual(copy_policy(batch['items'][0]), [])                    # «just» inside the verbatim quiz string passes
                self.assertEqual(lint.lint_batch(read_json(bdir / 'batch.json'))['blocks'], 0)
                D.review_items(bdir, self.state, 'Max', EVIDENCE)
                manifest = read_json(bdir / 'batch.json')
                self.assertTrue(D.verify_batch(manifest, self.state))
                item = manifest['items'][0]
                G.check_text(item['model'], dict(prompt=item['prompt'], aspect_ratio=item['ratio']), item)   # the subscription send gate accepts it
        self.assertTrue(lint.lint_item({'hook': 'Just checking how exposed I am'}, {}, self.p['guardrails']))   # the same words as ad copy: still blocked
        quiz_line = {'labels': ['Just checking how exposed I am']}
        self.assertTrue(lint.lint_item(quiz_line, {}, self.p['guardrails']))                 # labels of any other route: still blocked
        other = dict(kind='static', copy=quiz_line, effective_snapshot={})
        self.assertEqual(lint.quiz_strings(other), frozenset())
        from outputs import copy_policy
        self.assertTrue(copy_policy(dict(other, hook='Your address may be one search away.')))
        brokers = D.item_for(self.p, D.snapshot_for(self.p, dict(SPEC, subniche=['data_brokers'], persona='man_48', hook='H074', funnel='data-a',
                                                                  parameters=['q1', 'q6', 'q2'])), 'local', 'chatgpt')
        self.assertIn('Just checking how exposed I am', lint.quiz_strings(brokers))         # only the item's own selected quiz rows
        moved = deepcopy(brokers)
        moved['effective_snapshot']['diagnostic']['rows'] = moved['effective_snapshot']['diagnostic']['rows'][:1][:0] or [dict(text='x', options=[])]
        self.assertNotIn('Just checking how exposed I am', lint.quiz_strings(moved))

    def test_plates_are_registry_art_paper_only_for_a_sheet_and_the_persona_own_photo(self):
        'L7.22 L7.23 L7.6'
        sheet = D.snapshot_for(self.p, dict(SPEC, style='printed_sheet'))
        self.assertTrue(any(k in sheet['diagnostic']['plate']['art_id'] for k in ('clipboard', 'booklet', 'poster', 'letter', 'notebook')))
        photo = D.snapshot_for(self.p, dict(SPEC, style='photo_selectors'))
        self.assertIn('woman_55', photo['diagnostic']['plate']['art_id'])
        man = D.snapshot_for(self.p, dict(SPEC, style='photo_selectors', persona='man_48'))
        self.assertIn('man_48', man['diagnostic']['plate']['art_id'])
        with self.assertRaises(ValueError):
            D.snapshot_for(self.p, dict(SPEC, style='photo_selectors', persona='grandpa_68'))
        with self.assertRaises(ValueError):
            D.snapshot_for(self.p, dict(SPEC, style='printed_sheet', plate='art_21_surface_phone_screen_4x5'))
        self.assertIsNone(D.snapshot_for(self.p, dict(SPEC))['diagnostic']['plate'])

    # ------------------------------------------------------------ local render (fake raster + fake OCR)

    def fake_render(self, spec, read, proof_read=None, colors=('rgb(29, 35, 80)', 'rgb(255, 255, 255)')):
        batch = D.plan(self.p, spec, self.out, self.state)
        bdir = self.out / batch['batch_id']
        item = read_json(bdir / 'batch.json')['items'][0]
        from textcheck import expected_strings
        from anim_compile import RATIOS, file_hash
        wanted = expected_strings(item)

        def rasterizer(it, media, doc):
            w, h = RATIOS[it['ratio']]
            write_png(media, w, h)
            folder = media.parent / (it['id'] + '.crops')
            folder.mkdir(exist_ok=True)
            clips = []
            for n, t in enumerate(wanted):
                path = folder / f'{n:02d}.png'
                write_png(path, 40 + n, 20)
                clips.append(dict(text=t, path=str(path), sha256=file_hash(path)))
            proof = media.parent / (it['id'] + '.proof.png')
            write_png(proof, 60, 60)
            self.assertIn('data-text', doc)
            return dict(overflow=False, overlaps=False, on_face=False, tiny=False, clips=clips,
                        texts=[dict(text=t, box=[0, 0, 1, 1], color=colors[0], bg=colors[1], over_image=False) for t in wanted],
                        proof=dict(path=str(proof), sha256=file_hash(proof), order=[c['text'] for c in clips], crops=[c['sha256'] for c in clips]))

        def engine(path):
            return (proof_read if proof_read is not None else read) if str(path).endswith('.proof.png') else read
        return bdir, item, R.render_batch(bdir, rasterizer=rasterizer, engine=engine)[item['id']]

    def test_local_render_pass_unverified_fail_and_human_text_confirmation(self):
        'L7.15 L7.17 L7.19 L7.20 L7.21 L7.22 L7.23'
        from textcheck import expected_strings
        wanted = expected_strings(dict(copy=D.snapshot_for(self.p, SPEC)['copy']))
        bdir, item, qa = self.fake_render(dict(SPEC), wanted)
        self.assertEqual(qa['status'], 'PASS')
        skip_no = [w for w in wanted if w != 'No']
        bdir2, item2, qa2 = self.fake_render(dict(SPEC), skip_no, skip_no)
        self.assertEqual(qa2['text']['status'], 'UNVERIFIED')
        bdir3, item3, qa3 = self.fake_render(dict(SPEC), wanted + ['Trusted by millions'])
        self.assertEqual(qa3['text']['status'], 'FAIL')
        swapped = [w.replace('Yes', 'Maybe') for w in wanted]
        self.assertEqual(self.fake_render(dict(SPEC), wanted, swapped)[2]['text']['status'], 'FAIL')    # the crops disagree with the frame
        self.assertEqual(self.fake_render(dict(SPEC), [], [])[2]['text']['status'], 'FAIL')                # nothing read is not a skip
        short = [w for w in wanted if w not in ('Yes', 'No', 'Not sure', 'Never')]
        self.assertEqual(self.fake_render(dict(SPEC), short, short)[2]['text']['status'], 'FAIL')          # too much unread
        hand = [w.replace('Sometimes', 'Somefimes') for w in wanted]
        self.assertEqual(self.fake_render(dict(SPEC, style='handwritten_table'), hand)[2]['text']['status'], 'FAIL')
        dark = self.fake_render(dict(SPEC), wanted, colors=('rgb(40, 40, 40)', 'rgb(29, 35, 80)'))[2]
        self.assertEqual(dark['contrast']['status'], 'FAIL')
        self.assertEqual(self.fake_render(dict(SPEC), wanted + ['Trusted'], skip_no)[2]['text']['status'], 'FAIL')  # extra text beats a skip
        bdir4, item4, qa4 = self.fake_render(dict(SPEC), None)
        self.assertEqual((qa4['text']['status'], qa4['status']), ('BLOCKED', 'BLOCKED'))                    # no OCR engine: nothing read
        with self.assertRaises(ValueError):
            R.verdict(bdir4, item4['id'], 'approve', 'Polina', 'read it', confirm_text=True)              # not clearable by a click
        R.verdict(bdir2, item2['id'], 'approve', 'Polina', 'ok')
        with self.assertRaises(ValueError):
            R.export(bdir2)
        R.verdict(bdir2, item2['id'], 'approve', 'Polina', 'read every line', confirm_text=True)
        self.assertTrue((R.export(bdir2) / (item2['id'] + '.png')).is_file())
        with self.assertRaises(ValueError):
            R.verdict(bdir, item['id'], 'approve', 'Claude', 'auto')
        with self.assertRaises(ValueError):
            R.verdict(bdir3, item3['id'], 'approve', 'Polina', 'ok', confirm_text=True)       # a FAIL is never cleared by a flag
        album = R.album(bdir)
        self.assertTrue(Path(album['album']).is_file())
        self.assertEqual(album['items'][0]['status'], 'PASS')

    def test_palettes_and_constraints_reach_the_render(self):
        'L7.11 L7.15 L7.16'
        s = D.snapshot_for(self.p, dict(SPEC, constraints=['brand_colors']))
        item = D.item_for(self.p, s, 'local', 'chatgpt')
        self.assertIn('#0E93B8', R.html_document(item))
        for pal in D.catalogue()['styles']:                                    # every layout × every palette renders (bg2 always present)
            self.assertIn('<html', R.html_document(D.item_for(self.p, D.snapshot_for(self.p, dict(SPEC, palette_from=pal)), 'local', 'chatgpt')))
        mixed = R.palette(D.snapshot_for(self.p, dict(SPEC, palette_from='printed_sheet'))['diagnostic'])
        self.assertEqual((mixed['ink'], mixed['paper']), (R.PALETTES['printed_sheet']['ink'], R.PALETTES['printed_sheet']['paper']))
        docs = {st: R.html_document(D.item_for(self.p, D.snapshot_for(self.p, dict(SPEC, style=st)), 'local', 'chatgpt'))
                for st in D.catalogue()['styles']}
        self.assertEqual(len(set(docs.values())), 5)
        self.assertIn('class="opt" data-text="Sometimes"', docs['selector_matrix'])           # each answer option is its own UI element
        self.assertIn('<table class="matrix">', docs['selector_matrix'])
        self.assertIn('<td class="opt" data-text="Sometimes">', docs['plan_grid'])
        self.assertIn('<span class="box"></span>', docs['printed_sheet'])
        self.assertLess(docs['printed_sheet'].index('data-part="sheet"'), docs['printed_sheet'].index('data-part="cta"'))   # the CTA is printed on the sheet


@unittest.skipIf(os.name != 'nt' or os.environ.get('FACTORY_SKIP_LIVE') == '1', 'local Chromium + Windows OCR only')
class LiveRender(Base):
    def render_one(self, p, style):
        batch = D.plan(p, dict(SPEC, style=style), self.out, self.state)
        return next(iter(R.render_batch(self.out / batch['batch_id']).values()))

    def test_live_render_of_a_16x9_banner(self):
        'L7.13'
        batch = D.plan(load_presets(), dict(SPEC, placement='landing_16x9', style='plan_grid'), self.out, self.state)
        qa = next(iter(R.render_batch(self.out / batch['batch_id']).values()))
        self.assertEqual((qa['layout']['status'], qa['contrast']['status']), ('PASS', 'PASS'))
        self.assertIn(qa['text']['status'], ('PASS', 'UNVERIFIED'))

    def test_live_render_of_all_five_styles(self):
        'L7.19 L7.20 L7.21 L7.22 L7.23'
        p = load_presets()
        try:
            from anim_render import ChromiumStates  # noqa: F401
            import competitors.browser  # noqa: F401
        except ImportError as exc:
            self.skipTest('Playwright unavailable: ' + str(exc))
        rows = {style: self.render_one(p, style) for style in D.catalogue()['styles']}
        for style, row in rows.items():
            self.assertEqual((row['layout']['status'], row['contrast']['status'], row['plate']['status']), ('PASS', 'PASS', 'PASS'), style)
        self.assertTrue(all(rows[s]['text']['status'] in ('PASS', 'UNVERIFIED') for s in ('selector_matrix', 'photo_selectors', 'printed_sheet')))
        self.assertEqual(rows['handwritten_table']['text']['status'], 'PASS')   # Delius: OCR reads every word of the handwriting on this PNG (Max 19.10)


if __name__ == '__main__':
    unittest.main()
