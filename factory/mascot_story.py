# -*- coding: utf-8 -*-
"""Lesson 16: animated mascot story (false belief → loop → insight → discovery → new state → soft CTA).

Scripts live in `presets/mascot_scripts.json`: an agent writes drafts, only a human approves them (`approve`). The machine checks the
lesson: 120–180 words, the six beats in order covering every sentence, plain language (no clinical words, advice, hype or '!'), the
product as a lens (no unnegated fix verbs in the discovery), one soft CTA sentence last, the dossier linter sentence by sentence, and that
the three versions differ (belief, narrative mode, emotional lens, words). A storyboard turns an approved script into mascot scenes with
captions (works without sound), clips within the model's limit, clip prompts without on-screen text and a credit estimate — nothing is
sent. The free animatic draws each scene as a caption card with a simple mascot and the free Microsoft voice, to hear and see the story
before any spend.
"""
from __future__ import annotations

from copy import deepcopy
import json
import math
from pathlib import Path
import re
import subprocess
import sys

from core import HERE, read_json, write_json, now_iso, unattended

CATALOGUE = HERE / 'presets/mascot_story.json'
SCRIPTS = HERE / 'presets/mascot_scripts.json'
NEGATION = re.compile(r"\b(?:not|never|no|nothing|didn't|did\s+not|wasn't|isn't|don't|doesn't|won't|can't)\b", re.I)
EMOJI = re.compile('[\U0001F300-\U0001FAFF☀-➿]')


def catalogue():
    data = read_json(CATALOGUE, None)
    if not isinstance(data, dict) or data.get('version') != 1:
        raise ValueError('presets/mascot_story.json missing or wrong version')
    return data


def scripts():
    return read_json(SCRIPTS, {'scripts': []})['scripts']


def script(sid):
    row = next((s for s in scripts() if s['id'] == sid), None)
    if row is None:
        raise ValueError('unknown script ' + str(sid))
    return row


def sentences(text):
    return [s.strip() for s in re.split(r'(?<=[.!?])\s+', text.strip()) if s.strip()]


def words(text):
    return len(re.findall(r"[A-Za-z0-9’']+", text))


def belief(bid):
    row = next((b for b in catalogue()['beliefs'] if b['id'] == bid), None)
    if row is None:
        raise ValueError('unknown belief ' + str(bid))
    return row


def belief_source_ok(bid):
    """The belief's quote must still be on its dossier line."""
    cat, b = catalogue(), belief(bid)
    path = (HERE / cat['dossier']).resolve()
    lines = path.read_text(encoding='utf-8').splitlines() if path.is_file() else []
    return 1 <= b['dossier_line'] <= len(lines) and b['quote'] in lines[b['dossier_line'] - 1]


def unnegated(sentence, verbs):
    low = sentence.lower()
    hits = []
    for verb in verbs:
        for m in re.finditer(r'\b' + re.escape(verb) + r'\b', low):
            before = ' '.join(low[:m.start()].split()[-4:])
            if not NEGATION.search(before):
                hits.append(verb)
    return hits


