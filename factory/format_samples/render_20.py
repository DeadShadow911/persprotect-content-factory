# -*- coding: utf-8 -*-
"""20 образцов × 6 направлений. Координаты сняты с образцов в полном размере. Запуск: render_20.py [образец ...]"""
import pathlib as _p
FS_ROOT = _p.Path(__file__).resolve().parent
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(FS_ROOT.parent))
sys.stdout.reconfigure(encoding='utf-8')
from kit import *
import copy_20 as X
from copy_20 import DIRS, CTAS, SHORT, C
from outputs import copy_policy
LABELS = json.loads(Path(str(FS_ROOT.parent / 'presets/labels_standard.json')).read_text(encoding='utf-8'))
LOG = []
FITJS = '<script>document.fonts.ready.then(()=>{for(const n of document.querySelectorAll("[data-w]")){let s=parseFloat(getComputedStyle(n).fontSize);const m=+n.dataset.w;n.style.display="inline-block";n.style.whiteSpace="nowrap";while(n.offsetWidth>m&&s>30){s-=4;n.style.fontSize=s+"px";n.style.lineHeight=(s*1.0)+"px";}}});</script>'


def lint(key, d, hook, sub, cta):
    r = copy_policy(dict(copy=dict(hook=hook, sub=sub, cta=cta, labels=[]), hook=hook, angle='leaks', persona=None))
    if r:
        print('ЗАМЕЧАНИЕ', key, d, r, '|', hook, '|', sub, '|', cta)


def done(key, d, png, hook):
    LOG.append(dict(c=key, d=d, a=C[key]['angles'][DIRS.index(d)], f=str(png), hook=hook))
    return png


def manual(i, d, r):
    h, l1, l2, s = r; cta = CTAS[i]
    figs = ''.join(f'<svg width="150" height="290" viewBox="0 0 150 290"><g fill="{"#9fe3ae" if k == 4 else "#fff"}"><circle cx="75" cy="36" r="34"/><rect x="18" y="78" width="114" height="112" rx="26"/><rect x="42" y="150" width="30" height="136" rx="15"/><rect x="78" y="150" width="30" height="136" rx="15"/></g></svg>' for k in range(5))
    b = f'<div class="g"></div><div class="l">PersProtect</div><div class="n">{e(h)}</div><div class="a">{e(l1)}<br><u>{e(l2)}</u></div><div class="f">{figs}</div><div class="s">{e(s)}</div><div class="b">{e(cta)}</div>'
    css = '.g{position:absolute;inset:0;background:linear-gradient(#0c3c3c,#2f6666 50%,#558f90)}body{font-family:Nunito,sans-serif;color:#fff;text-align:center}.l{position:absolute;top:256px;left:0;right:0;font:500 50px Montserrat;letter-spacing:2px}.n{position:absolute;top:360px;left:0;right:0;font:800 158px/180px Nunito;letter-spacing:-2px}.a{position:absolute;top:578px;left:0;right:0;font:800 80px/98px Nunito}.a u{text-decoration:none;box-shadow:inset 0 -8px 0 #9fe3ae}.f{position:absolute;top:860px;left:0;right:0;display:flex;justify-content:center;gap:6px}.s{position:absolute;top:1300px;left:90px;right:90px;font:400 36px Nunito;opacity:.86}.b{position:absolute;top:1430px;left:110px;right:110px;background:#a6e6b3;color:#0d2d2a;border-radius:14px;padding:36px 20px;font:800 46px/56px Nunito}'
    lint('manual', d, f'{h} {l1} {l2}', s, cta)
    return done('manual', d, shot(f'manual_{d}', b, 1080, 1920, css), f'{h} {l1} {l2}')


IOSBAR = '<div class="top"><span class="bk">‹ Notes</span><span><svg width="120" height="52" viewBox="0 0 120 52" fill="none" stroke="#e2ac15" stroke-width="4"><path d="M12 20v26h24V20M24 34V4M14 14 24 4l10 10"/><circle cx="96" cy="26" r="22"/><circle cx="86" cy="26" r="2"/><circle cx="96" cy="26" r="2"/><circle cx="106" cy="26" r="2"/></svg></span></div>'
IOSCSS = '.top{position:absolute;top:320px;left:62px;right:60px;display:flex;justify-content:space-between;color:#e2ac15;font:500 46px Inter}.bk{font-weight:500}.ic{font-size:44px;letter-spacing:18px}'


