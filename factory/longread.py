# -*- coding: utf-8 -*-
"""Lesson 17: a feed post with a long first-person caption (looks like an organic post, converts through the story).

Posts live in `presets/longread_posts.json`: an agent writes drafts, only a human approves them. The machine checks the lesson — first
person, length, short paragraphs and a one-liner, the eight beats in order covering every paragraph, a short hook and a one-sentence
turn, exactly one CTA at the end, no guarantees / miracles / diagnoses / fake-proof words, no invented numbers in the proof, product
steps from the product description — plus the dossier linter sentence by sentence, and that the three versions differ (persona, hook
style, proof format, picture). The post runs from the PersProtect page, never from a page posing as a private person; the picture is an
approved text-free photo. `preview` draws how the post looks in the feed (page name, «Sponsored», photo, the whole caption).
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import sys

from core import HERE, read_json, write_json, now_iso, unattended

CATALOGUE = HERE / 'presets/longread.json'
POSTS = HERE / 'presets/longread_posts.json'


def catalogue():
    data = read_json(CATALOGUE, None)
    if not isinstance(data, dict) or data.get('version') != 1:
        raise ValueError('presets/longread.json missing or wrong version')
    return data


def posts():
    return read_json(POSTS, {'posts': []})['posts']


def post(pid):
    row = next((p for p in posts() if p['id'] == pid), None)
    if row is None:
        raise ValueError('unknown post ' + str(pid))
    return row


def paragraphs(text):
    return [p.strip() for p in re.split(r'\n\s*\n', text.strip()) if p.strip()]


def sentences(text):
    return [s.strip() for s in re.split(r'(?<=[.!?:])\s+(?=[A-Z0-9"“])', text.strip()) if s.strip()]


def words(text):
    return len(re.findall(r"[A-Za-z0-9’']+", text))


def check(row):
    """Problems of one post against the lesson and the dossier linter (empty = passes)."""
    from prompt_builder import load_presets
    from lint import lint_item
    cat, problems = catalogue(), []
    text = row['text']
    paras = paragraphs(text)
    n = words(text)
    lo, hi = cat['words']
    if not lo <= n <= hi:
        problems.append(f'{n} words, the lesson asks a long caption ({lo}–{hi})')
    if not re.search(r"\b(?:I|my|me|I'm|I've)\b", text):
        problems.append('not written in the first person')
    for i, p in enumerate(paras):
        if len(sentences(p)) > cat['paragraph_max_sentences'] or len(p) > cat['paragraph_max_chars']:
            if i != row['beats'].get('how', [None])[0]:         # the product steps may run a little longer
                problems.append(f'paragraph {i} is too long for a phone ({len(sentences(p))} sentences, {len(p)} characters)')
    if not any(words(p) <= 15 for p in paras):
        problems.append('no short one-line paragraph')
    low = text.lower()
    found = [b for b in cat['banned'] if b in low]
    if found:
        problems.append('banned words: ' + ', '.join(found))
    if '!' in text:
        problems.append('exclamation mark')
    beats = row.get('beats') or {}
    if list(beats) != cat['beats'] or any(not beats[b] for b in cat['beats']):
        problems.append('beats must be exactly, in order: ' + ' → '.join(cat['beats']))
    else:
        flat = [i for b in cat['beats'] for i in beats[b]]
        if flat != list(range(len(paras))):
            problems.append(f'beats must cover paragraphs 0…{len(paras) - 1} in order, got {flat}')
        else:
            if sum(len(sentences(paras[i])) for i in beats['hook']) > cat['hook_max_sentences']:
                problems.append('hook longer than two sentences')
            if sum(len(sentences(paras[i])) for i in beats['turn']) > cat['turn_max_sentences']:
                problems.append('turn is not one clear sentence')
            cta = ' '.join(paras[i] for i in beats['cta']).lower()
            ctas = sum(any(m in p.lower() for m in cat['cta_markers']) for p in paras)     # paragraphs that call to act
            if beats['cta'] != [len(paras) - 1] or not any(m in cta for m in cat['cta_markers']) or ctas != 1:
                problems.append('exactly one CTA, in the last paragraph')
            how = ' '.join(paras[i] for i in beats['how']).lower()
            missing = [f for f in cat['how_facts'] if f not in how]
            if missing:
                problems.append('how it works must use the product description: missing ' + ', '.join(missing))
            proof = ' '.join(paras[i] for i in beats['proof'])
            if re.search(r'\d', proof):
                problems.append('numbers in the proof: only public statistics with their source may carry numbers')
    for key, allowed in (('hook_style', 'hook_styles'), ('proof_format', 'proof_formats'), ('visual_mode', 'visual_modes')):
        if row.get(key) not in cat[allowed]:
            problems.append(f'{key} outside the lesson list')
    from prompt_builder import load_presets as lp
    personas = {p['id'] for p in (lambda d: d if isinstance(d, list) else d.get('personas') or list(d.values()))(
        read_json(HERE / 'presets/personas.json')) if isinstance(p, dict)}
    if row.get('persona') not in personas:
        problems.append('persona not in presets/personas.json')
    guards = load_presets()['guardrails']
    for i, s in enumerate(sentences(text.replace('\n', ' '))):
        blocks = [f['rule'] for f in lint_item({'story': s}, {'type': 'story'}, guards) if f['level'] == 'block']
        if blocks:
            problems.append(f'lint sentence {i}: ' + ', '.join(blocks) + ' — ' + s[:60])
    return problems


def distinct(rows):
    out = []
    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            dims = sum(a.get(k) != b.get(k) for k in ('persona', 'hook_style', 'proof_format', 'lens'))
            plate_a, plate_b = catalogue()['plates'].get(a['id']), catalogue()['plates'].get(b['id'])
            dims += plate_a != plate_b
            out.append(dict(pair=[a['id'], b['id']], dimensions=dims, persona=a.get('persona') != b.get('persona'), ok=dims >= 3 and a.get('persona') != b.get('persona')))
    return out


def approve(pid, reviewer, evidence):
    from diagnostics import AGENT
    from lesson_models import digest
    if unattended() or not str(reviewer).strip() or AGENT.search(str(reviewer)) or len(str(evidence).strip()) < 12:
        raise ValueError('a human reviewer and their words (at least 12 characters) are required; agents cannot approve')
    data = read_json(POSTS)
    row = next((p for p in data['posts'] if p['id'] == pid), None)
    if row is None:
        raise ValueError('unknown post ' + str(pid))
    bad = check(row)
    if bad:
        raise ValueError('the post fails its checks: ' + '; '.join(bad))
    row.update(status='approved', approval=dict(by=str(reviewer).strip(), evidence=str(evidence).strip(), at=now_iso(), text_sha256=digest(row['text'])))
    write_json(POSTS, data)
    return row


def preview_html(pid):
    """How the post looks in the feed: the PersProtect page (never a private person), «Sponsored», the approved photo, the caption."""
    import base64
    import html
    from callout import plate
    cat = catalogue()
    row = post(pid)
    pl = plate(cat['plates'][row['id']])
    if not pl['ok_sha'] or not pl['text_free']:
        raise ValueError('photo missing from the art registry or without a text-free record')
    img = base64.b64encode(Path(pl['file']).read_bytes()).decode()
    caption = ''.join(f'<p>{html.escape(p)}</p>' for p in paragraphs(row['text']))
    return ('<!doctype html><html><head><meta charset="utf-8"><style>body{margin:0;background:#f0f2f5;font-family:Segoe UI,Arial,sans-serif}'
            '.post{width:540px;margin:0 auto;background:#fff}.head{display:flex;align-items:center;gap:10px;padding:12px 14px}'
            '.ava{width:40px;height:40px;border-radius:50%;background:#2f5d62;color:#fff;display:flex;align-items:center;justify-content:center;font-weight:700}'
            '.name{font-weight:600;font-size:15px}.label{color:#65676b;font-size:13px}.cap{padding:4px 14px 14px;font-size:15px;line-height:1.38;color:#050505}'
            '.cap p{margin:0 0 10px}img{display:block;width:540px;height:675px;object-fit:cover}</style></head><body><div class="post">'
            f'<div class="head"><div class="ava">P</div><div><div class="name">{html.escape(cat["page"]["name"])}</div>'
            f'<div class="label">{html.escape(cat["page"]["label"])}</div></div></div><div class="cap">{caption}</div>'
            f'<img alt="" src="data:image/png;base64,{img}"></div></body></html>')


def preview(pid, dest):
    from anim_render import ChromiumStates
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    page_html = preview_html(pid)
    (dest / f'post-{pid}.html').write_text(page_html, encoding='utf-8')
    with ChromiumStates(dest, check_music=False) as browser:
        pw = browser.browser.new_page()
        try:
            pw.set_viewport_size(dict(width=540, height=900))
            pw.set_content(page_html)
            png = dest / f'post-{pid}.png'
            pw.screenshot(path=str(png), full_page=True)
        finally:
            pw.close()
    row = post(pid)
    return dict(post=pid, status=row['status'], preview=str(png), page=catalogue()['page']['name'], problems=check(row), credits=0)


def cmd(a):
    try:
        if a.action == 'rules':
            cat = catalogue()
            result = dict(beats=cat['beat_titles_ru'], words=cat['words'], hook_styles=cat['hook_styles'], proof_formats=cat['proof_formats'],
                          banned=cat['banned'], page=cat['page'])
        elif a.action == 'posts':
            rows = posts()
            result = dict(posts=[dict(id=p['id'], status=p['status'], persona=p['persona'], hook_style=p['hook_style'],
                                      proof_format=p['proof_format'], words=words(p['text']), problems=check(p)) for p in rows],
                          distinct=distinct(rows))
        elif a.action == 'approve':
            result = approve(a.id, a.reviewer, a.evidence)
        elif a.action == 'preview':
            result = preview(a.id, a.dest)
        else:
            raise ValueError('unknown action')
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, KeyError) as exc:
        print(str(exc), file=sys.stderr)
        return 3


def register(sp, common):
    p = sp.add_parser('longread', help='lesson 17: a feed post with a long first-person caption — checks, human approval, feed preview (0 credits)')
    sub = p.add_subparsers(dest='action', required=True)
    helps = {'rules': 'the lesson beats, length, hook styles, proof formats, banned words and the posting page',
             'posts': 'every post with its checks and how the versions differ',
             'approve': 'a human approves one post with their words (agents are refused)',
             'preview': 'draw the post as it looks in the feed: PersProtect page, Sponsored, approved photo, the whole caption'}
    for action, text in helps.items():
        s = sub.add_parser(action, help=text)
        common(s)
        s.set_defaults(fn=cmd)
        if action in ('approve', 'preview'):
            s.add_argument('--id', required=True, help='post ID, e.g. A')
        if action == 'approve':
            s.add_argument('--reviewer', required=True, help='Max (a human), never an agent')
            s.add_argument('--evidence', required=True, help='the human words approving this exact post')
        if action == 'preview':
            s.add_argument('--dest', required=True, help='output folder for the preview PNG')
