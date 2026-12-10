"""Lesson 2: conversational drafts, explicit script approval, model-specific paid plans."""
from copy import deepcopy
import json
from pathlib import Path
import re
import sys
from core import read_json,write_json,unattended
HERE=Path(__file__).resolve().parent
from lesson_models import digest
from prompt_builder import load_presets,check_guardrails

SPEAKERS=[dict(id='neighbor',description='synthetic adult neighbor, relaxed everyday clothes, eye-level phone camera'),
          dict(id='parent',description='synthetic adult parent, practical home clothes, quiet kitchen'),
          dict(id='analyst',description='synthetic adult analyst, casual shirt, ordinary workspace; no credentials implied')]

QUESTIONS=[('product','Что продаём и какой результат?'),('speaker','Кто говорит? not sure — три профиля.'),
           ('audience','Кто зритель и в какой ситуации?'),('platform_length','Площадка и длительность?'),
           ('goal','Что должен сделать зритель?'),('offer','Какой конкретный оффер?'),
           ('pain_objections','Главная боль и возражения?'),('tone','Тон и стиль?'),('language','Язык сценария?')]
STRUCTURE=['HOOK','PAIN','SOLUTION','PROOF','CTA']


def speaker_options(brief):
    age=re.search(r'\b(\d{2})\s*[-–]\s*(\d{2})\b',brief['audience'])
    age_range=age[0] if age else '30–65 (casting hypothesis; adjust before script)'
    options=[]
    for base,role,vibe in zip(SPEAKERS,('skeptical peer','practical caregiver','curious explainer'),('calm, questioning','warm, measured','precise, low energy')):
        options.append(dict(base,label=role,age_range=age_range,gender='not specified',role=role,vibe=vibe,
          description=base['description']+'; '+vibe+'; audience context: '+brief['audience'],
          rationale=f"Casting hypothesis for {brief['product']}: {role} addresses {brief['audience']}. Delivery focuses on {brief['pain_objections']} in a {brief['tone']} tone.",
          product=brief['product'],audience=brief['audience']))
    return options


def select_speaker(row,index,state,runner=None):
    if row.get('status')!='awaiting_speaker' or type(index) is not int or not 0<=index<3:raise ValueError('choose one of the three profiles before writing')
    if row.get('selection_sha256')!=digest({k:v for k,v in row.items() if k!='selection_sha256'}):raise ValueError('speaker options changed')
    return draft(row['angle'],row['speakers'][index]['id'],state,runner=runner,brief=row['brief'],selected_profile=row['speakers'][index],setting=row.get('setting'))


def quiz(answers):
    if set(answers)-{k for k,_ in QUESTIONS} or any(not isinstance(v,str) or not v.strip() for v in answers.values()):raise ValueError('invalid avatar brief')
    return dict(questions=[dict(key=k,question=q) for k,q in QUESTIONS if k not in answers],answers=deepcopy(answers),done=len(answers)==9)


def validate(row):
    if row.get('setting'):
        from hero_staging import require_clean, direction
        direction(row['setting'])
        require_clean({k:row.get(k) for k in ('sections','lines','ctas','captions')})
    sections=row.get('sections',[])
    if not isinstance(sections,list) or [s.get('role') for s in sections]!=STRUCTURE or any(not isinstance(s.get('text'),str) or not s['text'].strip() for s in sections):raise ValueError('HOOK→PAIN→SOLUTION→PROOF→CTA sections required')
    if row.get('lines')!=[s['text'] for s in sections[:-1]] or sections[-1]['text'] not in row.get('ctas',[]):raise ValueError('spoken lines must follow the approved section order')
    if not isinstance(row.get('lines'),list) or not 2<=len(row['lines'])<=12 or any(not isinstance(s,str) or not 1<=len(s.split())<=16 for s in row['lines']):raise ValueError('short conversational lines required')
    text=' '.join(row['lines'])
    if not re.search(r'\b(well|so|you know|honestly)\b',text,re.I) or len(re.findall(r'\b(I mean|actually,|sorry,)\b',text,re.I))!=1 or row.get('self_correction')!=1:raise ValueError('one filler and exactly one self-correction required')
    if len(row.get('ctas',[]))!=3 or any(not isinstance(s,str) or not s.strip() for s in row['ctas']):raise ValueError('three CTA drafts required')
    if not row.get('captions') or any(not isinstance(s,str) or not 3<=len(s.split())<=5 for s in row['captions']):raise ValueError('captions need 3..5 words')
    if not isinstance(row.get('room_acoustics'),str) or not row['room_acoustics'].strip():raise ValueError('room acoustics required')
    p=load_presets();check_guardrails(dict(story=text,cta=' '.join(row['ctas'])),text,p['guardrails'],p['angles'][row['angle']]['proof_points'],False)


