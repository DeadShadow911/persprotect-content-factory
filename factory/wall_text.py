"""Lesson 10A: exact human-approved paragraphs, offline independent sources.

No copy generation, paid calls or studio dispatch. Paragraphs live in hooks.json;
route metadata prevents them leaking into the legacy short-hook selectors.
"""
from copy import deepcopy
import datetime as dt
import hashlib
import html
import json
import math
from pathlib import Path
import re
import shutil
import struct
import sys

from core import now_iso, read_json, write_json, state_lock, unattended
from anim_compile import Refusal, digest, file_hash, camera

ROOT = Path(__file__).resolve().parent
WORKSPACE = ROOT.parent
QUESTIONS = {
    'product': 'Какой продукт/метод, воронка и точное обещание первого экрана?',
    'persona': 'Какова персона: ID досье, возраст, пол и наблюдаемая ситуация?',
    'quiet_problem': 'С какой тихой проблемой живёт человек?',
    'realization': 'Какой момент привёл к осознанию?',
    'new_belief': 'Какое новое убеждение возникло?',
    'platform': 'Instagram или TikTok?',
    'tone': 'Какой тон: raw_emotional, calm_reflective, confident_motivating, slightly_chaotic?',
}
TONES = ('raw_emotional', 'calm_reflective', 'confident_motivating', 'slightly_chaotic')
PATTERNS = {
    'A': 'Конкретный момент осознания; подтверждённый личный опыт и отдельное решение Max.',
    'B': 'Прежнее и новое объяснение проблемы; подтверждённая история, без обещаний результата.',
    'C': 'Разговор с читателем: обращение без диагноза и утверждений о его данных.',
    'D': 'Наблюдение и переосмысление; не объявлять состояние зрителя ненормальным.',
    'E': 'Смена самоощущения; подтверждённая история и отдельное решение Max.',
}
DISCLOSURE = re.compile(r'\b(?:illustrative example|actor portrayal|dramatization|ai.generated|synthetic (?:actor|example))\b', re.I)


def local(path):
    p = Path(path).resolve()
    if not p.is_relative_to(WORKSPACE.resolve()):
        raise Refusal('outside_workspace', str(p))
    return p


def preset(root=ROOT):
    return read_json(local(Path(root) / 'presets/wall_text.json'))


def text_sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def decision(value):
    if not isinstance(value, str):
        return False
    m = re.fullmatch(r'(\d{2})\.(\d{2})\.(\d{4}) Max:\s*(\S.*)', value.strip())
    try:
        return bool(m and dt.date(int(m[3]), int(m[2]), int(m[1])) <= dt.date.fromisoformat(now_iso()[:10]))
    except ValueError:
        return False


def first_person(text):
    # Paired quotation marks only; apostrophes inside contractions are not quotes.
    outside = re.sub(r'"[^"\n]*"|“[^”\n]*”|«[^»\n]*»|(?<!\w)\x27[^\n]*?\x27(?!\w)|(?<!\w)‘[^\n]*?’(?!\w)', ' ', text)
    # Capitalization alone cannot distinguish a country from an emphatic US.
    outside = re.sub(r'\bU\.S\.(?:A\.)?', ' ', outside, flags=re.I)
    outside = re.sub(r'\bthe\s+US\b|\bUS(?=[-‑–]based\b)',
                     ' ', outside, flags=re.I)
    return bool(re.search(
        r"\b(?:i|me|my|mine|myself|we|us|our|ours|ourselves|я|мой|моя|мне|мы|наш)\b", outside, re.I))


def selling_cta(text, p):
    # Introducers need a new phrase: a comma alone can continue a narrative
    # predicate ('Neighbors meet, then go get coffee'). Bare calls after a
    # comma remain checked, as do introducer chains at a sentence/phrase start.
    verbs = '|'.join(p['cta_imperatives'])
    intro = '|'.join(re.escape(word) for word in p['cta_introducers'])
    opening = r'\s*["“‘\x27(]*\s*'
    boundary = (r'(?:(?:^|[.!?;:,\n\u2013\u2014]|\s-\s)' + opening +
                r'|(?:^|[.!?;:\n\u2013\u2014]|\s-\s)' + opening +
                r'(?:(?:' + intro + r')\b[\s,]+)+)')
    return bool(re.search(boundary + r'(?:' + verbs + r')\b', text, re.I) or
                any(re.search(pattern, text, re.I) for pattern in p['selling_patterns']))


