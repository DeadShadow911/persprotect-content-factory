# -*- coding: utf-8 -*-
"""Lesson 15: audience callout statics («WE'RE LOOKING FOR…», «TO THE…», «WANTED…»), 9:16, drawn locally with exact text (0 credits).

The callout names the viewer's situation, never age or a sensitive personal attribute (dossier linter). Callout, core message and CTA are
approved bank strings; new A/D callouts are only drafts for Max (`factory.py hooks draft`). The background is an approved text-free photo
of the art registry (poster, sheet, table with a phone, hero); letters are placed by the browser inside the lesson's mobile safe zones.

QA on the delivered PNG: technical; layout (overflow, strings touching or covering each other, minimum type); safe zone (8 % sides, top
10 %, bottom 15 %, never on the hero's face); contrast against the pixels really behind every string; text (strings = copy, no stray
text, full-frame OCR finds no foreign words, every string confirmed by OCR of its crop or by the same pixels when drawn alone on the
same backdrop). Verdicts are human and bound to the PNG SHA-256.
"""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import sys

from core import HERE, read_json, write_json, state_lock, now_iso

CATALOGUE = HERE / 'presets/callout.json'
FUNNEL = 'spam-b'          # CTA pool: bank CTAs and this funnel's buttons


def catalogue():
    data = read_json(CATALOGUE, None)
    if not isinstance(data, dict) or data.get('version') != 1:
        raise ValueError('presets/callout.json missing or wrong version')
    return data


def words(text):
    return len(str(text).split())


def bank():
    from prompt_builder import load_presets
    return {h['id']: h for h in load_presets()['hooks']}


def plate(art_id):
    import anim_art as A
    from anim_compile import file_hash
    row = next((i for i in A.load()['items'] if i['art_id'] == art_id), None)
    if row is None:
        raise ValueError('plate not in the art registry: ' + str(art_id))
    path = HERE / row['file']
    tf = row.get('text_free') or {}
    return dict(art_id=art_id, file=str(path), sha256=row['sha256'], ok_sha=path.is_file() and file_hash(path) == row['sha256'],
                text_free=tf.get('ocr_lines') in ([], None) and bool(tf.get('visual_checked') or tf.get('visual')),
                kind=row.get('kind'), ratio=row.get('ratio'), face_roi=row.get('face_roi'), surface_norm=row.get('surface_norm'))


def structure_of(text):
    low = str(text).strip().lower()
    for key, row in catalogue()['structures'].items():
        if any(low.startswith(s) for s in row['starts']):
            return key
    return None


def default_cta():
    from prompt_builder import load_presets
    from diagnostics import cta_pool
    limit = catalogue()['limits']['cta']
    return next(r['value'] for r in cta_pool(load_presets(), [FUNNEL]) if r['source'] == 'bank' and words(r['value']) <= limit)


def variant(cid, cta=None):
    """One candidate resolved to its exact strings, plate and layout."""
    cat = catalogue()
    row = next((c for c in cat['candidates'] if c['id'] == cid), None)
    if row is None:
        raise ValueError('unknown callout candidate ' + str(cid))
    hooks = bank()
    v = deepcopy(row)
    for slot in ('callout', 'core'):
        h = hooks.get(row[slot])
        v[slot] = dict(text=h['text'] if h else None, source='hook:' + row[slot])
    v['cta'] = dict(text=cta or default_cta(), source='bank')
    v['structure'] = structure_of(v['callout']['text'])
    v['plate'] = plate(row['plate'])
    v['ratio'] = cat['ratio']
    return v


def copy_of(v):
    return dict(hook=v['callout']['text'], sub=v['core']['text'], cta=v['cta']['text'])


