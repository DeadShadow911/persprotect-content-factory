"""Approved brief planning only: no generation, renders or production approvals."""
from factory.tests.test_studio import StudioBase
from factory.tests.test_studio_custom_pack import IDS, HOOK, CTA

class FourStaticPacks(StudioBase):
    def authored_order(self, cid, values=None):
        import studio as S
        oid = self.js('new', '--media', 'static', '--basis', 'concept:' + cid)['order']
        self.js('set', '--order', oid, '--set', 'concept=' + cid)
        ctx = S.Ctx(self.order(oid), self.out, self.state, self.orders)
        fixed = ctx.concepts[cid]['studio_fixed']
        pairs = [f'{k}={v}' for k,v in fixed.items() if k not in ('zoom_profile', 'duration', 'music')]
        self.js('set', '--order', oid, *[arg for pair in pairs for arg in ('--set', pair)])
        if values is not None:
            self.js('set', '--order', oid, '--set', 'pack_values=' + ','.join(values))
        return oid

    def test_c24_scam_callers_exact_single_cast_pack(self):
        from prompt_builder import load_presets
        self.assertIn('C24', [c['id'] for c in load_presets()['concepts']])
        oid = self.authored_order('C24', IDS)
        card = self.js('card', '--order', oid)
        self.assertTrue(card['ok'], card['checks'])
        self.assertEqual([v['persona'] for v in card['casting']], IDS)
        for v in card['casting']:
            self.assertIn('smartphone', v['prompt'])
            self.assertIn('right text area', v['prompt'])
            self.assertIn('Where do scam callers get your number?', v['prompt'])
        self.assertEqual(card['sample']['text'], [['hook', 'Where do scam callers get your number?'], ['cta', CTA]])
        self.assertIsNone(card['frozen']['motion'])
        self.assertEqual(card['pack']['images'], 3)
        self.cli('go', '--order', oid, '--sample', ok=False)
        self.assertFalse(list(self.out.glob('*/batch.json')))

    def test_c25_parent_child_role_aware_pair_pack(self):
        from prompt_builder import load_presets
        import concepts as C
        import studio as S
        p = load_presets()
        self.assertIn('C25', [c['id'] for c in p['concepts']])
        pairs = ['care_daughter_mother', 'care_daughter_father', 'care_son_mother', 'care_son_father']
        oid = self.authored_order('C25', pairs)
        card = self.js('card', '--order', oid)
        self.assertTrue(card['ok'], card['checks'])
        self.assertEqual([v['persona'] for v in card['casting']], pairs)
        for v, child, parent in zip(card['casting'], ['daughter','daughter','son','son'], ['mother','father','mother','father']):
            self.assertIn(child + ' aged 40–50', v['intent'])
            self.assertIn(parent + ' aged 75', v['intent'])
            self.assertIn('parent holds the smartphone', v['prompt'])
            self.assertIn('Both faces and required hands', v['prompt'])
            self.assertIn('For the one who protects everyone else.', v['prompt'])
            self.assertNotIn('granddaughter', v['prompt'])
        ctx = S.Ctx(self.order(oid), self.out, self.state, self.orders)
        items = S.static_plan(ctx, 4, vary='persona')['batch']['items']
        self.assertEqual([i['persona'] for i in items], pairs)
        for item in items:
            self.assertEqual(C.conflict_flags(p, item), [])
            self.assertEqual(item['copy']['cta'], CTA)
        self.assertEqual(card['sample']['text'], [['hook','For the one who protects everyone else.'], ['cta', CTA]])
        self.assertFalse(self.order(oid).get('approvals'))

    def test_pair_scene_does_not_invent_service_recovery(self):
        import concepts as C
        oid = self.authored_order('C25', ['care_daughter_mother', 'care_daughter_father', 'care_son_mother', 'care_son_father'])
        card = self.js('card', '--order', oid)
        for v in card['casting']:
            hero = C.prompt_sections(v['prompt'])['HERO']
            self.assertIn('sharing an ordinary caring moment together at home', hero)
            self.assertNotIn('after ', hero)

    def test_c26_editorial_semantic_focus_and_exact_copy(self):
        from prompt_builder import load_presets
        import studio as S
        import concepts as C
        p = load_presets()
        self.assertIn('C26', [c['id'] for c in p['concepts']])
        hooks = ['H090', 'H150', 'H074', 'H092']
        oid = self.authored_order('C26', hooks)
        card = self.js('card', '--order', oid)
        self.assertTrue(card['ok'], card['checks'])
        ctx = S.Ctx(self.order(oid), self.out, self.state, self.orders)
        items = S.static_plan(ctx, 4, vary='hook')['batch']['items']
        headlines = ['Where do scam callers get your number?', "See what's exposed for your email before you pay.", 'Your address may be one search away.', 'How much can one search reveal about you?']
        self.assertEqual([i['hook_id'] for i in items], hooks)
        self.assertEqual([i['effective_snapshot']['editorial_focus'] for i in items], ['phone number', 'email', 'home address', 'combined personal profile'])
        for item, headline in zip(items, headlines):
            self.assertIsNone(item['persona'])
            self.assertIsNone(item['emotion'])
            self.assertEqual(S.full_copy(item['copy']), [('hook',headline), ('cta',CTA)])
            self.assertIn('redacted nontext graphic lines', item['prompt'])
            self.assertIn('no portrait', item['prompt'])
            self.assertIn('headline above', item['prompt'])
            self.assertIn('CTA below', item['prompt'])
            self.assertEqual(C.conflict_flags(p,item), [])
            self.assertIn('email breaches only', item['prompt'])
        self.assertEqual([v['hook_id'] for v in card['editorial']], hooks)
        self.assertEqual([v['prompt'] for v in card['editorial']], [i['prompt'] for i in items])
        self.assertEqual(card['pack']['images'], 3)
        self.assertIsNone(card['frozen']['motion'])
        self.assertFalse(self.order(oid).get('approvals'))

    def test_editorial_focus_must_match_registered_hook_even_if_prompt_is_rebuilt(self):
        import copy
        import studio as S
        import concepts as C
        from prompt_builder import build_concept_prompt
        oid = self.authored_order('C26', ['H090','H150','H074','H092'])
        ctx = S.Ctx(self.order(oid), self.out, self.state, self.orders)
        item = copy.deepcopy(S.static_plan(ctx,1)['base_item'])
        item['effective_snapshot']['editorial_focus'] = 'cosmetic blue'
        item['prompt'] = build_concept_prompt(ctx.presets,item['effective_snapshot'])
        self.assertIn('effective_snapshot_truth', C.conflict_flags(ctx.presets,item))

    def test_editorial_text_card_exposes_exact_focus_list(self):
        oid = self.authored_order('C26', ['H090','H150','H074','H092'])
        text = self.cli('card', '--order', oid)[1]
        for value in ['phone number', 'email', 'home address', 'combined personal profile']:
            self.assertIn(value,text)
        self.assertIn('Заморожено:', text)

    def test_paired_card_does_not_claim_one_causal_gender_factor(self):
        oid = self.authored_order('C25', ['care_daughter_mother','care_daughter_father','care_son_mother','care_son_father'])
        card = self.js('card', '--order', oid)
        self.assertTrue(any('casting-combination comparison' in n for n in card['notes']))

    def test_editorial_preserves_each_bank_hooks_awareness(self):
        import studio as S
        oid = self.authored_order('C26', ['H090','H150','H074','H092'])
        ctx = S.Ctx(self.order(oid), self.out, self.state, self.orders)
        items = S.static_plan(ctx,4,vary='hook')['batch']['items']
        self.assertEqual([i['copy']['awareness'] for i in items], ['PA','PrA','UA','UA'])
        self.assertEqual([i['effective_snapshot']['editorial_hook_angle'] for i in items], ['scammers','identity_theft','data_brokers','data_brokers'])

    def test_authored_lists_and_frozen_values_refuse_unapproved_defaults(self):
        import studio as S
        import pack as P
        cases = [('C24', IDS), ('C25', ['care_daughter_mother','care_daughter_father','care_son_mother','care_son_father']), ('C26',['H090','H150','H074','H092'])]
        for cid, values in cases:
            with self.subTest(concept=cid):
                oid = self.authored_order(cid)
                self.assertFalse(self.js('next', '--order', oid)['done'])
                self.cli('card','--order',oid,ok=False)
                self.cli('approve','--order',oid,'--card','--evidence','TEST refusal, not approval',ok=False)
                for bad in [values[:-1],list(reversed(values)),[values[0]]*4]:
                    self.cli('set','--order',oid,'--set','pack_values='+','.join(bad),ok=False)
                self.js('set','--order',oid,'--set','pack_values='+','.join(values))
                for pair in ['brand=off','ratio=1:1','image_source=higgsfield','pack_axis=style','pack_size=3']:
                    self.cli('set','--order',oid,'--set',pair,ok=False)
                ctx = S.Ctx(self.order(oid),self.out,self.state,self.orders)
                for kwargs in [dict(vary='style',values=values),dict(vary=ctx.answer('pack_axis'),values=None),dict(vary=ctx.answer('pack_axis'),values=values,model='alt')]:
                    opts = dict(model='chatgpt',out=self.out,state=self.state,write=False)
                    opts.update(kwargs)
                    with self.assertRaises(SystemExit):
                        P.plan_pack(ctx.presets,cid,{},'9:16',4,**opts)
                self.cli('go','--order',oid,'--sample',ok=False)
                self.cli('go','--order',oid,'--pack',ok=False)
                self.assertFalse(self.order(oid).get('approvals'))
        self.assertFalse(list(self.out.glob('*/batch.json')))

    def test_editorial_schema_refuses_cosmetic_and_incomplete_semantics(self):
        import copy
        import concepts as C
        from prompt_builder import load_presets
        for value in [[], ['phone number']*4, ['blue','white','grey','black'], ['phone number','email','home address'], {'H090':'phone number'}]:
            p = load_presets()
            next(c for c in p['concepts'] if c['id']=='C26')['editorial_variants'] = copy.deepcopy(value)
            self.assertTrue(C.validate_concepts(p))

    def test_casting_hypotheses_do_not_enter_legacy_buyer_pools(self):
        from prompt_builder import load_presets
        from factory.factory import persona_matches
        p = load_presets()
        for pid in IDS + ['care_daughter_mother','care_daughter_father','care_son_mother','care_son_father']:
            self.assertNotIn('dossier',p['personas'][pid])
            self.assertFalse(persona_matches(p,'Where do scam callers get your number?',pid))

    def test_static_card_has_no_phantom_motion(self):
        oid = self.authored_order('C23', IDS)
        card = self.js('card', '--order', oid)
        self.assertTrue(card['ok'], card['checks'])
        self.assertIsNone(card.get('motion'))
        self.assertIsNone(card['frozen'].get('motion'))
        self.assertEqual(card['sample']['text'], [['hook', HOOK], ['cta', CTA]])
        self.assertFalse(self.order(oid).get('approvals'))
        self.assertFalse(list(self.out.glob('*/batch.json')))
