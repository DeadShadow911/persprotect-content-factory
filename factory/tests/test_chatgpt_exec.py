"""Subscription executor integration against a real subprocess running a FAKE codex."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zlib
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from factory import factory as F
import jobs as J
import outputs
import static_exec
from executors import chatgpt_codex as E
from core import read_json,write_json
from prompt_builder import load_presets
from textcheck import expected_strings
import concepts as C

FAKE = r'''
import json,os,sys,time,struct,zlib
from pathlib import Path
if sys.argv[1:]==['login','status']:
 print('Logged in using ChatGPT');sys.exit(0)
p=Path.cwd();item=json.loads(Path(os.environ['FAKE_BATCH']).read_text('utf-8'))['items'][0]
j=json.loads((Path(os.environ['FAKE_BATCH']).parent/'jobs.json').read_text('utf-8'))
assert j['jobs'][str(item['index'])]['status']=='submitting'
assert sys.stdin.read()==''
assert (p/'prompt.txt').read_bytes()==item['prompt'].encode('utf-8')
assert all(ord(c)<128 for c in sys.argv[-1]) and 'verbatim, unchanged' in sys.argv[-1]
counter=Path(os.environ['FAKE_COUNTER']);counter.write_text(counter.read_text()+'1' if counter.exists() else '1')
mode=os.environ.get('FAKE_MODE','success')
if mode=='timeout': time.sleep(10)
if mode=='api': print('exec\npython C:/skills/scripts/image_gen.py generate --prompt test\n succeeded in 1ms:\noutput/imagegen/test.png');sys.exit(0)
if mode=='docs': print('OPENAI_API_KEY image_gen.py CLI fallback docs only; Write final artifacts under output/imagegen/.')
if mode=='real': print(Path(os.environ['FAKE_REAL_LOG']).read_text('utf-8'))
if mode=='exit': sys.exit(1)
if mode=='missing': sys.exit(0)
if mode=='rejected':
 print('2026-11-02T15:39:39.041220Z ERROR codex_core::tools::router: error=invalid type: map, expected a string at line 1 column 10');sys.exit(0)
if mode=='rejected_generated':
 print('2026-11-02T15:39:39.041220Z ERROR codex_core::tools::router: error=invalid type: map, expected a string at line 1 column 10')
 print('C:/Users/x/.codex/generated_images/abc/exec-test.png');sys.exit(0)
w,h={'9:16':(90,160),'4:5':(80,100),'1:1':(100,100)}[item['ratio']]
if mode=='wrong':w,h=100,100
if mode=='real':w,h=941,1672
raw=b''.join(b'\0'+bytes([120,150,180])*w for _ in range(h))
def chunk(name,data):return struct.pack('>I',len(data))+name+data+struct.pack('>I',zlib.crc32(name+data)&0xffffffff)
b=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b'')
if mode in ('fallback','stale'):
 target=Path(os.environ['FAKE_HOME'])/'generated_images'/'abcdefab-1234-1234-1234-123456789012'/'exec-test.png';target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(b)
 if mode=='stale':os.utime(target,(1,1))
 print(str(target.resolve()))
else:
 (p/'result.png').write_bytes(b if mode!='corrupt' else b'not png')
print('session id: abcdefab-1234-1234-1234-123456789012')
'''

class ChatGPTTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
  serial=patch('cp_runtime.SERIAL_ROOT',self.root/'codex-serial');serial.start();self.addCleanup(serial.stop)  # never wait for a real generation
  self.fake=self.root/'fake_codex.py';self.fake.write_text(FAKE,encoding='utf-8')
  from factory.tests.offline_support38 import register_script
  register_script(self.fake)
  self.bdir=self.root/'batch';self.state=self.root/'state';self.counter=self.root/'counter'
  p=load_presets();c=next(c for c in p['concepts'] if c['id']=='C17')
  items=F.plan_items(p,C.concept_slots(p,c,1,None,['9:16'],{}),1,'AIF',False,'chatgpt')
  self.batch=dict(batch_id='AIF-20261005-001',created='2026-10-05T12:00:00+03:00',prefix='AIF',est_credits=0,items=items)
  write_json(self.bdir/'batch.json',self.batch)
  self.env=patch.dict(os.environ,dict(FACTORY_CODEX_BIN=str(self.fake),FACTORY_UNATTENDED='0',FAKE_BATCH=str(self.bdir/'batch.json'),FAKE_COUNTER=str(self.counter),FAKE_HOME=str(self.root/'home'),FAKE_MODE='success',PYTHONIOENCODING='utf-8',VIF_HF_CLI='__disabled__'))
  self.env.start();self.addCleanup(self.env.stop)
 def submit(self,n=1,**kw): return E.submit_batch(self.bdir,self.state,n,log=lambda x:None,**kw)
 def journal(self):return J.load_jobs(self.bdir,self.batch)
 def test_success_exact_prompt_closed_stdin_journal_metadata(self):
  with patch.object(E.shutil,'which',return_value=None):r=self.submit()
  self.assertEqual(r['submitted'],[0]);rec=self.journal()['jobs']['0']
  self.assertEqual(rec['status'],'completed');self.assertEqual(rec['executor'],'chatgpt_codex')
  self.assertEqual(rec['billing'],'chatgpt_subscription');self.assertEqual(rec['native_size'],[90,160]);self.assertTrue(rec['low_res'])
  self.assertEqual(rec['session_id'],'abcdefab-1234-1234-1234-123456789012')
  self.assertTrue((self.bdir/'chatgpt'/self.batch['items'][0]['id']/'codex.log').exists())
  self.assertTrue((self.bdir/'img'/f"{self.batch['items'][0]['id']}.png").exists())
  self.submit(0);self.assertEqual(self.counter.read_text(),'1')
 def test_fallback_only_fresh_logged_generated_image(self):
  os.environ['FAKE_MODE']='fallback'
  with patch.object(E.shutil,'which',return_value=None):self.submit()
  self.assertEqual(self.journal()['jobs']['0']['status'],'completed')
 def test_wrong_aspect_rejected(self):
  os.environ['FAKE_MODE']='wrong';self.submit();self.assertEqual(self.journal()['jobs']['0']['error'],'wrong_aspect_ratio')
 def test_api_fallback_refused(self):
  os.environ['FAKE_MODE']='api';self.submit();self.assertEqual(self.journal()['jobs']['0']['error'],'api_fallback_refused')
 def test_success_protocol_fixture_accepted_with_fresh_native_png(self):
  # The former historical .log was not distributed in staging. A missing file
  # raised in the fake child -> exit 1 -> correct unknown. This is an explicitly
  # synthetic protocol replay, not evidence of a real image-generation run.
  os.environ['FAKE_MODE']='real';os.environ['FAKE_REAL_LOG']=str(ROOT/'tests/fixtures/chatgpt_real_success_g01.log')
  with patch.object(E.shutil,'which',return_value=None):self.submit()
  rec=self.journal()['jobs']['0'];self.assertEqual(rec['status'],'completed');self.assertEqual(rec['native_size'],[941,1672])
 def test_skill_text_only_is_accepted(self):
  os.environ['FAKE_MODE']='docs'
  with patch.object(E.shutil,'which',return_value=None):self.submit()
  self.assertEqual(self.journal()['jobs']['0']['status'],'completed')
 def test_fallback_detector_execution_and_written_artifacts(self):
  for command in ('python /skills/scripts/image_gen.py generate --prompt x', 'uv run python "C:/skills/scripts/image_gen.py" generate --prompt x', '"C:/Python/python.exe" "C:/skills/scripts/image_gen.py" generate --prompt x', 'Copy-Item result.png output/imagegen/test.png', 'python -u \\\n/skills/scripts/image_gen.py generate --prompt x'):
   with self.subTest(command=command):self.assertTrue(E.executed_fallback('exec\n'+command+'\n succeeded in 1ms:\ndone'))
  self.assertTrue(E.executed_fallback('Saved output/imagegen/test.png'))
  self.assertFalse(E.executed_fallback("exec\npython -c \"print('scripts/image_gen.py OPENAI_API_KEY')\"\n succeeded in 1ms:\nscripts/image_gen.py OPENAI_API_KEY"))
  self.assertFalse(E.executed_fallback('exec\nGet-Content SKILL.md\n succeeded in 1ms:\npython scripts/image_gen.py generate --out output/imagegen/test.png\nOPENAI_API_KEY\nSaved output/imagegen/example.png'))
 def test_timeout_unknown_no_resend(self):
  os.environ['FAKE_MODE']='timeout';r=self.submit(timeout=.3);self.assertEqual(r['unknown'],[0])
  os.environ['FAKE_MODE']='success';self.assertTrue(self.submit()['refused']);self.assertEqual(self.counter.read_text(),'1')
  status=J.batch_status(self.batch,self.journal());self.assertEqual(status['unknown'],[0])
 def test_crash_durable_intent_unknown_no_resend(self):
  with patch.object(E,'run_item',side_effect=RuntimeError('crash')):
   with self.assertRaises(RuntimeError):self.submit()
  self.assertEqual(self.journal()['jobs']['0']['status'],'submitting')
  self.assertTrue(self.submit()['refused']);self.assertFalse(self.counter.exists())
 def test_mismatch_and_credit_confirmation_refused_before_call(self):
  for n in (None,0,2):
   with self.assertRaises(Exception):self.submit(n)
  with self.assertRaises(Exception):self.submit(confirm_credits=0)
  self.assertFalse(self.counter.exists());self.assertFalse((self.bdir/'jobs.json').exists())
 def test_mixed_models_refused_before_call(self):
  b=json.loads(json.dumps(self.batch));b['items'].append(dict(b['items'][0],index=1,id='AIF_002_v1_9x16',concept='AIF_002',model='gpt_image_2_5',est_credits=1.5));b['est_credits']=1.5;write_json(self.bdir/'batch.json',b)
  with self.assertRaisesRegex(Exception,'mixed-model'):self.submit(2)
  self.assertFalse(self.counter.exists())
 def test_unattended_refused(self):
  os.environ['FACTORY_UNATTENDED']='1'
  with self.assertRaisesRegex(Exception,'UNATTENDED'):self.submit()
  self.assertFalse(self.counter.exists())
 def test_missing_corrupt_stale_and_nonzero_exit(self):
  for mode,error in (('missing','missing_png'),('corrupt','invalid_png'),('stale','missing_png'),('exit','codex_exit_1')):
   with self.subTest(mode=mode):
    root=self.bdir;self.bdir=self.root/mode;write_json(self.bdir/'batch.json',self.batch);os.environ['FAKE_BATCH']=str(self.bdir/'batch.json');os.environ['FAKE_MODE']=mode
    self.submit();self.assertIn(error,self.journal()['jobs']['0']['error']);self.bdir=root
 def test_tool_call_rejected_is_retryable_only_without_a_generated_image(self):
  self.assertIn('plain text',E.instruction(dict(ratio='4:5',refs=[])))
  os.environ['FAKE_MODE']='rejected'
  self.submit();rec=self.journal()['jobs']['0']
  self.assertEqual((rec['status'],rec.get('job_id')),('submission_failed',None));self.assertIn('codex_tool_call_rejected',rec['error'])
  os.environ['FAKE_MODE']='success'
  self.submit();rec=self.journal()['jobs']['0']
  self.assertEqual(rec['status'],'completed');self.assertEqual(self.counter.read_text(),'11')
  os.environ['FAKE_MODE']='rejected_generated'
  root=self.bdir;self.bdir=self.root/'rejected_generated';write_json(self.bdir/'batch.json',self.batch);os.environ['FAKE_BATCH']=str(self.bdir/'batch.json')
  self.submit();self.assertEqual(self.journal()['jobs']['0']['error'],'missing_png');self.bdir=root
 def test_results_ingest_ocr_album_verdict_export_pipeline(self):
  a=argparse.Namespace(batch=str(self.bdir),state=str(self.state),out=str(self.root),results=None,no_download=False,confirm_credits=None,confirm_images=1,timeout=10,interval=0)
  with patch.object(E.shutil,'which',return_value=None),patch('textcheck.ocr',return_value=expected_strings(self.batch['items'][0])),patch.object(outputs.urllib.request,'urlretrieve',side_effect=AssertionError('network forbidden')):
   self.assertEqual(static_exec.cmd_gen(a),0)
  rows=read_json(self.bdir/'results.json');self.assertEqual(rows[0]['native_size'],[90,160])
  rec=read_json(self.state/'registry.json')['items'][self.batch['items'][0]['id']];self.assertEqual(rec['text_check']['status'],'pass')
  import pack
  self.assertEqual(len(pack.album(self.bdir,self.state)['items']),1)
  a.id=self.batch['items'][0]['id'];a.v='approve';a.reason='fake test';a.reviewer='test';a.more=None
  self.assertEqual(outputs.cmd_verdict(a),0)
  from export import cmd_export
  a.all_verified=False;a.zip=False;self.assertEqual(cmd_export(a),0)
  self.assertEqual((self.bdir/'export'/f'{a.id}.png').read_bytes(),(self.bdir/'img'/f'{a.id}.png').read_bytes())
  self.assertEqual(J.cmd_results(a),0)
  self.assertEqual(rows,read_json(self.bdir/'results.json'))
 def test_capabilities_probes_fake_only_and_disabled_discovery(self):
  self.assertTrue(E.availability()['available'])
  os.environ['FACTORY_CODEX_BIN']='__disabled__'
  with patch.object(E.subprocess,'run',side_effect=AssertionError('must not call')):self.assertFalse(E.availability()['binary_found'])
 def test_max_three_attempts_after_explicit_proven_release(self):
  os.environ['FAKE_MODE']='timeout'
  valid={0}
  for n in range(3):
   self.submit(timeout=.3)
   journal=self.journal()
   refused=J.release(journal,[0],'fake evidence: no generation exists',{})
   if n<2:self.assertEqual(refused,[])
   else:self.assertTrue(refused)
   J.save_jobs(self.bdir,journal,valid)
  self.assertTrue(self.submit()['refused']);self.assertEqual(len(self.journal()['jobs']['0']['attempts']),3)
 def test_native_sizes_for_square_and_portrait(self):
  for ratio in ('1:1','4:5'):
   with self.subTest(ratio=ratio):
    self.bdir=self.root/ratio.replace(':','x')
    if ratio=='4:5':
     p=load_presets();c=next(c for c in p['concepts'] if c['id']=='C17');items=F.plan_items(p,C.concept_slots(p,c,1,None,[ratio],{}),1,'AIF',False,'chatgpt')
    else:
     p=load_presets();combo=('spam_calls','alert_card',None,'screenshot_ui','Getting spam calls? Check if your info was exposed');items=F.plan_items(p,[(combo,ratio)],1,'AIF',False,'chatgpt')
    self.batch=dict(self.batch,items=items);write_json(self.bdir/'batch.json',self.batch);os.environ['FAKE_BATCH']=str(self.bdir/'batch.json')
    with patch.object(E.shutil,'which',return_value=None):self.submit()
    self.assertEqual(self.journal()['jobs']['0']['status'],'completed')
 def test_lanczos_copy_export_and_native_preserved(self):
  original=E.subprocess.run
  def run(cmd,**kwargs):
   if cmd[0]!='fakeffmpeg':return original(cmd,**kwargs)
   self.assertIn('scale=1080:1920:flags=lanczos',cmd)
   w,h=1080,1920
   def chunk(n,d):return struct.pack('>I',len(d))+n+d+struct.pack('>I',zlib.crc32(n+d)&0xffffffff)
   raw=b''.join(b'\0'+b'\0'*(w*3) for _ in range(h))
   Path(cmd[-1]).write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b''))
   return argparse.Namespace(returncode=0)
  with patch.object(E.shutil,'which',return_value='fakeffmpeg'),patch.object(E.subprocess,'run',side_effect=run):self.submit()
  a=argparse.Namespace(batch=str(self.bdir),state=str(self.state),out=str(self.root),results=None,no_download=False,all_verified=True,zip=False)
  with patch('textcheck.ocr',return_value=expected_strings(self.batch['items'][0])):
   self.assertEqual(J.cmd_results(a),0);self.assertEqual(outputs.cmd_ingest(a),0)
  from export import cmd_export
  self.assertEqual(cmd_export(a),0)
  rec=self.journal()['jobs']['0'];self.assertIn('upscaled_path',rec)
  native=self.bdir/rec['native_path'];up=self.bdir/rec['upscaled_path'];export=self.bdir/'export'/native.name
  self.assertEqual(export.read_bytes(),up.read_bytes());self.assertNotEqual(export.read_bytes(),native.read_bytes())
  up.write_bytes(b'bad');self.assertEqual(cmd_export(a),0);self.assertEqual(export.read_bytes(),native.read_bytes())
 def test_subscription_selectable_for_long_text_concepts(self):
  p=load_presets();c=next(c for c in p['concepts'] if c['id']=='C02')
  slots=C.concept_slots(p,c,1,None,['9:16'],{'text_density':'explainer'})
  item=F.plan_items(p,slots,1,'AIF',False,'chatgpt')[0]
  self.assertEqual(item['model'],'chatgpt_imagegen');self.assertEqual(item['est_credits'],0)
  self.assertEqual(C.conflict_flags(p,item),[])
 def test_api_or_missing_login_refused_before_quota(self):
  with patch.object(E,'availability',return_value={'available':False}):
   with self.assertRaisesRegex(Exception,'login not confirmed'):self.submit()
  self.assertFalse(self.counter.exists());self.assertFalse((self.bdir/'jobs.json').exists())
 def test_higgsfield_refuses_images_gate(self):
  b=dict(self.batch,est_credits=1.5,items=[dict(self.batch['items'][0],model='gpt_image_2_5',est_credits=1.5)]);write_json(self.bdir/'batch.json',b)
  a=argparse.Namespace(batch=str(self.bdir),state=str(self.state),out=str(self.root),confirm_credits=2,confirm_images=1,timeout=1,interval=0)
  with patch.object(static_exec.H,'run_cli',side_effect=AssertionError('paid forbidden')):self.assertEqual(static_exec.cmd_gen(a),3)

if __name__=='__main__':unittest.main()
