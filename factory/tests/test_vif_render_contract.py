"""BRIEF-17b content/visibility/ROI regressions, all workdirs temporary."""
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import vif_brand as B
import vif_edit as E
import vif_qa as Q
import textcheck as T
from vif_concepts import resolve_rows
from vif_recipes import load_recipes
from prompt_builder import load_presets
from production import configure
from vif_assets import digest


def planned(recipe='ugc_presenter_sandwich', brand='on'):
    return resolve_rows([{'concept':'C01','recipe':recipe,'change':{'brand':brand}}],
                        configure(load_presets(), disclosure="allow"),load_recipes())[0][0]


def timed(output):
    words = []
    offset = 0.0
    for seg, dur in [('a',1.0),('b',4.0),('c',2.0)]:
        tokens = output['script']['segments'][seg].split()
        for i,t in enumerate(tokens):
            words.append({'w':t,'s':offset+dur*i/len(tokens),'e':offset+dur*(i+1)/len(tokens)-.001})
        offset += dur
    return words


def timeline(directory, output=None, media_file=None):
    o = output or planned()
    words = timed(o)
    p = Path(media_file or Path(directory)/'fixture.bin')
    if not p.exists(): p.write_bytes(b'owned immutable test media')
    source = {'path':str(p.resolve()),'kind':'image','sha256':E.sha256_file(p),'width':1080,'height':1920,'provenance':{}}
    tl = {'id':'C','title':'C','template':'sandwich','canvas':{'width':1080,'height':1920,'fps':30},'duration':7.0,
          'script':o['script'],'styles':copy.deepcopy(E.DEFAULT_STYLES),'labels':o['labels'],
          'sources':{'S1':source},'audio':[{'src':'S1','in':0,'out':7,'at':0}],
          'video':[{'src':'S1','in':0,'out':1,'fit':'cover','motion':None,'role':'aroll','segment':'a'},
                   {'src':'S1','in':0,'out':4,'fit':'cover','motion':None,'role':'insert','segment':'b'},
                   {'src':'S1','in':0,'out':2,'fit':'cover','motion':None,'role':'aroll','segment':'c'}],
          'sections':[{'name':'hook','start':0,'end':1},{'name':'body','start':1,'end':5},{'name':'cta','start':5,'end':7}],
          'overlays':[],'captions':{'source':'checked script aligned to ASR','cues':E.captions_from_words(words)}}
    inputs = {'concept_snapshot':o['effective_snapshot'],'concept_output':o,'words':words,
              'speech_check':B.speech_check(o,words),'recipe_render':load_recipes()['recipes'][o['recipe']],
              'beat_media':{b['id']:{'path':str(p),'provenance':{}} for b in o['effective_snapshot']['resolved']['beats']}}
    with patch.object(E,'probe',return_value={'video':{'width':1080,'height':1920}}):
        return B.apply(tl,inputs)