def fyxer(i, d, r):
    t, li = r; cta = CTAS[i]
    em = ['📞', '⏳', '🧠', '⚠️']
    b = IOSBAR + f'<div class="w"><div class="h">{e(t)}</div>' + ''.join(f'<div class="r"><span>{em[k]}</span>{e(x)}</div>' for k, x in enumerate(li)) + f'<div class="c">{e(cta)}</div></div><div class="bot"><svg width="60" height="50" fill="none" stroke="#e2ac15" stroke-width="4"><circle cx="11" cy="12" r="8"/><circle cx="11" cy="36" r="8"/><path d="M26 12h32M26 36h32"/></svg><svg width="50" height="50" fill="none" stroke="#e2ac15" stroke-width="4"><path d="M36 14 16 34a7 7 0 0 0 10 10l20-22a12 12 0 0 0-18-16L8 28"/></svg><svg width="50" height="50" fill="none" stroke="#e2ac15" stroke-width="4"><circle cx="25" cy="25" r="22"/><path d="M15 36 25 12l10 24"/></svg><svg width="50" height="50" fill="none" stroke="#e2ac15" stroke-width="4"><path d="M38 24v22H4V10h22M20 28 44 4"/></svg></div>'
    css = 'body{background:#fff;font-family:Inter,sans-serif;color:#111}' + IOSCSS + '.w{position:absolute;top:660px;left:82px;right:60px}.h{font:600 45px/62px Inter;margin-bottom:28px}.r{font:400 41px/78px Inter;letter-spacing:-.4px}.r span{margin-right:12px;font-size:36px}.c{font:600 41px/60px Inter;margin-top:40px}.bot{position:absolute;top:1450px;left:60px;right:60px;display:flex;justify-content:space-between;color:#e2ac15;font-size:60px;opacity:.9}'
    lint('fyxer', d, t, ' '.join(li), cta)
    return done('fyxer', d, shot(f'fyxer_{d}', b, 1080, 1920, css), t)


def ourplace(i, d, r):
    t, s = r; cta = CTAS[i]
    b = f'<div class="top"><span>‹ Notes</span><span>Done</span></div><div class="h">{e(t)}</div><div class="s">{e(s)}<br>{e(cta)}.</div><div class="l">PersProtect</div>'
    css = 'body{background:#fff;font-family:Inter,sans-serif;color:#2e2e2e}.top{position:absolute;top:290px;left:60px;right:60px;display:flex;justify-content:space-between;color:#e2ac15;font:500 46px Inter}.h{position:absolute;top:420px;left:64px;right:80px;font:700 100px/122px Inter;letter-spacing:-2.4px}.s{position:absolute;top:1090px;left:68px;right:80px;font:400 58px/80px Inter;letter-spacing:-1px}.l{position:absolute;top:1490px;right:70px;font:600 74px "Barlow Condensed",sans-serif;color:#222}'
    lint('ourplace', d, t, s, cta)
    return done('ourplace', d, shot(f'ourplace_{d}', b, 1080, 1920, css), t)


def patel(i, d, t):
    cta = CTAS[i]
    im = panel(fit(base('patel'), 1080, 1350), (255, 0, 255), f'patel_p_{d}', f'<div class="a">{e(t)}</div><div class="c">{e(cta)}</div>', 'body{background:#f4f3ef;text-align:center;padding:50px 150px 50px 56px;font-family:"Permanent Marker",cursive;color:#1b1b1b}.a{font-size:100px;line-height:118px;letter-spacing:1px}.c{font:700 54px/62px Caveat,cursive;margin-top:24px;color:#333}')
    o = OUT / f'patel_{d}.png'; im.save(o)
    lint('patel', d, t, '', cta)
    return done('patel', d, o, t)


