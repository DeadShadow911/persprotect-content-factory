"""Local zoom/PiP/ending assembly with shared IDs and independent hash-bound video review."""
from copy import deepcopy
import json
import math
from pathlib import Path
import shutil
import sys
from core import read_json,write_json,unattended,state_lock
HERE=Path(__file__).resolve().parent
from lesson_models import sha,digest
from lessons_static import approved_source,save_items

PROFILES=('push','pull_out','pan','tour','punch_in')


def trajectory(profile,duration=6):
    if profile not in PROFILES or type(duration) not in (int,float) or not math.isfinite(duration) or not 3<=duration<=15:raise ValueError('known zoom profile and 3..15 seconds required')
    # Every profile begins with an overview; pull-out first gently approaches its starting close view.
    knots={
        'push':[(0,1,.5,.5),(.7,1,.5,.5),(duration,1.12,.5,.5)],
        'pull_out':[(0,1,.5,.5),(.7,1,.5,.5),(1.5,1.12,.5,.5),(duration,1,.5,.5)],
        'pan':[(0,1,.5,.5),(.7,1,.5,.5),(1.5,1.1,.1,.5),(duration,1.1,.9,.5)],
        'tour':[(0,1,.5,.5),(.7,1,.5,.5),(duration*.5,1.1,.2,.2),(duration-.7,1.1,.8,.8),(duration,1,.5,.5)],
        'punch_in':[(0,1,.5,.5),(.7,1,.5,.5),(1.0,1.14,.5,.5),(duration-.5,1.14,.5,.5),(duration,1,.5,.5)],
    }[profile]
    frames=[]
    for frame in range(round(duration*30)+1):
        t=frame/30
        a,b=next(((a,b) for a,b in zip(knots,knots[1:]) if a[0]<=t<=b[0]),(knots[-2],knots[-1]))
        u=max(0,min(1,(t-a[0])/(b[0]-a[0])));u=u*u*(3-2*u)
        z,x,y=[a[i]+(b[i]-a[i])*u for i in (1,2,3)]
        frames.append(dict(t=round(t,6),scale=z,x=x,y=y))
    return frames


def text_path(frames,boxes):
    if boxes is None:return dict(status='unchecked',reason='No source OCR boxes; human must review text across the trajectory')
    if not isinstance(boxes,list) or not boxes:return dict(status='unchecked',reason='No OCR text boxes')
    for box in boxes:
        if len(box)!=4 or any(type(v) not in (int,float) or not math.isfinite(v) for v in box) or min(box)<0 or box[2]<=0 or box[3]<=0 or box[0]+box[2]>1 or box[1]+box[3]>1:raise ValueError('normalized OCR boxes required')
    cropped=[]
    for i,f in enumerate(frames):
        size=1/f['scale'];left=(1-size)*f['x'];top=(1-size)*f['y']
        if any(x<left-.001 or y<top-.001 or x+w>left+size+.001 or y+h>top+size+.001 for x,y,w,h in boxes):cropped.append(i)
    return dict(status='FAIL' if cropped else 'PASS',cropped_frames=cropped,boxes=boxes)


def music_gate(music):
    if music=={'mode':'none'}:return
    from anim_music import export_gate
    export_gate(music)


def _motion_expr(frames,key):
    # Same sampled path drives both crop QA and FFmpeg; between frames no extra motion occurs.
    values=[round(f[key],8) for f in frames]
    # Balanced lookup avoids the expression parser's recursion limit. Flat runs
    # collapse to one scalar; a filter file below avoids Windows argv limits.
    def branch(lo,hi):
        if len(set(values[lo:hi]))==1:return str(values[lo])
        mid=(lo+hi)//2
        return f'if(lt(on,{mid}),{branch(lo,mid)},{branch(mid,hi)})'
    return branch(0,len(values))


