"""Phase26 offline DOM matrix + real Windows OCR negative pixels.

python -B factory/tests/anim_smoke26.py [--part cells|controls|all]
All artifacts live in factory/tests/anim_preview26 and fixtures/anim26.
This is DOM/PNG evidence, never encoded MP4/audio acceptance.
"""
import argparse
import base64
import json
import math
import os
import sys
import time
from pathlib import Path

HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
os.environ['VIF_HF_CLI']='__disabled__'
from anim import resolve, plan
from anim_compile import compile_spec, template, digest, Refusal
from anim_qa import layout_qa, readability_issues
from anim_render import ChromiumStates
from core import write_json
from textcheck import robust_compare, compare_frame, ocr

OUT=HERE/'tests/anim_preview26'
OCR_CACHE={}


def pixel_ocr(path):
    """Reuse real Windows OCR only for byte-identical PNGs within this run."""
    from anim_compile import file_hash
    key=file_hash(path)
    if key not in OCR_CACHE:
        lines=ocr(path)
        if lines is not None:OCR_CACHE[key]=lines
        return lines
    return OCR_CACHE[key]


def save_uri(path, uri):
    path.write_bytes(base64.b64decode(uri.split(',')[1]));return path


def cells(browser):
    snap,src,concept=resolve('C02');records=[]
    planned=[]
    for tid in ('A05','A10','A14'):
        for ratio in ('9:16','4:5','1:1'):
            for layout in template(tid)['layout_variants']:
                # Baselines are covered by anim_dom_smoke, but record every cell.
                planned.append((tid,ratio,layout,'light','overview',15))
        planned.append((tid,'9:16',template(tid)['default_layout'],'ink-dark','overview',15))
        planned.append((tid,'9:16','photo_band','photo-dark','overview',15))
        planned.append((tid,'9:16',template(tid)['default_layout'],'light','hook_intro',15))
    planned.append(('A03','9:16','list','light','slow20',20))
    for tid in ('A01','A14'):
        planned.append((tid,'9:16','hero_split' if tid=='A01' else 'photo_editorial','light','overview',15))
    for tid,ratio,layout,style,timing,duration in planned:
        name='_'.join((tid,ratio.replace(':','x'),layout,style,timing))
        rec=dict(template=tid,ratio=ratio,layout_variant=layout,style=style,timing=timing,duration_s=duration)
        start=time.perf_counter()
        try:
            spec=compile_spec(snap,src,tid,ratio,concept=concept,layout_variant=layout,
                              style_profile=style,timing_profile=timing,duration_s=duration)
            dest=OUT/'cells'/name
            raster=browser(spec,dest)
            page=browser.pages[(tid,ratio)]
            rec.update(status='RENDERED',spec_sha256=digest(spec),source_sha256=spec['copy_sources']['roles_sha256'],
                       capabilities=spec['effective_capabilities'],roles=spec['visible_role_manifest'],
                       layout=layout_qa(spec,raster['layout']),dom=raster['layout'],mobile=[],frames=[])
            for t in (0,.1,.5,1.5,3,duration-1/30):
                page.evaluate('t=>atTime(t)',t)
                data=page.screenshot();small=page.evaluate('uri=>resizedFrame(uri,360)','data:image/png;base64,'+base64.b64encode(data).decode())
                frame=save_uri(dest/f'{t:.3f}_360.png',small);rec['frames'].append(str(frame))
                hook=page.locator('#hook [data-text]').evaluate('e=>e.textContent')
                if hook!=spec['copy']['hook']:raise Refusal('DOM_copy')
                if t not in (0,duration-1/30):continue
                for e in raster['layout']['elements']:
                    if e['id'] not in ('hook','label_0','cta'):continue
                    if e['id']=='cta' and timing=='slow20' and t==0:continue
                    # Labels on light and dark and service re-check safe span are
                    # real OCR probes; every body's fit/contrast is checked above.
                    if e['id']!='label_0' and not (layout in ('two_plus_one','paper_editorial','photo_band') and t>0):continue
                    b=page.locator('#'+e['id']+' [data-text]').bounding_box()
                    x,y,w,h=[b[k]/3 for k in ('x','y','width','height')]
                    height=round(spec['canvas']['height']/3)
                    roi=[max(0,math.floor(x)-4),max(0,math.floor(y)-4),math.ceil(w)+8,math.ceil(h)+8]
                    roi[2]=min(roi[2],360-roi[0]);roi[3]=min(roi[3],height-roi[1])
                    crop=page.evaluate('([u,b])=>cropFrame(u,b)',[small,roi]);p=save_uri(dest/(e['id']+f'-{t:.3f}.png'),crop)
                    l=next(l for l in spec['layers'] if l['id']==e['id']);issues=readability_issues(spec,l,e)
                    checked=robust_compare(p,spec['copy'][l['copy_ref']],engine=pixel_ocr,allow_downscale=False,
                                           readiness=dict(status='FAIL' if issues else 'PASS',issues=issues))
                    rec['mobile'].append(dict(id=e['id'],at_s=t,font_px=e['font_px']/3,roi=roi,**checked))
            if tid=='A10' and layout=='two_plus_one':
                span=page.locator('#tile_2 .safe-span').evaluate('e=>({text:e.textContent,rects:e.getClientRects().length,whiteSpace:getComputedStyle(e).whiteSpace})')
                rec['safe_span']=span
            rec['all_visible_sha256']=raster['visible_sha256']
        except Refusal as exc:
            rec.update(status='REFUSED',reason=str(exc))
        rec['wall_s']=round(time.perf_counter()-start,3);records.append(rec)
        write_json(OUT/'cells.json',dict(note='Real Chromium PNG/DOM + selected mobile Windows OCR, not MP4/audio QA.',records=records))
        print(name,rec['status'],rec.get('layout',{}).get('status',rec.get('reason')),flush=True)
    return records


