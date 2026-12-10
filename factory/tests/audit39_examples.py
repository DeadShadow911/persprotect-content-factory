"""Read-only lesson media inspection; contact sheets live only in factory/.test39."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageOps
ROOT=Path(__file__).resolve().parents[1];LESSONS=ROOT.parent/'AI generation/ai-kreativ-challenge'
dest=ROOT/'.test39/examples';dest.mkdir(parents=True,exist_ok=True)
for lesson,folder in [(1,'images'),(3,'files'),(3,'homework'),(2,'files')]:
    files=[p for p in sorted((LESSONS/f'urok-{lesson}'/folder).glob('*')) if p.suffix.lower() in ('.png','.jpg','.jpeg')]
    for start in range(0,len(files),24):
        sheet=Image.new('RGB',(1440,1040),'#dddddd');draw=ImageDraw.Draw(sheet)
        for i,path in enumerate(files[start:start+24]):
            with Image.open(path) as source:thumb=ImageOps.contain(source.convert('RGB'),(224,234))
            x=(i%6)*240;y=(i//6)*260;sheet.paste(thumb,(x+(240-thumb.width)//2,y));draw.text((x+8,y+239),path.name,fill='black')
        sheet.save(dest/f'{lesson}-{folder}-{start//24+1}.jpg')
