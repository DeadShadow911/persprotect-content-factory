# -*- coding: utf-8 -*-
"""Экраны устройств как настоящие: звонок, экран блокировки, сообщения, почта, браузер. Вклейка по форме экрана: скругления и вырез камеры остаются как на снимке, края без ступенек."""
import html
import math
from PIL import Image, ImageChops, ImageFilter
from format_samples import kit

e = html.escape
FONT_LINK = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter+Tight:wght@300;400;500;600;700&family=Inter:wght@400;500;600;700;800;900&family=Playfair+Display:wght@600;700;800&family=UnifrakturCook:wght@700&family=Courier+Prime:wght@400;700&family=Source+Serif+4:opsz,wght@60,400;60,600;60,700&display=swap">'

MAG = (255, 0, 255)
UI = "font-family:'Inter Tight','Inter',sans-serif;-webkit-font-smoothing:antialiased;"
CALL = 'M6.62 10.79c1.44 2.83 3.76 5.14 6.59 6.59l2.2-2.2c.27-.27.67-.36 1.02-.24 1.12.37 2.33.57 3.57.57.55 0 1 .45 1 1V20c0 .55-.45 1-1 1-9.39 0-17-7.61-17-17 0-.55.45-1 1-1h3.5c.55 0 1 .45 1 1 0 1.25.2 2.45.57 3.57.11.35.03.74-.25 1.02l-2.2 2.2z'
BUBBLE = 'M12 3C6.5 3 2 6.6 2 11c0 2.2 1.1 4.2 3 5.6-.2 1.3-.9 2.6-1.9 3.6 1.9-.2 3.7-.9 5.1-2 1.2.3 2.5.5 3.8.5 5.5 0 10-3.6 10-8s-4.5-8-10-8z'
ENVELOPE = 'M20 4H4c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V6c0-1.1-.9-2-2-2zm0 4-8 5-8-5V6l8 5 8-5v2z'
ALARM = 'M22 5.72l-4.6-3.86-1.29 1.53 4.6 3.86L22 5.72zM7.88 3.39L6.6 1.86 2 5.71l1.29 1.53 4.59-3.85zM12.5 8H11v6l4.75 2.85.75-1.23-4-2.37V8zM12 4c-4.97 0-9 4.03-9 9s4.02 9 9 9c4.97 0 9-4.03 9-9s-4.03-9-9-9zm0 16c-3.87 0-7-3.13-7-7s3.13-7 7-7 7 3.13 7 7-3.13 7-7 7z'
TORCH = 'M6 14l3 3v5h6v-5l3-3V9H6v5zm5-12h2v3h-2V2zM3.5 5.875L4.914 4.46l2.12 2.122L5.62 7.997 3.5 5.875zm13.46.71l2.123-2.12 1.414 1.414L18.375 8 16.96 6.586z'
CAMERA = 'M9 2L7.17 4H4c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V6c0-1.1-.9-2-2-2h-3.17L15 2H9zm3 15a5 5 0 110-10 5 5 0 010 10zm0-2a3 3 0 100-6 3 3 0 000 6z'
PERSON = 'M12 12a4.5 4.5 0 100-9 4.5 4.5 0 000 9zm0 2c-4 0-9 2-9 5.5V22h18v-2.5C21 16 16 14 12 14z'
FLAG = 'M14.4 6L14 4H5v17h2v-7h5.6l.4 2h7V6z'
TRASH = 'M6 19c0 1.1.9 2 2 2h8c1.1 0 2-.9 2-2V7H6v12zM19 4h-3.5l-1-1h-5l-1 1H5v2h14V4z'
FOLDER = 'M10 4H4c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V8c0-1.1-.9-2-2-2h-8l-2-2z'
REPLY = 'M10 9V5l-7 7 7 7v-4.1c5 0 8.5 1.6 11 5.1-1-5-4-10-11-11z'
EDIT = 'M3 17.25V21h3.75L17.81 9.94l-3.75-3.75L3 17.25zM20.71 7.04a1 1 0 000-1.41l-2.34-2.34a1 1 0 00-1.41 0l-1.83 1.83 3.75 3.75 1.83-1.83z'
CHEV = 'M15.4 4.4L14 3l-9 9 9 9 1.4-1.4L7.8 12z'