def check(v):
    """Problems of one variant (empty = it follows the lesson and the factory rules)."""
    from prompt_builder import load_presets
    from lint import lint_item
    from diagnostics import cta_allowed
    cat, hooks, problems = catalogue(), bank(), []
    lim = cat['limits']
    for slot in ('callout', 'core'):
        hid = v[slot]['source'].split(':', 1)[1]
        h = hooks.get(hid)
        if h is None or h.get('use') is False or h.get('status') == 'draft':
            problems.append(f'{slot}: {hid} is not an approved bank hook')
        elif h['text'] != v[slot]['text']:
            problems.append(f'{slot}: text differs from {hid}')
        if hid in cat['excluded_hooks']:
            problems.append(f'{slot}: {hid} excluded — {cat["excluded_hooks"][hid]}')
    callout = hooks.get(v['callout']['source'].split(':', 1)[1]) or {}
    if callout and callout.get('type') not in cat['callout_hook_types']:
        problems.append('callout: the hook does not name an audience (type %s)' % callout.get('type'))
    s = v.get('structure')
    if s is None:
        problems.append('callout: the first line does not start with a callout structure (WE\'RE LOOKING FOR / TO THE / FOR / WANTED)')
    elif not cat['structures'][s]['usable']:
        problems.append('callout: structure %s is not usable — %s' % (s, cat['structures'][s]['why_ru']))
    sizes = dict(callout=words(v['callout']['text']), core=words(v['core']['text']), cta=words(v['cta']['text']))
    for slot, n in sizes.items():
        if n > lim[slot]:
            problems.append(f'{slot}: {n} words, limit {lim[slot]}')
    if sum(sizes.values()) > lim['total']:
        problems.append('total words over %d' % lim['total'])
    p = load_presets()
    blocks = [i for i in lint_item(copy_of(v), callout, p['guardrails']) if i['level'] == 'block']
    problems += ['lint %s: %s' % (b['rule'], b['text']) for b in blocks]
    if not cta_allowed(p, v['cta']['text'], [FUNNEL]):
        problems.append('cta: not a bank CTA or a button of %s' % FUNNEL)
    pl = v['plate']
    if not pl['ok_sha'] or not pl['text_free']:
        problems.append('plate: file SHA or text-free record missing')
    if pl.get('ratio') != v['ratio']:
        problems.append('plate: ratio %s, needed %s' % (pl.get('ratio'), v['ratio']))
    need = cat['layouts'][v['layout']]['needs']
    if need and not pl.get(need):
        problems.append(f'layout {v["layout"]} needs the plate\'s {need}')
    return problems


DIMENSIONS = ('structure', 'core', 'plate', 'layout', 'tone_ru')


def difference(a, b):
    """How many of the lesson's dimensions differ between two variants (structure, core message, subject, composition, tone)."""
    key = lambda v, d: v[d]['text'] if d == 'core' else v[d]['art_id'] if d == 'plate' else v[d]
    return sum(key(a, d) != key(b, d) for d in DIMENSIONS)


def variants(n=4, cta=None):
    """n variants with distinct roles A–D where possible, each pair differing in at least three dimensions (lesson U15.6)."""
    cat = catalogue()
    pool, refused = [], []
    for row in cat['candidates']:
        v = variant(row['id'], cta)
        bad = check(v)
        (refused.append(dict(id=row['id'], problems=bad)) if bad else pool.append(v))
    w = cat['diversity']['weights']
    chosen = []
    while pool and len(chosen) < n:
        def score(v):
            return sum(wt for k, wt in w.items() if all((v[k]['text'] if k in ('callout', 'core') else v[k]['art_id'] if k == 'plate' else v[k]) !=
                                                       (c[k]['text'] if k in ('callout', 'core') else c[k]['art_id'] if k == 'plate' else c[k])
                                                       for c in chosen))
        best = max(pool, key=lambda v: (score(v), -cat['candidates'].index(next(c for c in cat['candidates'] if c['id'] == v['id']))))
        chosen.append(best)
        pool.remove(best)
    pairs = [(a['id'], b['id'], difference(a, b)) for i, a in enumerate(chosen) for b in chosen[i + 1:]]
    return dict(variants=chosen, refused=refused, pairs=pairs, min_difference=min((d for *_, d in pairs), default=None),
                roles=sorted({v['role'] for v in chosen}))


