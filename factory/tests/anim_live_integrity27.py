"""Explicit integration check, intentionally separate from deterministic unit discovery."""
import sys,json
from pathlib import Path
HERE=Path(__file__).resolve().parents[1];sys.path.insert(0,str(HERE))
import anim_art as A
from anim_compile import read,file_hash
from core import write_json

def main():
    before=file_hash(A.REGISTRY);items=A.load()['items'];current={i['art_id']:i for i in items}
    baseline=read(HERE/'tests/fixtures/anim26/registry-before.json');checks={};issues=[]
    for iid,sha in baseline.items():
        if iid not in current or current[iid]['sha256']!=sha:issues.append(iid+': historical hash missing/changed')
    for item in items:
        checks[item['art_id']]=A.verify(item)
        if checks[item['art_id']]['status']!='PASS':issues.append(item['art_id']+': integrity/contract fail')
    after=file_hash(A.REGISTRY)
    if before!=after:issues.append('registry mutated during read-only check')
    report=dict(status='FAIL' if issues else 'PASS',checked_count=len(items),historical_count=len(baseline),
                before_registry_sha256=before,after_registry_sha256=after,issues=issues,checks=checks)
    write_json(HERE/'tests/anim_preview27/live-integrity.json',report)
    print(json.dumps({k:v for k,v in report.items() if k!='checks'}));return 4 if issues else 0
if __name__=='__main__':raise SystemExit(main())