def svg(path, size, color, extra=''):
    return f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" style="display:block;flex:none;{extra}"><path fill="{color}" d="{path}"/></svg>'


def status(color='#fff', notch=False):
    bars = ''.join(f'<rect x="{x}" y="{y}" width="3.2" height="{h}" rx=".8"/>' for x, y, h in ((0, 8, 4), (5, 5.4, 6.6), (10, 2.8, 9.2), (15, 0, 12)))
    wifi = '<path d="M8.5 2.2c2.4 0 4.6.9 6.3 2.5.1.1.3.1.4 0l1.2-1.2c.1-.1.1-.3 0-.4C14.3 1 11.5-.1 8.5-.1S2.7 1 .6 3.1c-.1.1-.1.3 0 .4l1.2 1.2c.1.1.3.1.4 0C3.9 3.1 6.1 2.2 8.5 2.2z"/><path d="M8.5 6.1c1.3 0 2.5.5 3.5 1.3.1.1.3.1.4 0l1.2-1.2c.1-.1.1-.3 0-.4-1.4-1.3-3.2-2-5.1-2s-3.7.7-5.1 2c-.1.1-.1.3 0 .4l1.2 1.2c.1.1.3.1.4 0 1-.8 2.2-1.3 3.5-1.3z"/><path d="M11 9.1c.1-.1.1-.3 0-.4-.7-.6-1.6-.9-2.5-.9s-1.8.3-2.5.9c-.1.1-.1.3 0 .4l2.3 2.3c.1.1.3.1.4 0L11 9.1z"/>'
    return f'''<div style="position:absolute;left:0;right:0;top:0;height:50px;display:flex;align-items:center;justify-content:space-between;padding:12px 30px 0 34px;box-sizing:border-box;color:{color};{UI}"><div style="font-weight:600;font-size:17px;letter-spacing:-.2px">9:41</div>
<div style="display:flex;align-items:center;gap:6px"><svg width="18.2" height="12" viewBox="0 0 18.2 12" fill="{color}">{bars}</svg><svg width="17" height="12" viewBox="0 -.2 17 12" fill="{color}">{wifi}</svg><svg width="27" height="13" viewBox="0 0 27 13"><rect x=".5" y=".5" width="23" height="12" rx="3.6" fill="none" stroke="{color}" stroke-opacity=".45"/><rect x="2" y="2" width="20" height="9" rx="2.2" fill="{color}"/><path d="M25 4.4v4.2c.9-.3 1.5-1.1 1.5-2.1s-.6-1.8-1.5-2.1z" fill="{color}" fill-opacity=".5"/></svg></div></div>'''


def home_bar(color='#fff'):
    return f'<div style="position:absolute;left:50%;bottom:8px;width:136px;height:5px;margin-left:-68px;border-radius:3px;background:{color}"></div>'


