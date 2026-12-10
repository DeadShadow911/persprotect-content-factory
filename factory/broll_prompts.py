"""Four distinct offline compilers. Model-native previews are not wire contracts."""
from copy import deepcopy
import json
import re

from broll import preset
from broll_plan import verify, capacity, camera
from broll_refs import bindings
import broll_constraints as constraints


def english(text, verbatim=()):
    masked = text
    for line in verbatim:
        masked = masked.replace(line, '')
    if re.search('[А-Яа-яЁё]', masked):
        raise ValueError('Russian commentary inside an English prompt')
    return text


def text_surfaces(prompt, allowed=()):
    from lesson_models import visible_strings
    if any(text not in allowed for text in visible_strings(prompt)):
        raise ValueError('unapproved text directive inside the compiled prompt')
    return prompt


def descriptors(plan, shot):
    return '; '.join(e['descriptor'] for e in plan['continuity']['entities'] if shot['id'] in e['shots'] and not e['id'].startswith('PRODUCT'))


def compile_images(plan, negative_field=True):
    verify(plan, allow_preview=True)
    v = plan['continuity']['visual']
    rows = []
    for s in plan['shots']:
        def render(state):
            b=plan['brief']
            has_hand = re.search(r'\b(?:hand|hands|finger|fingers)\b', ' '.join(str(s[k]) for k in ('initial','action','end','framing','contact')), re.I)
            spatial = (f"Keep the {s['prop_hand']} hand and {s['direction']} screen direction. " if has_hand else
                       f"Keep the {s['direction']} screen direction. ")
            clean = ('One stable front-facing '+b['text_surface']+' with exactly '+json.dumps(b['visible_text'][0],ensure_ascii=False)+'. No other lettering.'
                     if b['visible_text'] else 'Unmarked surfaces, unreadable phone screen, empty upper wall; lips closed.')
            texture = (' Controlled soft light and precise matte surface detail.' if 'premium' in s['tags'] else
                       ' Available-light phone capture with subtle sensor grain.' if 'UGC' in s['tags'] else '')
            prompt = english(f"A {v['style']} photograph. {descriptors(plan,s)}. {state}. {v['geometry']}, {v['time']}. "
                           f"{s['framing']}; {v['lens']}. {v['light']}, {v['palette']}. {v['realism']}; {', '.join(v['textures'])}. "
                           f"{spatial}{clean}{texture}", b['visible_text'])
            required = constraints.required_for(s, b['constraints'])
            if required:
                prompt += ' Required objects remain visible: '+', '.join(required)+'.'
            if b['must_avoid'] != constraints.DEFAULT_AVOID:
                prompt += ' '+constraints.negative(b['constraints'])
            return text_surfaces(prompt,b['visible_text'])
        negatives = constraints.negative(plan['brief']['constraints']) if plan['brief']['must_avoid'] != constraints.DEFAULT_AVOID else ''
        rows.append(dict(id=s['id'], purpose='start frame', prompt=render(s['initial']), end_prompt=render(s['end']), negative_additions=negatives or 'N/A'))
    return dict(shots=rows, global_negatives=preset()['global_negatives'] if negative_field else '',
                negative_field=negative_field, positive_constraints='Unmarked surfaces, natural hands, physically correct geometry.')


def timeline(shot):
    seq = deepcopy(shot.get('sequence') or [dict(start=0, duration=shot['duration'], action=shot['action'],
                      initial=shot['initial'], end=shot['end'], camera=shot['camera'], information='single observable action')])
    current = 0
    seen = set()
    for s in seq:
        if type(s.get('start')) not in (int,float) or s['start'] != current or s['duration'] <= 0 or not s.get('information') or s['information'] in seen:
            raise ValueError('contiguous increasing timestamps and new information required at every cut')
        if any(not s.get(k) for k in ('action','initial','end','camera')):
            raise ValueError('each sequence shot requires a full physical path and camera')
        if 'framing' in s and (not isinstance(s['framing'],str) or not s['framing'].strip()):
            raise ValueError('each supplied sequence framing must be nonempty')
        seen.add(s['information'])
        current += s['duration']
        if s['camera'] not in preset()['cameras'].values() and not (len(seq)==1 and s['camera']==shot['camera']):
            raise ValueError('one known coherent camera per sequence shot')
    if current != shot['duration']:
        raise ValueError('shot durations must equal generation duration')
    if seq[0]['initial'] != shot['initial'] or seq[-1]['end'] != shot['end']:
        raise ValueError('sequence boundaries differ from the selected physical path')
    if any(right['initial'] != left['end'] for left,right in zip(seq,seq[1:])):
        raise ValueError('sequence cuts reset the physical state; supply a continuous path')
    capacity(shot['duration'], shot['beat_count'], len(seq))
    return seq


