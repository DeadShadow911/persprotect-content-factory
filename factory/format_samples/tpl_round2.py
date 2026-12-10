"""Второй круг по сверке с образцом: правки шаблонов и размножение на направления. Кот, коллаж и щит одни на все варианты."""
import pathlib as _p
FS_ROOT = _p.Path(__file__).resolve().parent
import json, re, sys
from pathlib import Path
S = Path(str(FS_ROOT))
sys.path.insert(0, str(S))
sys.path.insert(0, str(FS_ROOT))
sys.path.insert(0, str(FS_ROOT.parent))
import tpl as T
import bridges as BR
from outputs import copy_policy
BASE3 = Path(str(FS_ROOT / 'gen/out/BS-20261103-03/img'))
pale = list(BASE3.glob('*.png')) if BASE3.exists() else []
if pale:
    T.PHONE = pale[0]
T.FONT = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Source+Serif+4:opsz,wght@60,700;60,800&family=Barlow+Condensed:wght@700;800&family=Archivo+Narrow:wght@700&family=Archivo+Black&family=Anton&display=swap">'

def curly(s):
    return s.replace("'", '’')

_o = T.ollie
def ollie(*a):
    return _o(*a).replace('p{font-size:33px;line-height:53px;letter-spacing:-.6px;margin:0 0 15px}', 'p{font-size:36px;line-height:58px;letter-spacing:-.7px;margin:0 0 16px}').replace('li{font-size:33px;line-height:53px;letter-spacing:-.6px}', 'li{font-size:36px;line-height:58px;letter-spacing:-.7px}').replace('font:500 88px/92px', 'font:600 90px/92px')
_b = T.billo
def billo(h, c):
    return _b(curly(h), curly(c)).replace('(b+300)', '(b+470)').replace('font:700 108px/118px', 'font:800 108px/118px')
_h = T.hollow
def hollow(*a):
    p = _h(*a)
    p = p.replace('left:400px;top:170px;width:980px', 'left:330px;top:250px;width:860px').replace('.t{position:absolute;left:44px;top:390px;width:700px}', '.t{position:absolute;left:44px;top:440px;width:530px}')
    p = p.replace('font:800 150px/140px "Archivo Narrow","Arial Narrow",Arial,sans-serif', 'font:400 136px/136px "Archivo Black",Arial,sans-serif').replace('font:700 94px/98px', 'font:700 84px/90px').replace('left:236px;top:1420px', 'left:60px;top:1480px')
    return p
def armra(l1, l2, cta):
    p = T.armra(l1, l2, cta)
    p = p.replace('font:800 190px/176px "Barlow Condensed",Impact,sans-serif;letter-spacing:-1px', 'font:400 190px/206px Anton,Impact,sans-serif;letter-spacing:1px;white-space:nowrap')
    p += '<script>document.fonts.ready.then(()=>{const x=document.querySelector(".x");for(const d of x.children){let s=190;d.style.fontSize=s+"px";d.style.display="inline-block";while(d.offsetWidth>880&&s>80){s-=4;d.style.fontSize=s+"px";}}});</script>'
    return p
def fiverr(h, c):
    return T.fiverr(curly(h), c)