def render(item,dest):
    from creative_control.tixu_zoom import run,tool,probe
    from anim_compile import RATIOS
    w,h=RATIOS[item['ratio']];operation=item['operation'];duration=item.get('duration',6)
    cmd=[tool('ffmpeg'),'-v','error','-y'];music=item.get('music',{'mode':'none'});music_gate(music)
    if operation=='zoom':
        frames=item['trajectory'];z=_motion_expr(frames,'scale');x=_motion_expr(frames,'x');y=_motion_expr(frames,'y')
        cmd+=['-loop','1','-i',item['source_file']]
        vf=f"scale={w}:{h},zoompan=z='{z}':x='(iw-iw/zoom)*({x})':y='(ih-ih/zoom)*({y})':d=1:s={w}x{h}:fps=30"
        script=dest.with_suffix('.filter');script.write_text(vf,encoding='utf-8')
        if music!={'mode':'none'}:cmd+=['-i',music['file'],'-map','0:v:0','-map','1:a:0','-c:a','aac']
        else:cmd+=['-an']
        cmd+=['-filter_script:v',str(script)]
        cmd+=['-t',str(duration)]
    elif operation=='concat':
        videos=item.get('videos') or [item['video']]
        infos=[probe(v) for v in videos]
        lengths=[float(info['format']['duration']) for info in infos]+[2.0]
        if any(not math.isfinite(v) or v<=0 for v in lengths):raise ValueError('positive finite clip duration required')
        for video in videos:cmd+=['-i',video]
        cmd+=['-loop','1','-t','2','-i',item['source_file']]
        scale=f'scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,setpts=PTS-STARTPTS'
        filters=[]
        for i,length in enumerate(lengths):
            filters.append(f'[{i}:v]{scale},trim=duration={length}[v{i}]')
            has_audio=i<len(infos) and any(s.get('codec_type')=='audio' for s in infos[i].get('streams',[]))
            audio=f'[{i}:a]aresample=48000,aformat=channel_layouts=stereo,apad' if has_audio else 'anullsrc=r=48000:cl=stereo'
            filters.append(audio+f',atrim=duration={length},asetpts=PTS-STARTPTS[a{i}]')
        filters.append(''.join(f'[v{i}][a{i}]' for i in range(len(lengths)))+f'concat=n={len(lengths)}:v=1:a=1[v][a]')
        cmd+=['-filter_complex',';'.join(filters),'-map','[v]','-map','[a]','-c:a','aac']
        duration=sum(lengths);cmd+=['-t',str(duration)]
    elif operation=='reveal':
        cmd+=['-loop','1','-i',item['source_file']]
        filters=[f'[0:v]scale={w}:{h},setsar=1,split=3[base][text][logo]']
        boxes=item['regions'];base='[base]'
        for role in ('text','logo'):
            x,y,bw,bh=[round(v*(w if j%2==0 else h))//2*2 for j,v in enumerate(boxes[role])]
            base+=f'drawbox=x={x}:y={y}:w={bw}:h={bh}:color=black:t=fill,'
            start=0 if role=='text' else .6
            filters.append(f'[{role}]crop={bw}:{bh}:{x}:{y},format=rgba,fade=t=in:st={start}:d=0.6:alpha=1[{role}fade]')
        filters.append(base.rstrip(',')+'[masked]')
        x,y=round(boxes['text'][0]*w)//2*2,round(boxes['text'][1]*h)//2*2
        filters.append(f'[masked][textfade]overlay={x}:{y}[withtext]')
        x,y=round(boxes['logo'][0]*w)//2*2,round(boxes['logo'][1]*h)//2*2
        filters.append(f'[withtext][logofade]overlay={x}:{y}[v]')
        cmd+=['-filter_complex',';'.join(filters),'-map','[v]','-an','-t',str(duration)]
    elif operation=='pip':
        cmd+=['-i',item['broll'],'-i',item['avatar']]
        filters=f'[0:v]scale={w}:{h},setsar=1[b];[1:v]scale={round(w*.3)//2*2}:-2[a];[b][a]overlay=W-w-40:H-h-100:shortest=1[v]'
        # Captions are bound to the approved draft, rendered as a local UTF-8 subtitle asset.
        subtitles=dest.with_suffix('.srt');parts=[]
        seconds=duration/max(1,len(item['captions']))
        def clock(t):
            ms=round(t*1000);return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}'
        for i,line in enumerate(item['captions']):parts.append(f'{i+1}\n{clock(i*seconds)} --> {clock((i+1)*seconds)}\n{line}\n')
        subtitles.write_text('\n'.join(parts),encoding='utf-8')
        escaped=str(subtitles.resolve()).replace('\\','/').replace(':','\\:').replace("'","\\'")
        filters+=f";[v]subtitles='{escaped}':force_style='FontSize=20,MarginV=40'[captioned]"
        cmd+=['-filter_complex',filters,'-map','[captioned]','-map','1:a:0?','-c:a','aac','-t',str(duration)]
    else:raise ValueError('unknown local operation')
    cmd+=['-c:v','libx264','-pix_fmt','yuv420p','-r','30','-movflags','+faststart',str(dest)]
    run(cmd);actual=probe(dest);v=next((s for s in actual.get('streams',[]) if s.get('codec_type')=='video'),{})
    ok=v.get('width')==w and v.get('height')==h and v.get('codec_name')=='h264' and abs(float(actual['format']['duration'])-duration)<.25
    return dict(technical='PASS' if ok else 'FAIL',probe=actual)