def check(row):
    """Problems of one script against the lesson DNA and the dossier linter (empty = passes)."""
    from prompt_builder import load_presets
    from lint import lint_item
    cat = catalogue()
    text, problems = row['text'], []
    sents = sentences(text)
    n = words(text)
    lo, hi = cat['words']
    if not lo <= n <= hi:
        problems.append(f'{n} words, lesson asks {lo}–{hi}')
    if EMOJI.search(text) or any(line.strip().startswith(('#', '*', '-', '•')) for line in text.splitlines()) or '\n' in text.strip():
        problems.append('headings, bullets, emojis or line breaks')
    if '!' in text:
        problems.append("exclamation mark (no hype)")
    low = text.lower()
    for group, terms in cat['banned'].items():
        found = [t for t in terms if t in low]
        if found:
            problems.append(f'{group} language: ' + ', '.join(found))
    if row.get('pov') == 'first' and not re.search(r"\b(?:I|my|me)\b", text):
        problems.append('first-person POV without I/my/me')
    if row.get('pov') == 'third' and not re.search(r"\b(?:she|he|her|his)\b", text, re.I):
        problems.append('third-person POV without she/he')
    beats = row.get('beats') or {}
    order = [b['id'] for b in cat['beats']]
    if list(beats) != order or any(not beats[b] for b in order):
        problems.append('beats must be exactly, in order: ' + ' → '.join(order))
    else:
        flat = [i for b in order for i in beats[b]]
        if flat != list(range(len(sents))):
            problems.append(f'beats must cover sentences 0…{len(sents) - 1} in order, got {flat}')
        else:
            disc = ' '.join(sents[i] for i in beats['discovery'])
            if not any(re.search(r'\b' + re.escape(v) + r'\b', disc.lower()) for v in cat['lens_verbs']):
                problems.append('discovery: the product is not shown as a way to see')
            fixes = unnegated(disc, cat['fix_verbs'])
            if fixes:
                problems.append('discovery: the product is a fix (' + ', '.join(fixes) + ')')
            cta = sents[beats['cta'][-1]]
            if beats['cta'] != [len(sents) - 1] or 'check' not in cta.lower():
                problems.append('one soft CTA sentence with the check must close the script')
    if row.get('belief') not in [b['id'] for b in cat['beliefs']]:
        problems.append('belief not from the dossier list')
    elif not belief_source_ok(row['belief']):
        problems.append('belief quote is no longer on its dossier line')
    if row.get('mode') not in cat['modes'] or row.get('lens') not in cat['lenses']:
        problems.append('narrative mode or emotional lens outside the lesson list')
    guards = load_presets()['guardrails']
    for i, s in enumerate(sents):   # sentence by sentence: "free" belongs to the CTA sentence, not to the whole story
        blocks = [f['rule'] for f in lint_item({'story': s}, {'type': 'story'}, guards) if f['level'] == 'block']
        if blocks:
            problems.append(f'lint sentence {i}: ' + ', '.join(blocks) + ' — ' + s[:60])
    return problems


def distinct(rows):
    """Pairs of scripts and whether they differ as the lesson demands: belief, mode, lens all different, word overlap under 0.5."""
    def bag(t):
        return set(re.findall(r"[a-z']+", t.lower())) - {'the', 'a', 'and', 'i', 'to', 'of', 'it', 'my', 'her', 'she', 'was', 'that', 'in'}
    out = []
    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            ja, jb = bag(a['text']), bag(b['text'])
            overlap = len(ja & jb) / max(1, len(ja | jb))
            out.append(dict(pair=[a['id'], b['id']], belief=a['belief'] != b['belief'], mode=a['mode'] != b['mode'], lens=a['lens'] != b['lens'],
                            overlap=round(overlap, 3), ok=a['belief'] != b['belief'] and a['mode'] != b['mode'] and a['lens'] != b['lens'] and overlap < 0.5))
    return out


def approve(sid, reviewer, evidence):
    """Only a human approves a script, with their words; agents and unattended runs are refused."""
    from diagnostics import AGENT
    from lesson_models import digest
    if unattended() or not str(reviewer).strip() or AGENT.search(str(reviewer)) or len(str(evidence).strip()) < 12:
        raise ValueError('a human reviewer and their words (at least 12 characters) are required; agents cannot approve')
    data = read_json(SCRIPTS)
    row = next((s for s in data['scripts'] if s['id'] == sid), None)
    if row is None:
        raise ValueError('unknown script ' + str(sid))
    bad = check(row)
    if bad:
        raise ValueError('the script fails its checks: ' + '; '.join(bad))
    row.update(status='approved', approval=dict(by=str(reviewer).strip(), evidence=str(evidence).strip(), at=now_iso(), text_sha256=digest(row['text'])))
    write_json(SCRIPTS, data)
    return row


