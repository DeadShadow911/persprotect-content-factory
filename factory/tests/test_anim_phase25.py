"""Phase 2 regressions: independent geometry, semantics, timing and refusals."""
import copy
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
import anim
import anim_compile as C
import anim_qa as Q
import anim_render as R
from anim_layout import metadata
from factory.tests.test_anim_render import synthetic_layout


class Phase25Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base=anim.plan('C02',size=3)[0]

    def test_surface_carrier_and_text_share_affine_before_camera(self):
        for tid in ('A04','A06'):
            for kind in ('push','drift'):
                spec=anim.plan('C02',tid=tid,size=3,motion=kind)[0]
                art=next(l for l in spec['layers'] if l['id']=='art')
                surface=spec['surface_anchor']['bbox'];cx,cy=surface[:2]
                for l in spec['layers']:
                    if not l.get('surface'):continue
                    self.assertEqual(art['group'],l['group'])
                    bx,by,bw,bh=l['bbox']
                    for t in (0,.1,.5,7.5,449/30):
                        tr=C.motion_value(spec['motion'],t,15)
                        # Independently transform the carrier-relative anchor.
                        carrier_x=(cx-540)*tr['scale']+540-tr['x']*1080
                        carrier_y=(cy-960)*tr['scale']+960-tr['y']*1920
                        expected=[carrier_x+(bx-cx)*tr['scale'],carrier_y+(by-cy)*tr['scale']]
                        actual=Q.transform_box(l['bbox'],tr,1080,1920)
                        self.assertLessEqual(math.dist(expected,actual[:2]),2)
                raster=dict(base='art.png',output='out.mp4',sprites={l['id']:dict(file=l['id']+'.png',bbox=l['bbox']) for l in spec['layers'] if l.get('surface')})
                args=R.build_ffmpeg_args(spec,raster,None);graph=args[args.index('-filter_complex')+1]
                self.assertLess(graph.index('overlay'),graph.index('zoompan'))

    def test_old_pinned_text_bug_fails_even_when_contained(self):
        s=anim.plan('C02',tid='A04',size=3)[0]
        old=copy.deepcopy(s);l=next(l for l in old['layers'] if l['id']=='hook');l['group']='overlay'
        layout=synthetic_layout(old)
        r=Q.layout_qa(old,layout)
        self.assertEqual(r['status'],'FAIL')
        self.assertTrue(any('anchor registration' in i for i in r['issues']))
        with self.assertRaises(C.Refusal):C.validate_spec(old)

    def test_original_a04_fail_fixture_is_unchanged(self):
        f=C.read(HERE/'tests/fixtures/anim25/a04-regression.json')
        self.assertEqual(f['at_s'],449/30)
        self.assertEqual(f['expected'],'F*CK SPAM CALLS')
        self.assertEqual(f['rerun']['status'],'FAIL')
        self.assertEqual(f['rerun']['ocr_lines'],['SPAM'])

    def test_missing_surface_hero_and_explicit_text_only(self):
        with self.assertRaisesRegex(C.Refusal,'missing_surface'):anim.plan('C02',tid='A06',ratio='4:5',size=3)
        s=anim.plan('C02',tid='A06',ratio='4:5',layout_variant='text_only',size=3)[0]
        self.assertEqual(s['effective_capabilities']['fallback_reason'],'explicit_text_only')
        with self.assertRaisesRegex(C.Refusal,'missing_hero'):anim.plan('C02',tid='A01',layout_variant='hero_split',size=3)
        poster=anim.plan('C02',tid='A04',size=3)[0]
        with self.assertRaisesRegex(C.Refusal,'incompatible_layout'):anim.variant(poster,'layout_variant','text_only')

    def test_notification_plain_sub_is_explicit_frozen_copy_layout(self):
        base=anim.plan('C02',tid='A02',size=3)[0]
        self.assertEqual([l['copy_ref'] for l in base['layers'] if l['id'].startswith('body_')],['mechanism','offer'])
        plain=anim.variant(base,'layout_variant','plain_sub')
        self.assertEqual([l['copy_ref'] for l in plain['layers'] if l['id'].startswith('body_')],['sub'])
        self.assertEqual(base['copy'],plain['copy'])
        self.assertEqual(plain['variation']['changed'],['layout_variant'])
        C.validate_spec(plain)
        text=anim.plan('C02',tid='A04',layout_variant='text_only',size=3)[0]
        self.assertIsNone(text['art'])
        self.assertFalse(any(l.get('surface') for l in text['layers']))

    def test_new_templates_fixed_pas_maps_and_no_art(self):
        expected={'A05':['problem','mechanism','offer','proof'],'A10':['mechanism','offer','proof'],'A14':['problem','mechanism','offer']}
        for tid,roles in expected.items():
            for ratio in C.RATIOS:
                for duration in (15,20):
                    s=anim.plan('C02',tid=tid,ratio=ratio,size=3,duration_s=duration)[0]
                    C.validate_spec(s)
                    self.assertIsNone(s['art'])
                    self.assertEqual([l['copy_ref'] for l in s['layers'] if l['copy_ref'] in roles],roles)
                    self.assertEqual(len(s['keyframes']),duration*30)
                    self.assertEqual(s['effective_capabilities']['effective_layout'],s['layout_variant'])

    def test_process_three_nodes_without_unapproved_fourth(self):
        snap,src,_=anim.resolve('C02');src=copy.deepcopy(src);src['roles'].pop('proof');src['roles_sha256']=C.digest(src['roles'])
        s=C.compile_spec(snap,src,tid='A05')
        self.assertEqual(len([l for l in s['layers'] if l['id'].startswith('node_')]),3)
        self.assertNotIn('proof',s['copy'])
        src['roles']['proof']='Your information has been removed.';src['roles_sha256']=C.digest(src['roles'])
        with self.assertRaisesRegex(C.Refusal,'semantic_proof'):C.compile_spec(snap,src,tid='A05')

    def test_semantics_refuse_relabelled_panels_and_nonpas_process(self):
        s=copy.deepcopy(self.base);cp=dict(s['copy']);cp['problem']='Public listings can include your number.'
        with self.assertRaisesRegex(C.Refusal,'panel_semantics'):C.compile_layers(C.template('A13'),'9:16',cp,'PAS')
        with self.assertRaisesRegex(C.Refusal,'incompatible_cell'):C.compile_layers(C.template('A05'),'9:16',cp,'FAB')

    def test_independent_axes_copy_audio_art_frozen_and_cache(self):
        s=anim.plan('C02',tid='A05',vary='layout_variant,style_profile,timing_profile',size=4)
        for v,axis in zip(s[1:],['layout_variant','style_profile','timing_profile']):
            self.assertEqual(v['variation']['changed'],[axis])
            for key in ('copy','audio','art','effective_snapshot'):self.assertEqual(s[0][key],v[key])
            self.assertTrue(v['variation']['derived_changed'])
            self.assertNotEqual(C.cache_keys(s[0],{'sha256':'a','license_sha256':'b','platforms':[]})['video'],C.cache_keys(v,{'sha256':'a','license_sha256':'b','platforms':[]})['video'])
        with self.assertRaisesRegex(C.Refusal,'no_op'):anim.variant(s[0],'layout_variant',s[0]['layout_variant'])

    def test_invisible_style_refusal_and_unknown_ids(self):
        p=C.profiles();p['style_profile']['hidden_background']=copy.deepcopy(p['style_profile']['light'])
        p['style_profile']['hidden_background']['colors']={'background':'white'}
        # A full-canvas photo completely covers this sole changed token.
        with patch('anim_layout.profiles',return_value=p),patch('anim.profiles',return_value=p):
            with self.assertRaisesRegex(C.Refusal,'no_visual_change'):anim.variant(self.base,'style_profile','hidden_background')
        for axis,value in [('layout_variant','../evil'),('style_profile','css{}'),('timing_profile','fast')]:
            with self.assertRaises(C.Refusal):anim.variant(self.base,axis,value)
        with self.assertRaisesRegex(C.Refusal,'missing_art'):anim.plan('C02',tid='A05',style_profile='photo-dark',size=3)

    def test_overview_intro_slow_and_block_motion_final_holds(self):
        for tid in ('A03','A05','A10','A14'):
            for timing,duration in [('overview',15),('hook_intro',15),('slow20',20)]:
                s=anim.plan('C02',tid=tid,timing_profile=timing,duration_s=duration,size=3)[0]
                self.assertTrue(all(e['settled_hold_s']>=4 for e in s['visible_role_manifest']['entries']))
                self.assertTrue(all(l['motion']=={'preset':'none'} for l in s['layers'] if l['id']=='hook' or l['group']=='labels'))
                if timing=='overview' or tid=='A10':
                    for l in s['layers']:
                        if l['motion']['preset']=='sequential_highlight':self.assertEqual(s['layer_keyframes'][l['id']][0]['opacity'],1)
        for m in ('pop','slide'):
            s=anim.plan('C02',tid='A05',motion=m,size=3)[0]
            self.assertTrue(any(l['motion']['preset']=='text_'+m for l in s['layers']))
        plain=anim.plan('C02',tid='A05',size=3)[0]
        for kind in ('push','drift','none'):
            with self.assertRaisesRegex(C.Refusal,'no_visual_change'):anim.variant(plain,'motion',kind)
        visible=anim.plan('C02',tid='A05',size=3)
        self.assertEqual([s['motion']['preset'] for s in visible[1:]],['pop','slide'])
        with self.assertRaisesRegex(C.Refusal,'incompatible_timing'):anim.plan('C02',timing_profile='slow20',size=3)
        for m in ('tour','whip','typewriter'):
            with self.assertRaisesRegex(C.Refusal,'unsupported_effect'):C.camera(m)

    def test_cta_wcag_measured_large_and_small_regular(self):
        l=next(l for l in self.base['layers'] if l['id']=='cta');e=next(e for e in synthetic_layout(self.base)['elements'] if e['id']=='cta')
        e['font_weight']=700;e['font_px']=48;e['contrast']['minimum']=3.57
        self.assertEqual(Q.readability_issues(self.base,l,e),[])
        e['contrast']['minimum']=2.99
        self.assertTrue(Q.readability_issues(self.base,l,e))
        e['font_px']=31;e['font_weight']=400;e['contrast']['minimum']=3.57
        self.assertIn('low/missing rendered contrast',Q.readability_issues(self.base,l,e))

    def test_first_frame_and_padding_mobile_real_scale_contract(self):
        self.assertTrue({0,.1,.5,1.5}<=set(Q.settled_times(self.base)))
        seen=[]
        Q.text_qa(self.base,'fake.mp4',synthetic_layout(self.base),HERE,lambda *a:seen.append(a) or {'status':'PASS'})
        h=next(e for e in synthetic_layout(self.base)['elements'] if e['id']=='hook')
        self.assertTrue(any(a[2][0]==math.floor(h['bbox'][0])-12 for a in seen if a[3]==self.base['copy']['hook']))
        with tempfile.TemporaryDirectory(dir=HERE/'tests') as tmp:
            mobile=Q.mobile_readability_qa(self.base,'fake',synthetic_layout(self.base),tmp,
                decoder=lambda *a:False,engine=lambda p:None)
        self.assertEqual(mobile['status'],'UNVERIFIED')
        self.assertTrue(mobile['samples'])
        self.assertLessEqual(max(s['roi'][2] for s in mobile['samples']),360)

    def test_tampered_manifest_and_old_version_refused(self):
        s=copy.deepcopy(self.base);s['visible_role_manifest']['entries'][0]['rendered_string']='Changed'
        with self.assertRaisesRegex(C.Refusal,'capability_tamper'):C.validate_spec(s)
        s=copy.deepcopy(self.base);s['version']='persprotect.animated-static/v1'
        with self.assertRaisesRegex(C.Refusal,'version'):C.validate_spec(s)
        s=copy.deepcopy(self.base);s['copy_sources']['roles']['mechanism']='Blocking hides one caller.'
        s['copy_sources']['roles_sha256']=C.digest(s['copy_sources']['roles'])
        s['copy']=C.copy_from_sources(s['effective_snapshot'],s['copy_sources'],C.template('A03'))
        with self.assertRaisesRegex(C.Refusal,'source_tamper'):C.validate_spec(s)

    def test_actual_raster_noop_style_refusal(self):
        from factory.tests.test_anim_render import fake_raster,fake_ffmpeg
        specs=anim.plan('C02',tid='A05',vary='style_profile,motion',size=3)
        def identical_pixels(spec,dest):
            r=fake_raster(spec,dest);r['visible_sha256']='same actual pixels'
            return r
        with tempfile.TemporaryDirectory(dir=HERE/'tests') as tmp:
            batch=anim.save_pack(specs,tmp)
            with self.assertRaisesRegex(C.Refusal,'no_visual_change'):
                R.render_batch(batch,render_states=identical_pixels,run_ffmpeg=fake_ffmpeg,toolchain={'test':1})

    def test_music_segment_boundary(self):
        import anim_music
        s=copy.deepcopy(self.base);real=anim_music.track('mixkit_1210');short=dict(real,duration_s=14.9)
        with patch('anim_music.track',return_value=short):
            with self.assertRaisesRegex(C.Refusal,'music_segment'):C.validate_spec(s)


if __name__=='__main__':unittest.main()

from factory.tests.anim_fixture27 import install
install(globals())
