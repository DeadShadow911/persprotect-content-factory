"""Adaptive compositing, canonical rebinding and recovery; small synthetic PNGs only."""
import argparse
from copy import deepcopy
from pathlib import Path
import random
import unittest
from unittest.mock import patch

from factory.tests import test_brief51_edit as fixture
from core import read_json, write_json, load_registry, state_lock
from lesson_models import sha, digest
import jobs as J
import outputs as O
import static_edit as E
import static_edit_pixels as P
import static_edit_qa as Q
import static_edit_composite as C


def solid(w=120,h=120,colour=40):
    return w,h,bytearray([colour,colour,colour,255]*w*h)


def paint(image,box,colour=190):
    w,h,pixels=image;x,y,bw,bh=box
    for yy in range(y,y+bh):
        for xx in range(x,x+bw):pixels[(yy*w+xx)*4:(yy*w+xx+1)*4]=bytes([colour,colour,colour,255])
    return image


class Pixels(unittest.TestCase):
    def test_exterior_noise_is_removed_and_inner_feather_never_leaks(self):
        a=solid();b=solid(colour=44);paint(b,[40,40,40,40])
        mask=P.change_mask(a,b,[[20,20,80,80]],{})
        result=P.composite(a,b,mask)
        self.assertGreater(mask['area'],400);self.assertLess(mask['area'],80*80)
        self.assertEqual(P.alignment(a,b,[[20,20,80,80]])['status'],'PASS')
        self.assertEqual(P.seam(a,b,mask)['status'],'PASS')
        for y in range(120):
            for x in range(120):
                if not mask['rows'][y]>>x&1:
                    i=(y*120+x)*4;self.assertEqual(result[2][i:i+4],a[2][i:i+4])
        self.assertEqual(result[2][(60*120+60)*4],190)
        contract=dict(size=[120,120],blocks={},delta=[[20,20,80,80]],protected={},executor='chatgpt')
        q=Q.compare(a,result,contract,dict(width=120,height=120,lines=[]))
        self.assertEqual(q['checks']['protected']['status'],'PASS')
        # Noise alone cannot become a meaningful operation.
        empty=P.change_mask(a,solid(colour=44),[[20,20,80,80]],{})
        self.assertEqual(empty['area'],0);self.assertEqual(P.composite(a,b,empty),a)

    def test_shift_three_pixels_and_redraw_are_refused(self):
        a=solid();rng=random.Random(51)
        for i in range(0,len(a[2]),4):a[2][i:i+3]=bytes(rng.randrange(256) for _ in range(3))
        b=solid()
        for y in range(120):
            for x in range(3,120):b[2][(y*120+x)*4:(y*120+x+1)*4]=a[2][(y*120+x-3)*4:(y*120+x-2)*4]
        aligned=P.alignment(a,b,[[40,40,40,40]])
        self.assertEqual(aligned['shift'],[3,0]);self.assertEqual(aligned['status'],'FAIL')
        self.assertEqual(P.alignment(solid(),solid(colour=80),[[40,40,40,40]])['status'],'FAIL')

    def test_crossing_boundary_has_windows_and_suggestion_without_expanding_mask(self):
        a=solid();b=paint(solid(),[30,30,70,60]);env=[[40,40,40,40]]
        mask=P.change_mask(a,b,env,{})
        s=P.seam(a,b,mask)
        self.assertEqual(s['status'],'FAIL');self.assertTrue(s['windows'])
        self.assertEqual(s['suggested_delta'],[[14,14,102,92]])
        self.assertEqual(mask['bbox'],env[0])
        for x,y in P._positions(mask['rows']):self.assertTrue(P.inside(x,y,env[0]))

    def test_named_lock_inside_envelope_is_always_from_a(self):
        a=solid();b=paint(solid(),[30,30,60,60]);lock=[50,50,20,20]
        mask=P.change_mask(a,b,[[20,20,80,80]],{'face':lock});result=P.composite(a,b,mask)
        self.assertEqual(P.crop(a,lock),P.crop(result,lock))
        contract=dict(size=[120,120],blocks={},delta=[[20,20,80,80]],protected={'face':lock})
        q=Q.compare(a,result,contract,dict(width=120,height=120,lines=[]))
        self.assertEqual(q['checks']['protected']['status'],'PASS')
        self.assertEqual(P.seam(a,b,mask)['status'],'FAIL')  # clipped face edit remains visible to QA

    def test_speck_and_empty_alignment_support_fail_closed(self):
        a=solid();b=paint(solid(),[50,50,1,1])
        self.assertEqual(P.change_mask(a,b,[[20,20,80,80]],{})['area'],0)
        self.assertEqual(P.alignment(a,b,[[0,0,120,120]])['status'],'FAIL')


