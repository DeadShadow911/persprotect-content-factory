# -*- coding: utf-8 -*-
"""Lesson 13: infographic / chart / diagram by reference.

Every string on the picture has a provenance and is verified — nothing is composed.
"""
from __future__ import annotations

from copy import deepcopy
import json
import re
from pathlib import Path
import sys

from core import HERE, read_json, write_json, state_lock, now_iso, unattended
from prompt_builder import load_presets
import diagnostic_quiz as Q
from diagnostic_render import attr, contrast
import diagnostics
import lint
import static_ratios
import textcheck as TC
from lessons_static import save_items
from lesson_models import digest

CATALOGUE = HERE / 'presets/infographics.json'
AGENT = diagnostics.AGENT


def catalogue():
    data = read_json(CATALOGUE, None)
    if not isinstance(data, dict) or data.get('version') != 1:
        raise ValueError('presets/infographics.json missing or wrong version')
    return data


def _funnel_question(funnel_id, qid):
    """Return the question dict; raises on missing."""
    return Q.question(funnel_id, qid)


def _hook(presets, hid):
    """Return the hook dict by id or None."""
    hooks = presets.get('hooks', [])
    for h in hooks:
        if h.get('id') == hid:
            if h.get('use') is False:
                return None
            return h
    return None


def _hook_by_text(presets, text):
    """Return the hook dict matching text case-insensitively."""
    hooks = presets.get('hooks', [])
    key = text.casefold().strip()
    for h in hooks:
        if h.get('text', '').casefold().strip() == key:
            if h.get('use') is False:
                return None
            return h
    return None


def _truth_words(cat):
    """Return the truth phrase from the catalogue."""
    return cat.get('truth_words', {}).get('phrase', '')


def _product_truth(presets):
    """Return the what_it_is string from product_truth."""
    return presets.get('product_truth', {}).get('what_it_is', '')


def _resolve_source_text(source, presets=None):
    """Resolve a {text, source} dict: return (text, source_label, ok, reason).
    source_label is the provenance key for grouping."""
    if presets is None:
        presets = load_presets()
    cat = catalogue()
    txt = source.get('text', '')
    src = source.get('source', '')
    
    if src.startswith('quiz:'):
        parts = src.split(':')
        if len(parts) != 3:
            return (txt, src, False, f'invalid quiz source: {src}')
        f, qid = parts[1], parts[2]
        try:
            q = Q.question(f, qid)
        except ValueError as e:
            return (txt, src, False, str(e))
        # text must equal question text or exactly one of its options
        all_ok = [q['text']] + q.get('options', [])
        if txt not in all_ok:
            return (txt, src, False, f'"{txt}" not found in quiz:{f}:{qid} (expected one of {all_ok})')
        return (txt, src, True, '')
    
    elif src.startswith('hook:'):
        hid = src[5:]
        h = _hook(presets, hid) if hid else None
        if h is None:
            # try by text
            h = _hook_by_text(presets, txt)
            if h is None:
                return (txt, src, False, f'hook {hid} not found or use=False')
        hook_text = h['text']
        if h.get('id') != hid:
            return (txt, src, False, f'hook {hid} not found or use=False')
        # the whole hook, or a verbatim fragment of it; only the fragment's first letter may differ in case
        variants = {txt, txt[:1].lower() + txt[1:], txt[:1].upper() + txt[1:]} if txt else set()
        if not any(v and v in hook_text for v in variants):
            return (txt, src, False, f'"{txt}" does not match hook:{hid} text')
        return (txt, src, True, '')
    
    elif src.startswith('truth:'):
        what = src[6:]  # e.g. 'what_it_is'
        tw = _truth_words(cat)
        pt = _product_truth(presets)
        if tw and txt.casefold() not in tw.casefold():
            return (txt, src, False, f'"{txt}" not found in truth_words.phrase')
        if what in presets.get('product_truth', {}):
            pt_value = presets['product_truth'][what]
            if txt.casefold() not in pt_value.casefold():
                return (txt, src, False, f'"{txt}" not found in product_truth.{what}')
        return (txt, src, True, '')
    
    else:
        return (txt, src, False, f'unknown source type: {src}')


def _hook_fragments(hook_text):
    """Return possible fragment strings from a hook text."""
    fragments = [hook_text]
    # Also return each sentence/phrase
    for sep in ['.', '?', '!', ',']:
        parts = hook_text.split(sep)
        for p in parts:
            p = p.strip()
            if p:
                fragments.append(p)
    return fragments


def text_check_resolve(text_spec, presets=None):
    """resolve a single text+source spec, return dict with text, source, ok, reason."""
    if presets is None:
        presets = load_presets()
    txt = text_spec.get('text', '')
    src = text_spec.get('source', '')
    t, s, ok, reason = _resolve_source_text(text_spec, presets)
    return dict(text=t, source=s, ok=ok, reason=reason)


def resolve(slot):
    """dict(text, source, ok: bool, reason) for one {text, source} slot."""
    return text_check_resolve(slot)