class Contract(unittest.TestCase):
    def test_exact_brand_styles_and_font_hashes(self):
        s = B.snapshot(planned()['effective_snapshot']['resolved']['brand'])
        self.assertEqual(s['palette'],B.PALETTE)
        self.assertEqual(len(s['fonts']),3)
        styles = B.styles(s)
        for name in ('captions','hook','cta','label'): self.assertEqual(styles[name]['font'],'Geist')
        self.assertEqual(styles['hook']['primary'],'&H001B1816')
        self.assertEqual(styles['captions']['primary'],'&H00413B36')
        self.assertEqual(styles['cta']['primary'],'&H00FFFFFF')
        self.assertEqual(styles['cta']['back'],'&H00B8930E')
        self.assertEqual(styles['label']['back'],'&H00FDFCFB')

    def test_missing_or_corrupt_font_fails(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError,'Geist'): B.font_records(d)

    def test_brand_ass_rounded_cta_and_geist(self):
        with tempfile.TemporaryDirectory() as d:
            tl=timeline(d);p=Path(d)/'timeline.ass';E.write_ass(tl,p)
            ass=p.read_text(encoding='utf8')
            self.assertIn('Style: captions,Geist',ass)
            self.assertIn('\\p1\\bord0\\shad0\\1c&H00B8930E',ass)
            self.assertIn('Actor portrayal',ass)
            self.assertEqual(E.validate_timeline(tl),[])

    def test_labels_whole_window_and_no_hidden_opacity(self):
        with tempfile.TemporaryDirectory() as d:
            original=timeline(d)
            for change in ('missing','short','offscreen','alpha','hidden','size','fade'):
                tl=copy.deepcopy(original)
                label=next(o for o in tl['overlays'] if 'Actor portrayal' in o['text'])
                if change=='missing': tl['overlays'].remove(label)
                if change=='short': label['start']=.2
                if change=='offscreen': label['pos']=[540,2500]
                if change=='alpha': tl['styles']['label']['primary']='&HFFFFFFFF'
                if change=='hidden': label['opacity']=0
                if change=='size': tl['styles']['label']['size']=1
                if change=='fade': label['fade']=[100,100]
                # Re-signing generic JSON does not remove independent label rules.
                tl['render_binding']=B.binding(tl)
                self.assertTrue(E.validate_timeline(tl),change)
                with self.assertRaises(E.TimelineError): E.render(tl,Path(d)/change)

    def test_broll_per_beat_and_pacing(self):
        with tempfile.TemporaryDirectory() as d:
            tl=timeline(d)
            inserts=[v for v in tl['video'] if v['role']=='insert']
            bybeat={b['id']:b for b in tl['beats']}
            self.assertEqual({v['beat_ids'][0] for v in inserts},{'problem','pain','mechanism','offer'})
            for v in inserts:
                b=bybeat[v['beat_ids'][0]]
                self.assertEqual(v['visual_subject'],b['visual_subject'])
                self.assertEqual(v['performance'],b['performance'])
                self.assertLessEqual(v['out'],3.7)
            windows=B.label_windows(tl)
            self.assertTrue(any(w['text']==B.EXAMPLE and w['start']==1 for w in windows))
            bad=copy.deepcopy(tl)
            next(v for v in bad['video'] if v['role']=='insert')['visual_subject']='unrelated hooded person'
            bad['render_binding']=B.binding(bad)
            self.assertTrue(any('B-roll semantic' in x for x in E.validate_timeline(bad)))

    def test_caption_numbers_and_brand_merge_preserve_beat_alignment(self):
        script='PersProtect files removal requests every 30 days. Check your email free.'
        raw='Purse Protect files removal requests every thirty days. Check your email free.'
        words=[{'w':w,'s':i*.2,'e':i*.2+.19} for i,w in enumerate(raw.split())]
        aligned=B.checked_alignment(script,words)
        self.assertEqual(' '.join(w['w'] for w in aligned),script)
        self.assertEqual(aligned[0]['e'],.39)
        self.assertAlmostEqual(next(w for w in aligned if w['w']=='30')['s'],1.2)

    def test_critical_scope_mismatches_fail_even_low_wer(self):
        o=planned();words=timed(o)
        self.assertEqual(B.speech_check(o,words)['status'],'PASS')
        for old,new in [('not',''),('requests',''),('email','phone'),('30','31'),('free','paid'),('requests','request')]:
            changed=[dict(w,w=w['w'].replace(old,new)) if w['w'].lower().strip('.')==old else w for w in words]
            if new=='': changed=[w for w in changed if w['w'].strip()]
            rep=B.speech_check(o,changed)
            self.assertEqual(rep['status'],'FAIL',(old,new,rep))
            self.assertTrue(any(i.get('rule')=='critical_tokens' for i in rep['issues']))
        self.assertEqual(B.speech_check(o,None)['status'],'UNVERIFIED')

    def test_unsafe_unknown_asr_is_not_silently_removed(self):
        o=planned();words=timed(o)+[{'w':'Google','s':7,'e':8}]
        rep=B.speech_check(o,words)
        self.assertEqual(rep['status'],'FAIL')
        self.assertIn('Google',rep['heard'])
        with self.assertRaises(ValueError): B.checked_alignment(o['script']['spoken'],words)
        foreign=timed(o)+[{'w':'未知','s':7,'e':8}]
        self.assertEqual(B.speech_check(o,foreign)['status'],'FAIL')

    def test_spoken_cta_has_no_plate_for_research(self):
        o=planned()
        o['effective_snapshot']['resolved']['caption_policy']['cta_mode']='spoken_only'
        with tempfile.TemporaryDirectory() as d:
            tl=timeline(d,o)
            self.assertEqual(tl['cta_mode'],'spoken_only')
            self.assertFalse(any(x['style']=='cta' for x in tl['overlays']))
        self.assertEqual(B.cta_mode({'caption_policy':{'cta_mode':'spoken_only'}}),'spoken_only')
        self.assertEqual(B.cta_mode({'caption_policy':{'cta_mode':'spoken_and_plate'}},
                                   load_recipes()['recipes']['ugc_talking_head_ui_sandwich']),'spoken_only')

    def test_source_hash_edit_invalidates_render(self):
        with tempfile.TemporaryDirectory() as d:
            tl=timeline(d)
            Path(tl['sources']['S1']['path']).write_bytes(b'corrupted')
            self.assertTrue(any('media changed' in s for s in E.validate_timeline(tl)))

    def test_video_ocr_exact_duplicates_and_unknown_no_static_exemptions(self):
        self.assertEqual(T.compare_frame('CHECK EMAIL FREE',['CHECK EMAIL FREE'])['status'],'PASS')
        for actual in ('CHECK EMAIL EMAIL FREE','CHECK PHONE FREE','CHECK EMALL FREE','CHECK FREE','CHECK EMAIL FREE unknown'):
            self.assertEqual(T.compare_frame('CHECK EMAIL FREE',[actual])['status'],'FAIL')
        self.assertEqual(T.compare_frame('', ['unknown'])['status'],'FAIL')
        self.assertEqual(T.compare_frame('Check',None)['status'],'UNVERIFIED')

    def test_stable_start_middle_end_avoid_fades(self):
        samples=Q.stable_samples({'start':0,'end':1,'fade':[100,100]})
        self.assertEqual(len(samples),3)
        self.assertGreater(samples[0],.1)
        self.assertLess(samples[-1],.9)
        self.assertEqual(Q.stable_samples({'start':0,'end':.02}),[])

    def test_review_is_full_view_bound_to_actual_artifact(self):
        with tempfile.TemporaryDirectory() as d:
            tl=timeline(d);p=Path(d)/'video.mp4';p.write_bytes(b'test')
            self.assertEqual(Q.validate_review(None,p,tl)['human'],'UNVERIFIED')
            review={'video_sha256':E.sha256_file(p),'timeline_sha256':digest(tl),'reviewer':'fixture','reviewed_at':'2026-10-03',
                    'verdict':'approve',**{k:True for k in ('identity','performance','scene','broll','honesty','full_video','with_audio','phone_readability','lip_sync')}}
            self.assertEqual(Q.validate_review(review,p,tl)['human'],'PASS')
            self.assertEqual(Q.validate_review(review,p,tl)['semantic'],'PASS')
            p.write_bytes(b'edited')
            self.assertEqual(Q.validate_review(review,p,tl)['human'],'UNVERIFIED')

    def test_package_excludes_incomplete_concept(self):
        with tempfile.TemporaryDirectory() as d:
            rd=Path(d)/'render';rd.mkdir();tl=timeline(rd)
            (rd/'timeline.json').write_text(json.dumps(tl),encoding='utf8')
            qa={'pass':True,'states':{'technical':'PASS','copy':'PASS','semantic':'UNVERIFIED','text':'PASS','human':'UNVERIFIED'}}
            (rd/'qa.json').write_text(json.dumps(qa),encoding='utf8')
            pkg=E.package([rd],Path(d)/'package','fixture')
            manifest=json.loads(Path(pkg['manifest']).read_text(encoding='utf8'))
            self.assertEqual(manifest['approved'],[])
            self.assertEqual(len(manifest['excluded']),1)
            self.assertEqual(manifest['videos'],[])

    def test_qa_five_states_never_pass_without_real_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            tl=timeline(d);p=Path(d)/'C.mp4';p.write_bytes(b'qa fixture')
            probe={'duration':7,'video':{'codec':'h264','pix_fmt':'yuv420p','width':1080,'height':1920,'fps':30},
                   'audio':{'codec':'aac','sample_rate':48000}}
            with patch.object(Q.shutil,'which',return_value='fixture'),patch.object(Q,'probe',return_value=probe),\
                 patch('hf_cli.decodes',return_value=(True,'')),patch.object(Q,'loudness',return_value={'mean_db':-16,'max_db':-2}),\
                 patch.object(Q,'frame_count',return_value=210),patch.object(Q,'black_segments',return_value=[]),\
                 patch.object(Q,'scene_changes',return_value=[]),patch.object(Q,'contact_sheet',return_value={'ok':True,'path':'fixture','times':[1]}),\
                 patch.object(Q,'rendered_text',return_value={'status':'UNVERIFIED'}):
                rep=Q.qa_video(p,tl,asr_words=timed(tl['concept_output']))
                self.assertEqual(rep['states'],dict(technical='PASS',copy='PASS',semantic='UNVERIFIED',text='UNVERIFIED',human='UNVERIFIED'))
                self.assertFalse(rep['pass'])
                rep=Q.qa_video(p,tl,asr_words=None)
                self.assertEqual(rep['states']['copy'],'UNVERIFIED')

    def test_actual_assembler_concept_stages_and_canonical_reuse(self):
        import vif_plan as P
        import vif_assemble as A
        import hf_cli as H
        import uuid
        from core import write_json,read_json
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            plan=P.plan_concepts([{'label':'A','concept':'C01','recipe':'ugc_presenter_sandwich'},
                                  {'label':'C','base':'A','change':{'brand':'on'}}],root/'out',root/'state')
            bd=Path(plan['batches'][0]['dir']);batch=read_json(bd/'batch.json');outputs=read_json(bd/'outputs.json')
            media={};(bd/'media').mkdir()
            journal=H.J.load_jobs(bd,H._mini(batch))
            for st in batch['items']:
                if st.get('reuse_of') is not None: continue
                p=bd/'media'/st['id'];p.write_bytes(st['id'].encode())
                jid=str(uuid.uuid4())
                journal['jobs'][str(st['index'])]={'status':'completed','job_id':jid,
                     'url':'https://cdn.example.test/fixture','attempts':[],'media_sha256':E.sha256_file(p)}
                media[str(st['index'])]={'path':str(p.relative_to(bd)),'sha256':E.sha256_file(p),'rights':'own_generated',
                     'input_sha256':st['input_sha256'],'job_id':jid,'bytes':p.stat().st_size,'probe':{'fixture':True}}
            H.J.save_jobs(bd,journal,{it['index'] for it in batch['items']})
            write_json(bd/'media.json',media)
            def probe(path):
                dur=4 if 'voice_b' in str(path) else 2 if 'voice_c' in str(path) or 'lipsync_c' in str(path) else 1
                return {'duration':dur,'video':{'width':1080,'height':1920},'audio':{'codec':'aac'}}
            with patch.object(E,'probe',side_effect=probe):
                tpl,inputs=A.build_inputs(bd,outputs[1])
                self.assertEqual(tpl,'sandwich')
                self.assertEqual(set(inputs['beat_media']),{'problem','pain','mechanism','offer'})
                self.assertIn(outputs[0]['id'],inputs['segments'][0]['path'])
                def render(tl,out):
                    self.assertEqual(E.validate_timeline(tl),[])
                    self.assertEqual(tl['styles']['captions']['font'],'Geist')
                    return {'video':str(Path(out)/'C.mp4')}
                with patch.object(E,'render_audio_mix',return_value=str(root/'mix.wav')),patch.object(E,'render',side_effect=render),\
                     patch.object(Q,'qa_video',return_value={'pass':False,'checks':[],'states':{'human':'UNVERIFIED'}}):
                    rep=A.assemble(bd,outputs[1]['id'],asr=lambda *args:{'words':timed(outputs[1])})
                    self.assertFalse(rep['qa']['pass'])
                # Refuse changed source bytes despite matching source record metadata.
                first=next(iter(media.values()));(bd/first['path']).write_bytes(b'changed')
                with self.assertRaisesRegex(A.AssembleError,'hash'): A.build_inputs(bd,outputs[1])