def draft(angle,speaker,state,runner=None,brief=None,selected_profile=None,setting=None):
    from cp_runtime import codex_json,config
    import dossier
    p=load_presets()
    if angle not in p['angles']:raise ValueError('unknown bank angle')
    if speaker!='not sure' and speaker not in {s['id'] for s in SPEAKERS}:raise ValueError('unknown speaker; use not sure for three options')
    defaults=dict(product=p['angles'][angle]['promise'],speaker=speaker,audience='US adults; '+p['angles'][angle]['pains'][0],platform_length='Meta, 15 seconds',goal='check exposed info',offer='approved bank CTA',pain_objections='; '.join(p['angles'][angle]['pains']),tone='conversational peer',language='English')
    supplied=brief or {};quiz(supplied);resolved=dict(defaults,**supplied)
    options=speaker_options(resolved)
    if speaker=='not sure' and selected_profile is None:
        result=dict(angle=angle,speakers=options,brief=resolved,status='awaiting_speaker',use=False)
        if setting:
            from hero_staging import direction
            direction(setting);result['setting']=setting
        result['selection_sha256']=digest(result)
        return result
    profile=selected_profile or next(s for s in options if s['id']==speaker)
    resolved['speaker']=json.dumps(profile,ensure_ascii=False)
    lesson=(HERE.parent/'AI generation/ai-kreativ-challenge/urok-2/lesson.md').read_text(encoding='utf-8')
    prompt=lesson+'\nDOSSIER\n'+dossier.text()+'\nBRIEF\n'+json.dumps(resolved,ensure_ascii=False)+'\nReturn draft JSON {sections:[{role:HOOK|PAIN|SOLUTION|PROOF|CTA,text}],ctas:[3 variants],captions:[3..5 words each],room_acoustics,self_correction:1}. Five sections in this exact order: HOOK→PAIN→SOLUTION→PROOF→CTA. Each text is one short spoken line. '
    prompt+='Short spoken phrases, a filler, exactly one self-correction. No unsubstantiated claims. No real-person identity. New copy stays draft.\n'+json.dumps(p['angles'][angle])
    if setting:
        from hero_staging import direction
        prompt+='\nVISUAL SET ONLY: '+direction(setting)
    answer=(runner or codex_json)(prompt,[],state,model=config()['strategist_model'])
    if not isinstance(answer,dict):raise ValueError('JSON draft required')
    answer['lines']=[s['text'] for s in answer.get('sections',[]) if s.get('role')!='CTA']
    answer.update(angle=angle,speakers=[deepcopy(profile)],
                  layout='picture-in-picture avatar over B-roll, captions 3–5 words',status='draft',use=False,brief=resolved,
                  brief_assumptions=[k for k in defaults if k not in supplied],quiz=quiz(supplied))
    if setting:answer['setting']=setting
    validate(answer);return answer


def approve(row,evidence,speaker=0,cta=0):
    if unattended() or not evidence.strip():raise ValueError('explicit Max script approval required')
    row=deepcopy(row);validate(row)
    if type(speaker) is not int or not 0<=speaker<len(row['speakers']):raise ValueError('choose one speaker')
    if type(cta) is not int or not 0<=cta<len(row['ctas']):raise ValueError('choose one CTA')
    row.update(selected_speaker=speaker,selected_cta=cta,status='approved',use=True,approval_evidence=evidence)
    row['approved_sha256']=digest({k:v for k,v in row.items() if k!='approved_sha256'});return row