def call_screen(who, sub='mobile'):
    def small(path, label):
        return f'<div style="display:flex;flex-direction:column;align-items:center;gap:7px;width:80px"><div style="width:50px;height:50px;border-radius:50%;background:rgba(255,255,255,.2);display:flex;align-items:center;justify-content:center">{svg(path, 25, "#fff")}</div><div style="font-size:13px;color:#fff;font-weight:400">{label}</div></div>'

    def big(color, label, rot):
        return f'<div style="display:flex;flex-direction:column;align-items:center;gap:7px;width:80px"><div style="width:76px;height:76px;border-radius:50%;background:{color};display:flex;align-items:center;justify-content:center">{svg(CALL, 38, "#fff", f"transform:rotate({rot}deg)")}</div><div style="font-size:14px;color:#fff;font-weight:400">{label}</div></div>'
    return f'''<div style="position:absolute;inset:0;background:radial-gradient(130% 62% at 28% 16%,#62718e 0%,#434f69 38%,#272e43 72%,#171b2a 100%);{UI}">{status()}
<div style="position:absolute;left:18px;right:18px;top:92px;text-align:center;color:#fff;font-size:46px;font-weight:400;line-height:52px;letter-spacing:-.6px">{e(who)}</div>
<div style="position:absolute;left:0;right:0;top:{150 if len(who) < 14 else 202}px;text-align:center;color:rgba(255,255,255,.72);font-size:19px;font-weight:400">{e(sub)}</div>
<div style="position:absolute;left:48px;right:48px;bottom:208px;display:flex;justify-content:space-between">{small(ALARM, 'Remind Me')}{small(BUBBLE, 'Message')}</div>
<div style="position:absolute;left:48px;right:48px;bottom:62px;display:flex;justify-content:space-between">{big('#ff3b30', 'Decline', 135)}{big('#34c759', 'Accept', 0)}</div>{home_bar()}</div>'''


APP = dict(phone=('#34c759', CALL, 'Phone'), msg=('#34c759', BUBBLE, 'Messages'), mail=('#1a8cff', ENVELOPE, 'Mail'))


def notif(app, title, body, when='now', big=False):
    color, path, _ = APP[app]
    s = 1.0
    return f'''<div style="background:rgba(245,246,250,.82);border-radius:22px;padding:13px 14px;display:flex;gap:11px;align-items:center;box-shadow:0 1px 2px rgba(0,0,0,.06)"><div style="width:40px;height:40px;border-radius:10px;background:{color};display:flex;align-items:center;justify-content:center;flex:none">{svg(path, 25, '#fff')}</div>
<div style="flex:1;min-width:0"><div style="display:flex;justify-content:space-between;gap:8px;font-size:15.5px;font-weight:600;color:#111;line-height:20px"><span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{e(title)}</span><span style="font-weight:400;font-size:13.5px;color:#55585f;flex:none">{e(when)}</span></div><div style="font-size:15.5px;font-weight:400;color:#111;line-height:20px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{e(body)}</div></div></div>'''


def lock_screen(items):
    rows = ''.join(notif(*it) for it in items)
    def corner(path, side):
        return f'<div style="position:absolute;{side}:34px;bottom:30px;width:50px;height:50px;border-radius:50%;background:rgba(40,44,70,.55);display:flex;align-items:center;justify-content:center">{svg(path, 24, "#fff")}</div>'
    return f'''<div style="position:absolute;inset:0;background:radial-gradient(110% 55% at 18% 8%,#4d6be6 0%,rgba(77,107,230,0) 62%),radial-gradient(90% 50% at 92% 30%,#a454d8 0%,rgba(164,84,216,0) 62%),radial-gradient(100% 45% at 40% 100%,#2a2f8f 0%,rgba(42,47,143,0) 70%),linear-gradient(180deg,#1c2352 0%,#241c5c 55%,#120f33 100%);{UI}">{status()}
<div style="position:absolute;left:0;right:0;top:66px;text-align:center;color:#fff;font-size:21px;font-weight:600">Tuesday, November 4</div>
<div style="position:absolute;left:0;right:0;top:88px;text-align:center;color:#fff;font-size:100px;line-height:112px;font-weight:600;letter-spacing:-2px">9:41</div>
<div style="position:absolute;left:12px;right:12px;top:232px;display:flex;flex-direction:column;gap:8px">{rows}</div>
{corner(TORCH, 'left')}{corner(CAMERA, 'right')}{home_bar()}</div>'''


