"""Phase 1.5 adversarial art/readability tests; local fakes, no paid calls."""
import copy
import io
import json
import os
import shutil
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import anim
import anim_art as A
import anim_compile as C
import anim_qa as Q
import anim_render as R
from factory import factory as F
from factory.tests.test_anim_render import synthetic_layout


class Phase15Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = anim.plan('C02',size=3,disclosure='allow')[0]

    def test_registry_all_integrity_and_metadata(self):
        self.assertEqual(len(A.load()['items']),12)
        for item in A.load()['items']:
            self.assertEqual(A.verify(item)['status'],'PASS',item['art_id'])
            self.assertTrue(item['provenance']['job_id'])
            self.assertTrue(item['text_free'])

    def test_art_hash_and_size_tamper(self):
        item=copy.deepcopy(A.load()['items'][0])
        item['sha256']='0'*64
        self.assertIn('sha256 mismatch',A.verify(item)['issues'])
        item=copy.deepcopy(A.load()['items'][0]);item['size'][0]+=1
        self.assertIn('size mismatch',A.verify(item)['issues'])

    def test_art_text_free_fail_even_one_glyph_and_unavailable(self):
        item=A.load()['items'][0]
        for text in (['1'],['FREE'],['Unknown caller']):
            self.assertEqual(A.verify(item,text=True,ocr=lambda p:text)['status'],'FAIL')
        self.assertEqual(A.verify(item,text=True,ocr=lambda p:[])['status'],'PASS')
        self.assertEqual(A.verify(item,text=True,ocr=lambda p:None)['status'],'UNVERIFIED')

    def test_art_paths_are_registry_only(self):
        with self.assertRaisesRegex(C.Refusal,'unknown_art'):A.record('../anything.png')
        item=copy.deepcopy(A.load()['items'][0]);item['file']='../outside.png'
        self.assertEqual(A.verify(item)['status'],'FAIL')

    def test_scene_primary_then_alternative_then_angle(self):
        snap=copy.deepcopy(self.base['effective_snapshot']);snap['scene']='S15'
        matches=A.compatible(snap,C.template('A03'),'9:16',{'alt_scenes':['S04']})
        self.assertEqual([i['scene'] for i in matches],['S15','S04','S01','S02','S05','S08'])
        self.assertEqual(A.select(snap,C.template('A03'),'9:16')['art_id'],'art_04_S15_9x16')

    def test_ratio_mismatch_refused_and_square_uses_4x5(self):
        with self.assertRaisesRegex(C.Refusal,'incompatible_art'):
            A.validate(A.reference(A.record('art_08_S01_4x5')),self.base['effective_snapshot'],C.template('A03'),'9:16')
        snap=self.base['effective_snapshot']
        self.assertTrue(all(i['ratio']=='4:5' for i in A.compatible(snap,C.template('A03'),'1:1')))

    def test_surface_kinds_and_no_art_fallback(self):
        for tid in C.TEMPLATES:
            self.assertIn('art_kinds',C.template(tid))
        with self.assertRaisesRegex(C.Refusal,'missing_surface'):
            anim.plan('C02',tid='A06',ratio='4:5',size=3)
        spec=anim.plan('C02',tid='A06',ratio='4:5',size=3,layout_variant='text_only')[0]
        self.assertIsNone(spec['art'])
        self.assertFalse(any(l['type']=='image' for l in spec['layers']))
        self.assertNotIn('Illustrative example',spec['copy'].values())
        snap=copy.deepcopy(self.base['effective_snapshot']);snap['scene']='unknown';snap['angle']='unknown'
        self.assertIsNone(A.select(snap,C.template('A03'),'9:16'))

    def test_art_spec_hash_and_world_layer(self):
        spec=self.base
        layer=next(l for l in spec['layers'] if l['id']=='art')
        self.assertEqual((layer['type'],layer['group']),('image','world'))
        self.assertEqual(layer['sha256'],spec['art']['sha256'])
        self.assertNotIn('file',spec['art'])
        bad=copy.deepcopy(spec);bad['art']['sha256']='0'*64
        with self.assertRaisesRegex(C.Refusal,'art_tamper'):C.validate_spec(bad)
        bad=copy.deepcopy(spec);next(l for l in bad['layers'] if l['id']=='art')['sha256']='0'*64
        with self.assertRaisesRegex(C.Refusal,'layer_tamper'):C.validate_spec(bad)

    def test_art_one_factor_and_cache_invalidation(self):
        pack=anim.plan('C02',vary='art,motion,music',identity=lambda t:t['sha256'])
        for variant,axis in zip(pack[1:],['art','motion','music']):
            self.assertEqual(variant['variation']['changed'],[axis])
        changed=pack[1]
        self.assertEqual(changed['copy'],pack[0]['copy'])
        self.assertEqual(changed['motion'],pack[0]['motion'])
        self.assertEqual(changed['audio'],pack[0]['audio'])
        self.assertIn('layout',changed['variation']['derived_changed'])
        from anim_music import track
        self.assertNotEqual(C.cache_keys(pack[0],track('mixkit_1210'))['raster'],C.cache_keys(changed,track('mixkit_1210'))['raster'])

    def test_art_kind_change_cannot_hide_in_template_axis(self):
        with self.assertRaisesRegex(C.Refusal,'incompatible_cell'):anim.variant(self.base,'template','A04')

    def test_auto_template_seeded_rotation(self):
        ids=[anim.plan('C02',tid='auto',size=3,seed=i)[0]['template']['id'] for i in range(9)]
        self.assertGreaterEqual(len(set(ids)),8)
        self.assertEqual(ids[0],anim.plan('C02',tid='auto',size=3,seed=0)[0]['template']['id'])

    def test_below_min_every_role(self):
        for layer in self.base['layers']:
            if not layer['copy_ref']:continue
            layout=synthetic_layout(self.base)
            e=next(e for e in layout['elements'] if e['id']==layer['id'])
            e['font_px']=C.read(C.PRESETS/'readability.json')['roles'][Q.readability_role(layer)]['min_px']-.1
            self.assertEqual(Q.layout_qa(self.base,layout)['status'],'FAIL',layer['id'])

    def test_actual_contrast_thresholds_and_missing_evidence(self):
        for iid,threshold in [('hook',3),('row_0',4.5),('label_0',4.5),('cta',3)]:
            layout=synthetic_layout(self.base);e=next(e for e in layout['elements'] if e['id']==iid)
            e['contrast']['minimum']=threshold
            self.assertEqual(Q.layout_qa(self.base,layout)['status'],'PASS')
            e['contrast']['minimum']=threshold-.01
            self.assertEqual(Q.layout_qa(self.base,layout)['status'],'FAIL')
            del e['contrast']
            self.assertEqual(Q.layout_qa(self.base,layout)['status'],'FAIL')

    def test_marker_z_order(self):
        for z in (0,1,-1):
            layout=synthetic_layout(self.base);e=next(e for e in layout['elements'] if e['id']=='hook')
            e['marker']=dict(z=z,start=.55,end=.92)
            self.assertEqual(Q.layout_qa(self.base,layout)['status'],'PASS' if z==-1 else 'FAIL')
        css=(C.PRESETS/'template.css').read_text()
        self.assertIn('z-index:-1',css)
        self.assertIn('isolation:isolate',css)

    def test_structural_single_glyph_only_and_dom_copy_evidence(self):
        calls=[]
        def ocr(*a):calls.append(a[3]);return {'status':'PASS'}
        result=Q.text_qa(self.base,'fake.mp4',synthetic_layout(self.base),HERE,ocr)
        self.assertEqual(result['status'],'PASS')
        self.assertFalse(any(t in calls for t in ('1','2','3','4')))
        for text in ('Spam calls','Illustrative example','F*CK SPAM CALLS'):
            self.assertIn(text,calls)
        layout=synthetic_layout(self.base);next(e for e in layout['elements'] if e['id']=='kicker')['ocr']='structural'
        self.assertEqual(Q.text_qa(self.base,'fake',layout,HERE,ocr)['status'],'FAIL')
        layout=synthetic_layout(self.base);next(e for e in layout['elements'] if e['id']=='number_0')['text']='9'
        self.assertEqual(Q.text_qa(self.base,'fake',layout,HERE,ocr)['status'],'FAIL')

    def test_hook_auto_fit_evidence_refused(self):
        for key,value in [('chosen_px',87),('next_fits',True),('algorithm','guess'),('max_lines',99)]:
            layout=synthetic_layout(self.base);e=next(e for e in layout['elements'] if e['id']=='hook')
            e['auto_fit'][key]=value
            self.assertEqual(Q.layout_qa(self.base,layout)['status'],'FAIL')

    @unittest.skipUnless(shutil.which('node'),'Node unavailable for deterministic JS fake DOM')
    def test_template_binary_search_choose_and_overflow_fake_dom(self):
        code = '''const fs=require('fs'),vm=require('vm'),assert=require('assert');
        const context=vm.createContext({});vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),context);
        vm.runInContext(`let calls=0;fits=(e,px,n)=>{calls++;e.style.fontSize=px+'px';return px<=117;};
        const e={id:'hook',style:{}};const chosen=autoFit(e,88,132,3);
        if(chosen.chosen_px!==117||chosen.next_fits!==false||calls>9)throw Error('wrong fit');
        fits=()=>false;let refused=false;try{autoFit(e,88,132,3);}catch(x){refused=x.message.includes('overflow');}
        if(!refused)throw Error('below-min overflow accepted');`,context);'''
        from factory.tests.offline_support38 import allow_command
        command=[shutil.which('node'),'-e',code,str(C.PRESETS/'template.js')]
        with allow_command(command):
            subprocess.run(command,check=True,capture_output=True,timeout=10)

    def test_surfaces_contained_across_motion_extremes(self):
        for tid in ('A04','A06'):
            spec=anim.plan('C02',tid=tid,size=3)[0]
            layout=synthetic_layout(spec)
            self.assertEqual(Q.layout_qa(spec,layout)['status'],'PASS',tid)
            surface_layer=next(l for l in spec['layers'] if l.get('surface'))
            e=next(e for e in layout['elements'] if e['id']==surface_layer['id'])
            x,y,w,h=A.surface_box(spec['art'],1080,1920,next(l['bbox'] for l in spec['layers'] if l['id']=='art'))
            # Identity contains the text, but a zoom moves its left edge right.
            e['bbox']=[x+1,max(y+1,320),60,40];e['line_boxes']=[e['bbox']]
            spec['motion']=C.camera('drift',x=.02,y=.01);spec['keyframes']=C.keyframes(spec['motion'],15)
            self.assertEqual(Q.layout_qa(spec,layout)['status'],'FAIL')
            self.assertTrue(any('surface at motion extreme' in i for i in Q.layout_qa(spec,layout)['issues']))

    def test_all_templates_safe_boxes_both_ratios_fake_dom(self):
        for tid in C.TEMPLATES:
            for ratio in ('9:16','4:5'):
                if tid=='A06' and ratio=='4:5':
                    with self.assertRaisesRegex(C.Refusal,'missing_surface'):anim.plan('C02',tid=tid,ratio=ratio,size=3)
                    continue
                if tid in ('A16','A17'):
                    # BRIEF-30: checklist items are authored roles (item_0..2); C02 has
                    # none, so the honest refusal is the expected cell. A16 with C15 is
                    # covered positively in test_brief30.
                    with self.assertRaisesRegex(C.Refusal,'missing_role'):anim.plan('C02',tid=tid,ratio=ratio,size=3)
                    continue
                spec=anim.plan('C02',tid=tid,ratio=ratio,size=3)[0]
                result=Q.layout_qa(spec,synthetic_layout(spec))
                self.assertEqual(result['status'],'PASS',(tid,ratio,result))
                hook=next(l for l in spec['layers'] if l['id']=='hook')
                if hook.get('surface'):
                    self.assertEqual(hook['group'],'surface:'+spec['art']['art_id'])
                # BRIEF-31: A15 flat prints its hook inside the single document
                # (x=126 = 36 px document inset, REVIEW-31 §3); this pinned the old
                # stacked-plate x=110, which every other non-surface hook keeps.
                else:self.assertEqual(hook['bbox'][0],126 if tid=='A15' else 110)
                if tid=='A01':
                    body=next(l for l in spec['layers'] if l['id']=='body_0')
                    self.assertLessEqual(body['bbox'][1]-hook['bbox'][1]-hook['bbox'][3],48)

    def test_phone_svg_and_cumulative_cards_not_faded_text(self):
        js=(C.PRESETS/'template.js').read_text()
        self.assertIn('phonePath',js)
        self.assertNotIn('M8 2h8v20H8z',js)
        self.assertNotIn("opacity='.45'",(HERE/'anim_render.py').read_text())
        layer=next(l for l in self.base['layers'] if l['id']=='row_0')
        raster=dict(base='base.png',sprites={'row_0':dict(file='active.png',idle='idle.png',bbox=layer['bbox'])},output='fake.mp4')
        args=R.build_ffmpeg_args(self.base,raster,None)
        graph=args[args.index('-filter_complex')+1]
        self.assertIn("enable='gte(t,0)'",graph)
        self.assertIn('fade=t=out:st=2.5',graph)

    def test_capabilities_art_actions_axes_and_hermes_entries(self):
        output=io.StringIO()
        with redirect_stdout(output):self.assertEqual(F.main(['anim','capabilities']),0)
        self.assertIn('art',json.loads(output.getvalue())['axes'])
        output=io.StringIO()
        with redirect_stdout(output):self.assertEqual(F.main(['capabilities','--json']),0)
        root=json.loads(output.getvalue())
        self.assertEqual(set(root['command_actions']['anim']['art']['actions']),{'list','inspect','verify','add'})
        self.assertEqual(F.manual_gaps(),[])
        manual=(HERE/'HERMES.md').read_text(encoding='utf-8')
        for term in ('`art`','anim art list','anim art inspect','anim art verify','anim capabilities'):
            self.assertIn(term,manual)


if __name__=='__main__': unittest.main()

from factory.tests.anim_fixture27 import install
install(globals())
