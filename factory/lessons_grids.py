"""Lesson 3: validated draft sets with explicit human publication."""
from copy import deepcopy
import json
from pathlib import Path
import re
import sys
from core import now_iso, read_json, write_json, state_lock, unattended
HERE=Path(__file__).resolve().parent
import concepts as C
from prompt_builder import load_presets,check_guardrails

LOOK_DEFAULTS=dict(composition='asymmetric collage',style='cartoon realism',palette='vibrant warm colors',
                   emotion='recognition and curiosity',tone='concrete and conversational',typography='friendly sans-serif',
                   icon_style='simple line icons',headline_style='bold headline first at thumbnail size')
GENERIC=re.compile(r'\b(nice things happen|good things|make life better|amazing things|something for everyone|unlock your potential|change your life|live your best|great things|bright future)\b',re.I)
SPECIFIC=re.compile(r'\b(call(?:s|ers)?|scam(?:mers?)?|numbers?|phone|email|data|name|address|relatives|sites?|privacy|list(?:ed|ing)?|breach|removal|request|re.?check|block|doctor|family|opt.out|locked door)\b',re.I)


def effective_look(row):
    return dict(LOOK_DEFAULTS,**row.get('look',{}))

def store(state):return Path(state)/'lessons/grids.json'

def check_set(rows,presets):
    errors=[]
    if not isinstance(rows,list) or len(rows)!=6:return ['exactly six frameworks required']
    p=deepcopy(presets);p['grids']={'grids':rows};p['concepts']=[]
    errors.extend(C.validate_grids(p))
    if {r.get('framework') for r in rows}!=C.GRID_FRAMEWORKS:errors.append('six different frameworks required')
    # Directions describe rendering; color fields cannot launder style keywords.
    prose=' '.join(' '.join(str(effective_look(r).get(k,'')) for k in ('background','tile_style','style','emotion')).lower() for r in rows)
    for label,pattern in {'cinematic':r'cinematic','minimalist':r'minimalist','pastel':r'pastel','photo-like':r'photo[- ](?:like|real)','emotional':r'emotional|story-driven'}.items():
        if not re.search(pattern,prose):errors.append('missing visual direction: '+label)
    if len({r.get('segmentation') for r in rows})<5 or any(not r.get('segmentation') for r in rows):errors.append('varied segmentation required')
    # Compare reader-visible substance, ignoring labels, tile order and rendering.
    def content(row):
        return {tuple(re.findall(r'\w+', ' '.join(t.get('lines',[])).casefold()))
                for t in row.get('tiles',[]) if not t.get('dominant')}
    contents=[content(r) for r in rows]
    # Bounded cause/consequence vocabulary; shared product nouns alone are not duplicates.
    mechanisms={
        'number_rotation':r'(?:switch|chang|new|different|rotat).{0,30}numbers?|numbers?.{0,25}(?:switch|chang|rotat)',
        'dnc_ignored':r'(?:ignore|disregard|won.t stop).{0,25}(?:list|scam)|scammers?.{0,30}(?:ignore|disregard)',
        'answer_confirms_live':r'(?:pick|answer|respond|confirm).{0,55}(?:live|active).{0,10}(?:phone|number)',
        'listings_return':r'(?:listings?|data).{0,25}(?:come back|return|reappear)|one.time.{0,20}(?:fade|undo)',
        'family_verification':r'code word',
        'independent_callback':r'call.{0,35}(?:on your card|back directly|official)',
        'exposed_address':r'address.{0,40}(?:sold|list|pay)|(?:street|past homes)',
        'exposed_relatives':r'(?:names of|name).{0,25}(?:kids|grandkids|relatives)',
        'breach_check':r'(?:email|breach).{0,35}(?:check|expos)|check.{0,30}(?:email|breach)',
    }
    claims=[]
    for row in rows:
        body=' '.join(' '.join(t.get('lines',[])) for t in row.get('tiles',[]) if not t.get('dominant')).casefold()
        claims.append({name for name,pattern in mechanisms.items() if re.search(pattern,body)})
    for i, left in enumerate(contents):
        for right in contents[i+1:]:
            if not left or not right or len(left & right)/min(len(left),len(right))>=.75:
                errors.append('duplicated tile content; distinct segmentation substance required')
    for i,left in enumerate(claims):
        for j in range(i+1,len(claims)):
            right=claims[j]
            if min(len(left),len(right))>=2 and len(left & right)/min(len(left),len(right))>=.75:
                errors.append(f'duplicated content arguments in grids {i+1}/{j+1}: '+', '.join(sorted(left & right)))
    anti=0
    from lint import lint_item
    for row in rows:
        tiles=[t for t in row.get('tiles',[]) if not t.get('dominant')]
        text=' '.join(' '.join([t.get('title',''),*t.get('lines',[])]) for t in tiles).lower()
        framework=row.get('framework')
        patterns={'facts_collection':r'name|address|email|relatives|number',
                  'myths_facts':r"but|still|won't|ignore|switch|come back|confirms",
                  'routine_challenge':r'day|morning|evening|step|week',
                  'test_grid':r'never|always|picks|blocked|answers|hangs|you',
                  'decision_map':r'hang up|call|ask|never|decline|if|then',
                  'metaphor':r'key|door|lock|leak|shield|bridge'}
        if framework in patterns and sum(bool(re.search(patterns[framework],' '.join([t.get('title',''),*t.get('lines',[])]).lower())) for t in tiles)<max(2,len(tiles)-1):
            errors.append(row.get('id','?')+': framework does not match tile reasoning')
        for tile in row.get('tiles',[]):
            if len(str(tile.get('title','')).split()) not in (1,2,3):errors.append(row.get('id','?')+': title 1..3 words')
            text=' '.join([tile.get('title',''),*tile.get('lines',[])]).lower()
            if GENERIC.search(text) or not SPECIFIC.search(text):errors.append(row.get('id','?')+': generic copy; concrete pain/mechanism/recognition required')
            # An anti-tip has an identifiable action AND a contradiction/consequence.
            if re.search(r'\b(block|answer|opt out|pick up|join|do not call)\b',text) and re.search(r"\b(but|still|won't|ignore|switch|come back|confirms|instead|not)\b",text):anti+=1
        copy=dict(hook=next((h['text'] for h in p['hooks'] if h['id']==row.get('hook_id')),''),cta=row.get('cta'),tiles=[{k:t.get(k) for k in ('title','lines')} for t in row.get('tiles',[])])
        try:
            check_guardrails(copy,copy['hook'],p['guardrails'],p['angles'].get(row.get('angle'),{}).get('proof_points',[]),False)
            report=lint_item(copy,next((h for h in p['hooks'] if h['id']==row.get('hook_id')),{}),p['guardrails'])
            errors.extend(str(r) for r in report if r.get('level')=='block')
        except ValueError as exc:errors.append(str(exc))
    if anti<2:errors.append('at least two anti-tips in tile content required')
    return errors