def butcher(i, d, r):
    a, big, li = r; cta = SHORT[i]
    im = panel(fit(base('butcher'), 1080, 1350), (255, 0, 255), f'butcher_p_{d}', f'<div><span class="a" data-w="880">{e(a)}</span></div><div><span class="b" data-w="880">{e(big)}</span></div><hr>' + ''.join(f'<div class="r">• {e(x)}</div>' for x in li) + f'<div><span class="c" data-w="880">{e(cta)}</span></div><div class="n">PersProtect</div>' + FITJS + '', 'body{background:#faf8f3;padding:34px 50px;color:#111;font-family:"Amatic SC",cursive;font-weight:700}.a{font-size:220px;line-height:216px;color:#fff;-webkit-text-stroke:6px #111;text-transform:uppercase}.b{font-size:290px;line-height:290px;letter-spacing:2px;-webkit-text-stroke:7px #111;white-space:nowrap}hr{border:0;border-top:8px solid #111;margin:4px 0 22px}.r{font-size:104px;line-height:112px}.c{font-size:120px;line-height:130px;margin-top:22px;-webkit-text-stroke:2px #111}.n{font-size:84px;text-align:right}')
    o = OUT / f'butcher_{d}.png'; im.save(o)
    lint('butcher', d, f'{a} {big}', ' '.join(li), cta)
    return done('butcher', d, o, f'{a} {big}')


def hoot(i, d, r):
    t, s = r; cta = CTAS[i]
    tri = base('triangle')
    bg = '#%02x%02x%02x' % Image.open(tri).convert('RGB').getpixel((10, 10))
    b = f'<img class="t" src="{tri.as_uri()}"><div class="l">⬤ PersProtect</div><div class="h">{e(t)}</div><div class="s">{e(s)}</div><div class="b">{e(cta)}</div><div class="k">{card_html(.62)}</div>'
    css = f'body{{background:{bg};font-family:Inter,sans-serif;color:#142b45}}.t{{position:absolute;right:-70px;top:90px;width:560px;height:560px;object-fit:cover}}.l{{position:absolute;top:52px;left:60px;font:700 30px Inter;color:#d33b2c}}.h{{position:absolute;top:128px;left:60px;width:600px;font:700 52px/60px Inter;letter-spacing:-1px}}.s{{position:absolute;top:330px;left:60px;width:560px;font:400 28px/38px Inter;color:#47576a}}.b{{position:absolute;top:470px;left:60px;width:560px;border:3px solid #142b45;border-radius:12px;padding:12px 22px;font:600 28px/36px Inter}}.k{{position:absolute;top:180px;left:640px;width:300px;box-shadow:0 8px 24px rgba(0,0,0,.14);border-radius:12px}}'
    lint('hoot', d, t, s, cta)
    return done('hoot', d, shot(f'hoot_{d}', b, 1200, 628, css), t)


def rocket(i, d, r):
    a, c = r; cta = CTAS[i]
    bimg = OUT / 'rocket_b.png'
    if not bimg.exists():
        panel(fit(base('rocket'), 1080, 1446), (255, 0, 255), 'rocket_p', f'<div style="padding:80px 40px 0"><div style="font:700 44px Inter;text-align:center;margin-bottom:50px">PersProtect</div>{quiz_html(1.0)}</div>', 'body{background:#f2f4f7}', W=600).save(bimg)
    b = f'<img src="{bimg.as_uri()}"><div class="t"><div>{e(a)}</div><div>{e(c)}</div></div><div class="c">{e(cta)}</div>'
    css = 'img{position:absolute;inset:0;width:1080px;height:1446px}.t{position:absolute;left:30px;right:30px;top:800px;text-align:center;color:#fff;font:400 136px/150px Anton,Impact,sans-serif;-webkit-text-stroke:5px #000;paint-order:stroke fill;text-shadow:0 5px 0 #000}.c{position:absolute;left:30px;right:30px;bottom:44px;text-align:center;color:#fff;font:400 52px/60px Anton,sans-serif;-webkit-text-stroke:3px #000;paint-order:stroke fill;letter-spacing:.5px}'
    lint('rocket', d, f'{a} {c}', '', cta)
    return done('rocket', d, shot(f'rocket_{d}', b, 1080, 1446, css), f'{a} {c}')


