"""Round 3: static subscription defaults, explicit paid profiles, no live calls."""
import contextlib
import copy
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from factory import factory as F
import concepts as C
from core import read_json, write_json
from prompt_builder import load_presets

class StaticDefaultsTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.root=Path(self.tmp.name);self.out=self.root/'out';self.state=self.root/'state'
  self.env=patch.dict(os.environ,FACTORY_CODEX_BIN='__disabled__',VIF_HF_CLI='__disabled__',FACTORY_UNATTENDED='0',FACTORY_NOW='2026-10-05T12:00:00+03:00')
  self.env.start();self.addCleanup(self.env.stop)
 def cli(self,*args):
  out,err=io.StringIO(),io.StringIO()
  with contextlib.redirect_stdout(out),contextlib.redirect_stderr(err):
   code=F.main([*args,'--out',str(self.out),'--state',str(self.state)])
  return code,out.getvalue(),err.getvalue()
 def batches(self):return sorted(self.out.glob('*/batch.json'))
 def last(self):return read_json(self.batches()[-1])
 def test_every_static_format_uses_subscription_with_identical_prompt(self):
  p=load_presets();self.assertEqual(p['models']['static_default'],'chatgpt')
  seen=set()
  for c in p['concepts']:
   for fmt in c['formats']:
    card=dict(c,formats=[fmt]);ratios=p['formats'][fmt]['ratios']
    with contextlib.redirect_stderr(io.StringIO()):slots=C.concept_slots(p,card,1,None,ratios,{})
    auto=F.plan_items(p,slots,1,'AIF',False,None)[0]
    explicit=F.plan_items(p,slots,1,'AIF',False,'chatgpt')[0]
    paid=F.plan_items(p,slots,1,'AIF',False,'grid' if c.get('grid') else 'default')[0]
    self.assertEqual((auto['model'],auto['params'],auto['est_credits']),('chatgpt_imagegen',{},0))
    self.assertEqual(auto['prompt'],paid['prompt']);self.assertEqual(auto['copy'],paid['copy'])
    self.assertEqual(auto['prompt'],explicit['prompt']);seen.add(fmt)
  combo=('spam_calls','casting_card',None,'flat_illustration',F.pick_hook(p,'spam_calls','casting_card',0,False))
  item=F.plan_items(p,[(combo,'1:1')],1,'AIF',False,None)[0]
  self.assertEqual(item['model'],'chatgpt_imagegen');seen.add(item['format'])
  self.assertEqual(seen,set(p['formats']))
 def test_plan_pack_iterate_redo_and_old_batch_untouched(self):
  self.assertEqual(self.cli('plan','--concept','C17','--n','1','--ratios','9:16','--model','grid')[0],0)
  source=self.batches()[0];before=source.read_bytes();parent=read_json(source)['items'][0]
  self.assertEqual(self.cli('iterate','--from',parent['id'],'--change','ratio=4:5','--n','1')[0],0)
  self.assertEqual(self.last()['items'][0]['model'],'chatgpt_imagegen')
  write_json(self.state/'registry.json',dict(items={parent['id']:dict(batch_id=read_json(source)['batch_id'],text_check=dict(status='fail'),risk_flags=[])},next_concept=2))
  self.assertEqual(self.cli('redo','--batch',str(source.parent))[0],0)
  item=self.last()['items'][0];self.assertEqual(item['model'],'chatgpt_imagegen');self.assertEqual(item['prompt'],parent['prompt'])
  self.assertEqual(C.conflict_flags(load_presets(),item),[])
  code,out,err=self.cli('pack','--concept','C18','--size','1')
  self.assertEqual(code,0,out+err);self.assertIn('1 картинок по подписке · 0 кр.',out)
  info=self.last()['pack'];self.assertEqual(info['summary'],'1 картинок по подписке · 0 кр.')
  self.assertEqual(info['generate_command'],'gen --confirm-images 1');self.assertIn(info['summary'],info['generate_button'])
  self.assertEqual(source.read_bytes(),before)
 def test_explicit_profiles_and_iterate_flag(self):
  for profile,model,cost in [('default','nano_banana_pro',2),('alt','gpt_image_2_5',1.5),('grid','gpt_image_2',6.5)]:
   self.out=self.root/profile
   code,out,err=self.cli('plan','--concept','C17','--n','1','--model',profile);self.assertEqual(code,0,out+err)
   item=self.last()['items'][0];self.assertEqual((item['model'],item['est_credits']),(model,cost))
  parent=item
  self.assertEqual(self.cli('iterate','--from',parent['id'],'--change','ratio=4:5','--n','1','--model','default')[0],0)
  self.assertEqual(self.last()['items'][0]['model'],'nano_banana_pro')
 def test_unattended_planning_refuses_default_and_accepts_explicit_paid(self):
  for args in [('plan','--concept','C01','--n','1'),('plan','--concept','C17','--n','1'),('pack','--concept','C01','--size','2'),('pack','--concept','C17','--size','1')]:
   with patch.dict(os.environ,FACTORY_UNATTENDED='1'):
    code,out,err=self.cli(*args);self.assertEqual(code,3,out+err);self.assertIn('human quota decision',err)
   self.assertFalse(self.batches())
  self.assertEqual(self.cli('plan','--concept','C17','--n','1','--model','grid')[0],0)
  source=self.batches()[0];parent=self.last()['items'][0]
  write_json(self.state/'registry.json',dict(items={parent['id']:dict(batch_id=self.last()['batch_id'],text_check=dict(status='fail'),risk_flags=[])},next_concept=2))
  with patch.dict(os.environ,FACTORY_UNATTENDED='1'):
   for args in [('iterate','--from',parent['id'],'--change','ratio=4:5','--n','1'),('redo','--batch',str(source.parent))]:
    code,out,err=self.cli(*args);self.assertEqual(code,3,out+err);self.assertIn('human quota decision',err)
   self.assertEqual(self.cli('pack','--concept','C18','--size','1','--model','grid')[0],0)
   self.assertEqual(self.cli('iterate','--from',parent['id'],'--change','ratio=4:5','--n','1','--model','grid')[0],0)
   self.assertEqual(self.cli('redo','--batch',str(source.parent),'--model','grid')[0],0)
 def test_paid_base_cannot_make_subscription_pack_mixed(self):
  self.assertEqual(self.cli('pack','--concept','C01','--size','2','--vary','hook','--model','default')[0],0)
  source=self.batches()[0];before=source.read_bytes()
  code,out,err=self.cli('pack','--concept','C01','--size','2','--vary','hook')
  self.assertEqual(code,0,out+err);b=self.last();self.assertEqual(len(b['items']),2)
  self.assertTrue(all(i['model']=='chatgpt_imagegen' for i in b['items']));self.assertNotIn('base_ref',b['pack'])
  self.assertEqual(source.read_bytes(),before)

if __name__=='__main__':unittest.main()
