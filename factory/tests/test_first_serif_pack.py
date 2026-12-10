"""C27 first revised design: planning evidence only, no media or approvals."""
from factory.tests.test_studio import StudioBase
from factory.tests.test_studio_custom_pack import IDS, HOOK, CTA

class FirstSerifPack(StudioBase):
    def revised_order(self, media='static', music=None):
        import studio as S
        oid = self.js('new', '--media', media, '--basis', 'concept:C27')['order']
        self.js('set', '--order', oid, '--set', 'concept=C27')
        ctx = S.Ctx(self.order(oid), self.out, self.state, self.orders)
        pairs = [f'{k}={v}' for k,v in ctx.concepts['C27']['studio_fixed'].items()
                 if media == 'animated' or k not in ('zoom_profile','duration','music')]
        if music is not None:
            pairs.append('music='+music)
        pairs.append('pack_values='+','.join(IDS))
        self.js('set', '--order', oid, *[a for pair in pairs for a in ('--set',pair)])
        return oid

    def test_animated_contract_has_matching_motion_and_common_music_gate(self):
        import studio as S
        oid = self.revised_order('animated', 'none')  # explicit TEST selection, not production audio decision
        card = self.js('card','--order',oid)
        self.assertTrue(card['ok'],card['checks'])
        self.assertEqual(card['motion'].get('fps'),30)
        self.assertEqual(card['motion'],card['frozen']['motion'])
        self.assertEqual(card['motion']['duration_s'],15)
        self.assertEqual(card['motion']['profile'],'breathe')
        self.assertEqual(card['motion']['amount_percent'],5)
        self.assertEqual(card['motion']['music'],'none')
        ctx = S.Ctx(self.order(oid),self.out,self.state,self.orders)
        self.assertNotIn('music_requirement',ctx.concepts['C27'])
        self.assertEqual(S.basis_candidates(ctx,'concept:C27')[0],['C27'])
        self.assertFalse(self.order(oid).get('approvals'))
        self.cli('go','--order',oid,'--sample',ok=False)

    def test_new_declared_media_scope_is_checked_at_shared_basis_gate(self):
        import studio as S
        oid = self.revised_order()
        order = self.order(oid)
        order['media'] = 'video'
        ctx = S.Ctx(order,self.out,self.state,self.orders)
        with self.assertRaises(S.Refusal):
            S.basis_candidates(ctx,'concept:C27')
        with self.assertRaises(S.Refusal):
            S.build_card(ctx)

    def test_silent_local_zoom_spec_matches_card_without_rendering(self):
        import studio as S
        oid = self.revised_order('animated','none')
        ctx = S.Ctx(self.order(oid),self.out,self.state,self.orders)
        card = S.build_card(ctx)
        # TEST-only evidence and metadata; no source media, approval, attach or render saved.
        ctx.order['approvals']['card'] = dict(evidence='EXPLICIT TEST ONLY: silent spec, not Max approval')
        img = dict(width=1080,height=1920,path='TEST-NOT-A-MEDIA-SOURCE.png',sha256='0'*64,
                   text=dict(ocr='unavailable',expected=[],max_zoom='+5%',cropped_at_max_zoom=[]))
        spec,ad_ok = S.zoom_spec(ctx,'base',img,'EXPLICIT TEST ONLY')
        self.assertTrue(ad_ok)
        for key in ('profile','amount_percent','duration_s','fps'):
            self.assertEqual(spec['zoom'][key],card['motion'][key])
        self.assertEqual([spec['zoom']['width'],spec['zoom']['height']],[1080,1920])
        self.assertTrue(spec['zoom']['whole_frame'])
        self.assertEqual(spec['music']['mode'],'none')
        img.update(width=940,height=1672)
        with self.assertRaises(S.Refusal):
            S.zoom_spec(ctx,'base',img,'EXPLICIT TEST ONLY')

    def test_selected_registry_track_retains_common_license_gate(self):
        from unittest.mock import patch
        import studio as S
        oid = self.revised_order('animated','none')
        ctx = S.Ctx(self.order(oid),self.out,self.state,self.orders)
        ctx.order['answers']['music'] = dict(value='TEST-track',by='test')
        metadata = dict(track_id='TEST-track',file='TEST-not-an-audio-file.mp3',sha256='0'*64,
                        title='TEST metadata only',status='approved',paid_ads_allowed=True,license_evidence='TEST NOT LICENSE')
        with patch.object(S,'track',return_value=metadata):
            card = S.build_card(ctx)
            self.assertTrue(card['ok'],card['checks'])
            self.assertFalse(any('прототип' in g for g in card['gates']))
            self.assertEqual(card['motion']['music'],'TEST-track')
            self.assertEqual(card['frozen']['motion'],card['motion'])
            ctx.order['approvals']['card'] = dict(evidence='EXPLICIT TEST ONLY')
            img = dict(width=1080,height=1920,path='TEST-NOT-A-MEDIA-SOURCE.png',sha256='0'*64,
                       text=dict(ocr='unavailable',expected=[],max_zoom='+5%',cropped_at_max_zoom=[]))
            spec,ad_ok = S.zoom_spec(ctx,'base',img,'EXPLICIT TEST ONLY')
            self.assertTrue(ad_ok)
            self.assertEqual(spec['music']['ad_license_status'],'licensed')
        metadata.update(status='prototype_only',paid_ads_allowed=False)
        with patch.object(S,'track',return_value=metadata):
            card = S.build_card(ctx)
            self.assertTrue(any('прототип' in g for g in card['gates']))
            spec,ad_ok = S.zoom_spec(ctx,'base',img,'EXPLICIT TEST ONLY')
            self.assertFalse(ad_ok)
            self.assertEqual(spec['music']['ad_license_status'],'prototype_only')

    def test_selected_registry_music_processing_is_disclosed_before_approval(self):
        import studio as S
        from unittest.mock import patch
        oid = self.revised_order('animated','none')
        ctx = S.Ctx(self.order(oid),self.out,self.state,self.orders)
        ctx.order['answers']['music'] = dict(value='TEST-track',by='test')
        metadata = dict(track_id='TEST-track',file='TEST-not-audio.mp3',sha256='0'*64,status='approved',paid_ads_allowed=True)
        with patch.object(S,'track',return_value=metadata):
            card = S.build_card(ctx)
        processing = dict(loudness_lufs=-18,true_peak_db=-1.5,fade_in_s=0,fade_out_s=1)
        self.assertEqual(card['motion'].get('music_processing'),processing)
        self.assertEqual(card['motion'],card['frozen']['motion'])
        self.assertIn('loudnorm -18 LUFS / -1.5 dBTP',S.render_card(card))
        self.assertFalse(self.order(oid).get('approvals'))

    def test_audio_remains_unanswered_without_an_explicit_selection(self):
        oid = self.revised_order('animated')
        self.assertFalse(self.js('next','--order',oid)['done'])
        self.cli('card','--order',oid,ok=False)
        self.assertNotIn('music',self.order(oid)['answers'])
        self.assertFalse(self.order(oid).get('approvals'))

    def test_registered_profile_schema_rejects_unknown_or_unscoped_contract(self):
        import copy
        import concepts as C
        from prompt_builder import load_presets
        p = load_presets()
        self.assertEqual(C.validate_concepts(p),[])
        for key,value in [('visual_profile','unknown'),('casting_presets',None),('fixed_controls',{}),('studio_media',['video'])]:
            bad = copy.deepcopy(p)
            next(c for c in bad['concepts'] if c['id']=='C27')[key] = value
            self.assertTrue(C.validate_concepts(bad),key)
        for key,value in [('headline_font',''),('format','alert_card'),('layout',None),('injected_copy','false claim')]:
            bad = copy.deepcopy(p)
            bad['brand']['authored_visual_profiles']['exposure_fullframe_serif'][key] = value
            self.assertTrue(C.validate_concepts(bad),key)

    def test_profile_is_not_an_arbitrary_font_or_layout_bypass(self):
        import copy
        import studio as S
        import concepts as C
        from prompt_builder import build_concept_prompt
        oid = self.revised_order()
        ctx = S.Ctx(self.order(oid),self.out,self.state,self.orders)
        original = S.static_plan(ctx,1)['base_item']
        bad = copy.deepcopy(original)
        bad['effective_snapshot']['visual_profile']['headline_font'] = 'Comic Sans'
        bad['prompt'] = build_concept_prompt(ctx.presets,bad['effective_snapshot'])
        self.assertIn('effective_snapshot_truth',C.conflict_flags(ctx.presets,bad))
        injected = copy.deepcopy(original)
        injected['concept_ref'] = 'C23'
        self.assertIn('effective_snapshot_truth',C.conflict_flags(ctx.presets,injected))
        altered_scene = copy.deepcopy(original)
        altered_scene['scene'] = altered_scene['effective_snapshot']['scene'] = 'S19'
        altered_scene['prompt'] = build_concept_prompt(ctx.presets,altered_scene['effective_snapshot'])
        self.assertIn('effective_snapshot_truth',C.conflict_flags(ctx.presets,altered_scene))
        stripped = copy.deepcopy(original)
        stripped['effective_snapshot'].pop('visual_profile')
        stripped['prompt'] = build_concept_prompt(ctx.presets,stripped['effective_snapshot'])
        self.assertIn('effective_snapshot_truth',C.conflict_flags(ctx.presets,stripped))

    def test_static_first_design_is_bound_to_real_planner_prompts(self):
        from prompt_builder import load_presets
        import studio as S
        import concepts as C
        p = load_presets()
        self.assertIn('C27', [c['id'] for c in p['concepts']], 'first revised design must be a new declared concept, not overwrite C23')
        oid = self.revised_order()
        card = self.js('card','--order',oid)
        self.assertTrue(card['ok'],card['checks'])
        ctx = S.Ctx(self.order(oid),self.out,self.state,self.orders)
        items = S.static_plan(ctx,4,vary='persona')['batch']['items']
        self.assertEqual([i['persona'] for i in items],IDS)
        self.assertEqual([v['prompt'] for v in card['casting']],[i['prompt'] for i in items])
        for item in items:
            snap = item['effective_snapshot']
            self.assertEqual(snap['visual_profile']['id'],'exposure_fullframe_serif')
            self.assertEqual(snap['text_side'],'bottom')
            self.assertEqual(item['copy']['hook'],HOOK)
            self.assertEqual(item['copy']['cta'],CTA)
            self.assertEqual(item['copy']['labels'],[])
            sections = C.prompt_sections(item['prompt'])
            self.assertIn('full-frame photographic poster',sections['COMPOSITION'].lower())
            self.assertIn('lower-left',sections['COMPOSITION'])
            self.assertIn('separate bottom CTA strip',sections['COMPOSITION'])
            self.assertIn('large high-contrast serif',sections['TYPOGRAPHY'])
            self.assertNotIn('Geist',sections['TYPOGRAPHY'])
            self.assertNotIn('right text area',sections['COMPOSITION'])
            self.assertIn('face or phone',sections['COMPOSITION'])
            self.assertIn('no readable text',sections['ENVIRONMENT'].lower())
            self.assertEqual(C.conflict_flags(p,item),[])
        self.assertEqual(card['visual_profile'],items[0]['effective_snapshot']['visual_profile'])
        self.assertEqual(card['frozen']['visual_profile'],card['visual_profile'])
        self.assertIsNone(card['frozen']['motion'])
        self.assertFalse(self.order(oid).get('approvals'))
        self.assertFalse(list(self.out.glob('*/batch.json')))