def emoji_spans(text):
    """Emoji graphemes: base + VS/modifier/tags, RI pairs, keycaps and ZWJ chains.

    A deterministic stdlib scanner; variation selectors/tags alone are rejected
    separately, never silently stripped from approved text.
    """
    def base(c):
        n = ord(c)
        return (0x1F000 <= n <= 0x1FAFF or 0x2600 <= n <= 0x27BF or
                n in (0xA9, 0xAE, 0x203C, 0x2049, 0x2122, 0x2139, 0x3030, 0x303D, 0x3297, 0x3299) or
                0x2194 <= n <= 0x21FF or 0x2300 <= n <= 0x23FF or 0x2B00 <= n <= 0x2BFF)
    def tail(i):
        while i < len(text) and (ord(text[i]) in (0xFE0E, 0xFE0F, 0x20E3) or
                                0x1F3FB <= ord(text[i]) <= 0x1F3FF or 0xE0020 <= ord(text[i]) <= 0xE007F):
            i += 1
        return i
    result, i = [], 0
    while i < len(text):
        start = i
        if text[i] in '#*0123456789' and re.match('[\ufe0f]?\u20e3', text[i+1:]):
            i = tail(i+1)
        elif base(text[i]):
            regional = 0x1F1E6 <= ord(text[i]) <= 0x1F1FF
            i = tail(i+1)
            if regional and i < len(text) and 0x1F1E6 <= ord(text[i]) <= 0x1F1FF:
                i += 1
            while i+1 < len(text) and text[i] == '\u200d' and base(text[i+1]):
                i = tail(i+2)
        else:
            i += 1
            continue
        result.append(dict(start=start, end=i, text=text[start:i]))
    return result


def fonts(p, style, root=ROOT):
    rows = [p['fonts'][k] for k in p['styles'][style]['fonts']]
    if p.get('emoji_font'):
        rows.append(p['emoji_font'])
    for row in rows:
        path = local(Path(root) / row['file'])
        if not path.is_relative_to(local(Path(root) / 'assets/fonts')) or not path.is_file() or file_hash(path) != row['sha256']:
            raise Refusal('font_missing_or_changed', row['file'])
    return deepcopy(rows)


def font_has_codepoint(raw, cp):
    """Read a local TTF Unicode cmap (formats 4/12); no OS font fallback."""
    try:
        count = struct.unpack_from('>H', raw, 4)[0]
        cmap = next(struct.unpack_from('>II', raw, 12+i*16+8)[0] for i in range(count)
                    if raw[12+i*16:16+i*16] == b'cmap')
        n = struct.unpack_from('>H', raw, cmap+2)[0]
        for i in range(n):
            platform, encoding, offset = struct.unpack_from('>HHI', raw, cmap+4+i*8)
            if platform != 0 and not (platform == 3 and encoding in (1,10)):
                continue
            at = cmap+offset; fmt = struct.unpack_from('>H', raw, at)[0]
            if fmt == 12:
                groups = struct.unpack_from('>I', raw, at+12)[0]
                for j in range(groups):
                    lo, hi, gid = struct.unpack_from('>III', raw, at+16+j*12)
                    if lo <= cp <= hi and gid+cp-lo:
                        return True
            elif fmt == 4 and cp <= 0xFFFF:
                seg = struct.unpack_from('>H',raw,at+6)[0]//2
                endbase=at+14;startbase=endbase+2*seg+2;deltabase=startbase+2*seg;rangebase=deltabase+2*seg
                for j in range(seg):
                    hi=struct.unpack_from('>H',raw,endbase+2*j)[0];lo=struct.unpack_from('>H',raw,startbase+2*j)[0]
                    if lo <= cp <= hi:
                        delta=struct.unpack_from('>h',raw,deltabase+2*j)[0];off=struct.unpack_from('>H',raw,rangebase+2*j)[0]
                        gid=struct.unpack_from('>H',raw,rangebase+2*j+off+2*(cp-lo))[0] if off else cp
                        if gid and (gid+delta)&0xFFFF:
                            return True
        return False
    except (ValueError,StopIteration,struct.error,IndexError):
        return False


def interview(state=None, answers=None):
    result = deepcopy(state or dict(version=1, answers={}))
    if set(answers or {}) - set(QUESTIONS):
        raise Refusal('unknown_interview_field')
    result['answers'].update(deepcopy(answers or {}))
    for k, v in result['answers'].items():
        if not v or (isinstance(v, str) and not v.strip()):
            raise Refusal('empty_answer', k)
    if result['answers'].get('platform', 'instagram') not in ('instagram', 'tiktok'):
        raise Refusal('unknown_platform')
    if result['answers'].get('tone', TONES[0]) not in TONES:
        raise Refusal('unknown_tone')
    missing = next((k for k in QUESTIONS if k not in result['answers']), None)
    return dict(result, complete=missing is None,
                question=dict(field=missing, text=QUESTIONS[missing]) if missing else None)


