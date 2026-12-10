"""BRIEF-41: local contracts, regressions, hybrid gates and actual DOM when available."""
import contextlib
from copy import deepcopy
import importlib.util
import io
import itertools
import json
import os
from pathlib import Path
import sys
import struct
import zlib
import tempfile
import unittest
from unittest.mock import patch

HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
import static_formats as S
import static_format_plan as P
import static_format_render as R
import static_experiments as E
from core import read_json,write_json
from prompt_builder import load_presets,build_concept_prompt
from production import configure
import concepts as C
import pack


def png(path,w,h):
    def chunk(kind,data):return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
    raw=b''.join(b'\0'+bytes((200,210,220))*w for _ in range(h))
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b''))


def draft_from_local_fixture(ad,state):
    """Exercise the real corpus reader/draft route without a sibling export.

    Synthetic classification only: this is not evidence about a real ad.
    The catalogue's existing reference ID selects the actual source format.
    """
    corpus=Path(state)/'synthetic-corpus.json'
    row=dict(ad_id=str(ad),is_static=True,dup_ad_ids=[],file='unit-test.png',
             format='unit-test fixture',format_family='fixture',visual_style='fixture',
             text_position='fixture',text_share=0,flow='fixture',format_note='Synthetic test input',
             days_running=0,best_rank=None,market_note='No market evidence',maybe_video_frame=False)
    write_json(corpus,dict(records=[row]))
    with patch.object(S,'CORPUS',corpus):return S.draft(ad,state)


