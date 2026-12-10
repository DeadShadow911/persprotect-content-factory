"""BRIEF-38-fix3 regressions (REVIEW-38-r3), written by Claude while the Codex sandbox was unavailable.

Items 1-2: the HTML gallery import (`verdicts --file`) follows the same binding rules as `verdict`.
Item 3: the subprocess guard whitelist itself is exercised (a mutant "allow everything" must fail).
Item 4: legacy tests read a frozen fixture (see test_fix38_r2.Fix2.real).
"""
import hashlib
import json
import re
import sys

from factory.tests.test_brief38 import Base, O, read_json, write_json
from factory.tests import test_fix38_r2 as r2


class Fix3(Base):
    IID = 'AIF_049_v1_9x16'
    real = r2.Fix2.real  # reuse the frozen-fixture loader without re-running Fix2's tests

    def gallery_export(self, bdir, batch, verdict):
        """What the gallery JS writes: {v, job, file_sha256: data-file-sha256 of the card}."""
        self.assertEqual(self.cli('gallery', '--batch', str(bdir))[0], 0)
        page = (bdir/'gallery.html').read_text(encoding='utf-8')
        card = re.search(r'<article class="card" data-id="%s" data-job="([^"]*)"[^>]*data-file-sha256="([0-9a-f]{64})"' % self.IID, page)
        self.assertIsNotNone(card, 'gallery card must carry the viewed SHA of a legacy record')
        job, sha = card.groups()
        write_json(bdir/'import.json', {'batch_id': batch['batch_id'], 'verdicts': {self.IID: dict(v=verdict, job=job, file_sha256=sha)}})
        return sha

    def test_r3_01_gallery_export_import_binds_legacy_record(self):
        """fix3 item 1: gallery → export → import on an unchanged pre-wave-38 record."""
        bdir, batch, ids = self.real()
        sha = self.gallery_export(bdir, batch, 'approve')
        code, _, err = self.cli('verdicts', '--batch', str(bdir), '--file', str(bdir/'import.json'))
        self.assertEqual(code, 0, err)
        rec = read_json(self.state/'registry.json')['items'][self.IID]
        self.assertEqual(rec['verdict'], 'approve')
        self.assertEqual(rec['verdict_file_sha256'], sha)
        self.assertEqual(rec['artifact_binding']['sha256'], sha)
        self.assertEqual(rec['artifact_binding']['origin'], 'legacy_at_import')
        self.assertEqual(sha, hashlib.sha256((bdir/rec['local_path']).read_bytes()).hexdigest())

    def test_r3_01_import_with_wrong_viewed_sha_is_refused(self):
        """fix3 item 1: a viewed SHA that is not the record's own PNG never binds."""
        bdir, batch, ids = self.real()
        self.gallery_export(bdir, batch, 'approve')
        data = read_json(bdir/'import.json')
        data['verdicts'][self.IID]['file_sha256'] = '0' * 64
        write_json(bdir/'import.json', data)
        before = (self.state/'registry.json').read_bytes()
        self.assertEqual(self.cli('verdicts', '--batch', str(bdir), '--file', str(bdir/'import.json'))[0], 4)
        self.assertEqual((self.state/'registry.json').read_bytes(), before)

    def fail_record(self, bdir):
        registry = read_json(self.state/'registry.json')
        jobs, rows = read_json(bdir/'jobs.json'), read_json(bdir/'results.json')
        registry['items'][self.IID]['status'] = 'failed'
        index = registry['items'][self.IID]['index']
        jobs['jobs'][str(index)]['status'] = 'failed'
        next(row for row in rows if row['index'] == index)['status'] = 'failed'
        write_json(self.state/'registry.json', registry)
        write_json(bdir/'jobs.json', jobs)
        write_json(bdir/'results.json', rows)

    def test_r3_02_import_negative_verdict_for_failed_job_with_png(self):
        """fix3 item 2: reject/rework via import work for a failed job with its own PNG; approve does not."""
        bdir, batch, ids = self.real()
        self.fail_record(bdir)
        self.gallery_export(bdir, batch, 'approve')
        before = (self.state/'registry.json').read_bytes()
        self.assertEqual(self.cli('verdicts', '--batch', str(bdir), '--file', str(bdir/'import.json'))[0], 4)
        self.assertEqual((self.state/'registry.json').read_bytes(), before)
        for v in ('reject', 'rework'):
            sha = self.gallery_export(bdir, batch, v)
            code, _, err = self.cli('verdicts', '--batch', str(bdir), '--file', str(bdir/'import.json'))
            self.assertEqual(code, 0, err)
            rec = read_json(self.state/'registry.json')['items'][self.IID]
            self.assertEqual((rec['verdict'], rec['verdict_file_sha256']), (v, sha))
            self.assertEqual(rec['artifact_binding']['origin'], 'failed_at_import')

    def test_r3_03_guard_whitelist_rejects_unapproved_commands(self):
        """fix3 item 3: call the whitelist directly, so a mutant `command_allowed` that allows everything fails."""
        if 'offline38' not in sys.modules:
            self.skipTest('нужен run38: guard и окружение дочерних процессов')
        import offline38 as guard
        denied = [['ffmpeg', '-version'],
                  ['powershell', '-Command', 'Set-Content ../unsafe x'],
                  [sys.executable, '-S', '-c', 'pass'],
                  [sys.executable, '-c', 'import os'],
                  [sys.executable, '-X', 'dev', str(guard.ROOT/'factory.py'), 'capabilities']]
        with guard.expected_denials('fix3 whitelist negative tests'):
            for argv in denied:
                with self.assertRaises(PermissionError, msg=repr(argv)):
                    guard.command_allowed(argv)
        guard.command_allowed([sys.executable, '-B', '-X', 'utf8', str(guard.ROOT/'factory.py'), 'capabilities'])


