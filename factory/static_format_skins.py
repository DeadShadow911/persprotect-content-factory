"""Family skins for static formats: text-free interface chrome around the approved copy (Claude, 09.10.2026).

Wave 41 shipped one generic card for every format. A skin turns the same approved strings into the format's real
interface: quiz options, chat bubbles, scan-result rows, a search screen, a note, a post, a browser frame.
Rules: the chrome contains no words, digits or letter-like glyphs (exact OCR counts every token on the frame);
each body line stays one element in reading order; nothing here adds, drops or rewrites copy.
"""
import html

# Inline SVG icons: simple geometry only, no glyphs. `currentColor` follows the skin.
ICON = dict(
    search='<svg viewBox="0 0 24 24" class="ic"><circle cx="10.5" cy="10.5" r="7" fill="currentColor"/><path d="M15.5 15.5 21 21" stroke="currentColor" stroke-width="2.6" stroke-linecap="round"/></svg>',
    shield='<svg viewBox="0 0 24 24" class="ic"><path d="M12 2.5 20 5.5v6c0 5-3.4 8.7-8 10-4.6-1.3-8-5-8-10v-6z" fill="currentColor"/><path d="m8.2 12.2 2.6 2.6 5-5.2" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    back='<svg viewBox="0 0 24 24" class="ic"><path d="M15 4 7 12l8 8" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    heart='<svg viewBox="0 0 24 24" class="ic"><path d="M12 20.5S3.5 15 3.5 9.2A4.4 4.4 0 0 1 12 6.8a4.4 4.4 0 0 1 8.5 2.4C20.5 15 12 20.5 12 20.5z" fill="none" stroke="currentColor" stroke-width="2.2"/></svg>',
    bubble='<svg viewBox="0 0 24 24" class="ic"><path d="M4 5.5h16v10H10l-4.5 4v-4H4z" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round"/></svg>',
    share='<svg viewBox="0 0 24 24" class="ic"><path d="M4 12.5 20 4l-5 16-3.5-6.5z" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round"/></svg>',
    check='<svg viewBox="0 0 24 24" class="ic"><path d="m5 12.5 4.5 4.5L19 7.5" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    cross='<svg viewBox="0 0 24 24" class="ic"><path d="M6.5 6.5 17.5 17.5M17.5 6.5 6.5 17.5" stroke="currentColor" stroke-width="3" stroke-linecap="round"/></svg>',
    alert='<svg viewBox="0 0 24 24" class="ic"><circle cx="12" cy="12" r="9.5" fill="currentColor"/><rect x="10.8" y="6.5" width="2.4" height="7.5" rx="1.2" fill="#fff"/><circle cx="12" cy="17" r="1.4" fill="#fff"/></svg>',
)

# family -> skin name. Families without an entry keep the wave-41 card (photo formats look right with their plate).
FAMILY = dict(quiz='quiz', search='search', note='note', report='scan', dossier='scan', chat='chat', sms='sms',
              assistant_chat='assistant', checklist='checklist', comparison='compare', process='steps', diagram='steps',
              app_phone='app', social='post', funnel_frame='browser', headline='headline', rating='scan', badge='scan')

# The rows must already exist in the approved bank; chrome never supplies copy.
STRUCTURED_SKINS = {'quiz','scan','chat','sms','assistant','checklist','compare','steps'}

# Local styles are real CSS, applied AFTER the skin. They preserve row structure,
# text geometry and the skin's explicit foreground/background pairs.
LOCAL_STYLE_CSS = {
    'paper_cut': '.text{box-shadow:12px 14px 0 #8c8066;border:5px solid #c5b89c}',
    'line_sketch': '.text{border:4px solid #20242a;box-shadow:6px 6px 0 #20242a}',
    'duotone': 'body{background:#12384a}.text{background:#bfe1dc;color:#12384a}',
    'engraving': 'body{background:repeating-linear-gradient(45deg,#e1dac8,#e1dac8 3px,#f7f1e7 4px)}',
    'pop_collage': 'body{background:#efd657;background-image:radial-gradient(#0e2436 1px,transparent 2px);background-size:12px 12px}',
    'sepia_print': '.text{background:#f2e4c7;color:#49341e;border:4px double #7b623f;border-radius:0}',
}