class Route(unittest.TestCase):
    for _name in ('setUp','approved','spec','planned','ocr','engine','changed'):
        locals()[_name]=getattr(fixture.Brief51Edit,_name)

    def plan(self):
        return self.planned(self.spec('replace-text',replacement={'HEADLINE':self.hooks[1]}))

    def raw_pixels(self):
        image=P.read(self.path)
        for i in range(len(image[2])):
            # Fixture has shallow x/y gradients in R/G. Blue-only noise keeps
            # their alignment observable without shifting a gradient's levels.
            if i%4==2:image[2][i]=min(255,image[2][i]+2)
        return paint(image,[20,5,55,13])

    def record(self,bdir,it,ingest=True,pixels=None):
        path=bdir/'img'/(it['id']+'.png');P.write(path,pixels or self.raw_pixels())
        row=dict(index=0,job_id=digest(it)[:32],status='completed',url='external://fixture/'+sha(path),
                 native_path=path.relative_to(bdir).as_posix(),native_sha256=sha(path),executor='chatgpt_codex')
        j=J.load_jobs(bdir,read_json(bdir/'batch.json'));_,attempt=J.register_attempt(j,[0],J.evidence_map(read_json(bdir/'batch.json'),{},None))
        J.merge_rows(j,[row],{0},for_attempt=attempt);j['jobs']['0'].update(row)
        J.save_jobs(bdir,j,{0});write_json(bdir/'results.json',[row])
        if ingest:self.ingest(bdir)
        return path

    def ingest(self,bdir):
        args=argparse.Namespace(batch=str(bdir),out=str(self.out),state=str(self.state),results=None,no_download=True)
        self.assertEqual(O.cmd_ingest(args),0)

    def test_pre_ingest_execute_and_post_ingest_cli_produce_identical_canonical_b(self):
        from executors import chatgpt_codex as X
        from factory import factory as F
        pre,first=self.plan();post,second=self.plan()
        def submit(*args,**kw):
            self.record(pre,first,False);return dict(submitted=[0])
        with patch.object(X,'submit_batch',side_effect=submit):E.execute(pre,self.state,confirm_images=1)
        path=self.record(post,second);raw_sha=sha(path)
        args=F.build_parser().parse_args(['edit','composite','--batch',str(post),'--out',str(self.out),'--state',str(self.state)])
        self.assertEqual(args.fn(args),0)
        self.assertEqual(sha(path),sha(pre/'img'/(first['id']+'.png')))
        self.assertNotEqual(sha(path),raw_sha)
        before={name:(post/name).read_bytes() for name in ('jobs.json','results.json','edit-composite.json')}
        C.apply(post,self.state)
        self.assertEqual(before,{name:(post/name).read_bytes() for name in before})
        raw=post/'img'/(second['id']+'.raw.png');self.assertEqual(sha(raw),raw_sha)
        self.assertEqual(E.artifact(post,self.state,second),(path,sha(path)))
        for bdir,it in ((pre,first),(post,second)):
            q=E.qa(bdir,self.state,self.engine(it))
            self.assertEqual(q['status'],'PASS',q)
            self.assertEqual(q['checks']['protected']['changed'],0)
        E.verdict(post,self.state,'approve','max','Synthetic test human approval')
        self.assertTrue(O.ready(load_registry(self.state)['items'][second['id']],post)[0])
        destination=Path(E.export(post,self.state))
        self.assertEqual(sha(destination/(second['id']+'.png')),sha(path))
        self.assertFalse(list(destination.rglob('*.raw.png')))
        self.assertNotIn('.raw.png',(post/'gallery.html').read_text(encoding='utf-8'))
        from pack import album
        rows=album(post,self.state)
        self.assertEqual([row['path'] for row in rows['items']],[str(path.resolve())])
        self.assertNotIn('.raw.png',str(rows))
        # Album itself uses the same registry path; no alternate raw binding exists.
        self.assertEqual(load_registry(self.state)['items'][second['id']]['local_path'],'img/'+second['id']+'.png')

    def test_missing_and_stale_evidence_block_qa_ready_and_export(self):
        bdir,it=self.plan();path=self.record(bdir,it)
        q=E.qa(bdir,self.state,self.engine(it))
        self.assertEqual(q['checks']['composite']['status'],'FAIL')
        C.apply(bdir,self.state);E.qa(bdir,self.state,self.engine(it))
        E.verdict(bdir,self.state,'approve','max','Synthetic test human approval')
        original=read_json(bdir/'edit-composite.json')
        for field in ('source_sha256','raw_sha256','media_sha256','spec_sha256','item_sha256','method'):
            e=deepcopy(original);e[field]='stale';write_json(bdir/'edit-composite.json',e)
            self.assertFalse(O.ready(load_registry(self.state)['items'][it['id']],bdir)[0])
            with self.assertRaises(ValueError):E.export(bdir,self.state)
        write_json(bdir/'edit-composite.json',original)
        altered=deepcopy(original);altered['seam']['maximum']=0
        write_json(bdir/'edit-composite.json',altered)
        self.assertEqual(E.qa(bdir,self.state,self.engine(it))['checks']['composite']['status'],'FAIL')
        write_json(bdir/'edit-composite.json',original)
        raw=bdir/'img'/(it['id']+'.raw.png');P.write(raw,self.changed([20,5,55,13]))
        self.assertEqual(E.qa(bdir,self.state,self.engine(it))['checks']['composite']['status'],'FAIL')

    def test_all_verdicts_refuse_without_changing_bytes(self):
        for verdict in ('approve','reject','rework'):
            bdir,it=self.plan();self.record(bdir,it);C.apply(bdir,self.state)
            E.qa(bdir,self.state,self.engine(it));E.verdict(bdir,self.state,verdict,'max','Synthetic human decision')
            before=(bdir/'img'/(it['id']+'.png')).read_bytes()
            with self.assertRaisesRegex(ValueError,'verdict'):C.apply(bdir,self.state)
            self.assertEqual((bdir/'img'/(it['id']+'.png')).read_bytes(),before)
        bdir,it=self.plan();path=self.record(bdir,it)
        E.verdict(bdir,self.state,'reject','max','Synthetic decision on raw B')
        before=path.read_bytes()
        with self.assertRaisesRegex(ValueError,'verdict'):C.apply(bdir,self.state)
        self.assertEqual(path.read_bytes(),before);self.assertFalse((bdir/'edit-composite.json').exists())

    def test_raw_sha_journal_results_registry_and_source_tampering_refused(self):
        for where in ('jobs','results','registry','source'):
            bdir,it=self.plan();path=self.record(bdir,it);before=path.read_bytes()
            if where=='source':
                original=self.path.read_bytes();P.write(self.path,self.changed([1,1,20,20]))
                self.addCleanup(self.path.write_bytes,original)
            elif where=='registry':
                reg=load_registry(self.state);reg['items'][it['id']]['artifact_binding']['sha256']='bad';write_json(self.state/'registry.json',reg)
            else:
                data=read_json(bdir/(where+'.json'));record=data['jobs']['0'] if where=='jobs' else data[0]
                record['native_sha256']='bad';write_json(bdir/(where+'.json'),data)
            with self.assertRaises(ValueError):C.apply(bdir,self.state)
            self.assertEqual(path.read_bytes(),before);self.assertFalse((bdir/'edit-composite.json').exists())

    def test_alignment_refusal_preserves_raw_as_current_artifact(self):
        bdir,it=self.plan();path=self.record(bdir,it,pixels=solid(100,100,170));before=path.read_bytes()
        with self.assertRaisesRegex(ValueError,'смещён/перерисован'):C.apply(bdir,self.state)
        self.assertEqual(path.read_bytes(),before);self.assertFalse((bdir/'edit-composite.json').exists())

    def test_seam_fail_still_produces_but_blocks_qa_and_human_approval(self):
        bdir,it=self.planned(self.spec('wardrobe',outfit='navy_sweater',delta=[[30,55,40,25]],protected={'face':[35,30,30,20]}))
        path=self.record(bdir,it,pixels=paint(P.read(self.path),[30,51,40,34]))
        e=C.apply(bdir,self.state);self.assertEqual(e['seam']['status'],'FAIL');self.assertTrue(e['suggested_delta'])
        self.assertEqual(sha(path),e['media_sha256'])
        q=E.qa(bdir,self.state,self.engine(it));self.assertEqual(q['status'],'FAIL')
        self.assertEqual(q['checks']['protected']['status'],'PASS')
        self.assertEqual(q['checks']['visual']['status'],'UNVERIFIED')
        with self.assertRaises(ValueError):E.verdict(bdir,self.state,'approve','max','Synthetic test decision')

    def test_interrupted_commit_blocks_consumers_then_recovers_without_new_generation(self):
        for ingested in (False,True):
            bdir,it=self.plan();path=self.record(bdir,it,ingested)
            with patch.object(J,'save_jobs',side_effect=OSError('synthetic interrupted write')):
                with self.assertRaises(OSError):C.apply(bdir,self.state)
            self.assertTrue(C.pending(bdir))
            with self.assertRaisesRegex(ValueError,'pending composite'):
                with state_lock(self.state):pass
            if ingested:
                with self.assertRaisesRegex(ValueError,'pending composite'):E.artifact(bdir,self.state,it)
            e=C.apply(bdir,self.state);self.assertFalse(C.pending(bdir));self.assertFalse(C.pending(self.state))
            self.ingest(bdir)
            self.assertEqual(sha(path),e['media_sha256']);self.assertEqual(E.qa(bdir,self.state,self.engine(it))['status'],'PASS')
            self.assertEqual(len(J.load_jobs(bdir,read_json(bdir/'batch.json'))['jobs']['0']['attempts']),1)

    def test_recovery_after_results_registry_or_evidence_write(self):
        for filename in ('results.json','registry.json','edit-composite.json'):
            bdir,it=self.plan();path=self.record(bdir,it)
            original=C.write_json;hit=[]
            def interrupted(target,data):
                original(target,data)
                if Path(target).name==filename and not hit:
                    hit.append(True);raise OSError('synthetic crash after '+filename)
            with patch.object(C,'write_json',side_effect=interrupted):
                with self.assertRaises(OSError):C.apply(bdir,self.state)
            self.assertTrue(hit)
            e=C.apply(bdir,self.state)
            self.assertEqual(E.artifact(bdir,self.state,it),(path,sha(path)))
            self.assertEqual(sha(path),e['media_sha256'])
            self.assertEqual(E.qa(bdir,self.state,self.engine(it))['status'],'PASS')

    def test_recovery_rechecks_raw_sha_before_writing(self):
        bdir,it=self.plan();path=self.record(bdir,it)
        with patch.object(J,'save_jobs',side_effect=OSError('synthetic interruption')):
            with self.assertRaises(OSError):C.apply(bdir,self.state)
        before=path.read_bytes();P.write(bdir/'img'/(it['id']+'.raw.png'),solid(100,100,0))
        with self.assertRaisesRegex(ValueError,'recovery source SHA'):C.apply(bdir,self.state)
        self.assertEqual(path.read_bytes(),before);self.assertTrue(C.pending(bdir))


