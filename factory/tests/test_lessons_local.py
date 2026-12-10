"""Local motion and assembly use fake renderers; lifecycle is independent from source PNGs."""
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from factory.tests import test_lessons_statics as fixtures
from factory.tests.test_brief38 import Base
from core import read_json,write_json


class Motion(Base):
    approved=fixtures.Statics.approved
    # Reuse the source fixture without inheriting its tests in the discovered suite.
    def test_trajectory_overview_and_text_boxes(self):
        """L1.7 L2.10 CALL.4: five local motion profiles, full-frame opening and OCR trajectory check."""
        import lesson_local as Z
        for profile in Z.PROFILES:
            trajectory=Z.trajectory(profile,6)
            self.assertEqual(trajectory[0]['scale'],1);self.assertEqual(trajectory[1]['scale'],1)
            self.assertTrue(all(0<=r['x']<=1 and 0<=r['y']<=1 and 1<=r['scale']<=1.15 for r in trajectory))
            self.assertEqual(Z.text_path(trajectory,None)['status'],'unchecked')
            self.assertEqual(Z.text_path(trajectory,[[.45,.45,.1,.1]])['status'],'PASS')
        self.assertEqual(Z.text_path(Z.trajectory('push',6),[[0,0,.2,.2]])['status'],'FAIL')

    def test_zoom_ids_lineage_independent_verdict_and_music_gate(self):
        """L1.7 L2.10: a source PNG approval never approves its zoom MP4."""
        import lesson_local as Z
        bdir,b,item=self.approved()
        def render(it,dest):dest.write_bytes(b'fake local mp4');return {'technical':'PASS'}
        result=Z.zoom_batch([item['id']],self.out,self.state,'tour',renderer=render)
        it=result['items'][0];self.assertNotEqual(it['id'],item['id']);self.assertEqual(it['source_id'],item['id'])
        self.assertEqual(it['verdict'],'pending');self.assertEqual(it['text']['status'],'unchecked')
        path=self.out/result['batch_id']/'local-manifest.json'
        with self.assertRaises(ValueError):Z.export(path,self.root/'export')
        Z.verdict(path,it['id'],'approve','Max reviewed motion and text across the whole clip')
        self.assertEqual(len(Z.export(path,self.root/'export')),1)
        media=path.parent/it['file'];media.write_bytes(b'changed')
        with self.assertRaises(ValueError):Z.export(path,self.root/'export')
        with patch('anim_music.export_gate',side_effect=ValueError('missing license')) as gate:
            with self.assertRaises(ValueError):Z.zoom_batch([item['id']],self.out,self.state,'push',music={'track_id':'bad'},renderer=render)
            self.assertTrue(gate.called)

    def test_local_concat_ending_and_subtle_hf_plan(self):
        'CALL.10 KL.8 SD.8 L4.8 L2.9: approved static ending; subtle 3–5s optional I2V remains a priced plan.'
        import lesson_local as Z
        bdir,b,item=self.approved();video=self.root/'hook.mp4';video.write_bytes(b'fake fetched mp4')
        seen=[]
        def render(it,dest):seen.append(it);dest.write_bytes(b'fake concat');return {'technical':'PASS'}
        result=Z.concat_ending(video,item['id'],self.out,self.state,self.out,self.state,renderer=render)
        self.assertEqual(seen[0]['operation'],'concat');self.assertEqual(seen[0]['ending_id'],item['id'])
        self.assertEqual(result['items'][0]['verdict'],'pending')
        plan=Z.subtle(item['id'],self.out,self.state,self.out,self.state,model='seedance_2_0',duration=4)
        self.assertIsNone(plan['est_credits']);self.assertIn('subtle',plan['items'][0]['prompt'])
        with self.assertRaises(ValueError):Z.subtle(item['id'],self.out,self.state,self.out,self.state,duration=6)