def drafts():
    """Structure A and D callouts made from approved audience hooks: only drafts — Max approves them (`hooks draft` → `hooks approve`)."""
    from prompt_builder import load_presets
    from lint import lint_item
    cat, out = catalogue(), []
    p = load_presets()
    for hid, h in sorted(bank().items()):
        if h.get('type') not in cat['callout_hook_types'] or h.get('use') is False or hid in cat['excluded_hooks']:
            continue
        rest = h['text'].rstrip('.')
        if not rest.lower().startswith('for '):
            continue
        rest = rest[4:]
        for s, text in (('A', "We're looking for " + rest), ('D', 'Wanted: ' + rest)):
            blocks = [i['rule'] for i in lint_item(dict(hook=text), {'signal': 'draft'}, p['guardrails']) if i['level'] == 'block']
            fits = words(text) <= cat['limits']['callout']
            out.append(dict(structure=s, text=text, from_hook=hid, words=words(text), fits=fits, lint=blocks,
                            usable_as_draft=fits and not blocks,
                            command=f'python factory.py hooks draft --angle {h["angle"]} --text "{text}"' if fits and not blocks else None))
    return out


def prompt(v):
    """The lesson's strict output format for a generated variant (generated route: prompt only)."""
    cat = catalogue()
    role = cat['roles'][v['role']]
    sz = cat['safe_zone']
    return '\n'.join([
        f'Variant {v["role"]} — {role["name"].title()} ({v["id"]})',
        'SIZE: 9:16 vertical, 1080 × 1920 intent',
        f'CREATIVE INTENT: PersProtect, for {v["callout"]["text"][4:].rstrip(".")}; one goal: start the free check.',
        f'VISUAL: {v["visual_en"]}; {v["light_en"]}; realistic, one clear real-world scene.',
        (f'COMPOSITION: {cat["layouts"][v["layout"]]["title_ru"]}; keep {int(sz["side"] * 100)}% clear margins on the left and right, nothing '
         f'important in the top {int(sz["top"] * 100)}% and bottom {int(sz["bottom"] * 100)}%; reading path: callout, core message, CTA; no text on the face.'),
        'TEXT ON IMAGE — VERBATIM:',
        f'Callout: "{v["callout"]["text"]}"',
        f'Core message: "{v["core"]["text"]}"',
        'Details: NONE',
        f'CTA: "{v["cta"]["text"]}"',
        'TYPOGRAPHY: the callout largest; the core message one step smaller; the CTA on a solid button; high contrast; one idea per line.',
        'COLOR & FINISH: natural photographic finish, muted palette, paid-social clean.',
        'CONSTRAINTS: English text only; render the approved copy exactly once; no additional words; no unsupported claims; no logos; '
        'no watermark; realistic anatomy and objects; essential content within safe zones.'])


# ---------------------------------------------------------------- plan and render


def plan(ids, out, state, cta=None):
    from lessons_static import save_items
    from textcheck import expected_strings
    items = []
    for cid in ids:
        v = variant(cid, cta)
        bad = check(v)
        if bad:
            raise ValueError(cid + ': ' + '; '.join(bad))
        item = dict(angle='spam_calls', format='callout', persona=None, style=v['layout'], scene=None, emotion=None, ratio=v['ratio'],
                    hook=v['callout']['text'], hook_id=v['callout']['source'].split(':', 1)[1], copy=copy_of(v), awareness=None, refs=[],
                    brand='off', prompt=prompt(v), kind='callout', route='local', lesson='L15', effective_snapshot=dict(callout=v),
                    reroll=False, same_prompt=False, changed={}, locked=['hook', 'copy'], funnel=FUNNEL, risk_flags=[],
                    model='local_chromium', params={}, est_credits=0, provider='local', render_command='callout render')
        item['copy_lines'] = expected_strings(item)
        items.append(item)
    batch = save_items(items, out, state, 'callout', lesson='L15', route='local', callout_plan=list(ids))
    bdir = Path(out) / batch['batch_id']
    return dict(batch=batch, next=f'python factory.py callout render --batch {bdir}')