def finish(rows,out,state,mode,renderer=None):
    for it in rows:music_gate(it.get('music',{'mode':'none'}))
    batch=save_items(rows,out,state,mode);bdir=Path(out)/batch['batch_id']
    for it in batch['items']:
        dest=bdir/(it['id']+'.mp4')
        for src in it['inputs']:
            if sha(src['path'])!=src['sha256']:raise ValueError('local input changed')
        qa=(renderer or render)(it,dest)
        for src in it['inputs']:
            if sha(src['path'])!=src['sha256']:raise ValueError('local input changed during render')
        it.update(file=dest.name,media_sha256=sha(dest),qa=qa,verdict='pending')
        it['render_sha256']=digest({k:v for k,v in it.items() if k not in ('verdict','approval')})
    write_json(bdir/'local-manifest.json',batch);return batch


def zoom_batch(ids,out,state,profile='push',duration=6,music=None,renderer=None):
    rows=[];music=music or {'mode':'none'};music_gate(music)
    if not ids or len(ids)!=len(set(ids)):raise ValueError('unique approved source IDs required')
    for iid in ids:
        parent,rec,path,hash_=approved_source(iid,out,state);frames=trajectory(profile,duration)
        rows.append(dict(operation='zoom',profile=profile,duration=duration,ratio=parent['ratio'],source_id=iid,source_sha256=hash_,source_file=str(path.resolve()),
                         trajectory=frames,text=text_path(frames,rec.get('ocr_boxes')),music=deepcopy(music),inputs=[dict(path=str(path.resolve()),sha256=hash_)],est_credits=0))
    return finish(rows,out,state,'zoom',renderer)


def concat_ending(video,ending,out,state,source_out,source_state,renderer=None):
    return concat_parts([video],ending,out,state,source_out,source_state,renderer)


def concat_parts(videos,ending,out,state,source_out,source_state,renderer=None):
    if not isinstance(videos,(list,tuple)) or not videos:raise ValueError('at least one local clip required')
    videos=[str(Path(v).resolve()) for v in videos]
    if len(videos)!=len(set(videos)) or any(not Path(v).is_file() for v in videos):raise ValueError('distinct existing local clips required')
    parent,rec,path,hash_=approved_source(ending,source_out,source_state)
    row=dict(operation='concat',ratio='9:16',video=videos[0],videos=videos,ending_id=ending,source_id=ending,source_sha256=hash_,source_file=str(path.resolve()),
             inputs=[dict(path=str(path.resolve()),sha256=hash_)]+[dict(path=v,sha256=sha(v)) for v in videos],music={'mode':'none'},text={'status':'unchecked'},est_credits=0)
    return finish([row],out,state,'physical_hook_ending',renderer)