def sound(shot, model, refs=()):
    a = shot['audio']
    if not a['native']:
        return ('Silent picture only. No generated audio, speech or music.' if shot.get('face_free') else
                'Silent picture only. No generated audio, speech or music; visible lips remain completely closed.')
    lines = []
    speaker_ids = {name:i+1 for i,name in enumerate(dict.fromkeys(d['speaker'] for d in a['dialogue']))}
    for d in a['dialogue']:
        index = speaker_ids[d['speaker']]
        if model == 'minimax_h3':
            lines.append(f"{d['speaker']} ({'S'+str(index)}) says: <d>[{d['language']}] {d['text']}</d>")
        else:
            lines.append(f"{d['speaker']} ({d['language']}, {d['accent']}, {d['delivery']}): \"{d['text']}\"")
    for layer in ('ambience','foley','human_sounds','music'):
        for event in a[layer]:
            if set(event) != {'source','event','at'} or not 0 <= event['at'] <= shot['duration']:
                raise ValueError('audio event requires source, event and valid synchronization time')
            lines.append(f"{layer}: {event['source']}, {event['event']} at {event['at']:g}s.")
    if a['voiceover'] or not a['dialogue']:
        lines.append('Visible lips remain completely closed.')
    lines.append('No additional speech.' if a['dialogue'] else 'No speech or voiceover.')
    if not a['music']:
        lines.append('No music.')
    return ' '.join(lines)


def h3(shot, seq, refs, audio, keep, look, mode, edit=None, interface_tasks=None):
    task = {'T2V':'T2VA','I2V':'I2VA','FL2V':'FL2VA','L2V':'L2VA','R2V':'FULL-REFERENCE','edit':'FULL-REFERENCE','continuation':'FULL-REFERENCE'}[mode]
    if interface_tasks is not None and task not in interface_tasks:
        raise ValueError('H3 interface does not expose the requested task')
    picture = [r for r in refs if r['kind']=='image']
    if refs and ((task=='I2VA' and len(picture)!=1) or (task=='FL2VA' and len(picture)!=2) or (task=='L2VA' and len(picture)!=1) or task=='T2VA'):
        raise ValueError('H3 inputs do not match task')
    required_fields={'I2VA':['start_image'],'FL2VA':['start_image','end_image'],'L2VA':['end_image']}.get(task)
    if refs and required_fields and [r.get('field') for r in picture] != required_fields:
        raise ValueError('H3 frame roles/order differ from the selected task')
    last = len(seq)
    t = f"{shot['duration']:.2f}"
    prefix = ''
    if task=='I2VA':
        prefix='For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced. '
    elif task=='FL2VA':
        prefix=f'How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; Picture 2 (from Shot {last}) aligns with the {t}-second mark of the target video. '
    elif task=='L2VA':
        prefix=f'How the reference pictures align with the target video — <Picture 1> (from [Shot {last}]) aligns with the {t}-second mark of the target video. '
    parts=[]
    for i,s in enumerate(seq,1):
        seconds=s['start']
        timestamp=f'{int(seconds)//60:02d}:{seconds%60:06.3f}'
        start=f'[Shot {i}] '+(f'At {timestamp}, the camera cuts to ' if i>1 else '')
        parts.append(start+s['initial']+'. '+s['action']+'. '+s['camera']+'. End with '+s['end']+'.')
    detailed=prefix+'Preserve '+keep+'. '+' '.join(parts)+' '+look+' '+audio
    music='N/A' if not shot['audio']['music'] else '; '.join(f"{e['source']}: {e['event']} at {e['at']:g}s" for e in shot['audio']['music'])
    if task!='FULL-REFERENCE':
        return task, dict(integrated_multimodal_description=detailed, overall_soundscape=audio, non_diegetic_music=music)
    retention=[]
    for r in refs:
        allowed = ('fully_copy','partially_copy','reference','weak_reference') if r['kind']=='audio' else ('fully_preserved','partially_preserved','attribute_transfer','weak_reference')
        marker=r.get('retention', allowed[1])
        if marker not in allowed:
            raise ValueError('H3 visible/audio retention markers cannot be mixed')
        retention.append(f"{r['label']}: {marker}; preserve {', '.join(r['preserve'])}; ignore {', '.join(r['ignore'])}.")
    subjects=' '.join(r['label']+' defines '+r['role']+'.' for r in refs) or 'No reference assets supplied; awaiting inputs.'
    summary='Reference generation with explicit trait inheritance.'
    if mode=='edit':
        if not any(r['kind']=='video' and r['label']=='<Video 1>' and r['role']=='edit source' for r in refs):
            raise ValueError('direct edit requires <Video 1> as edit source')
        subjects+=" <Video 1> is the source video for the target video edit."
        summary='The target video is an edited version of <Video 1>. '+edit['operation']
    elif mode=='continuation':
        summary='Video continuation. Source ending state: '+edit['ending_state']+'. Continue motion, lighting, screen direction and sound without resetting the scene.'
    return task, dict(subject_definitions=subjects, summary=summary, retention_analysis=' '.join(retention) or 'N/A',
                      detailed_description=detailed, overall_soundscape=audio, non_diegetic_music=music)