def page_for(item):
    """The poster: approved photo underneath, the three strings in the layout's place inside the safe zone."""
    from infographic_render import Page
    from static_ratios import ALL
    cat = catalogue()
    v = item['effective_snapshot']['callout']
    W, H = ALL[v['ratio']]
    look = cat['looks'][v['layout']]
    page = Page(W, H, dict(paper='#ffffff', ink=look['ink']))
    page.image(v['plate']['file'])
    sz = cat['safe_zone']
    x0, x1, y0, y1 = W * sz['side'], W * (1 - sz['side']), H * sz['top'], H * (1 - sz['bottom'])
    callout, core, cta = v['callout']['text'], v['core']['text'], v['cta']['text']
    ink, upper = look['ink'], look['upper']
    if v['layout'] in ('poster', 'paper'):
        sx, sy, sw, sh = v['plate']['surface_norm']
        ax, ay, aw, ah = W * sx, H * sy, W * sw, H * sh
        pad = aw * 0.08
        ax, ay, aw, ah = ax + pad, ay + pad, aw - 2 * pad, ah - 2 * pad
        page.text(callout, ax, ay, aw, ah * 0.46, W * 0.11, font=look['callout_font'], colour=ink, upper=upper, lh=1.0, part='headline')
        page.text(core, ax, ay + ah * 0.5, aw, ah * 0.28, W * 0.055, font=look['core_font'], colour=ink, lh=1.15)
        page.text(cta, ax + aw * 0.06, ay + ah * 0.83, aw * 0.88, ah * 0.15, W * 0.045, font='SansB', bg=look['accent'], colour=look['accent_ink'],
                  radius=999, part='cta')
    elif v['layout'] == 'top_band':
        top, band = y0 + H * 0.02, H * 0.36
        page.text(callout, x0, top, x1 - x0, band * 0.55, W * 0.09, font=look['callout_font'], colour=ink, lh=1.05, part='headline')
        page.text(core, x0, top + band * 0.6, x1 - x0, band * 0.25, W * 0.05, font=look['core_font'], colour=ink, lh=1.15)
        page.text(cta, W * 0.22, top + band * 0.92, W * 0.56, H * 0.055, W * 0.045, font='SansB', bg=look['accent'], colour=look['accent_ink'],
                  radius=999, part='cta')
    else:   # side_column: the column on the side away from the face, on an opaque soft panel
        fx, fy, fw, fh = v['plate']['face_roi']
        left = fx + fw / 2 >= 0.5
        cx0, cx1 = (x0, W * fx - W * 0.03) if left else (W * (fx + fw) + W * 0.03, x1)
        cw = cx1 - cx0
        top, colh = y0 + H * 0.02, H * 0.5
        page.box(cx0 - 18, top - 18, cw + 36, colh + 36, look['panel'], radius=26, extra='opacity:.94')
        page.text(callout, cx0, top, cw, colh * 0.5, W * 0.085, font=look['callout_font'], colour=ink, align='left', lh=1.05, part='headline')
        page.text(core, cx0, top + colh * 0.54, cw, colh * 0.26, W * 0.048, font=look['core_font'], colour=ink, align='left', lh=1.15)
        page.text(cta, cx0, top + colh * 0.84, cw, colh * 0.14, W * 0.042, font='SansB', bg=look['accent'], colour=look['accent_ink'],
                  radius=999, part='cta')
    return page


def safe_zone_check(item, evidence):
    cat = catalogue()
    v = item['effective_snapshot']['callout']
    from static_ratios import ALL
    W, H = ALL[v['ratio']]
    sz = cat['safe_zone']
    zone = (W * sz['side'], H * sz['top'], W * (1 - sz['side']), H * (1 - sz['bottom']))
    face = v['plate'].get('face_roi')
    face_px = (W * face[0], H * face[1], W * (face[0] + face[2]), H * (face[1] + face[3])) if face else None
    bad = []
    for t in evidence.get('texts', []):
        x, y, w, h = t['box']
        if x < zone[0] - 1 or y < zone[1] - 1 or x + w > zone[2] + 1 or y + h > zone[3] + 1:
            bad.append(dict(text=t['text'], why='outside the safe zone', box=t['box']))
        if face_px and min(x + w, face_px[2]) > max(x, face_px[0]) and min(y + h, face_px[3]) > max(y, face_px[1]):
            bad.append(dict(text=t['text'], why='on the face', box=t['box']))
    return dict(status='FAIL' if bad else 'PASS', zone=[round(z) for z in zone], face=[round(f) for f in face_px] if face_px else None, failing=bad)


