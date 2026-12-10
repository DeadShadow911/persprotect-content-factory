"""Adversarial phase-3 contracts. No network, generation or rights approvals."""
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
import anim
import anim_art as A
import anim_compile as C
import anim_qa as Q
import anim_render as R
import textcheck as T
from factory.tests.test_anim_render import synthetic_layout, fake_ffmpeg, fake_raster


class OCRPolicy(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=HERE/'tests');self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'crop.png';self.path.write_bytes(b'fixed pixels')

    def transform(self,args,**kwargs):
        Path(args[-1]).write_bytes(b'fixed transform')
        return SimpleNamespace(returncode=0,stderr=b'')

    def test_duplicate_dropout_never_pass_and_original_kept(self):
        with patch.object(T.subprocess,'run',side_effect=self.transform):
            result=T.robust_compare(self.path,'F*CK SPAM CALLS',lambda p:
                ['F*CK SPAM SPAM CALLS'] if p==self.path else ['F*CK SPAM CALLS'])
        self.assertEqual(result['status'],'UNVERIFIED')
        self.assertEqual(result['reason'],'ocr_conflict')
        self.assertEqual(result['ocr_original']['ocr_lines'],['F*CK SPAM SPAM CALLS'])
        self.assertEqual(result['ocr_original']['issues'][0]['type'],'duplicated_word')
        self.assertEqual(len(result['ocr_attempts']),3)
        self.assertEqual(result['crop_sha256'],C.file_hash(self.path))
        for a in result['ocr_attempts']:
            self.assertTrue({'status','issues','ocr_lines','transform','error'}<=set(a))

    def test_any_retry_conflict_after_earlier_pass_is_kept(self):
        lines=iter([[],['F*CK SPAM CALLS'],['F*CK SPAM CALLS CALLS']])
        with patch.object(T.subprocess,'run',side_effect=self.transform):
            result=T.robust_compare(self.path,'F*CK SPAM CALLS',lambda p:next(lines))
        self.assertEqual(result['reason'],'ocr_conflict')
        self.assertNotEqual(result['status'],'PASS')

    def test_wrong_number_and_word_never_recovered_to_pass(self):
        for original,expected in [('We re-check every 90 days.','We re-check every 30 days.'),
                                  ('F*CK SPAM SCAMS','F*CK SPAM CALLS')]:
            with patch.object(T.subprocess,'run',side_effect=self.transform):
                got=T.robust_compare(self.path,expected,lambda p:[original] if p==self.path else [expected])
            self.assertEqual(got['reason'],'ocr_conflict')

    def test_transform_errors_kept_and_engine_unavailable_no_retry(self):
        with patch.object(T.subprocess,'run',side_effect=OSError('no ffmpeg')) as run:
            got=T.robust_compare(self.path,'F*CK SPAM CALLS',lambda p:[])
        self.assertEqual(len(got['ocr_attempts']),3)
        self.assertTrue(all(a['error'] for a in got['ocr_attempts'][1:]))
        with patch.object(T.subprocess,'run') as run:
            got=T.robust_compare(self.path,'F*CK SPAM CALLS',lambda p:None)
            run.assert_not_called()
        self.assertEqual(got['status'],'UNVERIFIED')

    def test_fixed_bounds_and_downscale_opt_in(self):
        with patch.object(T.subprocess,'run',side_effect=self.transform):
            for permitted,count in [(False,3),(True,4)]:
                got=T.robust_compare(self.path,'F*CK SPAM CALLS',lambda p:[],allow_downscale=permitted)
                self.assertEqual(len(got['ocr_attempts']),count)
                self.assertEqual(any(a['variant']=='x0.5' for a in got['ocr_attempts']),permitted)

    def test_layout_failure_blocks_even_exact_ocr_and_no_retry(self):
        for issue in ('small font','low contrast','clipping','occlusion'):
            with patch.object(T.subprocess,'run') as run:
                got=T.robust_compare(self.path,'F*CK SPAM CALLS',lambda p:['F*CK SPAM CALLS'],
                    readiness={'status':'FAIL','issues':[issue]})
                run.assert_not_called()
            self.assertEqual(got['status'],'FAIL')
            self.assertEqual(got['ocr_original']['status'],'PASS')

    def test_l0_helper_explicitly_disables_robust(self):
        s=copy.deepcopy(anim.plan('C02',size=3)[0]);s['editable_text']=False
        s['source']={'expected_strings':['F*CK SPAM CALLS']}
        with patch.object(T,'check_frame',return_value={'status':'PASS'}) as check,patch.object(Q,'mobile_readability_qa',return_value={'status':'UNVERIFIED','samples':[]}):
            Q.text_qa(s,'fake.mp4',None,self.tmp.name)
        self.assertTrue(check.call_args_list)
        self.assertTrue(all(c.kwargs['robust'] is False for c in check.call_args_list))

    def test_mobile_all_roles_forbid_downscale_and_size_blocks(self):
        s=anim.plan('C02',tid='A10',size=3,disclosure='allow')[0];layout=synthetic_layout(s)
        with patch.object(T,'robust_compare',return_value={'status':'PASS'}) as check:
            r=Q.mobile_readability_qa(s,'fake.mp4',layout,self.tmp.name,decoder=lambda *args:True)
        self.assertTrue(check.call_args_list)
        self.assertTrue(all(c.kwargs['allow_downscale'] is False for c in check.call_args_list))
        e=next(e for e in layout['elements'] if e['id']=='label_0');e['font_px']=32
        with patch.object(T,'robust_compare',return_value={'status':'PASS'}):
            r=Q.mobile_readability_qa(s,'fake.mp4',layout,self.tmp.name,decoder=lambda *args:True)
        self.assertEqual(r['status'],'FAIL')

    def test_retry_share_warn_per_video_and_role(self):
        s=anim.plan('C02',tid='A10',size=3,disclosure='allow')[0]
        r=Q.text_qa(s,'fake.mp4',synthetic_layout(s),self.tmp.name,
                    check_frame=lambda *args:{'status':'PASS','retry_used':True})
        self.assertEqual(r['retry_summary']['share'],1)
        self.assertIn('honesty_label',r['retry_summary']['by_role'])
        self.assertTrue(r['warnings'])

    def test_full_frame_audit_blocks_extra_text_outside_role_rois(self):
        s=anim.plan('C02',tid='A10',size=3,disclosure='allow')[0]
        def check(media,t,roi,expected,dest,**kwargs):
            if roi==[0,0,1080,1920]:return {'status':'UNVERIFIED','reason':'ocr_conflict','ocr_original':{'ocr_lines':['duplicate outside ROI']}}
            return {'status':'PASS'}
        with patch.object(T,'check_frame',side_effect=check) as engine,patch.object(Q,'mobile_readability_qa',return_value={'status':'PASS','samples':[]}):
            r=Q.text_qa(s,'fake.mp4',synthetic_layout(s),HERE/'tests')
        self.assertEqual(r['status'],'UNVERIFIED')
        full=next(sample for sample in r['samples'] if sample.get('id')=='full_frame')
        self.assertEqual(full['reason'],'ocr_conflict')
        call=next(c for c in engine.call_args_list if c.args[2]==[0,0,1080,1920])
        self.assertFalse(call.kwargs['allow_downscale'])


