import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
import anim
import anim_compile as C
import anim_music as M
from production import visible_policy_version
from core import write_json
from factory.tests.test_anim_render import MEASURE


class MusicTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=HERE);self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.registry=self.root/'music'/'registry.json'
        write_json(self.registry,{'version':1,'tracks':[]})
        self.file=self.root/'input.wav';self.file.write_bytes(b'fake audio')
        self.license=self.root/'license.txt';self.license.write_text('Full test license allowing paid Meta ads.',encoding='utf-8')

    def runner(self,args):
        if args[0]=='ffprobe':return SimpleNamespace(stdout=b'{"format":{"duration":"30"}}')
        if 's16le' in args:return SimpleNamespace(stdout=b'\x01\x00\x02\x00'*48000)
        return SimpleNamespace(stderr=json.dumps(MEASURE).encode())

    def imported(self):
        return M.import_track(self.file,self.license,'local','Local','Test Artist','owned','',
                              'Test License','1',True,['meta'],registry=self.registry,runner=self.runner)

    def test_import_measurements_and_local_license_hash(self):
        t=self.imported()
        self.assertEqual(t['status'],'pending_rights')
        self.assertEqual(t['duration_s'],30)
        self.assertEqual(t['integrated_lufs'],-18.2)
        self.assertEqual(t['true_peak_dbtp'],-2.1)
        self.assertEqual(t['sha256'],C.file_hash(self.file))
        self.assertEqual(t['license_sha256'],C.file_hash(t['license_file']))
        self.assertTrue(t['decoded_sha256'])
        self.assertEqual(M.verify(t)['status'],'PASS')

    def test_pending_export_refused_exit_six_prototype_allowed(self):
        t=self.imported()
        with self.assertRaises(C.Refusal) as caught:M.export_gate(t)
        self.assertEqual(caught.exception.code,6)
        self.assertEqual(M.export_gate(t,True)['status'],'PASS')

    def test_approve_requires_human_by_note(self):
        self.imported()
        for by,note in [(None,'reason'),('Max',''),('Codex','reason'),('Claude','reason')]:
            with self.assertRaises(C.Refusal):M.set_status('local','approved',by,note,self.registry)
        t=M.set_status('local','approved','Max','Rights reviewed',self.registry)
        self.assertEqual(M.export_gate(t)['status'],'PASS')

    def test_block_expired_wrong_platform_and_false_paid_scope(self):
        self.imported();t=M.set_status('local','approved','Max','Rights reviewed',self.registry)
        for overrides in ({'status':'expired'},{'status':'blocked'},{'platforms':['youtube']},{'paid_ads_allowed':False},{'expires_at':'2000-01-01'}):
            with self.assertRaises(C.Refusal):M.export_gate(dict(t,**overrides))
        t=M.set_status('local','blocked',registry=self.registry)
        self.assertEqual(t['status'],'blocked')

    def test_summary_license_cannot_be_approved(self):
        seed=M.load()['tracks'][0]
        self.assertEqual(seed['status'],'prototype_only')
        self.assertEqual(seed['license_evidence'],'summary_only')
        with self.assertRaises(C.Refusal):M.export_gate(seed)
        self.assertEqual(M.export_gate(seed,True)['status'],'PASS')

    def test_audio_and_license_tamper(self):
        t=self.imported();Path(t['license_file']).write_text('changed',encoding='utf-8')
        self.assertEqual(M.verify(t)['status'],'FAIL')
        with self.assertRaises(C.Refusal):M.export_gate(t,True)
        Path(t['file']).write_bytes(b'changed')
        self.assertEqual(len(M.verify(t)['issues']),2)

    def test_duplicate_and_path_injection_id(self):
        self.imported()
        with self.assertRaises(C.Refusal):self.imported()
        with self.assertRaises(C.Refusal):M.import_track(self.file,self.license,'../escape','Title','Artist','Source','','Name','1',registry=self.registry,runner=self.runner)

    def test_measurements_missing_refuse_import_without_writes(self):
        with self.assertRaises(C.Refusal):M.import_track(self.file,self.license,'bad','Title','Artist','Source','','Name','1',registry=self.registry,runner=lambda args:SimpleNamespace(stdout=b'{"format":{"duration":"30"}}',stderr=b''))
        self.assertEqual(M.load(self.registry)['tracks'],[])

    def test_export_prototype_manifest_and_human_qa_binding(self):
        batch=anim.save_pack(anim.plan('C02',size=3),self.root/'out')
        pack=anim.load_pack(batch)
        qa={}
        for spec in pack['specs']:
            p=batch/(spec['id']+'.mp4');p.write_bytes(b'video')
            qa[spec['id']]={k:{'status':'PASS'} for k in ('technical','audio','layout','copy','text')}
            # Synthetic OCR of each authored layer; this test exercises rights/export.
            qa[spec['id']]['text'].update(
                samples=[{'ocr_lines': [spec['copy'][layer['copy_ref']]]}
                         for layer in spec['layers'] if layer.get('copy_ref')],
                visible_policy_version=visible_policy_version())
            qa[spec['id']].update(rights={'status':'FAIL'},spec_sha256=C.digest(spec),media_sha256=C.file_hash(p))
        write_json(batch/'qa.json',qa)
        with self.assertRaises(C.Refusal) as caught:anim.export_pack(batch)
        self.assertEqual(caught.exception.code,6)
        dest=anim.export_pack(batch,prototype=True)
        manifest=C.read(dest/'manifest.json')
        self.assertTrue(manifest['prototype'])
        self.assertTrue(all(i['name'].startswith('PROTOTYPE_') for i in manifest['items']))
        self.assertEqual(len(list(dest.glob('*.mp4'))),3)
        qa[pack['specs'][0]['id']]['text']['status']='FAIL';write_json(batch/'qa.json',qa)
        with self.assertRaisesRegex(C.Refusal,'qa_export_gate'):anim.export_pack(batch,prototype=True)

    def test_stale_qa_export_refused(self):
        batch=anim.save_pack(anim.plan('C02',size=3),self.root/'out')
        for s in anim.load_pack(batch)['specs']:(batch/(s['id']+'.mp4')).write_bytes(b'video')
        with self.assertRaisesRegex(C.Refusal,'qa_stale'):anim.export_pack(batch,prototype=True)

    def test_production_requires_all_pass_and_human_current_media(self):
        self.imported();music=M.set_status('local','approved','Max','Rights reviewed',self.registry)
        with patch('anim_music.track',return_value=music):
            specs=anim.plan('C02',size=3,track_id='local')
            batch=anim.save_pack(specs,self.root/'out');pack=anim.load_pack(batch);qa={}
            for s in pack['specs']:
                p=batch/(s['id']+'.mp4');p.write_bytes(b'video')
                qa[s['id']]={k:{'status':'PASS'} for k in ('technical','audio','layout','copy','text','rights')}
                qa[s['id']]['text'].update(
                    samples=[{'ocr_lines': [s['copy'][layer['copy_ref']]]}
                             for layer in s['layers'] if layer.get('copy_ref')],
                    visible_policy_version=visible_policy_version())
                qa[s['id']].update(spec_sha256=C.digest(s),media_sha256=C.file_hash(p))
            write_json(batch/'qa.json',qa)
            with self.assertRaisesRegex(C.Refusal,'human_verdict'):anim.export_pack(batch)
            verdicts={s['id']:dict(v='approve',reviewer='Max',at='2026-10-03',media_sha256=C.file_hash(batch/(s['id']+'.mp4'))) for s in pack['specs']}
            write_json(batch/'verdicts.json',verdicts)
            self.assertTrue((anim.export_pack(batch)/'manifest.json').is_file())
            qa[pack['specs'][0]['id']]['text']['status']='UNVERIFIED';write_json(batch/'qa.json',qa)
            with self.assertRaisesRegex(C.Refusal,'qa_export_gate'):anim.export_pack(batch)


if __name__=='__main__':unittest.main()

from factory.tests.anim_fixture27 import install
install(globals())
