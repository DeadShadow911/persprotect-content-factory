"""Manual, read-only live calibration. Not a unit-test dependency or fixture copy."""
import argparse
import json
from pathlib import Path
import static_edit_pixels as P
from core import read_json
from lesson_models import sha, digest


def run(data):
    results=[]
    for number in range(1,7):
        bdir=data/f'AIF-20261028-{number:03d}'
        item=read_json(bdir/'batch.json')['items'][0];c=item['static_edit']
        source=data/('AIF_076_v1_9x16.png' if number==2 else 'AIF_051_v1_1x1.png')
        raw=bdir/(item['id']+'.png')
        if sha(source)!=c['source']['sha256']:raise ValueError('calibration A differs from planned source')
        a=P.read(source);b=P.read(raw)
        align=P.alignment(a,b,c['delta']);mask=P.change_mask(a,b,c['delta'],c['protected'])
        pasted=P.composite(a,b,mask);seam=P.seam(a,b,mask)
        outside=0
        for y in range(a[1]):
            for x in range(a[0]):
                pos=(y*a[0]+x)*4
                if not mask['rows'][y]>>x&1 and a[2][pos:pos+4]!=pasted[2][pos:pos+4]:outside+=1
        result=dict(test=f'T{number}',source_sha256=sha(source),raw_sha256=sha(raw),spec_sha256=digest(c),
                    method=P.COMPOSITE_VERSION,alignment=align,mask=dict(area=mask['area'],bbox=mask['bbox']),
                    seam=seam,outside_changed=outside,delta=c['delta'])
        results.append(result)
        print(json.dumps(result,ensure_ascii=False),flush=True)
    return results


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',type=Path,required=True);p.add_argument('--report',type=Path,required=True)
    args=p.parse_args()
    args.report.write_text(json.dumps(run(args.data),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
