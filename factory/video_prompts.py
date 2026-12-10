"""Model-aware lesson prompt compiler. Natural-language directions are not API capabilities."""
from copy import deepcopy
from pathlib import Path
import json
import math

CAMERAS={
    'locked':'locked camera; movement belongs to the subject',
    'dolly':'one slow forward dolly along the optical axis',
    'pan':'one slow horizontal pan following the action',
    'tilt':'one slow vertical tilt following the action',
    'rack_focus':'one rack focus from contact point to payoff; fixed camera',
    'handheld':'subtle handheld camera, no abrupt framing changes',
    'one_take':'one take with a fixed viewpoint',
    'subtle_push':'gentle push-in with slight parallax; no abrupt framing changes',
}
ROLES={'identity','layout','style','motion','sound','camera'}


def validate_media(path,kind):
    """Check bytes, not extension. PNG is decoded locally; other formats require a decoder."""
    if not isinstance(path,str) or not Path(path).is_file():return False
    from imagecheck import verify_image
    if kind=='Image':
        check=verify_image(path)
        if not check['ok']:return False
        if check['check']=='png-full':return True
    else:
        head=Path(path).read_bytes()[:12]
        audio=(head[:4] in (b'fLaC',b'OggS') or head.startswith(b'ID3') or
               head[:4]==b'RIFF' and head[8:12]==b'WAVE' or
               len(head)>=2 and head[0]==255 and head[1]&224==224)
        video=(head[4:8]==b'ftyp' or head[:4]==b'\x1aE\xdf\xa3' or head[:4]==b'RIFF' and head[8:12]==b'AVI ')
        if not (audio or video if kind=='Audio' else video):return False
    # Header inspection alone cannot certify JPEG, video or audio decodability.
    from hf_cli import ffprobe,decodes
    try:
        info=ffprobe(Path(path))
        stream='audio' if kind=='Audio' else 'video'
        return bool(info and info.get(stream) and decodes(Path(path))[0])
    except (OSError,ValueError):return False


def validate_api_contract(item):
    spec=item['prompt_spec'];params=item.get('params') or {}
    expected=dict(duration=spec.get('duration',6),aspect_ratio=spec.get('ratio','9:16'))
    if any(params.get(k)!=v for k,v in expected.items()) or item.get('ratio')!=expected['aspect_ratio']:
        raise ValueError('API params contradict compiled video contract')
    if item.get('prompt_api_contract')!=params:
        raise ValueError('API params differ from frozen prompt contract; re-plan')


def media_bindings(media):
    aliases={};counts={}
    order=('start_image','image_references','end_image','video_references','audio_references')
    if set(media)-set(order):raise ValueError('unknown media role')
    for field in order:
        if field not in media:continue
        values=media[field]
        kind='Audio' if 'audio' in field else 'Video' if 'video' in field else 'Image'
        for value in values if isinstance(values,list) else [values]:
            counts[kind]=counts.get(kind,0)+1
            aliases[kind+str(counts[kind])]=dict(path=value,field=field,kind=kind)
    return aliases


def media_aliases(media):
    return {name:row['path'] for name,row in media_bindings(media).items()}


def reference_checks(spec,media):
    """A standalone text compilation cannot certify absent media."""
    refs=spec.get('references',[])
    aliases=media_aliases(media or {})
    assigned={r['id'] for r in refs}
    mode=spec.get('mode','i2v')
    bindings=media_bindings(media or {})
    starts=[name for name,row in bindings.items() if row['field'] in ('start_image','image_references')]
    local=all(validate_media(v,'Image' if k.startswith('Image') else 'Audio' if k.startswith('Audio') else 'Video') for k,v in aliases.items())
    return dict(reference_roles=dict(ok=media is not None and local and assigned==set(aliases),required=True,
                    bound=media is not None,missing_roles=sorted(set(aliases)-assigned),missing_assets=sorted(assigned-set(aliases))),
                mode_input=dict(ok=media is not None and local and (mode!='i2v' or bool(starts)),required=True,mode=mode,
                                start_assets=starts,bindings=bindings))