def fact(fid):
    """Return fact dict plus ok, reason (quote check)."""
    cat = catalogue()
    facts = cat.get('facts', {})
    f = facts.get(fid)
    if f is None:
        return dict(ok=False, reason=f'fact {fid} not found')
    
    # Quote check: dossier path from catalogue, parent = HERE.parent
    dossier_rel = cat.get('dossier', '')
    # the preset path is relative to factory/ (HERE)
    dossier_path = (HERE / dossier_rel).resolve() if dossier_rel else None
    
    if dossier_path and dossier_path.is_file():
        line_no = f.get('dossier_line', 0)
        quotes = f.get('quotes', [])
        try:
            lines = dossier_path.read_text(encoding='utf-8').splitlines()
            if line_no < 1 or line_no > len(lines):
                return dict(**f, ok=False, reason=f'dossier line {line_no} out of range (1-{len(lines)})')
            dossier_line = lines[line_no - 1]
            for q in quotes:
                if q not in dossier_line:
                    return dict(**f, ok=False, reason=f'quote "{q}" not found in dossier line {line_no}')
        except (OSError, UnicodeDecodeError) as e:
            return dict(**f, ok=False, reason=f'cannot read dossier: {e}')
    else:
        # File doesn't exist - refuse
        return dict(**f, ok=False, reason=f'dossier file not found: {dossier_rel}')
    
    return dict(**f, ok=True, reason='')


def _source_label(hook_source, fact_ids, presets):
    """Build source label: 'Source: ...' from hook attribution and fact sources."""
    cat = catalogue()
    sources = []
    
    # hook attribution
    if hook_source and hook_source.startswith('hook:'):
        hid = hook_source[5:]
        h = _hook(presets, hid) if hid else None
        if h and h.get('attribution'):
            sources.append(h['attribution'])
    
    # fact sources
    facts = cat.get('facts', {})
    for fid in fact_ids:
        f = facts.get(fid, {})
        if f.get('source'):
            if f['source'] not in sources:
                sources.append(f['source'])
    
    if sources:
        return 'Source: ' + '; '.join(sources)
    return None


def texts(idea, cta):
    """Ordered list of dict(role, text, source) for all text on the image.
    Draw order: title, subtitle, rows (each row), axes (caption_x, low_x, high_x, caption_y, low_y, high_y),
    center, facts (value + label per fact), source, cta.
    """
    presets = load_presets()
    result = []
    
    # Title
    t = idea.get('title', {})
    if t.get('text'):
        result.append(dict(role='title', text=t['text'], source=t.get('source', '')))
    
    # Subtitle
    s = idea.get('subtitle', {})
    if s.get('text'):
        result.append(dict(role='subtitle', text=s['text'], source=s.get('source', '')))
    
    # Rows
    for row in idea.get('rows', []):
        if row.get('text'):
            result.append(dict(role='row', text=row['text'], source=row.get('source', '')))
    
    # Axes
    axes = idea.get('axes', {})
    for axis_key in ('x', 'y'):
        axis = axes.get(axis_key, {})
        if axis.get('caption', {}).get('text'):
            result.append(dict(role=f'axis_caption_{axis_key}', text=axis['caption']['text'],
                               source=axis['caption'].get('source', '')))
        if axis.get('low', {}).get('text'):
            result.append(dict(role=f'axis_low_{axis_key}', text=axis['low']['text'],
                               source=axis['low'].get('source', '')))
        if axis.get('high', {}).get('text'):
            result.append(dict(role=f'axis_high_{axis_key}', text=axis['high']['text'],
                               source=axis['high'].get('source', '')))
    
    # Center (venn)
    center = idea.get('center', {})
    if center.get('text'):
        result.append(dict(role='center', text=center['text'], source=center.get('source', '')))
    
    # Facts
    cat = catalogue()
    facts = cat.get('facts', {})
    for fid in idea.get('facts', []):
        f = facts.get(fid, {})
        if f.get('value'):
            result.append(dict(role='fact_value', text=f['value'], source=fid))
        if f.get('label'):
            result.append(dict(role='fact_label', text=f['label'], source=fid))
    
    # Source line
    src_label = _source_label(idea.get('title', {}).get('source', ''), idea.get('facts', []), presets)
    if src_label:
        result.append(dict(role='source', text=src_label, source='composed'))
    
    # CTA
    if cta:
        result.append(dict(role='cta', text=cta, source='bank'))
    
    return result