def product_contract(answers, angle, root=ROOT):
    import diagnostic_quiz as Q
    a = interview(answers=answers)
    if not a['complete']:
        raise Refusal('interview_incomplete', a['question']['field'])
    product, person = answers['product'], answers['persona']
    if not isinstance(product, dict) or product.get('name') != 'PersProtect' or product.get('type') != 'web_service':
        raise Refusal('product_mismatch', 'PersProtect web subscription only')
    d = read_json(Path(root) / 'presets/diagnostics.json')
    candidates = [s for s in d['subniches'].values() if s['angle'] == angle and product.get('funnel') in s['funnels']]
    first = Q.first_screen(product.get('funnel'))
    if not candidates or first is None or product.get('promise') != first['text']:
        raise Refusal('first_screen_mismatch')
    if (not isinstance(person, dict) or person.get('id') not in d['audiences'].get(angle, []) or
            type(person.get('age')) is not int or person['age'] < 18 or not person.get('gender') or not person.get('situation')):
        raise Refusal('persona_angle_mismatch')
    dossier_person = read_json(Path(root)/'presets/personas.json')[person['id']]
    ages = re.search(r'\b(?:Man|Woman)\s+(\d+)[–-](\d+)', dossier_person.get('label',''), re.I)
    allowed_gender = {'he': ('man','male','мужчина'), 'she': ('woman','female','женщина')}.get(dossier_person.get('pronoun'))
    if ((ages and not int(ages[1]) <= person['age'] <= int(ages[2])) or
            (allowed_gender and person['gender'].casefold() not in allowed_gender)):
        raise Refusal('persona_attributes_mismatch', 'use the dossier description, not digits in its historical ID')
    context = person['situation'] + ' ' + answers['quiet_problem']
    if not any(alias.casefold() in context.casefold() for c in candidates for alias in c['aliases']):
        raise Refusal('problem_angle_mismatch')
    # A synopsis, not an approved claim; it must not promise an invented outcome.
    guard_text(' '.join(str(answers[k]) for k in ('quiet_problem', 'realization', 'new_belief')), angle, root)
    snap = Q.snapshot()
    return dict(name='PersProtect', type='web_service', funnel=product['funnel'], first_screen=first,
                first_screen_sha256=digest(first), snapshot_sha256=Q.content_digest(snap),
                captured_at=snap['captured_at'], persona=deepcopy(person), quiet_problem=answers['quiet_problem'],
                realization=answers['realization'], new_belief=answers['new_belief'], angle=angle,
                dossier_persona_sha256=digest(dossier_person))


def guard_text(text, angle, root=ROOT):
    from prompt_builder import load_presets, check_guardrails
    from lint import lint_item, authority_findings, FREE_RE
    from production import forbidden_text
    p = load_presets(Path(root) / 'presets')
    if angle not in p['angles']:
        raise Refusal('unknown_angle', angle)
    if FREE_RE.search(text):
        raise Refusal('free_outside_cta')
    if '#' in text:
        raise Refusal('hashtags_forbidden')
    if selling_cta(text, preset(root)):
        raise Refusal('cta_not_allowed')
    if DISCLOSURE.search(text):
        raise Refusal('unsolicited_disclosure')
    copy = {'story': text}
    check_guardrails(copy, '', p['guardrails'], p['angles'][angle].get('proof_points', []), False)
    issues = lint_item(copy, {}, p['guardrails']) + authority_findings(copy)
    blocked = [i['rule'] for i in issues if i['level'] == 'block'] + forbidden_text({}, p['guardrails'], text)
    if blocked:
        raise Refusal('blocked_by_guardrails', ', '.join(blocked))
    return issues


def reading_word_bounds(p):
    # Bound words once, rather than comparing an inexact quotient with seconds.
    # Four ULPs cover float multiplication/division at a preset boundary; this
    # cannot admit the next integer word at the supported reading speeds.
    lo, hi = (s * p['reading_wps'] for s in p['reading_s'])
    tolerance = 4 * max(math.ulp(lo), math.ulp(hi))
    return math.ceil(lo - tolerance), math.floor(hi + tolerance)