def reveal_ending(ending,regions,out,state,source_out,source_state,duration=3,renderer=None):
    if type(duration) not in (int,float) or not math.isfinite(duration) or not 2<=duration<=15:raise ValueError('reveal duration 2..15 includes at least .8s readable hold')
    if set(regions)!= {'text','logo'}:raise ValueError('explicit approved ending text and logo regions required')
    for box in regions.values():text_path([dict(scale=1,x=.5,y=.5)], [box])
    a,b=regions['text'],regions['logo']
    if a[0]<b[0]+b[2] and b[0]<a[0]+a[2] and a[1]<b[1]+b[3] and b[1]<a[1]+a[3]:raise ValueError('text/logo regions overlap')
    parent,rec,path,hash_=approved_source(ending,source_out,source_state)
    row=dict(operation='reveal',ratio=parent['ratio'],duration=duration,regions=deepcopy(regions),source_id=ending,source_sha256=hash_,source_file=str(path.resolve()),
       inputs=[dict(path=str(path.resolve()),sha256=hash_)],music={'mode':'none'},text={'status':'unchecked','expected':parent['copy'],'reason':'Review intermediate/final frames and OCR; no new text rendered'},
       timeline=[dict(role='text',start=0,end=.6),dict(role='logo',start=.6,end=1.2),dict(role='hold',start=1.2,end=duration)],est_credits=0)
    return finish([row],out,state,'ending_reveal',renderer)


def pip(script,avatar,broll,out,state,renderer=None):
    from lesson_avatar import stage
    # Same approval validation as the paid stages, even though assembly is free.
    stage(script,'dubbing',{'video':str(avatar)})
    from creative_control.tixu_zoom import probe
    duration=6 if renderer else float(probe(avatar)['format']['duration'])
    row=dict(operation='pip',ratio='9:16',avatar=str(Path(avatar).resolve()),broll=str(Path(broll).resolve()),duration=duration,captions=script['captions'],
             script_sha256=script['approved_sha256'],text={'status':'unchecked'},music={'mode':'none'},est_credits=0,
             inputs=[dict(path=str(Path(p).resolve()),sha256=sha(p)) for p in (avatar,broll)])
    return finish([row],out,state,'avatar_pip',renderer)


def verdict(path,iid,value,evidence):
    if unattended() or value not in ('approve','reject') or not evidence.strip():raise ValueError('explicit human video verdict required')
    path=Path(path)
    with state_lock(path.parent):
        batch=read_json(path);it=next(x for x in batch['items'] if x['id']==iid)
        check(it,path.parent)
        it.update(verdict=value,approval=dict(evidence=evidence,media_sha256=it['media_sha256'],render_sha256=it['render_sha256']))
        write_json(path,batch)
    return it


def check(it,bdir):
    file=(bdir/it['file']).resolve()
    if not file.is_relative_to(bdir.resolve()) or sha(file)!=it['media_sha256'] or it['render_sha256']!=digest({k:v for k,v in it.items() if k not in ('render_sha256','verdict','approval')}):raise ValueError('local video or manifest changed')
    return file


def export(path,dest):
    path=Path(path);batch=read_json(path);files=[]
    for it in batch['items']:
        file=check(it,path.parent);a=it.get('approval',{})
        if it.get('verdict')!='approve' or a.get('media_sha256')!=it['media_sha256'] or a.get('render_sha256')!=it['render_sha256'] or not a.get('evidence'):raise ValueError('MP4 needs its own current human verdict')
        if it['qa'].get('technical')!='PASS' or it['text']['status']=='FAIL':raise ValueError('technical/crop QA failed')
        music_gate(it['music']);files.append(file)
    Path(dest).mkdir(parents=True,exist_ok=True)
    for file in files:shutil.copy2(file,Path(dest)/file.name)
    write_json(Path(dest)/'local-manifest.json',batch)
    return [str(Path(dest)/f.name) for f in files]


