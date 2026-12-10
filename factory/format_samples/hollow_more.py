"""Образец Hollow на все шесть направлений: у каждого свой предмет в разрезе, у каждого свой призыв, бренд на всех."""
import pathlib as _p
FS_ROOT = _p.Path(__file__).resolve().parent
import json, re, sys
from datetime import datetime
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
S = Path(str(FS_ROOT))
F = Path(str(FS_ROOT.parent))
sys.path.insert(0, str(F))
sys.path.insert(0, str(S))
sys.path.insert(0, str(FS_ROOT))
import bridges as BR
G = FS_ROOT / 'gen'
BID = 'BS-20261103-04'
NO = ' No words, letters, numbers, logos, watermarks or signs anywhere in the image. No text of any kind.'
STYLE = 'Vertical 4:5 image, portrait frame. A studio product photo on a plain very pale warm gray background, almost white, soft even light, soft shadow under the object, nothing else in the frame. '
OBJ = dict(
 SC='One realistic old-fashioned telephone handset standing upright on its end, one long side cut away like a museum cutaway model, showing the inside completely packed with dozens of tiny toy burglars in black masks crammed together, playful and surreal.',
 LK='One big realistic brass padlock, with one side cut away like a museum cutaway model, showing the inside completely packed with hundreds of tiny identical brass keys crammed together, playful and surreal.',
 DB='One realistic classic metal rural mailbox standing on its end, with one long side cut away like a museum cutaway model, showing the inside completely packed with hundreds of tiny blank folded paper forms crammed together, playful and surreal.',
 FS='One realistic old smartphone standing upright, seen at a slight angle, with one long side cut away like a museum cutaway model, showing the inside completely packed with dozens of tiny silver fishing hooks on little lines tangled together, playful and surreal.',
 ID='One realistic worn brown leather wallet standing upright, one side cut away like a museum cutaway model, showing the inside completely packed with dozens of tiny toy thieves in striped shirts crammed together, playful and surreal.',
)
ROWS = dict(
 SP=('SP.a7', 'BLOCKING NUMBERS ONE BY ONE.', 'NEW NUMBERS KEEP CALLING.', 'FREE EMAIL CHECK'),
 SC=('SC.a8', 'TRUSTING THE NAME ON THE SCREEN.', 'A FAMILIAR NAME CAN BE FAKED.', 'RUN A FREE EMAIL CHECK'),
 LK=('LK.a1', 'USING ONE PASSWORD FOR EVERYTHING.', 'ONE LEAK CAN OPEN THE REST.', 'START WITH A FREE EMAIL CHECK'),
 DB=('DB.a4', 'FILLING OPT-OUT FORMS BY HAND.', 'WE FILE THE REQUESTS FOR YOU.', 'TAKE THE FREE EMAIL CHECK'),
 FS=('FS.a2', 'TAPPING LINKS IN TEXTS.', 'FAKE LINKS CAN STEAL LOGINS.', 'GET THE FREE EMAIL CHECK'),
 ID=('ID.a4', "SAYING IT WON’T HAPPEN TO YOU.", 'YOUR DETAILS MAY BE OUT THERE.', 'FREE CHECK OF YOUR EMAIL'),
)


def prepare():
    import pain_matrix as M
    bdir = G / 'out' / BID
    items = []
    for i, (k, obj) in enumerate(OBJ.items()):
        prompt = STYLE + obj + NO
        copy = dict(hook='no text', sub='', cta='', labels=[], story=None, awareness='PA')
        copy = dict(copy, hook='')
        approved = dict(strings=[], **copy)
        ev = 'Max 03.11.2026: «последний концепт только один креатив»'
        items.append(dict(index=i, id=f'BS_{930 + i:03d}_v1_4x5', concept='BASES', angle='identity_theft', format='base', hook='no text', style='pain_matrix', persona=None, model='chatgpt_imagegen', ratio='4:5', prompt=prompt, params={}, est_credits=0, risk_flags=[], refs=[], hook_id=None, copy=copy, scene_source='base:hollow_' + k,
                          copy_approval=dict(reviewer='max', evidence=ev, copy=approved, sha256=M.digest(approved)),
                          request_review=dict(reviewed_by='max', evidence=ev, request_sha256=M.digest(dict(model='chatgpt_imagegen', payload=dict(prompt=prompt, aspect_ratio='4:5'))), visible_text=[], spoken_text=[])))
    batch = dict(batch_id=BID, created=datetime.now().astimezone().isoformat(timespec='seconds'), prefix='BS', est_credits=0, items=items, mode='pain_matrix', note='основы без текста, образец Hollow')
    print('проверки:', M.preflight(batch, bdir))
    bdir.mkdir(parents=True, exist_ok=True)
    (bdir / 'batch.json').write_text(json.dumps(batch, ensure_ascii=False, indent=1), encoding='utf-8')


