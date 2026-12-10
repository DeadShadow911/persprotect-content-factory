"""Local post-production. External voice/stems/dubbing are imported, never called."""
from array import array
from copy import deepcopy
import math
import re
import subprocess
import sys
import wave
from core import read_json, write_json
from lesson_models import digest, sha
from ugc_refs import local_path


def tokens(text):
    from ugc_timing import WORD
    return [s.casefold() for s in WORD.findall(text)]


def ffmpeg(args):
    result=subprocess.run(['ffmpeg','-v','error','-y',*map(str,args)],capture_output=True,text=True,encoding='utf-8',errors='replace')
    if result.returncode: raise ValueError('local ffmpeg failed: '+result.stderr[-600:])


def pcm(path, scratch):
    path=local_path(path); scratch=local_path(scratch)
    # Normalize all files with one deterministic decoder; uncompressed PCM16 mono
    # WAVs are read directly, enabling sample-level offline tests with stdlib.
    if path.suffix.lower()=='.wav':
        with wave.open(str(path),'rb') as w:
            if w.getsampwidth()==2 and w.getnchannels()==1 and w.getcomptype()=='NONE':
                rate=w.getframerate(); raw=w.readframes(w.getnframes())
                values=array('h',raw)
                if sys.byteorder!='little': values.byteswap()
                if not values: raise ValueError('empty audio')
                return rate,values
    scratch.mkdir(parents=True,exist_ok=True)
    target=scratch/(sha(path)+'-pcm.wav')
    ffmpeg(['-i',path,'-vn','-ar','16000','-ac','1','-c:a','pcm_s16le',target])
    return pcm(target,scratch)


def timed_words(record, file, script, duration):
    if record.get('sha256')!=sha(local_path(file)) or not record.get('model') or not isinstance(record.get('words'),list):
        raise ValueError('actual final-audio ASR with SHA and model required')
    words=record['words']; previous=0
    for w in words:
        s,e=w.get('s'),w.get('e')
        if (any(type(x) not in (float,int) or not math.isfinite(x) for x in (s,e)) or not previous<=s<e<=duration
                or not isinstance(w.get('w'),str) or not tokens(w['w'])):
            raise ValueError('invalid ASR word times')
        previous=e
    if tokens(' '.join(w['w'] for w in words))!=tokens(script): raise ValueError('ASR words differ from approved script')
    return words


def decision(value, file, **required):
    if (value.get('reviewer')!='max' or value.get('sha256')!=sha(local_path(file)) or not value.get('evidence')
            or any(value.get(k)!=v for k,v in required.items())):
        raise ValueError('Max decision for these exact bytes required')


def begin(assembly, out):
    import ugc_assemble as A
    if not assembly.get('rendered') or sha(local_path(assembly['video']))!=assembly.get('sha256'):
        raise ValueError('render the verified UGC assembly first')
    # Repeat source clip, request and QA checks, not only the assembly filename.
    checked=A.assemble(assembly['production'],assembly['inputs'],assembly['model'],local_path(out),render=False)
    import vif_edit as E
    info=E.probe(local_path(assembly['video']))
    if not info.get('video') or not info.get('audio') or abs(info['duration']-checked['duration'])>.05:
        raise ValueError('assembly media differs from verified timeline')
    rows=[r for r in assembly['production']['clips'] if r['model']==assembly['model'] and not r['broll']]
    offset=0; segments=[]
    for r in rows:
        segments.append(dict(id=r['id'],start=offset,end=offset+r['duration'],text=r['speech'],delivery=r['delivery'],role=r['request']['ugc_contract']['card']['parts'][r['source_part']-1]['role']))
        offset+=r['duration']
    result=dict(version=1,video=str(local_path(assembly['video'])),sha256=assembly['sha256'],duration=checked['duration'],
                script=''.join(r['speech'] for r in rows),segments=segments,stage='assembled',music_added=False,
                copy_approval=assembly['production']['card']['speech'].get('copy_approval'),
                source_assembly=assembly,history=[],status='partial',reason='External processing and actual voice/lip-sync quality require human review.')
    return seal(result)


def seal(s):
    s=deepcopy(s); s.pop('session_sha256',None); s['session_sha256']=digest(s)
    return s


def verify(s):
    if s.get('session_sha256')!=digest({k:v for k,v in s.items() if k!='session_sha256'}): raise ValueError('post session changed')
    if sha(local_path(s['video']))!=s['sha256']: raise ValueError('post video SHA changed')
    for entry in s['history']:
        for f in entry.get('files',[]):
            if sha(local_path(f['path']))!=f['sha256']: raise ValueError('post-production input changed')
    return s


def _files(*paths):
    return [dict(path=str(local_path(p)),sha256=sha(local_path(p))) for p in paths]


def validate_voice(source, voice, source_asr, voice_asr, script, scratch):
    sr,original=pcm(source,scratch); vr,converted=pcm(voice,scratch)
    duration=len(original)/sr
    if abs(len(converted)/vr-duration)>.05: raise ValueError('converted voice duration differs from source')
    before=timed_words(source_asr,source,script,duration); after=timed_words(voice_asr,voice,script,duration)
    if len(before)!=len(after) or any(abs(a[k]-b[k])>.12 for a,b in zip(before,after) for k in ('s','e')):
        raise ValueError('speech windows shifted; lip-sync timing cannot be preserved')
    return dict(duration=duration,words=after,source_sha256=sha(source),voice_sha256=sha(voice),timing_tolerance_seconds=.12)