class Formats41(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.p=load_presets()

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=HERE/'tests');self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.out=self.root/'out';self.state=self.root/'state'

    def base(self,**change):return P.base_snapshot(self.p,'C27',change)

    def test_catalogue_and_templates_cover_corpus_and_lessons(self):
        rows=S.catalogue();self.assertGreaterEqual(len(rows),40)
        self.assertTrue({f'F{i:02}' for i in range(1,26)}<=set(rows))
        for row in rows.values():
            with self.subTest(format=row['id']):self.assertEqual(S.validate(row),[])
        self.assertEqual(len({r.get('grid_layout') for r in rows.values() if r.get('grid_layout')}),12)
        self.assertEqual(len(S.config()['text_layouts']),16)

    def test_font_fallback_is_licensed_and_honest(self):
        self.assertGreaterEqual(len(S.config()['typography']),6)
        for key in S.config()['typography']:
            row=S.font_profile(key)
            self.assertTrue((HERE/'assets/fonts'/row['effective_file']).is_file())
            self.assertIn('SIL OPEN FONT LICENSE',(HERE/'assets/fonts'/row['effective_license']).read_text(encoding='utf-8'))
            if not (HERE/'assets/fonts'/row['file']).is_file():self.assertEqual(row['status'],'needs_font')

    def test_risky_formats_refuse_even_forged_snapshot_status(self):
        for fid in ('F05','F06','F07','F23','F25','F26','F41'):
            with self.subTest(fid=fid):
                with self.assertRaisesRegex(ValueError,'needs_max_decision'):self.base(format=fid)
                s=self.base();s['format']=fid;s['static_format']=S.get(fid,planning=False);s['static_format']['status']='active'
                with self.assertRaises(ValueError):P.validate(self.p,s)

    def test_rating_and_badges_require_fact_bank(self):
        for fid in ('F35','F36'):
            with self.assertRaisesRegex(ValueError,'verified fact'):self.base(format=fid)

    def test_verified_fact_is_rendered_and_cannot_be_changed(self):
        p=deepcopy(self.p);p['static_facts']={'rating':dict(verified=True,source='unit-test fixture only',text='Unit test fact')}
        s=P.base_snapshot(p,'C05',dict(format='F35'));it=P.item(p,s)
        with patch('prompt_builder.load_presets',return_value=p):doc=R.html_document(it)
        self.assertIn('Unit test fact',doc);self.assertIn('Unit test fact',R.expected(it))
        s['verified_fact']['text']='Changed'
        with self.assertRaisesRegex(ValueError,'differs from the bank'):P.validate(p,s)

    def test_copy_is_frozen_for_authored_execution(self):
        for cid in ('C23','C24','C25','C26','C27'):
            a=P.base_snapshot(self.p,cid);b=P.base_snapshot(self.p,cid,dict(format='F14',typography='serif',render_style='paper_cut'))
            self.assertEqual(a['copy'],b['copy'])
            bad=deepcopy(a);bad['copy']['hook']='Invented copy'
            with self.assertRaises(ValueError):P.validate(self.p,bad)

    def test_recomputed_hash_cannot_approve_invented_copy(self):
        bad=self.base();bad['copy']['cta']='Invented sales message';bad['approved_copy']=deepcopy(bad['copy']);bad['copy_source_sha256']=P.digest(bad['copy'])
        with self.assertRaisesRegex(ValueError,'source concept bank'):P.validate(self.p,bad)

    def test_showcase_has_same_copy_and_pairwise_three(self):
        rows=P.showcase(self.p,self.base(),8,self.state)
        self.assertEqual(len(rows),8)
        for a,b in itertools.combinations(rows,2):
            self.assertGreaterEqual(P.distance(a,b),3);self.assertEqual(a['copy'],b['copy']);self.assertEqual(a['angle'],b['angle'])

    def test_novelty_is_required_and_plans_are_not_tried(self):
        result=P.plan_pack(self.p,'C27',{},None,4,mode='showcase',out=self.out,state=self.state)
        E.sync(self.out,self.state);self.assertEqual(E.tried_formats(self.state),set())
        write_json(self.state/'experiments.json',dict(experiments=[dict(format=k) for k in S.catalogue()]))
        with self.assertRaisesRegex(ValueError,'novelty quota'):P.showcase(self.p,self.base(),4,self.state)

    def test_each_execution_axis_has_truthful_section_attribution(self):
        base=self.base();first=P.item(self.p,base)
        changes=dict(format='F44',text_layout='bottom_band',typography='serif',render_style='paper_cut',persona='exposure_woman_65')
        for axis,value in changes.items():
            if axis=='persona':value=next(x for x in P.options(self.p,base,'persona') if x!=base['persona'])
            target=deepcopy(base);target[axis]=value
            if axis=='format':target['static_format']=S.get(value)
            other=P.item(self.p,target)
            with self.subTest(axis=axis):
                self.assertNotEqual(first['prompt'],other['prompt']);self.assertEqual(C.attribution_flags(first,other),[])
                self.assertEqual(C.conflict_flags(self.p,other),[])

    def test_test_mode_preserves_one_axis(self):
        result=P.plan_pack(self.p,'C27',dict(format='F43'),None,3,vary='typography',out=self.out,state=self.state,write=False)
        rows=result['batch']['items'];self.assertEqual(len(rows),3)
        for row in rows[1:]:self.assertEqual(C.attribution_flags(rows[0],row),[])

    def test_frozen_legacy_prompts_byte_identical(self):
        rows=read_json(HERE/'tests/fixtures/static41-legacy.json');self.assertEqual(len(rows),78)
        for row in rows:
            p=configure(self.p,row['snapshot']['prompt_rev'])
            with self.subTest(concept=row['concept'],rev=row['snapshot']['prompt_rev']):
                self.assertEqual(build_concept_prompt(p,row['snapshot']).encode(),row['prompt'].encode())

    def test_no_bank_copy_is_sent_to_plate_model(self):
        s=self.base();prompt=P.prompt(self.p,s)
        self.assertNotIn(s['copy']['hook'],prompt);self.assertNotIn(s['copy']['cta'],prompt)
        self.assertIn('No text',prompt);self.assertIn('zones',prompt)

    def test_outside_scene_changes_location_without_old_text_layout(self):
        a=self.base(scene='S24');b=self.base(scene='S25')
        self.assertEqual(C.attribution_flags(P.item(self.p,a),P.item(self.p,b)),[])
        self.assertNotEqual(P.prompt(self.p,a),P.prompt(self.p,b))
        self.assertIn('parked car',P.prompt(self.p,b))
        self.assertNotIn('lower-left text area',P.prompt(self.p,self.base(text_layout='top_headline')))

    def test_local_format_has_no_model_plate(self):
        for fid in ('F13','F14','F15','F21','F27','F29','F30','F34'):
            it=P.item(self.p,P.base_snapshot(self.p,'C05',dict(format=fid)));self.assertEqual(it['model'],'local_static');self.assertEqual(it['est_credits'],0)
            self.assertFalse(it['plate_required'])

    def test_brand_does_not_replace_font(self):
        a=self.base(format='F14',typography='mono',brand='off');b=deepcopy(a);b['brand']='on'
        da=R.html_document(P.item(self.p,a));db=R.html_document(P.item(self.p,b))
        self.assertIn('letter-spacing:.015em',da);self.assertIn('letter-spacing:.015em',db)
        self.assertNotEqual(da,db)

    def test_exact_ocr_rejects_missing_extra_and_duplicates(self):
        for got in ([],['One'],['One two extra'],['One two two']):self.assertEqual(R.exact_ocr(['One two'],got)['status'],'FAIL')
        self.assertEqual(R.exact_ocr(['One two'],['One two'])['status'],'PASS')
        self.assertEqual(R.exact_ocr(['One two'],None)['status'],'UNVERIFIED')
        self.assertEqual(R.exact_ocr([],['tiny text'])['status'],'FAIL')
        self.assertEqual(R.exact_ocr(['One two'],['two One'])['status'],'FAIL')
        self.assertEqual(R.exact_ocr(['One two'],['One $two'])['status'],'FAIL')
        self.assertEqual(R.exact_ocr(['One two.'],['One two'])['status'],'FAIL')

    def test_overlay_contains_bank_text_only(self):
        it=P.item(self.p,self.base(format='F14'));doc=R.html_document(it)
        self.assertIn(it['copy']['hook'],doc)
        self.assertNotIn('Illustrative example',doc)
        self.assertNotIn('Dramatization',doc)
        self.assertNotIn('https:',doc)

    def test_draft_approval_is_human_and_gate_is_persistent(self):
        ad=next(r['refs'][0]['ad_id'] for r in S.catalogue().values() if r['status']=='active' and r['refs'])
        row=draft_from_local_fixture(ad,self.state)
        with self.assertRaises(ValueError):S.get(row['id'],self.state)
        for reviewer in ('claude','Codex reviewer','human agent',''):
            with self.assertRaises(ValueError):S.approve(row['id'],self.state,reviewer,'checked layout')
        S.approve(row['id'],self.state,'Max','checked layout')
        self.assertIn(S.get(row['id'],self.state)['status'],('active','needs_font'))

    def test_recommendations_are_deterministic_and_honest_70_30(self):
        a=E.next_formats(self.state,10,self.p);b=E.next_formats(self.state,10,self.p)
        self.assertEqual(a,b);self.assertEqual(a['quota']['own_slots'],7);self.assertEqual(a['quota']['competitor_slots'],3)
        self.assertTrue(all(r['status']=='needs_own_evidence' for r in a['items'][:7]))

    def test_all_99_lesson_refs_present_with_only_layout_style(self):
        rows=[r for r in read_json(HERE/'assets/refs/registry.json')['items'] if r.get('source','').startswith('lesson:')]
        self.assertEqual(len(rows),99)
        for row in rows:self.assertEqual(set(row['allowed_roles']),{'layout','style'})

    def test_prepare_plates_retains_strict_empty_copy_contract(self):
        b=P.plan_pack(self.p,'C27',{},None,1,mode='showcase',out=self.out,state=self.state)['batch'];bdir=self.out/b['batch_id']
        result=R.prepare_plates(bdir,self.out,self.state)
        plate=read_json(self.out/result['plate_batch']/'batch.json')['items'][0]
        self.assertEqual(plate['copy'],{});self.assertEqual(C.conflict_flags(self.p,plate),[])
        self.assertEqual(plate['deferred_copy'],b['items'][0]['copy'])
        import hf_cli
        _,kind=hf_cli.load_gen_batch(self.out/result['plate_batch']);self.assertEqual(kind,'static')
        b['items'][0]['preview_ru']='changed';write_json(bdir/'batch.json',b)
        with self.assertRaisesRegex(ValueError,'stale'):R.prepare_plates(bdir,self.out,self.state)

    def test_extra_plate_text_stops_before_overlay(self):
        from anim_compile import file_hash
        b=P.plan_pack(self.p,'C27',{},None,1,mode='showcase',out=self.out,state=self.state)['batch'];bdir=self.out/b['batch_id'];it=b['items'][0]
        plate=self.root/'plate.png';png(plate,100,100)
        def never(*args):raise AssertionError('overlay should not render')
        qa=R.render_batch(bdir,rasterizer=never,engine=lambda path:['unexpected text'],state=self.state,
            sources={it['id']:dict(path=plate,sha256=file_hash(plate),source_id='fixture')})
        self.assertEqual(qa[it['id']]['status'],'FAIL');self.assertFalse((bdir/'stills'/(it['id']+'.png')).exists())

    def test_local_render_qa_registry_export_and_tamper(self):
        b=P.plan_pack(self.p,'C05',dict(format='F13'),None,1,out=self.out,state=self.state)['batch'];bdir=self.out/b['batch_id'];it=b['items'][0]
        def raster(item,path,doc):
            from anim_compile import RATIOS
            png(path,*RATIOS[item['ratio']]);return dict(overflow=False,method='test fixture DOM contract')
        qa=R.render_batch(bdir,rasterizer=raster,engine=lambda p:R.expected(it),state=self.state)
        self.assertEqual(qa[it['id']]['status'],'PASS')
        rows=E.sync(self.out,self.state)['experiments'];self.assertEqual(rows[0]['format'],'F13')
        with self.assertRaises(ValueError):R.export(bdir)
        R.verdict(bdir,it['id'],'approve','Max','fixture reviewed')
        self.assertTrue(R.export(bdir).is_dir())
        media=bdir/'stills'/(it['id']+'.png');media.write_bytes(media.read_bytes()+b'changed')
        with self.assertRaises(ValueError):R.export(bdir)

    def test_explore_more_than_twelve_profiles_and_override_defaults(self):
        import explore
        from static_explore_controls import profiles,prompt_controls
        p=deepcopy(self.p);extra=deepcopy(p['visual_profiles'][0]);extra['id']='extra_13';p['visual_profiles'].extend([dict(extra,id='extra_'+str(i)) for i in range(13,18)])
        self.assertEqual(explore.validate_profiles(p),[])
        changed=profiles(p,'bottom_band','mono');self.assertEqual(explore.validate_profiles(changed),[])
        self.assertTrue(all(row['composition_mode']=='controlled' for row in changed['visual_profiles']))
        row=changed['visual_profiles'][0]
        prompt=prompt_controls('COMPOSITION: old TEXT OVERLAY: exact TYPOGRAPHY: Geist QUALITY: safe',dict(exploration_profile=row,ratio='1:1',brand='on'))
        self.assertIn('bottom_band',prompt);self.assertIn('monospaced',prompt);self.assertNotIn('Geist',prompt);self.assertIn('TEXT OVERLAY: exact',prompt)

    def test_new_explore_brand_keeps_profile_font_and_brand_palette(self):
        import explore
        plan=explore.plan(8,no_refs=True,brand='on',out=self.out,state=self.state)
        for it in plan['items']:
            font=it['effective_snapshot']['exploration_profile']['typography'].rstrip('.')
            self.assertIn('TYPOGRAPHY: '+font,it['prompt']);self.assertIn('palette:',it['prompt'])
            self.assertEqual(C.conflict_flags(self.p,it),[])

    def test_explore_layout_and_font_overrides_reach_valid_planned_items(self):
        import explore
        plan=explore.plan(8,no_refs=True,brand='on',text_layout='bottom_band',typography='mono',out=self.out,state=self.state)
        for it in plan['items']:
            self.assertIn('Text layout bottom_band',it['prompt']);self.assertIn('monospaced receipt type',it['prompt'])
            self.assertIn('palette:',it['prompt']);self.assertEqual(C.conflict_flags(self.p,it),[])

    def test_studio_default_showcase_and_fixed_format_test(self):
        import studio
        import studio_formats
        order=dict(id='STU-test',media='animated',execution_version=41,version=1,answers={},approvals={},runs={},history=[],mode='showcase')
        ctx=studio.Ctx(order,self.out,self.state,self.root/'orders')
        studio.set_answer(ctx,'basis','concept:C27');studio.quick_fill(ctx)
        self.assertEqual(ctx.answer('format'),'showcase');self.assertEqual(ctx.answer('pack_axis'),'showcase')
        card=studio.build_card(ctx);self.assertTrue(card['ok']);self.assertIn('motion',card)
        rendered=studio.render_card(card);self.assertNotIn('F43',rendered);self.assertIn('Превью:',rendered)
        studio.approve(ctx,'card','fixture user approval');run=studio.go(ctx,'sample')
        self.assertIn('formats plates',run['next'])
        self.assertEqual(studio.build_card(ctx)['plan_sha256'],card['plan_sha256'])

    def test_new_cli_order_defaults_and_single_format_recommendation(self):
        from factory import factory as F
        import studio
        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            code=F.main(['studio','new','--media','static','--basis','concept:C27','--quick','--json',
                         '--out',str(self.out),'--state',str(self.state),'--orders',str(self.root/'orders')])
        self.assertEqual(code,0)
        order=read_json(next((self.root/'orders').glob('*/order.json')));self.assertEqual(order['execution_version'],41)
        ctx=studio.Ctx(order,self.out,self.state,self.root/'orders');studio.set_answer(ctx,'format','F14');studio.quick_fill(ctx)
        self.assertEqual(ctx.answer('pack_axis'),'render_style');self.assertTrue(studio.build_card(ctx)['ok'])

    def test_studio_pack_uses_reviewed_sample_and_freezes_variations(self):
        import studio
        order=dict(id='STU-test',media='static',execution_version=41,version=1,answers={},approvals={},runs={},history=[],mode='showcase')
        ctx=studio.Ctx(order,self.out,self.state,self.root/'orders')
        studio.set_answer(ctx,'basis','concept:C27');studio.quick_fill(ctx);studio.approve(ctx,'card','fixture approval')
        studio.go(ctx,'sample')
        with patch.object(studio,'sample_artifact',return_value=(self.root/'fixture.png','a'*64)):
            studio.review(ctx,'approve','fixture review')
            studio.approve(ctx,'pack','fixture pack approval',credits=0)
            run=studio.go(ctx,'pack')
        b=read_json(self.out/run['run']['batch']/'batch.json')
        self.assertEqual(b['pack']['base_ref'],order['runs']['sample']['item']);self.assertEqual(len(b['items']),3)
        self.assertTrue(all(i['kind']=='variation' for i in b['items']))

    def test_new_animated_formats_keep_square_ratio_in_zoom_spec(self):
        import studio
        order=dict(id='STU-test',media='animated',execution_version=41,version=1,answers={},approvals={},runs={},history=[],mode='showcase')
        ctx=studio.Ctx(order,self.out,self.state,self.root/'orders')
        studio.set_answer(ctx,'basis','concept:C24');studio.quick_fill(ctx)
        studio.set_answer(ctx,'ratio','1:1');studio.set_answer(ctx,'music','none');studio.quick_fill(ctx)
        studio.approve(ctx,'card','fixture approval')
        spec,ok=studio.zoom_spec(ctx,'base',dict(width=1080,height=1080,path='fixture.png',sha256='a'*64,text={}), 'fixture image approval')
        self.assertEqual((spec['zoom']['width'],spec['zoom']['height']),(1080,1080));self.assertTrue(ok)

    def test_axes_audit(self):
        from static_format_audit import audit
        result=audit(self.p);self.assertEqual(result['records'],[]);self.assertGreater(result['pairs'],200)