def subtle(iid,out,state,source_out,source_state,model='kling3_0_turbo',duration=4,request_review=None):
    if model not in ('kling3_0_turbo','seedance_2_0') or duration not in (3,4,5):raise ValueError('subtle I2V supports 3..5 seconds and the two lesson models')
    parent,rec,path,hash_=approved_source(iid,source_out,source_state)
    from lesson_models import plan
    return plan(dict(model=model,media={'image_references':[str(path.resolve())]},request_review=request_review,
                reference_approval=dict(id=iid,out=str(Path(source_out).resolve()),state=str(Path(source_state).resolve()),sha256=hash_),
                prompt_spec=dict(mode='i2v',duration=duration,ratio=parent['ratio'],
                action='subtle motion: gentle push-in, slight parallax and soft lighting shift while exact text stays readable',camera='subtle_push',
                subject='the approved source hero',scene='the approved source scene',style='preserve source rendering',framing='preserve source layout with a gentle push-in',lighting='soft lighting shift preserving readability',
                beats=['gentle push-in and slight parallax begin','soft lighting shift settles'],references=[dict(id='Image1',role='identity')],
                invariants=['exact text','hero identity','layout','object count'],sound='no voice, no music',constraints=['no text morphing','no face drift','no flicker'])),out,state)


def cmd(a):
    try:
        if a.action=='batch':result=zoom_batch(a.ids.split(','),a.out,a.state,a.profile,a.duration,read_json(Path(a.music)) if a.music else None)
        elif a.action=='subtle':result=subtle(a.from_id,a.out,a.state,a.source_out,a.source_state,a.model,a.duration,read_json(Path(a.request_review)) if a.request_review else None)
        elif a.action=='verdict':result=verdict(a.manifest,a.id,a.value,a.evidence)
        else:result=export(a.manifest,a.dest)
        print(json.dumps(result,ensure_ascii=False,indent=2));return 0
    except (ValueError,OSError,KeyError,StopIteration) as exc:print(str(exc),file=sys.stderr);return 3


def register(sp,common):
    s=sp.add_parser('zoom',help='approved statics -> local motion with independent video review');sub=s.add_subparsers(dest='action',required=True)
    for name in ('batch','subtle','verdict','export'):
        s=sub.add_parser(name,help='zoom '+name);common(s);s.set_defaults(fn=cmd)
        if name=='batch':
            s.add_argument('--ids',required=True,help='comma-separated approved source IDs');s.add_argument('--profile',default='push',choices=PROFILES,help='local motion profile')
            s.add_argument('--duration',type=int,default=6,help='seconds');s.add_argument('--music',help='full export_gate music record; default none')
        if name=='subtle':
            s.add_argument('--request-review',help='human review JSON for exact request-preview.json payload, media SHA and roles')
            s.add_argument('--from',dest='from_id',required=True,help='approved source ID');s.add_argument('--source-out',default=str(HERE/'out'),help='static output root');s.add_argument('--source-state',default=str(HERE/'state'),help='static state root')
            s.add_argument('--duration',type=int,default=4,help='3..5 seconds');s.add_argument('--model',default='kling3_0_turbo',choices=['kling3_0_turbo','seedance_2_0'],help='explicit paid model')
        if name in ('verdict','export'):s.add_argument('--manifest',required=True,help='local-manifest.json')
        if name=='verdict':
            s.add_argument('--id',required=True,help='video ID');s.add_argument('--value',required=True,choices=['approve','reject'],help='human verdict');s.add_argument('--evidence',required=True,help='review of entire motion and text')
        if name=='export':s.add_argument('--dest',required=True,help='local destination folder')
