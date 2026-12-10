"""Read-only source audit; write reproducible BRIEF-39 evidence only inside factory."""
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import lessons

def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def hash_(p):return hashlib.sha256(p.read_bytes()).hexdigest()

before=read(ROOT/'tests/fixtures/lessons39-before-reaudited.json')
initial=read(ROOT/'tests/fixtures/lessons39-before.json')
after=lessons.registry()
errors=lessons.validate()
if errors:raise AssertionError(errors)
base_path=ROOT/'tests/fixtures/baseline-hashes39.json'
base=read(base_path) if base_path.is_file() else {}
changes=[];unchanged=[];missing=[]
for name,old in base.items():
    path=ROOT/name
    if not path.exists():missing.append(name)
    elif hash_(path)==old:unchanged.append(name)
    else:changes.append(dict(file=name,before=old,after=hash_(path)))
result=dict(initial=lessons.coverage(initial['items']),before=lessons.coverage(before['items']),
            after=lessons.coverage(after['items']),exclusions=[r for r in after['items'] if r['status']=='decided_out'],
            baseline_files=len(base),changed_baseline=changes,missing_baseline=missing,unchanged_baseline=unchanged,
            baseline_note='Optional installed baseline absent; no file identity claim' if not base else 'Local checked-in baseline',
            validation_errors=errors)
dest=ROOT/'tests/fixtures/lessons39-evidence.json'
dest.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
for group,post in result['after']['lessons'].items():
    pre=result['before']['lessons'][group]
    print('|',group,'|',post['total'],'|',pre['coverage_pct'],'|',post['coverage_pct'],'|',pre['default_pct'],'|',post['default_pct'],'|')
print(json.dumps(dict(before=result['before']['coverage_pct'],after=result['after']['coverage_pct'],
                     default_before=result['before']['default_pct'],default_after=result['after']['default_pct'],
                     changed=len(changes),missing=missing),ensure_ascii=False))