def sms_screen(sender, text, link='strange-link.co/track'):
    return f'''<div style="position:absolute;inset:0;background:#fff;{UI}">{status('#000')}
<div style="position:absolute;left:0;right:0;top:50px;height:92px;background:#f6f6f7;border-bottom:1px solid #d9d9dc"><div style="position:absolute;left:10px;top:18px">{svg(CHEV, 32, '#0a7aff')}</div>
<div style="position:absolute;left:0;right:0;top:4px;display:flex;flex-direction:column;align-items:center;gap:3px"><div style="width:50px;height:50px;border-radius:50%;background:linear-gradient(180deg,#a8acb5,#8a8e98);display:flex;align-items:center;justify-content:center">{svg(PERSON, 34, '#fff')}</div><div style="font-size:13px;color:#111">{e(sender)}</div></div></div>
<div style="position:absolute;left:0;right:0;top:158px;text-align:center;font-size:13px;color:#8a8a8e"><b style="font-weight:600">Text Message</b><br>Today 9:41 AM</div>
<div style="position:absolute;left:14px;right:40px;top:212px;background:#e9e9eb;border-radius:22px;padding:13px 16px;font-size:24px;line-height:30px;color:#000">{e(text)}<br><span style="color:#0a7aff;text-decoration:underline">{e(link)}</span></div>
<div style="position:absolute;left:12px;right:12px;bottom:40px;display:flex;align-items:center;gap:10px"><div style="width:36px;height:36px;border-radius:50%;background:#e9e9eb;color:#555;font-size:26px;line-height:34px;text-align:center">+</div><div style="flex:1;height:38px;border:1px solid #c9c9cc;border-radius:19px;padding:0 14px;font-size:17px;line-height:36px;color:#a0a0a5">Text Message</div></div>{home_bar('#000')}</div>'''


def mail_screen(subject, sender, lines):
    body = ''.join(f'<p style="margin:0 0 14px">{e(x)}</p>' for x in lines)
    tool = ''.join(svg(p, 27, '#0a7aff') for p in (FLAG, FOLDER, TRASH, REPLY, EDIT))
    return f'''<div style="position:absolute;inset:0;background:#fff;{UI}">{status('#000')}
<div style="position:absolute;left:8px;right:16px;top:54px;height:44px;display:flex;align-items:center;gap:0;color:#0a7aff;font-size:19px">{svg(CHEV, 30, '#0a7aff')}<span>Inbox</span></div>
<div style="position:absolute;left:18px;right:18px;top:106px;display:flex;gap:11px;align-items:center;border-bottom:1px solid #e3e3e6;padding-bottom:13px"><div style="width:44px;height:44px;border-radius:50%;background:linear-gradient(180deg,#a8acb5,#8a8e98);color:#fff;font-size:21px;font-weight:600;text-align:center;line-height:44px;flex:none">{e(sender[0])}</div><div style="flex:1;min-width:0"><div style="display:flex;justify-content:space-between;font-size:18px;font-weight:600;color:#000"><span>{e(sender)}</span><span style="font-weight:400;font-size:15px;color:#8a8a8e">9:41 AM</span></div><div style="font-size:15px;color:#8a8a8e">To: you</div></div></div>
<div style="position:absolute;left:18px;right:18px;top:186px;font-size:32px;line-height:38px;font-weight:700;color:#000;letter-spacing:-.3px">{e(subject)}</div>
<div style="position:absolute;left:18px;right:18px;top:320px;font-size:22px;line-height:29px;color:#111">{body}</div>
<div style="position:absolute;left:0;right:0;bottom:0;height:78px;background:#f8f8f9;border-top:1px solid #dcdcdf;display:flex;justify-content:space-around;padding-top:10px;box-sizing:border-box">{tool}</div>{home_bar('#000')}</div>'''