class CompositionsAndModes(unittest.TestCase):
    def test_production_export_never_passes_conflict_layout_or_rights_fail(self):
        from core import write_json
        with tempfile.TemporaryDirectory(dir=HERE/'tests') as tmp:
            batch=anim.save_pack(anim.plan('C02',tid='A05',mode='test',size=1),tmp)
            spec=anim.load_pack(batch)['specs'][0];media=batch/(spec['id']+'.mp4');media.write_bytes(b'fixture only')
            checks={k:{'status':'PASS'} for k in Q.CHECKS}
            checks.update(spec_sha256=C.digest(spec),media_sha256=C.file_hash(media))
            verdict={spec['id']:dict(v='approve',reviewer='Fixture reviewer',at='fixture only',media_sha256=C.file_hash(media))}
            write_json(batch/'verdicts.json',verdict)
            for role,status in [('text','UNVERIFIED'),('layout','FAIL'),('rights','FAIL')]:
                qa=copy.deepcopy(checks);qa[role]=dict(status=status,reason='ocr_conflict' if role=='text' else 'fixture')
                write_json(batch/'qa.json',{spec['id']:qa})
                with patch('anim_music.export_gate'):
                    with self.assertRaisesRegex(C.Refusal,'qa_export_gate'):anim.export_pack(batch)
            self.assertFalse((batch/'export').exists())

    def test_label_44_opaque_and_frozen(self):
        for tid in ('A05','A10','A14'):
            s=anim.plan('C02',tid=tid,size=3,disclosure='allow')[0]
            label=next(l for l in s['layers'] if l['id']=='label_0')
            self.assertEqual(label['font_px'],44);self.assertEqual(label['bbox'][3],64)
            self.assertTrue(label['honesty_chip']);self.assertEqual(label['motion'],{'preset':'none'})
            self.assertEqual(s['copy']['label_0'],'Illustrative example')

    def test_three_service_cells_no_orphan_no_copy_edit(self):
        s=anim.plan('C02',tid='A10',size=3,disclosure='allow')[0];v=anim.variant(s,'layout_variant','two_plus_one')
        tiles=[l for l in v['layers'] if l['id'].startswith('tile_')]
        self.assertEqual([l['copy_ref'] for l in tiles],['mechanism','offer','proof'])
        self.assertEqual(tiles[2]['bbox'][0],110);self.assertEqual(tiles[2]['bbox'][2],860)
        self.assertFalse(any(l['id']=='cycle' for l in v['layers']))
        self.assertEqual(s['copy'],v['copy']);self.assertEqual(tiles[2]['safe_spans'],['re-check'])
        self.assertNotIn('cycle',C.template('A10')['layout_variants'])

    def test_rail_numbers_and_minimum_body(self):
        s=anim.plan('C02',tid='A14',layout_variant='sidebar',size=3)[0]
        nums=[l for l in s['layers'] if l.get('structural_style')=='margin']
        self.assertEqual([s['copy'][l['copy_ref']] for l in nums],['01','02'])
        self.assertTrue(all(l['bbox'][0]==294 and l['bbox'][2]==676 for l in s['layers'] if l['id'] in ('editorial_1','editorial_2')))
        from anim_layout import style_tokens
        self.assertGreaterEqual(style_tokens(s)['font']['body_px'],48)

    def test_numbered_serpentine_selective_highlight(self):
        for name in ('numbered_stack','serpentine'):
            s=anim.plan('C02',tid='A05',layout_variant=name,size=3)[0]
            nodes=[l for l in s['layers'] if l['id'].startswith('node_')]
            self.assertTrue(all(l['highlight_retain'] is False for l in nodes))
            self.assertEqual([s['copy'][l['copy_ref']] for l in s['layers'] if l.get('ocr')=='structural'],['01','02','03','04'])
            if name=='serpentine':self.assertEqual([l['bbox'][0] for l in nodes],[110,226,110,226])

    def test_explicit_photo_band_has_registered_object_roi(self):
        for tid in ('A05','A10','A14'):
            s=anim.plan('C02',tid=tid,layout_variant='photo_band',size=3)[0]
            art=next(l for l in s['layers'] if l['id']=='art')
            self.assertEqual(art['crop_norm'],[.07,.68,.55,.20])
            self.assertTrue(s['effective_capabilities']['photo_band'])
            with self.assertRaisesRegex(C.Refusal,'missing_art'):
                snap,src,c=anim.resolve('C02');C.compile_spec(snap,src,tid=tid,layout_variant='photo_band',art=None,concept=c)

    def test_separate_slow20_and_earlier_cta(self):
        s=anim.plan('C02',tid='A03',timing_profile='slow20',duration_s=20,size=3)[0]
        cta=next(l for l in s['layers'] if l['id']=='cta')
        self.assertEqual(cta['motion']['at_s'],11.5)
        self.assertGreaterEqual(next(e['settled_hold_s'] for e in s['visible_role_manifest']['entries'] if e['source_key']=='cta'),8)
        with self.assertRaises(C.Refusal):anim.plan('C02',timing_profile='slow20',duration_s=15,size=3)

    def test_test_one_axis_and_honest_fewer(self):
        with self.assertRaisesRegex(C.Refusal,'test_one_axis'):anim.plan('C02',tid='A05',mode='test',vary='layout_variant,style_profile')
        specs=anim.plan('C02',tid='A05',mode='test',vary='motion')
        self.assertEqual(len(specs),3)
        self.assertEqual([s['variation']['changed'] for s in specs],[[],['motion'],['motion']])
        self.assertTrue(all(not s['variation']['interaction'] for s in specs))
        self.assertEqual(len({C.digest(s['layers']) for s in specs}),3)

    def test_showcase_interactions_and_visible_omitted_roles_roundtrip(self):
        specs=anim.plan('C02',mode='showcase')
        self.assertEqual([s['template']['id'] for s in specs],['A05','A10','A14','A04'])
        self.assertTrue(all(s['variation']['interaction'] for s in specs))
        self.assertIn('art',specs[3]['variation']['changed'])
        self.assertIn('role_visibility',specs[1]['variation']['derived_changed'])
        self.assertIn('proof',specs[2]['visible_role_manifest']['omitted_roles'])
        with tempfile.TemporaryDirectory(dir=HERE/'tests') as tmp:
            b=anim.save_pack(specs,tmp);p=anim.load_pack(b)
            self.assertEqual(p['pack_mode'],'showcase');self.assertTrue(p['interaction'])
        self.assertIn('interaction=true',anim.album_caption(specs[1],{'status':'FAIL','rights':{'status':'FAIL'}}))

    def test_test_pack_tampering_with_mixed_axes_refused(self):
        specs=anim.plan('C02',tid='A05',vary='layout_variant,style_profile',size=3)
        for s in specs:s['variation']['pack_mode']='test'
        with tempfile.TemporaryDirectory(dir=HERE/'tests') as tmp:
            b=anim.save_pack(specs,tmp)
            with self.assertRaisesRegex(C.Refusal,'test_one_axis'):anim.load_pack(b)

    def test_sheet_has_start_3_final_decode_rows(self):
        specs=anim.plan('C02',tid='A05',mode='test',vary='motion')
        with tempfile.TemporaryDirectory(dir=HERE/'tests') as tmp:
            batch=anim.save_pack(specs,tmp)
            R.render_batch(batch,render_states=fake_raster,run_ffmpeg=fake_ffmpeg,toolchain={'test':26})
            sheet=C.read(batch/'sheet.json')
            self.assertEqual(sheet['rows'],['0 s','3 s','final']);self.assertEqual(len(sheet['columns']),3)


