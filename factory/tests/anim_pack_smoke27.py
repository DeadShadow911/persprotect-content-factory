"""Real plan -> preflight -> pack commit/refusal, without ffmpeg/generation/export."""
import os,sys,time
from pathlib import Path
HERE=Path(__file__).resolve().parents[1];sys.path.insert(0,str(HERE))
os.environ['VIF_HF_CLI']='__disabled__'
from anim import plan,save_pack,load_pack
from anim_compile import Refusal,digest
from core import write_json

def main():
    out=HERE/'tests/anim_preview27/packs';out.mkdir(parents=True,exist_ok=True);records=[]
    cells=[('refused_old_A14',dict(tid='A14',layout_variant='photo_editorial',size=1,mode='test')),
           ('A01_fullbleed',dict(tid='A01',layout_variant='hero_fullbleed',timing_profile='hook_intro',size=3,mode='test',vary='motion')),
           ('A14_overlay',dict(tid='A14',layout_variant='hero_editorial_overlay',size=1,mode='test')),
           ('A14_top_band',dict(tid='A14',layout_variant='hero_top_band',size=1,mode='test')),
           ('A04_letter_art',dict(tid='A04',art_id='art_26_surface_letter_9x16',size=4,mode='test',vary='art')),
           ('A04_laptop_refusal',dict(tid='A04',art_id='art_28_surface_laptop_9x16',size=1,mode='test',vary='art')),
           ('showcase',dict(size=4,mode='showcase'))]
    for name,options in cells:
        target=out/name;started=time.perf_counter();rec=dict(name=name,options=options)
        try:
            specs=plan('C02',**options);batch=save_pack(specs,target);pack=load_pack(batch)
            rec.update(status='PLANNED',batch=str(batch),count=len(specs),axes=[s['variation'] for s in pack['specs']],
                       role_manifests=[s['visible_role_manifest'] for s in pack['specs']],
                       copy_hashes=[digest(s['copy']) for s in pack['specs']],capacity_preflight=pack['capacity_preflight'],
                       encoded_qa='UNVERIFIED: ffmpeg unavailable')
        except Refusal as exc:
            rec.update(status='REFUSED',reason=str(exc),pack_committed=any(target.glob('*/pack.json')))
        rec['preflight_pack_wall_s']=round(time.perf_counter()-started,3);records.append(rec)
        write_json(out/'results.json',records);print(name,rec['status'],rec.get('count',rec.get('reason')),flush=True)
    assert records[0]['status']=='REFUSED' and not records[0]['pack_committed']
    assert records[5]['status']=='REFUSED' and not records[5]['pack_committed']
    assert all(r['status']=='PLANNED' for n,r in enumerate(records) if n not in (0,5))
    return 0
if __name__=='__main__':raise SystemExit(main())