def copy_of(idea, cta):
    """Build the lint/OCR copy dict: hook=title, sub=subtitle, labels=[other strings], cta=cta."""
    presets = load_presets()
    title_text = idea.get('title', {}).get('text', '')
    subtitle_text = idea.get('subtitle', {}).get('text', '') or None
    
    labels = []
    for row in idea.get('rows', []):
        if row.get('text'):
            labels.append(row['text'])
    
    axes = idea.get('axes', {})
    for axis_key in ('x', 'y'):
        axis = axes.get(axis_key, {})
        if axis.get('caption', {}).get('text'):
            labels.append(axis['caption']['text'])
        if axis.get('low', {}).get('text'):
            labels.append(axis['low']['text'])
        if axis.get('high', {}).get('text'):
            labels.append(axis['high']['text'])
    
    center = idea.get('center', {})
    if center.get('text'):
        labels.append(center['text'])
    
    cat = catalogue()
    facts = cat.get('facts', {})
    for fid in idea.get('facts', []):
        f = facts.get(fid, {})
        if f.get('value'):
            labels.append(f['value'])
        if f.get('label'):
            labels.append(f['label'])
    
    src_label = _source_label(idea.get('title', {}).get('source', ''), idea.get('facts', []), presets)
    if src_label:
        labels.append(src_label)
    
    return dict(hook=title_text, sub=subtitle_text, labels=labels, cta=cta)


def gate(idea, cta):
    """Return list of problem strings (empty = OK)."""
    presets = load_presets()
    cat = catalogue()
    problems = []
    
    # 1. Provenance check for all text sources
    title = idea.get('title', {})
    if title.get('text'):
        r = text_check_resolve(title, presets)
        if not r.get('ok'):
            problems.append(f"title: {r.get('reason', 'unknown')}")
    
    subtitle = idea.get('subtitle', {})
    if subtitle.get('text'):
        r = text_check_resolve(subtitle, presets)
        if not r.get('ok'):
            problems.append(f"subtitle: {r.get('reason', 'unknown')}")
    
    for i, row in enumerate(idea.get('rows', [])):
        if row.get('text'):
            r = text_check_resolve(row, presets)
            if not r.get('ok'):
                problems.append(f"row[{i}]: {r.get('reason', 'unknown')}")
    
    axes = idea.get('axes', {})
    for axis_key in ('x', 'y'):
        axis = axes.get(axis_key, {})
        for part_key in ('caption', 'low', 'high'):
            part = axis.get(part_key, {})
            if part.get('text'):
                r = text_check_resolve(part, presets)
                if not r.get('ok'):
                    problems.append(f"axis_{axis_key}_{part_key}: {r.get('reason', 'unknown')}")
    
    center = idea.get('center', {})
    if center.get('text'):
        r = text_check_resolve(center, presets)
        if not r.get('ok'):
            problems.append(f"center: {r.get('reason', 'unknown')}")
    
    # 2. Facts
    fact_ids = idea.get('facts', [])
    for fid in fact_ids:
        f_result = fact(fid)
        if not f_result.get('ok'):
            problems.append(f"fact {fid}: {f_result.get('reason', 'unknown')}")
    
    # 3. CTA check
    funnels = [idea.get('funnel', '')] if idea.get('funnel') else []
    if cta:
        if not diagnostics.cta_allowed(presets, cta, funnels):
            problems.append(f"CTA '{cta}' not allowed for funnels {funnels}")
    
    # 4. Lint check
    copy = copy_of(idea, cta)
    title_src = idea.get('title', {}).get('source', '')
    hook_meta = None
    if title_src.startswith('hook:'):
        hid = title_src[5:]
        h = _hook(presets, hid) if hid else None
        if h:
            hook_meta = h
    guardrails = presets.get('guardrails', {})
    lint_issues = lint.lint_item(copy, hook_meta, guardrails)
    blocks = [i for i in lint_issues if i.get('level') == 'block']
    if blocks:
        for b in blocks:
            problems.append(f"lint block: {b.get('rule')}: {b.get('text', '')[:60]}")
    
    # 5. Row count: for data skeletons use facts count; quadrant_map uses axes; otherwise use rows
    skeleton_id = idea.get('skeleton', '')
    skeletons = cat.get('skeletons', {})
    skel = skeletons.get(skeleton_id)
    if skel:
        row_range = skel.get('rows', [0, 999])
        if skeleton_id == 'quadrant_map':
            # Quadrant_map uses axes, not rows; count axis labels (low + high for x and y)
            count = len([a for ax in ('x', 'y') for a in ['low', 'high'] if idea.get('axes', {}).get(ax, {}).get(a, {}).get('text')])
        elif skel.get('data_shapes') or skel.get('family') == 'data':
            count = len(idea.get('facts', []))
        else:
            count = len(idea.get('rows', []))
        if count < row_range[0] or count > row_range[1]:
            problems.append(f"{'fact' if skel.get('data_shapes') or skel.get('family') == 'data' else 'row'} count {count} outside skeleton {skeleton_id} range {row_range}")
    else:
        problems.append(f"unknown skeleton: {skeleton_id}")
    
    # 6. Skeleton needs: donut_stat needs facts with percent, bar_compare needs facts with amount
    fact_data_needs = {
        'donut_stat': 'percent',
        'bar_compare': 'amount',
    }
    need = fact_data_needs.get(skeleton_id)
    if need:
        facts_dict = cat.get('facts', {})
        for fid in fact_ids:
            f = facts_dict.get(fid, {})
            if need not in f:
                problems.append(f"skeleton {skeleton_id} needs facts with '{need}', fact {fid} lacks it")
    
    # 7. big_numbers needs 2-4 facts
    if skeleton_id == 'big_numbers':
        if len(fact_ids) < 2 or len(fact_ids) > 4:
            problems.append(f"big_numbers needs 2-4 facts, got {len(fact_ids)}")
    
    # 8. quadrant_map needs axes
    if skeleton_id == 'quadrant_map':
        if not axes.get('x', {}).get('caption', {}).get('text'):
            problems.append('quadrant_map needs x axis caption')
        if not axes.get('y', {}).get('caption', {}).get('text'):
            problems.append('quadrant_map needs y axis caption')
    
    # 9. palette check
    palette_id = idea.get('palette', '')
    if palette_id and palette_id not in cat.get('palettes', {}):
        problems.append(f"unknown palette: {palette_id}")
    
    # 10. angle check (just for completeness)
    if not idea.get('angle'):
        problems.append('missing angle')
    if not idea.get('funnel'):
        problems.append('missing funnel')
    
    return problems