def example_set(p,angle):
    """Offline fixture/example from authored library; not an auto-approved generation."""
    rows=deepcopy(p['grids']['grids'])[:6]
    for i,r in enumerate(rows):
        r.update(id=f'GD39-{i+1}',status='draft',use=False,segmentation=['data','mistake','time','persona','decision','metaphor'][i],lesson39=True)
        for tile in r['tiles']:
            tile['title']=' '.join(tile['title'].split()[:3]);tile.pop('disclosure_lines',None)
        r['look']['background']+=' '+['Cinematic','Photo-like','Pastel','Minimalist','Editorial','Emotional story-driven'][i]+'.'
    return rows

def draft(angle,n,state,runner=None):
    if n!=6:raise ValueError('lesson set requires six distinct frameworks')
    p=load_presets()
    if angle not in p['angles']:raise ValueError('unknown angle')
    from cp_runtime import codex_json,config,digest
    import dossier
    lesson=HERE.parent/'AI generation/ai-kreativ-challenge/urok-3/lesson.md'
    prompt=lesson.read_text(encoding='utf-8')+'\nDOSSIER\n'+dossier.text()
    prompt+='\nReturn JSON {grids:[6 distinct frameworks]}. New copy is DRAFT, use:false; all hook_id and CTA from bank. Never approve.\n'
    prompt+=json.dumps(dict(angle=angle,hooks=[h for h in p['hooks'] if h['angle']==angle and h.get('use',True)],schema_example=example_set(p,angle)),ensure_ascii=False)
    answer=(runner or codex_json)(prompt,[],state,model=config()['strategist_model'])
    if not isinstance(answer,dict) or set(answer)!={'grids'}:raise ValueError('expected grids JSON')
    rows=answer['grids']
    for r in rows:
        r.update(status='draft',use=False,lesson39=True)
        if r.get('angle')!=angle:raise ValueError('draft changed requested angle')
    errors=check_set(rows,p)
    if errors:raise ValueError('; '.join(errors))
    path=store(state)
    with state_lock(path.parent):
        data=read_json(path,{'grids':[]});known={g['id'] for g in data['grids']}
        group=digest(rows)
        for i,r in enumerate(rows):
            r['draft_set']=group
            r['id']='GD'+digest([now_iso(),r,i])[:12]
            if r['id'] in known:raise ValueError('duplicate draft, no overwrite')
        data['grids'].extend(rows);write_json(path,data)
    return rows