def physical_body(model,s,duration,ratio,camera,invariants,spans,sound,constraints):
    """Lesson 4 STEP 8 (META-PROMPT v2.3): the common video architecture in the lesson's order of priority -
    hero action, material physics, payoff, reference continuity, camera, sound, bans - adapted to the model.
    Every sentence is authored catalog prose or an observed anchor; nothing here retells the first frame."""
    for key in ('hook','force','physics','deforming','protected','rest'):
        if not isinstance(s.get(key),str) or not s[key].strip():raise ValueError('physical script needs '+key)
    if not all(c.startswith('Do not ') for c in constraints) or len(constraints)<3:raise ValueError('physical script needs 3..5 full Do not sentences')
    sentence=lambda text:text[0].upper()+text[1:].rstrip('.')+'.'
    # Every beat moves; the settled end state belongs to the one final hold of 0.6 s, so the clip never idles before it.
    phases=[f'[{r["start"]:g}-{r["end"]:g}s] '+sentence(r['action']) for r in spans[:-1]]
    phases.append(f'[{spans[-1]["start"]:g}-{spans[-1]["end"]:g}s] Final hold, nothing moves: '+s['rest'].rstrip('.')+'.')
    role='The supplied image is the exact first frame: continue it, never restage or redraw it.'
    shot=f'{duration:g} seconds, vertical {ratio}, one continuous shot, no cuts.'
    hero='Hero action, visible within the first half second: '+s['action'].rstrip('.')+'.'
    seen=s.get('first_frame')
    if seen is not None and (not isinstance(seen,str) or not seen.startswith('In the first frame ')):raise ValueError('physical script first_frame is compiled from enumerated facts')
    rest=['Force: '+s['force'].rstrip('.')+'.',
          'Material: '+s['physics'].rstrip('.')+'. Only '+s['deforming']+' changes shape; nothing teleports, merges or passes through itself.',
          'Lettering: the headline '+json.dumps(s['hook'],ensure_ascii=False)+' stays exact, sharp and correctly spelled from the first frame to the last; the lettered zone ('+s['protected']+') never moves, cracks or deforms.',
          'Keep unchanged from the first frame: '+', '.join(x.rstrip('.') for x in invariants)+'.',
          'Camera: '+CAMERAS[camera]+'.',
          'Lighting, colour and background stay constant.',
          'Sound: '+sound.rstrip('.')+'.',
          ' '.join(c.rstrip('.')+'.' for c in constraints)]
    timeline='\n'.join(phases)
    if model.startswith('gemini'):
        # <FIRST_FRAME>, an explicit single shot, bans inside the prompt, explicit sound with no music or voiceover.
        head=['<FIRST_FRAME> '+role,'Single continuous shot, no scene cuts. '+shot,hero]
    elif model.startswith('kling'):
        # First sentence starts the hero action at once; the start frame is not described again.
        head=[hero,'Close shot from the first frame, '+shot,role]
    else:
        head=['SHOOTING SCRIPT. '+role,shot,hero] if model.startswith('seedance') else [role,shot,hero]
    return head+([seen] if seen else [])+[timeline]+rest


def emotion_body(model,s,duration,ratio,camera,invariants,sound,constraints):
    """Lesson 6: the emotion is the hook from the first frame; then its visible consequence, the final point and a short hold.
    Spans come from the locked card; the speech branch quotes the exact bank lines, the no-speech branch forbids any words."""
    spans=s.get('spans') or []
    if [r.get('role') for r in spans]!=['hook','consequence','final','hold'] or spans[0]['start']!=0 or spans[0]['end']>2 or spans[-1]['end']!=duration:
        raise ValueError('emotion script needs hook (0..2 s) -> consequence -> final -> hold spans ending at the clip length')
    if not all(c.startswith('Do not ') for c in constraints) or len(constraints)<3:raise ValueError('emotion script needs 3..5 full Do not sentences')
    if s.get('speech')=='speech' and not s.get('lines'):raise ValueError('speech branch needs its bank lines')
    if s.get('speech')=='none' and s.get('lines'):raise ValueError('no-speech branch carries no lines')
    sentence=lambda text:text[0].upper()+text[1:].rstrip('.')+'.'
    role='The supplied image is the exact first frame: continue it, never restage or redraw it.'
    shot=f'{duration:g} seconds, vertical {ratio}, one continuous handheld phone shot, no cuts.'
    hero='Emotional hook, visible from the very first frame: '+s['action'].rstrip('.')+'.'
    timeline='\n'.join(f'[{r["start"]:g}-{r["end"]:g}s] '+('Final hold, nothing new happens: ' if r['role']=='hold' else '')+sentence(r['action']) for r in spans)
    if s.get('perspective')=='first_person':who='The hero holds the phone and '+('speaks to the lens.' if s.get('speech')=='speech' else 'glances into the lens without a word.')
    else:who='Filmed by an observer; the hero never addresses the lens'+(' and only the observer speaks.' if s.get('speech')=='speech' else ' and nobody speaks.')
    rest=[who,'Keep unchanged from the first frame: '+', '.join(x.rstrip('.') for x in invariants)+'.','Camera: '+CAMERAS[camera]+'.',
          'Unpolished, accidental-looking phone footage: natural light, real skin, no advertising polish.','Sound: '+sound.rstrip('.')+'.',
          ' '.join(c.rstrip('.')+'.' for c in constraints)]
    if model.startswith('gemini'):head=['<FIRST_FRAME> '+role,'Single continuous shot, no scene cuts. '+shot,hero]
    elif model.startswith('kling'):head=[hero,shot,role]
    else:head=['SHOOTING SCRIPT. '+role,shot,hero] if model.startswith('seedance') else [role,shot,hero]
    return head+[timeline]+rest