class ArtContract(unittest.TestCase):
    @staticmethod
    def rgba(alpha_background=0):
        import struct,zlib
        def chunk(name,bytes):return struct.pack('>I',len(bytes))+name+bytes+struct.pack('>I',zlib.crc32(name+bytes)&0xffffffff)
        # 4x4, one opaque 2x2 object in the centre, known padding/alpha bounds.
        pixels=b''.join(b'\0'+b''.join(bytes((22,24,27,255 if x in (1,2) and y in (1,2) else alpha_background)) for x in range(4)) for y in range(4))
        return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',4,4,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(pixels))+chunk(b'IEND',b'')

    def test_rgba_decoder_and_ingest_transaction_preserve_existing_entries(self):
        from core import write_json
        raw=self.rgba();self.assertEqual(A.alpha_bounds(raw),[.25,.25,.5,.5])
        with self.assertRaises(C.Refusal):A.alpha_bounds(self.rgba(alpha_background=1))
        corrupt=bytearray(raw);corrupt[-1]^=1
        with self.assertRaises(C.Refusal):A.alpha_bounds(corrupt)
        with tempfile.TemporaryDirectory(dir=HERE/'tests') as tmp:
            root=Path(tmp);incoming=root/'assets/anim_art_incoming';incoming.mkdir(parents=True)
            file=incoming/'object.png';file.write_bytes(raw)
            registry=root/'assets/anim_art/registry.json';before=A.load();write_json(registry,before)
            import shutil
            shutil.copytree(A.HERE/'presets',root/'presets')
            with A.store(root):
                item=A.add_art(file,'object','1:1',{'alpha_bbox':[.25,.25,.5,.5]},'object_fixture','S01',['A10'],
                    {'source':'synthetic test pixels'},True,'Fixture','Synthetic test only',engine=lambda p:[])
                data=A.load();self.assertEqual(data['items'][:-1],before['items'])
                self.assertEqual(A.verify(item)['status'],'PASS')
                self.assertEqual(C.file_hash(A.path(item)),item['sha256'])
                with self.assertRaisesRegex(C.Refusal,'duplicate_art'):
                    A.add_art(file,'object','1:1',{'alpha_bbox':[.25,.25,.5,.5]},'object_fixture','S01',['A10'],
                        {'source':'synthetic'},True,'Fixture','Synthetic',engine=lambda p:[])
                self.assertEqual(len(A.load()['items']),13)

    def hero(self):
        item=copy.deepcopy(A.load()['items'][0]);item.update(kind='hero',hero_bbox=[.4,.4,.5,.5],face_roi=[.5,.45,.2,.15],
            focal_point=[.6,.5],negative_space_roi=[0,0,1,.35],persona_id='woman_55',casting_label='Woman mid-60s, glasses, cardigan',
            allowed_families=['A01','A14'],text_free=dict(ocr_lines=[],visual_checked=True,visual_by='fixture',visual_note='fixture only'))
        return item

    def test_existing_12_hashes_unchanged(self):
        original=C.read(HERE/'tests/fixtures/anim26/registry-before.json')
        current={i['art_id']:i for i in A.load()['items']}
        for iid,sha in original.items():
            self.assertIn(iid,current)
            self.assertEqual(current[iid]['sha256'],sha)
            self.assertEqual(A.verify(current[iid])['status'],'PASS')

    def test_hero_required_metadata_and_roi_containment(self):
        h=self.hero();A.contract(h)
        for key in ('face_roi','hero_bbox','negative_space_roi','focal_point','persona_id','casting_label'):
            bad=copy.deepcopy(h);bad.pop(key)
            with self.assertRaises(C.Refusal):A.contract(bad)
        bad=copy.deepcopy(h);bad['face_roi']=[0,0,.2,.2]
        with self.assertRaises(C.Refusal):A.contract(bad)

    def test_hero_casting_compatibility_and_layout_hook(self):
        h=self.hero();snap,src,c=anim.resolve('C02')
        with patch.object(A,'load',return_value={'items':[h]}),patch.object(A,'verify',return_value={'status':'PASS'}):
            s=C.compile_spec(snap,src,'A01',layout_variant='hero_split',concept=c)
            self.assertEqual(s['effective_capabilities']['hero_art'],h['art_id'])
            self.assertTrue(next(l for l in s['layers'] if l['id']=='art')['hero_contain'])
            c=copy.deepcopy(c);c['personas']=['P3']
            self.assertEqual(A.compatible(snap,A.layout_policy(C.template('A01'),'hero_split'),'9:16',c),[])

    def test_missing_hero_surface_and_unknown_object_refused(self):
        for tid,layout,reason in [('A01','hero_split','missing_hero'),('A14','photo_editorial','missing_hero'),('A14','photo_sidebar','missing_hero'),('A06','booklet','missing_surface')]:
            with self.assertRaisesRegex(C.Refusal,reason):anim.plan('C02',tid=tid,layout_variant=layout,ratio='4:5',size=3)
        with self.assertRaises(C.Refusal):anim.variant(anim.plan('C02',tid='A05',size=3)[0],'art','nonexistent_object')

    def test_surface_perspective_refused_affine_rectangle_only(self):
        item=copy.deepcopy(A.load()['items'][6]);x,y,w,h=item['surface_norm']
        item.update(corners=[[x,y],[x+w,y],[x+w,y+h],[x,y+h]],transform='affine',
                    allowed_families=['A04'],text_free=dict(ocr_lines=[],visual_checked=True,visual_by='fixture',visual_note='fixture'))
        A.contract(item)
        item['corners'][1][1]+=.1
        with self.assertRaisesRegex(C.Refusal,'unsupported_surface_geometry'):A.contract(item)

    def test_ingest_requires_incoming_visual_check_and_ocr(self):
        with self.assertRaisesRegex(C.Refusal,'art_incoming'):
            A.add_art(HERE/'assets/anim_art/art_00_S01_9x16.png','hero','9:16',{},'probe','S01',['A01'],{'source':'fixture'})
        incoming=A.HERE/'assets/anim_art_incoming';incoming.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=incoming) as tmp:
            file=Path(tmp)/'probe.png';file.write_bytes(b'fixture')
            kwargs=dict(file=file,kind='hero',ratio='9:16',roi={},art_id='probe',scene='S01',families=['A01'],provenance={'source':'fixture'})
            with self.assertRaisesRegex(C.Refusal,'art_visual_check'):A.add_art(**kwargs)
            kwargs.update(visual_checked=True,visual_by='fixture',visual_note='fixture')
            with self.assertRaisesRegex(C.Refusal,'art_ocr_unavailable'):A.add_art(**kwargs,engine=lambda p:None)
            with self.assertRaisesRegex(C.Refusal,'art_contains_text'):A.add_art(**kwargs,engine=lambda p:['text'])


if __name__=='__main__':unittest.main()

from factory.tests.anim_fixture27 import install
install(globals())
