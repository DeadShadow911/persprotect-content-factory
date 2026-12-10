"""Idempotent factory-only migration; copy remains previously authored bank text."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def load(name):return json.loads((ROOT/'presets'/name).read_text(encoding='utf-8'))
def save(name,data):(ROOT/'presets'/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
angles=load('angles.json')
for a in angles.values():
    a['ma_sub']=a.get('pra_sub','See your real result before you pay. Removal requests filed for you, re-checked every 30 days.')
    a['ma_cta']='Try it, 30-day money-back'
save('angles.json',angles)
hooks=load('hooks.json')
for h in hooks:
    if 'PrA' in h.get('awareness',[]) and 'MA' not in h['awareness']:h['awareness'].append('MA')
save('hooks.json',hooks)
path=ROOT/'factory.py'
text=path.read_text(encoding='utf-8').replace('choices=["UA", "PA", "SA", "PrA"]','choices=["UA", "PA", "SA", "PrA", "MA"]')
path.write_text(text,encoding='utf-8')
video=load('video/recipes.json')
if not any(r['id']=='physical_hook' for r in video['recipes']):
    video['recipes'].append(dict(id='physical_hook',label='Physical hook: bank -> motion contract -> frame -> actual-frame QC -> HF video -> approved ending',
        status='implemented_offline_tested',status_note='Dedicated physical-hook CLI enforces frame QC; local concat uses approved static ending. Fake tests only; no production generation.',
        template='sandwich',requires_workflow=True,workflow_command='vif.py physical-hook',durations=[6],ratios=['9:16'],labels=[],beats=['hook','cta'],stages=[],needs_person=False))
save('video/recipes.json',video)
