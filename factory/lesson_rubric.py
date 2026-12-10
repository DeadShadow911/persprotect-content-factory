"""Source-bound lesson criteria for a pixel critic; separate from a human verdict."""
from pathlib import Path
from core import read_json
from lesson_models import sha
HERE=Path(__file__).resolve().parent


def applicable(item):
    snap=item.get('effective_snapshot',{})
    ids=['L1.6']
    if item.get('format',snap.get('format'))=='info_grid':
        ids+=['L3.5','L3.6','L3.7','L3.8','L3.9','L3.10','L3.15']
    if snap.get('physical_hook'):
        ids+=['L4.7','L4.8']
    if snap.get('surface'):
        ids+=['L5.11','L5.22','L5.23']
    return ids


def assign(item):
    # Metadata only: frozen prompt bytes and their copy never change.
    item['lesson_ids']=applicable(item)
    item.setdefault('effective_snapshot',{})['lesson_ids']=list(item['lesson_ids'])
    return item


def rubric(item):
    ids=list(dict.fromkeys(applicable(item)+(item.get('lesson_ids') or item.get('effective_snapshot',{}).get('lesson_ids') or [])))
    rows={r['id']:r for r in read_json(HERE/'presets/lessons.json')['items']}
    result=[]
    for iid in ids:
        if iid not in rows:raise ValueError('unknown lesson criterion '+iid)
        row=rows[iid];name,line=row['source'].rsplit(':',1);path=(HERE/name).resolve()
        if not path.is_relative_to(HERE.parent):raise ValueError('lesson outside project')
        lines=path.read_text(encoding='utf-8-sig').splitlines();start=int(line)-1
        result.append(dict(id=iid,requirement=row['title_ru'],source=row['source'],source_sha256=sha(path),excerpt='\n'.join(lines[max(0,start-3):start+28]),
                           criterion='Inspect actual pixels for compliance with this requirement; cite a visible location and observation for each defect.'))
    return result


def validate_findings(result,criteria):
    ids={c['id'] for c in criteria}
    if set(result.get('lesson_checks',{}))!=ids or any(type(v) is not bool for v in result['lesson_checks'].values()):raise ValueError('critic must assess each selected lesson')
    defects=result.get('defects')
    if not isinstance(defects,list):raise ValueError('defect → criterion → pixel observation required')
    for d in defects:
        if set(d)!={'criterion','defect','observation'} or d['criterion'] not in ids or not all(isinstance(v,str) and v.strip() for v in d.values()):raise ValueError('unbound lesson defect')
    if any(not ok and not any(d['criterion']==iid for d in defects) for iid,ok in result['lesson_checks'].items()):raise ValueError('failed lesson without pixel evidence')
    return True