def approved_text(row):
    from lesson_models import digest
    return row.get('status') == 'approved' and (row.get('approval') or {}).get('text_sha256') == digest(row['text'])


def storyboard(sid, model=None, allow_draft=False):
    """Scenes from the beats (the mascot cast of the belief), captions = the script's own sentences, clips within the model limit, clip
    prompts without on-screen text, and the credit estimate. Nothing is sent: clips go through the factory's money gates."""
    cat = catalogue()
    row = script(sid)
    if not approved_text(row) and not allow_draft:
        raise ValueError(f'script {sid} is not approved by Max: storyboard for production needs `approve` (use --draft for a preview)')
    bad = check(row)
    if bad:
        raise ValueError('the script fails its checks: ' + '; '.join(bad))
    b = belief(row['belief'])
    video = cat['video']
    model = model or video['default']
    spec = video['models'][model]
    sents = sentences(row['text'])
    action = {'belief': f"{b['me']} sits alone, convinced: \"{b['belief_en']}\"",
              'loop': f"{b['me']} keeps reacting while {b['antagonist']} grows; {b['allegory']}",
              'insight': f"{b['me']} notices the real cause: {b['allegory']}",
              'discovery': f"{b['me']} looks through a simple magnifying lens and sees clearly; nothing is magically fixed",
              'new_state': f"{b['me']} stands calmer in warmer light, the antagonist smaller in the background",
              'cta': f"{b['me']} turns toward the viewer with a small, open gesture"}
    scenes = []
    for beat in [x['id'] for x in cat['beats']]:
        caption = ' '.join(sents[i] for i in row['beats'][beat])
        secs = max(3, math.ceil(words(caption) / video['words_per_second']))
        scenes.append(dict(beat=beat, caption=caption, seconds=secs, action_en=action[beat]))
    # A scene longer than the model's clip is split into equal parts; short neighbouring scenes share one clip.
    pieces = []
    for sc in scenes:
        n = math.ceil(sc['seconds'] / spec['max_s'])
        base, extra = divmod(sc['seconds'], n)
        for j in range(n):
            pieces.append(dict(sc, seconds=base + (1 if j < extra else 0), part=f'{j + 1}/{n}' if n > 1 else None))
    clips, cur = [], []
    for sc in pieces:
        if cur and (sc.get('part') or cur[-1].get('part') or sum(s['seconds'] for s in cur) + sc['seconds'] > spec['max_s']):
            clips.append(cur)
            cur = []
        cur.append(sc)
    if cur:
        clips.append(cur)
    out_clips = []
    for k, group in enumerate(clips, 1):
        secs = sum(s['seconds'] for s in group)
        if secs > spec['max_s']:
            raise ValueError(f'clip {k} is {secs} s, over the {model} limit of {spec["max_s"]} s')
        prompt = (f"{video['style_en']}. Characters: {b['me']}; the problem as {b['antagonist']}. "
                  + ' Then '.join(s['action_en'] for s in group) + f'. {video["no_text_en"]} No dialogue on screen; a calm voice-over is added later.')
        out_clips.append(dict(clip=k, beats=[s['beat'] + (' ' + s['part'] if s.get('part') else '') for s in group], seconds=secs, prompt=prompt))
    total = sum(c['seconds'] for c in out_clips)
    credits = total * spec['credits_per_s'] if spec.get('credits_per_s') else None
    sheet = (f"Character reference sheet for a mascot ad: {b['me']}. Front, three-quarter and side views, three expressions (tired, "
             f"noticing, calm), consistent colors and proportions, plain light background. {video['no_text_en']}")
    return dict(script=sid, status=row['status'], model=model, scenes=scenes, clips=out_clips, seconds=total, credits_estimate=credits,
                character_sheet_prompt=sheet, sends=False, gate_ru='клипы — только после одобрения сценария Max, свежей котировки и «go» на сумму')


