"""Adversarial contract/copy/attribution tests; no network or paid calls."""
import copy
import io
import json
import math
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
import anim
import anim_compile as C
from prompt_builder import load_presets


class ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.presets=load_presets()
        snap,src,_=anim.resolve('C02',presets=cls.presets)
        cls.base=C.compile_spec(snap,src)

    def test_valid_spec_and_exact_frames(self):
        C.validate_spec(self.base,self.presets)
        self.assertEqual(len(self.base['keyframes']),450)
        self.assertEqual(self.base['keyframes'][-1]['at_s'],449/30)

    def test_unknown_top_level_key(self):
        s=copy.deepcopy(self.base);s['html']='<script/>'
        with self.assertRaisesRegex(C.Refusal,'schema'):C.validate_spec(s)

    def test_unknown_nested_key(self):
        for key in ('canvas','audio','template','variation','brand','motion'):
            with self.subTest(key=key):
                s=copy.deepcopy(self.base);s[key]['unknown']='oops'
                with self.assertRaises(C.Refusal):C.validate_spec(s)

    def test_free_text_layer_refused(self):
        s=copy.deepcopy(self.base);s['layers'][1]['text']='Hello'
        with self.assertRaisesRegex(C.Refusal,'schema'):C.validate_spec(s)

    def test_unknown_copy_slot(self):
        s=copy.deepcopy(self.base);s['copy']['price']='$7'
        with self.assertRaisesRegex(C.Refusal,'unknown_string'):C.validate_spec(s)

    def test_snapshot_tamper(self):
        s=copy.deepcopy(self.base);s['effective_snapshot']['copy']['hook']='Changed'
        with self.assertRaisesRegex(C.Refusal,'snapshot_tamper'):C.validate_spec(s)

    def test_layer_bbox_tamper(self):
        s=copy.deepcopy(self.base);next(l for l in s['layers'] if l['id']=='hook')['bbox'][0]=0
        with self.assertRaisesRegex(C.Refusal,'layer_tamper'):C.validate_spec(s)

    def test_template_and_font_tamper(self):
        for key in ('template','brand'):
            s=copy.deepcopy(self.base)
            if key=='template':s[key]['sha256']='0'*64
            else:s[key]['fonts'][0]['sha256']='0'*64
            with self.assertRaises(C.Refusal):C.validate_spec(s)

    def test_version_required(self):
        s=copy.deepcopy(self.base);del s['version']
        with self.assertRaisesRegex(C.Refusal,'schema'):C.validate_spec(s)

    def test_unknown_template(self):
        with self.assertRaisesRegex(C.Refusal,'unknown_template'):C.template('../A03')

    def test_missing_authored_role(self):
        src=copy.deepcopy(self.base['copy_sources']);del src['roles']['proof'];src['roles_sha256']=C.digest(src['roles'])
        with self.assertRaisesRegex(C.Refusal,'missing_role'):C.copy_from_sources(self.base['effective_snapshot'],src,C.template('A03'))

    def test_formula_maps_and_snapshot_roles(self):
        for formula,roles in C.FORMULAS.items():
            src=copy.deepcopy(self.base['copy_sources']);src['formula']=formula
            cp=C.copy_from_sources(self.base['effective_snapshot'],src,C.template('A03'))
            layers=C.compile_layers(C.template('A03'),'9:16',cp,formula)
            self.assertEqual([l['copy_ref'] for l in layers if l['type']=='list_item'],roles)
            for role in roles:self.assertEqual(cp[role],src['roles'][role])

    def test_copy_adversarial_all_slots(self):
        attacks=['Your phone number is being sold.','Are you over 65?','$9.99 a month.','Your information has been removed.']
        for text in attacks:
            for slot in ('sub','label_0','ui_notification','proof'):
                with self.subTest(text=text,slot=slot),self.assertRaises(C.Refusal):
                    C.lint_copy({slot:text},self.base['copy_sources'],self.presets)

    def test_free_only_email_cta(self):
        for text,slot in [('Free email check','hook'),('Free','label_0'),('Free','ui_notification'),('Check your number free','cta'),('Free removal requests','cta')]:
            with self.subTest(text=text,slot=slot),self.assertRaises(C.Refusal):
                C.lint_copy({slot:text},self.base['copy_sources'],self.presets)
        for text in ('Take the free check','Check your email free.'):
            self.assertTrue(C.lint_copy({'cta':text},self.base['copy_sources'],self.presets))

    def test_html_url_and_expressions_not_copy(self):
        for text in ('<b>check</b>','https://example.test','Text\\Ninjection'):
            with self.assertRaises(C.Refusal):C.lint_copy({'sub':text},self.base['copy_sources'],self.presets)

    def test_bad_ranges_and_nan(self):
        for params in ({'amplitude':.09},{'period_s':4},{'amplitude':float('nan')},{'phase_s':-1}):
            with self.assertRaisesRegex(C.Refusal,'bad_range'):C.camera('breathe',**params)
        with self.assertRaises(C.Refusal):C.camera('push',to=1.2)
        with self.assertRaises(C.Refusal):C.camera('drift',x=.021)

    def test_unsupported_phase_two(self):
        for kind in ('tour','whip_zoom','typewriter'):
            with self.assertRaisesRegex(C.Refusal,'unsupported_effect'):C.camera(kind)

    def test_breathe_math_peak_and_phase(self):
        m=C.camera()
        self.assertAlmostEqual(C.motion_value(m,7.5,15)['scale'],1.05)
        self.assertAlmostEqual(C.motion_value(m,0,15)['scale'],1)
        self.assertAlmostEqual(C.motion_value(m,15,15)['scale'],1)
        self.assertAlmostEqual(C.motion_value(C.camera('breathe',phase_s=1),8.5,15)['scale'],1.05)

    def test_canonical_layer_keyframes_reveal_pop_slide(self):
        s=copy.deepcopy(self.base)
        frames=s['layer_keyframes']['row_0']
        self.assertEqual(frames[0]['opacity'],1)
        self.assertAlmostEqual(frames[39]['opacity'],1)
        self.assertEqual(frames[-1]['opacity'],1)
        layers=[{'id':'pop','motion':{'preset':'text_pop','at_s':0}},
                {'id':'slide','motion':{'preset':'text_slide','at_s':0,'offset_px':32}}]
        states=C.layer_keyframes(layers,15)
        self.assertEqual(states['pop'][0]['scale'],.92)
        self.assertEqual(states['pop'][15]['scale'],1)
        self.assertEqual(states['slide'][0]['y_px'],32)
        self.assertEqual(states['slide'][15]['y_px'],0)
        s['layer_keyframes']['row_0'][0]['opacity']=0
        with self.assertRaisesRegex(C.Refusal,'keyframe_tamper'):C.validate_spec(s)

    def test_a13_incompatible_formula_and_matrix_audio_alias(self):
        ps=copy.deepcopy(self.presets)
        next(c for c in ps['concepts'] if c['id']=='C02')['formula']='FAB'
        with self.assertRaisesRegex(C.Refusal,'incompatible_cell'):anim.plan('C02',tid='A13',presets=ps)
        with self.assertRaisesRegex(C.Refusal,'no_op'):anim.plan('C02',matrix=True,identity=lambda t:'same')

    def test_drift_overscan(self):
        m=C.camera('drift')
        for t in (0,7.5,15):
            value=C.motion_value(m,t,15)
            self.assertGreaterEqual((value['scale']-1)/2,abs(value['x']))
            self.assertGreaterEqual((value['scale']-1)/2,abs(value['y']))

    def test_packs_one_factor_and_music_visual_lock(self):
        specs=anim.plan('C02',vary='music,motion,template',identity=lambda t:t['sha256'])
        self.assertEqual(len(specs),4)
        for s,axis in zip(specs[1:],['music','motion','template']):
            self.assertEqual(s['variation']['changed'],[axis])
            self.assertEqual(s['concept_ref'],'C02')
        keys0=C.cache_keys(specs[0],{'sha256':'a','license_sha256':'b','platforms':[]})
        keys1=C.cache_keys(specs[1],{'sha256':'c','license_sha256':'d','platforms':[]})
        self.assertEqual(keys0['video'],keys1['video'])
        self.assertEqual(keys0['raster'],keys1['raster'])
        self.assertNotEqual(keys0['mux'],keys1['mux'])

    def test_same_decoded_audio_refused(self):
        with self.assertRaisesRegex(C.Refusal,'no_op'):anim.plan('C02',vary='music',size=3,identity=lambda t:'same')

    def test_identical_profile_alias_refused(self):
        table=C.profiles();table['font_profile']['alias']=table['font_profile']['standard']
        with patch('anim.profiles',return_value=table),self.assertRaisesRegex(C.Refusal,'no_op'):
            anim.variant(self.base,'font_profile','alias')

    def test_noop_spec_refused(self):
        with self.assertRaisesRegex(C.Refusal,'no_op'):anim.variant(self.base,'motion','breathe')

    def test_one_factor_rejects_extra_change(self):
        s=copy.deepcopy(self.base);s['audio']['track_id']='other';s['motion']=C.camera('push')
        with self.assertRaisesRegex(C.Refusal,'one_factor'):anim.attribution(self.base,s,'music')

    def test_font_layout_derived_and_new_cache(self):
        s=anim.variant(self.base,'font_profile','bold')
        self.assertEqual(s['copy'],self.base['copy'])
        self.assertEqual(s['audio'],self.base['audio'])
        self.assertIn('layout',s['variation']['derived_changed'])

    def test_hook_same_concept(self):
        s=anim.variant(self.base,'hook','H020',self.presets)
        self.assertEqual(s['effective_snapshot']['copy']['sub'],self.base['effective_snapshot']['copy']['sub'])
        self.assertEqual(s['variation']['changed'],['hook'])
        with self.assertRaisesRegex(C.Refusal,'foreign_hook'):anim.variant(self.base,'hook','H002',self.presets)

    def test_one_hook_concept_refuses(self):
        ps=copy.deepcopy(self.presets)
        next(c for c in ps['concepts'] if c['id']=='C02')['hook_ids']=['H037']
        with self.assertRaisesRegex(C.Refusal,'insufficient_variants'):anim.plan('C02',vary='hook',presets=ps)

    def test_matrix_is_interaction_and_bounded(self):
        from factory.tests.music_fixture38 import fixture
        with fixture():
            specs=anim.plan('C02',matrix=True,identity=lambda t:t['sha256'])
        self.assertEqual(len(specs),96)
        self.assertTrue(all(s['variation']['interaction'] for s in specs))
        self.assertTrue(all(s['concept_ref']=='C02' for s in specs))

    def test_ratios_have_independent_positions(self):
        a=anim.plan('C02',ratio='9:16',size=3)[0]
        b=anim.plan('C02',ratio='4:5',size=3)[0]
        self.assertNotEqual(next(l for l in a['layers'] if l['id']=='hook')['bbox'],next(l for l in b['layers'] if l['id']=='hook')['bbox'])
        self.assertEqual(b['canvas']['height'],1350)

    def test_pack_size_and_foreign_concept_refusals(self):
        with self.assertRaises(C.Refusal):anim.plan('C02',size=2)
        with self.assertRaises(C.Refusal):anim.plan('OTHER')

    def test_hermes_and_capabilities_actions(self):
        from factory import factory as f
        self.assertEqual(f.manual_gaps(),[])
        stream=io.StringIO()
        with redirect_stdout(stream):self.assertEqual(f.main(['capabilities','--json']),0)
        actions=json.loads(stream.getvalue())['command_actions']['anim']
        # BRIEF-30 adds `still` (settled PNG at 0 credits)
        self.assertEqual(set(actions),{'pack','render','still','qa','album','verdict','export','music','art','capabilities'})
        self.assertEqual(set(actions['music']['actions']),{'list','import','inspect','approve','block','audit'})


if __name__=='__main__':unittest.main()

from factory.tests.anim_fixture27 import install
install(globals())