def compile_video(plan, shot_id, references=(), labels=None, interface_tasks=None, separate_fields=False):
    verify(plan, allow_preview=True)
    s = next(s for s in plan['shots'] if s['id']==shot_id)
    model, mode = plan['routing']['model'], s['mode']
    references = references or [r for r in plan['brief']['references'] if isinstance(r,dict) and shot_id in r.get('shots',[])]
    refs = bindings(references, model, mode, labels)
    conflicts = constraints.reference_conflicts(refs,plan['brief']['constraints'])
    if conflicts:
        raise ValueError('Ограничение must_avoid несовместимо с описаниями референсов: '+', '.join(conflicts))
    if mode=='T2V' and refs:
        raise ValueError('explicit T2V must not have reference files')
    if any(shot_id not in r['shots'] for r in refs):
        raise ValueError('irrelevant reference attached to shot')
    seq = timeline(s)
    keep = descriptors(plan,s)
    v = plan['continuity']['visual']
    look = f"{v['light']}, {v['palette']}; {v['lens']}; {v['realism']}."
    audio = sound(s,model,refs)
    exclusions = 'No lettering, logos, watermarks, extra people or extra objects. Keep the screen unreadable.'
    if plan['brief']['visible_text']:
        exclusions = 'Only this exact line on one stable front-facing surface: '+json.dumps(plan['brief']['visible_text'][0],ensure_ascii=False)+'. No other lettering.'
    if plan['brief']['must_avoid'] != constraints.DEFAULT_AVOID:
        exclusions += ' '+constraints.negative(plan['brief']['constraints'])
    required = constraints.required_for(s,plan['brief']['constraints'])
    if required:
        exclusions += ' Keep required objects visible and unchanged: '+', '.join(required)+'.'
    roles=' '.join(f"{r['label']}: {r['role']}; preserve {', '.join(r['preserve'])}; ignore {', '.join(r['ignore'])}." for r in refs)
    for r in refs:
        if r['role']=='storyboard' and not {'scale','placement','camera','order'} <= set(r.get('storyboard',{})):
            raise ValueError('storyboard must specify scale, placement, camera and shot order')
        if r['role']=='storyboard':
            roles += ' Storyboard inheritance: '+'; '.join(k+': '+str(v) for k,v in r['storyboard'].items())+'.'
    hold=f"Start with {s['handles'][0]:g}s of stable material and end with {s['handles'][1]:g}s of stable material."
    single=len(seq)==1
    metadata=dict(model=model, mode=mode, duration=s['duration'], ratio=s['ratio'], native_audio=s['audio']['mode'], references=refs)
    fields={}
    if model=='minimax_h3':
        task,fields=h3(s,seq,refs,audio,keep,look,mode,plan['brief'].get('edit'),interface_tasks)
        metadata['task']=task
        prompt='\n\n'.join(k+': '+value for k,value in fields.items())
    elif model.startswith('kling') and mode in ('I2V','FL2V'):
        # The image already defines appearance and framing (Kling guide §3).
        preserve = 'Preserve the approved frame composition, object identity, materials, lighting and free zone; keep the unreadable screen unchanged.'
        motion = ' '.join((f"{x['start']:g}–{x['start']+x['duration']:g}s: " if not single else '')+
                          f"{x['action']}. {x['camera']}." for x in seq)
        ending = ('End at End Frame without resetting the physical path.' if mode=='FL2V' else
                  'End with all motion settled; hold the result of the action.')
        prompt = (f"Use Start Frame as the first frame. {preserve} {motion} {ending} {hold} {audio} "+
                  ('Keep one continuous shot with no cuts. ' if single else '')+exclusions)
    elif model.startswith('kling') and not single:
        bodies=[dict(prompt=f"{x['initial']}. {x['action']}. {x['camera']}. {x['end']}.",duration=x['duration']) for x in seq]
        fields=dict(global_continuity=keep, shots=bodies, audio=audio, hard_constraints=exclusions)
        prompt=('GLOBAL CONTINUITY: '+keep+'\n\n'+'\n'.join(f"Shot {i+1} — {x['duration']:g}s: {x['prompt']}" for i,x in enumerate(bodies))+'\n\nAUDIO: '+audio+'\nHARD CONSTRAINTS: '+exclusions)
        if separate_fields:
            metadata['ui_fields']=bodies  # body only, never wrapper duplication; preview only
    elif model=='seedance_2_0':
        source=''
        if mode=='continuation':
            edit=plan['brief']['edit']
            if not any(r['role']=='continuation source' and r['kind']=='video' for r in refs):
                raise ValueError('continuation source video is required')
            source='Source ending state: '+edit['ending_state']+'. Continue its motion, lighting, screen direction and sound bed without resetting the scene. '
        fields=dict(REFERENCE_ROLES=roles or 'No supplied references; awaiting approved frame unless T2V.',
                    TARGET=f"{s['duration']}s {s['ratio']}, "+('one continuous shot with no cuts' if single else 'motivated multi-shot sequence'),
                    GLOBAL_CONTINUITY=keep, TIMELINE_SHOTS=source+' '.join(f"{x['start']:g}–{x['start']+x['duration']:g}s: {x['initial']}; {x.get('framing',s['framing'])}; {x['action']}; camera: {x['camera']}; {x['end']}." for x in seq),
                    CAMERA=(s['camera'] if single else 'Use the camera assigned to each timeline segment')+'; '+s['framing']+'; '+look,
                    AUDIO=audio, END_STATE=s['end']+'. '+hold, HARD_CONSTRAINTS=exclusions)
        prompt='\n'.join(k.replace('_',' / ' if k=='TIMELINE_SHOTS' else ' ')+': '+v for k,v in fields.items())
    elif model.startswith('kling'):
        prompt=f"{s['ratio']} photoreal video, {s['duration']} seconds, one continuous shot with no cuts. {roles} Preserve {keep}. Opening: {s['initial']}; {s['framing']}. {s['action']}. {s['camera']}. End with {s['end']}. {hold} {look} {audio} {exclusions}"
    else:
        prompt=f"{s['ratio']} photoreal video, {s['duration']} seconds. {keep}. {s['initial']}. {s['action']}. {v['geometry']}. {s['framing']}; {v['lens']}. {s['camera']}. {look} {s['end']}. {hold} {audio} {exclusions}"
        if single:
            prompt+=' Single continuous shot, no cuts.'
    english(prompt, [d['text'] for d in s['audio']['dialogue']]+plan['brief']['visible_text'])
    text_surfaces(prompt, [d['text'] for d in s['audio']['dialogue']]+plan['brief']['visible_text'])
    media={}
    for r in refs:
        field=r.get('field') or {'image':'image_references','video':'video_references','audio':'audio_references'}[r['kind']]
        media.setdefault(field,[]).append(r['file'])
    params=dict(duration=s['duration'],aspect_ratio=s['ratio'])
    if model.startswith('kling'):
        params.update(mode='std', sound='on' if s['audio']['native'] else 'off')
    elif model=='seedance_2_0':
        params.update(mode='std', resolution='720p', generate_audio=s['audio']['native'])
    preview=plan['routing']['preview_only'] or not single or bool(labels) or (mode!='T2V' and not refs)
    if mode in ('I2V','FL2V') and not media.get('start_image') or mode=='FL2V' and not media.get('end_image'):
        preview=True
    return dict(metadata, prompt=prompt, fields=fields, params=params, media=media, preview_only=preview,
                hard_constraints=exclusions, edit_note_ru='Сохранить устойчивые границы; цикл требует отдельной проверки.')
