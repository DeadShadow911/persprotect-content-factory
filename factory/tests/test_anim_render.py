"""Golden ffmpeg filters and injected full render/resume pipeline."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
import anim
import anim_compile as C
import anim_render as R
from core import write_json


MEASURE={'input_i':'-18.2','input_tp':'-2.1','input_lra':'4','input_thresh':'-28','target_offset':'.2'}


def synthetic_layout(spec):
    from anim_qa import readability_role
    rules=C.read(C.PRESETS/'readability.json')
    font=C.profiles()['font_profile'][spec['font_profile']]
    def evidence(l):
        role=readability_role(l)
        px=font['hook_px'] if role=='hook' else font['body_px'] if role=='body' else font[role+'_px']
        fit=dict(min_px=88,max_px=font['hook_px'],chosen_px=px,max_lines=3,next_fits=False,algorithm='binary-search-dom/v1') if role=='hook' else None
        return dict(font_px=px,role=role,text=spec['copy'][l['copy_ref']],ocr=l.get('ocr','required'),auto_fit=fit,
                    contrast=dict(minimum=10,samples=4,method='rendered-pixels/v1'),marker=None)
    return {'elements':[dict(id=l['id'],copy_ref=l['copy_ref'],group=l['group'], **evidence(l),
                             bbox=[l['bbox'][0]+(100 if l['type']=='list_item' else 10),l['bbox'][1]+l.get('inset_top',0)+10,min(600,l['bbox'][2]-20),30],
                             line_boxes=[[l['bbox'][0]+(100 if l['type']=='list_item' else 10),l['bbox'][1]+l.get('inset_top',0)+10,min(600,l['bbox'][2]-20),30]],
                             scrollWidth=l['bbox'][2],clientWidth=l['bbox'][2],
                             scrollHeight=l['bbox'][3],clientHeight=l['bbox'][3],
                             max_lines=3,font_family='Geist',overflow='error')
                        for l in spec['layers'] if l['copy_ref']]}


def fake_raster(spec,dest):
    dest=Path(dest);dest.mkdir(parents=True,exist_ok=True)
    base=dest/'base.png';base.write_bytes(b'base')
    sprites={}
    for l in spec['layers']:
        if l['id'] in ('background','source'):continue
        p=dest/(l['id']+'.png');p.write_bytes(l['id'].encode())
        sprites[l['id']]=dict(file=str(p),idle=None,bbox=l['bbox'])
    raster=dict(base=str(base),sprites=sprites,layout=synthetic_layout(spec))
    write_json(dest/'layout.json',raster['layout']);write_json(dest/'raster.json',raster)
    return raster


def fake_ffmpeg(args):
    if args[-1]=='-':
        return SimpleNamespace(stdout=b'',stderr=json.dumps(MEASURE).encode())
    dest=Path(args[-1]);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(b'encoded '+str(args).encode())
    return SimpleNamespace(stdout=b'',stderr=b'')


class RenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.base=anim.plan('C02',size=3)[0]

    def test_camera_golden_all_presets(self):
        gold={
          'none':"scale=1620:2880,zoompan=z='1':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s=1080x1920:fps=30",
          'breathe':"scale=1620:2880,zoompan=z='1+0.025*(1-cos(2*PI*(on/30-0)/15))':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s=1080x1920:fps=30",
          'push':"scale=1620:2880,zoompan=z='1+0.05*(1-cos(PI*min(on/(15*30),1)))/2':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s=1080x1920:fps=30",
          'drift':"scale=1620:2880,zoompan=z='1.04':x='iw/2-iw/zoom/2+iw/zoom*0.02*(2*(1-cos(PI*min(on/(15*30),1)))/2-1)':y='ih/2-ih/zoom/2+ih/zoom*0.01*(2*(1-cos(PI*min(on/(15*30),1)))/2-1)':d=1:s=1080x1920:fps=30"}
        for kind,wanted in gold.items():
            s=copy.deepcopy(self.base);s['motion']=C.camera(kind)
            self.assertEqual(R.camera_filter(s),wanted)

    def test_sprite_golden_highlight_retain_and_exclusive(self):
        layer={'id':'row_1','motion':{'preset':'sequential_highlight','order':['row_0','row_1','row_2'],'at_s':[1,3.5,6],'fade_s':.3,'retain':True}}
        self.assertEqual(R.sprite_filter(layer,2,self.base),'[2:v]format=rgba,fade=t=in:st=3.5:d=0.3:alpha=1')
        layer['motion']['retain']=False
        self.assertEqual(R.sprite_filter(layer,2,self.base),'[2:v]format=rgba,fade=t=in:st=3.5:d=0.3:alpha=1,fade=t=out:st=6:d=0.3:alpha=1')

    def test_sprite_golden_pop_slide_none(self):
        for motion,wanted in [({'preset':'none'},'[1:v]format=rgba'),
            ({'preset':'text_slide','at_s':1,'offset_px':32},'[1:v]format=rgba,fade=t=in:st=1:d=0.35:alpha=1'),
            ({'preset':'text_pop','at_s':.5},"[1:v]format=rgba,fade=t=in:st=0.5:d=0.25:alpha=1,scale=w='iw*(.92+.08*max(0,min((t-0.5)/.25,1)))':h='ih*(.92+.08*max(0,min((t-0.5)/.25,1)))':eval=frame")]:
            self.assertEqual(R.sprite_filter({'motion':motion},1,self.base),wanted)

    def test_encoding_args_golden_and_argv_paths(self):
        raster={'base':'a path/base.png','sprites':{},'output':'a path/result.mp4'}
        args=R.build_ffmpeg_args(self.base,raster,None)
        self.assertEqual(args[:11],['ffmpeg','-y','-hide_banner','-loglevel','error','-loop','1','-framerate','30','-i','a path/base.png'])
        self.assertEqual(args[args.index('-t'):],['-t','15','-frames:v','450','-r','30','-c:v','libx264','-crf','20','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart','a path/result.mp4'])
        self.assertIn('[0:v]format=rgba[base]',args[args.index('-filter_complex')+1])

    def test_two_pass_normalization_mux_bitstream_reuse(self):
        wanted='atrim=start=0:duration=15,asetpts=PTS-STARTPTS,afade=t=in:d=0.4,afade=t=out:st=13.8:d=1.2,loudnorm=I=-18:TP=-1.5:LRA=11:measured_I=-18.2:measured_TP=-2.1:measured_LRA=4:measured_thresh=-28:offset=0.2:linear=true:print_format=json'
        self.assertEqual(R.audio_filter(self.base,MEASURE),wanted)
        args=R.build_mux_args(self.base,'video.mp4',{'file':'music.mp3'},'final.mp4',MEASURE)
        self.assertEqual(args[args.index('-c:v')+1],'copy')
        self.assertEqual(args[args.index('-af')+1],wanted)
        self.assertEqual(args[args.index('-ar')+1],'48000')

    def test_world_camera_precedes_pinned_text(self):
        raster={'base':'base.png','sprites':{'hook':{'file':'hook.png','bbox':[110,385,860,190]}},'output':'out.mp4'}
        args=R.build_ffmpeg_args(self.base,raster,None)
        graph=args[args.index('-filter_complex')+1]
        self.assertLess(graph.index('zoompan'),graph.index('[camera][pfg0]overlay'))

    def test_slide_offsets_compiled_and_not_supplied_expressions(self):
        s=copy.deepcopy(self.base);layer=next(l for l in s['layers'] if l['id']=='row_0')
        layer['reveal_at_s']=0
        layer['motion']={'preset':'text_slide','at_s':.5,'offset_px':32}
        s['layer_keyframes']=C.layer_keyframes(s['layers'],15)
        from anim_layout import metadata
        s.update(metadata(s))
        C.validate_spec(s)
        raster={'base':'base.png','sprites':{'row_0':{'file':'row.png','bbox':layer['bbox']}},'output':'out.mp4'}
        graph=R.build_ffmpeg_args(s,raster,None)
        self.assertIn(f"y='{layer['bbox'][1]}+32*pow(1-max(0,min((t-0.5)/.35,1)),3)'",graph[graph.index('-filter_complex')+1])
        layer['motion']['offset_px']='t*100'
        with self.assertRaises(C.Refusal):C.validate_spec(s)

    def test_resume_and_music_only_encode_once(self):
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            specs=anim.plan('C02',vary='music',size=3,identity=lambda t:t['sha256'])
            batch=anim.save_pack(specs,Path(tmp)/'out')
            calls=[];rasters=[]
            def runner(args):calls.append(args);return fake_ffmpeg(args)
            def raster(s,p):rasters.append(s['id']);return fake_raster(s,p)
            got=R.render_batch(batch,render_states=raster,run_ffmpeg=runner,toolchain={'test':1})
            self.assertEqual(len(rasters),1)
            self.assertEqual(sum('-c:v' in c and c[c.index('-c:v')+1]=='libx264' for c in calls),1)
            self.assertEqual(sum('-c:v' in c and c[c.index('-c:v')+1]=='copy' for c in calls),3)
            first=len(calls)
            second=R.render_batch(batch,render_states=raster,run_ffmpeg=runner,toolchain={'test':1})
            self.assertEqual(set(second.values()),{'cached'})
            self.assertEqual(len(calls),first)
            self.assertEqual(len(rasters),1)

    def test_raster_corruption_is_not_cached(self):
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            batch=anim.save_pack(anim.plan('C02',size=3),Path(tmp)/'out')
            calls=[]
            encodes=[]
            def raster(s,p):
                calls.append(s['id']);r=fake_raster(s,p)
                Path(r['base']).write_bytes(('changed pixels '+str(len(calls))).encode())
                return r
            def runner(args):
                if '-c:v' in args and args[args.index('-c:v')+1]=='libx264':encodes.append(args)
                return fake_ffmpeg(args)
            R.render_batch(batch,render_states=raster,run_ffmpeg=runner,toolchain={'test':1})
            state=C.read(batch/'render.json');record=next(iter(state['raster'].values()))
            Path(record['raster']['base']).write_bytes(b'corrupt')
            R.render_batch(batch,render_states=raster,run_ffmpeg=runner,toolchain={'test':1})
            self.assertEqual(len(calls),2)
            self.assertEqual(len(encodes),6)

    def test_failed_encode_resumes_without_reraster(self):
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            batch=anim.save_pack(anim.plan('C02',size=3),Path(tmp)/'out')
            calls=[]
            def raster(s,p):calls.append(s['id']);return fake_raster(s,p)
            def fail(args):raise OSError('blocked ffmpeg')
            with self.assertRaises(OSError):R.render_batch(batch,render_states=raster,run_ffmpeg=fail,toolchain={'test':1})
            R.render_batch(batch,render_states=raster,run_ffmpeg=fake_ffmpeg,toolchain={'test':1})
            self.assertEqual(len(calls),1)

    def test_jobs_parallelizes_distinct_video_encodes(self):
        import threading
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            batch=anim.save_pack(anim.plan('C02',size=3),Path(tmp)/'out')
            barrier=threading.Barrier(2)
            threads=[]
            def runner(args):
                if '-c:v' in args and args[args.index('-c:v')+1]=='libx264':
                    threads.append(threading.get_ident())
                    if len(threads)<=2:barrier.wait(timeout=5)
                return fake_ffmpeg(args)
            R.render_batch(batch,jobs=2,render_states=fake_raster,run_ffmpeg=runner,toolchain={'test':1})
            self.assertEqual(len(threads),3)
            self.assertGreaterEqual(len(set(threads)),2)

    def test_snapshot_tamper_after_plan_refuses_before_runner(self):
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            batch=anim.save_pack(anim.plan('C02',size=3),Path(tmp)/'out')
            data=C.read(batch/'pack.json');data['specs'][0]['effective_snapshot']['copy']['hook']='tampered';write_json(batch/'pack.json',data)
            with self.assertRaisesRegex(C.Refusal,'snapshot_tamper'):R.render_batch(batch,render_states=lambda *a:self.fail('called'),toolchain={'test':1})

    def test_scope_only_ids_and_jobs(self):
        with self.assertRaisesRegex(C.Refusal,'write_scope'):anim.inside(HERE.parent/'outside')
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            batch=anim.save_pack(anim.plan('C02',size=3),Path(tmp)/'out')
            with self.assertRaises(C.Refusal):R.render_batch(batch,only=['bad'],toolchain={'test':1})
            with self.assertRaises(C.Refusal):R.render_batch(batch,jobs=0,toolchain={'test':1})
            import os
            old={key:os.environ.get(key) for key in ('TEMP','TMP')}
            old_path=list(sys.path)
            observed={}
            browser=SimpleNamespace(route=lambda *a:None,close=lambda:None)
            pw=SimpleNamespace(chromium=object(),stop=lambda:None)
            def start():
                observed['driver_temp']=os.environ['TEMP'];return pw
            def launch(*args,**kwargs):
                observed.update(kwargs);return browser
            modules={'playwright.sync_api':SimpleNamespace(sync_playwright=lambda:SimpleNamespace(start=start)),
                     'competitors.browser':SimpleNamespace(launch_chromium=launch)}
            with patch.dict(sys.modules,modules),R.ChromiumStates(batch):pass
            self.assertEqual(observed['driver_temp'],str(batch/'scratch'))
            self.assertEqual(observed['env']['TMP'],str(batch/'scratch'))
            self.assertEqual(old,{key:os.environ.get(key) for key in ('TEMP','TMP')})
            self.assertEqual(sys.path,old_path)


if __name__=='__main__':unittest.main()

from factory.tests.anim_fixture27 import install
install(globals())