class Fix6Pixels(unittest.TestCase):
    def test_alpha_only_change_crossing_envelope_fails_seam(self):
        a=solid();b=solid()
        for y in range(34,86):
            for x in range(34,86):b[2][(y*120+x)*4+3]=0
        env=[[40,40,40,40]];mask=P.change_mask(a,b,env,{})
        self.assertEqual(P.alignment(a,b,env)['status'],'PASS')
        self.assertEqual(mask['area'],1600)
        self.assertEqual(P.seam(a,b,mask)['status'],'FAIL')
        self.assertTrue(P.seam(a,b,mask)['suggested_delta'])

    def test_feather_uses_premultiplied_alpha(self):
        a=(12,12,bytearray([0,0,0,0]*144));b=solid(12,12,255)
        mask=dict(size=[12,12],rows=[(1<<12)-1]*12)
        result=P.composite(a,b,mask)
        self.assertEqual(list(result[2][:4]),[255,255,255,51])

    def test_invisible_rgb_does_not_create_mask_or_seam(self):
        a=solid();b=paint(solid(),[30,30,60,60])
        a[2][3::4]=b[2][3::4]=bytes(120*120)
        mask=P.change_mask(a,b,[[40,40,40,40]],{})
        self.assertEqual(mask['area'],0)
        self.assertEqual(P.seam(a,b,mask)['maximum'],0)


