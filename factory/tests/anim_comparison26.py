"""Read-only archived before frames + current DOM pixels, offline comparison."""
import base64
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
from anim_render import ChromiumStates
from anim_compile import file_hash, PRESETS
from core import write_json

OUT=HERE/'tests/anim_preview26'


def compose(page, dest, cells, cols):
    uri=page.evaluate("""async ([files,cols])=>{
      await document.fonts.load('700 24px Geist');const c=document.createElement('canvas');
      c.width=cols*360;c.height=Math.ceil(files.length/cols)*674;
      const x=c.getContext('2d');x.fillStyle='white';x.fillRect(0,0,c.width,c.height);
      for(let i=0;i<files.length;i++){const [src,label]=files[i],im=new Image();im.src=src;await im.decode();
        const xx=(i%cols)*360,yy=Math.floor(i/cols)*674;x.fillStyle='#16181b';x.font='700 24px Geist';
        x.fillText(label,xx+12,yy+26);x.drawImage(im,xx,yy+34,360,640);}
      return c.toDataURL('image/png');
    }""",[[['data:image/'+('jpeg' if p.suffix.lower() in ('.jpg','.jpeg') else 'png')+';base64,'+
              base64.b64encode(p.read_bytes()).decode('ascii'),label] for p,label in cells],cols])
    dest.write_bytes(base64.b64decode(uri.split(',')[1]))


def main():
    with ChromiumStates(OUT) as b:
        p=b.browser.new_page();p.goto((PRESETS/'templates/A05/template.html').as_uri())
        before=[(HERE/'out-anim/AIF-20261003-008/AIF_008_v2_9x16.jpg','A10 before: cycle'),
                (OUT/'cells/A10_9x16_two_plus_one_light_overview/14.967_360.png','A10 after: two_plus_one'),
                (HERE/'out-anim/AIF-20261003-009/AIF_009_v2_9x16.jpg','A14 before: sidebar'),
                (OUT/'cells/A14_9x16_sidebar_light_overview/14.967_360.png','A14 after: rail 01/02')]
        compose(p,OUT/'before-after360.png',before,2)
        families=[('A05','numbered_stack'),('A10','two_plus_one'),('A14','paper_editorial')]
        cells=[(OUT/f'cells/{tid}_9x16_{layout}_light_overview/14.967_360.png',tid+' '+layout) for tid,layout in families]
        compose(p,OUT/'silhouettes360.png',cells,3)
        frames=[(OUT/f'cells/{tid}_9x16_{layout}_light_overview/{t:.3f}_360.png',tid+' '+label)
                for t,label in [(0,'0 s'),(3,'3 s'),(15-1/30,'final')] for tid,layout in families]
        compose(p,OUT/'timing360.png',frames,3)
        write_json(OUT/'comparisons.json',dict(source='Before = archived decoded JPEG; after = real Chromium 360 PNG, not new MP4.',
            inputs={str(path):file_hash(path) for path,label in before+cells+frames},
            artifacts=['before-after360.png','silhouettes360.png','timing360.png']))


if __name__=='__main__':main()