class RenderedROI(unittest.TestCase):
    def test_windows_ocr_clean_and_duplicated_rendered_frame(self):
        # Skip only if Windows OCR is unavailable, never because ffmpeg is blocked.
        import struct,zlib
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'engine.png'
            def chunk(tag,data): return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data))
            p.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',300,100,8,2,0,0,0))+
                          chunk(b'IDAT',zlib.compress((b'\0'+b'\xff'*900)*100))+chunk(b'IEND',b''))
            if T.ocr(p) is None: self.skipTest('Windows en-US OCR unavailable')
            for text,expected_state in [('CHECK EMAIL FREE','PASS'),('CHECK EMAIL EMAIL FREE','FAIL')]:
                tl={'canvas':{'width':1080,'height':1920},'styles':B.styles(B.snapshot(planned()['effective_snapshot']['resolved']['brand'])),
                    'captions':{'cues':[]},'overlays':[{'text':text,'start':0,'end':1,'style':'hook','pos':[540,380]}]}
                ass=Path(d)/'timeline.ass';E.write_ass(tl,ass)
                p=Path(d)/'render.mp4'
                fonts = Path(d)/'fonts';fonts.mkdir(exist_ok=True)
                B.copy_fonts({},fonts)
                subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','color=white:s=1080x1920:r=30:d=1',
                                '-vf','subtitles=timeline.ass:fontsdir=fonts',
                                '-c:v','libx264','-pix_fmt','yuv420p',p.name],cwd=d,check=True)
                result=T.check_frame(p,.5,[60,250,960,300],'CHECK EMAIL FREE',Path(d)/'roi.png')
                self.assertEqual(result['status'],expected_state,result)


if __name__=='__main__': unittest.main()


class VideoOcrConfusionScope(unittest.TestCase):
    """Claude 03.10: Geist 'AI' read as 'Al' passes; long critical words stay exact."""

    def test_short_label_token_tolerates_i_l(self):
        self.assertEqual(T.compare_frame('Actor portrayal · AI-generated', ['Actor portrayal · Al-generated'])['status'], 'PASS')

    def test_long_word_i_l_still_fails(self):
        self.assertEqual(T.compare_frame('CHECK EMAIL FREE', ['CHECK EMALL FREE'])['status'], 'FAIL')
        self.assertEqual(T.compare_frame('AI AI', ['AI Al Al'])['status'], 'FAIL')