def build(model,spec,media=None):
    from lesson_models import catalog
    entry=catalog().get(model)
    if not entry or entry['kind']!='video':raise ValueError('video model must be from Higgsfield catalog')
    s=deepcopy(spec);duration=s.get('duration',6);camera=s.get('camera','locked');mode=s.get('mode','i2v')
    if type(duration) not in (int,float) or not math.isfinite(duration) or not 3<=duration<=15:raise ValueError('duration 3..15; API schema must also accept it')
    if not isinstance(camera,str) or camera not in CAMERAS or mode not in ('i2v','multishot','t2v'):raise ValueError('choose one camera and a known mode')
    constraints=s.get('constraints',['no text morphing','no duplicate tools','no flicker'])
    if not isinstance(constraints,list) or not 2<=len(constraints)<=5 or any(not isinstance(x,str) or not x.strip() for x in constraints):raise ValueError('2..5 strong constraints required')
    if not isinstance(s.get('action'),str) or not s['action'].strip():raise ValueError('hero action required')
    beats=s.get('beats',[])
    if not isinstance(beats,list) or not 2<=len(beats)<=5 or any(not isinstance(b,str) or not b for b in beats):raise ValueError('2..5 causal beats required')
    invariants=s.get('invariants',[])
    if not 3<=len(invariants)<=6 or any(not isinstance(x,str) or not x for x in invariants):raise ValueError('3..6 observable invariants required')
    refs=s.get('references',[]);seen=set()
    for r in refs:
        if set(r)!={'id','role'} or not isinstance(r['id'],str) or r['id'] in seen or r['role'] not in ROLES:raise ValueError('one explicit role per unique reference')
        seen.add(r['id'])
    ratio=s.get('ratio','9:16')
    if ratio not in ('9:16','16:9','1:1','4:5'):raise ValueError('unknown aspect ratio')
    sound=s.get('sound','No generated audio requested; add cleared sound locally.')
    if not isinstance(sound,str) or not sound:raise ValueError('explicit audio direction required')
    shots=['wide','medium','close','reaction','final'] if mode=='multishot' else ['single continuous shot']
    end=round(duration-.6,6)
    times=[round(end*i/len(beats),6) for i in range(len(beats))]
    spans=[dict(start=t,end=times[i+1] if i+1<len(times) else end,action=beat) for i,(t,beat) in enumerate(zip(times,beats))]
    spans.append(dict(start=end,end=duration,action='hold final payoff'))
    timeline=' → '.join(f'[{r["start"]:g}s] {r["action"]}' for r in spans)+f' until [{duration:g}s].'
    directions=[]
    if mode=='multishot':
        purposes=['Establish the entire subject and its space before contact',
                  'Show the actuator approaching the contact point',
                  'Resolve the visible contact and material response',
                  'Show the consequence on the same subject, maintaining continuity',
                  f'Reach the end state at {end:g}s; hold until {duration:g}s']
        boundaries=[round(end*i/5,6) for i in range(6)]
        for i,(shot,purpose) in enumerate(zip(shots,purposes)):
            directions.append(dict(shot=shot,start=boundaries[i],end=duration if i==4 else boundaries[i+1],
                prompt=f'{shot.upper()}: {purpose}. Action continuity: {s["action"]}. Camera: {CAMERAS[camera]}.'))
    physical=s.get('script') in ('physical_v2','emotion_v1','kling_v3')
    if physical and mode!='i2v':raise ValueError('physical script is image-to-video')
    opening='Immediately start '+s['action']+'.'
    if model.startswith('seedance'):opening='SHOOTING SCRIPT. '+opening
    if model.startswith('gemini'):opening='<FIRST_FRAME> The supplied image is the exact first frame. '+opening
    body=[opening,f'{duration:g} seconds, {ratio}. '+('wide → medium → close → reaction → final.' if mode=='multishot' else 'single continuous shot, no scene cuts.'),
          ('The input frame already establishes appearance; describe only motion delta. It is the exact start frame.' if mode=='i2v' else 'Each shot continues the same causal action.'),
          'Reference roles: '+('; '.join(r['id']+' supplies only '+r['role'] for r in refs) or 'none supplied')+'.',
          'Selective lock: '+', '.join(invariants)+'. The deforming zone may move; do not freeze it.',
          timeline,'Camera: '+CAMERAS[camera]+'.',
          'Material response follows visible contact, force direction, inertia and gravity. Continuous material cannot teleport or pass through itself.',
          'Keep lighting, color and background continuous. Sound: '+sound,
          ' '.join('Do not '+x.removeprefix('no ').rstrip('.')+'.' for x in constraints)]
    # The original negative strings make the preflight inspectable, without a second negative API field.
    body.append('Constraints: '+ '; '.join(constraints)+'.')
    if media:
        body.append('Bound API media fields: '+ '; '.join(name+' = '+row['field'] for name,row in media_bindings(media).items())+'.')
    body.extend(f'[{r["start"]:g}–{r["end"]:g}s] '+r['prompt'] for r in directions)
    if s.get('script')=='physical_v2':body=physical_body(model,s,duration,ratio,camera,invariants,spans,sound,constraints)
    elif s.get('script')=='emotion_v1':body=emotion_body(model,s,duration,ratio,camera,invariants,sound,constraints)
    elif s.get('script')=='kling_v3':
        from kling_route import request as kling_request
        card=s.get('kling_card') or {}
        if card.get('model')!=model:raise ValueError('Kling script belongs to another model')
        from emotion_hook import verify_card
        verify_card(card)
        req=kling_request(card,model,card.get('shots','single'),s.get('kling_elements') or ())
        if req['problems']:raise ValueError('Kling guide self-check: '+'; '.join(req['problems']))
        body=req['prompt'].split('\n')
    checks={}
    frame=s.get('verified_frame',{})
    inherited=(mode=='i2v' and len(str(frame.get('sha256','')))==64 and frame.get('review')=='PASS'
               and bool(frame.get('evidence')) and bool(refs))
    for field in ('subject','scene','style','framing','lighting'):
        value=s.get(field)
        if not value and inherited:value=frame.get(field)
        ok=isinstance(value,str) and bool(value.strip())
        checks[field]=dict(ok=ok,required=True,source='explicit' if s.get(field) else 'verified_frame' if ok else 'missing')
        # STEP 8: an I2V prompt does not retell what the first frame already shows.
        if ok and not physical:body.append(field.upper()+': '+value)
    checks['timeline']=dict(ok=all(r['end']>r['start'] for r in spans) and all(a['end']==b['start'] for a,b in zip(spans,spans[1:])),required=True)
    checks['invariants']=dict(ok=all(x.strip().lower() not in ('one','two','three','x','foo','bar') for x in invariants),required=True)
    checks.update(reference_checks(s,media))
    checks['camera']=dict(ok=True,required=True)
    checks['constraints']=dict(ok=True,required=True)
    checks['audio']=dict(ok=True,required=True)
    return dict(model=model,prompt='\n'.join(body),shot_list=shots,shots=directions,timeline=spans,spec=s,
                preflight=dict(ok=all(v['ok'] for v in checks.values()),results=checks,checks=['one camera','causal timeline','one role per reference','2–5 constraints','explicit audio','motion delta'],
                               api_schema='must be checked by Higgsfield executor; duration, tags and audio support not assumed'))
