"""Local compositor tests: fixtures are TEST ONLY, never approved ads."""
import copy
import importlib.util
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import unittest
import wave
import zlib

DIR = Path(__file__).resolve().parents[1] / 'creative_control'
MODULE = DIR / 'tixu_zoom.py'

def api():
    if not MODULE.exists():
        return None
    spec = importlib.util.spec_from_file_location('tixu_zoom', MODULE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def fixtures():
    directory = DIR / 'test-fixture'
    directory.mkdir(exist_ok=True)
    source = directory / 'TEST-source.png'
    def chunk(kind, data):
        return struct.pack('>I',len(data)) + kind + data + struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
    pixels = b''.join(b'\x00'+b''.join(bytes((x%256,y%256,(x+y)%256)) for x in range(360)) for y in range(640))
    source.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',360,640,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(pixels))+chunk(b'IEND',b''))
    music = directory / 'TEST-sine.wav'
    with wave.open(str(music),'wb') as out:
        out.setparams((1,2,48000,0,'NONE','not compressed'))
        out.writeframes(b''.join(struct.pack('<h',int(3000*math.sin(2*math.pi*220*n/48000))) for n in range(48000*15)))
    return source, music


def spec_for(mod):
    source, music = fixtures()
    return {'media_type':'living_static','creative_family':'static_zoom_music',
        'rendering_route':'chatgpt_static_local_zoom','image_source':'import_approved_static',
        'local_route_approval':'TEST ONLY explicitly approved local technical fixture',
        'static_source':{'path':str(source),'sha256':mod.sha256(source),'approved':True,
            'approval_evidence':'TEST fixture approval, not a real ad','copy_review_evidence':'TEST pixels only',
            'crop_review_evidence':'TEST 5% safe edges reviewed'},
        'zoom':{'profile':'breathe','amount_percent':5,'anchor_x':0.5,'anchor_y':0.5,'whole_frame':True,
            'fps':30,'width':1080,'height':1920,'duration_s':15,'approved':True,'approval_evidence':'TEST choice only'},
        'music':{'path':str(music),'sha256':mod.sha256(music),'approved':True,
            'approval_evidence':'TEST tone explicitly selected','license_evidence':'Own synthetic test tone; not real music',
            'ad_license_status':'prototype_only','loudness_lufs':-18,'true_peak_db':-1.5,
            'processing_approval_evidence':'TEST local loudnorm target approved','fade_in_s':0,'fade_out_s':0},
        'prototype_fixture':True}


class ZoomTests(unittest.TestCase):
    def test_source_inspection_and_strict_approval_rights_hash_gates(self):
        mod = api()
        self.assertTrue(hasattr(mod,'validate_spec'),'Missing source/music approval gates')
        spec = spec_for(mod)
        metadata = mod.inspect_source(spec['static_source']['path'])
        self.assertEqual((metadata['width'],metadata['height']),(360,640))
        self.assertEqual(metadata['sha256'],spec['static_source']['sha256'])
        self.assertEqual(mod.validate_spec(spec,prototype=True),[])
        self.assertTrue(mod.validate_spec(spec), 'Prototype cannot become ad')
        cases = [('static_source','sha256','0'*64),('static_source','approved',False),
                 ('static_source','approval_evidence',''),('static_source','crop_review_evidence',''),
                 ('music','sha256','0'*64),('music','license_evidence',''),('music','approved',False),
                 ('zoom','approved',False),('zoom','amount_percent',20),('zoom','width',1082),
                 ('zoom','whole_frame',False),('zoom','profile','pan'),('music','path','missing.wav')]
        for section,key,value in cases:
            bad=copy.deepcopy(spec);bad[section][key]=value
            self.assertTrue(mod.validate_spec(bad,prototype=True),(section,key))
        for key,value in [('local_route_approval',''),('rendering_route','direct_higgsfield'),
                          ('image_source','api'),('text_overlay','NEW COPY'),('effects',['reveal']),('motion',{'subject':'blink'})]:
            bad=copy.deepcopy(spec);bad[key]=value
            self.assertTrue(mod.validate_spec(bad,prototype=True),key)
        bad=copy.deepcopy(spec);bad['static_source']['path']='missing.png'
        self.assertTrue(mod.validate_spec(bad,prototype=True))
        bad=copy.deepcopy(spec);bad['music']['ad_license_status']='licensed';bad['prototype_fixture']=False
        self.assertEqual(mod.validate_spec(bad),[])

    def test_nonfinite_and_malformed_spec_fail_closed(self):
        mod=api();spec=spec_for(mod)
        for section,key,value in [('zoom','duration_s',float('nan')),('zoom','fps',float('inf')),
                                  ('zoom','height',False),('music','path',[]),('static_source','sha256',{})]:
            bad=copy.deepcopy(spec);bad[section][key]=value
            self.assertTrue(mod.validate_spec(bad,prototype=True),(section,key))

    def test_real_jpeg_source_inspection(self):
        mod=api();source,_=fixtures()
        jpeg=source.with_name('TEST-source.jpg')
        if not jpeg.exists():
            mod.run([mod.tool('ffmpeg'),'-v','error','-n','-i',str(source),'-frames:v','1',str(jpeg)])
        inspected=mod.inspect_source(jpeg)
        self.assertEqual(inspected['codec'],'mjpeg')
        self.assertEqual((inspected['width'],inspected['height']),(360,640))

    def test_real_cli_render_decode_provenance_no_overwrite(self):
        mod = api()
        self.assertTrue(hasattr(mod,'render'),'Missing actual ffmpeg render')
        spec=spec_for(mod)
        out=DIR/'TEST-smoke-output'
        # A new unique output each run; existing render evidence never overwritten.
        import uuid
        out=DIR/('TEST-smoke-'+uuid.uuid4().hex[:8])
        spec_path=DIR/'test-fixture'/'TEST-spec.json'
        spec_path.write_text(json.dumps(spec,indent=2),encoding='utf8')
        cmd=[sys.executable,'-B','-X','utf8',str(MODULE),'render','--spec',str(spec_path),'--out',str(out),'--prototype']
        refused=subprocess.run(cmd,capture_output=True,text=True,encoding='utf8')
        self.assertNotEqual(refused.returncode,0)
        rendered=subprocess.run(cmd+['--confirm-local'],capture_output=True,text=True,encoding='utf8',timeout=600)
        self.assertEqual(rendered.returncode,0,rendered.stdout+rendered.stderr)
        manifest=json.loads((out/'manifest.json').read_text(encoding='utf8'))
        self.assertEqual(manifest['status'],'complete')
        self.assertFalse(manifest['ad_ready'])
        self.assertFalse(manifest['image_generated'])
        self.assertTrue(manifest['source_file_unchanged'])
        self.assertEqual(manifest['animation_credits'],0)
        self.assertIsNone(manifest['image_subscription_cost'])
        self.assertEqual(manifest['source_sha256'],spec['static_source']['sha256'])
        self.assertEqual(manifest['music_sha256'],spec['music']['sha256'])
        self.assertEqual(manifest['qa']['frame_count'],450)
        self.assertEqual(manifest['qa']['fps'],30)
        self.assertEqual((manifest['qa']['width'],manifest['qa']['height']),(1080,1920))
        self.assertTrue(manifest['qa']['full_decode_passed'])
        self.assertTrue(manifest['qa']['audio_present'])
        self.assertNotIn('drawtext',manifest['video_filter'])
        self.assertNotIn('overlay',manifest['video_filter'])
        again=subprocess.run(cmd+['--confirm-local'],capture_output=True,text=True,encoding='utf8')
        self.assertNotEqual(again.returncode,0)
        status=subprocess.run([sys.executable,str(MODULE),'status','--out',str(out)],capture_output=True,text=True,encoding='utf8')
        self.assertEqual(status.returncode,0)
        self.assertEqual(json.loads(status.stdout)['status'],'complete')
        (DIR/'TIXU-SMOKE-LATEST.json').write_text(json.dumps({'output':str(out),'manifest':manifest},indent=2),encoding='utf8')

    def test_silent_mode_needs_no_track_rights_and_renders_digital_silence(self):
        """Max 05.10: animated statics with music or without. Silent = no track, so no licence gate; QA measures silence."""
        import tempfile
        mod = api()
        spec = spec_for(mod)
        spec['music'] = {'mode': 'none', 'approved': True, 'approval_evidence': 'TEST: silent chosen'}
        self.assertEqual(mod.validate_spec(spec, prototype=True), [])
        ad = copy.deepcopy(spec); ad['prototype_fixture'] = False
        self.assertEqual(mod.validate_spec(ad), [], 'silent output needs no music licence')
        bad = copy.deepcopy(spec); bad['music']['path'] = 'x.wav'
        self.assertTrue(mod.validate_spec(bad, prototype=True), 'silent mode takes no track fields')
        bad = copy.deepcopy(spec); bad['music']['approved'] = False
        self.assertTrue(mod.validate_spec(bad, prototype=True))
        spec['zoom']['duration_s'] = 6
        with tempfile.TemporaryDirectory() as tmp:
            manifest = mod.render(spec, Path(tmp) / 'out', confirm_local=True, prototype=True)
        self.assertEqual(manifest['status'], 'complete')
        self.assertEqual(manifest['music_mode'], 'none')
        self.assertIsNone(manifest['music_sha256'])
        self.assertEqual(manifest['qa']['audio_mode'], 'none')
        self.assertLessEqual(manifest['qa']['max_volume_db'], -80)
        self.assertEqual(manifest['qa']['frame_count'], 180)

    def test_no_network_or_paid_dependencies(self):
        import ast
        tree=ast.parse(MODULE.read_text(encoding='utf8'))
        allowed={'__future__','math','argparse','hashlib','json','os','pathlib','shutil','subprocess','tempfile','time'}
        for node in ast.walk(tree):
            if isinstance(node,ast.Import): self.assertTrue(all(n.name in allowed for n in node.names))
            if isinstance(node,ast.ImportFrom): self.assertIn(node.module,allowed)

    def test_smooth_profiles_endpoints_midpoint(self):
        mod = api()
        self.assertIsNotNone(mod, 'Missing working local compositor')
        self.assertAlmostEqual(mod.zoom_scale('breathe',5,0,15),1)
        self.assertAlmostEqual(mod.zoom_scale('breathe',5,7.5,15),1.05)
        self.assertAlmostEqual(mod.zoom_scale('breathe',5,15,15),1)
        self.assertAlmostEqual(mod.zoom_scale('push',5,0,15),1)
        self.assertAlmostEqual(mod.zoom_scale('push',5,7.5,15),1.025)
        self.assertAlmostEqual(mod.zoom_scale('push',5,15,15),1.05)

if __name__ == '__main__':
    unittest.main()
