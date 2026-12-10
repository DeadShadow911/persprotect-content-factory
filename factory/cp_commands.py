"""Small, audited preset mutations: characters and draft hooks, never agent approval."""
from __future__ import annotations
import json
import re
import sys
from pathlib import Path
from core import HERE, now_iso, read_json, state_lock, write_json, unattended
from prompt_builder import load_presets, check_guardrails
from lint import lint_item, FREE_RE


def validate_hook(text, angle, root=HERE):
    p = load_presets(Path(root) / 'presets')
    if angle not in p['angles'] or not isinstance(text, str) or not text.strip():
        raise ValueError('known angle and nonempty EN text required')
    if re.search(r'[^\x00-\x7f\u2010-\u201f]', text) or not re.search('[A-Za-z]', text):
        raise ValueError('hook must be English')
    if FREE_RE.search(text):
        raise ValueError('free is permitted only in CTA')
    copy = dict(hook=text)
    check_guardrails(copy, '', p['guardrails'], p['angles'][angle].get('proof_points', []), False)
    from production import forbidden_text
    blocked = [r['rule'] for r in lint_item(copy, {'signal': 'draft'}, p['guardrails']) if r['level'] == 'block']
    blocked += forbidden_text({}, p['guardrails'], text)
    if blocked:
        raise ValueError('blocked_by_guardrails: ' + ', '.join(blocked))
    return text.strip()


def draft_hook(text, angle, source=None, root=HERE):
    text = validate_hook(text, angle, root)
    folder = Path(root) / 'presets'
    with state_lock(folder):
        bank = read_json(folder / 'hooks.json')
        rec = stage_draft(bank, text, angle, source)
        write_json(folder / 'hooks.json', bank)
    return rec


def stage_draft(bank, text, angle, source=None, *, route=None):
    """Pure bank update; callers validate first and commit under the preset lock."""
    same = next((h for h in bank if h['text'] == text and h['angle'] == angle and h.get('route') == route), None)
    if same:
        return same
    num = max((int(h['id'][1:]) for h in bank), default=0) + 1
    rec = dict(id=f'H{num:03d}', text=text, angle=angle, type='question' if text.endswith('?') else 'curiosity_gap',
               source=source, status='draft', signal='draft', use=False, by='agent', created_at=now_iso())
    if route:
        rec['route'] = route
    bank.append(rec)
    return rec


def approve_hook(hid, by, root=HERE, evidence=None, expected_text=None):
    if unattended() or by != 'max':
        raise ValueError('only a human Max decision may approve a draft')
    if evidence is not None and (not evidence.strip() or not evidence.startswith('Max')):
        raise ValueError('evidence must contain Max’s own approval')
    folder = Path(root) / 'presets'
    with state_lock(folder):
        bank = read_json(folder / 'hooks.json')
        rec = next((h for h in bank if h['id'] == hid), None)
        if rec is None or rec.get('status') != 'draft':
            raise ValueError('draft hook not found')
        if rec.get('route') == 'wall_text':
            raise ValueError('wall_text requires wall-text review/approve with exact SHA')
        if expected_text is not None and rec['text'] != expected_text:
            raise ValueError('draft text changed; review the current exact text before approval')
        validate_hook(rec['text'], rec['angle'], root)
        rec.update(use=True, status='approved', approved_by=by, approved_at=now_iso())
        if evidence is not None:
            rec.update(reviewer=by, evidence=evidence)
        write_json(folder / 'hooks.json', bank)
    return rec


def add_persona(ident, label, look, from_ref=None, dossier=None, root=HERE):
    if not re.fullmatch(r'[a-z][a-z0-9_]{1,63}', ident) or not label.strip() or not look.strip():
        raise ValueError('unique lowercase id, label and EN look required')
    scan = re.sub(r'\bno (?:celebrity likeness|children|minors)\b', '', look, flags=re.I)
    if re.search(r'\b(?:child|children|baby|toddler|teen\w*|minor|schoolgirl|schoolboy|boy|girl)\b', scan, re.I):
        raise ValueError('adult characters only; children are not allowed')
    if any(int(n) < 18 for n in re.findall(r'\b(\d{1,3})(?:[-– ]+(?:year|years)|\b)', scan)):
        raise ValueError('adult ages only')
    if not re.search(r'\badult\b|\b(?:aged|age)\s+(?:[2-9]\d|1[89])\b', scan, re.I):
        raise ValueError('look must explicitly describe an adult (or an age >= 18)')
    # A generic descriptor grammar avoids a celebrity-name denylist that always misses names.
    # Capitalized words are limited to a sentence opener and common geographic adjectives.
    words = re.findall(r"[A-Za-z]+", scan)
    capitals = [w for i, w in enumerate(words) if i and w[0].isupper() and w not in ('American', 'African', 'Asian', 'European', 'Hispanic', 'Latino')]
    named = r'\b(?:like|resembles?|lookalike|celebrity|famous|actor|actress|singer|politician|named|known as|trump|biden|obama|madonna|beyonce|oprah|rihanna|adele|zendaya)\b'
    if capitals or re.search(named, scan, re.I) or re.search(r'[^\x00-\x7f\u2010-\u201f]', look):
        raise ValueError('describe generic appearance in English, without names or celebrity likeness')
    if dossier not in (None, 'P1', 'P2', 'P3', 'P4'):
        raise ValueError('dossier must be P1..P4')
    if from_ref:
        import refs
        refs.resolve([from_ref + ':identity'], root=root)
    folder = Path(root) / 'presets'
    with state_lock(folder):
        people = read_json(folder / 'personas.json')
        if ident in people:
            raise ValueError('persona id already exists')
        rec = dict(id=ident, label=label, look=look, look_neutral=look, dossier=dossier, from_ref=from_ref,
                   casts=['hero'], pronoun='she' if re.search(r'\bwoman\b', look, re.I) else 'he' if re.search(r'\bman\b', look, re.I) else 'they',
                   setting='a lived-in home', emotion='calm', story_context='', custom=True)
        people[ident] = rec
        write_json(folder / 'personas.json', people)
    return rec


def cmd_personas(a):
    try:
        result = add_persona(a.id, a.label, a.look, a.from_ref, a.dossier)
        print(json.dumps(result, ensure_ascii=False, indent=1))
        return 0
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 3


def cmd_hook_mutation(a):
    try:
        result = draft_hook(a.text, a.angle, a.source) if a.action == 'draft' else approve_hook(
            a.id, a.by, evidence=getattr(a, 'evidence', None), expected_text=getattr(a, 'text', None))
        print(json.dumps(result, ensure_ascii=False, indent=1))
        return 0
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 3


def register(sp):
    p = sp.add_parser('personas', help='register a reusable adult character')
    sub = p.add_subparsers(dest='personas_action', required=True)
    a = sub.add_parser('add', help='add a generic adult character preset')
    a.add_argument('--id', required=True, help='unique lowercase character ID')
    a.add_argument('--label', required=True, help='Russian character label')
    a.add_argument('--look', required=True, help='English appearance, adult, no personal or celebrity names')
    a.add_argument('--from-ref', help='reference with human-authorized identity role')
    a.add_argument('--dossier', choices=['P1', 'P2', 'P3', 'P4'], help='optional dossier persona hypothesis')
    a.set_defaults(fn=cmd_personas)