def controls(browser):
    dest=HERE/'tests/fixtures/anim26/negative';dest.mkdir(parents=True,exist_ok=True)
    # Use the packaged font through the existing offline template page.
    snap,src,concept=resolve('C02');spec=compile_spec(snap,src,'A10',concept=concept)
    browser(spec,OUT/'controls-raster');page=browser.pages[('A10','9:16')]
    expected='We re-check every 30 days.';hook='F*CK SPAM CALLS'
    records=[]
    for name in ('clean','low_contrast','small_font','blur','clipped_top_line','clipped_last_letter',
                 'duplicate_inside_roi','duplicate_outside_roi','overlap','extra_punctuation','wrong_number','wrong_word'):
        wanted=hook if name in ('clipped_top_line','wrong_word') else expected
        uri=page.evaluate("""async ([name,expected])=>{
          await document.fonts.load('600 46px Geist');await document.fonts.load('600 12px Geist');
          const c=document.createElement('canvas');c.width=820;c.height=150;const x=c.getContext('2d');
          x.fillStyle='#ffffff';x.fillRect(0,0,c.width,c.height);x.font='600 '+(name==='small_font'?12:46)+'px Geist';x.fillStyle=name==='low_contrast'?'#dedede':'#16181b';
          x.textBaseline='top';let text=expected,y=24;
          if(name==='wrong_number')text=text.replace('30','90');if(name==='wrong_word')text=text.replace('CALLS','SCAMS');
          if(name==='duplicate_inside_roi')text=text.replace('every','every every');
          if(name==='extra_punctuation')text+=' !!!';
          if(name==='clipped_top_line')y=-26;
          if(name==='clipped_last_letter'){x.beginPath();x.rect(0,0,x.measureText(text).width+14-19,150);x.clip();}
          if(name==='blur')x.filter='blur(5px)';
          x.fillText(text,14,y);
          if(name==='duplicate_outside_roi')x.fillText(text,14,94);
          if(name==='overlap'){x.fillStyle='#ffffff';x.fillRect(320,0,120,95);}
          return c.toDataURL('image/png');
        }""",[name,wanted])
        p=save_uri(dest/(name+'.png'),uri)
        guard={'status':'PASS','issues':[]}
        if name in ('low_contrast','small_font','clipped_top_line','clipped_last_letter','overlap'):
            guard={'status':'FAIL','issues':[name+' independently measured fixture geometry/contrast']}
        checked=robust_compare(p,wanted,allow_downscale=False,readiness=guard)
        if name=='blur' and checked['status']=='PASS':
            # Blur is an intentional raster corruption. OCR cannot prove human
            # readability; require manual pixel review even if OCR guesses it.
            checked.update(status='UNVERIFIED',reason='blur_requires_visual_review')
        rec=dict(name=name,pixels=str(p),expected=wanted,readability=guard,**checked)
        if name=='duplicate_outside_roi':
            crop=page.evaluate('([u,b])=>cropFrame(u,b)',[uri,[0,0,820,82]])
            roi_file=save_uri(dest/'duplicate_outside_roi.roi.png',crop)
            rec['primary_roi_check']=robust_compare(roi_file,wanted,allow_downscale=False)
            rec['full_frame_check']=checked
        records.append(rec);write_json(dest/'results.json',dict(note='Real Windows OCR on saved Chromium/canvas negative pixels; no encoded video or ffmpeg present.',records=records))
        print('control',name,checked['status'],checked['ocr_original']['ocr_lines'],flush=True)
    return records


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--part',choices=['cells','controls','all'],default='all');args=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    with ChromiumStates(OUT) as browser:
        if args.part in ('controls','all'):controls(browser)
        if args.part in ('cells','all'):cells(browser)
    return 0


if __name__=='__main__':raise SystemExit(main())