def browser_screen(title, line):
    return f'''<div style="position:absolute;inset:0;background:#f5f6f8;{UI}">
<div style="position:absolute;left:0;right:0;top:0;height:92px;background:#e7e8ec;border-bottom:1px solid #cfd1d6">
<div style="position:absolute;left:20px;top:16px;display:flex;gap:9px"><span style="width:14px;height:14px;border-radius:50%;background:#ff5f57"></span><span style="width:14px;height:14px;border-radius:50%;background:#febc2e"></span><span style="width:14px;height:14px;border-radius:50%;background:#28c840"></span></div>
<div style="position:absolute;left:120px;right:120px;top:44px;height:36px;border-radius:9px;background:#fff;font-size:18px;line-height:36px;text-align:center;color:#444">account-security.example.com</div></div>
<div style="position:absolute;left:50%;top:128px;width:760px;margin-left:-380px;background:#fff;border-radius:18px;box-shadow:0 8px 30px rgba(0,0,0,.09);padding:36px 44px 40px;box-sizing:border-box;text-align:center">
<div style="width:72px;height:72px;border-radius:50%;background:#fde7e6;margin:0 auto 18px;display:flex;align-items:center;justify-content:center"><svg width="40" height="40" viewBox="0 0 24 24"><path fill="#d92d20" d="M12 2 1 21h22L12 2zm1 15h-2v2h2v-2zm0-7h-2v5h2v-5z"/></svg></div>
<div style="font-size:50px;line-height:58px;font-weight:700;color:#111;letter-spacing:-.6px">{e(title)}</div><div style="font-size:28px;line-height:38px;color:#444;margin-top:12px">{e(line)}</div>
<div style="display:flex;gap:16px;justify-content:center;margin-top:26px"><div style="height:60px;padding:0 28px;border:2px solid #c9ccd3;border-radius:12px;font-size:25px;line-height:56px;font-weight:600;color:#222">Yes, it was me</div><div style="height:60px;padding:0 28px;background:#1a66d6;border-radius:12px;font-size:25px;line-height:60px;font-weight:600;color:#fff">No, secure my account</div></div></div></div>'''


def quiz_screen(question, answers):
    """Первый экран нашего квиза: логотип, шаги, вопрос и ответы строками. answers: (значок, текст)."""
    rows = ''.join(f'<div style="display:flex;align-items:center;gap:12px;min-height:58px;padding:9px 14px;box-sizing:border-box;background:#fff;border:1px solid #d6dbe2;border-radius:12px;box-shadow:0 1px 2px rgba(16,24,40,.06);font-size:17px;line-height:21px;font-weight:500;color:#101828"><span style="font-size:22px;line-height:1;flex:none">{e(mark)}</span><span>{e(text)}</span></div>' for mark, text in answers)
    seg = ''.join(f'<div style="flex:1;height:6px;border-radius:3px;background:{color}"></div>' for color in ('#1f5ae0', '#e4e7ec', '#e4e7ec', '#e4e7ec'))
    shield = '<svg width="17" height="20" viewBox="0 0 24 28" style="display:block"><path fill="#1f5ae0" d="M12 0 24 4v10c0 7-5 11-12 14C5 25 0 21 0 14V4z"/></svg>'
    return f'''<div style="position:absolute;inset:0;background:#f7f8fa;{UI}">{status('#000')}
<div style="position:absolute;left:0;right:0;top:50px;height:48px;display:flex;align-items:center;justify-content:center;gap:7px;border-bottom:1px solid #e4e7ec;background:#fbfcfd;font-size:19px;font-weight:700;color:#101828;letter-spacing:-.3px">{shield}PersProtect</div>
<div style="position:absolute;left:16px;right:16px;top:112px;display:flex;gap:6px">{seg}</div>
<div style="position:absolute;left:16px;right:16px;top:136px;font-size:27px;line-height:32px;font-weight:700;color:#101828;letter-spacing:-.4px;text-wrap:balance">{e(question)}</div>
<div style="position:absolute;left:16px;right:16px;top:214px;display:flex;flex-direction:column;gap:9px">{rows}</div>{home_bar('#000')}</div>'''


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def render_page(name, html_, lw, lh, scale=3):
    """Экран в логических точках устройства и в тройном размере: буквы остаются чёткими."""
    w, h = int(lw * scale), int(lh * scale)
    body = f'{FONT_LINK}<div style="position:absolute;left:0;top:0;width:{lw}px;height:{lh}px;transform:scale({scale});transform-origin:0 0;overflow:hidden">{html_}</div>'
    return Image.open(kit.shot(name, body, w, h, 'html,body{background:#000;position:relative}')).convert('RGB')