def superside(i, d, r):
    x, y, z, w, q = r
    seq = [('g', x[0], '09:12'), ('m', x[1], '09:41'), ('g', y[0], '09:41'), ('m', y[1], '09:43'), ('g', z, '09:46'), ('m', w[0], '09:47'), ('m', w[1], '09:47'), ('g', q + ' 👀', '09:50')]
    body = ''.join(f'<div class="{k}"><span>{e(t)}</span><i>{tm}{" ✓✓" if k == "m" else ""}</i></div>' for k, t, tm in seq)
    css = 'body{background:#1b1c20;font-family:Inter,sans-serif;padding:46px 44px;display:flex;flex-direction:column;gap:22px}.g,.m{max-width:88%;padding:24px 28px 18px;border-radius:28px;color:#f1f1f1;font:400 45px/60px Inter;letter-spacing:-.4px;display:flex;flex-wrap:wrap;align-items:flex-end;gap:0 20px}.g{background:#2a2b30;align-self:flex-start}.m{background:#1d5a45;align-self:flex-end}i{font:400 30px/40px Inter;color:#a6adb3;margin-left:auto}.m i{color:#7fc4ea}'
    lint('superside', d, x[0], ' '.join([x[1], y[0], y[1], z, w[0]]), w[1])
    return done('superside', d, shot(f'superside_{d}', body, 1080, 1350, css), x[0])


def seed(i, d, r):
    t, la, lb, ra, rb = r; cta = CTAS[i]
    sd = Image.open(base('seed')).convert('RGB')
    lc = '#%02x%02x%02x' % sd.getpixel((40, 40)); rc = '#%02x%02x%02x' % sd.getpixel((sd.size[0] - 40, 40))
    b = f'<div style="position:absolute;inset:0;background:linear-gradient(90deg,{lc} 50%,{rc} 50%)"></div><img src="{sd and base("seed").as_uri()}"><div class="k"><div class="n">PersProtect</div><div class="h">{e(t)}</div><div class="u">{e(cta)}</div></div><div class="p a">{e(la)}</div><div class="p b">{e(ra)}</div><div class="v a">{e(lb)}</div><div class="v b">{e(rb)}</div>'
    css = 'img{position:absolute;left:0;top:300px;width:1080px;height:1920px;object-fit:cover}body{font-family:Inter,sans-serif}.k{position:absolute;left:96px;right:96px;top:250px;background:#f7f5ee;border-radius:24px;padding:34px 40px;color:#1d3a2c}.n{position:absolute;right:34px;top:30px;font:500 34px Inter}.h{font:400 66px/76px Inter;letter-spacing:-1.8px;padding-right:220px}.u{font:400 38px/50px Inter;margin-top:20px;letter-spacing:-.6px}.p{position:absolute;top:700px;transform:translateX(-50%);background:rgba(50,50,50,.5);color:#fff;border-radius:40px;padding:10px 28px;font:600 28px Inter;letter-spacing:1px;white-space:nowrap}.a{left:272px}.b{left:815px}.v{position:absolute;top:790px;transform:translateX(-50%);color:#fff;font:400 58px Inter;letter-spacing:-1.2px;white-space:nowrap}'
    lint('seed', d, t, ' '.join([la, lb, ra, rb]), cta)
    return done('seed', d, shot(f'seed_{d}', b, 1080, 1920, css), t)


