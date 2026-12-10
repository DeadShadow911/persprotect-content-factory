"""Optional real Chromium/Windows OCR evidence, without ffmpeg or paid calls.

Run from the staging root: python -B factory/tests/anim_dom_smoke.py
This verifies settled DOM frames; it does not replace encoded-video QA.
"""
import argparse
import base64
import math
import os
import sys
import tempfile
import time
from pathlib import Path

HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
from anim import inside, plan, variant
from anim_compile import TEMPLATES, digest, Refusal
from anim_qa import layout_qa, readability_issues
from anim_render import ChromiumStates
from core import write_json
from textcheck import ocr, compare_frame


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',default=str(HERE/'tests'/'anim_preview25'))
    parser.add_argument('--concept',default='C02')
    parser.add_argument('--templates',nargs='+',choices=TEMPLATES,default=list(TEMPLATES))
    parser.add_argument('--ratios',nargs='+',choices=['9:16','4:5','1:1'],default=['9:16','4:5','1:1'])
    parser.add_argument('--durations',nargs='+',type=int,choices=[15,20],default=[15,20])
    parser.add_argument('--variants',action='store_true',help='new templates: base/layout/style/timing per ratio')
    parser.add_argument('--surface-motion',action='store_true',help='surface templates: push/drift/none')
    parser.add_argument('--timing-profile',default='overview',choices=['overview','hook_intro','slow20'])
    parser.add_argument('--layout-variant',help='explicit template-owned layout')
    args=parser.parse_args()
    os.environ['VIF_HF_CLI']='__disabled__'
    proof=inside(args.out);proof.mkdir(parents=True,exist_ok=True)
    records=[]
    planned=[]
    for tid in args.templates:
        for ratio in args.ratios:
            for duration in args.durations:
                try:
                    base=plan(args.concept,tid=tid,ratio=ratio,size=3,duration_s=duration,timing_profile=args.timing_profile,layout_variant=args.layout_variant)[0]
                    planned.append((tid,ratio,duration,'base',base))
                    if args.variants and tid in ('A05','A10','A14'):
                        from anim_compile import template
                        for axis,value in [('layout_variant',template(tid)['layout_variants'][1]),
                                           ('style_profile','ink-dark'),('timing_profile','hook_intro')]:
                            planned.append((tid,ratio,duration,axis,variant(base,axis,value)))
                    if args.surface_motion and tid in ('A04','A06') and base['art']:
                        for value in ('push','drift','none'):
                            planned.append((tid,ratio,duration,'motion_'+value,variant(base,'motion',value)))
                except Refusal as e:records.append(dict(template=tid,ratio=ratio,duration_s=duration,status='REFUSED',reason=str(e)))
    with tempfile.TemporaryDirectory(dir=HERE/'tests') as tmp:
        with ChromiumStates(tmp) as browser:
            for tid,ratio,duration,axis,spec in planned:
                    name=tid+'_'+ratio.replace(':','x')+'_'+str(duration)+'_'+axis
                    started=time.perf_counter()
                    try:raster=browser(spec,Path(tmp)/name)
                    except Refusal as e:
                        records.append(dict(template=tid,ratio=ratio,duration_s=duration,axis=axis,status='REFUSED',reason=str(e)))
                        print(name,'REFUSED',str(e),flush=True);continue
                    page=browser.pages[(tid,ratio)]
                    page.evaluate("()=>state('all')")
                    png=proof/(name+'.png')
                    page.screenshot(path=str(png))
                    layers={l['id']:l for l in spec['layers']}
                    checks=[]
                    for e in raster['layout']['elements']:
                        if e['ocr']=='structural':
                            issues=readability_issues(spec,layers[e['id']],e)
                            checks.append(dict(id=e['id'],status='FAIL' if issues else 'PASS',issues=issues,
                                               verification='DOM structural glyph',text=e['text']))
                            continue
                        x,y,w,h=e['bbox']
                        dest=Path(tmp)/(tid+'-'+e['id']+'.png')
                        page.screenshot(path=str(dest),clip=dict(x=max(0,math.floor(x)-12),y=max(0,math.floor(y)-12),
                                                               width=math.ceil(w)+24,height=math.ceil(h)+24))
                        checks.append(dict(id=e['id'],**compare_frame(spec['copy'][e['copy_ref']],ocr(dest))))
                    mobile=[];first=[];registration=[]
                    for t in (0,.1,.5,1.5,duration/2,duration-1/30):
                        page.evaluate('t=>atTime(t)',t)
                        frame=page.screenshot()
                        uri='data:image/png;base64,'+base64.b64encode(frame).decode('ascii')
                        small=page.evaluate('uri=>resizedFrame(uri,360)',uri)
                        small_path=proof/(name+f'_{t:.3f}_360.png')
                        small_path.write_bytes(base64.b64decode(small.split(',')[1]))
                        if t in (0,.1,.5,1.5):
                            e=page.locator('#hook').evaluate("e=>({text:e.textContent,opacity:getComputedStyle(e).opacity})")
                            first.append(dict(at_s=t,status='PASS' if e['text']==spec['copy']['hook'] and e['opacity']=='1' else 'FAIL',**e))
                        if spec['surface_anchor']:
                            from anim_compile import motion_value
                            tr=motion_value(spec['motion'],t,duration)
                            for e in raster['layout']['elements']:
                                if not e['group'].startswith('surface:'):continue
                                b=e['bbox'];ww=spec['canvas']['width'];hh=spec['canvas']['height']
                                expected=[(b[0]-ww/2)*tr['scale']+ww/2-tr['x']*ww,
                                          (b[1]-hh/2)*tr['scale']+hh/2-tr['y']*hh,b[2]*tr['scale'],b[3]*tr['scale']]
                                actual=page.locator('#'+e['id']+' [data-text]').evaluate("e=>{const bs=textLines(e);const x=Math.min(...bs.map(b=>b[0])),y=Math.min(...bs.map(b=>b[1]));return [x,y,Math.max(...bs.map(b=>b[0]+b[2]))-x,Math.max(...bs.map(b=>b[1]+b[3]))-y];}")
                                delta=max(abs(a-b) for a,b in zip(expected,actual))
                                registration.append(dict(id=e['id'],at_s=t,max_error_px=delta,status='PASS' if delta<=2 else 'FAIL'))
                        if t not in (0,duration-1/30):continue
                        for e in raster['layout']['elements']:
                            if e['id']!='hook' and not (e['id']=='cta' and spec['timing_profile']!='slow20'):continue
                            l=layers[e['id']];bbox=page.locator('#'+e['id']+' [data-text]').bounding_box()
                            xx,yy,ww,hh=[bbox[k]/3 for k in ('x','y','width','height')]
                            roi=[max(0,math.floor(xx)-4),max(0,math.floor(yy)-4),math.ceil(ww)+8,math.ceil(hh)+8]
                            crop=page.evaluate('([uri,b])=>cropFrame(uri,b)',[small,roi])
                            path=Path(tmp)/(name+'-'+e['id']+'-360.png');path.write_bytes(base64.b64decode(crop.split(',')[1]))
                            mobile.append(dict(id=e['id'],at_s=t,font_px=e['font_px']/3,**compare_frame(spec['copy'][e['copy_ref']],ocr(path))))
                    rec=dict(template=tid,ratio=ratio,art=spec['art'],spec_sha256=digest(spec),
                             duration_s=duration,axis=axis,status='RENDERED',capabilities=spec['effective_capabilities'],
                             preview=str(png),layout=layout_qa(spec,raster['layout']),dom=raster['layout'],ocr=checks,
                             first_frame=first,mobile360=mobile,surface_registration=registration,dom_ocr_wall_s=round(time.perf_counter()-started,3))
                    records.append(rec)
                    write_json(proof/'evidence.json',dict(note='Real Chromium DOM/raster and Windows OCR. '
                        'Settled all-visible template state; not encoded-video QA.',records=records))
                    print(name,rec['layout']['status'],[(e['id'],e['status']) for e in checks if e['status']!='PASS'],flush=True)
    write_json(proof/'evidence.json',dict(note='Chromium frames and resized real pixels; not encoded MP4/audio QA.',records=records))
    return 4 if any(r.get('status')=='RENDERED' and (r['layout']['status']!='PASS' or any(e['status']!='PASS' for e in r['ocr']+r.get('surface_registration',[])+r.get('first_frame',[]))) for r in records) else 0


if __name__=='__main__':
    raise SystemExit(main())
