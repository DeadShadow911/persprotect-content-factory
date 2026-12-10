"""Offline real Chromium cells; PNG/DOM evidence is separate from encoded acceptance."""
import argparse,base64,os,sys,time,json
from pathlib import Path
HERE=Path(__file__).resolve().parents[1];sys.path.insert(0,str(HERE))
os.environ['VIF_HF_CLI']='__disabled__'
from anim import resolve,plan
from anim_compile import compile_spec,digest,Refusal,template,camera
from anim_render import ChromiumStates,preflight
from anim_qa import layout_qa,role_regions,mask_primitives,settled_times
from anim_art import load,reference,compatible,layout_policy
from anim_music import verify,track
from core import write_json
from textcheck import robust_compare,ocr_structured
OUT=HERE/'tests/anim_preview27'

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--part',choices=['cells','controls','all'],default='all');args=parser.parse_args()
 OUT.mkdir(parents=True,exist_ok=True);snap,src,c=resolve('C02');records=[]
 with ChromiumStates(OUT) as browser:
  if args.part in ('cells','all'):
   cells=[]
   for tid,names in [('A01',['hero_split','hero_fullbleed']),('A14',['photo_editorial','hero_editorial_overlay','hero_top_band'])]:
    for ratio in ['9:16','4:5','1:1']:
     for layout in names:cells.append((tid,layout,ratio,'auto','hook_intro'))
   for tid in ['A05','A10','A14']:cells.append((tid,'photo_band','9:16','auto','overview'))
   for item in load()['items']:
    if item['kind']=='surface' and '9x16' in item['art_id'] and item['art_id']!='art_07_A06_booklet_9x16':cells.append(('A04','poster','9:16',reference(item),'overview'))
   cells.extend([('A03','list','9:16','auto','paced15'),('A03','list','9:16','auto','slow20')])
   for tid,layout,ratio,art,timing in cells:
    aid=art['art_id'] if isinstance(art,dict) else art;name='_'.join((tid,layout,ratio.replace(':','x'),aid,timing));dest=OUT/'cells'/name
    rec=dict(name=name,template=tid,layout_variant=layout,ratio=ratio);started=time.perf_counter()
    try:
     s=compile_spec(snap,src,tid,ratio,concept=c,layout_variant=layout,art=art,timing_profile=timing,duration_s=20 if timing=='slow20' else 15)
     raster=browser(s,dest);pg=browser.pages[(tid,ratio)];q=layout_qa(s,raster['layout'])
     rec.update(status='RENDERED',spec_sha256=digest(s),copy={'status':'PASS','sha256':digest(s['copy'])},layout=q,
       roles=s['visible_role_manifest'],art_rois=s['art_rois'],rights=verify(track(s['audio']['track_id']),production=True),dom=raster['layout'],full_frame=[],mobile=[],frames=[])
     write_json(dest/'spec.json',s)
     # Each settled reveal and camera peak has a full-frame structured read.
     for t in settled_times(s):
      if t not in [0,.5,1,3,s['canvas']['duration_s']/2,s['canvas']['duration_s']-1/30] and t<1:continue
      pg.evaluate('t=>atTime(t)',t);raw=pg.screenshot();p=dest/f'{t:.3f}.png';p.write_bytes(raw)
      small=pg.evaluate('u=>resizedFrame(u,360)','data:image/png;base64,'+base64.b64encode(raw).decode());sp=dest/f'{t:.3f}_360.png';sp.write_bytes(base64.b64decode(small.split(',')[1]));rec['frames'].append(str(sp))
      if t in (0,s['canvas']['duration_s']-1/30):
       regions=role_regions(s,raster['layout'],t);ex=' '.join(r['text'] for r in regions)
       full=robust_compare(p,ex,regions=regions,readiness=q)
       from anim_controls27 import mask_evidence
       manifest,masked=mask_evidence(pg,s,raw,regions,p)
       full.update(mask_manifest=manifest,masked=robust_compare(masked,ex,regions=regions,readiness=q),
                   mask_resolution='diagnostic only; unmasked conflicts remain')
       rec['full_frame'].append(dict(at_s=t,**full))
       mobile=robust_compare(sp,ex,regions=role_regions(s,raster['layout'],t,factor=1/3),readiness=q);rec['mobile'].append(dict(at_s=t,**mobile))
     rec['text_status']='PASS' if all(r['status']=='PASS' for r in rec['full_frame']+rec['mobile']) else 'UNVERIFIED'
     rec['encoded_status']='UNVERIFIED: DOM/PNG only'
    except Refusal as exc:rec.update(status='REFUSED',reason=str(exc))
    rec['dom_wall_s']=round(time.perf_counter()-started,3);records.append(rec);write_json(OUT/'cells.json',records);print(name,rec['status'],rec.get('layout',{}).get('status',rec.get('reason')),flush=True)
  if args.part in ('controls','all'):
   from anim_controls27 import controls
   controls(browser,OUT)
 return 0
if __name__=='__main__':raise SystemExit(main())