def fiverr2(i, d, r):
    t, chips, w = r; cta = CTAS[i]
    col = ['#fbdcae', '#fbd6dd', '#f6a6cf', '#f58c5e', '#b7f0e6']
    ch = ''.join(f'<div class="c" style="background:{col[k]}">{e(x)}</div>' for k, x in enumerate(chips))
    b = f'<h1>{e(t)}</h1><div class="w"><div class="l"><h3>Without<br>PersProtect</h3><i>⌄</i>{ch}</div><div class="s"></div><div class="l"><h3>With<br>PersProtect</h3><i>⌄</i><div class="g">{e(w)}</div></div></div><div class="z">{e(cta)}</div>'
    css = 'body{background:#fff;font-family:Nunito,sans-serif;color:#12372a}h1{position:absolute;top:470px;left:30px;right:30px;text-align:center;font:800 78px/96px Nunito;letter-spacing:-1.5px;white-space:nowrap}.w{position:absolute;top:620px;left:56px;right:56px;display:flex;gap:40px}.l{flex:1;text-align:center}.s{width:4px;background:#2d3a35}h3{font:800 50px/58px Nunito}i{display:block;font:normal 40px/40px Inter}.c{border:3px solid #2d3a35;border-radius:18px;padding:22px 8px;font:800 42px/48px Nunito;margin-top:16px}.g{background:#56b87e;border:3px solid #2d3a35;border-radius:18px;margin-top:16px;height:540px;display:flex;align-items:center;justify-content:center;padding:30px;font:800 50px/60px Nunito}.z{position:absolute;top:1440px;left:60px;right:60px;text-align:center;font:800 52px/62px Nunito}'
    lint('fiverr2', d, t, ' '.join(chips + [w]), cta)
    return done('fiverr2', d, shot(f'fiverr2_{d}', b, 1080, 1920, css), t)


def prose(i, d, r):
    t, a, m, end = r; cta = SHORT[i]
    b = f'<div class="l">PersProtect</div><h1>{e(t)}</h1><p>{e(a)}</p><p>{e(m[0])}<b>{e(m[1])}</b>{e(m[2])}</p><p>{e(end)}<br>Team PersProtect</p><div class="c">{e(cta)}</div>'
    css = 'body{background:#dce0d2;color:#3f4436;font-family:Inter,sans-serif;padding:240px 90px 0}.l{font:400 60px Newsreader,serif;text-align:center;margin-bottom:64px;color:#3a3e30}h1{font:400 88px/98px Newsreader,serif;letter-spacing:-1.5px;margin-bottom:44px}p{font:400 44px/58px Inter;letter-spacing:-.4px;margin-bottom:44px}p b{font-weight:600}.c{margin:30px 40px 0;background:#4a4f38;color:#efeee2;border-radius:60px;padding:36px 10px;text-align:center;font:500 36px "IBM Plex Mono",monospace}'
    lint('prose', d, t, ' '.join([a, ''.join(m), end]), cta)
    return done('prose', d, shot(f'prose_{d}', b, 1080, 1920, css), t)


def calm(i, d, r):
    q, s = r; cta = SHORT[i]
    b = f'<img src="{base("night").as_uri()}"><div class="w"><h1>I’m begging you, stop asking</h1><div class="q">' + ''.join(f'<div>“{e(x)}”</div>' for x in q) + f'</div><p>{e(s)}</p><div class="c">{e(cta)}</div><div class="n">PersProtect</div></div>'
    css = 'img{position:absolute;inset:0;width:1080px;height:1920px;object-fit:cover}body{font-family:"Barlow Condensed",sans-serif;color:#fff;text-align:center}.w{position:absolute;top:310px;left:90px;right:90px}h1{font:600 74px/84px "Barlow Condensed";color:#f5e8ac;margin-bottom:34px}.q{font:500 50px/62px "Barlow Condensed";margin-bottom:44px}p{font:500 48px/60px "Barlow Condensed";margin-bottom:40px;opacity:.96}.c{font:700 56px/66px "Barlow Condensed";color:#f5e8ac;text-decoration:underline;letter-spacing:.5px}.n{font:600 44px "Barlow Condensed";margin-top:18px}'
    lint('calm', d, q[0], ' '.join(q[1:] + [s]), cta)
    return done('calm', d, shot(f'calm_{d}', b, 1080, 1920, css), q[0])


