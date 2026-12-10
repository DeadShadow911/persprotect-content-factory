"""Fix2 regressions: real local PNGs, explicit OCR/provider doubles, no network."""
import argparse
from copy import deepcopy
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from factory.tests import test_brief51_edit as fixture
from core import read_json, write_json, load_registry
from lesson_models import digest, sha
import static_edit as E
import static_edit_pixels as P
from outputs import ready, cmd_verdicts
from export import select
from verdict_tx import commit


class Fix2(unittest.TestCase):
    for _name in ('setUp', 'approved', 'spec', 'planned', 'ocr', 'engine', 'changed', 'ui_spec', 'ui_engine'):
        locals()[_name] = getattr(fixture.Brief51Edit, _name)

    def ugc(self):
        self.parent,self.path=self.approved({})
        bdir=self.path.parent.parent
        batch=read_json(bdir/'batch.json');batch['items'][0].update(kind='ugc_reference',textless=True)
        write_json(bdir/'batch.json',batch)
        reg=load_registry(self.state);rec=reg['items'][self.parent['id']]
        rec.update(kind='ugc_reference',textless=True,verdict=None)
        write_json(self.state/'registry.json',reg)
        return bdir,batch,batch['items'][0]

    def test_ugc_general_verdict_import_export_requires_current_human_sha(self):
        bdir,batch,it=self.ugc();iid=it['id']
        for reviewer,reason in [('codex',''),('agent','approved'),('max','')]:
            with self.subTest(reviewer=reviewer,reason=reason):
                with self.assertRaises(ValueError):commit(batch,bdir,self.state,[iid],'approve',reason,reviewer)
        for verdict in (None,'reject','approve'):
            reg=load_registry(self.state);reg['items'][iid]['verdict']=verdict
            self.assertFalse(ready(reg['items'][iid],bdir)[0])
            self.assertEqual(select(batch,reg,bdir,'verified')[0],[])
        file=self.root/'import.json'
        args=argparse.Namespace(batch=str(bdir),state=str(self.state),out=str(self.out),file=str(file))
        job=load_registry(self.state)['items'][iid]['job_id']
        value=dict(v='approve',job=job,file_sha256=sha(self.path),reviewer='max',reason='Max viewed this UGC PNG')
        for extra in ({'reviewer':'codex'},{'reason':''},{'file_sha256':None},{'file_sha256':'wrong'}):
            write_json(file,{iid:dict(value,**extra)})
            self.assertNotEqual(cmd_verdicts(args),0)
        write_json(file,{iid:value});self.assertEqual(cmd_verdicts(args),0)
        reg=load_registry(self.state)
        self.assertTrue(ready(reg['items'][iid],bdir)[0])
        self.assertEqual(len(select(batch,reg,bdir,'verified')[0]),1)
        for field in ('verdict_reviewer','verdict_reason','verdict_file_sha256'):
            bad=deepcopy(reg);bad['items'][iid].pop(field)
            self.assertEqual(select(batch,bad,bdir,'verified')[0],[])
        P.write(self.path,(100,100,bytearray([0,0,0,255]*10000)))
        self.assertFalse(ready(reg['items'][iid],bdir)[0])

    def test_cp_empty_reason_still_works(self):
        bdir=self.path.parent.parent;batch=read_json(bdir/'batch.json')
        for reviewer in ('polina','vlad'):
            result=commit(batch,bdir,self.state,[self.parent['id']],'approve','',reviewer)
            self.assertEqual(result[self.parent['id']]['reason'],'')

    def ugc_contract(self):
        bdir,batch,it=self.ugc()
        it['effective_snapshot']['ugc_image']={'node':'synthetic-board-contract'}
        write_json(bdir/'batch.json',batch)
        reg=load_registry(self.state)
        reg['items'][it['id']]['effective_snapshot']=deepcopy(it['effective_snapshot'])
        write_json(self.state/'registry.json',reg)
        return bdir,batch,it

    def import_decision(self,bdir,it,**changes):
        rec=load_registry(self.state)['items'][it['id']]
        value=dict(v='approve',job=rec['job_id'],file_sha256=sha(bdir/rec['local_path']),
                   reviewer='max',reason='Max viewed this exact synthetic PNG')
        value.update(changes)
        file=self.root/'fix3-import.json';write_json(file,{it['id']:value})
        args=argparse.Namespace(batch=str(bdir),state=str(self.state),out=str(self.out),file=str(file))
        return cmd_verdicts(args)

    def assert_contract_refused(self,bdir,batch,it):
        rec=load_registry(self.state)['items'][it['id']]
        self.assertFalse(ready(rec,bdir)[0])
        for mode in ('ready','verified'):
            self.assertEqual(select(batch,load_registry(self.state),bdir,mode)[0],[])
        self.assertNotEqual(self.import_decision(bdir,it),0)
        self.assertEqual(load_registry(self.state)['items'][it['id']],rec)
        with self.assertRaises(ValueError):
            commit(batch,bdir,self.state,[it['id']],'approve','Max reviewed PNG','max')

    def test_fix3_removed_plan_kind_cannot_rebind_old_human_import(self):
        bdir,batch,it=self.ugc_contract();iid=it['id']
        reg=load_registry(self.state);rec=reg['items'][iid]
        rec.update(verdict='reject',verdict_reviewer='max',verdict_reason='Old human rejection',
                   verdict_file_sha256='old-file-sha')
        write_json(self.state/'registry.json',reg)
        it.pop('kind');write_json(bdir/'batch.json',batch)
        self.assertNotEqual(self.import_decision(bdir,it,reviewer='codex',reason='agent approval'),0)
        self.assertEqual(load_registry(self.state)['items'][iid],rec)
        # Even a fresh human row must not silently repair conflicting type metadata.
        rec.update(verdict='approve',verdict_file_sha256=sha(self.path))
        write_json(self.state/'registry.json',reg)
        self.assert_contract_refused(bdir,batch,it)

    def test_fix3_removed_registry_labels_cannot_bypass_ready(self):
        bdir,batch,it=self.ugc_contract();iid=it['id']
        commit(batch,bdir,self.state,[iid],'approve','Max viewed exact PNG','max')
        reg=load_registry(self.state);rec=reg['items'][iid]
        self.assertTrue(ready(rec,bdir)[0])
        rec.pop('kind');rec['effective_snapshot'].pop('ugc_image')
        write_json(self.state/'registry.json',reg)
        self.assert_contract_refused(bdir,batch,it)

    def test_fix3_contract_alone_and_conflicting_contracts_fail_closed(self):
        bdir,batch,it=self.ugc_contract();iid=it['id']
        commit(batch,bdir,self.state,[iid],'approve','Max viewed exact PNG','max')
        baseline=load_registry(self.state)
        for mutation in ('no_kind','ordinary_kind','changed_contract','missing_contract'):
            with self.subTest(mutation=mutation):
                current=deepcopy(batch);item=current['items'][0];reg=deepcopy(baseline);rec=reg['items'][iid]
                if mutation=='no_kind':
                    item.pop('kind');rec.pop('kind')
                elif mutation=='ordinary_kind':item['kind']=rec['kind']='fixture'
                elif mutation=='changed_contract':rec['effective_snapshot']['ugc_image']['node']='different-board'
                else:rec['effective_snapshot'].pop('ugc_image')
                write_json(bdir/'batch.json',current);write_json(self.state/'registry.json',reg)
                self.assert_contract_refused(bdir,current,item)

    def test_fix3_paid_ugc_contract_requires_fresh_human_row(self):
        bdir,batch,it=self.ugc();iid=it['id']
        it.update(kind='image',ugc_reference_contract={'node':'synthetic-paid-board'})
        write_json(bdir/'batch.json',batch)
        reg=load_registry(self.state);rec=reg['items'][iid]
        rec.update(kind='image',ugc_reference_contract=deepcopy(it['ugc_reference_contract']),
                   verdict='reject',verdict_reviewer='max',verdict_reason='Old evidence',verdict_file_sha256='old')
        write_json(self.state/'registry.json',reg)
        for changes in ({'reviewer':'codex'},{'reason':''},{'reviewer':None},{'reason':None}):
            with self.subTest(changes=changes):
                self.assertNotEqual(self.import_decision(bdir,it,**changes),0)
                self.assertEqual(load_registry(self.state)['items'][iid],rec)
        self.assertEqual(self.import_decision(bdir,it),0)
        current=load_registry(self.state)['items'][iid]
        self.assertEqual(current['verdict_reason'],'Max viewed this exact synthetic PNG')
        self.assertTrue(ready(current,bdir)[0])
        reg=load_registry(self.state);it.pop('kind');reg['items'][iid].pop('kind')
        write_json(bdir/'batch.json',batch);write_json(self.state/'registry.json',reg)
        self.assert_contract_refused(bdir,batch,it)

    def test_fix3_edit_type_and_snapshot_tampering_is_refused(self):
        bdir,it=self.planned(self.spec('upscale',size=[200,200]),'local')
        E.execute(bdir,self.state);E.qa(bdir,self.state,self.engine(it))
        E.verdict(bdir,self.state,'approve','max','Max viewed exact B PNG')
        self.assertEqual(self.import_decision(bdir,it,spec_sha256=digest(it),reviewer='polina',reason='Polina reviewed B'),0)
        current=load_registry(self.state)['items'][it['id']]
        self.assertEqual(current['edit_human']['reviewer'],'polina')
        self.assertEqual(current['edit_human']['evidence'],'Polina reviewed B')
        for changes in ({'reviewer':'codex'},{'reason':''}):
            self.assertNotEqual(self.import_decision(bdir,it,spec_sha256=digest(it),**changes),0)
            self.assertEqual(load_registry(self.state)['items'][it['id']],current)
        batch=read_json(bdir/'batch.json');baseline=load_registry(self.state)
        for mutation in ('plan_kind','registry_labels','both_kinds','snapshot_hash'):
            with self.subTest(mutation=mutation):
                current=deepcopy(batch);item=current['items'][0];reg=deepcopy(baseline);rec=reg['items'][it['id']]
                if mutation=='plan_kind':item.pop('kind')
                elif mutation=='registry_labels':
                    rec.pop('kind');rec.pop('static_edit');rec['effective_snapshot'].pop('static_edit')
                elif mutation=='both_kinds':item.pop('kind');rec.pop('kind')
                else:rec['effective_snapshot']['static_edit']='changed-contract-sha'
                write_json(bdir/'batch.json',current);write_json(self.state/'registry.json',reg)
                self.assert_contract_refused(bdir,current,item)

    def test_fix3_cp_import_uses_only_new_row_reviewer_and_reason(self):
        from production import visible_policy_version
        from prompt_builder import load_presets
        from textcheck import compare, expected_strings
        bdir=self.path.parent.parent;batch=read_json(bdir/'batch.json');it=batch['items'][0]
        reg=load_registry(self.state)
        reg['items'][it['id']]['text_check']=dict(compare(expected_strings(it),expected_strings(it)),
            engine='synthetic OCR fixture',visible_policy_version=visible_policy_version(load_presets()['guardrails']))
        write_json(self.state/'registry.json',reg)
        for reviewer in ('polina','vlad',None):
            reg=load_registry(self.state);rec=reg['items'][it['id']]
            rec.update(verdict_reviewer='max',verdict_reason='Previous decision evidence')
            write_json(self.state/'registry.json',reg)
            self.assertEqual(self.import_decision(bdir,it,reviewer=reviewer,reason=''),0)
            rec=load_registry(self.state)['items'][it['id']]
            self.assertEqual(rec['verdict_reviewer'],reviewer)
            self.assertEqual(rec['verdict_reason'],'')
            self.assertTrue(ready(rec,bdir)[0])
            self.assertEqual(len(select(batch,load_registry(self.state),bdir,'ready')[0]),1)
        # Old gallery strings and reset rows carry no decision provenance at all.
        for value in ('reject',None):
            commit(batch,bdir,self.state,[it['id']],'approve','Previous evidence','max')
            file=self.root/'legacy-import.json';write_json(file,{it['id']:value})
            args=argparse.Namespace(batch=str(bdir),state=str(self.state),out=str(self.out),file=str(file))
            self.assertEqual(cmd_verdicts(args),0)
            rec=load_registry(self.state)['items'][it['id']]
            self.assertIsNone(rec['verdict_reviewer']);self.assertIsNone(rec['verdict_reason'])

    def test_package_import_without_top_level_factory_modules(self):
        from factory.tests.offline_support38 import allow_command
        root=Path(__file__).resolve().parents[2]
        code=("import sys; from pathlib import Path; "
              f"sys.path=[p for p in sys.path if Path(p).resolve()!=Path({str(root/'factory')!r})]; "
              f"sys.path.insert(0,{str(root)!r}); "
              "import factory.outputs as output; "
              f"assert output._file_sha(Path({str(self.path)!r}))=={sha(self.path)!r}")
        cmd=[sys.executable,'-B','-c',code]
        with allow_command(cmd):result=subprocess.run(cmd,cwd=self.root,capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)

    def test_seed_l8a_script_sets_its_import_path(self):
        import runpy
        seed=Path(__file__).with_name('seed_lessons51_l8a.py').resolve()
        paths=[p for p in sys.path if Path(p).resolve() not in (seed.parents[1],seed.parents[2])]
        with patch.object(sys,'path',paths),patch.dict(sys.modules),patch.object(Path,'write_text') as write:
            sys.modules.pop('lesson_evidence',None)
            runpy.run_path(str(seed),run_name='__main__')
        self.assertEqual(write.call_count,1)
        self.assertIn('L8.1',write.call_args.args[0])

    def test_textless_nontext_operations_require_source_ocr_and_reject_extra_text(self):
        self.parent,self.path=self.approved({})
        person,_=self.approved({},colour=70)
        specs=[(dict(operation='upscale',size=[200,200]),'local'),
               (dict(operation='wardrobe',outfit='navy_sweater',delta=[[30,55,40,25]],protected={'face':[35,30,30,20]}),'chatgpt'),
               (dict(operation='person',references=[dict(id=person['id'],role='person')],delta=[[30,30,40,50]]),'chatgpt')]
        for spec,executor in specs:
            with self.subTest(operation=spec['operation']):
                bdir,it=self.planned(spec,executor)
                if executor=='local':E.execute(bdir,self.state)
                else:
                    dest=bdir/'img'/(it['id']+'.png');P.write(dest,self.changed(spec['delta'][0]));E.ingest_local(bdir,self.state,dest)
                empty=lambda p:self.ocr({},P.read(p)[:2])
                q=E.qa(bdir,self.state,empty)
                self.assertEqual(q['checks']['source_text']['status'],'PASS')
                self.assertIn(q['status'],('PASS','UNVERIFIED'))
                extra=lambda p:self.ocr({'EXTRA':dict(text='Unapproved',box=[2,2,96,20])},P.read(p)[:2])
                for source_extra in (True,False):
                    def engine(p):
                        is_source=Path(p).resolve()==self.path.resolve()
                        return extra(p) if is_source==source_extra else empty(p)
                    self.assertEqual(E.qa(bdir,self.state,engine)['status'],'FAIL')
                self.assertEqual(E.qa(bdir,self.state,lambda p:None)['status'],'UNVERIFIED')
        with self.assertRaises(ValueError):self.planned(dict(operation='replace-text',replacement={'HEADLINE':'New'}))

    def test_textless_phone_allows_only_approved_ui(self):
        self.parent,self.path=self.approved({})
        for operation in ('ui','product'):
            spec=self.ui_spec(operation);spec['boxes']={}
            bdir,it=self.planned(spec,'local');E.execute(bdir,self.state)
            ui_engine=self.ui_engine(it)
            engine=lambda p:self.ocr({},[100,100]) if Path(p).resolve()==self.path.resolve() else ui_engine(p)
            self.assertEqual(E.qa(bdir,self.state,engine)['status'],'PASS')
            def extra(p):
                evidence=engine(p)
                if Path(p).parent.name=='img' and Path(p).resolve()!=self.path.resolve():
                    evidence['lines']+=self.ocr({'EXTRA':dict(text='Stray',box=[1,1,20,20])},[100,100])['lines']
                return evidence
            self.assertEqual(E.qa(bdir,self.state,extra)['status'],'FAIL')

    def test_board_export_uses_shared_3x2_dimensions(self):
        from static_ratios import dims
        bdir,batch,it=self.ugc();it.update(ratio='3:2')
        reg=load_registry(self.state);rec=reg['items'][it['id']]
        P.write(self.path,(*dims('3:2'),bytearray([30,60,90,255]*(1536*1024))))
        rec.update(ratio='3:2',verdict='approve',verdict_reviewer='max',verdict_reason='Max approved board',
                   verdict_file_sha256=sha(self.path),executor='chatgpt_codex',upscaled_path=rec['local_path'],upscaled_sha256=sha(self.path))
        # Fix6 rejects the fixture's old 1:1 plan/SHA after replacing its pixels.
        self.assertEqual(select(batch,reg,bdir,'ready')[0],[])
        write_json(bdir/'batch.json',batch)
        journal=fixture.J.load_jobs(bdir,batch);journal['jobs']['0']['native_sha256']=sha(self.path)
        fixture.J.save_jobs(bdir,journal,{0})
        rows=read_json(bdir/'results.json');rows[0]['native_sha256']=sha(self.path)
        write_json(bdir/'results.json',rows)
        rec['artifact_binding']['sha256']=sha(self.path);write_json(self.state/'registry.json',reg)
        self.assertEqual(select(batch,reg,bdir,'ready')[0][0]['src'],self.path.resolve())
        # Ordinary statics also reach the optional upscaled branch: it must know 3:2.
        it['kind']=rec['kind']='fixture'
        self.assertEqual(select(batch,reg,bdir,'ready')[0][0]['src'],self.path.resolve())

    def test_edit_record_cannot_drop_contract_to_bypass_general_ready(self):
        bdir,it=self.planned(self.spec('upscale',size=[200,200]),'local')
        E.execute(bdir,self.state);E.qa(bdir,self.state,self.engine(it))
        E.verdict(bdir,self.state,'approve','max','Max viewed the exact B fixture')
        reg=load_registry(self.state);rec=reg['items'][it['id']]
        self.assertTrue(ready(rec,bdir)[0])
        for key in ('static_edit','verdict_reviewer','verdict_reason','verdict_file_sha256'):rec.pop(key)
        self.assertFalse(ready(rec,bdir)[0])
        self.assertEqual(select(read_json(bdir/'batch.json'),reg,bdir,'verified')[0],[])

    def test_board_native_size_is_not_resampled(self):
        from executors import chatgpt_codex as X
        # Exercise the real result handler while substituting only the generator process.
        from unittest.mock import Mock
        bdir=self.path.parent.parent;it=dict(self.parent,ratio='3:2')
        prepared=X.prepare_item(bdir,it)
        def communicate(**kw):
            P.write(prepared['work']/'result.png',(1536,1024,bytearray([30,60,90,255]*(1536*1024))))
            return '',''
        process=Mock(returncode=0);process.communicate.side_effect=communicate
        with patch('provider_request.start_subscription',return_value=process),patch.object(X.shutil,'which',return_value='ffmpeg'),patch.object(X.subprocess,'run',side_effect=AssertionError('native board must not resample')):
            status,info=X.run_item(Path('disabled'),bdir,it,'fixture',10,prepared)
        self.assertEqual(status,'completed')
        self.assertFalse(info['low_res']);self.assertNotIn('upscaled_path',info)


