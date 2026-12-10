# -*- coding: utf-8 -*-
"""Вторые 25 образцов × 6 направлений. Запуск: render_25b.py [образец,...|all] [one]"""
import pathlib as _p
FS_ROOT = _p.Path(__file__).resolve().parent
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(FS_ROOT.parent))
sys.stdout.reconfigure(encoding='utf-8')
import kit
from kit import *
from copy_25b import DIRS, CTAS, SHORT, ANG, C
from outputs import copy_policy
LABELS = json.loads(Path(str(FS_ROOT.parent / 'presets/labels_standard.json')).read_text(encoding='utf-8'))
BS = ROOT / 'gen/out/BS-20261103-06'
LOG = []
PLUS = '&family=Fraunces:opsz,wght@144,400;144,600&family=Bowlby+One&family=Fredoka:wght@500;700&family=Gochi+Hand&family=Shadows+Into+Light&family=Stardos+Stencil:wght@700&family=DM+Serif+Display:ital@0;1&family=Lobster&family=Roboto+Condensed:wght@400;700&display=swap'
kit.FONT = kit.FONT.replace('&display=swap', PLUS)


def base2(name):
    for b in (BS, BS.parent / 'BS-20261103-07'):
        for it in json.loads((b / 'batch.json').read_text(encoding='utf-8'))['items']:
            if it['scene_source'] == 'base:' + name and (b / 'img' / (it['id'] + '.png')).exists():
                return b / 'img' / (it['id'] + '.png')
    raise KeyError(name)


def lint(k, d, h, s, c):
    r = copy_policy(dict(copy=dict(hook=h, sub=s, cta=c, labels=[]), hook=h, angle='leaks', persona=None))
    if r:
        print('ЗАМЕЧАНИЕ', k, d, r, '|', h, '|', s, '|', c)


def add(k, d, png, hook):
    LOG.append(dict(c=k, d=d, a=ANG[k][DIRS.index(d)], f=str(png), hook=hook))


CURVE1 = '<svg viewBox="0 0 300 190" width="400" height="250"><defs><linearGradient id="g1" x1="0" x2="1"><stop offset="0" stop-color="#b6e3c9"/><stop offset=".5" stop-color="#f5d9a6"/><stop offset="1" stop-color="#f3a7a0"/></linearGradient></defs><path d="M6 180C70 180 80 20 120 20S170 180 294 180Z" fill="url(#g1)" opacity=".85"/><path d="M6 180C70 180 80 20 120 20S170 180 294 180" fill="none" stroke="#111" stroke-width="3"/><path d="M4 4V184H298" fill="none" stroke="#111" stroke-width="2.5"/></svg>'
CURVE2 = '<svg viewBox="0 0 300 190" width="400" height="250"><defs><linearGradient id="g2" x1="0" x2="1"><stop offset="0" stop-color="#b6e3c9"/><stop offset="1" stop-color="#7fc4b0"/></linearGradient></defs><path d="M6 180C60 180 80 50 130 40S240 50 294 60V180Z" fill="url(#g2)" opacity=".85"/><path d="M6 180C60 180 80 50 130 40S240 50 294 60" fill="none" stroke="#111" stroke-width="3"/><path d="M4 4V184H298" fill="none" stroke="#111" stroke-width="2.5"/></svg>'


def mind(i, d, r):
    t, a, b, m = r; cta = CTAS[i]
    p = f'<h1>{e(t).replace(" feel ", " <i>feel</i> ")}</h1><div class="w"><div><p>{e(a)}</p>{CURVE1}</div><div><p>{e(b)}</p>{CURVE2}</div></div><div class="m">{e(m)} →</div><div class="c">{e(cta)}</div>'
    css = 'body{background:#f3f2ee;color:#111;font-family:Inter,sans-serif;text-align:center}h1{position:absolute;top:150px;left:120px;right:120px;font:600 74px/86px Inter;letter-spacing:-1.8px}.w{position:absolute;top:510px;left:60px;right:60px;display:flex;gap:40px;justify-content:center}.w>div{width:440px}p{font:500 38px/46px Inter;height:100px;margin-bottom:16px}.m{position:absolute;top:1090px;left:0;right:0;font:500 32px "IBM Plex Mono",monospace;letter-spacing:1px}.c{position:absolute;top:1170px;left:0;right:0;font:600 40px Inter}'
    lint('mind', d, t, f'{a} {b} {m}', cta)
    add('mind', d, shot(f'mind_{d}', p, 1080, 1350, css), t)


def ag1list(i, d, r):
    t, s, li = r; cta = SHORT[i]
    im = panel(fit(base2('ag1hand'), 1080, 1080), (255, 0, 255), f'ag1list_p', f'<div style="padding:120px 40px"><div style="font:700 44px Inter;text-align:center;margin-bottom:60px">PersProtect</div>{quiz_html(1.05)}</div>', 'body{background:#f2f4f7}', W=620)
    bg = OUT / 'ag1list_b.png'; im.save(bg)
    rows = ''.join(f'<div class="r">{e(x)}</div>' for x in li)
    p = f'<img src="{bg.as_uri()}"><h1>{e(t)}</h1><p>{e(s)}</p><div class="l">{rows}</div><div class="c">{e(cta)} →</div><div class="n">PersProtect</div>'
    css = 'img{position:absolute;inset:0;width:1080px;height:1080px}body{font-family:Inter,sans-serif;color:#1d2a26}h1{position:absolute;top:50px;left:44px;width:470px;font:400 64px/72px Fraunces,Georgia,serif;letter-spacing:-1.4px}p{position:absolute;top:310px;left:44px;font:400 34px/44px Inter;width:420px}.l{position:absolute;top:430px;left:44px;width:450px}.r{font:500 28px/70px "IBM Plex Mono",monospace;border-bottom:2px solid #1d2a26;letter-spacing:.4px}.c{position:absolute;top:790px;left:44px;background:#0f5a4e;color:#fff;font:500 26px "IBM Plex Mono",monospace;padding:16px 22px;border-radius:6px}.n{position:absolute;right:44px;bottom:36px;font:700 44px Inter;letter-spacing:-1px}'
    lint('ag1list', d, t, ' '.join([s] + li), cta)
    add('ag1list', d, shot(f'ag1list_{d}', p, 1080, 1080, css), t)


