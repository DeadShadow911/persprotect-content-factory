"""Шаблоны по замеру образцов: 1080x1920, как у образца. Основа одна на образец, текст ставит браузер: буквы точные, модель их не рисует."""
import pathlib as _p
FS_ROOT = _p.Path(__file__).resolve().parent
import html, json, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(FS_ROOT.parent / 'vendor'))
from PIL import Image, ImageDraw
sys.stdout.reconfigure(encoding='utf-8')
S = Path(str(FS_ROOT))
BASE = Path(str(FS_ROOT / 'gen/out/BS-20261103-02/img'))
CAT, FACES, BB, PHONE = (BASE / n for n in ('BS_910_v1_4x5.png', 'BS_911_v1_9x16.png', 'BS_912_v1_9x16.png', 'BS_913_v1_4x5.png'))
OUT = S / 'tpl_out'
OUT.mkdir(exist_ok=True)
CHROME = r'C:\Program Files\Google\Chrome\Application\chrome.exe'
FONT = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Source+Serif+4:opsz,wght@60,700&family=Barlow+Condensed:wght@700;800&family=Archivo+Narrow:wght@700&display=swap">'
e = html.escape
HEAD = lambda css: f'<!doctype html><meta charset="utf-8">{FONT}<style>*{{box-sizing:border-box;margin:0}}html,body{{width:1080px;height:1920px;overflow:hidden}}{css}</style>'


def homography(src, dst):
    """Матрица для CSS matrix3d: прямоугольник надписи ложится на панель щита."""
    a, b = [], []
    for (x, y), (u, v) in zip(src, dst):
        a.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.append(u)
        a.append([0, 0, 0, x, y, 1, -v * x, -v * y]); b.append(v)
    n = 8
    m = [r + [c] for r, c in zip(a, b)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(m[r][i]))
        m[i], m[p] = m[p], m[i]
        for r in range(n):
            if r != i:
                f = m[r][i] / m[i][i]
                m[r] = [x - f * y for x, y in zip(m[r], m[i])]
    h = [m[i][n] / m[i][i] for i in range(n)]
    return f'matrix3d({h[0]},{h[3]},0,{h[6]},{h[1]},{h[4]},0,{h[7]},0,0,1,0,{h[2]},{h[5]},0,1)'


def fiverr(hook, cta):
    return HEAD('body{background:#fff;font-family:Inter,sans-serif}.t{position:absolute;left:34px;right:34px;top:0;height:607px;display:flex;flex-direction:column;justify-content:flex-end;padding-bottom:30px;font-size:58px;line-height:73px;letter-spacing:-1.6px;color:#111}.t b{font-weight:600}img{position:absolute;left:0;top:607px;width:1080px;height:1313px;object-fit:cover;object-position:50% 40%}') + f'<div class="t"><div>{e(hook)}</div><b>{e(cta)}</b></div><img src="{CAT.as_uri()}">'


def billo(hook, cta):
    return HEAD('body{background:#fef7ef}img{position:absolute;left:0;top:300px;width:1080px;height:1920px;object-fit:cover}.f{position:absolute;left:0;top:0;width:1080px;height:980px;background:linear-gradient(#fef7ef 0,#fef7ef 62%,rgba(254,247,239,.72) 78%,rgba(254,247,239,0) 100%)}h1{position:absolute;top:210px;left:60px;right:60px;text-align:center;font:700 108px/118px "Source Serif 4",Georgia,serif;letter-spacing:-3.5px;color:#17134f}p{position:absolute;left:0;right:0;text-align:center;font:600 62px/70px Inter,sans-serif;letter-spacing:-.8px;color:#17134f}.s{position:absolute;left:125px;width:840px;transform:rotate(-4deg);background:#4a14ea;border-radius:26px;padding:42px 44px;text-align:center;color:#fff;font:600 70px/82px Inter,sans-serif;letter-spacing:-2.4px;box-shadow:0 10px 26px rgba(30,10,120,.25)}') + f'<img src="{FACES.as_uri()}"><div class="f"></div><h1 id="h">{e(hook)}</h1><p id="p">- said no one ever.</p><div class="s" id="s">{e(cta)}</div><script>const h=document.getElementById("h");const b=h.offsetTop+h.offsetHeight;document.getElementById("p").style.top=(b+22)+"px";document.getElementById("s").style.top=(b+300)+"px";</script>'


