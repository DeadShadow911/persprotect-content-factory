"""A-first sequence with copied real fixture bytes; ffprobe/decode/ASR are explicitly offline doubles."""
from review_runner import *
from types import SimpleNamespace

R={}
def record(k,v):
    R[k]=v;write_json(ROOT/'exact-results.json',R)
    print(k,json.dumps(v,ensure_ascii=False),flush=True)

base=ROOT/'exact'
if base.exists():base=ROOT/('exact-'+H.uuid.uuid4().hex[:8])
base.mkdir()
record('plan',cli(['plan','--from-file',ROOT/'rows.json','--research','none','--out',base/'out','--state',base/'state']))
bd=next((base/'out/video').iterdir());st=base/'state';fake=base/'fake';fake.mkdir()
write_json(fake/'scenario.json',{'finish_after':1,'cost_credits':{'nano_banana_pro':2,'elevenlabs_v4':.1,'wan2_7':1}})
env={'VIF_HF_CLI':json.dumps([sys.executable,'-B',str(FACTORY/'tests/fake_higgsfield.py')]),'FAKE_HF_DIR':str(fake)}
record('ledger_init',cli(['ledger','init','--cap','40','--note','REVIEW18 fake fixture only','--state',st]))
source=FACTORY/'out-vif/video/VIV-20261003-003'; original=read_json(source/'media.json')
fixtures=ROOT/'fixtures';fixtures.mkdir(exist_ok=True)
fixture_records={}
for m in original.values():
    stage=m['id'].split('.')[-1]
    dest=fixtures/Path(m['path']).name;shutil.copyfile(source/m['path'],dest)
    assert H._sha(dest)==m['sha256']
    fixture_records[stage]=dict(m,fixture_path=str(dest))
write_json(fixtures/'manifest.json',{'source':str(source),'records':fixture_records,
    'warning':'Historical P3/H020 footage, mismatched C01 speech/face/scene. Protocol fixtures only; not creative proof.'})
def stage_for(path):
    return next(s for s in fixture_records if ('.'+s+'.') in Path(path).name)
def probe(path):return fixture_records[stage_for(path)]['probe']
def download(url,dest):shutil.copyfile(fixture_records[stage_for(dest)]['fixture_path'],dest)
outputs=read_json(bd/'outputs.json')
def words(o):
    result=[];start=0
    for segment in ('a','b','c'):
        span=fixture_records['voice_'+segment]['probe']['duration'];tokens=o['script']['segments'][segment].split()
        result += [{'w':w,'s':start+span*i/len(tokens),'e':start+span*(i+.9)/len(tokens)} for i,w in enumerate(tokens)]
        start+=span+(.15 if segment in ('a','c') else 0)
    return result

with patch.dict(os.environ,env),patch.object(H,'ffprobe',side_effect=probe),patch.object(H,'decodes',return_value=(True,'OFFLINE DECODE DOUBLE')):
    record('cost_before_A',capture(lambda:X.cmd_cost(SimpleNamespace(batch=bd,state=st))))
    record('audit',cli(['audit','--batch',bd,'--state',st]))
    for name,indexes in [('A_inputs',[0,1,2,3,6,7,8]),('A_lipsync',[4,5]),('B_voice',[10]),('B_lipsync',[13])]:
        record(name+'_cost',capture(lambda:X.cmd_cost(SimpleNamespace(batch=bd,state=st))))
        record(name+'_submit',capture(lambda:H.submit_batch(bd,st,indexes=indexes)))
        record(name+'_wait',capture(lambda:H.wait_batch(bd,st,timeout_s=2,interval_s=0)))
        record(name+'_fetch',capture(lambda:H.fetch_batch(bd,download=download,state=st)))
        # Wave 40b: identity reuse of fetched own results needs Max's decision before the next wave (fixture decision).
        record(name+'_review',capture(lambda:H.review_media(bd,indexes,'max','Fixture Max identity review after fetch (REVIEW18 replay)')))
    record('rerun',capture(lambda:H.submit_batch(bd,st)))
    record('C_submit',capture(lambda:H.submit_batch(bd,st,indexes=list(range(18,27)))))
    record('creates',[{'model':c[2],'dialogue':c[c.index('--dialogue')+1] if '--dialogue' in c else None} for c in creates(fake)])
    record('ledger_final',L.summary(st))
    # A before B is an operator order, not a batch-level guard: expose mixed exit status.
record('fixture_durations', {s:m['probe'].get('duration') for s,m in fixture_records.items()})
for o in outputs:
    with patch.object(E,'probe',side_effect=probe),patch.object(E,'render_audio_mix',return_value=str(ROOT/'missing_mix.wav')):
        record('assemble_real_render_'+o['label'],capture(lambda:A.assemble(bd,o['id'],asr=lambda *args:{'words':words(o)})))
    rd=bd/'renders'/o['id']
    record('qa_'+o['label'],cli(['qa','--render',rd,'--state',st]))

bd2,st2,fake2,env2=setup('partial_cli_error')
sys.path.insert(0,str(ROOT));from adversarial_helpers import media_seed
media_seed(bd2)
record('partial_cli_argument_error',cli(['submit','--batch',bd2,'--state',st2,'--index','4,10'],extra=env2))
record('partial_cli_argument_error_creates',len(creates(fake2)))