# ---------------------------------------------------------------- free animatic


def mascot_svg(cx, cy, r, colour, mood):
    """A simple round mascot with eyes (decoration, no text)."""
    eye = r * 0.12
    mouth = {'belief': 'M -0.3 0.35 Q 0 0.2 0.3 0.35', 'loop': 'M -0.3 0.4 Q 0 0.25 0.3 0.4', 'insight': 'M -0.25 0.3 L 0.25 0.3',
             'discovery': 'M -0.25 0.3 Q 0 0.42 0.25 0.3', 'new_state': 'M -0.3 0.28 Q 0 0.5 0.3 0.28', 'cta': 'M -0.3 0.28 Q 0 0.5 0.3 0.28'}[mood]
    pts = mouth.replace('M', '').replace('Q', '').replace('L', '').split()
    nums = [float(x) for x in pts]
    path = 'M {:.1f} {:.1f} '.format(cx + nums[0] * r, cy + nums[1] * r)
    path += ('Q {:.1f} {:.1f} {:.1f} {:.1f}'.format(cx + nums[2] * r, cy + nums[3] * r, cx + nums[4] * r, cy + nums[5] * r) if len(nums) == 6
             else 'L {:.1f} {:.1f}'.format(cx + nums[2] * r, cy + nums[3] * r))
    return (f'<ellipse cx="{cx}" cy="{cy + r * 0.92}" rx="{r * 0.8}" ry="{r * 0.12}" fill="#000" opacity=".12"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{colour}"/>'
            f'<circle cx="{cx - r * 0.32}" cy="{cy - r * 0.12}" r="{eye}" fill="#1c1c1c"/><circle cx="{cx + r * 0.32}" cy="{cy - r * 0.12}" r="{eye}" fill="#1c1c1c"/>'
            f'<path d="{path}" stroke="#1c1c1c" stroke-width="{r * 0.06}" fill="none" stroke-linecap="round"/>')


BEAT_COLOURS = {'belief': '#e9e4f5', 'loop': '#f6e1dc', 'insight': '#fdf1d3', 'discovery': '#dff0ec', 'new_state': '#e3f1df', 'cta': '#e7eef7'}


def scene_page(scene, W=1080, H=1920):
    from infographic_render import Page
    page = Page(W, H, dict(paper=BEAT_COLOURS[scene['beat']], ink='#1c2430'))
    page.shape(mascot_svg(W / 2, H * 0.36, W * 0.2, '#8fb3cf', scene['beat']))
    page.text(scene['caption'], W * 0.08, H * 0.56, W * 0.84, H * 0.28, W * 0.06, font='SansB', bg=BEAT_COLOURS[scene['beat']], lh=1.2)
    return page