def ollie(title_lines, paras, bullets, tail, cta):
    ps = ''.join(f'<p>{e(x)}</p>' for x in paras)
    bs = '<ul>' + ''.join(f'<li>{e(x)}</li>' for x in bullets) + '</ul>'
    ts = ''.join(f'<p>{e(x)}</p>' for x in tail)
    return HEAD('body{background:#fcfcfc;color:#1c1c1c;font-family:Inter,sans-serif}.w{position:absolute;left:62px;right:50px;top:186px}h1{font:500 88px/92px Inter,Arial,sans-serif;letter-spacing:-2.5px;text-align:center;color:#333;padding:0 0 18px}hr{border:0;border-top:3px solid #8a8a8a;margin:0 -12px 34px}p{font-size:33px;line-height:53px;letter-spacing:-.6px;margin:0 0 15px}ul{list-style:none;padding:0;margin:0 0 15px}li{font-size:33px;line-height:53px;letter-spacing:-.6px}li:before{content:"• "}.c{font-weight:700;margin-top:6px}.sig{display:flex;justify-content:space-between;align-items:flex-end;margin-top:30px}.sig div{font-size:29px;line-height:40px}.sig b{font-weight:600}.logo{font:800 80px/70px "Barlow Condensed",sans-serif;letter-spacing:-1px;color:#2a2a2a}') + f'<div class="w"><h1>{"<br>".join(e(x) for x in title_lines)}</h1><hr>{ps}{bs}{ts}<p class="c">{e(cta)}</p><div class="sig"><div>Sincerely,<br><b>The PersProtect Team</b></div><span class="logo">PersProtect</span></div></div>'


def armra(line1, line2, cta):
    panel = [(82, 996), (975, 493), (975, 975), (66, 1312)]
    m = homography([(0, 0), (1000, 0), (1000, 560), (0, 560)], panel)
    return HEAD('body{background:#7fb0e0;font-family:Inter,sans-serif}img{position:absolute;left:0;top:0;width:1080px;height:1920px}.x{position:absolute;left:0;top:0;width:1000px;height:560px;transform-origin:0 0;display:flex;flex-direction:column;justify-content:center;padding:0 40px 0 70px;font:800 190px/176px "Barlow Condensed",Impact,sans-serif;letter-spacing:-1px;color:#d8f23c;text-transform:uppercase}.l{position:absolute;left:0;right:0;top:400px;text-align:center;color:#fff}.l b{display:block;font:600 56px/60px "Source Serif 4",Georgia,serif;letter-spacing:.5px}.l span{display:block;font:500 25px/34px Inter,sans-serif;letter-spacing:1.5px;margin-top:6px}') + f'<img src="{BB.as_uri()}"><div class="x" style="transform:{m}"><div>{e(line1)}</div><div>{e(line2)}</div></div><div class="l"><b>PersProtect</b><span>{e(cta)}</span></div>'