def validate_paragraph(text, pattern, angle, soft_ending=None, root=ROOT):
    p = preset(root)
    if not isinstance(text, str) or not text.strip() or text != text.strip():
        raise Refusal('paragraph_required', 'exact text with no leading/trailing whitespace')
    if pattern not in PATTERNS:
        raise Refusal('unknown_pattern')
    if re.search(r'\n\s*\n|\r|[\u2028\u2029\u2022\u25cf\u25aa]|(?:^|\n)\s*(?:[-*•]|\d+[.)]|[a-z][.)])\s|\s\d+[.)]\s', text):
        raise Refusal('one_paragraph_no_lists')
    # Source newlines are typographic whitespace; text itself is never rewritten.
    if re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\u200b\u202a-\u202e\u2066-\u2069]', text):
        raise Refusal('invisible_controls')
    if (pattern in 'ABE' or first_person(text)) and not decision(p['max_decisions'].get('first_person_experience')):
        raise Refusal('first_person_experience_requires_max')
    if selling_cta(text, p):
        raise Refusal('cta_not_allowed')
    if soft_ending:
        if '\n' in soft_ending or not text.endswith(soft_ending) or not any(
                s.get('text') == soft_ending and s.get('sha256') == text_sha(soft_ending) and decision(s.get('decision'))
                for s in p['soft_endings']):
            raise Refusal('soft_ending_unapproved')
    words = re.findall(r"[A-Za-z0-9]+(?:['’][A-Za-z]+)*", text)
    seconds = len(words) / p['reading_wps']
    lo, hi = reading_word_bounds(p)
    if not lo <= len(words) <= hi:
        raise Refusal('reading_time', dict(words=len(words), seconds=seconds, allowed=p['reading_s']))
    emojis = emoji_spans(text)
    if len(emojis) > p['emoji_max']:
        raise Refusal('too_many_emoji')
    if emojis:
        if not p.get('emoji_font') or not isinstance(p['emoji_font'].get('verified_glyphs'),dict) or not p['emoji_font']['verified_glyphs']:
            raise Refusal('emoji_font_missing')
        fonts(p, 'shadow', root)
        if any(not re.fullmatch('[a-f0-9]{64}',p['emoji_font']['verified_glyphs'].get(e['text'],'')) for e in emojis):
            raise Refusal('emoji_glyph_unverified')
        raw = (Path(root)/p['emoji_font']['file']).read_bytes()
        if any(not font_has_codepoint(raw,ord(c)) for e in emojis for c in e['text']
               if ord(c) not in (0x200D,0xFE0E,0xFE0F) and not 0xE0020 <= ord(c) <= 0xE007F):
            raise Refusal('emoji_font_missing', 'visible codepoint absent from local font cmap; OS fallback forbidden')
    residue = text
    for e in reversed(emojis):
        residue = residue[:e['start']] + residue[e['end']:]
    if re.search(r'[^\x20-\x7e\n\t\u2010-\u201f…]', residue):
        raise Refusal('unsupported_text_glyph', 'English paragraph and verified emoji only')
    guard_text(text, angle, root)
    return dict(text_sha256=text_sha(text), words=len(words), reading_s=seconds, emoji=emojis,
                pattern=pattern, semantic_status='requires_named_review', cta_mode='none')


def brief(answers, angle, root=ROOT):
    context = product_contract(answers, angle, root)
    p = preset(root)
    return dict(author='external agent or human; factory does not write copy', answers=deepcopy(answers), product=context,
                patterns=PATTERNS, available_patterns=['C', 'D'] if not decision(p['max_decisions'].get('first_person_experience')) else list(PATTERNS),
                instructions=[
                    'U10 step 2: one natural phone-written paragraph, no lists or sales language; lowercase only if the author chooses BEFORE approval.',
                    f"Reading time = words / {p['reading_wps']}, allowed {p['reading_s']} seconds; 0–2 verified emoji.",
                    'U10 step 3: exactly one pattern; named reviewer checks its meaning, honesty and fit to persona/problem/first screen.',
                    'U10 step 4: five distinct drafts for one product, different angles if compatible; report unavailable A/B/E honestly.',
                    'No hashtags, free, CTA, invented experience or extra disclosure. Optional ending must be in approved soft_endings.',
                    'U10 step 5: saved / read-on / honest answered by a named reviewer, with notes; no automatic yes answers.',
                    'Draft → use=false → review → Max exact-text SHA approval. No truncation or automatic case conversion.'],
                guardrails=read_json(Path(root) / 'presets/guardrails.json'), soft_endings=p['soft_endings'],
                platform_zones=p['platforms'][answers['platform']])


def records(root=ROOT):
    return [r for r in read_json(Path(root) / 'presets/hooks.json') if r.get('route') == 'wall_text']


def binding(rec):
    return digest({k: rec[k] for k in ('text', 'angle', 'pattern', 'soft_ending', 'answers', 'product')})


