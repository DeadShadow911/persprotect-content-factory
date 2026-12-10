"""Integration regressions for lesson workflows. Every external provider is a fake."""
from copy import deepcopy
from pathlib import Path
import json
from unittest.mock import patch
from factory.tests.test_brief38 import Base
from factory.tests import test_lessons_statics as fixtures
from factory.tests.test_imagecheck import png
from core import read_json,write_json


class Integration(Base):
    approved=fixtures.Statics.approved

    def test_resource_roots_do_not_capture_number_allocator_overrides(self):
        import importlib,core,lessons,lessons_static,lessons_grids,lesson_models,physical_hook,lesson_avatar,lesson_local
        modules=[lessons,lessons_static,lessons_grids,lesson_models,physical_hook,lesson_avatar,lesson_local]
        try:
            with patch.object(core,'HERE',self.root):
                for module in modules:
                    importlib.reload(module)
                    self.assertEqual(module.HERE,Path(module.__file__).resolve().parent)
        finally:
            for module in modules:importlib.reload(module)

    def test_compose_uses_anim_still_qa_and_own_human_export(self):
        """L1.9 L1.10 L1.8: compose uses existing anim still lifecycle and blocks stale QA."""
        import lessons_static as S
        import anim_still as A
        from anim_compile import RATIOS
        from textcheck import expected_strings
        bdir,b,item=self.approved(method='compose')
        def produce(bdir,batch):
            def raster(it,dest):dest.write_bytes(png(*RATIOS[it['ratio']]));return dict(overflow=False)
            expected=expected_strings(batch['items'][0])
            return A.compose_batch(bdir,batch,rasterizer=raster,engine=lambda p:expected)
        result=S.compose(item['id'],1,self.out,self.state,renderer=produce);target=self.out/result['batch_id'];iid=result['items'][0]['id']
        # The public anim-still rerender path must recognize the compose manifest.
        def raster(it,dest):dest.write_bytes(png(*RATIOS[it['ratio']]));return dict(overflow=False)
        A.still_batch(target,only=[iid],rasterizer=raster,engine=lambda p:expected_strings(result['items'][0]))
        self.assertEqual(len(read_json(target/'stills/qa.json')),2)
        # The browser starts at about:blank: embed pixels, do not ask it to load file://.
        captured=[]
        class Page:
            def set_viewport_size(self,size):pass
            def set_content(self,html):captured.append(html)
            def evaluate(self,js):return dict(overflow=False)
            def screenshot(self,path):Path(path).write_bytes(png(*RATIOS[item['ratio']]))
            def close(self):pass
        class Browser:
            browser=None
            def __enter__(self):self.browser=self;return self
            def __exit__(self,*args):pass
            def new_page(self):return Page()
        with patch('anim_render.ChromiumStates',return_value=Browser()):
            A.compose_batch(target,result,engine=lambda p:expected_strings(result['items'][0]))
        self.assertIn('src="data:image/png;base64,',captured[0]);self.assertNotIn('src="file:',captured[0])
        with self.assertRaises(ValueError):A.export_stills(target)
        A.record_verdict(target,iid,'approve','Max','checked hero and exact overlay')
        dest=A.export_stills(target);self.assertTrue((dest/(iid+'.png')).is_file())
        (target/'stills'/(iid+'.png')).write_bytes(png(7,7))
        with self.assertRaises(ValueError):A.export_stills(target)

    def test_executable_recipe_and_target_params_not_silent_defaults(self):
        """L4.8 SD.9 CALL.7: recipe is discoverable; duration/ratio/QC survive into the paid request."""
        import vif_recipes
        import lesson_models as M
        from factory.tests.test_lessons_video import Prompts
        self.assertIn('physical_hook',vif_recipes.load_recipes(research_file=None)['recipes'])
        frame=self.root/'frame.png';frame.write_bytes(png(9,16))
        media={'image_references':[str(frame)]}
        p=M.plan(dict(model='seedance_2_0',prompt_spec=Prompts().spec(),media=media),self.out,self.state)
        self.assertEqual(p['items'][0]['params']['duration'],6);self.assertEqual(p['items'][0]['params']['aspect_ratio'],'9:16')
        bad=Prompts().spec()
        with self.assertRaises(ValueError):M.plan(dict(model='seedance_2_0',prompt_spec=bad,media=media,params={'duration':12}),self.out,self.state)

    def test_paid_raw_copy_cannot_bypass_bank_or_draft_approval(self):
        """L0.20 L1.25 L2.8: model adapters retain bank/draft copy gates."""
        import lesson_models as M
        with self.assertRaises(ValueError):M.plan(dict(model='nano_banana_pro',prompt='Print new ad: Guaranteed to stop every call.'),self.out,self.state)
        with self.assertRaises(ValueError):M.plan(dict(model='nano_banana_pro',prompt='Print supplied copy',copy={'hook':'Made up copy without approval'}),self.out,self.state)

    def test_critic_binds_to_job_and_grids_approval_revalidates(self):
        """L3.3 L3.15 CALL.5 CALL.6: changed artifacts and changed draft copy are not silently trusted."""
        import lessons_static as S
        import lessons_grids as G
        bdir,b,item=self.approved();path=bdir/'img'/(item['id']+'.png');path.write_bytes(png(4,4))
        with self.assertRaises(ValueError):S.critic(bdir,self.state,runner=lambda *a,**k:dict(warnings=[],fix_ru=''))
        from prompt_builder import load_presets
        rows=G.draft('spam_calls',6,self.state,runner=lambda *a,**kw:dict(grids=G.example_set(load_presets(),'spam_calls')))
        stored=read_json(G.store(self.state));stored['grids'][0]['tiles'][0]['title']='this title is too long';write_json(G.store(self.state),stored)
        with self.assertRaises(ValueError):G.approve(rows[0]['id'],'Max approves',self.state)

    def test_voice_lipsync_duration_and_actual_frame_evidence(self):
        'L4.18 L2.13 L2.14 L4.7: audio >15 s refuses; QC binds to the paid first frame.'
        import lesson_models as M
        audio=self.root/'a.wav';audio.write_bytes(b'fake')
        with self.assertRaises(ValueError):M.plan(dict(model='sync_so',prompt='Use approved supplied speech',media={'audio_references':[str(audio)]},params={'duration':16}),self.out,self.state)
        import physical_hook as P
        card=P.lock('spam_calls',P.start('spam_calls')['hooks'][0]['id'],'paper_press')
        video=self.root/'proven.mp4';video.write_bytes(b'fake tested video')
        from lesson_models import sha,digest
        card['empirical']=dict(video=str(video),sha256=sha(video),note='Max: same mechanism works',contract_sha256=digest({k:card[k] for k in ('motion_contract','complexity','object','material','text_method')}))
        card['empirical']['invariants_sha256']=digest(dict(invariants=card['invariants'],protected_zone=card['protected_zone'],camera=card['camera']))
        self.assertTrue(P.grade(card)['proven']);card['motion_contract']['contact']='somewhere else'
        with self.assertRaises(ValueError):P.grade(card)