PH = '<svg viewBox="0 0 60 150" width="84" height="210"><path d="M14 6h32a8 8 0 0 1 8 8v122a8 8 0 0 1-8 8H14a8 8 0 0 1-8-8V14a8 8 0 0 1 8-8Z" fill="#0f5a4e"/><rect x="12" y="20" width="36" height="104" rx="3" fill="#e9efe9"/><circle cx="30" cy="134" r="4.5" fill="#e9efe9"/></svg>'


def ag1week(i, d, r):
    a, b = r; cta = CTAS[i]
    days = ['SATURDAY', 'SUNDAY', 'MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY', 'SATURDAY']
    cells = ''.join(f'<div class="d{" on" if n == 4 else ""}"><b>{x}</b>{PH}</div>' for n, x in enumerate(days))
    p = f'<h1>{e(a)}<br><i>{e(b)}</i></h1><div class="s">{cells}</div><div class="c">{e(cta)} →</div><div class="n">PersProtect</div>'
    css = 'body{background:#ecebe3;color:#0f4a40;font-family:Inter,sans-serif;text-align:center}h1{position:absolute;top:60px;left:40px;right:40px;font:400 76px/88px Fraunces,Georgia,serif;letter-spacing:-1.3px}h1 i{font-family:"DM Serif Display",serif}.s{position:absolute;top:330px;left:-350px;display:flex;width:1780px;border-top:2px solid #0f4a40;border-bottom:2px solid #0f4a40;height:450px;align-items:stretch}.d{flex:1;border-right:2px solid #0f4a40;padding-top:22px}.d b{display:block;font:500 25px Inter;letter-spacing:1px;margin-bottom:74px}.on{background:#fbfaf3;box-shadow:0 0 0 3px #0f4a40;border-radius:18px;transform:scale(1.14);padding-top:28px}.on svg{transform:rotate(-16deg) scale(1.28)}.c{position:absolute;top:880px;left:20px;right:20px;font:500 30px "IBM Plex Mono",monospace}.n{position:absolute;right:44px;bottom:30px;font:700 44px Inter;letter-spacing:-1px}'
    lint('ag1week', d, f'{a} {b}', '', cta)
    add('ag1week', d, shot(f'ag1week_{d}', p, 1080, 1080, css), a)


def ryze(i, d, r):
    a, b, li = r; cta = SHORT[i]
    rows = ''.join(f'<div class="r"><span>{e(x)}</span><b>GONE</b></div>' for x in li)
    p = f'<img src="{base2("ryze_frame").as_uri()}"><div class="w"><div class="top">MISSING NOTICE</div><h1>{e(a)}</h1><div class="last">{e(b)}</div>{rows}<div class="c">{e(cta)}</div><div class="n">PersProtect</div></div>'
    css = 'img{position:absolute;inset:0;width:1080px;height:1920px;object-fit:cover}body{font-family:Inter,sans-serif;color:#3a2f1d}.w{position:absolute;top:390px;left:210px;right:210px;text-align:center}.top{display:inline-block;background:#8a9a54;color:#fbf7e6;font:700 30px Inter;letter-spacing:1px;padding:10px 22px;margin-bottom:26px}h1{font:400 112px/118px Lobster,cursive;color:#4b56c6}.last{font:700 32px/42px Inter;letter-spacing:1px;margin:22px 0 40px}.r{display:flex;justify-content:space-between;border-top:2px solid #cfc5ab;font:700 42px/92px Inter}.r b{color:#d9402e}.c{margin-top:40px;background:#e4482f;color:#fff;font:700 38px/46px Inter;border-radius:8px;padding:24px 10px}.n{margin-top:26px;font:700 46px Inter;color:#4b56c6}'
    lint('ryze', d, a, ' '.join([b] + li), cta)
    add('ryze', d, shot(f'ryze_{d}', p, 1080, 1920, css), a)


def upwork(i, d, r):
    h, s, n, t = r; cta = CTAS[i]
    p = f'<div class="col"><h1>{e(h)}</h1><p>{e(s)}</p></div><div class="k"><div class="av">?</div><div class="b"><b>{e(n)}</b><span>{e(t)}</span><div class="pills"><i>Unknown buyer</i><i>Old record</i></div></div></div><div class="c">{e(cta)}</div><div class="n">PersProtect</div>'
    css = 'body{background:#14a800;color:#fff;font-family:Inter,sans-serif}.col{position:absolute;left:70px;right:70px;bottom:900px}h1{font:500 104px/112px Inter;letter-spacing:-3px}p{font:500 44px/54px Inter;margin-top:30px}.k{position:absolute;top:1040px;left:70px;right:70px;background:#fff;color:#111;border-radius:14px;padding:32px;display:flex;gap:28px;align-items:center}.av{width:150px;height:150px;border-radius:50%;background:#dfe3df;display:flex;align-items:center;justify-content:center;font:700 80px Inter;color:#6b736b;flex:none}.b b{display:block;font:700 46px Inter}.b span{display:block;font:400 34px/48px Inter;color:#444}.pills{margin-top:12px;display:flex;gap:10px}.pills i{font:500 24px Inter;background:#eef0ee;border-radius:30px;padding:6px 14px}.c{position:absolute;top:1370px;left:70px;right:70px;font:600 44px/54px Inter}.n{position:absolute;right:70px;top:1540px;font:700 62px Inter;letter-spacing:-1.5px}'
    lint('upwork', d, h, ' '.join([s, n, t]), cta)
    add('upwork', d, shot(f'upwork_{d}', p, 1080, 1920, css), h)