def draft(text, pattern, angle, answers, source, soft_ending=None, root=ROOT):
    from cp_commands import stage_draft
    if source not in ('agent', 'human'):
        raise Refusal('draft_source')
    checks = validate_paragraph(text, pattern, angle, soft_ending, root)
    context = product_contract(answers, angle, root)
    folder = local(Path(root) / 'presets')
    with state_lock(folder):
        bank = read_json(folder / 'hooks.json')
        rec = stage_draft(bank, text, angle, source, route='wall_text')
        old = deepcopy(rec)
        rec.update(pattern=pattern, soft_ending=soft_ending, answers=deepcopy(answers), product=context)
        if not old.get('binding_sha256') or old['binding_sha256'] != binding(rec):
            for k in ('review', 'approval', 'approved_by', 'approved_at'):
                rec.pop(k, None)
            rec.update(use=False, status='draft', checks=checks, binding_sha256=binding(rec))
        write_json(folder / 'hooks.json', bank)
    return rec


def named_reviewer(by, note, max_only=False):
    if (unattended() or not isinstance(by, str) or not by.strip() or not isinstance(note, str) or not note.strip() or
            by.casefold() in ('agent', 'auto', 'system', 'bot', 'ai', 'human', 'critic') or (max_only and by != 'max')):
        raise Refusal('human_decision_required' if max_only else 'named_reviewer_and_note_required')


def check_record(rec, root=ROOT, approved=True):
    if not rec or rec.get('route') != 'wall_text':
        raise Refusal('paragraph_not_found')
    if not re.fullmatch(r'H\d{3,}', rec.get('id', '')):
        raise Refusal('paragraph_id_invalid')
    validate_paragraph(rec['text'], rec['pattern'], rec['angle'], rec['soft_ending'], root)
    if binding(rec) != rec.get('binding_sha256') or product_contract(rec['answers'], rec['angle'], root) != rec['product']:
        raise Refusal('paragraph_changed')
    if approved:
        a, review = rec.get('approval', {}), rec.get('review', {})
        if (not rec.get('use') or rec.get('status') != 'approved' or a.get('by') != 'max' or not a.get('evidence') or
                a.get('text_sha256') != text_sha(rec['text']) or a.get('binding_sha256') != binding(rec) or
                a.get('review_sha256') != digest(review) or review.get('binding_sha256') != binding(rec) or
                not all(review.get(k) is True for k in ('saved', 'read_on', 'honest')) or not review.get('note') or not review.get('by')):
            raise Refusal('paragraph_not_approved_or_changed')
    return rec


def paragraph(ident, root=ROOT):
    return check_record(next((r for r in records(root) if r['id'] == ident), None), root)


def review(ident, saved, read_on, honest, by, note, root=ROOT):
    named_reviewer(by, note)
    if any(type(x) is not bool for x in (saved, read_on, honest)):
        raise Refusal('review_answers_required')
    folder = local(Path(root) / 'presets')
    with state_lock(folder):
        bank = read_json(folder / 'hooks.json')
        rec = check_record(next((r for r in bank if r['id'] == ident), None), root, False)
        rec['review'] = dict(saved=saved, read_on=read_on, honest=honest, by=by, note=note,
                             at=now_iso(), binding_sha256=binding(rec), text_sha256=text_sha(rec['text']))
        rec.update(use=False, status='draft')
        rec.pop('approval', None)
        write_json(folder / 'hooks.json', bank)
    return rec


def approve(ident, by, evidence, root=ROOT):
    named_reviewer(by, evidence, True)
    folder = local(Path(root) / 'presets')
    with state_lock(folder):
        bank = read_json(folder / 'hooks.json')
        rec = check_record(next((r for r in bank if r['id'] == ident), None), root, False)
        r = rec.get('review', {})
        if r.get('binding_sha256') != binding(rec) or not all(r.get(k) is True for k in ('saved', 'read_on', 'honest')):
            raise Refusal('review_required_or_rework')
        named_reviewer(r.get('by'), r.get('note'))
        rec.update(use=True, status='approved', approval=dict(by=by, evidence=evidence, at=now_iso(),
                   text_sha256=text_sha(rec['text']), binding_sha256=binding(rec), review_sha256=digest(r)))
        write_json(folder / 'hooks.json', bank)
    return rec


def background(ident, duration, repeat=None, crop=None, root=ROOT):
    if ident.startswith('broll:'):
        from wall_text_broll import resolve
        return resolve(ident[6:], duration, repeat, crop, root)
    import anim_art
    with anim_art.store(root):
        row = anim_art.record(ident.removeprefix('art:'))
        if row['kind'] not in ('background', 'surface', 'hero') or anim_art.verify(row)['status'] != 'PASS':
            raise Refusal('background_invalid')
        # Fullbleed movement must not cut faces or surface regions. Vertical
        # art is required here; no undocumented crop of another ratio.
        if row['ratio'] != '9:16':
            raise Refusal('background_crop_required', 'select a vertical registered asset')
        return dict(kind='image', id=row['art_id'], file=str(anim_art.path(row)), sha256=row['sha256'],
                    record_sha256=digest(row), role=row['kind'], adaptation='moving_image_not_lifestyle_video',
                    protected_roi=row.get('face_roi') or row.get('surface_norm'),
                    negative_space_roi=row.get('negative_space_roi'), repeat=None, crop=None)