class Fix6Route(unittest.TestCase):
    for _name in ('setUp','approved','spec','planned','ocr','engine','changed','plan','raw_pixels','record','ingest'):
        locals()[_name]=getattr(Route,_name)

    def check_release_blocked(self,bdir,it):
        from export import select
        registry=load_registry(self.state);batch=read_json(bdir/'batch.json')
        self.assertFalse(O.ready(registry['items'][it['id']],bdir)[0])
        for mode in ('ready','verified'):
            self.assertEqual(select(batch,registry,bdir,mode)[0],[])
        O._write_approved(batch,bdir,registry)
        self.assertNotIn(it['id'],(bdir/'approved.txt').read_text(encoding='utf-8'))

    def forge(self,bdir,e):
        write_json(bdir/'edit-composite.json',e)
        journal=read_json(bdir/'jobs.json');journal['jobs']['0']['composite_sha256']=digest(e)
        write_json(bdir/'jobs.json',journal)

    def test_recomputed_evidence_rejects_forged_fields_and_journal_digest(self):
        bdir,it=self.plan();path=self.record(bdir,it);original=C.apply(bdir,self.state)
        E.qa(bdir,self.state,self.engine(it));E.verdict(bdir,self.state,'approve','max','Synthetic exact B approval')
        changes={'alignment':dict(original['alignment'],mean=0), 'mask':dict(area=1,bbox=[0,0,1,1]),
                 'seam':dict(original['seam'],maximum=0), 'suggested_delta':[[0,0,1,1]]}
        for key,value in changes.items():
            with self.subTest(key=key):
                altered=deepcopy(original);altered[key]=value;self.forge(bdir,altered)
                self.assertEqual(C.evidence(bdir,it,path)['status'],'FAIL')
                self.assertEqual(E.qa(bdir,self.state,self.engine(it))['checks']['composite']['status'],'FAIL')
                self.check_release_blocked(bdir,it)
        self.forge(bdir,original)

    def test_forged_seam_cannot_approve_through_generic_verdict_or_import(self):
        bdir,it=self.planned(self.spec('wardrobe',outfit='navy_sweater',delta=[[30,55,40,25]],protected={'face':[35,30,30,20]}))
        path=self.record(bdir,it,pixels=paint(P.read(self.path),[30,51,40,34]));e=C.apply(bdir,self.state)
        self.assertEqual(e['seam']['status'],'FAIL')
        e['seam'].update(status='PASS',maximum=0,windows=[]);self.forge(bdir,e)
        q=E.qa(bdir,self.state,self.engine(it))
        self.assertEqual(q['checks']['composite']['status'],'FAIL')
        args=argparse.Namespace(batch=str(bdir),state=str(self.state),out=str(self.out),id=it['id'],v='approve',
                                reason='Synthetic forged seam test',reviewer='max')
        self.assertNotEqual(O.cmd_verdict(args),0)
        decision=dict(v='approve',job=e['job_id'],file_sha256=sha(path),spec_sha256=digest(it),
                      reason=args.reason,reviewer='max')
        file=bdir/'import.json';write_json(file,{it['id']:decision});args.file=str(file)
        self.assertNotEqual(O.cmd_verdicts(args),0)
        self.check_release_blocked(bdir,it)

    def test_substituted_composite_with_rebound_hashes_is_rejected(self):
        bdir,it=self.plan();path=self.record(bdir,it);e=C.apply(bdir,self.state)
        P.write(path,paint(P.read(path),[45,8,3,3],colour=77))
        e['media_sha256']=sha(path);self.forge(bdir,e)
        for name in ('jobs','results'):
            data=read_json(bdir/(name+'.json'));row=data['jobs']['0'] if name=='jobs' else data[0]
            row.update(native_sha256=sha(path),composite_sha256=digest(e));write_json(bdir/(name+'.json'),data)
        reg=load_registry(self.state);rec=reg['items'][it['id']]
        rec['native_sha256']=rec['artifact_binding']['sha256']=sha(path);write_json(self.state/'registry.json',reg)
        self.assertEqual(C.evidence(bdir,it,path)['status'],'FAIL')
        self.assertEqual(E.qa(bdir,self.state,self.engine(it))['checks']['composite']['status'],'FAIL')

    def test_release_rechecks_results_journal_and_registry(self):
        bdir,it=self.plan();self.record(bdir,it);C.apply(bdir,self.state)
        E.qa(bdir,self.state,self.engine(it));E.verdict(bdir,self.state,'approve','max','Synthetic exact B approval')
        paths=[bdir/'results.json',bdir/'jobs.json',self.state/'registry.json']
        originals={p:p.read_bytes() for p in paths}
        for fault in ('job_id','missing_results','missing_row','duplicate','disputed','blocked','registry_sha','registry_blocked'):
            with self.subTest(fault=fault):
                for p,data in originals.items():p.write_bytes(data)
                rows=read_json(paths[0]);journal=read_json(paths[1]);reg=read_json(paths[2])
                if fault=='missing_results':paths[0].unlink()
                elif fault in ('job_id','missing_row','duplicate'):
                    if fault=='job_id':rows[0]['job_id']='different-job'
                    elif fault=='missing_row':rows=[]
                    else:rows+=deepcopy(rows)
                    write_json(paths[0],rows)
                elif fault in ('disputed','blocked'):
                    if fault=='disputed':journal['disputed_jobs']=[journal['jobs']['0']['job_id']]
                    else:journal['jobs']['0']['blocked']=True
                    write_json(paths[1],journal)
                else:
                    reg['items'][it['id']]['native_sha256' if fault=='registry_sha' else 'blocked']='bad'
                    write_json(paths[2],reg)
                self.check_release_blocked(bdir,it)

    def test_broken_recovery_blocks_only_its_batch_and_releases_global_pointer(self):
        for fault in ('raw_deleted','png_deleted','jobs_deleted','jobs_corrupt','transaction_deleted','transaction_corrupt'):
            with self.subTest(fault=fault):
                bdir,it=self.plan();path=self.record(bdir,it)
                real=J.save_jobs
                def crash(*args,**kw):
                    real(*args,**kw);raise OSError('synthetic crash after save_jobs')
                with patch.object(J,'save_jobs',side_effect=crash):
                    with self.assertRaises(OSError):C.apply(bdir,self.state)
                if fault=='raw_deleted':(bdir/'img'/(it['id']+'.raw.png')).unlink()
                elif fault=='png_deleted':path.unlink()
                elif fault=='jobs_deleted':(bdir/'jobs.json').unlink()
                elif fault=='jobs_corrupt':(bdir/'jobs.json').write_text('{broken',encoding='utf-8')
                elif fault=='transaction_deleted':(bdir/C.TRANSACTION).unlink()
                else:(bdir/C.TRANSACTION).write_text('{broken',encoding='utf-8')
                with self.assertRaises(ValueError):C.apply(bdir,self.state)
                self.assertFalse((self.state/C.TRANSACTION).exists())
                self.assertEqual(read_json(bdir/C.TRANSACTION)['status'],'blocked')
                self.check_release_blocked(bdir,it)
                with state_lock(self.state):pass
                # Another batch can plan, ingest and receive a verdict normally.
                other,child=self.plan();self.record(other,child);C.apply(other,self.state)
                E.qa(other,self.state,self.engine(child));E.verdict(other,self.state,'approve','max','Other batch unaffected')

    def test_committed_refresh_retries_until_success(self):
        for failure in (4,OSError('synthetic ingest failure')):
            bdir,it=self.plan();self.record(bdir,it)
            with patch.object(O,'cmd_ingest',side_effect=[failure,failure,0]) as ingest:
                for _ in range(2):
                    with self.assertRaises((ValueError,OSError)):C.apply(bdir,self.state)
                    self.assertTrue((bdir/'edit-composite-refresh.json').exists())
                C.apply(bdir,self.state)
                self.assertEqual(ingest.call_count,3)
            self.assertFalse((bdir/'edit-composite-refresh.json').exists())
            C.apply(bdir,self.state)

    def test_non_edit_human_contract_also_requires_consistent_binding(self):
        bdir,it=self.plan();self.record(bdir,it);C.apply(bdir,self.state)
        E.qa(bdir,self.state,self.engine(it));E.verdict(bdir,self.state,'approve','max','Synthetic exact B approval')
        batch=read_json(bdir/'batch.json');registry=load_registry(self.state)
        for rec in (batch['items'][0],registry['items'][it['id']]):
            rec.pop('static_edit');rec['effective_snapshot'].pop('static_edit')
            rec.update(kind='ugc_reference',ugc_reference_contract={'synthetic_fixture':True})
        write_json(bdir/'batch.json',batch);write_json(self.state/'registry.json',registry)
        self.assertTrue(O.ready(registry['items'][it['id']],bdir)[0])
        (bdir/'results.json').unlink()
        self.check_release_blocked(bdir,batch['items'][0])

    def test_hf_repeat_checks_evidence_before_marker_write(self):
        import hf_cli as H
        from lessons_static import materialize_edit
        batch=E.plan(self.parent['id'],self.spec('replace-text',replacement={'HEADLINE':self.hooks[1]}),
                     self.out,self.state,'higgsfield','nano_banana_pro')
        bdir=Path(batch['path']).parent;it=batch['items'][0];path=bdir/'raw.png';P.write(path,self.raw_pixels())
        mini=H._mini(batch);journal=J.load_jobs(bdir,mini)
        row=dict(index=0,job_id=digest(it)[:32],status='completed',url='https://example.test/synthetic.png',media_sha256=sha(path))
        _,aid=J.register_attempt(journal,[0],J.evidence_map(mini,{},None));J.merge_rows(journal,[row],{0},for_attempt=aid)
        journal['jobs']['0'].update(row);J.save_jobs(bdir,journal,{0})
        media=dict(path='raw.png',sha256=sha(path),job_id=row['job_id'])
        target=materialize_edit(batch,bdir,it,media,self.state);marker=(bdir/'static-sources.json').read_bytes()
        dest=Path(target['batch']);original=read_json(dest/'edit-composite.json')
        for field,value in (('media_sha256','forged'),('mask',dict(area=0,bbox=None))):
            e=deepcopy(original);e[field]=value;self.forge(dest,e)
            with self.assertRaises(ValueError):materialize_edit(batch,bdir,it,media,self.state)
            self.assertEqual((bdir/'static-sources.json').read_bytes(),marker)

    def test_pixel_recomputation_cached_by_sha_but_json_not_cached(self):
        import media_cache
        bdir,it=self.plan();path=self.record(bdir,it);e=C.apply(bdir,self.state)
        with media_cache.scope(),patch.object(P,'change_mask',wraps=P.change_mask) as mask:
            self.assertEqual(C.evidence(bdir,it,path)['status'],'PASS')
            self.assertEqual(C.evidence(bdir,it,path)['status'],'PASS')
            self.assertEqual(mask.call_count,1)
            changed=deepcopy(e);changed['mask']['area']=0;self.forge(bdir,changed)
            self.assertEqual(C.evidence(bdir,it,path)['status'],'FAIL')
            self.assertEqual(mask.call_count,1)