def quad_of(frame):
    """Углы экрана по снимку в полном размере: на уменьшенной копии наклон получался грубее."""
    strict = kit.key_mask(frame, MAG)
    pts, comp, sx = kit.component(strict)
    region = comp.resize(strict.size, Image.NEAREST).filter(ImageFilter.MaxFilter(9))
    mask = ImageChops.darker(strict, region)
    W, H = mask.size
    edge = []
    for y in range(H):
        box = mask.crop((0, y, W, y + 1)).getbbox()
        if box:
            edge += [(box[0], y), (box[2] - 1, y)]
    for x in range(W):
        box = mask.crop((x, 0, x + 1, H)).getbbox()
        if box:
            edge += [(x, box[1]), (x, box[3] - 1)]
    return kit.quad_of(edge, 1), comp


def fill_image(frame, page, q, comp=None, glare=True):
    """Вклейка готового изображения экрана: перспектива по углам панели, край по самой форме чистого цвета."""
    frame = frame.convert('RGB')
    W, H = frame.size
    tw = (dist(q[0], q[1]) + dist(q[3], q[2])) / 2
    th = (dist(q[0], q[3]) + dist(q[1], q[2])) / 2
    S = 2
    big = frame.resize((W * S, H * S), Image.LANCZOS)
    q2 = [(x * S, y * S) for x, y in q]
    pg = page.convert('RGB').resize((max(2, int(tw * S * 1.06)), max(2, int(th * S * 1.06))), Image.LANCZOS)
    warped = pg.transform(big.size, Image.PERSPECTIVE, kit.persp(pg.size, q2), Image.BICUBIC, fillcolor=pg.getpixel((4, 4)))
    r, g, b = big.split()
    m = ImageChops.subtract(ImageChops.darker(r, b), g)
    if comp is not None:
        m = ImageChops.darker(m, comp.resize(big.size, Image.NEAREST).filter(ImageFilter.MaxFilter(41)))
    alpha = m.point(lambda v: 0 if v < 60 else 255 if v > 170 else int((v - 60) * 255 / 110))
    # остатки чистого цвета на крае становятся тёмным стеклом, не розовой каймой;
    # отблеск экрана на столе и перилах рядом тоже убирается, обычные сиреневые и розовые предметы не трогаются
    full = ImageChops.subtract(ImageChops.darker(r, b), g).point(lambda v: 0 if v < 34 else 255 if v > 64 else int((v - 34) * 255 / 30))
    rest = ImageChops.subtract(ImageChops.darker(r, b), g)
    near = Image.new('L', big.size, 0)
    box = alpha.getbbox()
    if box:
        pad = int(.1 * H * S)
        near.paste(255, (max(0, box[0] - pad), max(0, box[1] - pad), box[2] + pad, box[3] + pad))
    glow = ImageChops.lighter(m, ImageChops.multiply(ImageChops.multiply(rest, full), near))
    big = Image.merge('RGB', (ImageChops.subtract(r, glow), g, ImageChops.subtract(b, glow)))
    if glare:
        grad = Image.linear_gradient('L').rotate(28, expand=True).resize(big.size).point(lambda v: int(max(0, 150 - v) * .12))
        warped = Image.composite(Image.new('RGB', big.size, (255, 255, 255)), warped, grad)
        warped = Image.blend(warped, Image.new('RGB', big.size, (24, 24, 30)), .035)
    big.paste(warped, (0, 0), alpha)
    return big.resize((W, H), Image.LANCZOS)


def fill(frame, name, html_fn, lw=390, q=None, glare=True, scale=3):
    """Экран устройства или лист бумаги на панели чистого цвета."""
    frame = frame.convert('RGB')
    q0, comp = quad_of(frame)
    q = q or q0
    tw = (dist(q[0], q[1]) + dist(q[3], q[2])) / 2
    th = (dist(q[0], q[3]) + dist(q[1], q[2])) / 2
    page = render_page(name, html_fn(), lw, round(lw * th / tw), scale)
    return fill_image(frame, page, q, comp, glare)