def hollow(stop, rest, sub, badge, cta):
    base = Image.open(PHONE).convert('RGB')
    bg = '#%02x%02x%02x' % base.getpixel((8, base.size[1] // 2))
    return HEAD(f'body{{background:{bg};font-family:Inter,sans-serif}}img{{position:absolute;left:400px;top:170px;width:980px;height:auto;-webkit-mask-image:radial-gradient(ellipse 60% 62% at 50% 50%,#000 72%,transparent 100%)}}.t{{position:absolute;left:44px;top:390px;width:700px}}.a{{font:800 150px/140px "Archivo Narrow","Arial Narrow",Arial,sans-serif;color:#4c7a58;letter-spacing:-1px}}.b{{font:700 94px/98px "Archivo Narrow","Arial Narrow",Arial,sans-serif;color:#39453c;letter-spacing:-1.2px}}.c{{font:500 38px/42px "Archivo Narrow",Arial,sans-serif;color:#39453c;margin-top:30px}}.g{{display:inline-block;margin-top:44px;background:#44604d;border-radius:8px;padding:12px 18px;color:#fff;font:700 40px/40px "Archivo Narrow",Arial,sans-serif}}.g i{{display:block;font-style:normal;color:#f6c61c;font-size:66px;line-height:62px}}.p{{position:absolute;left:236px;top:1420px;background:#44604d;border-radius:8px;padding:12px 26px;color:#fff;font:700 56px/62px "Archivo Narrow",Arial,sans-serif}}') + f'<img src="{PHONE.as_uri()}"><div class="t"><div class="a">{e(stop)}</div><div class="b">{e(rest)}</div><div class="c">{e(sub)}</div><div class="g"><i>{e(badge[0])}</i>{e(badge[1])}</div></div><div class="p">{e(cta)}</div>'


def render(name, page):
    f = OUT / f'{name}.html'
    f.write_text(page, encoding='utf-8')
    png = OUT / f'{name}.png'
    subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=1', '--window-size=1080,1920', '--virtual-time-budget=6000', '--allow-file-access-from-files', f'--screenshot={png}', f.as_uri()], capture_output=True, timeout=120)
    return png


def pair(sheet, rows):
    W, H = 450, 800
    im = Image.new('RGB', ((W + 10) * 2 * len(rows), H + 30), 'white')
    d = ImageDraw.Draw(im)
    for i, (ref, ours, name) in enumerate(rows):
        a = Image.open(ref).convert('RGB').resize((W, H))
        b = Image.open(ours).convert('RGB').resize((W, H))
        x = i * 2 * (W + 10)
        im.paste(a, (x, 24)); im.paste(b, (x + W + 6, 24))
        d.text((x + 4, 6), 'ОБРАЗЕЦ ' + name, fill='black'); d.text((x + W + 10, 6), 'НАШ', fill='black')
    im.save(S / sheet, quality=90)


if __name__ == '__main__':
    R = S / 'rn_ref'
    a = render('cat', fiverr('Me, looking at my bank statement after that "quick security call" from my bank', 'Free email check with PersProtect'))
    b = render('billo', billo("Let's put my home address on the internet.", 'Run a free email check with PersProtect'))
    c = render('ollie', ollie(['OFFICIAL', 'APOLOGY STATEMENT'],
        ["At PersProtect, we set out to get people's details off the sites that sell them. It has recently come to our attention that this may be inconvenient for those sites.", 'After our removal requests, many data brokers may notice:'],
        ['A listing they have to take down', 'More paperwork than they planned', 'One less address to sell', 'Another check every 30 days'],
        ['We understand this can be confusing for them. Some expected your home address to stay online forever.', 'While it was never our intention to ruin their business model, we accept full responsibility.', 'We sincerely apologize for checking again in 30 days.'],
        'Start with a free email check.'))
    d = render('armra', armra('Who sold', 'your number?', 'FREE EMAIL CHECK'))
    h = render('hollow', hollow('STOP', 'BLOCKING NUMBERS ONE BY ONE.', 'NEW NUMBERS KEEP CALLING. SITES MAY KEEP SELLING YOURS.', ('30 DAY', 'MONEYBACK GUARANTEE'), 'FREE EMAIL CHECK'))
    pair('p1.jpg', [(R / 'full_FC02.png', a, 'Fiverr'), (R / 'full_FC03.png', b, 'Billo')])
    pair('p2.jpg', [(R / 'full_FC04.png', c, 'Ollie'), (R / 'armra_wild.png', d, 'ARMRA')])
    pair('p3.jpg', [(R / 'full_FC11.png', h, 'Hollow')])
    print('ok')