def render_batch(batch, rasterizer=None, engine=None):
    from diagnostic_render import crop_png, proof_sheet, aggregate
    from imagecheck import verify_image, read_dimensions
    from infographic_render import glyph_check, pixel_contrast, text_qa
    from lesson_models import digest
    from anim_compile import file_hash
    from static_ratios import ALL
    from textcheck import ocr
    bdir = Path(batch)
    manifest = read_json(bdir / 'batch.json')
    if manifest.get('mode') != 'callout' or manifest.get('route') != 'local':
        raise ValueError('callout render applies to local callout batches')
    engine = engine or ocr
    dest = bdir / 'stills'
    dest.mkdir(parents=True, exist_ok=True)

    def run(browser):
        result = read_json(dest / 'qa.json', {})
        for item in manifest['items']:
            v = item['effective_snapshot']['callout']
            bad = check(v)
            if bad:
                raise ValueError(item['id'] + ': ' + '; '.join(bad))
            page = page_for(item)
            doc = page.html()
            (dest / (item['id'] + '.html')).write_text(doc, encoding='utf-8')
            media = dest / (item['id'] + '.png')
            W, H = ALL[item['ratio']]
            if rasterizer:
                evidence = rasterizer(item, media, doc)
                contrast = evidence.get('contrast') or dict(status='PASS', method='test rasterizer')
            else:
                pw = browser.browser.new_page()
                try:
                    pw.set_viewport_size(dict(width=W, height=H))
                    pw.set_content(doc)
                    evidence = pw.evaluate('()=>window.diagMeasure()')
                    pw.screenshot(path=str(media))
                finally:
                    pw.close()
                evidence['clips'] = crop_png(browser, media, evidence['texts'], dest / (item['id'] + '.crops'))
                evidence['proof'] = proof_sheet(browser, evidence['clips'], dest / (item['id'] + '.proof.png'))
                evidence['glyphs'] = glyph_check(browser, media, evidence['texts'], doc, dest / (item['id'] + '.glyphs'),
                                                 alone_docs=[page.html(only=-1).replace('</body>', tx['html'] + '</body>')
                                                             for tx in evidence['texts']])   # the fitted string alone on the full backdrop
                contrast = pixel_contrast(browser, page, evidence, dest / (item['id'] + '.contrast'))
            technical = bool(verify_image(media).get('ok')) and read_dimensions(media) == (W, H)
            checks = dict(technical=dict(status='PASS' if technical else 'FAIL'),
                          layout=dict(status='FAIL' if evidence.get('overflow', True) else 'PASS', evidence=evidence),
                          safe_zone=safe_zone_check(item, evidence), contrast=contrast, provenance=dict(status='PASS', gate=[]),
                          text=text_qa(item, media, evidence, engine, evidence.get('glyphs')) if technical else dict(status='FAIL'))
            result[item['id']] = dict(checks, status=aggregate(checks), spec_sha256=digest(item), media_sha256=file_hash(media), credits=0,
                                      visual_review='pending', variant=v['id'], role=v['role'])
            write_json(dest / (item['id'] + '.layout.json'), evidence)
        write_json(dest / 'qa.json', result)
        return result

    with state_lock(bdir):
        if rasterizer:
            return run(None)
        from anim_render import ChromiumStates
        with ChromiumStates(bdir, check_music=False) as browser:
            return run(browser)


def album(batch):
    import html
    bdir = Path(batch)
    manifest = read_json(bdir / 'batch.json')
    qa = read_json(bdir / 'stills/qa.json', {})
    rows = []
    for item in manifest['items']:
        media = bdir / 'stills' / (item['id'] + '.png')
        q = qa.get(item['id'], {})
        v = item['effective_snapshot']['callout']
        rows.append(dict(id=item['id'], png=str(media) if media.is_file() else None, status=q.get('status', 'not rendered'), variant=v['id'],
                         role=v['role'], checks={k: q[k]['status'] for k in ('technical', 'layout', 'safe_zone', 'contrast', 'text') if k in q}))
    page = ''.join(f'<figure><img src="stills/{html.escape(r["id"])}.png" width="270"><figcaption>{html.escape(r["id"])} · {r["variant"]} · '
                   f'{r["role"]} · {r["status"]}</figcaption></figure>' for r in rows if r['png'])
    (bdir / 'album.html').write_text('<!doctype html><meta charset="utf-8"><body style="font-family:sans-serif;display:flex;flex-wrap:wrap;gap:16px">'
                                     + page + '</body>', encoding='utf-8')
    return dict(batch_id=manifest['batch_id'], album=str(bdir / 'album.html'), items=rows)


