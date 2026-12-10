"""Existing dossier only; bank-bound objection mapping and advisory quality diagnostics."""
from copy import deepcopy
import json
import re
from lesson_models import sha
import dossier


def objections():
    rows=[]
    for m in re.finditer(r'\*Copy:\*\s*"([^"]+)"\s*→\s*"([^"]+)"\s*→\s*"([^"]+)"',dossier.section(8)):
        rows.append(dict(id='O'+str(len(rows)+1),acknowledge=m[1],reframe=m[2],perspective=m[3],source='DOSSIER.md §8',status='context_only_not_approved_copy'))
    return rows


def journey(bet):
    body=dossier.section(4)
    fields={'trigger':'Triggers ("last straw")','first_action':'First action','comparison':'How they compare','proof':'Enough proof','purchase':'Decision moment','friction':'Last-minute drop-off'}
    path={}
    for key,title in fields.items():
        m=re.search(r'\*\*'+re.escape(title)+r':\*\*\s*([^\n]+)',body)
        if key=='trigger':m=re.search(r'\*\*Triggers[^\n]*\n\s*- ([^\n]+)',body)
        if not m:raise ValueError('dossier journey field missing: '+title)
        path[key]=m[1]
    bet=deepcopy(bet);bet['trigger_to_purchase']=path;bet['journey_source']='DOSSIER.md §4; historical context, not purchase prediction';return bet


def context():
    people=dossier.personas()
    return dict(source=str(dossier.path()),source_sha256=sha(dossier.path()),
                angles=[{k:a.get(k) for k in ('id','title','persona','awareness','formula','recommended_format','core_message')} for a in dossier.angles()],
                voc=[v for p in people for v in p['voc']][:8],personas=people,objections=objections(),themes=dossier.themes(),metaphors=dossier.metaphors(),
                triggers=dossier.section(10),journey=journey({})['trigger_to_purchase'],
                benefit_chains=dossier.benefit_chains(),
                warning='Historical dossier evidence, not live measurements or copy approval. No new advertising strings.')


def compact_context():
    c=context()
    return dict(source=c['source'],source_sha256=c['source_sha256'],angles=[{k:r.get(k) for k in ('id','title','persona','awareness','formula','recommended_format')} for r in c['angles']],
                voc=c['voc'][:3],personas=[dict(id=p['id'],transformation=p['transformation']) for p in c['personas']],
                benefit_chains=[{k:b[k] for k in ('id','feature','so_what','emotional','status')} for b in c['benefit_chains']],
                objections=c['objections'][:2],journey=c['journey'],triggers=c['triggers'][:700],warning=c['warning'])


ANGLE_SOURCES={'spam_calls':['A1','A2','A3','A4','A5','A6'], 'data_brokers':['A7','A8','A9'],
               'scammers':['A10','A11','A12'], 'leaks':['A13','A17','A18'],
               'identity_theft':['A14','A15','A16'], 'fake_sites':['A19','A20','A21']}


def recommended_formats(angle):
    """Map dossier prose to supported carriers; unsupported video formats stay in context."""
    text=' '.join(a.get('recommended_format','') for a in dossier.angles() if a['id'] in ANGLE_SOURCES.get(angle,[])).lower()
    pairs=[('story_note',r'advertorial|story'),('before_after',r'comparison|before.?after'),
           ('chat_screenshot',r'chat'),('ugc_selfie',r'ugc|selfie'),('alert_card',r'notification|static card'),
           ('character_text',r'text.heavy|typography|text static|explainer')]
    return [fmt for fmt,pattern in pairs if re.search(pattern,text)]


def bank_objections(p):
    return [dict(hook_id=h['id'],angle=h['angle'],acknowledge=h['text'],reframe=p['angles'][h['angle']].get('sa_sub') or p['angles'][h['angle']]['short_promise'],
                 type='acknowledge_reframe',source='approved hooks.json + angles.json; dossier §8 strategy')
            for h in p['hooks'] if h.get('type') in ('myth_bust','reframe') and h.get('use',True) and h.get('status')!='draft']


def quality(copy,primary=False):
    hook=str(copy.get('hook') or '');sub=str(copy.get('sub') or '');text=hook+' '+sub
    words=re.findall(r'\w+',text.lower());meaningful=len(set(words))>=max(4,len(words)*.4)
    return dict(clear=meaningful and not bool(re.search(r'\b(amazing things|innovative solutions|synergy|game.changer)\b',text,re.I)),
                concise=bool(text.strip()) if primary else len(hook.split())<=15 and len(sub.split())<=32,
                compelling=meaningful and bool(re.search(r'\b(calls?|number|email|family|doctor|phone|privacy|scam|sites|listing)\b',text,re.I)),
                credible=not bool(re.search(r'\b(always|guaranteed|every single|100%)\b',text,re.I)),
                so_what=meaningful and bool(sub.strip()) and bool(re.search(r'\b(you|your|we|calls?|check|request|number|email|sites)\b',sub,re.I)))