def prompt(idea, ratio, cta):
    """Build the English prompt dict for ChatGPT image generation."""
    cat = catalogue()
    presets = load_presets()
    skeleton_id = idea.get('skeleton', '')
    skeletons = cat.get('skeletons', {})
    skel = skeletons.get(skeleton_id, {})
    palette_id = idea.get('palette', '')
    palettes = cat.get('palettes', {})
    pal = palettes.get(palette_id, {})
    
    sections = []
    
    # Title section
    title_text = idea.get('title', {}).get('text', '')
    subtitle_text = idea.get('subtitle', {}).get('text', '')
    title_section = f'An educational infographic poster titled "{title_text}".'
    if subtitle_text:
        title_section += f' Subtitle: "{subtitle_text}".'
    sections.append(title_section)
    
    # Skeleton section: the structure of the reference, then every label exactly, in drawing order
    structure_en = skel.get('structure_en', '')
    skeleton_section = structure_en[:1].upper() + structure_en[1:] + '.'
    row_texts = [r['text'] for r in idea.get('rows', []) if r.get('text')]
    if row_texts:
        order = {'level_ladder': 'from the lowest level to the highest', 'pyramid': 'from the bottom layer to the top',
                 'ridgeline': 'from the top row down', 'venn': 'one per circle'}.get(skeleton_id, 'in this order')
        skeleton_section += f' Labels {order}: ' + '; '.join(f'"{t}"' for t in row_texts) + '.'
    axes = idea.get('axes', {})
    for axis_key, name, ends in (('x', 'Horizontal axis', ('left', 'right')), ('y', 'Vertical axis', ('bottom', 'top'))):
        axis = axes.get(axis_key, {})
        if axis.get('low', {}).get('text') and axis.get('high', {}).get('text'):
            caption = axis.get('caption', {}).get('text')
            skeleton_section += (f' {name}' + (f' captioned "{caption}"' if caption else '') +
                                 f': "{axis["low"]["text"]}" at the {ends[0]} end, "{axis["high"]["text"]}" at the {ends[1]} end.')
    center = idea.get('center', {})
    if center.get('text'):
        skeleton_section += f' Where all circles meet: "{center["text"]}".'
    sections.append(skeleton_section)

    # Sections: what lies in each part (figures, numbers with their labels)
    parts = []
    if idea.get('figures'):
        parts.append('In each zone ONE simplified neutral schematic figure (a phone with call waves, a stack of listing sheets), no text inside it')
    cat_facts = cat.get('facts', {})
    for fid in idea.get('facts', []):
        f = cat_facts.get(fid, {})
        if f.get('value'):
            parts.append(f'the number "{f["value"]}" with the label "{f.get("label", "")}"')
    sections.append(('; '.join(parts)[:1].upper() + '; '.join(parts)[1:] + '.') if parts else '')

    # Style section
    look = pal.get('look_en', '').rstrip('.')
    sections.append(look[:1].upper() + look[1:] + '; light dotted axes only, fewer data points, more whitespace.')

    # Composition section
    sections.append('Composition: ' + '; '.join(cat.get('composition_en', [])) + '.')

    # CTA section
    sections.append(f'Bottom centre button, exactly: "{cta}".')

    # Source section
    src_label = _source_label(idea.get('title', {}).get('source', ''), idea.get('facts', []), presets)
    sections.append(f'Small source line above the button, exactly: "{src_label}".' if src_label else '')

    # Format section
    rw, rh = (int(x) for x in ratio.split(':'))
    shape = 'vertical' if rh > rw else 'horizontal' if rw > rh else 'square'
    sections.append(cat.get('format_en', '{ratio}').replace('{ratio}', f'{shape} {ratio}') + '.')

    # All text strings for the "exactly these strings" ending
    all_texts_obj = texts(idea, cta)
    all_strings = [t['text'] for t in all_texts_obj if t['text']]
    text_list = '; '.join(f'"{t}"' for t in all_strings)
    
    # Build prompt text
    prompt_text = '\n'.join(s for s in sections if s)
    prompt_text += f'\nText on the image, exactly these strings and nothing else: {text_list}'
    
    return dict(sections=sections, text=prompt_text)