def shared(spec):
    return {k: spec[k] for k in ('background', 'motion', 'canvas', 'style', 'fonts', 'font_px', 'placement', 'align', 'zones', 'audio', 'policy_sha256')}


def pack(background_id, texts, style='shadow', placement='center', duration_s=30, motion='breathe',
         repeat=None, crop=None, root=ROOT, align=None):
    p = preset(root)
    align = p['align'] if align is None else align
    if align not in p['alignments']:
        raise Refusal('unknown_alignment')
    if not 1 <= len(texts) <= p['pack_max'] or len(set(texts)) != len(texts):
        raise Refusal('pack_size_or_duplicate', 'one to five distinct approved paragraphs')
    if duration_s not in p['durations_s']:
        raise Refusal('unsupported_duration', p['durations_s'])
    if style not in p['styles'] or placement not in p['placements'] or motion not in p['motions']:
        raise Refusal('unknown_layout_or_motion')
    recs = [paragraph(t, root) for t in texts]
    if len({r['text'] for r in recs}) != len(recs):
        raise Refusal('pack_duplicate_text')
    if len({r['answers']['platform'] for r in recs}) != 1 or len({r['product']['name'] for r in recs}) != 1:
        raise Refusal('pack_product_or_platform_mismatch')
    bg = background(background_id, duration_s, repeat, crop, root)
    common = dict(schema='persprotect.wall-text/v1', background=bg, motion=camera(motion),
                  canvas=dict(width=1080, height=1920, fps=p['fps'], duration_s=duration_s),
                  style=style, fonts=fonts(p, style, root), font_px=None, placement=placement, align=align,
                  zones=deepcopy(p['platforms'][recs[0]['answers']['platform']]), audio='none', cta_mode='none',
                  policy_sha256=digest(p))
    specs = [dict(deepcopy(common), id=r['id'], text=r['text'], text_sha256=text_sha(r['text']),
                  paragraph_binding=binding(r), pattern=r['pattern'], angle=r['angle']) for r in recs]
    patterns = sorted({r['pattern'] for r in recs})
    result = dict(schema='persprotect.wall-text-pack/v1', specs=specs, shared_sha256=digest(shared(specs[0])),
                  patterns=patterns, unavailable_patterns=[k for k in PATTERNS if k not in patterns],
                  claim='whole text variants, not isolated pattern effects; no ad-set upload authorization')
    result['pack_sha256'] = digest(result)
    return result


def validate_spec(spec, root=ROOT):
    rec = paragraph(spec['id'], root)
    bg = spec['background']
    fresh = pack(('broll:' if bg['kind'] == 'video' else 'art:') + bg['id'], [spec['id']], spec['style'],
                 spec['placement'], spec['canvas']['duration_s'], spec['motion']['preset'], bg.get('repeat'), bg.get('crop'), root,
                 align=spec.get('align'))['specs'][0]
    size = spec.get('font_px')
    p = preset(root)
    if size is not None and (type(size) is not int or not p['min_font_px'] <= size <= p['styles'][spec['style']]['font_px']):
        raise Refusal('pack_font_invalid')
    fresh['font_px'] = size
    if fresh != spec or rec['text'] != spec['text']:
        raise Refusal('spec_or_source_changed')
    return spec


def save_pack(data, out=None, root=ROOT):
    out = local(out or Path(root) / 'out-wall-text')
    data = deepcopy(data)
    for s in data['specs']:
        validate_spec(s, root)
    from wall_text_render import preflight
    size = preflight(data['specs'], root)
    for s in data['specs']:
        s['font_px'] = size
        validate_spec(s, root)
    data['shared_sha256'] = digest(shared(data['specs'][0]))
    data['pack_sha256'] = digest({k: v for k, v in data.items() if k != 'pack_sha256'})
    dest = out / ('WT-' + data['pack_sha256'][:16])
    with state_lock(out):
        dest.mkdir(exist_ok=True)
        write_json(dest / 'pack.json', data)
    return dest