NODE_EXPORT = r'''
const fs=require('fs'),vm=require('vm');
const card=JSON.parse(fs.readFileSync(process.argv[1],'utf8'));
const js=fs.readFileSync(process.argv[2],'utf8');
let exported=null;
function el(dataset,parent){return {dataset:dataset||{},hidden:false,textContent:'',parent:parent||null,handlers:{},
  classList:{add(){},remove(){}},setAttribute(){},addEventListener(t,f){this.handlers[t]=f},
  closest(sel){return sel==='.card'?this.parent:null},querySelectorAll(sel){return sel==='.v button'?this.buttons:[]}};}
const cardEl=el(card,null);
cardEl.buttons=['approve','reject','rework'].map(v=>el({v},cardEl));
const nodes={gallery:el({batchId:card.batch,storageKey:'k'}),counts:el(),copy:el(),export:el()};
const store={};
const document={getElementById:id=>nodes[id],
  querySelectorAll:sel=>sel==='.card'?[cardEl]:sel==='.v button'?cardEl.buttons:[],
  createElement:()=>({click(){exported=decodeURIComponent(this.href.replace('data:application/json,',''))}})};
const ctx=vm.createContext({document,localStorage:{getItem:k=>store[k]||null,setItem:(k,v)=>{store[k]=v}},navigator:{},JSON,Array});
vm.runInContext(js,ctx);
cardEl.buttons.find(b=>b.dataset.v===card.click).handlers.click();
nodes.export.handlers.click();
process.stdout.write(exported);
'''


