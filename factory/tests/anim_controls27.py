"""Real structured Windows OCR controls on Chromium pixels; no encoded claim."""
import base64,time
from pathlib import Path
from anim import resolve
from anim_compile import compile_spec,digest,file_hash
from anim_qa import role_regions,mask_primitives
from textcheck import robust_compare
from core import write_json


def mask_evidence(page,s,frame,regions,path):
    items=page.evaluate('()=>primitives()');accepted,issues=mask_primitives(items,regions)
    svg=page.evaluate('p=>primitiveMask(p)',accepted)
    uri='data:image/svg+xml;base64,'+base64.b64encode(svg.encode()).decode()
    mask=page.evaluate('([u,w])=>resizedFrame(u,w)',[uri,s['canvas']['width']])
    maskfile=path.with_suffix('.mask.png');maskfile.write_bytes(base64.b64decode(mask.split(',')[1]))
    masked=page.evaluate('''async ([source,mask])=>{
        const load=async u=>{const i=new Image();i.src=u;await i.decode();return i;};
        const a=await load(source),m=await load(mask),c=document.createElement('canvas');c.width=a.width;c.height=a.height;
        const x=c.getContext('2d');x.drawImage(m,0,0);x.globalCompositeOperation='source-in';x.fillStyle='#000';x.fillRect(0,0,c.width,c.height);
        x.globalCompositeOperation='destination-over';x.drawImage(a,0,0);return c.toDataURL('image/png');
    }''',['data:image/png;base64,'+base64.b64encode(frame).decode(),mask])
    target=path.with_suffix('.masked.png');target.write_bytes(base64.b64decode(masked.split(',')[1]))
    manifest=dict(policy='tight-svg-stroke/v1',regions=accepted,issues=issues,source_sha256=file_hash(path),
                  mask_sha256=file_hash(maskfile),masked_sha256=file_hash(target),spec_sha256=digest(s))
    write_json(path.with_suffix('.mask.json'),manifest)
    return manifest,target


def controls(browser,out):
    out=Path(out)/'controls';out.mkdir(parents=True,exist_ok=True);snap,src,c=resolve('C02');records=[]
    names=['clean','partial','empty','duplicate_inside','duplicate_outside','repeated_we_dropout','wrong_30_90','wrong_01_I',
           'block_reading_order','word_in_icon','word_in_rail','blur','low_contrast','clipping','transient_duplicate','plaid_text','background_text']
    for name in names:
        s=compile_spec(snap,src,'A05',concept=c,layout_variant='numbered_stack')
        page,_,layout=browser.measure(s);page.evaluate('t=>atTime(t)',3)
        # Freeze expected DOM lines BEFORE modifying the pixels.
        regions=role_regions(s,layout,3);expected=' '.join(r['text'] for r in regions)
        page.evaluate('''name=>{
          const txt=id=>document.querySelector('#'+id+' [data-text]');
          const extra=(text,x,y)=>{const d=document.createElement('div');d.textContent=text;Object.assign(d.style,{position:'absolute',left:x+'px',top:y+'px',font:'600 46px Geist',color:'#16181b',background:'#fff',zIndex:9999});document.body.append(d);};
          if(name==='empty')for(const e of document.querySelectorAll('[data-text]'))e.style.color='transparent';
          if(name==='partial')txt('node_1').textContent='We file';
          if(name==='duplicate_inside')txt('node_1').textContent='We We file removal requests.';
          if(name==='duplicate_outside'||name==='background_text'||name==='transient_duplicate')extra('We file removal requests.',60,1640);
          if(name==='repeated_we_dropout')txt('node_1').textContent='We We';
          if(name==='wrong_30_90')txt('node_3').textContent=txt('node_3').textContent.replace('30','90');
          if(name==='wrong_01_I')txt('number_0').textContent='I';
          if(name==='word_in_icon')extra('REAL',130,680);
          if(name==='word_in_rail')extra('REAL',120,920);
          if(name==='blur')document.body.style.filter='blur(4px)';
          if(name==='low_contrast')txt('hook').style.color='#fdfdfd';
          if(name==='clipping'){document.getElementById('hook').style.overflow='hidden';document.getElementById('hook').style.height='30px';}
          if(name==='plaid_text'){const d=document.createElement('div');Object.assign(d.style,{position:'absolute',left:'20px',top:'1620px',width:'1000px',height:'240px',background:'repeating-linear-gradient(90deg,#ddd 0 20px,#bbb 20px 40px)',zIndex:100});document.body.append(d);extra('LOGO',450,1670);}
        }''',name)
        p=out/(name+'.png');frame=page.screenshot();p.write_bytes(frame)
        guard=dict(status='FAIL' if name in ('low_contrast','clipping') else 'UNVERIFIED' if name=='blur' else 'PASS',
                   issues=[name] if name in ('low_contrast','clipping','blur') else [])
        checked=robust_compare(p,expected,regions=regions,readiness=guard)
        manifest,masked=mask_evidence(page,s,frame,regions,p)
        rec=dict(name=name,source='Chromium PNG; encoded control unavailable without ffmpeg',time_s=3,regions=regions,
                 unmasked=checked,mask_manifest=manifest,masked=robust_compare(masked,expected,regions=regions,readiness=guard),
                 status=checked['status'])
        if name=='transient_duplicate':
            page.evaluate("()=>document.querySelector('body>div:last-child').remove()")
            final=out/(name+'.final.png');page.screenshot(path=str(final));rec['final']=robust_compare(final,expected,regions=regions)
            rec['status']='UNVERIFIED' if checked['status']!='PASS' else checked['status']
        if name not in ('clean','block_reading_order') and rec['status']=='PASS':
            raise AssertionError('negative pixel control incorrectly passed: '+name)
        records.append(rec);write_json(out/'results.json',records);print('control',name,rec['status'],flush=True)
    return records