def stage(row,operation,media,model=None,request_review=None):
    validate(row)
    if row.get('status')!='approved' or not row.get('use') or not row.get('approval_evidence') or row.get('approved_sha256')!=digest({k:v for k,v in row.items() if k!='approved_sha256'}):raise ValueError('current approved script required')
    models={'angles':('3d_jutsu_angles',),'lipsync':('sync_so','wan2_7'),'voice_change':('voice_change',),'dubbing':('dubbing',),'voice':('voice_change',)}
    if operation not in models or model and model not in models[operation]:raise ValueError('unsupported avatar operation/model')
    model=model or models[operation][0];fields={}
    for key,param in (('image','image_references'),('audio','audio_references'),('video','video_references')):
        if media.get(key):fields[param]=[media[key]]
    if operation=='angles' and not media.get('image') or operation in ('voice_change','voice') and not media.get('audio') or operation=='lipsync' and not (media.get('image') and media.get('audio')) or operation=='dubbing' and not media.get('video'):raise ValueError('required local avatar media absent')
    if model=='wan2_7':fields['start_image']=fields.pop('image_references')[0]
    speech=row['lines']+[row['ctas'][row['selected_cta']]]
    prompt=('Keep the same synthetic speaker. '+row['speakers'][row['selected_speaker']]['description']+'. Neutral soft daylight; avoid golden hour. Room acoustics: '+row['room_acoustics']+'. ')
    prompt+=('Generate a new camera angle, preserving face, wardrobe and identity. No new text.' if operation=='angles' else
             'Use the exact approved supplied speech audio. Natural mouth movement, subtle expression, short conversational delivery. No extra speech, music or captions. Approved script: '+' '.join(speech))
    if row.get('setting'):
        from hero_staging import direction
        prompt+=' '+direction(row['setting'])
    # The final provider gate needs Max's exact request review of this free prompt (as image-edit); carried, never created here.
    return dict(model=model,prompt=prompt,media=fields,recipe='lesson_avatar',copy_approval=dict(copy=speech,sha256=digest(speech),evidence=row['approval_evidence'],reviewer='max'),request_review=request_review)


def cmd(a):
    try:
        if a.action=='quiz':result=quiz(read_json(Path(a.file)) if a.file else {})
        elif a.action=='draft':result=draft(a.angle,a.speaker,a.state,brief=read_json(Path(a.brief)) if a.brief else None,setting=getattr(a,'setting',None))
        elif a.action=='select-speaker':result=select_speaker(read_json(Path(a.file)),a.speaker,a.state)
        elif a.action=='approve':result=approve(read_json(Path(a.file)),a.evidence,a.speaker,a.cta)
        elif a.action=='pip':
            from lesson_local import pip
            result=pip(read_json(Path(a.file)),a.avatar,a.broll,a.out,a.state)
        else:
            from lesson_models import plan
            review=read_json(Path(a.request_review)) if a.request_review else None
            result=plan(stage(read_json(Path(a.file)),a.operation,{k:getattr(a,k) for k in ('image','audio','video')},a.model,review),a.out,a.state)
        if a.save:write_json(Path(a.save),result)
        print(json.dumps(result,ensure_ascii=False,indent=2));return 0
    except (ValueError,OSError,KeyError) as exc:print(str(exc),file=sys.stderr);return 3


def register(sp,common):
    p=sp.add_parser('avatar',help='lesson 2 script draft -> human approval -> HF stages -> local PiP');sub=p.add_subparsers(dest='action',required=True)
    for action in ('draft','select-speaker','approve','stage','pip','quiz'):
        s=sub.add_parser(action,help='avatar '+action);common(s);s.set_defaults(fn=cmd);s.add_argument('--save',help='save JSON output')
        if action=='draft':
            from hero_staging import SETTINGS
            s.add_argument('--setting',choices=SETTINGS,help='visual set only; professions, credentials and testimonials are forbidden')
            s.add_argument('--angle',required=True,help='bank angle');s.add_argument('--speaker',default='not sure',help='speaker profile or not sure')
            s.add_argument('--brief',help='answers to the nine avatar questions')
        else:s.add_argument('--file',required=action!='quiz',help='script draft/approved JSON or quiz answers')
        if action=='approve':
            s.add_argument('--evidence',required=True,help='Max approval words');s.add_argument('--speaker',type=int,default=0,help='selected speaker index')
            s.add_argument('--cta',type=int,default=0,help='selected CTA index, 0..2')
        if action=='select-speaker':s.add_argument('--speaker',type=int,required=True,choices=[0,1,2],help='profile index; writes a draft only after selection')
        if action=='stage':
            s.add_argument('--operation',required=True,choices=['angles','lipsync','voice_change','dubbing'],help='HF stage');s.add_argument('--model',help='explicit alternate model')
            for name in ('image','audio','video'):s.add_argument('--'+name,help='local '+name)
            s.add_argument('--request-review',help="Max's exact review of the previewed request (request-preview.json + reviewed_by/evidence)")
        if action=='pip':s.add_argument('--avatar',required=True,help='local avatar video');s.add_argument('--broll',required=True,help='local B-roll video')