class AudioFix2(unittest.TestCase):
    def test_mix_measurement_skips_near_silence_and_preserves_normal_filter(self):
        import vif_edit as V
        for peak,expected in [('-91.0','anull'),('-inf','anull'),('-70.0','anull'),('-20.0','loudnorm=I=-16:TP=-1.5:LRA=11')]:
            with self.subTest(peak=peak),patch.object(V.subprocess,'run',return_value=subprocess.CompletedProcess([],0,'','max_volume: '+peak+' dB')):
                self.assertEqual(V.audio_normalization([],['anullsrc[amix]']),expected)
        for output in ('max_volume: nan dB','missing measurement'):
            with patch.object(V.subprocess,'run',return_value=subprocess.CompletedProcess([],0,'',output)):
                with self.assertRaises(V.TimelineError):V.audio_normalization([],['anullsrc[amix]'])

    def test_render_filter_uses_measured_mix_including_gain_delay_and_fades(self):
        import tempfile
        import vif_edit as V
        from unittest.mock import Mock
        tl=dict(id='fixture',duration=1,canvas={'fps':30,'width':1080,'height':1920},styles={},
                sources={'black':dict(kind='color',color='black'),'sound':dict(kind='audio',path='fixture.wav')},
                video=[dict(src='black',**{'in':0,'out':1},fit='crop')],
                audio=[dict(src='sound',**{'in':.1,'out':.9},at=.2,gain_db=-6)])
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
            for peak,normalized in [('-91',False),('-12',True)]:
                results=[subprocess.CompletedProcess([],0,'','max_volume: '+peak+' dB'),subprocess.CompletedProcess([],0,'','')]
                with patch.object(V,'validate_timeline',return_value=[]),patch.object(V.subprocess,'run',side_effect=results) as run:
                    V.render(tl,folder)
                measure,render=[c.args[0] for c in run.call_args_list]
                before=measure[measure.index('-filter_complex')+1];after=render[render.index('-filter_complex')+1]
                for fragment in ('volume=-6dB','adelay=200:all=1','afade=t=in','amix=inputs=1:normalize=0','atrim=0:1.000'):
                    self.assertIn(fragment,before);self.assertIn(fragment,after)
                self.assertEqual('loudnorm=I=-16:TP=-1.5:LRA=11' in after,normalized)

    @unittest.skipUnless(os.environ.get('FACTORY_TEST_FFMPEG')=='1','FACTORY_TEST_FFMPEG=1 required for real decoded AAC silence')
    def test_real_decoded_aac_silence_renders_without_nan(self):
        import tempfile
        import vif_edit as V
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
            folder=Path(folder);src=folder/'src.mp4'
            subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','color=c=black:s=320x240:r=30:d=1',
                            '-f','lavfi','-i','anullsrc=r=16000:cl=mono','-t','1','-c:v','libx264','-c:a','aac',str(src)],check=True,capture_output=True)
            tl=V.build_timeline('talking_presenter',dict(id='silent',clips=[dict(path=str(src),**{'in':0,'out':1})],script={},labels=[]),folder/'render')
            result=V.render(tl,folder/'render')
            command=read_json(folder/'render/render_cmd.json')
            self.assertNotIn('loudnorm=',command[command.index('-filter_complex')+1])
            decoded=subprocess.run(['ffmpeg','-v','error','-i',result['video'],'-f','null','-'],capture_output=True,text=True)
            self.assertEqual(decoded.returncode,0,decoded.stderr)
            self.assertIsNotNone(V.probe(result['video']).get('audio'))


if __name__=='__main__':unittest.main()