def approve(iid,evidence,state):
    if unattended() or not evidence.strip():raise ValueError('explicit words of Max required')
    path=store(state)
    with state_lock(path.parent):
        data=read_json(path,{'grids':[]});row=next((r for r in data['grids'] if r['id']==iid),None)
        if not row:raise ValueError('unknown grid')
        siblings=[r for r in data['grids'] if r.get('draft_set')==row.get('draft_set')]
        errors=check_set(siblings,load_presets())
        if errors:raise ValueError('; '.join(errors))
        from cp_runtime import digest
        row.update(status='approved',use=True,approved_by='max',approval_evidence=evidence,approved_at=now_iso())
        row['approved_sha256']=digest({k:v for k,v in row.items() if k!='approved_sha256'})
        write_json(path,data)
    return row

def hydrate(p,state):
    from cp_runtime import digest
    p=deepcopy(p)
    base=next(c for c in p['concepts'] if c.get('grid'))
    for row in read_json(store(state),{'grids':[]})['grids']:
        if row.get('status')!='approved' or not row.get('use'):continue
        if row.get('approved_sha256')!=digest({k:v for k,v in row.items() if k!='approved_sha256'}):raise ValueError('approved grid changed')
        p['grids']['grids'].append(row)
        p['concepts'].append(dict(base,id='C'+row['id'],grid=row['id'],angle=row['angle'],hook_ids=[row['hook_id']],awareness=row['awareness']))
    return p

def mix_approved(items,p,state):
    p=hydrate(p,state);approved=[g for g in p['grids']['grids'] if g.get('status')=='approved' and g.get('use',True)]
    quota=len(items)//5
    if not approved or not quota:return items
    from factory import factory as F
    result=deepcopy(items)
    for j in range(quota):
        g=approved[j%len(approved)]
        c=next(c for c in p['concepts'] if c.get('grid')==g['id'])
        slot=C.concept_slots(p,c,1,None,['9:16'],{})
        item=F.plan_items(p,slot,1,'AIF',False,'chatgpt')[0]
        if F.lint_items([item],p,False)[1]:raise ValueError('approved grid fails current lint')
        item.update(profile_id='grid:'+g['framework'],effective_render='grid:'+g['look']['tile_style'],composition_mode='controlled',typography=g['look'].get('typography','friendly sans'))
        result[len(items)-1-j]=item
    return result

def cmd(a):
    try:
        if a.action=='draft':data=draft(a.angle,a.n,a.state)
        elif a.action=='approve':data=approve(a.id,a.evidence,a.state)
        else:
            data={'errors':check_set(read_json(Path(a.file))['grids'] if a.file else load_presets()['grids']['grids'],load_presets())}
        print(json.dumps(data,ensure_ascii=False,indent=1));return 2 if isinstance(data,dict) and data.get('errors') else 0
    except (ValueError,OSError,KeyError) as exc:print(str(exc),file=sys.stderr);return 3

def register(sp):
    s=sp.add_parser('grids',help='lesson grid drafts and set diversity checks');sub=s.add_subparsers(dest='action',required=True)
    for name in ('draft','approve','check-set'):
        a=sub.add_parser(name,help={'draft':'generate six read-only draft frameworks','approve':'record explicit Max approval','check-set':'validate actual grid content and diversity'}[name])
        a.add_argument('--state',default=str(HERE/'state'),help='draft registry directory')
        if name=='draft':
            a.add_argument('--angle',required=True,help='product angle ID');a.add_argument('--n',type=int,default=6,help='six frameworks required')
        elif name=='approve':a.add_argument('id',help='draft grid ID');a.add_argument('--evidence',required=True,help='exact approval words of Max')
        else:a.add_argument('--file',help='local JSON containing grids; defaults to library')
        a.set_defaults(fn=cmd)