class Fix7Route(unittest.TestCase):
    for _name in ('setUp','approved','spec','planned','ocr','engine','changed','plan','raw_pixels','record','ingest'):
        locals()[_name]=getattr(Route,_name)

    def check_album_contract(self,stage):
        from pack import album
        if stage=='seam':
            bdir,it=self.planned(self.spec('wardrobe',outfit='navy_sweater',delta=[[30,55,40,25]],protected={'face':[35,30,30,20]}))
            self.record(bdir,it,pixels=paint(P.read(self.path),[30,51,40,34]))
        else:
            bdir,it=self.plan();self.record(bdir,it)
        if stage!='raw':
            evidence=C.apply(bdir,self.state)
            self.assertEqual(evidence['seam']['status'],'FAIL' if stage=='seam' else 'PASS')
        E.qa(bdir,self.state,self.engine(it))
        if stage=='approved':E.verdict(bdir,self.state,'approve','max','Synthetic exact B approval')
        original=load_registry(self.state)
        for fault in ('missing_contract','different_kind','erased_markers','empty_contract','snapshot_only'):
            with self.subTest(stage=stage,fault=fault):
                registry=deepcopy(original);rec=registry['items'][it['id']]
                if fault in ('missing_contract','erased_markers','snapshot_only'):rec.pop('static_edit')
                if fault in ('different_kind','erased_markers','snapshot_only'):rec['kind']='image'
                if fault=='erased_markers':rec['effective_snapshot'].pop('static_edit')
                if fault=='empty_contract':rec['static_edit']={}
                write_json(self.state/'registry.json',registry)
                self.assertEqual(O.ready(rec,bdir),(False,'human_review_contract'))
                result=album(bdir,self.state)
                self.assertEqual(result['items'],[])
                self.assertEqual(result['blocked'][0]['blocked_reason'],'human_review_contract')
                self.assertIsNone(result['blocked'][0]['path'])
                self.assertEqual(O._qa(rec,bdir),['human_review_contract'])
                args=argparse.Namespace(batch=str(bdir),state=str(self.state),out=str(self.out))
                O.cmd_csv(args)
                self.assertIn('human_review_contract',(bdir/'concepts.csv').read_text(encoding='utf-8'))

    def test_album_raw_uses_plan_and_registry_contract(self):
        self.check_album_contract('raw')

    def test_album_failed_seam_uses_plan_and_registry_contract(self):
        self.check_album_contract('seam')

    def test_album_approved_edit_still_rejects_contract_mismatch(self):
        self.check_album_contract('approved')

    def test_ordinary_cp_album_and_qa_do_not_recompute_edit_pixels(self):
        from pack import album
        bdir=self.path.parent.parent;registry=load_registry(self.state)
        rec=registry['items'][self.parent['id']]
        rec['text_check']=dict(status='pass',ocr_lines=list(self.copy.values()))
        write_json(self.state/'registry.json',registry)
        with patch.object(E,'gate',side_effect=AssertionError('ordinary CP must not enter edit gate')), \
                patch.object(C,'_pixels',side_effect=AssertionError('ordinary CP must not recompute pixels')):
            self.assertEqual(O._qa(rec,bdir),['ok'])
            self.assertTrue(O.ready(rec,bdir)[0])
            self.assertEqual(album(bdir,self.state)['items'][0]['path'],str(self.path.resolve()))

    def check_preflight_recovery(self,fault,transaction='both'):
        from export import select
        from pack import album
        from factory import factory as F
        bdir,it=self.plan();self.record(bdir,it)
        batch=read_json(bdir/'batch.json');source_bytes=self.path.read_bytes()
        source_record=deepcopy(load_registry(self.state)['items'][self.parent['id']])
        real=J.save_jobs
        def crash(*args,**kw):
            real(*args,**kw);raise OSError('synthetic crash after save_jobs')
        with patch.object(J,'save_jobs',side_effect=crash):
            with self.assertRaisesRegex(OSError,'after save_jobs'):C.apply(bdir,self.state)
        tx=read_json(bdir/C.TRANSACTION)
        self.assertEqual(tx['status'],'prepared')
        self.assertEqual(read_json(bdir/'jobs.json')['jobs']['0']['composite_sha256'],digest(tx['evidence']))
        if transaction=='local_only':(self.state/C.TRANSACTION).unlink()
        if transaction=='pointer_only':(bdir/C.TRANSACTION).unlink()
        if fault=='source_deleted':self.path.unlink()
        elif fault=='source_changed':P.write(self.path,self.changed([1,1,20,20]))
        elif fault=='approval_revoked':
            registry=load_registry(self.state);registry['items'][self.parent['id']]['verdict']='reject'
            write_json(self.state/'registry.json',registry)
        elif fault=='batch_corrupt':(bdir/'batch.json').write_text('{broken',encoding='utf-8')
        else:raise AssertionError(fault)
        args=F.build_parser().parse_args(['edit','composite','--batch',str(bdir),'--out',str(self.out),'--state',str(self.state)])
        self.assertNotEqual(args.fn(args),0)
        self.assertFalse((self.state/C.TRANSACTION).exists())
        blocked=read_json(bdir/C.TRANSACTION)
        self.assertEqual(blocked['status'],'blocked');self.assertTrue(blocked['reason'])
        registry=load_registry(self.state)
        self.assertTrue(registry['items'][it['id']]['blocked'])
        self.assertEqual(registry['items'][it['id']]['composite_error'],blocked['reason'])
        self.assertFalse(O.ready(registry['items'][it['id']],bdir)[0])
        for mode in ('ready','verified'):self.assertEqual(select(batch,registry,bdir,mode)[0],[])
        O._write_approved(batch,bdir,registry)
        self.assertNotIn(it['id'],(bdir/'approved.txt').read_text(encoding='utf-8'))
        if fault=='batch_corrupt':
            with self.assertRaises(SystemExit):album(bdir,self.state)
        else:
            result=album(bdir,self.state)
            self.assertEqual(result['items'],[]);self.assertIsNone(result['blocked'][0]['path'])
        # Restore only the damaged input: quarantine must survive this repair and retries.
        self.path.write_bytes(source_bytes)
        registry=load_registry(self.state);registry['items'][self.parent['id']]=source_record
        write_json(self.state/'registry.json',registry);write_json(bdir/'batch.json',batch)
        with self.assertRaisesRegex(ValueError,'recovery blocked'):C.apply(bdir,self.state)
        self.assertFalse(O.ready(load_registry(self.state)['items'][it['id']],bdir)[0])
        self.assertEqual(album(bdir,self.state)['items'],[])
        # A new batch can actually plan, ingest and receive a human verdict.
        other,child=self.plan();self.record(other,child);C.apply(other,self.state)
        E.qa(other,self.state,self.engine(child));E.verdict(other,self.state,'approve','max','Other batch unaffected')
        self.assertTrue(O.ready(load_registry(self.state)['items'][child['id']],other)[0])

    def test_preflight_deleted_source_quarantines_and_unlocks(self):
        self.check_preflight_recovery('source_deleted')

    def test_preflight_changed_source_quarantines_and_unlocks(self):
        self.check_preflight_recovery('source_changed')

    def test_preflight_revoked_source_quarantines_and_unlocks(self):
        self.check_preflight_recovery('approval_revoked')

    def test_preflight_corrupt_batch_quarantines_by_transaction_id(self):
        self.check_preflight_recovery('batch_corrupt')

    def test_preflight_local_transaction_without_global_pointer(self):
        self.check_preflight_recovery('batch_corrupt','local_only')

    def test_preflight_global_pointer_without_local_transaction(self):
        self.check_preflight_recovery('source_deleted','pointer_only')

    def test_preflight_without_pending_transaction_writes_nothing(self):
        for committed in (False,True):
            with self.subTest(committed=committed):
                bdir,it=self.plan();self.record(bdir,it)
                if committed:C.apply(bdir,self.state)
                original=self.path.read_bytes();self.path.unlink()
                before={p:p.read_bytes() for root in (bdir,self.state) for p in root.rglob('*') if p.is_file()}
                with self.assertRaises((ValueError,OSError)):C.apply(bdir,self.state)
                after={p:p.read_bytes() for root in (bdir,self.state) for p in root.rglob('*') if p.is_file()}
                self.assertEqual(before,after);self.path.write_bytes(original)