class Fix3Final(Base):
    IID = Fix3.IID
    real = r2.Fix2.real
    gallery_export = Fix3.gallery_export
    """REVIEW-38-r4: conflicting job evidence, trusted ffprobe only, and the real gallery Export handler."""

    def test_r4_01_import_refuses_conflicting_results_job(self):
        """r4 #1: a results.json job that disagrees with registry/jobs never yields a bound approve via import."""
        bdir, batch, ids = self.real()
        self.gallery_export(bdir, batch, 'approve')
        rows = read_json(bdir/'results.json')
        index = read_json(self.state/'registry.json')['items'][self.IID]['index']
        next(row for row in rows if row['index'] == index)['job_id'] = 'conflicting-job'
        write_json(bdir/'results.json', rows)
        before = (self.state/'registry.json').read_bytes()
        self.assertEqual(self.cli('verdicts', '--batch', str(bdir), '--file', str(bdir/'import.json'))[0], 4)
        self.assertEqual((self.state/'registry.json').read_bytes(), before)

    def test_r4_02_guard_ffprobe_allowance_is_narrow(self):
        """r4 #2: an untrusted binary named ffprobe, URLs/playlists and missing files are denied."""
        if 'offline38' not in sys.modules:
            self.skipTest('нужен run38: guard и окружение дочерних процессов')
        import offline38 as guard
        args = ['-v', 'error', '-show_streams', '-show_format', '-of', 'json']
        fixture = guard.SCRATCH/'tmp'/'TEST-r4-probe.png'
        fixture.parent.mkdir(parents=True, exist_ok=True)
        fixture.write_bytes(b'\x89PNG\r\n\x1a\n')
        trusted = sorted(guard.TRUSTED_FFPROBE)
        denied = [[str(guard.ROOT.parent/'arbitrary'/'ffprobe.exe'), *args, str(fixture)],
                  [str(trusted[0]) if trusted else 'ffprobe', *args, str(guard.SCRATCH/'TEST-remote.m3u8')],
                  [str(trusted[0]) if trusted else 'ffprobe', *args, str(guard.SCRATCH/'TEST-missing.png')],
                  [str(trusted[0]) if trusted else 'ffprobe', *args, 'https://example.com/TEST-x.png']]
        with guard.expected_denials('r4 ffprobe allowance negative tests'):
            for argv in denied:
                with self.assertRaises(PermissionError, msg=repr(argv)):
                    guard.command_allowed(argv)
        if trusted:
            guard.command_allowed([str(trusted[0]), *args, str(fixture)])

    def test_r4_03_real_gallery_export_handler_carries_viewed_sha(self):
        """r4 #3: run the gallery's own JavaScript (click verdict, click Export) and import what it produced."""
        import shutil, subprocess
        from factory.tests.offline_support38 import allow_command
        node = shutil.which('node')
        if not node:
            self.skipTest('Node unavailable for the gallery fake DOM')
        bdir, batch, ids = self.real()
        self.assertEqual(self.cli('gallery', '--batch', str(bdir))[0], 0)
        page = (bdir/'gallery.html').read_text(encoding='utf-8')
        card = re.search(r'<article class="card" data-id="%s" data-job="([^"]*)" data-verdict="([^"]*)" data-file-sha256="([0-9a-f]{64})" data-verdict-file-sha256="([^"]*)"' % self.IID, page)
        self.assertIsNotNone(card)
        job, verdict, sha, vsha = card.groups()
        spec = bdir/'card.json'
        write_json(spec, dict(id=self.IID, job=job, verdict=verdict, fileSha256=sha, verdictFileSha256=vsha, batch=batch['batch_id'], click='approve'))
        script = bdir/'gallery.js'
        from factory import outputs as O
        script.write_text(O.GALLERY_JS, encoding='utf-8')
        command = [node, '-e', NODE_EXPORT, str(spec), str(script)]
        with allow_command(command):
            result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        exported = json.loads(result.stdout)
        self.assertEqual(exported['verdicts'][self.IID], dict(v='approve', job=job, file_sha256=sha))
        write_json(bdir/'import.json', exported)
        code, _, err = self.cli('verdicts', '--batch', str(bdir), '--file', str(bdir/'import.json'))
        self.assertEqual(code, 0, err)
        self.assertEqual(read_json(self.state/'registry.json')['items'][self.IID]['verdict_file_sha256'], sha)


class Fix5(Base):
    """REVIEW-38-r5: pinned ffprobe trust with real media content, and base_ref regeneration of the owning batch."""
    IID = Fix3.IID
    real = r2.Fix2.real

    def test_r5_01_ffprobe_trust_is_pinned_and_content_checked(self):
        """r5 #1: trust is pinned in REQUIRED (children inherit it), PATH cannot widen it, and a text file named .png is denied."""
        if 'offline38' not in sys.modules:
            self.skipTest('нужен run38: guard и окружение дочерних процессов')
        import offline38 as guard
        self.assertIn('FACTORY_TEST_FFPROBE', guard.REQUIRED)
        self.assertEqual(guard.REQUIRED['FACTORY_TEST_FFPROBE'], guard.os.environ['FACTORY_TEST_FFPROBE'])
        args = ['-v', 'error', '-show_streams', '-show_format', '-of', 'json']
        fake = guard.SCRATCH/'tmp'/'TEST-playlist.png'
        fake.parent.mkdir(parents=True, exist_ok=True)
        fake.write_text('#EXTM3U\nhttps://example.com/x\n', encoding='utf-8')
        trusted = sorted(guard.TRUSTED_FFPROBE)
        if not trusted:
            self.skipTest('no bundled ffprobe pinned on this machine')
        with guard.expected_denials('r5 ffprobe content negative test'):
            with self.assertRaises(PermissionError):
                guard.command_allowed([str(trusted[0]), *args, str(fake)])

    def test_r5_02_base_ref_verdict_regenerates_the_owning_batch(self):
        """r5 #2: a verdict for a pack's base (base_ref) regenerates gallery/CSV of the batch that owns the base."""
        from unittest.mock import patch
        bdir, batch, ids = self.real()
        pack_dir = self.out/'AIF-20261007-901'
        pack_dir.mkdir()
        write_json(pack_dir/'batch.json', dict(batch, batch_id='AIF-20261007-901',
                                              pack=dict(base_ref=self.IID, base_batch=batch['batch_id'])))
        seen = []
        with patch.object(O, '_regenerate', side_effect=lambda a, d: seen.append((a.batch, str(d)))):
            code, _, err = self.cli('verdict', '--batch', str(pack_dir), '--id', self.IID, '--v', 'rework')
        self.assertEqual(code, 0, err)
        self.assertEqual(seen, [(str(bdir), str(bdir))])