def bark(i, d, r):
    a, big, li, _ = r; cta = SHORT[i]
    im = panel(fit(base('bark'), 1080, 1920), (255, 0, 255), f'bark_p_{d}', f'<div class="a">{e(a)}</div><div class="b">{e(big)}</div>' + ''.join(f'<div class="r"><span>☑</span>{e(x)}</div>' for x in li) + f'<div class="c">{e(cta)}</div><div class="n">PersProtect</div>', 'body{background:#fbfbf8;padding:44px 40px;color:#222;font-family:Caveat,cursive;font-weight:700}.a{font-size:108px;line-height:116px;color:#222}.b{font-size:138px;line-height:150px;color:#e6333a;-webkit-text-stroke:2px #e6333a}.r{font-size:78px;line-height:96px;color:#222}.r span{color:#c8102e;margin-right:14px;font-size:66px}.c{font-size:84px;line-height:96px;color:#7a3cc4;margin-top:22px}.n{font-size:70px;color:#1f6fd1;margin-top:8px}', W=900, despill=True)
    o = OUT / f'bark_{d}.png'; im.save(o)
    lint('bark', d, f'{a} {big}', ' '.join(li), cta)
    return done('bark', d, o, f'{a} {big}')


def mammoth(i, d, r):
    a, c, _ = r; cta = CTAS[i]
    m1 = panel(fit(base('mammoth'), 1080, 1920), (0, 255, 255), 'mammoth_c', f'<div style="padding:150px 34px"><div style="font:700 44px Inter;text-align:center;margin-bottom:60px">PersProtect</div>{quiz_html(1.05)}</div>', 'body{background:#f2f4f7}', W=620)
    im = panel(m1, (255, 0, 255), f'mammoth_s_{d}', f'<div class="a">{e(a)}</div><div class="c">{e(c)}</div><div class="z">{e(SHORT[i].capitalize())}!</div>', 'body{background:#f4ee5c;padding:36px;font-family:Caveat,cursive;font-weight:700;color:#111}.a{font-size:100px;line-height:104px}.c{font-size:104px;line-height:108px;color:#d81e24}.z{font-size:78px;line-height:84px;margin-top:20px}', W=720, despill=True, poly=True)
    o = OUT / f'mammoth_{d}.png'; im.save(o)
    lint('mammoth', d, f'{a} {c}', '', SHORT[i])
    return done('mammoth', d, o, f'{a} {c}')


def noom(i, d, r):
    t, opt, s, cta = r
    cells = ''.join(f'<div class="o">{e(x)}</div>' for x in opt)
    b = f'<img src="{base("noom").as_uri()}"><div class="g">{cells}</div><div class="r"><h1>{e(t)}</h1><p>{e(s)}</p><p><b>⬇ {e(cta)} ⬇</b></p></div>'
    css = 'img{position:absolute;left:0;top:0;width:1080px;height:1350px;object-fit:cover}body{font-family:"Source Serif 4",serif}.g{position:absolute;top:150px;left:160px;width:720px;display:grid;grid-template-columns:repeat(3,1fr);gap:26px;transform:rotate(-1deg)}.o{aspect-ratio:1/.86;border:5px solid #6b3a12;border-radius:50%;display:flex;align-items:center;justify-content:center;text-align:center;font:700 56px/56px Caveat,cursive;color:#4a2308;padding:10px}.r{position:absolute;left:0;right:0;bottom:0;height:380px;background:#f24a35;color:#fff;text-align:center;padding:26px 30px}h1{font:700 88px/96px "Source Serif 4",serif;margin-bottom:12px;letter-spacing:-1px}p{font:600 42px/52px "Source Serif 4",serif}'
    lint('noom', d, t, s, cta)
    return done('noom', d, shot(f'noom_{d}', b, 1080, 1350, css), t)


def headspace(i, d, r):
    t, s = r
    sun = '<svg viewBox="0 0 800 330" width="800" height="330" style="position:fixed;left:0;bottom:0"><circle cx="440" cy="330" r="200" fill="#f9c80e"/><path d="M380 250q28 22 56 0M470 250q28 22 56 0M420 292q34 24 68 0" stroke="#1d1d1d" stroke-width="7" fill="none" stroke-linecap="round"/><circle cx="160" cy="280" r="62" fill="#1e50d6"/><path d="M130 268q16 14 32 0M170 268q14 12 28 0" stroke="#111" stroke-width="5" fill="none" stroke-linecap="round"/><g fill="#fff"><ellipse cx="120" cy="110" rx="62" ry="36"/><ellipse cx="660" cy="100" rx="52" ry="30"/></g></svg>'
    im = panel(fit(base('aframe'), 1080, 1920), (255, 0, 255), f'headspace_p_{d}', f'<div class="h">{e(t)}</div><div class="s">{e(CTAS[i])}</div>{sun}', 'body{background:#1a97e8;color:#fff;text-align:center;font-family:Nunito,sans-serif;padding:60px 50px 0}.h{font:800 96px/108px Nunito;letter-spacing:-.5px}.s{font:700 44px/56px Nunito;margin-top:36px;padding:0 10px}', W=800)
    o = OUT / f'headspace_{d}.png'; im.save(o)
    lint('headspace', d, t, '', CTAS[i])
    return done('headspace', d, o, t)