def refine(idea, ops):
    """Return new idea (deep copy), ops subset of {'less', 'figures'}."""
    result = deepcopy(idea)
    cat = catalogue()
    ref = cat.get('refine', {})
    notes = []
    
    if 'less' in ops:
        less_conf = ref.get('less', {})
        max_rows = less_conf.get('max_rows', 4)
        drop_facts_beyond = less_conf.get('drop_facts_beyond', 2)
        rows = result.get('rows', [])
        fact_ids = result.get('facts', [])
        
        if len(rows) > max_rows:
            # Trim to max_rows keeping first and last, dropping from middle
            # We need to drop (len(rows) - max_rows) rows from the middle
            to_drop = len(rows) - max_rows
            # Keep first, then choose max_rows - 2 from middle (or 0 if max_rows < 2)
            middle_keep_count = max(0, max_rows - 2)
            if middle_keep_count > 0:
                # Pick evenly spaced rows from middle (excl first and last)
                middle = rows[1:-1]
                step = max(1, len(middle) // middle_keep_count)
                kept_middle = [middle[min(i * step, len(middle) - 1)] for i in range(middle_keep_count)]
                new_rows = [rows[0]] + kept_middle + [rows[-1]]
            else:
                new_rows = [rows[0]] + ([] if max_rows == 1 else [rows[-1]])
            new_rows = new_rows[:max_rows]  # ensure exactly max_rows
            result['rows'] = new_rows
            notes.append(f'rows reduced to {len(new_rows)} (keeping first and last)')
        
        # Drop facts beyond drop_facts_beyond, but never below skeleton minimum
        skeleton_id = result.get('skeleton', '')
        skeletons = cat.get('skeletons', {})
        skel = skeletons.get(skeleton_id, {})
        skel_rows = skel.get('rows', [0, 999])
        
        if len(fact_ids) > drop_facts_beyond:
            # Check if dropping would go below minimum
            min_needed = 0
            if skeleton_id == 'big_numbers':
                min_needed = 2
            elif skeleton_id == 'donut_stat':
                min_needed = 1
            remaining = drop_facts_beyond
            if remaining >= min_needed or len(fact_ids) <= drop_facts_beyond:
                result['facts'] = fact_ids[:drop_facts_beyond]
                notes.append(f'facts reduced to {drop_facts_beyond}')
            else:
                notes.append('skip: dropping facts would go below skeleton minimum')
    
    if 'figures' in ops:
        result['figures'] = True
        notes.append('figures enabled')
    
    result['refined'] = list(ops)
    result['notes'] = notes
    return result




def idea_pool(ideas_file=None):
    """Preset ideas, or the ideas of a JSON file (a list, or {"ideas": [...]}) — e.g. an LLM answer checked by `import`."""
    if not ideas_file:
        return catalogue().get('ideas', [])
    data = json.loads(Path(ideas_file).read_text(encoding='utf-8-sig'))
    data = data.get('ideas', []) if isinstance(data, dict) else data
    if not isinstance(data, list) or not all(isinstance(i, dict) for i in data):
        raise ValueError('ideas file must hold a JSON list of idea objects')
    return data


def default_cta(presets, funnel):
    """Default CTA: first pool value with source='bank'."""
    pool = diagnostics.cta_pool(presets, [funnel])
    for p in pool:
        if p.get('source') == 'bank':
            return p['value']
    return pool[0]['value'] if pool else ''


def ideas(n=5, pool=None):
    """Choose n ideas maximising difference.
    Returns dict(ideas=[card...], diversity=..., refused=[...]).
    """
    presets = load_presets()
    cat = catalogue()
    
    candidates = pool or cat.get('ideas', [])
    
    # Filter candidates that pass gate with default CTA
    passing = []
    refused = []
    for c in candidates:
        cta_val = default_cta(presets, c.get('funnel', ''))
        problems = gate(c, cta_val)
        if problems:
            refused.append(dict(id=c.get('id', ''), problems=problems))
        else:
            passing.append(c)
    
    if not passing:
        return dict(ideas=[], diversity={}, refused=refused)
    
    # Greedy selection
    weights = cat.get('diversity', {}).get('weights', {})
    skeletons = cat.get('skeletons', {})
    
    def score(candidate, chosen):
        score_val = 0
        for key, w in weights.items():
            if key == 'skeleton':
                val = candidate.get('skeleton', '')
            elif key == 'family':
                skel = skeletons.get(candidate.get('skeleton', ''), {})
                val = skel.get('family', '')
            elif key == 'palette':
                val = candidate.get('palette', '')
            elif key == 'angle':
                val = candidate.get('angle', '')
            elif key == 'funnel':
                val = candidate.get('funnel', '')
            else:
                continue
            if all(c.get(key if key != 'family' else 'skeleton', '') != val and
                   (key != 'family' or skeletons.get(c.get('skeleton', ''), {}).get('family', '') != val)
                   for c in chosen):
                score_val += w
        return score_val
    
    chosen = [passing[0]]
    remaining = passing[1:]
    
    while len(chosen) < n and remaining:
        scored = [(r, score(r, chosen)) for r in remaining]
        scored.sort(key=lambda x: (-x[1], passing.index(x[0])))  # tie-break: list order
        best = scored[0][0]
        chosen.append(best)
        remaining.remove(best)
    
    # Build cards
    cards = []
    diversity = dict(skeletons=0, families=0, palettes=0, angles=0, funnels=0)
    seen_skels = set()
    seen_fams = set()
    seen_pals = set()
    seen_angs = set()
    seen_funs = set()
    
    for c in chosen:
        cta_val = default_cta(presets, c.get('funnel', ''))
        txts = texts(c, cta_val)
        cta_val_for_prompt = cta_val
        prom = prompt(c, cat.get('default_ratio', '4:5'), cta_val_for_prompt)
        skel = skeletons.get(c.get('skeleton', ''), {})
        
        card = dict(
            id=c.get('id', ''),
            name_ru=c.get('name_ru', ''),
            skeleton=c.get('skeleton', ''),
            like_ref=skel.get('like_ref', ''),
            structure_en=skel.get('structure_en', ''),
            palette=c.get('palette', ''),
            angle=c.get('angle', ''),
            funnel=c.get('funnel', ''),
            texts=txts,
            prompt=prom['text']
        )
        cards.append(card)
        
        seen_skels.add(c.get('skeleton', ''))
        seen_fams.add(skel.get('family', ''))
        seen_pals.add(c.get('palette', ''))
        seen_angs.add(c.get('angle', ''))
        seen_funs.add(c.get('funnel', ''))
    
    diversity = dict(
        skeletons=len(seen_skels),
        families=len(seen_fams),
        palettes=len(seen_pals),
        angles=len(seen_angs),
        funnels=len(seen_funs)
    )
    
    return dict(ideas=cards, diversity=diversity, refused=refused)


def brief_text(funnels=None):
    """Build the lesson's dialogue request for PersProtect, English."""
    presets = load_presets()
    cat = catalogue()
    
    lines = []
    lines.append('Here are reference ad creatives (infographics). Remake them for PersProtect,')
    lines.append('a US subscription that makes a person harder to find and harder to target.')
    lines.append('Propose 5 different idea-prompts. Change the meaning to my topic but keep')
    lines.append('the visual style and the density / complexity of the structure.')
    lines.append('Make all 5 ideas as different as possible.')
    lines.append('')
    lines.append('Use ONLY these strings, verbatim:')
    
    # Group by source
    # Quiz questions and options of the funnels
    funnels_list = funnels or sorted({i.get('funnel') for i in cat.get('ideas', []) if i.get('funnel')})
    if funnels_list:
        for f in funnels_list:
            try:
                qs = Q.funnel(f)['questions']
                lines.append(f'')
                lines.append(f'— From quiz funnel {f}:')
                for q in qs:
                    lines.append(f'  Question: "{q["text"]}"')
                    for opt in q.get('options', []):
                        lines.append(f'  Option: "{opt}"')
            except ValueError:
                pass
    
    # Data/proof hooks with attribution
    hooks = presets.get('hooks', [])
    data_hooks = [h for h in hooks if h.get('use', True) and h.get('attribution')]
    if data_hooks:
        lines.append('')
        lines.append('— Data/proof hooks (with attribution):')
        for h in data_hooks:
            lines.append(f'  "{h["text"]}" — {h.get("attribution", "")}')
    
    # Facts
    facts = cat.get('facts', {})
    if facts:
        lines.append('')
        lines.append('— Bank facts (value + label + source):')
        for fid, f in facts.items():
            lines.append(f'  {fid}: "{f["value"]}" — "{f.get("label", "")}" (Source: {f.get("source", "")})')
    
    # Truth words
    tw = cat.get('truth_words', {}).get('phrase', '')
    if tw:
        lines.append('')
        lines.append(f'— Truth words: "{tw}"')
    
    # Idea schema
    sample_idea = cat.get('ideas', [{}])[0]
    schema_keys = list(sample_idea.keys())
    lines.append('')
    lines.append('Answer as JSON: a list of ideas in this schema:')
    lines.append(json.dumps(schema_keys))
    lines.append('Each idea must have: id (like "IGxx"), name_ru, skeleton, angle, funnel, palette, title (text+source), rows (array of text+source), optional subtitle, optional axes, optional center, optional facts array, optional figures boolean.')
    
    return '\n'.join(lines)


def import_ideas(path):
    """Read a JSON list of ideas (LLM answer), return dict(accepted=[ids], refused=[{id, problems}])."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(data, list):
        data = data.get('ideas', data) if isinstance(data, dict) else data
    
    accepted = []
    refused = []
    
    for idea in data:
        iid = idea.get('id', '')
        cta_val = default_cta(load_presets(), idea.get('funnel', ''))
        problems = gate(idea, cta_val)
        if problems:
            refused.append(dict(id=iid, problems=problems))
        else:
            accepted.append(iid)
    
    return dict(accepted=accepted, refused=refused)


def plan(idea_id, ratio='4:5', route='local', ops=(), cta=None, ideas_file=None, out=None, state=None):
    """Plan one infographic item and save it."""
    if route == 'generated':
        raise ValueError('generated route: prompt only — show it with infographic show; sending to a generator is not wired yet')
    
    presets = load_presets()
    cat = catalogue()
    
    # Find the idea (preset ideas, or the checked ideas of a file)
    all_ideas = idea_pool(ideas_file)
    idea = next((i for i in all_ideas if i.get('id') == idea_id), None)
    if idea is None:
        raise ValueError(f'idea {idea_id} not found')
    
    # Apply refine ops if any
    if ops:
        idea = refine(idea, ops)
    
    # Determine CTA
    funnel = idea.get('funnel', '')
    if cta is None:
        cta = default_cta(presets, funnel)
    
    # Gate
    problems = gate(idea, cta)
    if problems:
        raise ValueError(f'idea {idea_id} fails gate: ' + '; '.join(problems))
    
    # Build text list
    txts = texts(idea, cta)
    
    # Build copy
    copy = copy_of(idea, cta)
    
    # Build prompt
    prom = prompt(idea, ratio, cta)
    
    # Hook meta
    title_src = idea.get('title', {}).get('source', '')
    hook_meta = None
    hook_id = None
    if title_src.startswith('hook:'):
        hook_id = title_src[5:]
        h = _hook(presets, hook_id)
        if h:
            hook_meta = h
    
    # Source label
    src_label = _source_label(title_src, idea.get('facts', []), presets)
    
    # Build item
    item = dict(
        angle=idea.get('angle', ''),
        format='infographic',
        persona=None,
        style=idea.get('palette', ''),
        scene=None,
        emotion=None,
        ratio=ratio,
        hook=idea.get('title', {}).get('text', ''),
        hook_id=hook_id,
        copy=copy,
        awareness=None,
        refs=[],
        brand='off',
        prompt=prom['text'],
        kind='infographic',
        route=route,
        lesson='L13',
        effective_snapshot={
            'infographic': {
                **idea,
                'texts': txts,
                'cta': cta,
                'ratio': ratio,
            }
        },
        reroll=False,
        same_prompt=False,
        changed={},
        locked=['hook', 'copy'],
        funnel=funnel,
        risk_flags=[],
        model='local_chromium',
        params={},
        est_credits=0,
        provider='local',
        render_command='infographic render',
    )
    
    item['copy_lines'] = TC.expected_strings(item)
    
    # Save
    batch = save_items([item], out, state, 'infographic', lesson='L13', route=route, infographic_plan=dict(
        idea_id=idea_id, ratio=ratio, cta=cta, ops=list(ops)
    ))
    
    # Return batch dict plus next command
    bdir = Path(out) / batch['batch_id']
    return dict(batch=batch, next=f'python factory.py infographic render --batch {bdir}')


# ---------- CLI ----------

def _print_json(data):
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


def _err_exit(msg):
    print(msg, file=sys.stderr)
    return 3


def cmd(a):
    try:
        presets = load_presets()
        cat = catalogue()
        
        if a.action == 'refs':
            result = dict(
                skeletons={k: dict(title_ru=v.get('title_ru', ''), like_ref=v.get('like_ref', ''),
                                   structure_en=v.get('structure_en', ''), rows=v.get('rows', []),
                                   family=v.get('family', '')) for k, v in cat.get('skeletons', {}).items()},
                lesson_refs=cat.get('lesson_refs', []),
                palettes={k: dict(title_ru=v.get('title_ru', ''), look_en=v.get('look_en', '')) for k, v in cat.get('palettes', {}).items()}
            )
            return _print_json(result)
        
        elif a.action == 'ideas':
            n = getattr(a, 'n', 5)
            pool = None
            if a.file:
                data_json = json.loads(Path(a.file).read_text(encoding='utf-8'))
                if isinstance(data_json, list):
                    pool = data_json
                elif isinstance(data_json, dict):
                    pool = data_json.get('ideas', data_json.get('pool'))
            result = ideas(n=n, pool=pool)
            return _print_json(result)
        
        elif a.action == 'show':
            iid = a.idea
            ratio = getattr(a, 'ratio', cat.get('default_ratio', '4:5'))
            ops_raw = getattr(a, 'refine', '')
            ops = [x.strip() for x in ops_raw.split(',') if x.strip()] if ops_raw else ()
            cta_val = getattr(a, 'cta', None)
            
            all_ideas = idea_pool(getattr(a, 'file', None))
            idea = next((i for i in all_ideas if i.get('id') == iid), None)
            if idea is None:
                return _err_exit(f'idea {iid} not found')
            
            if ops:
                idea = refine(idea, ops)
            
            funnel = idea.get('funnel', '')
            if cta_val is None:
                cta_val = default_cta(presets, funnel)
            
            problems = gate(idea, cta_val)
            txts = texts(idea, cta_val)
            prom = prompt(idea, ratio, cta_val)
            cp = copy_of(idea, cta_val)
            
            result = dict(
                id=idea.get('id'),
                name_ru=idea.get('name_ru'),
                skeleton=idea.get('skeleton'),
                palette=idea.get('palette'),
                angle=idea.get('angle'),
                funnel=idea.get('funnel'),
                gate=problems,
                gate_status='PASS' if not problems else 'FAIL',
                texts=txts,
                copy=cp,
                prompt=prom,
            )
            if ops:
                result['refined'] = list(ops)
                result['notes'] = idea.get('notes', [])
            return _print_json(result)
        
        elif a.action == 'brief':
            funnels = getattr(a, 'funnel', None)
            result = brief_text(funnels)
            print(result)
            return 0
        
        elif a.action == 'import':
            result = import_ideas(a.file)
            return _print_json(result)
        
        elif a.action == 'plan':
            iid = a.idea
            ratio = getattr(a, 'ratio', cat.get('default_ratio', '4:5'))
            route = getattr(a, 'route', 'local')
            ops_raw = getattr(a, 'refine', '')
            ops = tuple(x.strip() for x in ops_raw.split(',') if x.strip()) if ops_raw else ()
            cta_val = getattr(a, 'cta', None)
            out_dir = Path(a.out)
            state_dir = Path(a.state) if a.state else None
            
            result = plan(iid, ratio=ratio, route=route, ops=ops, cta=cta_val, ideas_file=getattr(a, 'file', None), out=out_dir, state=state_dir)
            return _print_json(result)
        
        elif a.action == 'render':
            import infographic_render as R
            result = R.render_batch(a.batch)
            return _print_json(result)
        
        elif a.action == 'album':
            import infographic_render as R
            result = R.album(a.batch)
            return _print_json(result)
        
        elif a.action == 'verdict':
            import infographic_render as R
            result = R.verdict(a.batch, a.id, a.value, a.reviewer, a.reason, a.confirm_text)
            return _print_json(result)
        
        else:
            return _err_exit('unknown action')
            
    except (ValueError, OSError, KeyError, TypeError) as exc:
        return _err_exit(str(exc))


def register(sp, common):
    p = sp.add_parser('infographic', help='lesson 13: infographic / chart / diagram by reference')
    sub = p.add_subparsers(dest='action', required=True)
    
    actions = {
        'refs': 'list skeletons, lesson refs and palettes',
        'ideas': 'generate N diverse idea cards [--n 5] [--file ideas.json]',
        'show': 'card + prompt + gate for one idea',
        'brief': 'print the lesson dialogue request',
        'import': 'import LLM-generated ideas JSON',
        'plan': 'save one infographic item',
        'render': 'local route: draw with Chromium',
        'album': 'rendered PNGs with QA',
        'verdict': 'human verdict on a rendered infographic',
    }
    
    for action_name, help_text in actions.items():
        s = sub.add_parser(action_name, help=help_text)
        common(s)
        s.set_defaults(fn=cmd)
        
        if action_name == 'ideas':
            s.add_argument('--n', type=int, default=5, help='number of ideas')
            s.add_argument('--file', help='custom ideas pool JSON')
        
        if action_name == 'show':
            s.add_argument('--idea', required=True, help='idea ID like IG03')
            s.add_argument('--refine', default='', help='comma-separated ops: less,figures')
            s.add_argument('--ratio', default='4:5', help='aspect ratio')
            s.add_argument('--cta', help='override default CTA')
            s.add_argument('--file', help='ideas file (for custom pool)')
        
        if action_name == 'brief':
            s.add_argument('--funnel', action='append', help='funnel to include (repeatable)')
        
        if action_name == 'import':
            s.add_argument('--file', required=True, help='ideas JSON file')
        
        if action_name == 'plan':
            s.add_argument('--idea', required=True, help='idea ID')
            s.add_argument('--refine', default='', help='comma-separated refine ops')
            s.add_argument('--ratio', default='4:5', help='aspect ratio')
            s.add_argument('--cta', help='override default CTA')
            s.add_argument('--file', help='ideas file')
            s.add_argument('--route', default='local', help='route (local only)')
        
        if action_name in ('render', 'album', 'verdict'):
            s.add_argument('--batch', required=True, help='batch directory')
        
        if action_name == 'verdict':
            s.add_argument('--id', required=True, help='item ID')
            s.add_argument('--value', required=True, choices=('approve', 'reject', 'rework'), help='human verdict')
            s.add_argument('--reviewer', required=True, help='human reviewer')
            s.add_argument('--reason', default='', help='why')
            s.add_argument('--confirm-text', action='store_true', help='human read every visible string')