# The corrected brief requires ffmpeg tests to run; only this browser dependency
# has an explicit environmental skip. No browser download or network is attempted.
HAS_CHROMIUM=bool(importlib.util.find_spec('playwright')) and (HERE.parent/'competitors/browser.py').is_file()


@unittest.skipUnless(HAS_CHROMIUM,'Chromium DOM unavailable: playwright / local competitors.browser missing; Claude must run live overlay QA')
class FormatDOM41(unittest.TestCase):
    setUpClass=classmethod(Formats41.setUpClass.__func__)
    setUp=Formats41.setUp
    base=Formats41.base
    def test_every_active_format_all_ratios_actual_dom(self):
        from anim_render import ChromiumStates
        from anim_compile import RATIOS
        plate=self.root/'blank.png';png(plate,1080,1920)
        with ChromiumStates(self.root,check_music=False) as browser:
            for row in S.catalogue().values():
                if row['status'] not in ('active','needs_font') or row.get('required_fact_type'):continue
                for ratio in row['ratios']:
                    with self.subTest(format=row['id'],ratio=ratio):
                        # Slot formats (chat/checklist/quiz…) need >=2 bank body lines; C27 has none, C05 has three (Claude, 09.10).
                        cid='C05' if S.missing_slots(dict(P.base_snapshot(self.p,'C27',{}),static_format=row)) else 'C27'
                        s=P.base_snapshot(self.p,cid,dict(format=row['id']));s['ratio']=ratio;it=P.item(self.p,s)
                        doc=R.html_document(it,plate if it['plate_required'] else None);page=browser.browser.new_page()
                        try:
                            page.set_viewport_size(dict(zip(('width','height'),RATIOS[ratio])));page.set_content(doc)
                            self.assertFalse(page.evaluate('()=>window.formatMeasure()')['overflow'])
                        finally:page.close()


if __name__=='__main__':unittest.main()