def hers(i, d, r):
    a, c = r
    phone = f'<div style="width:300px;background:#111;border-radius:40px;padding:12px;box-shadow:0 14px 34px rgba(0,0,0,.25)"><div style="background:#f2f4f7;border-radius:30px;padding:50px 12px 50px">{quiz_html(.62)}</div></div>'
    im = panel(fit(base('shelter'), 1080, 1350), (255, 0, 255), f'hers_p_{d}', f'<div class="l">PersProtect</div><div class="a">{e(a)}</div><div class="c">{e(CTAS[i])}</div><div class="k">{phone}</div>', 'body{background:linear-gradient(#f3fbf3,#d3f2d0);color:#1a2a22;text-align:center;font-family:Nunito,sans-serif;padding:70px 50px}.l{font:800 48px Nunito;margin-bottom:50px}.a{font:800 52px/62px Nunito}.c{font:700 72px/82px Nunito;margin-top:20px;color:#2c4336}.k{display:flex;justify-content:center;margin-top:44px}', W=800)
    o = OUT / f'hers_{d}.png'; im.save(o)
    lint('hers', d, a, '', CTAS[i])
    return done('hers', d, o, a)


def pixel(i, d, r):
    t, s = r; cta = CTAS[i]
    b = f'<img src="{base("pixel").as_uri()}"><div class="l">PersProtect</div><div class="m">EMAIL CHECK</div><div class="col"><h1>{e(t)}</h1><p>{e(s)}</p></div><div class="c">{e(cta)}</div>'
    css = '.col{position:absolute;top:262px;left:100px;right:100px;height:700px;display:flex;flex-direction:column;justify-content:center;gap:26px}img{position:absolute;inset:0;width:1080px;height:1350px;object-fit:cover}body{color:#fff;font-family:Montserrat,sans-serif;text-align:center}.l{position:absolute;top:70px;left:0;right:0;font:500 54px Montserrat}.m{position:absolute;top:160px;left:0;right:0;font:700 50px Silkscreen,monospace;color:#f4c430}h1{font:700 70px/92px Silkscreen,monospace;color:#f47ac0}p{font:500 38px/50px Montserrat;padding:0 20px}.c{position:absolute;top:1000px;left:190px;right:190px;background:#ef6cb8;color:#20131e;padding:24px 20px;font:700 40px/50px Montserrat;box-shadow:0 0 0 8px #ef6cb8}'
    lint('pixel', d, t, s, cta)
    return done('pixel', d, shot(f'pixel_{d}', b, 1080, 1350, css), t)


def primal(i, d, t):
    cta = CTAS[i]
    pb = OUT / 'primal_b.png'
    if not pb.exists():
        a0 = Image.open(base('primal')).convert('RGB').resize((1080, 1080))
        bgc = a0.getpixel((20, 20))
        tgt = (252, 236, 221)
        a0.point([min(255, int(v * tgt[0] / max(1, bgc[0]))) for v in range(256)] + [min(255, int(v * tgt[1] / max(1, bgc[1]))) for v in range(256)] + [min(255, int(v * tgt[2] / max(1, bgc[2]))) for v in range(256)]).save(pb)
    b = f'<img src="{pb.as_uri()}"><div class="h">{e(t)}</div><div class="c">{e(cta)}</div><div class="l">PersProtect</div>'
    css = 'img{position:absolute;inset:0;width:1080px;height:1080px;object-fit:cover}body{font-family:Nunito,sans-serif;color:#b8144f;text-align:center}.h{position:absolute;top:44px;left:110px;right:110px;font:800 60px/78px Nunito}.c{position:absolute;top:214px;left:0;right:0;font:800 40px/48px Nunito;color:#d31c68}.l{position:absolute;right:48px;bottom:44px;font:700 58px Caveat,cursive;color:#d31c68}'
    lint('primal', d, t, '', cta)
    return done('primal', d, shot(f'primal_{d}', b, 1080, 1080, css), t)