def local_styles(row):
    # Device and bubble skins keep their defining border and rounded frame.
    if skin_of(row) in ('app','chat','sms'):
        return ('paper_cut','duotone','engraving','pop_collage')
    return tuple(LOCAL_STYLE_CSS)


def style_css(row, style):
    if row['plate']['required']:return ''
    rules=LOCAL_STYLE_CSS.get(style,'') if style in local_styles(row) else ''
    # Higher specificity than layout/family/skin; only the selected style ships.
    return rules.replace('body{','body[data-render]{').replace('.text{','body[data-render] .text{').replace('.wordmark{','body[data-render] .wordmark{')

CSS = r'''
.ic{width:1em;height:1em;flex:none;display:block}
.skin-bar,.skin-row,.skin-foot{display:flex;align-items:center;gap:.5em;flex-shrink:0}
.sk{background:currentColor;opacity:.16;border-radius:99px;height:.42em}
.dot{width:.62em;height:.62em;border-radius:50%;flex:none}
.role.body{display:flex;flex-direction:column;gap:.42em}
/* resets at layout specificity so each skin rule below still wins */
:where([class^=skin-]) .text{color:#16181b;text-align:left;transform:none}
:where([class^=skin-]) .role.body{background:none;border:0;padding:0;columns:auto;border-radius:0}
.ln{display:block}
/* quiz: progress segments, question, option rows with radio */
.skin-quiz .text{background:#fff;color:#16181b;border-radius:34px;box-shadow:0 24px 70px #0b2a3a33;padding:5% 5.5%;gap:.7em}
.skin-quiz .skin-bar{gap:.28em}.skin-quiz .seg{flex:1;height:.3em;border-radius:9px;background:#d9e4ea}.skin-quiz .seg.on{background:var(--accent)}
.skin-quiz .body{font-size:.6em}
.skin-quiz .ln{border:3px solid #d5e0e6;border-radius:22px;padding:.62em .8em .62em 2.3em;position:relative;background:#f8fbfc}
.skin-quiz .ln::before{content:"";position:absolute;left:.75em;top:50%;width:.95em;height:.95em;margin-top:-.475em;border-radius:50%;background:#d3dee4}
.skin-quiz .ln:first-child{border-color:var(--accent);background:#e8f6fa}.skin-quiz .ln:first-child::before{background:var(--accent) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath d='m5 12.5 4.5 4.5L19 7.5' fill='none' stroke='white' stroke-width='3.4' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E") center/70% no-repeat}
/* search: search field, result rows, removal progress */
.skin-search .text{background:#fff;color:#16181b;border-radius:30px;box-shadow:0 22px 60px #0b2a3a30;padding:4.5% 5%;gap:.75em}
.skin-search .field{border:3px solid #cfdbe2;border-radius:99px;padding:.32em .6em;font-size:.62em;color:#5d6f79;display:flex;align-items:center;gap:.55em}
.skin-search .field .sk{flex:1;opacity:.25}.skin-search .caret{width:3px;height:1.1em;background:var(--accent)}
.skin-search .body{font-size:.56em}
.skin-search .ln{padding:.55em .75em;background:#f6f9fa;border-radius:14px;border-left:.32em solid #f0b4a6}
.skin-search .ln:nth-child(2n){border-left-color:#f2d28f}
.skin-search .progress{height:.36em;border-radius:99px;background:#e3ebef;overflow:hidden;flex-shrink:0}.skin-search .progress i{display:block;height:100%;width:64%;background:var(--accent);border-radius:99px}
/* note: phone notes sheet */
.skin-note .text{background:#fffdf5;border-radius:30px;box-shadow:0 22px 60px #3a2f0b2e;padding:4% 6% 5%;gap:.6em;color:#262217}
.skin-note .skin-bar{color:#d49a12;font-size:.62em;justify-content:space-between}.skin-note .skin-bar span{display:flex;gap:.7em}
.skin-note .body{font-size:.6em;line-height:1.5}
.skin-note .ln{padding-left:1.25em;position:relative}.skin-note .ln::before{content:"";position:absolute;left:.15em;top:.5em;width:.5em;height:.5em;border-radius:50%;background:#d49a12}
/* scan result / report */
.skin-scan .text{background:#fff;color:#16181b;border-radius:28px;box-shadow:0 22px 60px #0b2a3a33;padding:0 0 4%;gap:.7em;overflow:hidden}
.skin-scan .head{display:flex;align-items:center;gap:.5em;background:#0f2f40;color:#7fd3ea;padding:.55em .8em;font-size:.8em;flex-shrink:0}
.skin-scan .head .sk{background:#fff;opacity:.35;width:6em}.skin-scan .hook{padding:0 6%}
.skin-scan .meter{margin:0 6%;height:.42em;border-radius:99px;background:linear-gradient(90deg,#e0534a 0 38%,#f2b33d 38% 66%,#dfe7eb 66%);flex-shrink:0}
.skin-scan .body{font-size:.56em;padding:0 6%}
.skin-scan .ln{padding:.5em .6em .5em 1.9em;position:relative;background:#fbf3f2;border-radius:14px}
.skin-scan .ln::before{content:"";position:absolute;left:.75em;top:50%;width:.5em;height:.5em;margin-top:-.25em;border-radius:50%;background:#e0534a}
.skin-scan .ln:nth-child(2n){background:#fdf7ea}.skin-scan .ln:nth-child(2n)::before{background:#f2b33d}
/* chat / sms */
.skin-chat .text{background:#eef3f6;color:#16181b;border-radius:34px;box-shadow:0 24px 70px #0b2a3a33;padding:0 0 5%;gap:.6em;overflow:hidden}
.skin-chat .head{display:flex;align-items:center;gap:.55em;background:#fff;padding:.5em .8em;font-size:.72em;color:#2d8fb0;flex-shrink:0;border-bottom:2px solid #e2e9ee}
.skin-chat .avatar{width:1.5em;height:1.5em;border-radius:50%;background:linear-gradient(135deg,#9bc9d8,#4e8aa3);flex:none}
.skin-chat .head .sk{width:5em;background:#16181b;opacity:.3}
.skin-chat .hook{align-self:flex-start;max-width:86%;margin:0 0 0 5%;background:#fff;border-radius:.6em .6em .6em .12em;padding:.3em .45em;font-size:.82em;box-shadow:0 2px 0 #0000000d}
.skin-chat .body{font-size:.58em;align-self:flex-end;max-width:86%;margin-right:5%}
.skin-chat .ln{background:#0e93b8;color:#071c24;border-radius:1em 1em .2em 1em;padding:.5em .75em}
.skin-chat .typing{display:flex;gap:.25em;margin-left:5%;background:#fff;border-radius:99px;padding:.35em .55em;align-self:flex-start;flex-shrink:0}.skin-chat .typing i{width:.32em;height:.32em;border-radius:50%;background:#9fb0b9}
/* sms: text-message thread, centered contact, grey incoming / green outgoing */
.skin-sms .text{background:#fff;color:#16181b;border-radius:34px;box-shadow:0 24px 70px #0b2a3a33;padding:4% 0 5%;gap:.6em}
.skin-sms .head{display:flex;flex-direction:column;align-items:center;gap:.25em;font-size:.72em;flex-shrink:0}
.skin-sms .avatar{width:1.9em;height:1.9em;border-radius:50%;background:linear-gradient(135deg,#c7ccd1,#8e969d)}.skin-sms .head .sk{width:3.5em;background:#16181b;opacity:.25}
.skin-sms .hook{align-self:flex-start;max-width:84%;margin-left:5%;background:#e9ebee;border-radius:.6em .6em .6em .14em;padding:.3em .45em;font-size:.8em}
.skin-sms .body{font-size:.58em;align-self:flex-end;max-width:84%;margin-right:5%}
.skin-sms .ln{background:#2fb35a;color:#102719;border-radius:1em 1em .2em 1em;padding:.5em .75em}
/* assistant: an AI-assistant answer card */
.skin-assistant .text{background:#fbfaf7;color:#16181b;border-radius:30px;border:2px solid #e3dfd5;box-shadow:0 22px 60px #2a240b26;padding:5% 6%;gap:.7em}
.skin-assistant .hook{background:#ece8de;border-radius:.5em;padding:.3em .45em;align-self:flex-end;max-width:90%;font-size:.8em}
.skin-assistant .skin-row{font-size:.7em;color:#c46a2e}.skin-assistant .spark{width:1.1em;height:1.1em;background:conic-gradient(from 0deg,#c46a2e,#e9a26b,#c46a2e);clip-path:polygon(50% 0,62% 38%,100% 50%,62% 62%,50% 100%,38% 62%,0 50%,38% 38%)}
.skin-assistant .body{font-size:.58em;line-height:1.45}
/* checklist */
.skin-checklist .text{background:#fff;color:#16181b;border-radius:30px;box-shadow:0 22px 60px #0b2a3a30;padding:5% 6%;gap:.8em}
.skin-checklist .body{font-size:.6em;gap:.55em}
.skin-checklist .ln{padding-left:1.9em;position:relative}
.skin-checklist .ln::before{content:"";position:absolute;left:0;top:.1em;width:1.25em;height:1.25em;border-radius:8px;background:var(--accent) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath d='m5 12.5 4.5 4.5L19 7.5' fill='none' stroke='white' stroke-width='3.2' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E") center/80% no-repeat}
/* compare: crossed vs checked rows */
.skin-compare .text{background:#fff;color:#16181b;border-radius:28px;box-shadow:0 22px 60px #0b2a3a30;padding:5% 5.5%;gap:.8em}
.skin-compare .body{font-size:.58em;gap:.5em}
.skin-compare .ln{padding:.55em .7em .55em 2.1em;position:relative;border-radius:16px;background:#fbefee;color:#5e3431}
.skin-compare .ln::before{content:"";position:absolute;left:.6em;top:50%;width:1em;height:1em;margin-top:-.5em;border-radius:7px;background:#d9534a url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath d='M7 7l10 10M17 7 7 17' stroke='white' stroke-width='3.4' stroke-linecap='round'/%3E%3C/svg%3E") center/72% no-repeat}
.skin-compare .ln:last-child{background:#e6f6f1;color:#173f35}.skin-compare .ln:last-child::before{background:#1e9b78 url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath d='m5 12.5 4.5 4.5L19 7.5' fill='none' stroke='white' stroke-width='3.4' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E") center/72% no-repeat}
/* steps: connected step dots */
.skin-steps .text{color:#16181b;background:#fff;border-radius:28px;box-shadow:0 22px 60px #0b2a3a30;padding:5% 6%;gap:.8em}
.skin-steps .body{font-size:.6em;gap:.9em;position:relative}
.skin-steps .ln{padding-left:2em;position:relative}
.skin-steps .ln::before{content:"";position:absolute;left:.3em;top:.35em;width:.55em;height:.55em;border-radius:50%;background:var(--accent)}
.skin-steps .ln:not(:last-child)::after{content:"";position:absolute;left:.495em;top:1.1em;bottom:-.95em;width:.16em;background:var(--accent);opacity:.45}
.skin-steps .ln:last-child::before{background:#1e9b78}
/* app / device: phone frame with status bar and home indicator */
.skin-app .text,.skin-device .text{border:16px solid #15191c;border-radius:56px;background:#fff;color:#16181b;box-shadow:12px 20px 50px #0005;padding:9% 6% 12%;gap:.75em}
.skin-app .notch,.skin-device .notch{position:absolute;left:50%;top:.35em;width:28%;height:.55em;margin-left:-14%;background:#15191c;border-radius:99px}
.skin-app .home,.skin-device .home{position:absolute;left:50%;bottom:.4em;width:30%;height:.18em;margin-left:-15%;background:#15191c;border-radius:99px;opacity:.75}
.skin-app .tile-row{display:flex;gap:.45em;flex-shrink:0}.skin-app .tile-row i{flex:1;height:2.1em;border-radius:18px;background:linear-gradient(135deg,#e2f3f8,#c4e4ee)}
.skin-app .body{font-size:.56em}.skin-app .ln{background:#f1f6f8;border-radius:16px;padding:.55em .7em}
.skin-device .body{font-size:.56em}
/* post: social card with avatar, image, reactions */
.skin-post .text{background:#fff;color:#16181b;border-radius:26px;box-shadow:0 22px 60px #0b2a3a30;padding:4% 5%;gap:.6em}
.skin-post .head{display:flex;align-items:center;gap:.5em;font-size:.7em;flex-shrink:0}.skin-post .avatar{width:1.6em;height:1.6em;border-radius:50%;background:linear-gradient(135deg,#f4c27a,#d9724b)}
.skin-post .head .sk{width:6em;background:#16181b;opacity:.3}
.skin-post .body{font-size:.56em}
.skin-post .skin-foot{font-size:.7em;color:#5e6e78;gap:1.1em;padding-top:.3em;border-top:2px solid #e7edf0}
/* browser frame */
.skin-browser .text{background:#fff;color:#16181b;border-radius:22px;border:2px solid #d4dde3;box-shadow:0 22px 60px #0b2a3a30;padding:0 0 5%;gap:.7em;overflow:hidden}
.skin-browser .chrome{display:flex;align-items:center;gap:.35em;background:#eef2f5;padding:.45em .7em;font-size:.62em;flex-shrink:0}.skin-browser .chrome .dot{width:.6em;height:.6em}
.skin-browser .url{flex:1;height:1.2em;border-radius:99px;background:#fff;margin-left:.6em;display:flex;align-items:center;padding:0 .5em;color:#2b9c6c}
.skin-browser .hook,.skin-browser .body{padding:0 6%}.skin-browser .body{font-size:.56em}
/* headline: typographic poster */
.skin-headline .text{background:transparent;box-shadow:none;border:0;padding:0;gap:.6em;color:#101418}
.skin-headline .hook{font-size:1.18em;line-height:1.02;letter-spacing:-.02em}
.skin-headline .rule{width:22%;height:.14em;background:var(--accent);flex-shrink:0}
.skin-headline .body{font-size:.5em;opacity:.85}
'''


