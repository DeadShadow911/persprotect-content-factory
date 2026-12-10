"""Voice direction uses the captured Higgsfield schema; room processing is local."""
from pathlib import Path
import json
import math
from core import read_json,write_json
from lesson_models import digest,sha
HERE=Path(__file__).resolve().parent
ROOMS={'small_room':'aecho=0.8:0.6:25:0.15','kitchen':'aecho=0.8:0.7:45|70:0.2|0.1',
       'car':'lowpass=f=5000,aecho=0.8:0.5:12:0.08','phone_call':'highpass=f=300,lowpass=f=3400'}


def audio_filter(room,denoise=False):
    if room not in ROOMS or type(denoise) is not bool:raise ValueError('choose small_room/kitchen/car/phone_call and boolean denoise')
    return ('highpass=f=80,afftdn=nf=-25,' if denoise else '')+ROOMS[room]


def enhance_delivery(script):
    """Lesson Enhance: emotion/sound annotations, separate from immutable spoken words.

    Qwen accepts instruction, not ElevenLabs bracket syntax in prompt. Send the
    performance score via its captured instruction field; never pronounce tags.
    """
    from lesson_speech import speech_lines
    lines=speech_lines(script)
    cues=['curious','reflective','reassuring','measured','warm']
    annotations=[dict(line=i,emotion=cues[min(i,len(cues)-1)],sound='soft breath' if i==0 else 'short pause') for i in range(len(lines))]
    annotated='\n'.join('['+a['emotion']+'] ['+a['sound']+'] '+lines[a['line']] for a in annotations)
    instruction='Performance score (directions only, never spoken): '+ '; '.join('line '+str(a['line']+1)+': '+a['emotion']+', '+a['sound'] for a in annotations)+'. Speak only the exact prompt words.'
    return dict(annotations=annotations,annotated_text=annotated,instruction=instruction,spoken_sha256=digest(lines),source='urok-2/lesson.md:326')


def voice_plan(spec,out,state):
    from lesson_avatar import stage
    from lesson_models import plan
    script=spec['script']
    # Reuse the existing hash-bound human script approval validation.
    approved=stage(script,'dubbing',{'video':'validation-only'})
    model=spec.get('model','qwen_audio_tts')
    if model not in ('qwen_audio_tts','seed_audio'):raise ValueError('create_voice is a human MCP widget, not a headless route')
    params=dict(spec.get('params',{}));voice_type=params.get('voice_type');voice_id=params.get('voice_id')
    if voice_type not in ('preset','element') or not isinstance(voice_id,str) or not voice_id.strip():raise ValueError('ready voice_id and preset|element required')
    facts=read_json(HERE/'HIGGSFIELD-FACTS-2026-10-08.json')['L2.13_voice']
    allowed=facts[model]['params']
    if set(params)-set(allowed):raise ValueError('unsupported voice parameter')
    if model=='qwen_audio_tts':
        if not isinstance(params.get('instruction'),str) or not params['instruction'].strip():raise ValueError('voice design needs emotion/style/tempo instruction')
        if params.get('language','en') not in allowed['language'].split('|'):raise ValueError('unsupported language')
        limits={'seed':(0,65535),'batch_size':(1,4),'speech_rate':(.5,2),'pitch_rate':(.5,2),'volume':(0,100),'sample_rate':(8000,48000)}
    else:limits={'speech_rate':(-50,100),'loudness_rate':(-50,100),'pitch_rate':(-12,12),'sample_rate':(8000,48000)}
    for k,(lo,hi) in limits.items():
        if k in params and (type(params[k]) not in (int,float) or not math.isfinite(params[k]) or not lo<=params[k]<=hi):raise ValueError('invalid '+k)
    for k in ('seed','batch_size','sample_rate'):
        if k in params and type(params[k]) is not int:raise ValueError(k+' must be integer')
    if params.get('format','mp3') not in ('wav','mp3','pcm','ogg_opus'):raise ValueError('unsupported audio format')
    if type(spec.get('enhance',False)) is not bool:raise ValueError('enhance must be boolean')
    delivery=enhance_delivery(script) if spec.get('enhance') else None
    if delivery:
        if model!='qwen_audio_tts':raise ValueError('Enhance delivery requires captured instruction support (qwen_audio_tts)')
        params['instruction']+=' '+delivery['instruction']
    media={}
    if model=='seed_audio':
        reference=spec.get('audio_reference')
        if not reference:raise ValueError('voice clone requires authorized local reference')
        media={'audio_references':[reference]}
    speech=script['lines']+[script['ctas'][script['selected_cta']]]
    copy=dict(story=' '.join(script['lines']),cta=script['ctas'][script['selected_cta']])
    request=dict(model=model,prompt='\n'.join(speech),params=params,media=media,recipe='voice_design',speech_script=script,
                 voice_reference_approval=spec.get('voice_reference_approval'),request_review=spec.get('request_review'),copy_approval=dict(copy=copy,sha256=digest(copy),evidence=script['approval_evidence'],reviewer='max'))
    result=plan(request,out,state)
    result['voice_workflow']=dict(voice_id=voice_id,voice_type=voice_type,instruction=params.get('instruction'),
      create_voice='MCP-only human recording/upload widget; ready element accepted',room=spec.get('room','small_room'),
      local_filter=audio_filter(spec.get('room','small_room'),spec.get('denoise',False)),enhance=spec.get('enhance',False),delivery=delivery,denoise=spec.get('denoise',False),automatic_spend=False)
    write_json(Path(result['path']).parent/'voice-workflow.json',result)
    return result


def room_audio(source,dest,room,denoise=False):
    from creative_control.tixu_zoom import run,tool,probe
    source,dest=Path(source),Path(dest)
    if source.resolve()==dest.resolve() or dest.exists():raise ValueError('use a new audio output')
    before=sha(source);filter_=audio_filter(room,denoise)
    dest.parent.mkdir(parents=True,exist_ok=True)
    command=[tool('ffmpeg'),'-v','error','-i',str(source),'-vn','-af',filter_,'-ar','48000','-c:a','pcm_s16le',str(dest)]
    run(command);info=probe(dest)
    if sha(source)!=before or not any(s.get('codec_type')=='audio' for s in info.get('streams',[])):raise ValueError('audio processing verification failed')
    result=dict(source_sha256=before,output_sha256=sha(dest),filter=filter_,room=room,denoise=denoise,command=command,probe=info,verdict='pending')
    write_json(dest.with_suffix('.json'),result);return result


def cmd(a):
    try:
        result=voice_plan(read_json(a.file),a.out,a.state) if a.action=='plan' else room_audio(a.source,a.dest,a.room,a.denoise)
        print(json.dumps(result,ensure_ascii=False,indent=2));return 0
    except (ValueError,KeyError,OSError) as exc:print(str(exc));return 3


def register(sp,common):
    p=sp.add_parser('voice-design',help='captured voice schema and local acoustics');sub=p.add_subparsers(dest='action',required=True)
    p=sub.add_parser('plan',help='approved speech with ready voice ID and descriptive delivery');common(p);p.add_argument('--file',required=True,help='voice specification JSON');p.set_defaults(fn=cmd)
    p=sub.add_parser('room',help='deterministic local room acoustics and optional denoise');p.set_defaults(fn=cmd)
    p.add_argument('--source',required=True,help='local speech audio');p.add_argument('--dest',required=True,help='new WAV path');p.add_argument('--room',required=True,choices=list(ROOMS),help='fixed acoustic profile');p.add_argument('--denoise',action='store_true',help='local highpass and denoise before room effect; not emotional Enhance')