def import_stems(source, speech, background, background_asr, scratch):
    rates,signals=zip(*(pcm(p,scratch) for p in (source,speech,background)))
    if len(set(rates))!=1 or len({len(v) for v in signals})!=1: raise ValueError('stems must match source rate and length')
    original,voice,bg=signals
    rms=math.sqrt(sum(v*v for v in original)/len(original))
    error=math.sqrt(sum((s-v-b)**2 for s,v,b in zip(original,voice,bg))/len(original))
    if error>max(8,rms*.025): raise ValueError('speech + background do not reconstruct source')
    timed_words(background_asr,background,'',len(bg)/rates[0])
    return dict(source_sha256=sha(source),speech_sha256=sha(speech),background_sha256=sha(background),
                files=_files(source,speech,background),rmse=error,old_speech_removed=True,status='partial',
                reason='External separator quality and inaudible residual speech need human listening; ASR found no words.')


def replace_voice(s, voice, source_asr, voice_asr, approval, out, stems=None):
    import vif_edit as E
    verify(s); out=local_path(out); out.mkdir(parents=True,exist_ok=True)
    voice=local_path(voice)
    decision(approval,voice,source='elevenlabs_speech_to_speech',voice_rights=True,uniform_voice=True,lip_sync=True)
    checked=validate_voice(s['video'],voice,source_asr,voice_asr,s['script'],out/'pcm')
    background=None
    if stems:
        background=local_path(stems['background']); speech=local_path(stems['speech'])
        imported=import_stems(s['video'],speech,background,stems['background_asr'],out/'pcm')
        decision(stems['approval'],background,no_old_speech=True)
        if approval.get('speech_only') is not True: raise ValueError('mixing stems requires converted speech without its own background')
    target=out/'voice-replaced.mp4'
    if target==local_path(s['video']): raise ValueError('output must preserve the source')
    args=['-i',s['video'],'-i',voice]
    if background:
        args+=['-i',background,'-filter_complex','[1:a][2:a]amix=inputs=2:normalize=0:duration=first[a]','-map','0:v:0','-map','[a]']
    else: args+=['-map','0:v:0','-map','1:a:0']
    # The old source audio is never mapped or mixed.
    ffmpeg([*args,'-c:v','copy','-c:a','aac','-t',checked['duration'],target])
    info=E.probe(target)
    if not info.get('audio') or abs(info['duration']-s['duration'])>.05: raise ValueError('voice replacement output failed')
    result=deepcopy(s)
    result['history'].append(dict(operation='voice',files=_files(s['video'],voice,*([background,speech] if background else [])),
                                  validation=checked,stems=imported if background else None,approval=approval))
    result.update(video=str(target),sha256=sha(target),stage='voice_replaced')
    return seal(result)


def translation_export(s, target_speech, out):
    from ugc_story import validate_speech
    verify(s)
    if s['music_added']: raise ValueError('translation must precede music')
    validate_speech(target_speech,target_speech.get('copy_approval'))
    approval=target_speech.get('copy_approval',{})
    if approval.get('reviewer')!='max' or not approval.get('evidence'): raise ValueError('Max must approve target copy')
    if not target_speech.get('language'): raise ValueError('target language required')
    on=[r for r in s['segments'] if r['delivery']=='ON CAMERA']
    rows=target_speech['segments']
    if len(rows)!=len(on) or any(r['delivery']!='ON CAMERA' for r in rows): raise ValueError('translate ON CAMERA fragments only')
    out=local_path(out); out.mkdir(parents=True,exist_ok=True); exports=[]
    for segment,translated in zip(on,rows):
        if segment['role']!=translated['role']: raise ValueError('translation must preserve copy role')
        file=out/(segment['id']+'.mp4')
        ffmpeg(['-ss',segment['start'],'-i',s['video'],'-t',segment['end']-segment['start'],'-c:v','libx264','-c:a','aac',file])
        exports.append(dict(id=segment['id'],file=str(file),sha256=sha(file),target_text=translated['text'],role=segment['role']))
    result=dict(source_session_sha256=s['session_sha256'],source_sha256=s['sha256'],language=target_speech['language'],
                target_speech=target_speech,fragments=exports,status='awaiting_external_translation',music_allowed=False)
    result['sha256']=digest(result)
    pending=deepcopy(s); pending.update(stage='awaiting_translation',translation_export_sha256=result['sha256'])
    result['pending_session']=seal(pending)
    return result