def load_pack(batch, root=ROOT):
    data = read_json(local(batch) / 'pack.json')
    if data.get('pack_sha256') != digest({k: v for k, v in data.items() if k != 'pack_sha256'}):
        raise Refusal('pack_changed')
    if not 1 <= len(data['specs']) <= preset(root)['pack_max']:
        raise Refusal('pack_size')
    if len({s['id'] for s in data['specs']}) != len(data['specs']) or len({s['text'] for s in data['specs']}) != len(data['specs']):
        raise Refusal('pack_duplicate_text')
    for s in data['specs']:
        validate_spec(s, root)
        if digest(shared(s)) != data['shared_sha256']:
            raise Refusal('pack_constants_changed')
    return data


def current_result(batch, spec, root=ROOT):
    b = local(batch)
    from wall_text_qa import provenance
    manifest = read_json(b / spec['id'] / 'render.json')
    provenance(spec, manifest, b / spec['id'], root)
    qa = read_json(b / spec['id'] / 'qa.json', {})
    if qa.get('status') != 'PASS' or not qa.get('live') or not manifest.get('live') or qa.get('render_sha256') != digest(manifest):
        raise Refusal('live_qa_required')
    return dict(media_sha256=manifest['media_sha256'], spec_sha256=digest(spec), qa_sha256=digest(qa))


def verdict(batch, ident, value, by, evidence, root=ROOT):
    named_reviewer(by, evidence, True)
    if value not in ('approve', 'reject'):
        raise Refusal('invalid_verdict')
    data = load_pack(batch, root)
    s = next((s for s in data['specs'] if s['id'] == ident), None)
    if s is None:
        raise Refusal('paragraph_not_found')
    if value == 'approve':
        pins = current_result(batch, s, root)
    else:
        folder = local(batch)/ident
        if not (folder/'output.mp4').is_file():
            raise Refusal('render_required_for_verdict')
        pins = dict(media_sha256=file_hash(folder/'output.mp4'), spec_sha256=digest(s),
                    qa_sha256=digest(read_json(folder/'qa.json',{})))
    row = dict(pins, verdict=value, by=by, evidence=evidence, at=now_iso())
    with state_lock(local(batch)):
        write_json(local(batch) / ident / 'verdict.json', row)
    return row


def export(batch, root=ROOT):
    b = local(batch)
    data = load_pack(b, root)
    selected = []
    for s in data['specs']:
        v = read_json(b / s['id'] / 'verdict.json', {})
        if v.get('verdict') != 'approve':
            continue
        pins = current_result(b, s, root)
        if v.get('by') != 'max' or not v.get('evidence') or any(v.get(k) != x for k, x in pins.items()):
            raise Refusal('verdict_changed')
        selected.append(s)
    if not selected:
        raise Refusal('no_approved_renders')
    # A content-addressed export cannot leave stale rejected files in a prior album.
    dest = b / ('export-' + digest([(s['id'], file_hash(b / s['id'] / 'output.mp4')) for s in selected])[:16])
    dest.mkdir(exist_ok=True)
    for s in selected:
        iid = 'WT_' + data['pack_sha256'][:12] + '_' + s['id']
        shutil.copyfile(b / s['id'] / 'output.mp4', dest / (iid + '.mp4'))
    write_json(dest / 'manifest.json', dict(pack_sha256=data['pack_sha256'], items=[dict(id=s['id'], **current_result(b, s, root)) for s in selected]))
    state = local(Path(root)/'state/wall-text')
    with state_lock(state):
        registry = read_json(state/'registry.json', {'items': {}})
        for s in selected:
            iid = 'WT_' + data['pack_sha256'][:12] + '_' + s['id']
            registry['items'][iid] = dict(id=iid, format='wall_text', angle=s['angle'], hook_id=s['id'],
                                          text_sha256=s['text_sha256'], pack_sha256=data['pack_sha256'],
                                          file=str(dest/(iid+'.mp4')), **current_result(b, s, root))
        write_json(state/'registry.json', registry)
    return str(dest)


def album(batch, root=ROOT):
    b = local(batch)
    data = load_pack(b, root)
    cards = []
    for s in data['specs']:
        qa = read_json(b / s['id'] / 'qa.json', {})
        status = qa.get('status', 'not_checked')
        if status == 'PASS':
            try:
                current_result(b, s, root)
            except (ValueError,OSError,KeyError):
                status = 'UNVERIFIED (stale or non-live QA)'
        cards.append('<article><h2>' + html.escape(s['id']) + '</h2><video controls width="360" src="' +
                     s['id'] + '/output.mp4"></video><p>' + html.escape(s['text']) + '</p><p>' +
                     html.escape(str(status)) + ' · human verdict required</p></article>')
    page = b / 'album.html'
    page.write_text('<!doctype html><meta charset="utf-8"><title>Wall of text</title>' + ''.join(cards), encoding='utf-8')
    return str(page)