def _bar(n=4, on=2):
    return '<div class="skin-bar">' + ''.join(f'<i class="seg{" on" if i < on else ""}"></i>' for i in range(n)) + '</div>'


def lines_html(lines):
    """Each body string is one element, in order; text itself is escaped and unchanged."""
    return ''.join(f'<span class="ln">{html.escape(x)}</span>' for x in lines)


def chrome(skin):
    """(before_hook, between_hook_and_body, after_body) text-free markup for a skin."""
    i = ICON
    if skin == 'quiz': return _bar(), '', ''
    if skin == 'search': return '<div class="field">' + i['search'] + '<i class="sk"></i><i class="caret"></i></div>', '<div class="progress"><i></i></div>', ''
    if skin == 'note': return '<div class="skin-bar">' + i['back'] + '<span>' + i['share'] + i['check'] + '</span></div>', '', ''
    if skin == 'scan': return '<div class="head">' + i['shield'] + '<i class="sk"></i></div>', '<div class="meter"></div>', ''
    if skin == 'chat': return '<div class="head">' + i['back'] + '<i class="avatar"></i><i class="sk"></i></div>', '', '<div class="typing"><i></i><i></i><i></i></div>'
    if skin == 'sms': return '<div class="head"><i class="avatar"></i><i class="sk"></i></div>', '', ''
    if skin == 'assistant': return '', '<div class="skin-row"><i class="spark"></i></div>', ''
    if skin in ('app', 'device'): return '<i class="notch"></i>' + ('<div class="tile-row"><i></i><i></i><i></i></div>' if skin == 'app' else ''), '', '<i class="home"></i>'
    if skin == 'post': return '<div class="head"><i class="avatar"></i><i class="sk"></i></div>', '', '<div class="skin-foot">' + i['heart'] + i['bubble'] + i['share'] + '</div>'
    if skin == 'browser': return '<div class="chrome"><i class="dot" style="background:#ee6a5f"></i><i class="dot" style="background:#f5bd4f"></i><i class="dot" style="background:#61c454"></i><span class="url">' + i['shield'] + '</span></div>', '', ''
    if skin == 'headline': return '', '<i class="rule"></i>', ''
    return '', '', ''


# Local (plate-free) skinned formats get one generous text box; the format's CTA zone is kept.
BOX=[0.07,0.085,0.86,0.70]


def skin_of(row):
    return FAMILY.get(row['family'])
