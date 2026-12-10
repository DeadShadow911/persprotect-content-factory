"""Static format catalogue, local font inventory and human-only draft lifecycle."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
from functools import lru_cache

from core import HERE, now_iso, read_json, state_lock, write_json, unattended

CORPUS = HERE.parent / 'outputs/static-formats-2026-10-08/competitor-statics.json'
NEW_AXES = ('text_layout', 'typography', 'render_style')
EXECUTION_AXES = ('format','text_layout','render_style','typography','scene','persona')
AGENT = re.compile(r'claude|codex|agent|assistant|hermes|бот|агент', re.I)


@lru_cache(maxsize=1)
def config():
    return read_json(HERE/'presets/static_execution.json')


@lru_cache(maxsize=1)
def _catalogue():
    return {r['id']:r for r in read_json(HERE/'presets/static_formats.json')['formats']}


def catalogue(state=None):
    rows = dict(_catalogue())
    if state is not None:
        for row in read_json(Path(state)/'format-drafts.json', {'formats':[]})['formats']:
            rows[row['id']] = row
    return rows


def is_format(value):
    return bool(re.fullmatch(r'F\d{2,}|FD_[A-Za-z0-9_-]+', str(value or '')))


def enabled(snapshot=None, changes=None, mode=None):
    s, c = snapshot or {}, changes or {}
    return mode=='showcase' or s.get('static_execution')==41 or is_format(c.get('format',s.get('format'))) or any(c.get(k) not in (None,'none','null') for k in NEW_AXES)


def font_profile(key, root=HERE):
    c=config()['typography']
    if key not in c: raise ValueError('Unknown typography '+str(key))
    row=deepcopy(c[key]);root=Path(root)
    usable=(root/'assets/fonts'/row['file']).is_file() and (root/'assets/fonts'/row['license']).is_file()
    fallback=c['sans']
    if not usable and not ((root/'assets/fonts'/fallback['file']).is_file() and (root/'assets/fonts'/fallback['license']).is_file()):
        raise ValueError('No licensed local fallback font')
    row.update(status='ready' if usable else 'needs_font',effective_file=row['file'] if usable else fallback['file'],
               effective_license=row['license'] if usable else fallback['license'])
    return row


def get(fid, state=None, planning=True, facts=None):
    row=deepcopy(catalogue(state).get(fid))
    if row is None: raise ValueError('Unknown static format '+str(fid))
    if planning and row['status'] not in ('active','needs_font'):
        raise ValueError(f"{fid}: {row['status']}; требуется решение человека")
    if planning and row.get('required_fact_type'):
        fact=(facts if facts is not None else config().get('verified_facts',{})).get(row['required_fact_type'])
        if not isinstance(fact,dict) or not fact.get('source') or not fact.get('text') or fact.get('verified') is not True:
            raise ValueError(fid+': verified fact from the factory bank required')
    return row


def execution_fingerprint(row):
    """Identity of execution, independent of catalogue ID, review and source ads."""
    template=(HERE/'presets'/row['overlay']['template']).read_text(encoding='utf-8')
    template=re.sub(r'/\*.*?\*/|<!--.*?-->','',template,flags=re.S)
    template=re.sub(r':root\s*\{\s*--format-seed:\s*\d+;?\s*\}','',template)
    value={k:row.get(k) for k in ('family','zones','text_slots','plate','grid_tiles','grid_layout')}
    value['template']=template.strip()
    value['overlay']={k:v for k,v in row['overlay'].items() if k!='template'}
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf-8')).hexdigest()


def copy_parts(snapshot):
    """Visible slots, shared by compatibility checks and HTML; never invent text."""
    row=snapshot['static_format'];cp=snapshot['copy']
    def strings(value):
        if isinstance(value,list):return [str(x) for x in value if x]
        return [str(value)] if value else []
    if row['family']=='native':return dict(hook=[],body=[],cta=[],tiles=[])
    body=[]
    for key in ('sub','explain','bullets','story','labels'):
        body.extend(re.sub(r'^(incoming|outgoing):\s*','',v) for v in strings(cp.get(key)))
    tiles=[[v for v in strings(tile.get('title'))+strings(tile.get('lines'))] for tile in cp.get('tiles',[])]
    if not row.get('grid_tiles'):
        body.extend(v for tile in tiles for v in tile);tiles=[]
    if snapshot.get('verified_fact'):body.append(snapshot['verified_fact']['text'])
    return dict(hook=strings(cp.get('hook')),body=body,cta=strings(cp.get('cta')),tiles=tiles)


def missing_slots(snapshot):
    import static_format_skins as SK
    row=snapshot['static_format'];parts=copy_parts(snapshot);missing=[]
    body_min=2 if SK.skin_of(row) in SK.STRUCTURED_SKINS else 0
    for slot in row['text_slots']:
        role=slot['role'];minimum=max(slot.get('min_items',0),body_min if role=='body' else 0)
        if not slot.get('optional',False):minimum=max(1,minimum)
        count=sum(bool(line.strip()) for line in parts.get(role,[]))
        if count<minimum:missing.append(f'{role}>={minimum} (got {count})')
    if len(parts['tiles'])>len(row.get('grid_tiles',[])):missing.append('tile capacity')
    return missing


def validate(row):
    required={'id','name_ru','family','funnel','awareness','ratios','zones','text_slots','plate','overlay','refs','signal','risk','status'}
    errors=[]
    if required-set(row):return ['missing format fields: '+','.join(sorted(required-set(row)))]
    if row['funnel'] not in ('w2w','w2a','both'):errors.append('invalid funnel')
    if row['status'] not in ('active','needs_font','needs_max_decision','draft'):errors.append('invalid status')
    if set(row['ratios'])-{'1:1','4:5','9:16'}:errors.append('invalid ratios')
    if row['overlay'].get('visible_disclosure')!='':errors.append('unrequested disclosure')
    template=(HERE/'presets'/row['overlay']['template']).resolve()
    if not template.is_relative_to(HERE/'presets/static_formats') or not template.is_file():errors.append('missing/local template')
    for z in row['zones']:
        box=z.get('box',[])
        if len(box)!=4 or any(type(v) not in (int,float) for v in box) or not (0<=box[0]<1 and 0<=box[1]<1 and box[2]>0 and box[3]>0 and box[0]+box[2]<=1.000001 and box[1]+box[3]<=1.000001):errors.append('invalid normalized zone')
    for r in row['refs']:
        if r.get('roles')!=['layout','style'] or not re.fullmatch(r'\d+',r.get('ad_id','')):errors.append('refs must be layout/style only')
    for slot in row['text_slots']:
        if slot.get('source') not in ('hook_bank','concept_or_factory_gate') or slot.get('max_chars',0)<=0 or slot.get('lines',0)<=0:errors.append('invalid text slot')
    if row['overlay']['layout'] not in config()['text_layouts']:errors.append('invalid text_layout')
    try:font_profile(row['overlay']['typography'])
    except ValueError as exc:errors.append(str(exc))
    return errors


def corpus_record(ad):
    rows=read_json(CORPUS)['records']
    row=next((r for r in rows if r['ad_id']==str(ad) or str(ad) in r.get('dup_ad_ids',[])),None)
    if row is None or not row['is_static']:raise ValueError('ad is absent from the static corpus')
    return row


def inspire(ad, state=None):
    row=corpus_record(ad)
    candidates=list(catalogue(state).values())
    nearest=min(candidates,key=lambda f:(not any(r['ad_id']==row['ad_id'] for r in f['refs']), f.get('corpus_format')!=row['format'],f['id']))
    return dict(ad_id=row['ad_id'],file=str((CORPUS.parent/row['file']).resolve()),classification={k:row[k] for k in ('format','format_family','visual_style','text_position','text_share','flow')},
                nearest=nearest['id'],nearest_name=nearest['name_ru'],source_layout_note=row['format_note'],
                difference_ru='В пресете — зоны '+', '.join(z['id'] for z in nearest['zones'])+' и только текст своего банка; источник: '+str(row['text_position'])+', '+str(row['visual_style']),
                signal={k:row[k] for k in ('days_running','best_rank','market_note','maybe_video_frame')},
                permitted_roles=['layout','style'],copy_imported=False)


def draft(ad, state):
    info=inspire(ad,state);row=deepcopy(get(info['nearest'],state,planning=False))
    row.update(id='FD_'+str(ad),name_ru='Черновик: '+row['name_ru'],status='draft',
               refs=[dict(ad_id=info['ad_id'],roles=['layout','style'])],drafted_at=now_iso(),derived_from=info['nearest'],
               source_classification=info['classification'],review=None)
    with state_lock(state):
        path=Path(state)/'format-drafts.json';data=read_json(path,{'formats':[]})
        if any(r['id']==row['id'] for r in data['formats']):raise ValueError('draft already exists; do not overwrite human review')
        data['formats'].append(row);write_json(path,data)
    return row


def approve(fid,state,reviewer,reason):
    if unattended() or not reviewer.strip() or AGENT.search(reviewer) or not reason.strip():raise ValueError('human reviewer and review reason required')
    with state_lock(state):
        path=Path(state)/'format-drafts.json';data=read_json(path,{'formats':[]})
        row=next((r for r in data['formats'] if r['id']==fid),None)
        if not row or row['status']!='draft':raise ValueError('only a draft can be approved')
        if any(r.endswith('requires_max') for r in row['risk']):raise ValueError('needs_max_decision: draft approval cannot grant a product/UI/price decision')
        errors=validate(row)
        if errors:raise ValueError('; '.join(errors))
        row['status']='active' if font_profile(row['overlay']['typography'])['status']=='ready' else 'needs_font'
        row['review']=dict(reviewer=reviewer,reason=reason,at=now_iso(),layout_sha256=hashlib.sha256(json.dumps(row['zones'],sort_keys=True).encode()).hexdigest())
        write_json(path,data)
    return row


def variety():
    from prompt_builder import load_presets
    from physical_hook import SYSTEMS
    from lesson_avatar import SPEAKERS
    p=load_presets();c=config();rows=catalogue()
    # Values are counts of implemented designs, not the weighted lessons score.
    mechanics={k.rsplit('_',1)[-1] for k in SYSTEMS}
    return dict(unchanged_coverage_score=True,dimensions=[
        dict(axis='text_layout',lesson=16,factory=len(c['text_layouts']),ready=len(c['text_layouts'])),
        dict(axis='typography',lesson=8,factory=len(c['typography']),ready=sum(font_profile(k)['status']=='ready' for k in c['typography']),
             installed_families=len({font_profile(k)['effective_file'].split('-')[0] for k in c['typography']})),
        dict(axis='render_style',lesson=20,approximate=True,factory=len(p['styles']),ready=len(p['styles'])),
        dict(axis='grid_layout',lesson=12,factory=len({r.get('grid_layout') for r in rows.values() if r.get('grid_layout')})),
        dict(axis='physical_mechanics',lesson=14,approximate=True,factory=len(mechanics),values=sorted(mechanics),systems=len(SYSTEMS),note='механики видео отдельно от статики'),
        dict(axis='avatar_settings',lesson=8,minimum=True,factory=1,values=['home/workspace'],speaker_profiles=len(SPEAKERS),
             note='Три бытовых профиля lesson_avatar.SPEAKERS, один тип окружения; десять формулировок домашних сцен статических персон не считаются десятью аватар-сеттингами.'),
    ])
