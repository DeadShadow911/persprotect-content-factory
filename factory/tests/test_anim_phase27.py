"""Phase 4 regression controls; all unit pixels/registries are frozen and private."""
import copy,json,sys,unittest,tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
HERE=Path(__file__).resolve().parents[1];sys.path.insert(0,str(HERE))
import anim,anim_art as A,anim_compile as C,anim_qa as Q,anim_render as R,textcheck as T
from factory.tests.anim_fixture27 import fixture,FIXTURE,install

def raw(words):
    return dict(schema='windows.ocr-geometry/v1',engine='Windows.Media.Ocr/en-US',engine_version='fixture',
                lines=[dict(text=' '.join(w[0] for w in words),words=[dict(text=t,bbox=b) for t,b in words])])

class Spatial(unittest.TestCase):
    def setUp(self):
        self.regions=[dict(id='left',lines=[dict(text='We file requests.',bbox=[10,10,300,40])]),
                      dict(id='right',lines=[dict(text='We re-check every 30 days.',bbox=[400,10,500,40])])]
        self.words=[('We',[12,12,32,30]),('file',[55,12,40,30]),('requests',[110,12,100,30]),
                    ('We',[402,12,32,30]),('re-check',[450,12,100,30]),('every',[570,12,70,30]),
                    ('30',[660,12,30,30]),('days',[705,12,60,30])]
    def test_block_order_is_spatial_not_global(self):
        self.assertEqual(T.compare_spatial(self.regions,raw(self.words[3:]+self.words[:3]))['status'],'PASS')
    def test_substitution_permutation_duplicate_orphan_conflict(self):
        for words in [self.words+[('We',[220,12,32,30])],self.words+[('We',[20,150,32,30])],
                      self.words[:1]+[('requests',[55,12,100,30]),('file',[170,12,40,30])]+self.words[3:],
                      self.words[:6]+[('90',[660,12,30,30])]+self.words[7:]]:
            got=T.compare_spatial(self.regions,raw(words));self.assertTrue(got['contradiction']);self.assertNotEqual(got['status'],'PASS')
    def test_numbers_and_critical_tokens_no_confusion(self):
        for ex,got in [('1 day','I day'),('1 day','l day'),('11 days','ll days'),('email','emall')]:
            self.assertEqual(T.compare_frame(ex,[got])['status'],'FAIL')
        self.assertEqual(T.compare_frame('AI-generated',['Al-generated'])['status'],'PASS')
        self.assertEqual(T.compare_frame('Al Gore',['AI Gore'])['status'],'FAIL')
    def test_geometry_missing_ambiguous_repeated_occurrences(self):
        self.assertEqual(T.compare_spatial(self.regions,['We file requests.'])['status'],'UNVERIFIED')
        regs=copy.deepcopy(self.regions);regs[1]['lines'][0]['bbox']=[10,10,300,40]
        self.assertEqual(T.compare_spatial(regs,raw(self.words))['status'],'UNVERIFIED')
    def test_spatial_partial_can_recover_separate_repeated_we(self):
        p=HERE/'tests/fixtures/anim27/assets/anim_art/art_00_S01_9x16.png'
        evidence=iter([raw(self.words[:1]+self.words[3:]),raw([(t,[v*2 for v in b]) for t,b in self.words]),raw([(t,[v*2 for v in b]) for t,b in self.words])])
        with tempfile.TemporaryDirectory(dir=HERE/'tests') as tmp:
            crop=Path(tmp)/'crop.png';crop.write_bytes(p.read_bytes())
            def transform(args,**kwargs):Path(args[-1]).write_bytes(b'retry');return SimpleNamespace(returncode=0,stderr=b'')
            with patch.object(T.subprocess,'run',side_effect=transform):
                got=T.robust_compare(crop,'We file requests. We re-check every 30 days.',lambda p:next(evidence),regions=self.regions)
            self.assertEqual(got['status'],'PASS');self.assertTrue(got['recovered'])
    def test_ambiguous_repeated_we_no_geometry_stays_unverified(self):
        with tempfile.TemporaryDirectory(dir=HERE/'tests') as tmp:
            p=Path(tmp)/'x.png';p.write_bytes(b'pixels')
            def transform(args,**kw):Path(args[-1]).write_bytes(b'retry');return SimpleNamespace(returncode=0,stderr=b'')
            with patch.object(T.subprocess,'run',side_effect=transform):
                got=T.robust_compare(p,'We file requests. We re-check every 30 days.',lambda q:
                    ['We We re-check every 30 days.'] if q==p else ['We file requests. We re-check every 30 days.'])
            self.assertEqual(got['status'],'UNVERIFIED')
    def test_empty_and_partial_single_line_recovery(self):
        for missing in ([],['We re-check']):
            with tempfile.TemporaryDirectory(dir=HERE/'tests') as tmp:
                p=Path(tmp)/'x.png';p.write_bytes(b'pixels')
                def transform(args,**kw):Path(args[-1]).write_bytes(b'retry');return SimpleNamespace(returncode=0,stderr=b'')
                with patch.object(T.subprocess,'run',side_effect=transform):
                    got=T.robust_compare(p,'We re-check every 30 days.',lambda q:missing if q==p else ['We re-check every 30 days.'])
                self.assertEqual(got['status'],'PASS')
    def test_masks_reject_overlap_unknown_and_never_numbers(self):
        p=dict(id='icon',kind='svg_stroke',d='M0 0L1 1',padding_px=2,bbox=[12,12,50,30])
        good,issues=Q.mask_primitives([p],self.regions);self.assertFalse(good);self.assertTrue(issues)
        p['kind']='number';good,issues=Q.mask_primitives([p],[]);self.assertFalse(good)
        p.update(kind='svg_stroke',bbox=[10,110,40,30]);good,issues=Q.mask_primitives([p],self.regions);self.assertEqual(good,[p])