def vista(i, d, r):
    a, b = r; cta = CTAS[i]
    p = f'<img src="{base2("vista_obj").as_uri()}"><div class="a"><h1>{e(a)}</h1><p>{e(b)}</p><div class="g"><span>Decline</span><span><b>Check</b></span></div></div><div class="c">{e(cta)}</div><div class="n">PersProtect</div>'
    css = 'img{position:absolute;inset:0;width:1080px;height:1920px;object-fit:cover}body{font-family:Inter,sans-serif}.a{position:absolute;top:290px;left:90px;right:90px;background:rgba(250,250,250,.97);border-radius:40px;text-align:center;color:#111;overflow:hidden}h1{font:700 62px Inter;padding-top:44px}p{font:400 44px/56px Inter;padding:14px 50px 40px}.g{display:flex;border-top:2px solid #cfcfcf}.g span{flex:1;font:400 50px/110px Inter;color:#0a7cff}.g span+span{border-left:2px solid #cfcfcf}.g b{font-weight:600}.c{position:absolute;bottom:230px;left:80px;right:80px;text-align:center;color:#fff;font:600 46px/56px Inter;text-shadow:0 2px 10px rgba(0,0,0,.8)}.n{position:absolute;bottom:130px;left:0;right:0;text-align:center;color:#fff;font:700 66px Inter;letter-spacing:-1.5px;text-shadow:0 2px 10px rgba(0,0,0,.8)}'
    lint('vista', d, a + ' ' + b, '', cta)
    add('vista', d, shot(f'vista_{d}', p, 1080, 1920, css), b)


def clickup(i, d, r):
    t, _ = r; cta = CTAS[i]
    p = '<div class="bg"></div><svg class="star" viewBox="0 0 100 100" width="150" height="150"><defs><linearGradient id="s" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffa0d2"/><stop offset="1" stop-color="#7f9cff"/></linearGradient></defs><path d="M50 2C54 34 66 46 98 50C66 54 54 66 50 98C46 66 34 54 2 50C34 46 46 34 50 2Z" fill="url(#s)"/></svg>' + f'<h1>{e(t)}</h1><div class="t"><i></i></div><div class="f"><b>PersProtect</b><span>{e(cta)}</span></div>'
    css = '.bg{position:absolute;inset:0;background:radial-gradient(ellipse 80% 40% at 50% 100%,#6a4dff,transparent 72%),radial-gradient(ellipse 60% 40% at 50% 62%,#3b1a80,transparent 70%),#07071a}body{color:#fff;font-family:Inter,sans-serif;text-align:center}.star{position:absolute;top:140px;left:465px;filter:drop-shadow(0 0 30px #d88cff)}h1{position:absolute;top:340px;left:80px;right:80px;font:600 96px/108px Inter;letter-spacing:-2.5px}.t{position:absolute;top:800px;left:430px;width:220px;height:116px;border-radius:60px;background:linear-gradient(90deg,#ff7fd1,#d77bff);box-shadow:0 0 50px rgba(240,120,255,.7);padding:12px}.t i{display:block;margin-left:104px;width:92px;height:92px;border-radius:50%;background:#fff}.f{position:absolute;left:44px;right:44px;bottom:50px;display:flex;justify-content:space-between;align-items:center;gap:24px}.f b{background:#26263f;border-radius:50px;padding:16px 26px;font:700 34px Inter;white-space:nowrap}.f span{font:600 32px/40px Inter;text-align:right}'
    lint('clickup', d, t, '', cta)
    add('clickup', d, shot(f'clickup_{d}', p, 1080, 1350, css), t)


def qure(i, d, r):
    t, hl = r; cta = CTAS[i]
    h = e(t)
    for x in hl:
        h = h.replace(e(x), f'<mark>{e(x)}</mark>')
    p = f'<div class="col"><h1>{h}</h1><div class="m"><span>PersProtect</span><span>Reading time: a minute</span></div></div><img src="{base2("qure_photo").as_uri()}"><div class="c">{e(cta)}</div>'
    css = 'body{background:#f5f6f8;color:#1b1b1b;font-family:Inter,sans-serif}.col{position:absolute;left:60px;right:60px;bottom:1100px}h1{font:500 70px/96px Inter;letter-spacing:-.8px;margin-bottom:30px}mark{background:#c7ece0;color:inherit;padding:0 8px}.m{display:flex;justify-content:space-between;font:400 30px Inter;color:#666;border-bottom:2px solid #d9dbe0;padding-bottom:20px}img{position:absolute;top:840px;left:60px;width:960px;height:680px;object-fit:cover;border-radius:18px}.c{position:absolute;top:1570px;left:60px;right:60px;text-align:center;font:600 42px/52px Inter;text-decoration:underline}'
    lint('qure', d, t, '', cta)
    add('qure', d, shot(f'qure_{d}', p, 1080, 1920, css), t)


