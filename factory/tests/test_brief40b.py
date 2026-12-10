"""Behavioral counterexamples from r3. External responses are fixtures, never live calls."""
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import subprocess
import unittest
from unittest.mock import patch
from factory.tests.test_brief38 import Base
from factory.tests.test_lessons_statics import Statics
from factory.tests.test_lessons_video import Prompts
from factory.tests.test_imagecheck import png
from core import read_json,write_json
from lesson_models import digest,sha
import physical_hook as P
import video_prompts as V
import lesson_research as R
import lesson_workflows as W
import lesson_avatar as A


def script_answer(*args,**kwargs):
    texts=['Well, I checked my phone.','I mean, I checked the number.','We send removal requests for you.','Re-checked every 30 days','See how it works']
    return dict(sections=[dict(role=r,text=t) for r,t in zip(A.STRUCTURE,texts)],ctas=['Take the free check','See how it works','Check your phone now'],captions=['I checked my phone','I checked the number'],room_acoustics='quiet kitchen',self_correction=1)


class Brief40(Base):
    approved=Statics.approved

    def test_timeline_every_action_positive_and_no_overlap(self):
        for n in range(2,6):
            for seconds in range(3,16):
                spec=dict(Prompts().spec(),duration=seconds,beats=['causal action '+str(i) for i in range(n)])
                result=V.build('seedance_2_0',spec)
                self.assertTrue(all(r['end']>r['start'] for r in result['timeline']))
                self.assertTrue(all(a['end']==b['start'] for a,b in zip(result['timeline'],result['timeline'][1:])))
                self.assertEqual(result['timeline'][-1]['end'],seconds)

    def test_full_contract_and_preflight_missing_fields(self):
        spec=Prompts().spec();spec.update(mode='t2v',references=[])
        for field in ('subject','scene','style','framing','lighting'):spec[field]=field+' unique visual direction'
        result=V.build('kling3_0',spec,media={})
        self.assertTrue(result['preflight']['ok'])
        for field in ('subject','scene','style','framing','lighting'):
            self.assertIn(spec[field],result['prompt'])
            bad=deepcopy(spec);bad.pop(field)
            failed=V.build('kling3_0',bad,media={})
            self.assertFalse(failed['preflight']['ok'])
            self.assertFalse(failed['preflight']['results'][field]['ok'])
        bad=dict(spec,invariants=['one','two','three'])
        self.assertFalse(V.build('seedance_2_0',bad)['preflight']['ok'])

    def test_filtered_physical_hooks_and_shortfall(self):
        for angle in P.TRIGGERS:
            result=P.start(angle)
            self.assertTrue(all(all(h['visual_scores'].values()) for h in result['hooks']))
            self.assertTrue(all(all(P.hook_scores(angle,h['text']).values()) for h in result['hooks']))
            if len(result['hooks'])<7:self.assertEqual(result['hook_shortfall']['available'],len(result['hooks']))

    def card(self):return P.lock('spam_calls',P.start('spam_calls')['hooks'][0]['id'],'paper_press')

    def qc_answer(self,card):
        return dict(checks={k:True for k in P.QC_CHECKS},contract=deepcopy(card['motion_contract']),keep=['exact headline','object count'],risk=[],blocking=[],cosmetic=[],grade='GREEN')

    def test_actual_geometry_camera_and_equivalent_wording(self):
        card=self.card();frame=self.root/'frame.png';frame.write_bytes(png(9,16))
        answer=self.qc_answer(card)
        answer['contract'].update(vector='vertically downward towards the table',contact='one visible lower right blank corner',camera='dolly',protected_zone='upper left face away from lower right corner')
        result=P.qc(card,frame,self.state,runner=lambda *a,**k:deepcopy(answer))
        self.assertEqual(result['status'],'PASS')
        self.assertIn('one slow forward dolly',result['video_handoff']['prompt'])
        self.assertIn('lower right blank corner',result['video_handoff']['prompt'])
        self.assertIn('upper left face',result['video_handoff']['prompt'])
        rotated=deepcopy(answer)
        rotated['contract'].update(start='intact undamaged paper card upright against a vertical support',support_plane='vertical',vector='towards the left')
        rotated_result=P.qc(card,frame,self.state,runner=lambda *a,**k:rotated)
        self.assertEqual(rotated_result['status'],'PASS')
        self.assertIn('moves towards the left',rotated_result['video_handoff']['prompt'])
        for key,value in [('contact','hidden behind the object'),('vector','upward and downward'),('end','the object teleports into a flower')]:
            bad=deepcopy(answer);bad['contract'][key]=value
            result=P.qc(card,frame,self.state,runner=lambda *a,**k:bad)
            self.assertEqual(result['status'],'FIX FIRST')
        bad=deepcopy(answer);bad['contract']['actuator']='one stamp and another probe'
        self.assertEqual(P.qc(card,frame,self.state,runner=lambda *a,**k:bad)['status'],'FIX FIRST')

    def test_empirical_override_complexity_but_never_physics(self):
        card=self.card();card['complexity']['materials']=2
        self.assertEqual(P.grade(card)['grade'],'RED')
        card['empirical']=dict(kind='user_report',reported_by='max',statement='Fixture user report: this mechanism worked',note='same geometry',
          contract_sha256=digest({k:card[k] for k in ('motion_contract','complexity','object','material','text_method')}),
          invariants_sha256=digest(dict(invariants=card['invariants'],protected_zone=card['protected_zone'],camera=card['camera'])))
        result=P.grade(card)
        self.assertEqual(result['grade'],'GREEN')
        self.assertTrue(result['proven'])
        self.assertIn(card['hook'],P.image_prompt(card))
        bad=deepcopy(card);bad['invariants'].append('different text')
        with self.assertRaises(ValueError):P.grade(bad)
        bad=deepcopy(card);bad['motion_contract']['contact']='hidden contact';bad['empirical']['contract_sha256']=digest({k:bad[k] for k in ('motion_contract','complexity','object','material','text_method')})
        self.assertEqual(P.grade(bad)['grade'],'RED')

    def test_grid_cosmetic_titles_cannot_hide_same_content(self):
        import lessons_grids as G
        from prompt_builder import load_presets
        p=load_presets();rows=G.example_set(p,'spam_calls')
        self.assertEqual(G.check_set(rows,p),[])
        for i,row in enumerate(rows):
            row.update(tiles=deepcopy(rows[1]['tiles']),hook_id=rows[1]['hook_id'],angle=rows[1]['angle'],awareness=rows[1]['awareness'])
            for tile in row['tiles']:
                if not tile.get('dominant'):tile['title']='Block calls '+str(i)
        result=G.check_set(rows,p)
        self.assertTrue(any('content' in error for error in result))
        rows=G.example_set(p,'spam_calls');rows[0]['framework'],rows[5]['framework']=rows[5]['framework'],rows[0]['framework']
        self.assertTrue(any('framework' in error for error in G.check_set(rows,p)))

    def test_persona_reasoning_reaches_prompt_with_source(self):
        import explore
        result=explore.plan(4,no_refs=True,out=self.out,state=self.state)
        for item in result['items']:
            reason=item['research'];self.assertEqual(reason['persona'],reason['transformation']['persona'])
            self.assertEqual(len(reason['benefit_chain']['so_what']),3)
            self.assertIn(json.dumps(reason['benefit_chain']['emotional'])[1:-1].replace('\\u2014','—'),item['prompt'])
            self.assertIn('transformation',item['prompt'])
            self.assertIn('hypothesis',item['prompt'])
        person=R.context()['personas'][0]['transformation'];chain=R.context()['benefit_chains'][0]
        self.assertTrue(R.validate_reasoning(person,chain,'P1'))
        for bad in [dict(chain,emotional=''),dict(chain,so_what=chain['so_what'][:2])]:
            with self.assertRaises(ValueError):R.validate_reasoning(person,bad,'P1')
        with self.assertRaises(ValueError):R.validate_reasoning(person,chain,'P2')

    def test_grid_paraphrases_share_causal_arguments_not_only_tokens(self):
        import lessons_grids as G
        from prompt_builder import load_presets
        p=load_presets();rows=G.example_set(p,'spam_calls')
        rows[0]['tiles']=deepcopy(rows[1]['tiles'])
        paraphrases=['They rotate phone numbers. The listing remains.','Scammers disregard the list.',
                     'Answering confirms an active number.','Your listings reappear monthly.']
        for tile,line in zip([t for t in rows[0]['tiles'] if not t.get('dominant')],paraphrases):tile['lines']=[line]
        result=G.check_set(rows,p)
        self.assertTrue(any('content arguments' in error for error in result))

    def test_quality_repetition_evidence_and_separate_meta(self):
        bad=R.assess({'hook':'Phone phone phone','sub':'You you you'},primary_text='Guaranteed to stop every call')
        self.assertFalse(bad['copy']['clear']['ok'])
        self.assertFalse(bad['primary_text']['credible']['ok'])
        from prompt_builder import load_presets
        cp={'hook':load_presets()['hooks'][0]['text'],'sub':load_presets()['angles']['spam_calls']['short_promise']}
        spec=dict(copy=cp,primary_text=cp['hook'])
        seen=[]
        def runner(prompt,*args,**kwargs):
            seen.append(prompt)
            checks={k:dict(ok=True,reason='The bank copy identifies a concrete problem and supported check',copy_excerpt=cp['hook'],evidence_excerpt='dossier_reasoning_hypothesis') for k in R.quality({})}
            chain=R.context()['benefit_chains'][0]
            steps=[dict(question='So What?',answer=t,evidence_excerpt=t) for t in chain['so_what']]
            steps[-1]['emotional_result']=chain['emotional']
            return dict(parts={'creative':deepcopy(checks),'primary_text':deepcopy(checks)},steps=steps)
        result=R.semantic_assess(spec,self.state,runner=runner)
        self.assertEqual(set(result['parts']),{'creative','primary_text'})
        self.assertEqual(len(result['steps']),3)
        self.assertFalse(result['copy_approved'])
        self.assertIn('emotional result',seen[0])
        def missing_emotion(*a,**kw):
            answer=runner(*a,**kw);answer['steps'][-1].pop('emotional_result');return answer
        with self.assertRaises(ValueError):R.semantic_assess(spec,self.state,runner=missing_emotion)

    def test_all_captured_image_ratios_are_recognized(self):
        from imagecheck import ratio_of
        facts=read_json(Path(__file__).parents[1]/'HIGGSFIELD-FACTS-2026-10-08.json')
        for ratio in facts['L1.25_image_edit_ratio']['nano_banana_2']['aspect_ratios']:
            if ratio=='auto':continue
            w,h=map(int,ratio.split(':'));self.assertEqual(ratio_of(w*100,h*100),ratio)

    def test_short_bank_validation_and_real_plan_selection(self):
        from prompt_builder import load_presets
        p=load_presets();bank=W.short_bank(p)
        self.assertTrue(W.validate_bank(bank,p))
        self.assertTrue(40<=len(bank['rows'])<=80)
        result=W.short_plan(4,self.out,self.state,bank)
        self.assertTrue(all(i['hook_id'] in {r['id'] for r in bank['rows']} for i in result['items']))
        for edit in ('count','text','tags','draft'):
            bad=deepcopy(bank);presets=deepcopy(p)
            if edit=='count':bad['rows']=bad['rows'][:39]
            elif edit=='text':bad['rows'][0]['text']='altered unapproved copy'
            elif edit=='tags':bad['rows'][0]['awareness']=[]
            else:next(h for h in presets['hooks'] if h['id']==bad['rows'][0]['id'])['status']='draft'
            with self.assertRaises(ValueError):W.validate_bank(bad,presets)

    def test_experiment_requires_comparable_results_and_human_transition(self):
        spec=dict(stage='hook',frozen=dict(angle='spam_calls',format='static',offer='same'),variants=['H001','H002'],question='Which hook?',decision_rule='Max reviews comparable first-payment results')
        result=W.experiment(spec)
        self.assertIsNone(result['winner'])
        self.assertTrue(all(row['offer']=='same' for row in result['rows']))
        with self.assertRaises(ValueError):W.experiment(dict(spec,variants=[dict(hook='H001',offer='changed'),'H002']))
        with self.assertRaises(ValueError):W.advance(result,{},['spam_calls','data_brokers'])
        decision=dict(plan_sha256=result['plan_sha256'],rule=spec['decision_rule'],evidence='Fixture reviewed report',approved_by='max',winner='H001',results=[dict(variant=v,spend=300,events=3,source='fixture.csv',slice={'geo':'US','event':'first payment','window':'same'}) for v in spec['variants']])
        advanced=W.advance(result,decision,['spam_calls','data_brokers'])
        self.assertEqual(advanced['stage'],'angle')
        self.assertEqual(advanced['frozen']['hook'],'H001')
        decision['results'][1]['slice']['geo']='UK'
        with self.assertRaises(ValueError):W.advance(result,decision,['spam_calls','data_brokers'])

    def test_speaker_pause_choice_and_context_specific_profiles(self):
        calls=[]
        def runner(prompt,*a,**k):calls.append(prompt);return script_answer()
        options=A.draft('spam_calls','not sure',self.state,runner=runner)
        self.assertEqual(calls,[])
        self.assertNotIn('sections',options)
        self.assertEqual(len(options['speakers']),3)
        changed=A.draft('spam_calls','not sure',self.state,brief={'product':'different product','audience':'adults 40-50'},runner=runner)
        self.assertNotEqual(options['speakers'],changed['speakers'])
        result=A.select_speaker(options,1,self.state,runner=runner)
        self.assertEqual(result['speakers'],[options['speakers'][1]])
        self.assertIn(options['speakers'][1]['description'],calls[0])
        self.assertEqual([s['role'] for s in result['sections']],A.STRUCTURE)
        with self.assertRaises(ValueError):A.approve(options,'fixture approval')

    def test_subtle_real_prompt_has_three_motions(self):
        import lesson_local as Z
        _,_,source=self.approved()
        result=Z.subtle(source['id'],self.out,self.state,self.out,self.state)
        prompt=result['items'][0]['prompt']
        for phrase in ('gentle push-in','slight parallax','soft lighting shift','hero identity','exact text'):self.assertIn(phrase,prompt)
        self.assertEqual(result['planning_status'],'quote_required')

    def test_image_edit_ratio_fetch_and_next_source(self):
        import lesson_models as M
        import hf_cli,jobs
        import lessons_static as S
        _,_,source=self.approved();source_id=source['id']
        for ratio,w,h in [('16:9',32,18),('4:5',24,30)]:
            result=M.image_edit(source_id,'nano_banana_2','Change canvas',self.out,self.state,self.out,self.state,target_ratio=ratio)
            self.assertEqual(result['items'][0]['params']['aspect_ratio'],ratio)
            bdir=Path(result['path']).parent
            journal=jobs.load_jobs(bdir,hf_cli._mini(result));_,attempt=jobs.register_attempt(journal,[0],jobs.evidence_map(hf_cli._mini(result),{},None))
            jobs.merge_rows(journal,[dict(index=0,job_id='aaaaaaaa-0000-4000-8000-000000000000',status='completed',url='https://example.test/edit.png')],{0},for_attempt=attempt);jobs.save_jobs(bdir,journal,{0})
            with patch.object(hf_cli,'ffprobe',return_value={'video':{}}),patch.object(hf_cli,'decodes',return_value=(True,'')):
                fetched=hf_cli.fetch_batch(bdir,download=lambda url,dest:dest.write_bytes(png(w,h)),state=self.state,log=lambda *a:None)
            target=fetched['static_sources'][0];batch=read_json(Path(target['batch'])/'batch.json');rec=read_json(self.state/'registry.json')['items'][target['id']]
            self.assertEqual(batch['items'][0]['ratio'],ratio)
            self.assertEqual(batch['items'][0]['effective_snapshot']['ratio'],ratio)
            self.assertEqual(rec['ratio'],ratio)
            self.assertIsNone(rec['verdict'])
            code,_,err=self.cli('verdict','--batch',target['batch'],'--id',target['id'],'--v','approve');self.assertEqual(code,0,err)
            source_id=target['id']
        with self.assertRaises(ValueError):M.image_edit(source_id,'flux_kontext','Change canvas',self.out,self.state,self.out,self.state,target_ratio='4:5')

    def test_critic_detects_lesson_failure_despite_profile_match(self):
        import lessons_static as S
        bdir,batch,_=self.approved();prompts=[]
        def runner(prompt,*a,**kw):
            prompts.append(prompt)
            return dict(warnings=['lesson safe zone violated'],fix_ru='Move text',lesson_checks={'L1.6':False},defects=[dict(criterion='L1.6',defect='text touches hand',observation='lower right headline covers fingers; style matches profile')])
        result=S.critic(bdir,self.state,runner=runner)
        self.assertFalse(result[0]['lesson_checks']['L1.6'])
        self.assertEqual(result[0]['defects'][0]['criterion'],'L1.6')
        self.assertTrue(result[0]['rubric'][0]['source_sha256'])
        self.assertIn('LESSON RUBRIC',prompts[0])
        self.assertTrue(result[0]['advisory'])

    def test_voice_design_ready_id_and_room_filter(self):
        import lesson_voice as Q
        row=A.approve(A.draft('spam_calls','neighbor',self.state,runner=script_answer),'Fixture Max script approval')
        spec=dict(script=row,params=dict(voice_type='element',voice_id='fixture-user-voice',instruction='calm, measured delivery',language='en',seed=12,batch_size=1),room='kitchen',enhance=True,denoise=True)
        result=Q.voice_plan(spec,self.out,self.state)
        self.assertEqual(result['items'][0]['params']['voice_id'],'fixture-user-voice')
        self.assertTrue(result['items'][0]['params']['instruction'].startswith('calm, measured delivery'))
        self.assertIn('Performance score',result['items'][0]['params']['instruction'])
        self.assertEqual(result['planning_status'],'quote_required')
        self.assertIn('aecho',result['voice_workflow']['local_filter'])
        self.assertIn('afftdn',result['voice_workflow']['local_filter'])
        for bad in (dict(spec,params=dict(spec['params'],seed=65536)),dict(spec,params=dict(spec['params'],emotion='unsupported')),dict(spec,params=dict(spec['params'],voice_id='')),dict(spec,model='create_voice')):
            with self.assertRaises(ValueError):Q.voice_plan(bad,self.out,self.state)

    def test_style_preset_snapshot_unknown_and_route_fail_closed(self):
        import lesson_presets as S
        _,_,item=self.approved();preset=S.catalog()['items'][0]
        spec=dict(preset_id=preset['id'],route='execute_preset',source_id=item['id'],source_out=str(self.out),source_state=str(self.state))
        # The newer captured Canvas contract requires video; the old PNG example must fail.
        self.assertEqual(preset['schema_status'],'captured')
        with self.assertRaises(ValueError):S.plan(spec,self.out,self.state)
        with self.assertRaises(ValueError):S.plan(dict(spec,preset_id='unknown'),self.out,self.state)
        with self.assertRaises(ValueError):S.plan(dict(spec,model='nano_banana_2'),self.out,self.state)

    def test_seedance_three_requests_one_axis_and_same_assets(self):
        frame=self.root/'frame.png';frame.write_bytes(png(9,16))
        spec=dict(request=dict(model='seedance_2_0',prompt_spec=Prompts().spec(),media={'image_references':[str(frame)]}),axis='camera',values=['locked','dolly','pan'])
        result=W.video_experiment(spec,self.out,self.state)
        self.assertEqual(len(result['plans']),3)
        self.assertTrue(all(p['planning_status']=='quote_required' for p in result['plans']))
        self.assertTrue(all(p['items'][0]['bound_media']==result['assets'] for p in result['plans']))
        normalized=[]
        for req in result['requests']:
            req=deepcopy(req);req['prompt_spec'].pop('camera');normalized.append(req)
        self.assertEqual(normalized,[normalized[0]]*3)
        with self.assertRaises(ValueError):W.video_experiment(dict(spec,axis='seed'),self.out,self.state)

    def test_seedance_collect_binds_qc_to_each_result_and_revises_defect(self):
        import hf_cli,jobs
        frame=self.root/'frame.png';frame.write_bytes(png(9,16))
        exp=W.video_experiment(dict(request=dict(model='seedance_2_0',prompt_spec=Prompts().spec(),media={'image_references':[str(frame)]}),axis='camera',values=['locked','dolly','pan']),self.out,self.state)
        for i,plan in enumerate(exp['plans']):
            bdir=Path(plan['path']).parent;file=bdir/'clip.mp4';file.write_bytes(('fixture video '+str(i)).encode())
            journal=jobs.load_jobs(bdir,hf_cli._mini(plan));_,attempt=jobs.register_attempt(journal,[0],jobs.evidence_map(hf_cli._mini(plan),{},None))
            job=f'{i:08x}-0000-4000-8000-000000000000'
            jobs.merge_rows(journal,[dict(index=0,job_id=job,status='completed',url='https://example.test/clip.mp4')],{0},for_attempt=attempt);jobs.save_jobs(bdir,journal,{0})
            write_json(bdir/'media.json',{'0':dict(path='clip.mp4',sha256=sha(file),job_id=job)})
        prompts=[]
        def runner(prompt,*a,**kw):
            prompts.append(prompt)
            return dict(checks=dict(continuity=True,readable_text=False,causal_motion=True,final_hold=True),defects=[dict(criterion='readable_text',observation='headline blurs in middle frame',fix='reduce motion around headline')],keep=['same object','visible contact'])
        result=W.collect_experiment(exp,self.state,runner=runner,extractor=lambda *a:[frame]*4)
        self.assertEqual(len(result['reviews']),3)
        self.assertEqual(len(set(prompts)),1)
        self.assertEqual(len({r['video_sha256'] for r in result['reviews']}),3)
        self.assertIn('reduce motion around headline',result['revision']['prompt'])
        self.assertEqual(result['human_verdict'],'pending')
        changed=deepcopy(exp);changed['values'][0]='handheld'
        with self.assertRaises(ValueError):W.collect_experiment(changed,self.state,runner=runner)

    def test_reveal_render_command_timeline_and_pending_verdict(self):
        import lesson_local as Z
        _,_,source=self.approved();commands=[]
        def run(cmd):commands.append(cmd);Path(cmd[-1]).write_bytes(b'fixture encoded result')
        info=dict(format=dict(duration='3'),streams=[dict(codec_type='video',width=1080,height=1920,codec_name='h264')])
        with patch('creative_control.tixu_zoom.tool',return_value='ffmpeg'),patch('creative_control.tixu_zoom.run',side_effect=run),patch('creative_control.tixu_zoom.probe',return_value=info):
            result=Z.reveal_ending(source['id'],{'text':[.1,.1,.8,.3],'logo':[.2,.7,.6,.2]},self.out,self.state,self.out,self.state)
        self.assertEqual(result['items'][0]['timeline'][-1],dict(role='hold',start=1.2,end=3))
        self.assertEqual(result['items'][0]['verdict'],'pending')
        filters=commands[0][commands[0].index('-filter_complex')+1]
        self.assertIn('fade=t=in:st=0:d=0.6:alpha=1',filters)
        self.assertIn('fade=t=in:st=0.6:d=0.6:alpha=1',filters)

    def test_concat_preserves_speech_input_and_synthesizes_only_missing_audio(self):
        import lesson_local as Z
        _,_,source=self.approved();clips=[self.root/'speech.mp4',self.root/'silent.mp4'];commands=[]
        for clip in clips:clip.write_bytes(b'fixture clip')
        def probe(file):
            if Path(file)==clips[0]:return dict(format=dict(duration='1.4'),streams=[dict(codec_type='video'),dict(codec_type='audio')])
            if Path(file)==clips[1]:return dict(format=dict(duration='2.1'),streams=[dict(codec_type='video')])
            return dict(format=dict(duration='5.5'),streams=[dict(codec_type='video',width=1080,height=1920,codec_name='h264'),dict(codec_type='audio')])
        def run(cmd):commands.append(cmd);Path(cmd[-1]).write_bytes(b'fixture concatenated media')
        with patch('creative_control.tixu_zoom.tool',return_value='ffmpeg'),patch('creative_control.tixu_zoom.run',side_effect=run),patch('creative_control.tixu_zoom.probe',side_effect=probe):
            result=Z.concat_parts(clips,source['id'],self.out,self.state,self.out,self.state)
        self.assertEqual(result['items'][0]['verdict'],'pending')
        self.assertEqual([r['path'] for r in result['items'][0]['inputs'][1:]],[str(c.resolve()) for c in clips])
        filters=commands[0][commands[0].index('-filter_complex')+1]
        self.assertIn('[0:a]aresample=48000',filters)
        self.assertIn('atrim=duration=1.4',filters)
        self.assertIn('anullsrc=r=48000:cl=stereo,atrim=duration=2.1',filters)
        self.assertIn('[v0][a0][v1][a1][v2][a2]concat=n=3:v=1:a=1',filters)


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'ffmpeg/ffprobe unavailable: real speech, reveal pixels and room-filter integrations require local binaries; no download')
class Media40(Base):
    def approved(self, method=None):
        import explore as E
        plan=E.plan(8,no_refs=True,out=self.out,state=self.state)
        batch=E.save_plan(plan,self.out,self.state)
        bdir=self.out/batch['batch_id'];self.delivered(bdir,batch)
        selected=next(i for i in batch['items'] if i.get('persona') and i['ratio']=='9:16')
        code,_,err=self.cli('verdict','--batch',str(bdir),'--id',selected['id'],'--v','approve')
        self.assertEqual(code,0,err)
        return bdir,batch,selected

    def delivered(self,bdir,batch):
        # Visible synthetic ending with bank text and fixed logo placement.
        canvas=self.root/'test-ending.png'
        self.ff('-y','-f','lavfi','-i','color=white:s=1080x1920',
          '-vf',"drawtext=text='Re-checked every 30 days':fontsize=54:fontcolor=black:x=130:y=250,drawtext=text='PersProtect':fontsize=64:fontcolor=black:x=230:y=1440",'-frames:v','1',canvas)
        with patch('factory.tests.test_brief38.png',return_value=canvas.read_bytes()):super().delivered(bdir,batch)

    def ff(self,*args):
        return subprocess.run([shutil.which('ffmpeg'),'-v','error',*map(str,args)],check=True,stdout=subprocess.PIPE).stdout

    def test_room_filter_changes_decoded_samples_and_preserves_duration(self):
        import lesson_voice as Q
        from creative_control.tixu_zoom import probe
        source=Path(__file__).parent/'fixtures/review18/fixtures/VIV_003.voice_a.aed3f3ad.mp3'
        dest=self.root/'room.wav';result=Q.room_audio(source,dest,'phone_call',True)
        self.assertEqual(result['filter'],Q.audio_filter('phone_call',True))
        self.assertAlmostEqual(float(probe(source)['format']['duration']),float(probe(dest)['format']['duration']),delta=.15)
        before=self.ff('-i',source,'-ar','8000','-ac','1','-f','s16le','pipe:1')
        after=self.ff('-i',dest,'-ar','8000','-ac','1','-f','s16le','pipe:1')
        self.assertNotEqual(before,after)

    def test_concat_real_speech_silence_order_and_ending(self):
        import lesson_local as Z
        from creative_control.tixu_zoom import probe
        import array,math
        _,_,source=self.approved()
        speech=Path(__file__).parent/'fixtures/review18/fixtures/VIV_003.voice_a.aed3f3ad.mp3'
        speech_duration=float(probe(speech)['format']['duration'])
        clips=[self.root/'speech.mp4',self.root/'second-speech.mp4',self.root/'silent.mp4']
        self.ff('-y','-f','lavfi','-i',f'color=red:s=108x192:r=30:d={speech_duration}','-i',speech,'-map','0:v','-map','1:a','-c:v','libx264','-c:a','aac','-t',speech_duration,clips[0])
        second_duration=1.7
        self.ff('-y','-f','lavfi','-i',f'color=green:s=108x192:r=30:d={second_duration}','-ss','0.4','-i',speech,'-map','0:v','-map','1:a','-c:v','libx264','-c:a','aac','-t',second_duration,clips[1])
        self.ff('-y','-f','lavfi','-i','color=blue:s=108x192:r=30:d=1.3','-c:v','libx264',clips[2])
        first_duration=float(probe(clips[0])['format']['duration'])
        second_duration=float(probe(clips[1])['format']['duration'])
        result=Z.concat_parts(clips,source['id'],self.out,self.state,self.out,self.state)
        item=result['items'][0];dest=self.out/result['batch_id']/item['file'];info=probe(dest)
        self.assertAlmostEqual(float(info['format']['duration']),first_duration+second_duration+3.3,delta=.15)
        video=next(s for s in info['streams'] if s['codec_type']=='video')
        self.assertEqual((video['width'],video['height']),(1080,1920))
        self.assertTrue(any(s['codec_type']=='audio' for s in info['streams']))
        self.assertEqual(item['verdict'],'pending')
        self.assertEqual(len(item['inputs']),4)
        def samples(path,seconds,offset=0):
            data=array.array('h');data.frombytes(self.ff('-i',path,'-ss',offset,'-t',seconds,'-ar','8000','-ac','1','-f','s16le','pipe:1'));return data
        a,b=samples(clips[0],speech_duration),samples(dest,speech_duration)
        n=min(len(a),len(b));corr=sum(a[i]*b[i] for i in range(n))/math.sqrt(sum(x*x for x in a[:n])*sum(x*x for x in b[:n]))
        self.assertGreater(corr,.95,'speech samples and their timing survive concat')
        # Use the actual first clip duration, including its encoded frame boundary.
        a,b=samples(clips[1],1.3),samples(dest,1.3,first_duration)
        n=min(len(a),len(b));corr=sum(a[i]*b[i] for i in range(n))/math.sqrt(sum(x*x for x in a[:n])*sum(x*x for x in b[:n]))
        self.assertGreater(corr,.95,'second speech survives the join')
        silent=samples(dest,.6,first_duration+second_duration+.4)
        self.assertLess(math.sqrt(sum(v*v for v in silent)/len(silent)),8,'silent part stays silent')
        red=self.ff('-ss','0.2','-i',dest,'-frames:v','1','-vf','scale=1:1','-pix_fmt','rgb24','-f','rawvideo','pipe:1')
        green=self.ff('-ss',first_duration+.4,'-i',dest,'-frames:v','1','-vf','scale=1:1','-pix_fmt','rgb24','-f','rawvideo','pipe:1')
        blue=self.ff('-ss',first_duration+second_duration+.4,'-i',dest,'-frames:v','1','-vf','scale=1:1','-pix_fmt','rgb24','-f','rawvideo','pipe:1')
        self.assertGreater(red[0],red[2]+100);self.assertGreater(blue[2],blue[0]+100)
        self.assertGreater(green[1],green[0]+70)
        end=self.ff('-ss',first_duration+second_duration+2.5,'-i',dest,'-frames:v','1','-vf','scale=16:16','-pix_fmt','rgb24','-f','rawvideo','pipe:1')
        expected=self.ff('-i',item['source_file'],'-frames:v','1','-vf','scale=16:16','-pix_fmt','rgb24','-f','rawvideo','pipe:1')
        self.assertLess(sum(abs(a-b) for a,b in zip(end,expected))/len(expected),8)

    def test_reveal_intermediate_regions_final_pixels_and_hold(self):
        import lesson_local as Z
        _,_,source=self.approved()
        result=Z.reveal_ending(source['id'],{'text':[.1,.1,.8,.3],'logo':[.2,.7,.6,.2]},self.out,self.state,self.out,self.state)
        item=result['items'][0];dest=self.out/result['batch_id']/item['file']
        def frame(t):return self.ff('-ss',t,'-i',dest,'-frames:v','1','-vf','scale=32:32','-pix_fmt','rgb24','-f','rawvideo','pipe:1')
        early,middle,final,hold=map(frame,('0.03','0.5','1.5','2.5'))
        self.assertNotEqual(early,middle);self.assertNotEqual(middle,final)
        self.assertLess(sum(abs(a-b) for a,b in zip(final,hold))/len(final),2)
        expected=self.ff('-i',item['source_file'],'-frames:v','1','-vf','scale=32:32','-pix_fmt','rgb24','-f','rawvideo','pipe:1')
        self.assertLess(sum(abs(a-b) for a,b in zip(final,expected))/len(expected),8)

    def test_reveal_real_ocr_and_logo_position(self):
        import lesson_local as Z
        import textcheck as T
        _,_,source=self.approved()
        result=Z.reveal_ending(source['id'],{'text':[.1,.1,.8,.3],'logo':[.2,.7,.6,.2]},self.out,self.state,self.out,self.state)
        item=result['items'][0];dest=self.out/result['batch_id']/item['file']
        for t,expected in [('0.59',['Re-checked every 30 days']),('1.4',['Re-checked every 30 days','PersProtect']),('2.7',['Re-checked every 30 days','PersProtect'])]:
            frame=self.root/('ocr-'+t+'.png')
            self.ff('-y','-ss',t,'-i',dest,'-frames:v','1',frame)
            lines=T.ocr(frame)
            if lines is None:self.skipTest('Windows en-US OCR unavailable; pixel reveal integration is separate')
            self.assertEqual(T.compare_frame(' '.join(expected),lines)['status'],'PASS',(t,lines))
        # The final logo occupies exactly the supplied source region.
        crop='crop=648:384:216:1344,scale=64:38'
        actual=self.ff('-ss','1.4','-i',dest,'-frames:v','1','-vf',crop,'-pix_fmt','rgb24','-f','rawvideo','pipe:1')
        original=self.ff('-i',item['source_file'],'-frames:v','1','-vf',crop,'-pix_fmt','rgb24','-f','rawvideo','pipe:1')
        self.assertLess(sum(abs(a-b) for a,b in zip(actual,original))/len(original),8)


if __name__=='__main__':unittest.main()