class CapacityAndFixtures(unittest.TestCase):
    def test_plan_refuses_before_commit(self):
        with patch.object(R,'preflight',side_effect=C.Refusal('capacity','editorial_1/geometry')):
            with self.assertRaisesRegex(C.Refusal,'editorial_1'):anim.plan('C02',tid='A14',size=3)
    def test_save_remeasures_and_does_not_commit_failed_pack(self):
        specs=anim.plan('C02',size=3)
        with tempfile.TemporaryDirectory(dir=HERE/'tests') as tmp,patch.object(R,'preflight',side_effect=C.Refusal('capacity','body')):
            with self.assertRaises(C.Refusal):anim.save_pack(specs,tmp)
            self.assertEqual(list(Path(tmp).iterdir()),[])
    def test_keys_change_copy_font_crop_ratio_and_art(self):
        s=anim.plan('C02',size=3)[0];key=R.measurement_key(s)
        for field in ('copy','brand','layers','canvas','art'):
            v=copy.deepcopy(s);v[field]=dict(changed=field);self.assertNotEqual(key,R.measurement_key(v))
    def test_all_frozen_contexts_real_integrity(self):
        for name in ('base12','with_hero','with_surface','with_object'):
            with fixture(name):
                items=A.load()['items'];self.assertTrue(items)
                for i in items:self.assertEqual(A.verify(i)['status'],'PASS',i['art_id'])
                if name=='base12':self.assertEqual(len(items),12)
                else:self.assertIn({'with_hero':'hero','with_surface':'surface','with_object':'object'}[name],{i['kind'] for i in items})
    def test_fixture_hash_manifest(self):
        for name,sha in json.loads((FIXTURE/'hashes.json').read_text()).items():
            self.assertEqual(C.file_hash(FIXTURE/name),sha,name)
    def test_frozen_base_selection_independent_of_extended_store(self):
        with fixture('base12'):base=anim.plan('C02',size=3)[0]
        with fixture('with_hero'):
            self.assertEqual(base['art'],anim.plan('C02',size=3)[0]['art'])
        with fixture('base12'):
            with self.assertRaisesRegex(C.Refusal,'missing_hero'):anim.plan('C02',tid='A01',layout_variant='hero_fullbleed',size=3)
    def test_hero_crop_contract_preserves_face_and_old_contain(self):
        with fixture('with_hero'):
            for ratio in ('9:16','4:5','1:1'):
                s=anim.plan('C02',tid='A01',layout_variant='hero_fullbleed',ratio=ratio,mode='test',size=1)[0]
                self.assertEqual(next(l for l in s['layers'] if l['id']=='art')['hero_crop']['policy'],'face-context-cover/v1')
            s=anim.plan('C02',tid='A01',layout_variant='hero_split',mode='test',size=1)[0]
            self.assertTrue(next(l for l in s['layers'] if l['id']=='art')['hero_contain'])
    def test_paced15_and_hero_intro_settled_before_one(self):
        s=anim.plan('C02',tid='A03',timing_profile='paced15',mode='test',size=1)[0]
        starts=[l['reveal_at_s'] for l in s['layers'] if l['id'].startswith('row_')];self.assertEqual(starts,[1,3,5,7])
        self.assertEqual(next(l for l in s['layers'] if l['id']=='cta')['motion']['at_s'],7.5)
        with fixture('with_hero'):
            s=anim.plan('C02',tid='A01',layout_variant='hero_fullbleed',timing_profile='hook_intro',mode='test',size=1)[0]
            first=next(e for e in s['visible_role_manifest']['entries'] if e['source_key']=='problem')
            self.assertLessEqual(first['full_visible_from_s'],1)
            self.assertIn(3,Q.settled_times(s));self.assertIn(7.5,Q.settled_times(s))