def hum(i, d, r):
    t, f = r; cta = CTAS[i]
    p = f'<img src="{base2("hum_photo").as_uri()}"><div class="k"><div class="h">frequently asked question:</div><p>“{e(t)}”</p><div class="b">{e(f)} →</div></div><div class="c">{e(cta)}</div>'
    css = 'img{position:absolute;inset:0;width:1080px;height:1350px;object-fit:cover}body{font-family:Inter,sans-serif}.k{position:absolute;top:330px;left:170px;right:110px;background:#fff;box-shadow:0 8px 30px rgba(0,0,0,.2)}.h{background:#f15a3a;color:#fff;font:700 40px Inter;padding:18px 26px}p{font:400 50px/64px Inter;color:#333;padding:30px 26px 10px}.b{display:inline-block;margin:10px 26px 28px;border:3px solid #111;box-shadow:5px 5px 0 #111;font:600 36px Inter;padding:10px 24px}.c{position:absolute;bottom:60px;left:60px;right:60px;background:rgba(255,255,255,.95);text-align:center;font:600 38px/48px Inter;padding:20px;color:#111}'
    lint('hum', d, t, f, cta)
    add('hum', d, shot(f'hum_{d}', p, 1080, 1350, css), t)


def burga(i, d, r):
    t, s = r
    a = Image.open(base2('burga_phone')).convert('RGB')
    bg = '#%02x%02x%02x' % a.getpixel((10, a.size[1] - 10))
    p = f'<img src="{base2("burga_phone").as_uri()}"><h1>{e(t)}</h1><p>{e(s)}</p><div class="n">P E R S P R O T E C T</div>'
    css = f'body{{background:{bg};font-family:Inter,sans-serif;color:#1c1c1c}}img{{position:absolute;inset:0;width:1080px;height:1920px;object-fit:cover}}h1{{position:absolute;top:1280px;left:60px;right:60px;font:400 104px/112px "DM Serif Display",serif;letter-spacing:-2.5px}}p{{position:absolute;top:1420px;left:60px;right:190px;font:500 40px/54px Inter;letter-spacing:.3px}}.n{{position:absolute;top:1640px;left:60px;font:600 28px Inter}}'
    lint('burga', d, t, '', s)
    add('burga', d, shot(f'burga_{d}', p, 1080, 1920, css), t)


def hawke(i, d, r):
    t, q, y = r; cta = CTAS[i]
    p = f'<img src="{base2("hawk").as_uri()}"><h1>{e(t)}</h1><div class="s"><svg width="60" height="60" viewBox="0 0 24 24" fill="none" stroke="#333" stroke-width="2"><circle cx="10" cy="10" r="7"/><path d="M16 16l6 6"/></svg><span>{e(q)}</span></div><div class="y">{e(y)}</div><div class="c">{e(cta)}</div>'
    css = 'img{position:absolute;inset:0;width:1080px;height:1350px;object-fit:cover}body{color:#fff;font-family:Inter,sans-serif;text-align:center}h1{position:absolute;top:100px;left:90px;right:90px;font:600 66px/80px Inter}.s{position:absolute;top:380px;left:90px;right:90px;background:#fff;border-radius:60px;color:#333;display:flex;align-items:center;gap:20px;padding:26px 36px;font:400 40px/50px Inter;box-shadow:0 8px 20px rgba(0,0,0,.2)}.s span{flex:1;text-align:center}.y{position:absolute;top:600px;left:0;right:0;font:600 60px Inter}.c{position:absolute;top:690px;left:90px;right:90px;font:500 36px/44px Inter}'
    lint('hawke', d, t, ' '.join([q, y]), cta)
    add('hawke', d, shot(f'hawke_{d}', p, 1080, 1350, css), t)


def sans(i, d, r):
    t, s = r; cta = CTAS[i]
    p = f'<img src="{base2("sans_mascot").as_uri()}"><h1>{e(t)}</h1><div class="s">{e(s)}</div><div class="c">{e(cta)}</div>'
    css = 'img{position:absolute;inset:0;width:1080px;height:1080px}body{color:#3a2412;text-align:center}h1{position:absolute;top:30px;left:50px;right:50px;font:400 104px/112px "Bowlby One",Impact,sans-serif}.s{position:absolute;bottom:92px;left:40px;right:40px;font:400 66px/70px "DM Serif Display",serif}.c{position:absolute;bottom:26px;left:30px;right:30px;font:700 38px "Fredoka",sans-serif}'
    lint('sans', d, t, s, cta)
    add('sans', d, shot(f'sans_{d}', p, 1080, 1080, css), t)


def byredo(i, d, t):
    cta = CTAS[i]
    line = (e(t) + ' ') * 4
    rows = ''.join(f'<div style="margin-left:{-160 * (n % 2) + 30}px">{line}</div>' for n in range(9))
    p = f'<div class="t">{rows}</div><img src="{base2("byredo_phones").as_uri()}"><div class="c">{e(cta)}</div>'
    css = 'body{background:#fff;font-family:Inter,sans-serif}.t{position:absolute;inset:0;font:400 150px/214px "Permanent Marker",cursive;color:#3bb83f;white-space:nowrap;transform:rotate(-4deg);opacity:.92}img{position:absolute;inset:0;width:1080px;height:1920px;object-fit:cover;mix-blend-mode:multiply}.c{position:absolute;bottom:90px;left:60px;right:60px;background:#fff;text-align:center;font:600 44px/54px Inter;color:#111;padding:26px;box-shadow:0 6px 24px rgba(0,0,0,.14)}'
    lint('byredo', d, t, '', cta)
    add('byredo', d, shot(f'byredo_{d}', p, 1080, 1920, css), t)