def validate_reasoning(persona,chain,persona_id):
    if persona.get('persona')!=persona_id:raise ValueError('wrong persona transformation')
    for dim in ('What they do','How they feel','What they say','Their day'):
        if not all(persona.get('dimensions',{}).get(dim,{}).get(k) for k in ('before','after')):raise ValueError('incomplete transformation: '+dim)
    if not all(chain.get(k) for k in ('feature','functional','emotional','source','evidence')) or len(chain.get('so_what',[]))!=3 or not all(chain['so_what']):raise ValueError('three So What steps and emotional result with evidence required')
    return True


def primary_provenance(text,p):
    """Consume complete bank fragments, including every character of the composition."""
    from copy_bank import fragments
    bank=fragments(p)
    text=' '.join(text.split())
    candidates=sorted(bank,key=lambda t:(-len(t),t));paths={0:[]}
    for start in range(len(text)+1):
        if start not in paths:continue
        for value in candidates:
            normalized=' '.join(value.split());end=start+len(normalized)
            if text.startswith(normalized,start) and (end==len(text) or text[end:end+1]==' '):
                next_start=end+1 if end<len(text) else end
                paths.setdefault(next_start,paths[start]+[dict(text=value,start=start,end=end,sources=bank[value])])
    fragments=paths.get(len(text))
    return dict(status=('bank_fragment' if len(fragments)==1 else 'bank_composition') if fragments else 'unverified_fragments',
                fragments=fragments or [],unverified=[] if fragments else [text],
                composition_approval='required',copy_approved=False)


def assess(copy,persona_id='P1',chain_id='B1',primary_text=None):
    c=context();person=next((p for p in c['personas'] if p['id']==persona_id),None)
    chain=next((b for b in c['benefit_chains'] if b['id']==chain_id),None)
    if not person or not chain:raise ValueError('unknown persona/benefit chain')
    validate_reasoning(person['transformation'],chain,persona_id)
    from prompt_builder import load_presets
    from lint import strings
    from copy_bank import fragments
    p=load_presets();authored=set(fragments(p))
    provenance=primary_provenance(primary_text,p) if primary_text else None
    def evaluate(value,primary=False):
        flags=quality(value,primary=primary);unsupported=[t for _,t in strings(value,'') if t and t not in authored]
        if primary:unsupported=provenance['unverified']
        flags['credible']=flags['credible'] and not unsupported
        flags['so_what']=flags['so_what'] and any(set(re.findall(r'\w+',chain['feature'].lower())) & set(re.findall(r'\w+',t.lower())) for _,t in strings(value,''))
        return {k:dict(ok=v,reason=('Pass: clear bank-bound copy with dossier reasoning' if v else 'Review: repetition, unsupported benefit or missing connection to the selected reasoning'),evidence=dict(source=c['source'],sha256=c['source_sha256'],chain=chain_id,unapproved=unsupported)) for k,v in flags.items()}
    return dict(copy=evaluate(copy),primary_text=evaluate({'sub':primary_text},primary=True) if primary_text else dict(status='not_provided'),
                primary_provenance=provenance,
                primary_opening=dict(text=primary_text[:125],characters=min(len(primary_text),125),truncated=len(primary_text)>125) if primary_text else None,
                reasoning=chain,transformation=person['transformation'],advisory=True,copy_approved=False)


def warnings(copy):
    return [dict(level='warn',rule='quality_'+k,where='copy',text='',fix='Review '+k+' against dossier; advisory, no automatic rewrite') for k,ok in quality(copy).items() if not ok]