class ReviewedException(unittest.TestCase):
    def review(self):
        # Entire synthetic native asset is one tile. These are test evidence only,
        # never a waiver or annotation on production art.
        import struct,zlib
        def image(name,size,color):
            def chunk(n,b):return struct.pack('>I',len(b))+n+b+struct.pack('>I',zlib.crc32(n+b)&0xffffffff)
            pixels=b''.join(b'\0'+bytes((color,color,color))*size for _ in range(size))
            data=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',size,size,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(pixels))+chunk(b'IEND',b'')
            p=A.HERE/'assets/anim_art'/name;p.write_bytes(data);return str(p.relative_to(A.HERE)),C.file_hash(p)
        f,sha=image('review_native.png',4,84)
        i=dict(file=f,sha256=sha,size=[4,4],text_free={'ocr_lines':['junk']})
        attempts=[]
        for name,transform in [('original','identity'),('x2','scale=iw*2:-1:flags=lanczos'),('inv_x2','format=gray,negate,scale=iw*2:-1:flags=lanczos')]:
            size=4 if name=='original' else 8
            file,sha=(f,i['sha256']) if name=='original' else image('review_'+name+'.png',size,171 if name=='inv_x2' else 84)
            hit=dict(text='junk',bbox=[1,1,1,1]);raw_ocr=raw([('junk',hit['bbox'])]);raw_ocr.update(width=size,height=size)
            attempts.append(dict(file=file,sha256=sha,source_sha256=i['sha256'],raw_ocr=raw_ocr,raw_ocr_sha256=C.digest(raw_ocr),variant=name,transform=transform,
                hit_reviews=[dict(hit=hit,decision='non_text_texture',readable_text=False,reason='Synthetic texture at bbox 1,1,1,1')]))
        artifact=copy.deepcopy(attempts[0])
        review=dict(policy='reviewed-false-positive/v1',decision='reviewed_false_positive',asset_sha256=i['sha256'],
                    size=i['size'],reviewer='Fixture reviewer',at='2026-10-03T10:00:00Z',reason='Synthetic policy probe, not art approval',
                    tile_edge_px=768,tile_overlap_px=64,
                    native_resolution_inspected=True,disputed_tiles_inspected=True,attempts=attempts,
                    tiles=[dict(artifact,bbox=[0,0,*i['size']])])
        return i,review
    def test_explicit_review_keeps_raw_lines(self):
        from anim_art_review import validate_review
        i,r=self.review();validate_review(r,i,A.HERE)
        self.assertEqual(i['text_free']['ocr_lines'],['junk'])
    def test_hash_bbox_file_reviewer_and_coverage_tampering_refuse(self):
        from anim_art_review import validate_review
        i,r=self.review()
        bad=[]
        for key,value in [('asset_sha256','0'*64),('reviewer',''),('reason',''),('tiles',[]),('native_resolution_inspected',False),('at','undated')]:
            b=copy.deepcopy(r);b[key]=value;bad.append(b)
        b=copy.deepcopy(r);b['attempts'][0]['hit_reviews'][0]['hit']['bbox'][0]+=1;bad.append(b)
        b=copy.deepcopy(r);b['tiles'][0]['sha256']='0'*64;bad.append(b)
        for b in bad:
            with self.assertRaises(C.Refusal):validate_review(b,i,A.HERE)
    def test_real_text_and_new_hits_never_waived(self):
        from anim_art_review import validate_review
        for label in ('SHIRT LOGO','background word','1','fake paper text'):
            i,r=self.review();r['attempts'][0]['hit_reviews'][0]['decision']='readable_text'
            r['attempts'][0]['hit_reviews'][0]['reason']=label
            with self.assertRaises(C.Refusal):validate_review(r,i,A.HERE)
        i,r=self.review();i['text_free']['ocr_lines']=['new hit']
        with self.assertRaises(C.Refusal):validate_review(r,i,A.HERE)
    def test_visual_flag_cannot_grant_exception(self):
        i=copy.deepcopy(A.record('art_00_S01_9x16'));i['text_free'].update(ocr_lines=['REAL'],visual_checked=True,visual_by='Fixture',visual_note='flag')
        with self.assertRaises(C.Refusal):A.contract(i)
    def test_updated_pixels_invalidate_review_and_verify(self):
        from anim_art_review import validate_review
        i,r=self.review();i['sha256']='f'*64
        with self.assertRaises(C.Refusal):validate_review(r,i,A.HERE)

install(globals())