ARCH = '<svg class="arch" viewBox="0 0 1000 1250" width="1000" height="1250"><path d="M20 1240V440C20 200 240 30 500 30S980 200 980 440V1240Z" fill="#e4503f"/><path d="M60 1240V445C60 225 260 70 500 70S940 225 940 445V1240Z" fill="#f2a43a"/><path d="M100 1240V450C100 250 280 110 500 110S900 250 900 450V1240Z" fill="#3aa35e"/><path d="M140 1240V455C140 275 300 150 500 150S860 275 860 455V1240Z" fill="#fbf4dc"/></svg>'
FL = '<svg viewBox="0 0 120 120" width="{s}" height="{s}" style="position:absolute;left:{x}px;top:{y}px"><g fill="{c}"><circle cx="60" cy="22" r="22"/><circle cx="98" cy="50" r="22"/><circle cx="84" cy="94" r="22"/><circle cx="36" cy="94" r="22"/><circle cx="22" cy="50" r="22"/></g><circle cx="60" cy="60" r="24" fill="#f7c93e"/>{f}</svg>'


def liven(i, d, r):
    a, b, li = r; cta = SHORT[i]
    face = '<circle cx="52" cy="54" r="3.5" fill="#222"/><circle cx="68" cy="54" r="3.5" fill="#222"/><path d="M48 66q12 10 24 0" stroke="#222" stroke-width="3" fill="none"/>'
    fl = FL.format(s=240, x=30, y=30, c='#a06bd6', f=face) + FL.format(s=120, x=900, y=170, c='#fff', f='') + FL.format(s=110, x=40, y=860, c='#fff', f='') + FL.format(s=130, x=910, y=1080, c='#fff', f='')
    body = ''.join(f'<p>{e(x)}</p>' for x in li)
    p = f'{ARCH}{fl}<div class="w"><div class="n">PersProtect</div><h1>{e(a)}</h1><h2>{e(b)}</h2>{body}<div class="c">{e(cta)}</div></div>'
    css = 'body{background:#4bb7d8;background-image:linear-gradient(#ffffff22 2px,transparent 2px),linear-gradient(90deg,#ffffff22 2px,transparent 2px);background-size:50px 50px;font-family:Fredoka,sans-serif;color:#1e3f2a;box-shadow:inset 0 0 0 14px #111}.arch{position:absolute;left:40px;top:60px}.w{position:absolute;top:240px;left:210px;right:210px;text-align:center}.n{font:700 38px Fredoka;margin-bottom:18px}h1{font:700 80px/88px Fredoka;color:#1f7a44}h2{font:700 44px/54px Fredoka;color:#1f7a44;margin:22px -20px 28px}p{font:500 39px/50px Fredoka;margin-bottom:14px;color:#222}.c{margin-top:30px;font:700 52px/60px Fredoka;color:#1f7a44;text-decoration:underline}'
    lint('liven', d, a, ' '.join([b] + li), cta)
    add('liven', d, shot(f'liven_{d}', p, 1080, 1350, css), a)


def onnit(i, d, r):
    a, b, m = r; cta = CTAS[i]
    p = f'<img src="{base2("onnit_board").as_uri()}"><svg class="v" viewBox="0 0 1080 700" width="1080" height="700"><g fill="none" stroke="#111" stroke-width="7"><ellipse cx="350" cy="350" rx="300" ry="290"/><ellipse cx="730" cy="350" rx="300" ry="290"/><path d="M540 -40V60M520 40l20 22 20-22"/></g></svg><div class="a">{e(a)}</div><div class="b">{e(b)}</div><div class="m">{e(m)}</div><div class="c">{e(cta)}</div><div class="n">PersProtect</div>'
    css = 'img{position:absolute;inset:0;width:1080px;height:1920px;object-fit:cover}body{font-family:"Gochi Hand",cursive;color:#111;text-align:center}.v{position:absolute;left:0;top:560px}.a{position:absolute;top:720px;left:70px;width:300px;font:400 68px/74px "Gochi Hand"}.b{position:absolute;top:720px;left:720px;width:290px;font:400 68px/74px "Gochi Hand"}.m{position:absolute;top:430px;left:0;right:0;font:400 72px/78px "Gochi Hand";color:#c8202a}.c{position:absolute;top:80px;left:50px;right:50px;font:400 52px/58px "Gochi Hand"}.n{position:absolute;top:290px;left:0;right:0;font:400 50px "Gochi Hand";color:#1f4fd1}'
    lint('onnit', d, f'{a} {b}', m, cta)
    add('onnit', d, shot(f'onnit_{d}', p, 1080, 1920, css), f'{a} {b}')


