from review_runner import *
def media_seed(bd):
    b=read_json(bd/'batch.json');j=H.J.load_jobs(bd,H._mini(b));media={}
    for it in b['items']:
        if it['output_id']!='VIV_001' or it['stage'].startswith('lipsync'):continue
        jid=str(H.uuid.uuid4());f=bd/(it['id']+'.fixture');f.write_bytes(it['id'].encode())
        j['jobs'][str(it['index'])]={'index':it['index'],'job_id':jid,'status':'completed','url':'https://cdn.example.test/fx','attempts':[]}
        media[str(it['index'])]={'path':f.name,'job_id':jid,'input_sha256':it['input_sha256'],
            'sha256':H._sha(f),'bytes':f.stat().st_size,'probe':probe_fixture(f),'rights':'own_generated'}
    H.J.save_jobs(bd,j,set(range(27)));write_json(bd/'media.json',media)
