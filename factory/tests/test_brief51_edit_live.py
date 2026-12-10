"""Opt-in lesson-9 integration: real Chromium pixels and Windows OCR, no generators.

All approvals here are synthetic test fixtures in a private directory, not
production permissions. Explicit FACTORY_TEST_LIVE=1 makes unavailable tools fail.
"""
from copy import deepcopy
import math
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from core import HERE, load_registry, read_json, write_json
from lesson_models import digest, sha
from lessons_static import save_items
import jobs as J
import static_edit as E
import static_edit_pixels as P
from static_edit_qa import text_blocks
from static_ratios import dims
from textcheck import ocr_structured


@unittest.skipUnless(os.environ.get('FACTORY_TEST_LIVE')=='1',
                     'FACTORY_TEST_LIVE=1 required for real Chromium and Windows OCR')
class LiveEdit(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.out=self.root/'out';self.state=self.root/'state'
        env=patch.dict(os.environ,FACTORY_UNATTENDED='0',FACTORY_CODEX_BIN='__disabled__',VIF_HF_CLI='__disabled__')
        env.start();self.addCleanup(env.stop)

    def raster(self,doc,path,size):
        from anim_render import ChromiumStates
        path.parent.mkdir(parents=True,exist_ok=True)
        with ChromiumStates(path.parent,check_music=False) as browser:
            page=browser.browser.new_page()
            try:
                page.set_viewport_size(dict(zip(('width','height'),size)))
                page.set_content(doc)
                page.evaluate('async()=>{await document.fonts.ready}')
                layout=page.evaluate('()=>window.formatMeasure ? window.formatMeasure() : null')
                page.screenshot(path=str(path))
            finally:page.close()
        return layout

    def template(self):
        from prompt_builder import load_presets
        import static_format_plan as SP
        from static_format_render import html_document
        presets=load_presets()
        item=SP.item(presets,SP.base_snapshot(presets,'C09',{'format':'F13'},ratio='1:1',state=self.state))
        batch=save_items([item],self.out,self.state,'static_formats');item=batch['items'][0]
        bdir=self.out/batch['batch_id'];file=bdir/'stills'/(item['id']+'.png')
        layout=self.raster(html_document(item),file,dims('1:1'))
        self.assertFalse(layout['overflow'])
        names={'hook':'HEADLINE','body':'SUB','cta':'CTA','brand':'FOOTER'}
        copy=E.copy_blocks(item);blocks={}
        for el in layout['elements']:
            key=names.get(el['role'])
            if key in copy:
                x,y,w,h=el['box'];box=[math.floor(x),math.floor(y),math.ceil(x+w)-math.floor(x),math.ceil(y+h)-math.floor(y)]
                blocks[key]=dict(text=copy[key],box=box)
        self.assertEqual(set(blocks),set(copy))
        self.assertEqual(text_blocks(blocks,ocr_structured(file),dims('1:1'))['status'],'PASS')
        binding=dict(status='PASS',media_sha256=sha(file),spec_sha256=digest(item))
        write_json(bdir/'stills/qa.json',{item['id']:binding})
        write_json(bdir/'stills/verdicts.json',{item['id']:dict(binding,v='approve',reviewer='max',reason='synthetic live fixture')})
        return bdir,item,file,blocks

    def approved_image(self,file,copy,ratio):
        item=dict(angle='spam_calls',format='character_text',style='iphone_ugc',persona=None,
                  hook=copy.get('hook',''),copy=copy,textless=not bool(copy),params={},risk_flags=[],
                  model='local_static',ratio=ratio,est_credits=0,prompt='Own synthetic live test fixture',
                  effective_snapshot={'copy':copy},origin={'source':'own:live-test'})
        batch=save_items([item],self.out,self.state,'fixture');item=batch['items'][0];bdir=self.out/batch['batch_id']
        path=bdir/'img'/(item['id']+'.png');path.parent.mkdir(parents=True);shutil.copyfile(file,path)
        row=dict(index=0,job_id=digest(item)[:32],status='completed',url='external://fixture/'+sha(path),
                 native_path=path.relative_to(bdir).as_posix(),native_sha256=sha(path))
        journal=J.load_jobs(bdir,batch);_,aid=J.register_attempt(journal,[0],J.evidence_map(batch,{},None))
        J.merge_rows(journal,[row],{0},for_attempt=aid);journal['jobs']['0'].update(native_path=row['native_path'],native_sha256=row['native_sha256'])
        J.save_jobs(bdir,journal,{0});write_json(bdir/'results.json',[row])
        reg=load_registry(self.state)
        reg['items'][item['id']]=dict(item,batch_id=batch['batch_id'],local_path=row['native_path'],status='completed',job_id=row['job_id'],
            artifact_binding=dict(job=row['job_id'],path=row['native_path'],sha256=sha(path)),
            verdict='approve',verdict_file_sha256=sha(path),verdict_job=row['job_id'],verdict_reviewer='max',verdict_reason='synthetic fixture',
            image={'verified':True,'check':'png-full'})
        write_json(self.state/'registry.json',reg)
        return item,path

    def test_resize_c09_f13_4x5_and_9x16_real_chromium_ocr(self):
        source,parent,_,blocks=self.template()
        for ratio in ('4:5','9:16'):
            with self.subTest(ratio=ratio):
                batch=E.plan(parent['id'],dict(operation='resize',ratio=ratio,boxes={k:v['box'] for k,v in blocks.items()}),
                             self.out,self.state,'local',source_batch=source)
                bdir=Path(batch['path']).parent
                result=E.execute(bdir,self.state)
                self.assertEqual(P.read(result['path'])[:2],dims(ratio))
                qa=E.qa(bdir,self.state)
                self.assertEqual(qa['status'],'PASS')
                self.assertEqual(set(qa['checks']['text']['blocks']),set(blocks))
                E.verdict(bdir,self.state,'approve','max','Synthetic test approval after actual OCR')
                self.assertTrue(Path(E.export(bdir,self.state)).is_dir())

    def test_upscale_2160_all_blocks_real_ocr(self):
        _,_,file,blocks=self.template()
        copy={E.FIELDS[k]:b['text'] for k,b in blocks.items()}
        parent,_=self.approved_image(file,copy,'1:1')
        batch=E.plan(parent['id'],dict(operation='upscale',size=[2160,2160],boxes={k:b['box'] for k,b in blocks.items()}),
                     self.out,self.state,'local')
        bdir=Path(batch['path']).parent
        result=E.execute(bdir,self.state)
        self.assertEqual(P.read(result['path'])[:2],(2160,2160))
        self.assertFalse(result['new_details'])
        qa=E.qa(bdir,self.state)
        self.assertEqual(qa['status'],'PASS')
        self.assertEqual(set(qa['checks']['text']['blocks']),set(blocks))

    def test_ui_textless_phone_real_pixels_and_ocr(self):
        art=next(r for r in read_json(HERE/'assets/anim_art/registry.json')['items']
                 if r['art_id']=='art_21_surface_phone_screen_4x5')
        file=HERE/art['file'];self.assertEqual(sha(file),art['sha256'])
        w,h=art['size']
        self.assertEqual(text_blocks({},ocr_structured(file),(w,h))['status'],'PASS')
        parent,_=self.approved_image(file,{},'4:5')
        ui_file=self.root/'screen.png'
        self.raster('<!doctype html><style>body{margin:0;background:#102340;color:white;font:60px Arial}p{margin:180px 40px}</style><p>PersProtect</p>',ui_file,(540,960))
        ui,_=self.approved_image(ui_file,{'hook':'PersProtect'},'9:16')
        E.approve_asset(ui['id'],self.out,self.state,dict(product='PersProtect',kind='service_screen',screen_state='synthetic title screen',
            funnel='synthetic test funnel',captured_at='2026-10-27',first_screen_sha256=sha(ui_file)),
            'max','Synthetic fixture: own rendered screen, no production approval')
        screen=[[round(x*w),round(y*h)] for x,y in art['corners']]
        xs,ys=zip(*screen);box=[min(xs),min(ys),max(xs)-min(xs)+1,max(ys)-min(ys)+1]
        batch=E.plan(parent['id'],dict(operation='ui',boxes={},screen=screen,ui_box=box,
                     references=[dict(id=ui['id'],role='ui')]),self.out,self.state,'local')
        bdir=Path(batch['path']).parent
        result=E.execute(bdir,self.state)
        self.assertNotEqual(sha(result['path']),sha(file))
        qa=E.qa(bdir,self.state)
        self.assertEqual(qa['status'],'PASS')
        self.assertEqual(qa['checks']['source_text']['status'],'PASS')
        self.assertEqual(set(qa['checks']['text']['blocks']),{'UI'})
        E.verdict(bdir,self.state,'approve','max','Synthetic fixture viewed through real OCR')
        self.assertTrue(Path(E.export(bdir,self.state)).is_dir())


if __name__=='__main__':unittest.main()