CTA = ['Free email check with PersProtect', 'Run a free email check with PersProtect', 'Start with a free email check from PersProtect', 'Take the free email check with PersProtect', 'Find out if your email leaked. Free with PersProtect', 'Did your email leak? PersProtect checks it free']
DIR = ['SP', 'SC', 'LK', 'DB', 'FS', 'ID']
ANG = dict(cat=['SP.a2', 'SC.a1', 'LK.a1', 'DB.a2', 'FS.a1', 'ID.a1'], billo=['SP.a2', 'SC.a2', 'LK.a2', 'DB.a1', 'FS.a1', 'ID.a1'], bb=['SP.a1', 'SC.a1', 'LK.a1', 'DB.a2', 'FS.a2', 'ID.a1'])
CAT = ['Me, when the same unknown caller rings again during dinner', 'Me, when a stranger on the phone already knows my full name', 'Me, realizing I still use the same password everywhere', 'Me, after searching my own name and finding my home address', 'Me, looking at a store with great prices and no real address', 'Me, looking at a credit card I never opened']
BIL = ["I can't wait for my next spam call.", 'I love getting fake texts about my package.', 'One password for every account feels so safe.', "Let's put my home address on the internet.", 'A store I found in a random ad feels so legit.', "I'd love a stranger to open a card in my name."]
BB = [('Why so many', 'spam calls?'), ('How do they', 'know your name?'), ('Has your password', 'leaked yet?'), ('Have you searched', 'your name yet?'), ('Was that link', 'real?'), ('Did you open', 'that account?')]
LET = [
 dict(d='DB', a='DB.a4', p=["At PersProtect, we set out to get people's details off the sites that sell them. It has recently come to our attention that this may be inconvenient for those sites.", 'After our removal requests, many of those sites may notice:'], b=['A listing they have to take down', 'More paperwork than they planned', 'One less address to sell', 'Another check every 30 days'], t=['We understand this can be confusing for them. Some expected your home address to stay online forever.', 'While it was never our intention to ruin their business model, we accept full responsibility.', 'We sincerely apologize for checking again in 30 days.'], c='Start with a free email check.'),
 dict(d='SP', a='SP.a1', p=["At PersProtect, we set out to go after the sites that sell phone numbers. It has recently come to our attention that this may be inconvenient for the people buying them.", 'After our removal requests, many of those sites may notice:'], b=['A number they have to take down', 'Fewer details to sell', 'More forms than they planned', 'Another check every 30 days'], t=['We understand this can be confusing for them. Some expected your number to stay on their lists forever.', 'While it was never our intention to interrupt their calling schedule, we accept full responsibility.', 'We sincerely apologize for any missed calls.'], c='Run a free email check.'),
 dict(d='LK', a='LK.a6', p=["At PersProtect, we set out to show people where their email turned up. It has recently come to our attention that this may be inconvenient for scammers.", 'After checking their email, many people may notice:'], b=['An old leak they never heard about', 'A password worth changing', 'Less reason to trust that caller', 'Fewer easy openings'], t=['We understand this can be confusing for scammers. Some expected your old password to keep working forever.', 'While it was never our intention to ruin their day, we accept full responsibility.', 'We sincerely apologize for spoiling the surprise.'], c='Take the free email check.'),
 dict(d='SC', a='SC.a1', p=["At PersProtect, we set out to find where people's details turned up. It has recently come to our attention that this may be inconvenient for scam callers.", 'After a look at their email, many people may start to notice:'], b=['How that caller knew their name', 'Which old account leaked', 'A bank that never calls like that', 'A reason to hang up'], t=['We understand this can be confusing for callers. Some expected you to stay on the line for years.', 'While it was never our intention to shorten their calls, we accept full responsibility.', 'We sincerely apologize for the dial tone.'], c='Run a free email check.'),
 dict(d='FS', a='FS.a2', p=["At PersProtect, we set out to help people spot fake links. It has recently come to our attention that this may be inconvenient for fake stores.", 'After our app flags a link, many people may notice:'], b=['A web address that looks wrong', 'A store with no real address', 'A delivery they never ordered', 'A login page worth closing'], t=['We understand this can be confusing for those sites. Some expected you to tap first and think later.', 'While it was never our intention to lower their sales, we accept full responsibility.', 'We sincerely apologize for the empty checkout.'], c='Get the free email check.'),
 dict(d='ID', a='ID.a2', p=["At PersProtect, we set out to watch for leaks so people can look early. It has recently come to our attention that this may be inconvenient for identity thieves.", 'After we re-check an email, many people may notice:'], b=['A leak they never heard about', 'An old login worth changing', 'A strange account to look into', 'Another check every 30 days'], t=['We understand this can be confusing for thieves. Some expected nobody to look for years.', 'While it was never our intention to spoil their plans, we accept full responsibility.', 'We sincerely apologize for looking.'], c='Start with a free email check.'),
]
def lint(h, s, c):
    r = copy_policy(dict(copy=dict(hook=h, sub=s, cta=c, labels=[]), hook=h, angle='leaks', persona=None))
    if r:
        print('ЗАМЕЧАНИЕ', r, h, '|', s, '|', c)
out = []
for i, d in enumerate(DIR):
    lint(CAT[i], '', CTA[i]); lint(BIL[i], '', CTA[i]); lint(' '.join(BB[i]), '', 'FREE EMAIL CHECK')
    out.append(dict(c='cat', id=f'cat_{d}', d=d, a=ANG['cat'][i], f=T.render(f'cat_{d}', fiverr(CAT[i], BR.cta('cat', d)))))
    out.append(dict(c='billo', id=f'billo_{d}', d=d, a=ANG['billo'][i], f=T.render(f'billo_{d}', billo(BIL[i], BR.cta('billo', d)))))
    out.append(dict(c='bb', id=f'bb_{d}', d=d, a=ANG['bb'][i], f=T.render(f'bb_{d}', armra(BB[i][0], BB[i][1], BR.short('bb', d)))))
for l in LET:
    lint('OFFICIAL APOLOGY STATEMENT', ' '.join(l['p'] + l['b'] + l['t']), l['c'])
    out.append(dict(c='ollie', id=f'ollie_{l["d"]}', d=l['d'], a=l['a'], f=T.render(f'ollie_{l["d"]}', ollie(['OFFICIAL', 'APOLOGY STATEMENT'], l['p'], l['b'], l['t'], BR.short('ollie', l['d']).capitalize() + '.'))))
lint('STOP BLOCKING NUMBERS ONE BY ONE.', 'NEW NUMBERS KEEP CALLING. SITES MAY KEEP SELLING YOURS.', 'FREE EMAIL CHECK')
out.append(dict(c='hollow', id='hollow_SP', d='SP', a='SP.a7', f=T.render('hollow_SP', hollow('STOP', 'BLOCKING NUMBERS ONE BY ONE.', 'NEW NUMBERS KEEP CALLING. SITES MAY KEEP SELLING YOURS.', ('30 DAY', 'MONEYBACK GUARANTEE'), 'FREE EMAIL CHECK'))))
json.dump([dict(x, f=str(x['f'])) for x in out], open(S / 'tpl_items.json', 'w', encoding='utf-8'), ensure_ascii=False)
R = S / 'rn_ref'
pick = {x['id']: x['f'] for x in out}
T.pair('q1.jpg', [(R / 'full_FC02.png', pick['cat_SC'], 'cat'), (R / 'full_FC03.png', pick['billo_DB'], 'billo')])
T.pair('q2.jpg', [(R / 'full_FC04.png', pick['ollie_DB'], 'ollie'), (R / 'armra_wild.png', pick['bb_LK'], 'armra')])
T.pair('q3.jpg', [(R / 'full_FC11.png', pick['hollow_SP'], 'hollow')])
W = 300
from PIL import Image
fs = [x['f'] for x in out if x['c'] in ('cat', 'bb')]
im = Image.new('RGB', (W * 6, 534 * 2), 'white')
for i, f in enumerate(fs[:12]):
    im.paste(Image.open(f).convert('RGB').resize((W - 4, 530)), ((i // 2 * 1) * W + 2, (i % 2) * 534 + 2))
im.save(S / 'q4.jpg', quality=88)
print(len(out))