def armra2(i, d, r):
    li, h = r; cta = SHORT[i]
    rows = ''.join(f'<div class="r{" b" if k == 0 else ""}"><span>⌕</span>{e(x)}</div>' for k, x in enumerate(li))
    phone = f'<div style="width:300px;background:#111;border-radius:40px;padding:12px;box-shadow:12px 14px 24px rgba(0,0,0,.2)"><div style="background:#f2f4f7;border-radius:30px;padding:50px 12px 50px">{card_html(.6)}</div></div>'
    b = f'<div class="l">PersProtect</div><div class="m">EMAIL CHECK</div><div class="k"><div class="t">+ &nbsp;<i>Search History...</i></div>{rows}</div><div class="x"><div class="h">PersProtect.<br>{e(h)}</div><div class="c">{e(cta)}</div></div><div class="p">{phone}</div>'
    css = 'body{background:#f6f5f3;font-family:Inter,sans-serif;color:#111}.l{position:absolute;top:430px;left:0;right:0;text-align:center;font:600 74px "Source Serif 4",serif;letter-spacing:.5px}.m{position:absolute;top:525px;left:0;right:0;text-align:center;font:500 22px "IBM Plex Mono",monospace;letter-spacing:2px}.k{position:absolute;top:590px;left:134px;right:134px;border:3px solid #b8b8b8;border-radius:30px;padding:16px 30px 20px}.t{font:400 38px/62px Inter;color:#666;border-bottom:2px solid #ccc;margin-bottom:6px}.r{font:400 36px/60px Inter;letter-spacing:-.3px}.r span{margin-right:18px;font-size:30px}.b{font-weight:700}.x{position:absolute;top:1050px;left:98px;width:560px}.h{font:700 52px/58px Inter;letter-spacing:-1px}.c{display:inline-block;margin-top:26px;background:#111;color:#fff;padding:16px 26px;font:500 26px "IBM Plex Mono",monospace}.p{position:absolute;top:1030px;right:80px}'
    lint('armra2', d, li[0], ' '.join(li[1:] + [h]), cta)
    return done('armra2', d, shot(f'armra2_{d}', b, 1080, 1920, css), li[0])


RENDER = dict(manual=manual, fyxer=fyxer, ourplace=ourplace, patel=patel, butcher=butcher, hoot=hoot, rocket=rocket, superside=superside, seed=seed, fiverr2=fiverr2, prose=prose, calm=calm, bark=bark, mammoth=mammoth, noom=noom, headspace=headspace, hers=hers, pixel=pixel, primal=primal, armra2=armra2)
import bridges as BR
if __name__ == '__main__':
    keys = sys.argv[1].split(',') if len(sys.argv) > 1 and sys.argv[1] != 'all' else list(RENDER)
    only_first = len(sys.argv) > 2 and sys.argv[2] == 'one'
    for k in keys:
        for an, di in zip(C[k]['angles'], DIRS):
            assert an in LABELS['angles'] and LABELS['angles'][an]['direction'] == di, (k, an, di)
        BR.apply(sys.modules[__name__], k)
        for i, (d, r) in enumerate(zip(DIRS, C[k]['rows'])):
            if only_first and i:
                break
            RENDER[k](i, d, r)
    log = HERE / 'out/log.json'
    old = json.loads(log.read_text(encoding='utf-8')) if log.exists() else []
    seen = {(x['c'], x['d']) for x in LOG}
    log.write_text(json.dumps([x for x in old if (x['c'], x['d']) not in seen] + LOG, ensure_ascii=False, indent=0), encoding='utf-8')
    print('ok', len(LOG))