def flow(i, d, r):
    t, q1, q2, q3, end = r; cta = CTAS[i]
    AR = '<div class="ar">↓</div>'
    p = f'<div class="l">PERSPROTECT</div><h1>{e(t)}</h1>{AR}<div class="q">{e(q1)}</div><div class="two"><div><div class="ar">↓</div><b>Yes</b><div class="ar">↓</div><div class="q">{e(q2)}</div><div class="ar">↓</div><b>Yes</b><div class="ar">↓</div><div class="q">{e(q3)}</div></div><div><div class="ar">↓</div><b>No</b><div class="ar">↓</div><div class="q">Lucky you. Check anyway.</div></div></div><div class="ar">↓</div><div class="e">{e(end)}</div><div class="c">{e(cta)}</div>'
    css = 'body{background:#fbf4e8;color:#111;font-family:Inter,sans-serif;text-align:center;padding-top:130px}.l{font:600 44px Inter;letter-spacing:4px;margin-bottom:60px}h1{font:600 56px/66px Inter;padding:0 60px}.ar{font:400 56px/68px Inter}.q{font:400 38px/48px Inter;padding:0 80px}.two{display:flex;gap:10px;padding:0 50px}.two>div{flex:1}.two .q{padding:0 10px}b{font:400 36px/44px Inter;display:block}.e{font:500 42px/52px Inter;padding:0 80px}.c{display:inline-block;margin-top:34px;background:#0a22c7;color:#fff;border-radius:40px;padding:20px 44px;font:600 36px/44px Inter;max-width:900px}'
    lint('flow', d, t, ' '.join([q1, q2, q3, end]), cta)
    add('flow', d, shot(f'flow_{d}', p, 1080, 1620, css), t)


def grove(i, d, t):
    cta = CTAS[i]
    p = f'<img src="{base2("grove_phone").as_uri()}"><div class="g"></div><div class="w"><span class="f">NEWS FLASH</span><h1>{e(t)}</h1><div class="c">{e(cta)}</div></div>'
    css = 'img{position:absolute;inset:0;width:1080px;height:1920px;object-fit:cover}.g{position:absolute;left:0;right:0;bottom:0;height:1000px;background:linear-gradient(transparent,#000 42%)}body{font-family:Inter,sans-serif;color:#fff}.w{position:absolute;left:60px;right:60px;top:1160px}.f{background:#e0282e;font:700 42px Inter;padding:10px 26px;border-radius:30px}h1{margin-top:30px;font:700 60px/76px Inter;letter-spacing:-.5px}.c{margin-top:28px;font:500 40px/50px Inter}'
    lint('grove', d, t, '', cta)
    add('grove', d, shot(f'grove_{d}', p, 1080, 1920, css), t)


def rheal(i, d, r):
    t, s, y = r; cta = CTAS[i]
    phone = f'<div style="width:390px;background:#111;border-radius:50px;padding:14px;box-shadow:0 14px 34px rgba(0,0,0,.2)"><div style="background:#f6d6e2;border-radius:38px;padding:70px 16px 60px"><div style="font:700 48px Inter;text-align:center;margin-bottom:30px;color:#b1124f">PersProtect</div>{quiz_html(.72)}</div></div>'
    p = f'<svg class="b" viewBox="0 0 960 330" width="960" height="330"><path d="M16 26 C260 6 700 10 944 22 C952 110 948 200 930 246 C680 266 400 262 150 256 L40 316 L70 250 C40 248 24 248 18 244 C8 170 10 90 16 26Z" fill="none" stroke="#111" stroke-width="4"/></svg><h1>{e(t)}</h1><div class="s">{e(s)}</div><div class="y">{e(y)}</div><div class="c">{e(cta)}</div><div class="p">{phone}</div><div class="z">(our designer is on leave)</div>'
    css = 'body{background:#fff;color:#111;font-family:"Shadows Into Light",cursive}.b{position:absolute;left:60px;top:250px}h1{position:absolute;top:290px;left:90px;width:880px;text-align:center;font:400 96px/104px "Permanent Marker",cursive}.s{position:absolute;top:660px;left:60px;width:520px;font:400 62px/70px "Shadows Into Light";transform:rotate(-2deg)}.y{position:absolute;top:1010px;left:60px;width:490px;color:#b1124f;font:400 60px/68px "Shadows Into Light";text-decoration:underline;transform:rotate(-1deg)}.c{position:absolute;top:1300px;left:60px;width:510px;color:#2c8b4f;font:400 60px/68px "Shadows Into Light"}.p{position:absolute;top:640px;right:40px}.z{position:absolute;top:1600px;right:60px;font:400 44px "Gochi Hand"}'
    lint('rheal', d, t, ' '.join([s, y]), cta)
    add('rheal', d, shot(f'rheal_{d}', p, 1080, 1920, css), t)


def loop(i, d, r):
    t, li = r; cta = SHORT[i]
    icons = ['✕', '✕', '✕']
    cols = ''.join(f'<div><i>{ic}</i>{e(x)}</div>' for ic, x in zip(icons, li))
    body = f'<div class="a">{e(t.split(":")[0])}: {e(t.split(":")[1].strip())}</div><h1>SUSPECT:</h1><div class="s">Old Forms And Leaks</div><div class="r">{cols}</div><div class="w">REWARD: {e(cta)}</div><div class="n">PersProtect</div>'
    im = panel(fit(base2('loop_lift'), 1080, 1920), (255, 0, 255), f'loop_p_{d}', body, 'body{background:#efefec;color:#111;text-align:center;font-family:Inter,sans-serif;padding:70px 50px}.a{font:500 48px/56px Inter}h1{font:800 150px/166px Inter;letter-spacing:-3px}.s{font:500 60px Inter;margin-bottom:60px}.r{display:flex;justify-content:space-around;margin-bottom:60px}.r div{font:500 34px/44px Inter;width:230px}.r i{display:block;font:700 70px/80px Inter;font-style:normal;color:#c03030}.w{font:800 48px/58px Inter;border-top:3px solid #bbb;padding-top:30px}.n{font:700 46px Inter;margin-top:20px}', W=800, despill=True)
    o = OUT / f'loop_{d}.png'; im.save(o)
    lint('loop', d, t, ' '.join(['SUSPECT Old Forms And Leaks'] + li), cta)
    add('loop', d, o, t)