# ---------------------------------------------------------------- CLI


def cmd(a):
    try:
        if a.action == 'structures':
            cat = catalogue()
            result = dict(structures=cat['structures'], roles=cat['roles'], limits=cat['limits'], safe_zone=cat['safe_zone'],
                          excluded_hooks=cat['excluded_hooks'])
        elif a.action == 'candidates':
            result = [dict(variant(c['id']), problems=check(variant(c['id']))) for c in catalogue()['candidates']]
        elif a.action == 'variants':
            result = variants(a.n, a.cta)
        elif a.action == 'drafts':
            result = drafts()
        elif a.action == 'show':
            v = variant(a.id, a.cta)
            result = dict(variant=v, problems=check(v), prompt=prompt(v))
        elif a.action == 'plan':
            ids = [x.strip() for x in a.ids.split(',') if x.strip()] if a.ids else [v['id'] for v in variants(4, a.cta)['variants']]
            result = plan(ids, a.out, a.state, a.cta)
        elif a.action == 'render':
            result = render_batch(a.batch)
        elif a.action == 'album':
            result = album(a.batch)
        elif a.action == 'verdict':
            from infographic_render import verdict
            result = verdict(a.batch, a.id, a.value, a.reviewer, a.reason, a.confirm_text)
        else:
            raise ValueError('unknown action')
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(str(exc), file=sys.stderr)
        return 3


def register(sp, common):
    p = sp.add_parser('callout', help="lesson 15: audience callout statics (WE'RE LOOKING FOR / TO THE / WANTED) on approved photos; local exact text, 0 credits")
    sub = p.add_subparsers(dest='action', required=True)
    helps = {'structures': 'callout structures A–D, variant roles, word limits, safe zone, excluded hooks',
             'candidates': 'every preset candidate with its exact strings, plate and problems',
             'variants': 'pick N variants with distinct roles, each pair differing in at least three ways',
             'drafts': "structure A/D callouts built from approved audience hooks — drafts for Max's approval only",
             'show': 'one candidate: strings, plate, problems and the lesson-format prompt',
             'plan': 'save the chosen variants as a local callout batch',
             'render': 'draw with Chromium on the approved photo, then layout, safe-zone, pixel-contrast and text checks',
             'album': 'rendered PNGs with their checks, one local HTML page',
             'verdict': 'human verdict bound to the PNG SHA-256'}
    for action, text in helps.items():
        s = sub.add_parser(action, help=text)
        common(s)
        s.set_defaults(fn=cmd)
        if action in ('variants', 'show', 'plan'):
            s.add_argument('--cta', help='another bank CTA of at most four words (default: the first bank CTA)')
        if action == 'variants':
            s.add_argument('--n', type=int, default=4, help='number of variants (lesson default 4)')
        if action == 'show':
            s.add_argument('--id', required=True, help='candidate ID, e.g. CO1')
        if action == 'plan':
            s.add_argument('--ids', help='comma-separated candidate IDs (default: the four chosen by variants)')
        if action in ('render', 'album', 'verdict'):
            s.add_argument('--batch', required=True, help='callout batch directory')
        if action == 'verdict':
            s.add_argument('--id', required=True, help='item ID')
            s.add_argument('--value', required=True, choices=('approve', 'reject', 'rework'), help='human verdict')
            s.add_argument('--reviewer', required=True, help='human reviewer, never an agent')
            s.add_argument('--reason', default='', help='why')
            s.add_argument('--confirm-text', action='store_true', help='the human read every string on this PNG (only for UNVERIFIED text)')