def semantic_assess(spec,state,runner=None):
    from cp_runtime import codex_json,config
    grounding=assess(spec['copy'],spec.get('persona','P1'),spec.get('chain','B1'),spec.get('primary_text'))
    parts={'creative':spec['copy']}
    if spec.get('primary_text'):parts['primary_text']={'text':spec['primary_text']}
    prompt=('Assess 4C (clear, concise, compelling, credible) and exactly three sequential So What steps ending in the emotional result. '
      'Evaluate Meta primary text separately: readability of the first 125 characters before truncation, coherent opening, supported benefit and no new claims. Do not apply the creative hook 15-word heuristic to Meta primary text. '
      'Repetition without meaning fails clear/compelling. Dossier hypotheses are not confirmed customer outcomes. '
      'Return JSON {parts:{part:{clear,concise,compelling,credible,so_what: {ok:boolean,reason:string,copy_excerpt:string,evidence_excerpt:string}}},steps:[{question,answer,evidence_excerpt,emotional_result (last step only)}]}. '
      'The last emotional_result must quote the selected emotional payoff exactly; retain its hypothesis status. '
      'Each excerpt must be verbatim from the provided copy or grounding. Never approve or rewrite copy.\n'+json.dumps(dict(parts=parts,grounding=grounding),ensure_ascii=False))
    answer=(runner or codex_json)(prompt,[],state,model=config()['critic_model'])
    if set(answer.get('parts',{}))!=set(parts) or len(answer.get('steps',[]))!=3:raise ValueError('separate creative/Meta evaluation and three So What required')
    evidence=json.dumps(grounding,ensure_ascii=False)
    for name,checks in answer['parts'].items():
        if set(checks)!=set(quality({})):raise ValueError('complete 4C/So What rubric required')
        copy_text=json.dumps(parts[name],ensure_ascii=False)
        for check in checks.values():
            if type(check.get('ok')) is not bool or not check.get('reason') or not check.get('copy_excerpt') or check['copy_excerpt'] not in copy_text or not check.get('evidence_excerpt') or check['evidence_excerpt'] not in evidence:raise ValueError('quality assessment lacks grounded explanation')
    for step in answer['steps']:
        if not step.get('question') or not step.get('answer') or not step.get('evidence_excerpt') or step['evidence_excerpt'] not in evidence:raise ValueError('ungrounded So What step')
    if answer['steps'][-1].get('emotional_result')!=grounding['reasoning']['emotional']:raise ValueError('So What chain must reach the grounded emotional result')
    # Bank/copy evidence cannot be overruled by an optimistic critic.
    for name in parts:
        source=grounding['copy'] if name=='creative' else grounding['primary_text']
        for criterion in ('clear','concise','credible','compelling','so_what'):
            if not source[criterion]['ok']:
                check=answer['parts'][name][criterion]
                check['semantic_reason']=check['reason']
                check.update(ok=False,reason=source[criterion]['reason'])
    return dict(answer,grounding=grounding,advisory=True,copy_approved=False)


def apply(plan,p):
    from prompt_builder import build_concept_prompt
    c=context();pairs={r['hook_id']:r for r in bank_objections(p)}
    mapping={'object_phone':1,'home_ugc':0,'porch_film':7,'before_after':8}
    for it in plan['items']:
        s=it['effective_snapshot'];research=dict(source_sha256=c['source_sha256'],bank_only=True)
        if it['hook_id'] in pairs:
            research['objection']=pairs[it['hook_id']]
            if it['copy'].get('sub'):
                it['copy']['sub']=pairs[it['hook_id']]['reframe'];s['copy']['sub']=it['copy']['sub']
        direction={}
        persona_id=p['personas'].get(it.get('persona'),{}).get('dossier') or 'P1'
        person=next((r for r in c['personas'] if r['id']==persona_id),None)
        if not person:raise ValueError('unknown dossier persona: '+persona_id)
        chain=c['benefit_chains'][{'spam_calls':0,'data_brokers':1,'scammers':5,'leaks':4,'identity_theft':0,'fake_sites':5}.get(it['angle'],0)]
        try:validate_reasoning(person['transformation'],chain,persona_id)
        except ValueError as exc:research['shortfall']=str(exc)
        research.update(persona=persona_id,transformation=person['transformation'],benefit_chain=chain)
        direction['persona_reasoning']=dict(transformation=person['transformation'],benefit_chain=chain)
        if it['format']=='story_note' or it.get('text_density')=='story':
            persona=p['personas'].get(it['persona'],{}).get('dossier')
            theme=next((t for t in c['themes'] if persona in t['personas']),c['themes'][0])
            direction['emotional_arc']=theme.get('arc','');research['theme_id']=theme['id']
        idx=mapping.get(it.get('profile_id'))
        if idx is not None:direction['metaphor']=re.sub(r'"[^"]*"','',c['metaphors'][idx]).split(' — ')[0].strip(' .')
        if direction:s['research_direction']=direction
        it['prompt']=build_concept_prompt(p,s)
        it['research']=research
        meta=deepcopy(next(h for h in p['hooks'] if h['id']==it['hook_id']));meta['quality_bar']=True;it['hook_meta']=meta
        it.setdefault('visual_warnings',{})['quality']=warnings(it['copy'])
    plan['research_context']=compact_context();return plan


def cmd(a):
    from prompt_builder import load_presets
    if a.action=='quality':
        from core import read_json
        value=semantic_assess(read_json(a.file),a.state)
    else:value=bank_objections(load_presets()) if a.action=='objections' else journey({}) if a.action=='journey' else context()
    print(json.dumps(value,ensure_ascii=False,indent=2));return 0


def register(sp):
    p=sp.add_parser('research',help='lesson-0 dossier context; bank-only mappings')
    p.add_argument('action',choices=['context','objections','journey','quality'],help='research view or advisory content evaluation');p.set_defaults(fn=cmd)
    p.add_argument('--file',help='quality evaluation JSON');p.add_argument('--state',default=str(dossier.HERE/'state'),help='critic runtime state')