def translation_import(s, export, imports, out):
    import vif_edit as E
    from ugc_story import validate_speech
    verify(s)
    if (s['music_added'] or s.get('stage')!='awaiting_translation' or s.get('translation_export_sha256')!=export.get('sha256')
            or export.get('source_sha256')!=s['sha256']
            or export.get('sha256')!=digest({k:v for k,v in export.items() if k not in ('sha256','pending_session')})):
        raise ValueError('translation export stale or music was added')
    if set(imports)!={r['id'] for r in export['fragments']}: raise ValueError('exactly the exported ON CAMERA fragments required')
    pieces=[]; segments=[]; offset=0; files=[]
    for segment in s['segments']:
        text=segment['text']; path=s['video']; start=segment['start']; end=segment['end']
        if segment['id'] in imports:
            imp=imports[segment['id']]; src=next(r for r in export['fragments'] if r['id']==segment['id'])
            if sha(local_path(src['file']))!=src['sha256']: raise ValueError('exported fragment changed')
            path=str(local_path(imp['file'])); info=E.probe(path)
            decision(imp['approval'],path,lip_sync=True,source_sha256=src['sha256'])
            if not info.get('video') or not info.get('audio'): raise ValueError('translated audio/video required')
            start,end=0,info['duration']; text=src['target_text']
            timed_words(imp['asr'],path,text,end)
            if imp['asr'].get('language')!=export['language']: raise ValueError('translated speech language differs from approved target')
            files.extend(_files(path,src['file']))
        pieces.append(dict(path=path,**{'in':start,'out':end}))
        segments.append(dict(segment,start=offset,end=offset+end-start,text=text)); offset+=end-start
    # Whole mixed script is linted, not just translated fragments.
    speech=dict(export['target_speech'],segments=[dict(text=r['text'],role=r['role'],delivery=r['delivery']) for r in segments])
    speech['text']=''.join(r['text'] for r in segments)
    validate_speech(export['target_speech'],export['target_speech']['copy_approval'])
    untouched=[dict(text=r['text'],role=r['role'],delivery=r['delivery']) for r in s['segments'] if r['delivery']!='ON CAMERA']
    if untouched: validate_speech(dict(segments=untouched),s.get('copy_approval'))
    from ugc_story import validate_whole_speech
    validate_whole_speech(speech)
    out=local_path(out)
    tl=E.build_timeline('talking_presenter',dict(id='ugc-translated',clips=pieces,script={},labels=[]),out)
    rendered=E.render(tl,out); info=E.probe(rendered['video'])
    if abs(info['duration']-offset)>.05 or not info.get('audio'): raise ValueError('translated assembly failed')
    result=deepcopy(s); result['history'].append(dict(operation='translation',files=files+_files(s['video']),export=export['sha256']))
    result.update(video=rendered['video'],sha256=sha(rendered['video']),duration=offset,segments=segments,script=speech['text'],stage='translated')
    return seal(result)


def add_music(s, music, approval, out):
    import vif_edit as E
    verify(s)
    if s['music_added']: raise ValueError('music already added')
    if s['stage']=='awaiting_translation': raise ValueError('finish translation before adding music')
    music=local_path(music); decision(approval,music,rights=True)
    out=local_path(out)
    tl=E.build_timeline('talking_presenter',dict(id='ugc-music',clips=[dict(path=s['video'],**{'in':0,'out':s['duration']})],script={},labels=[]),out)
    sid=E._add_source(tl,music,'audio'); length=min(s['duration'],E.probe(music)['duration'])
    tl['audio'].append(dict(src=sid,**{'in':0,'out':length},at=0,gain_db=-24))
    result=E.render(tl,out)
    final=deepcopy(s); final['history'].append(dict(operation='music',files=_files(s['video'],music)))
    final.update(video=result['video'],sha256=sha(result['video']),stage='music_added',music_added=True)
    return seal(final)


def subtitles(s, asr, approval, out, reader=None):
    """ASR of the final video, exact approved spelling, real burn and OCR per cue."""
    import vif_edit as E
    from textcheck import check_frame, strict_tokens
    verify(s); decision(approval,s['video'],text=s['script'])
    words=timed_words(asr,s['video'],s['script'],s['duration'])
    aligned=E.align_script(s['script'],words)
    if aligned['mismatches']: raise ValueError('final ASR cannot align to exact approved text')
    out=local_path(out)
    tl=E.build_timeline('talking_presenter',dict(id='ugc-subtitled',clips=[dict(path=s['video'],**{'in':0,'out':s['duration']})],script={},labels=[]),out)
    cues=E.captions_from_words(aligned['words'])
    tl['captions']=dict(source='final ASR '+s['sha256'],cues=cues)
    rendered=E.render(tl,out); reads=[]
    for i,cue in enumerate(cues):
        # Caption band only, separate from exact UI text elsewhere on screen.
        result=check_frame(rendered['video'],(cue['start']+cue['end'])/2,[0,920,1080,460],cue['text'],out/f'ocr-{i}.png',engine=reader)
        reads.append(result)
        if result.get('status') not in ('PASS','pass'):
            raise ValueError('burned subtitle OCR differs or is unreadable')
    if not cues: raise ValueError('no final speech to caption')
    final=deepcopy(s); final['history'].append(dict(operation='subtitles',files=_files(s['video']),asr_sha256=digest(asr),ocr=reads))
    final.update(video=rendered['video'],sha256=sha(rendered['video']),stage='subtitled',captions=cues)
    return seal(final)