def cmd(a):
    try:
        action = a.wall_action
        if action == 'interview':
            path = local(a.session)
            with state_lock(path.parent):
                result = interview(read_json(path, None), json.loads(a.answers))
                write_json(path, result)
        elif action in ('brief', 'draft'):
            answers = read_json(local(a.session))['answers']
            result = brief(answers, a.angle) if action == 'brief' else draft(a.text, a.pattern, a.angle, answers, a.source, a.soft_ending)
        elif action == 'list':
            result = records()
        elif action == 'review':
            result = review(a.id, a.saved == 'yes', a.read_on == 'yes', a.honest == 'yes', a.by, a.note)
        elif action == 'approve':
            result = approve(a.id, a.by, a.evidence)
        elif action == 'pack':
            result = str(save_pack(pack(a.background, a.texts.split(','), a.style, a.placement, a.duration_s, a.motion, a.repeat, a.crop,
                                       align=a.align), a.out))
        elif action == 'broll':
            from wall_text_broll import command
            result = command(a)
        elif action == 'render':
            from wall_text_render import render_batch
            result = render_batch(a.batch)
        elif action == 'qa':
            from wall_text_qa import qa_batch
            result = qa_batch(a.batch)
        elif action == 'album':
            result = album(a.batch)
        elif action == 'verdict':
            result = verdict(a.batch, a.id, a.value, a.by, a.evidence)
        elif action == 'export':
            result = export(a.batch)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 4 if isinstance(result, dict) and result.get('status') in ('FAIL', 'UNVERIFIED') else 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(str(exc), file=sys.stderr)
        return 3


def register(sp, common=None):
    p = sp.add_parser('wall-text', help='lesson 10A: offline human-approved paragraph over independent background')
    sub = p.add_subparsers(dest='wall_action', required=True)
    for name in ('interview', 'brief', 'draft', 'review', 'approve', 'list', 'pack', 'render', 'qa', 'album', 'verdict', 'export', 'broll'):
        s = sub.add_parser(name, help='wall-text ' + name + ' (local only, no generation)')
        s.set_defaults(fn=cmd)
        def arg(flag, **kw):
            s.add_argument(flag, help=kw.pop('help', flag[2:].replace('-', ' ')), **kw)
        if name in ('interview', 'brief', 'draft'):
            arg('--session', default=str(ROOT / 'state/wall-text/interview.json'), help='local interview JSON path')
        if name == 'interview':
            arg('--answers', default='{}', help='JSON object; preserves earlier answers, asks one missing question')
        if name in ('brief', 'draft'):
            arg('--angle', required=True)
        if name == 'draft':
            arg('--text', required=True, help='exact complete paragraph including optional ending')
            arg('--pattern', required=True, choices=list(PATTERNS))
            arg('--soft-ending', help='exact approved last line already included in --text')
            arg('--source', required=True, choices=['agent', 'human'])
        if name in ('review', 'approve', 'verdict'):
            arg('--id', required=True)
            arg('--by', required=True, help='named reviewer; approve/verdict require max')
        if name == 'review':
            for flag in ('--saved', '--read-on', '--honest'):
                arg(flag, required=True, choices=['yes', 'no'])
            arg('--note', required=True, help='review of naturalness, pattern meaning, mobile reading and honesty')
        if name in ('approve', 'verdict'):
            arg('--evidence', required=True, help='Max own words, never synthesized approval')
        if name == 'pack':
            arg('--background', required=True, help='anim art ID or broll:ID')
            arg('--texts', required=True, help='comma-separated approved bank IDs, maximum five')
            arg('--style', default='shadow', choices=['shadow', 'outline', 'box', 'editorial'])
            arg('--placement', default='center', choices=['center', 'upper_third'])
            arg('--align', choices=['center', 'left'], help='paragraph alignment; default from wall-text preset (center)')
            arg('--duration-s', type=int, default=30, help='allowed durations are owned by presets/wall_text.json')
            arg('--motion', default='breathe', choices=['push', 'drift', 'breathe'])
            arg('--repeat', choices=['loop', 'pingpong'], help='explicit short-clip repeat policy')
            arg('--crop', choices=['center_cover'], help='explicit 9:16 crop policy for video')
            arg('--out', default=str(ROOT / 'out-wall-text'))
        if name in ('render', 'qa', 'album', 'verdict', 'export'):
            arg('--batch', required=True)
        if name == 'verdict':
            arg('--value', required=True, choices=['approve', 'reject'])
        if name == 'broll':
            from wall_text_broll import register
            register(s)