def stone(i, d, r):
    a, b = r; cta = SHORT[i]
    p = f'<img src="{base2("stone").as_uri()}"><div class="w"><div class="l">PersProtect</div><div class="a">{e(a)}<br>{e(b)}</div><div class="c">{e(cta)}</div></div>'
    css = 'img{position:absolute;inset:0;width:1080px;height:1920px;object-fit:cover}.w{position:absolute;top:500px;left:90px;right:60px;transform:rotate(-1.5deg);color:#d9d5c8;mix-blend-mode:screen;opacity:.86;font-family:"Stardos Stencil",serif}.l{font:700 104px Inter;letter-spacing:-3px;margin-bottom:60px}.a{font:700 90px/112px "Stardos Stencil",serif;white-space:nowrap}.c{font:700 76px/90px "Stardos Stencil",serif;margin-top:70px}'
    lint('stone', d, f'{a} {b}', '', cta)
    add('stone', d, shot(f'stone_{d}', p, 1080, 1920, css), f'{a} {b}')


def atlas(i, d, r):
    li = r; cta = CTAS[i]
    side = ['m', 'g', 'm', 'm', 'g', 'g', 'm']
    body = ''.join(f'<div class="{k}">{e(x)}</div>' for k, x in zip(side, li))
    p = f'<div class="w">{body}<div class="req">{e(cta)}</div></div>'
    css = 'body{background:#fff;font-family:Inter,sans-serif;display:flex;align-items:center}.w{width:100%;padding:0 54px;display:flex;flex-direction:column;gap:12px}.m,.g{max-width:76%;padding:18px 28px;border-radius:34px;font:400 42px/52px Inter;letter-spacing:-.3px}.m{align-self:flex-end;background:#1786f7;color:#fff}.g{align-self:flex-start;background:#e6e6eb;color:#111}.req{align-self:flex-end;background:#111;color:#fff;border-radius:28px;padding:30px 34px;font:600 40px/50px Inter;margin-top:14px;max-width:72%}'
    lint('atlas', d, li[0], ' '.join(li[1:]), cta)
    add('atlas', d, shot(f'atlas_{d}', p, 1080, 1920, css), li[0])


def orgain(i, d, r):
    t, li, on = r; cta = CTAS[i]
    rows = ''.join(f'<div class="r"><span>{e(x)}</span><i class="{"on" if on[n] else ""}"><u></u></i></div>' for n, x in enumerate(li))
    p = f'<img src="{base2("orgain_selfie").as_uri()}"><div class="k"><div class="h">{e(t)}</div>{rows}</div><div class="c">{e(cta)}</div>'
    css = 'img{position:absolute;inset:0;width:1080px;height:1920px;object-fit:cover}body{font-family:Inter,sans-serif}.k{position:absolute;top:210px;left:50px;width:640px;background:#fff;border-radius:26px;overflow:hidden;box-shadow:0 8px 30px rgba(0,0,0,.2)}.h{background:#111;color:#fff;text-align:center;font:600 38px/90px Inter}.r{display:flex;justify-content:space-between;align-items:center;gap:14px;padding:20px 26px;font:400 34px/42px Inter;color:#333}i{flex:none;width:90px;height:50px;border-radius:30px;background:#bcbcc4;padding:5px;display:block}i.on{background:#34c759}u{display:block;width:40px;height:40px;border-radius:50%;background:#fff}i.on u{margin-left:40px}.c{position:absolute;bottom:110px;left:50px;right:50px;background:rgba(255,255,255,.95);border-radius:18px;text-align:center;font:600 42px/52px Inter;padding:24px;color:#111}'
    lint('orgain', d, t, ' '.join(li), cta)
    add('orgain', d, shot(f'orgain_{d}', p, 1080, 1920, css), t)


def bonobos(i, d, r):
    s, a, b, c = r
    im = Image.open(base2('bonobos_man')).convert('RGB')
    bg = '#%02x%02x%02x' % im.getpixel((10, 10))
    p = f'<img src="{base2("bonobos_man").as_uri()}"><div class="s">{e(s)}</div><div class="o">FREE</div><div class="t">Email<br>Check</div><div class="u">{e(a)}<br>{e(b)}<br>{e(c)}</div><div class="r"><span>FROM<br>PERS-<br>PROTECT</span></div><div class="z">{e(CTAS[i])}</div><div class="n">PERSPROTECT</div>'
    css = f'body{{background:{bg};color:#2a2a2a;font-family:Inter,sans-serif}}img{{position:absolute;inset:0;width:1080px;height:1920px;object-fit:cover}}.s{{position:absolute;top:360px;left:70px;font:500 32px Inter;letter-spacing:2px}}.o{{position:absolute;top:410px;left:66px;font:400 150px/160px "DM Serif Display",serif}}.t{{position:absolute;top:590px;left:70px;font:400 74px/84px "DM Serif Display",serif}}.u{{position:absolute;top:800px;left:70px;font:400 58px/68px "DM Serif Display",serif;color:#555}}.r{{position:absolute;top:1020px;left:420px;width:170px;height:170px;border-radius:50%;background:#16324f;color:#fff;display:flex;align-items:center;justify-content:center;text-align:center;font:600 24px/30px Inter}}.z{{position:absolute;top:1230px;left:70px;width:400px;font:500 38px/48px Inter;color:#2a2a2a}}.n{{position:absolute;top:1560px;left:70px;font:800 54px "Barlow Condensed",sans-serif;letter-spacing:2px}}'
    lint('bonobos', d, f'{s} {a} {b} {c}', 'FREE Email Check FROM PERSPROTECT', CTAS[i])
    add('bonobos', d, shot(f'bonobos_{d}', p, 1080, 1920, css), f'{s} {a} {b} {c}')


