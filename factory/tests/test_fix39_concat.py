"""Multi-part ffmpeg assembly. Integration uses only local synthetic media."""
from pathlib import Path
from unittest.mock import patch
import shutil
import subprocess
import unittest
from factory.tests.test_brief38 import Base
from factory.tests import test_lessons_statics as fixture


class Assembly(Base):
    approved=fixture.Statics.approved

    def test_multiple_parts_and_ending_reach_ffmpeg(self):
        import lesson_local as Z
        _,_,item=self.approved()
        clips=[self.root/f'part-{i}.mp4' for i in range(2)]
        for path in clips:path.write_bytes(b'fake synthetic video')
        commands=[]
        def run(cmd):commands.append(cmd);Path(cmd[-1]).write_bytes(b'fake joined video')
        def probe(path):
            if Path(path) in clips:return dict(format=dict(duration='1'),streams=[dict(codec_type='video')])
            return dict(format=dict(duration='4'),streams=[dict(codec_type='video',width=1080,height=1920,codec_name='h264')])
        with patch('creative_control.tixu_zoom.tool',return_value='ffmpeg'),patch('creative_control.tixu_zoom.run',side_effect=run),patch('creative_control.tixu_zoom.probe',side_effect=probe):
            result=Z.concat_parts(clips,item['id'],self.out,self.state,self.out,self.state)
        self.assertEqual(result['items'][0]['qa']['technical'],'PASS')
        self.assertEqual(len(result['items'][0]['inputs']),3)
        self.assertIn('concat=n=3:v=1:a=1',commands[0][commands[0].index('-filter_complex')+1])
        self.assertTrue(all(str(path.resolve()) in commands[0] for path in clips))

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'ffmpeg integration: binaries unavailable; no network installation')
    def test_ffmpeg_real_multi_part_color_order_duration_audio(self):
        """Marked integration; never count a skipped render as verified coverage."""
        import lesson_local as Z
        from creative_control.tixu_zoom import probe
        _,_,item=self.approved()
        clips=[]
        for i,color in enumerate(('red','blue')):
            path=self.root/f'TEST-part-{i}.mp4'
            subprocess.run([shutil.which('ffmpeg'),'-v','error','-y','-f','lavfi','-i',f'color={color}:s=108x192:r=30:d=1','-c:v','libx264','-pix_fmt','yuv420p',str(path)],check=True)
            clips.append(path)
        result=Z.concat_parts(clips,item['id'],self.out,self.state,self.out,self.state)
        it=result['items'][0];file=self.out/result['batch_id']/it['file'];info=probe(file)
        self.assertEqual(it['qa']['technical'],'PASS')
        self.assertAlmostEqual(float(info['format']['duration']),4,delta=.15)
        self.assertTrue(any(s['codec_type']=='audio' for s in info['streams']))
        colors=[]
        for t in (.4,1.4):
            rgb=subprocess.check_output([shutil.which('ffmpeg'),'-v','error','-ss',str(t),'-i',str(file),'-frames:v','1','-vf','scale=1:1','-f','rawvideo','-pix_fmt','rgb24','pipe:1'])
            colors.append(tuple(rgb[:3]))
        self.assertGreater(colors[0][0],colors[0][2]+100)
        self.assertGreater(colors[1][2],colors[1][0]+100)