def render():
    import tpl as T
    from outputs import copy_policy
    T.FONT = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Archivo+Narrow:wght@700&family=Archivo+Black&display=swap">'
    base = {'SP': next((G / 'out/BS-20261103-03/img').glob('*.png'))}
    for i, k in enumerate(OBJ):
        base[k] = G / 'out' / BID / 'img' / f'BS_{930 + i:03d}_v1_4x5.png'
    labels = json.loads((F / 'presets/labels_standard.json').read_text(encoding='utf-8'))
    PUB = S / 'fmt_pub2/img'
    cards = []
    files = {}
    for k, (ang, rest, sub, cta) in ROWS.items():
        cta = BR.short('hollow', k)
        r = copy_policy(dict(copy=dict(hook='STOP ' + rest, sub=sub, cta=cta, labels=[]), hook='STOP ' + rest, angle='leaks', persona=None))
        if r:
            print('ЗАМЕЧАНИЕ', k, r)
        # Предмет вырезаем по отличию от фона и вписываем в правую часть кадра: текст остаётся свободным.
        from PIL import ImageChops
        src = T.Image.open(base[k]).convert('RGB')
        bgc = src.getpixel((8, src.size[1] // 2))
        diff = ImageChops.difference(src, T.Image.new('RGB', src.size, bgc)).convert('L').point(lambda v: 255 if v > 28 else 0)
        x0, y0, x1, y1 = diff.getbbox()
        pad = int(max(x1 - x0, y1 - y0) * .06)
        crop = src.crop((max(0, x0 - pad), max(0, y0 - pad), min(src.size[0], x1 + pad), min(src.size[1], y1 + pad)))
        cut = S / 'tpl_out' / f'cut_{k}.png'
        crop.save(cut)
        box_w, box_h = 470, 1060
        sc = min(box_w / crop.size[0], box_h / crop.size[1])
        cw, ch = int(crop.size[0] * sc), int(crop.size[1] * sc)
        T.PHONE = cut
        p = T.hollow('STOP', rest, sub, ('30 DAY', 'MONEYBACK GUARANTEE'), cta)
        p += f'<style>img{{left:{1060 - cw}px;top:{760 - ch // 2}px;width:{cw}px;-webkit-mask-image:radial-gradient(ellipse 72% 72% at 50% 50%,#000 86%,transparent 100%)}}</style>'
        p = p.replace('left:400px;top:170px;width:980px', 'left:400px;top:250px;width:800px').replace('.t{position:absolute;left:44px;top:390px;width:700px}', '.t{position:absolute;left:44px;top:440px;width:540px}')
        p = p.replace('font:800 150px/140px "Archivo Narrow","Arial Narrow",Arial,sans-serif', 'font:400 136px/136px "Archivo Black",Arial,sans-serif').replace('font:700 94px/98px', 'font:700 80px/86px').replace('font:500 38px/42px', 'font:500 34px/38px').replace('left:236px;top:1420px', 'left:60px;right:60px;top:1480px')
        p += '<div style="position:absolute;left:46px;top:372px;font:600 44px/50px Inter,sans-serif;letter-spacing:-.8px;color:#39453c">PersProtect</div>'
        png = T.render('hollow_' + k, p)
        T.Image.open(png).convert('RGB').save(PUB / f'hollow_{k}.jpg', quality=88)
        files[f'img/hollow_{k}.jpg'] = f'img/hollow_{k}.jpg'
        cards.append(f'<figure data-d="{k}"><a href="img/hollow_{k}.jpg" target="_blank"><img src="img/hollow_{k}.jpg" alt="STOP {rest}" loading="lazy" width="1080" height="1920"></a><figcaption><b>{labels["directions"][k]}</b> · {labels["angles"][ang]["name"]}</figcaption></figure>')
    f = S / 'statika-ot-formata.html'
    pg = f.read_text(encoding='utf-8')
    new, n = re.subn(r'(<section data-c="hollow">.*?<div class="grid">).*?(</div></section>)', lambda m: m[1] + ''.join(cards) + m[2], pg, flags=re.S)
    assert n == 1
    new = new.replace('Телефон в разрезе, внутри звонящие телефончики. Для других направлений нужна своя начинка.', 'Вместо носка с альпаками свой предмет в разрезе на каждое направление: телефон, трубка, замок, почтовый ящик, кошелёк.').replace('22 картинок', '27 картинок')
    f.write_text(new, encoding='utf-8')
    W = 300
    from PIL import Image
    im = Image.new('RGB', (W * 7, 534), 'white')
    im.paste(Image.open(S / 'fmt_pub2/img/hollow_ref.jpg').resize((W - 4, 530)), (2, 2))
    for i, k in enumerate(ROWS):
        im.paste(Image.open(PUB / f'hollow_{k}.jpg').resize((W - 4, 530)), ((i + 1) * W + 2, 2))
    im.save(S / 'hollow_check.jpg', quality=90)
    print(json.dumps(files))


if __name__ == '__main__':
    {'prepare': prepare, 'render': render}[sys.argv[1]]()