def animatic(sid, out, allow_draft=True):
    """Free preview: each scene a caption card with a simple mascot, voiced by the free Microsoft voice; ffmpeg joins them."""
    from anim import ensure_ffmpeg
    from anim_render import ChromiumStates
    ensure_ffmpeg()
    board = storyboard(sid, allow_draft=allow_draft)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    voice = catalogue()['voice']
    request = out / 'tts-request.json'
    write_json(request, dict(voice=voice['voice'], rate=voice['rate'], lines=[dict(i=i, text=s['caption']) for i, s in enumerate(board['scenes'])]))
    r = subprocess.run(['uv', 'run', '--no-project', '--with', 'edge-tts==7.3.1', 'python', str(HERE / 'explainer_tts.py'), str(request), str(out / 'voice')],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode:
        raise ValueError('free voice failed: ' + r.stderr[-400:])
    parts = []
    with ChromiumStates(out, check_music=False) as browser:
        pw = browser.browser.new_page()
        try:
            pw.set_viewport_size(dict(width=1080, height=1920))
            for i, scene in enumerate(board['scenes']):
                page = scene_page(scene)
                pw.set_content(page.html())
                pw.evaluate('()=>window.diagMeasure()')
                png = out / f'scene{i:02d}.png'
                pw.screenshot(path=str(png))
                mp3 = out / 'voice' / f'{i:02d}.mp3'
                seg = out / f'scene{i:02d}.mp4'
                subprocess.run(['ffmpeg', '-v', 'error', '-y', '-loop', '1', '-i', str(png), '-i', str(mp3), '-af', 'apad=pad_dur=0.6',
                                '-c:v', 'libx264', '-tune', 'stillimage', '-pix_fmt', 'yuv420p', '-r', '30', '-c:a', 'aac', '-shortest', str(seg)],
                               check=True, capture_output=True)
                parts.append(seg)
        finally:
            pw.close()
    listing = out / 'concat.txt'
    listing.write_text(''.join(f"file '{p.name}'\n" for p in parts), encoding='utf-8')
    final = out / f'animatic-{sid}.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(listing.resolve()), '-c', 'copy', str(final.resolve())],
                   check=True, capture_output=True, cwd=str(out.resolve()))
    import rescue
    probe = rescue.probe(final)
    return dict(script=sid, status=board['status'], animatic=str(final), seconds=round(probe['duration'], 2), scenes=len(parts),
                voice=voice['engine'], credits=0, note_ru='черновик для просмотра: голос Microsoft, маскот-заглушка; не реклама')


# ---------------------------------------------------------------- CLI


def cmd(a):
    try:
        if a.action == 'dna':
            cat = catalogue()
            result = dict(beats=cat['beats'], words=cat['words'], modes=cat['modes'], lenses=cat['lenses'], banned=cat['banned'],
                          beliefs=[dict(b, source_ok=belief_source_ok(b['id'])) for b in cat['beliefs']], video=cat['video'])
        elif a.action == 'scripts':
            rows = scripts()
            result = dict(scripts=[dict(id=s['id'], status=s['status'], belief=s['belief'], mode=s['mode'], lens=s['lens'], words=words(s['text']),
                                        problems=check(s)) for s in rows], distinct=distinct(rows))
        elif a.action == 'approve':
            result = approve(a.id, a.reviewer, a.evidence)
        elif a.action == 'storyboard':
            result = storyboard(a.id, a.model, a.draft)
        elif a.action == 'animatic':
            result = animatic(a.id, a.dest)
        else:
            raise ValueError('unknown action')
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as exc:
        print(str(exc), file=sys.stderr)
        return 3


def register(sp, common):
    p = sp.add_parser('mascot-story', help='lesson 16: animated mascot story — script checks, human approval, storyboard and a free animatic; clips by go')
    sub = p.add_subparsers(dest='action', required=True)
    helps = {'dna': 'the lesson structure, language rules, dossier beliefs (with their source check) and video models',
             'scripts': 'every script with its checks and how the versions differ',
             'approve': "a human approves one script with their words (agents are refused)",
             'storyboard': 'scenes with captions, clips within the model limit, clip prompts and the credit estimate (nothing is sent)',
             'animatic': 'free preview: caption cards with a simple mascot and the free Microsoft voice'}
    for action, text in helps.items():
        s = sub.add_parser(action, help=text)
        common(s)
        s.set_defaults(fn=cmd)
        if action in ('approve', 'storyboard', 'animatic'):
            s.add_argument('--id', required=True, help='script ID, e.g. A')
        if action == 'approve':
            s.add_argument('--reviewer', required=True, help='Max (a human), never an agent')
            s.add_argument('--evidence', required=True, help='the human words approving this exact script')
        if action == 'storyboard':
            s.add_argument('--model', choices=('kling3_0', 'seedance_2_5', 'minimax_h3'), help='video model (default kling3_0)')
            s.add_argument('--draft', action='store_true', help='preview a storyboard of a draft script (not for production)')
        if action == 'animatic':
            s.add_argument('--dest', required=True, help='output folder for the free animatic')