def motion(i, d, r):
    t, q = r; cta = SHORT[i]
    scr = f'<div class="c1">{e(q)}</div><div class="c2">A short quiz, then one email check.</div>{card_html(.95)}<div class="c3">{e(cta)}</div><div class="c4">PersProtect</div>'
    im = panel(fit(base2('motion_phone'), 1080, 1920), (255, 0, 255), f'motion_p_{d}', scr, 'body{background:#0d1633;color:#fff;font-family:Inter,sans-serif;text-align:center;padding:340px 34px 40px}.c1{font:800 60px/70px Inter}.c2{font:500 32px/42px Inter;margin:24px 0 36px;opacity:.9}.c3{margin-top:40px;background:#2a9bf5;border-radius:40px;font:700 30px/40px Inter;padding:20px 12px}.c4{margin-top:30px;font:700 40px Inter}', W=620)
    bg = OUT / f'motion_b_{d}.png'; im.save(bg)
    p = f'<img src="{bg.as_uri()}"><div class="s">{e(t)}</div>'
    css = 'img{position:absolute;inset:0;width:1080px;height:1920px}.s{position:absolute;top:200px;left:130px;width:760px;background:#fff;color:#111;font:700 62px/72px Inter;padding:24px 34px;transform:rotate(-7deg);border-radius:12px;box-shadow:0 8px 20px rgba(0,0,0,.35)}'
    lint('motion', d, t, ' '.join([q, 'A short quiz, then one email check.']), cta)
    add('motion', d, shot(f'motion_{d}', p, 1080, 1920, css), t)


def function(i, d, r):
    a, b, li, s = r; cta = CTAS[i]
    rows = ''.join(f'<div class="g">{e(x)}</div>' for x in li)
    p = f'<div class="bg"></div><div class="l">◐ PersProtect</div><h1>{e(a)}<br>{e(b)}</h1><div class="p"><div class="big"><span>Case file</span><div class="b2"><i>Email</i><u>Found</u></div><div class="b2"><i>Password</i><u>Leaked</u></div></div><div class="side">{rows}</div></div><p>{e(s)}</p><div class="c">{e(cta)}</div>'
    css = '.bg{position:absolute;inset:0;background:repeating-linear-gradient(97deg,rgba(255,255,255,.04) 0 6px,transparent 6px 40px),linear-gradient(135deg,#6c3d1f,#b5642e 45%,#d2823f 62%,#7a4522)}body{color:#f6ecdf;font-family:Inter,sans-serif}.l{position:absolute;top:460px;left:70px;font:500 46px Inter}h1{position:absolute;top:560px;left:70px;right:70px;font:400 72px/86px Inter;letter-spacing:-1.8px}.p{position:absolute;top:830px;left:70px;right:70px;display:flex;gap:22px}.big{flex:1.1;background:rgba(255,255,255,.14);border:2px solid rgba(255,255,255,.3);border-radius:24px;padding:30px}.big span{display:block;font:400 60px/72px "Source Serif 4",serif;margin-bottom:26px}.b2{display:flex;justify-content:space-between;align-items:center;font:400 32px Inter;padding:14px 0;border-top:1px solid rgba(255,255,255,.3)}.b2 u{text-decoration:none;background:#e24a3b;border-radius:8px;padding:4px 12px;font:600 26px Inter;color:#fff}.side{flex:1;display:flex;flex-direction:column;gap:18px}.g{background:rgba(255,255,255,.14);border:2px solid rgba(255,255,255,.3);border-radius:20px;padding:24px;font:400 36px/44px Inter}p{position:absolute;top:1300px;left:70px;right:70px;font:400 42px/54px Inter}.c{position:absolute;top:1450px;left:70px;right:70px;font:600 42px/54px Inter;text-decoration:underline}'
    lint('function', d, a, ' '.join([b] + li + [s]), cta)
    add('function', d, shot(f'function_{d}', p, 1080, 1920, css), a)


RENDER = dict(mind=mind, ag1list=ag1list, ag1week=ag1week, ryze=ryze, upwork=upwork, vista=vista, clickup=clickup, qure=qure, hum=hum, burga=burga, hawke=hawke, sans=sans, byredo=byredo, liven=liven, onnit=onnit, flow=flow, grove=grove, rheal=rheal, loop=loop, stone=stone, atlas=atlas, orgain=orgain, bonobos=bonobos, motion=motion, function=function)
import bridges as BR
if __name__ == '__main__':
    keys = sys.argv[1].split(',') if len(sys.argv) > 1 and sys.argv[1] != 'all' else list(RENDER)
    first = len(sys.argv) > 2 and sys.argv[2] == 'one'
    for k in keys:
        for an, di in zip(ANG[k], DIRS):
            assert an in LABELS['angles'] and LABELS['angles'][an]['direction'] == di, (k, an, di)
        BR.apply(sys.modules[__name__], k)
        for i, (d, r) in enumerate(zip(DIRS, C[k])):
            if first and i:
                break
            RENDER[k](i, d, r)
    log = HERE / 'out/log2.json'
    old = json.loads(log.read_text(encoding='utf-8')) if log.exists() else []
    seen = {(x['c'], x['d']) for x in LOG}
    log.write_text(json.dumps([x for x in old if (x['c'], x['d']) not in seen] + LOG, ensure_ascii=False, indent=0), encoding='utf-8')
    print('ok', len(LOG))
