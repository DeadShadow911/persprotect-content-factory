"""Formula contracts and a single lossless beat AST for concept video copy."""
from __future__ import annotations
import copy
import math
import re
from prompt_builder import make_copy
from vif_assets import digest

FORMULAS = {
    'PAS': ['hook', 'problem', 'pain', 'mechanism', 'offer', 'cta'],
    'BAB': ['hook', 'before', 'after', 'mechanism', 'offer', 'cta'],
    'HSO': ['hook', 'story', 'offer', 'cta'],
    'FAB': ['hook', 'feature', 'advantage', 'benefit', 'offer', 'cta'],
    'contrast': ['hook', 'problem', 'mechanism', 'offer', 'cta'],
}
REVIEWED_C01 = {
    'problem': 'Blocking hides one caller.',
    'pain': 'Another unwanted call can still arrive.',
    'mechanism': 'Sites that sell personal details may list numbers like yours.',
    'offer': 'PersProtect files removal requests for you, so you do not have to fill in opt-out forms.',
    'proof': 'We re-check every 30 days.',
    'cta': 'Check your email free.',
}


def sentence(text):
    return text.strip() if text.strip().endswith(('.', '?', '!')) else text.strip() + '.'


def estimate(lines):
    return round(sum(len(re.findall(r"\b[\w'-]+\b", t)) / 2.6 + .35 for t in lines), 1)


def check_roles(beats, formula):
    required = FORMULAS.get(formula)
    if not required:
        return ['unknown formula']
    roles = [b.get('semantic_role') for b in beats if b.get('text', '').strip()]
    pos = -1
    for role in required:
        try:
            pos = roles.index(role, pos + 1)
        except ValueError:
            return [f'{formula}: missing or out-of-order required role {role}']
    semantics = {'problem': r'block|call|number', 'pain': r'call|unwanted|worried|unsure',
                 'before': r'call|unsure|worried', 'after': r'next step|control|requests',
                 'mechanism': r'sites|listings|personal details', 'offer': r'requests',
                 'feature': r'requests|re-check', 'advantage': r'forms|yourself',
                 'benefit': r'manage|control|practical', 'story': r'\bI\b|\bmy\b|incoming:|outgoing:',
                 'cta': r'check|email|result'}
    for b in beats:
        pattern = semantics.get(b.get('semantic_role'))
        if pattern and not re.search(pattern, b.get('text', ''), re.I):
            return [f"{formula}: role {b['semantic_role']} has no realised semantic content"]
    return []


def project(beats, awareness):
    """All spoken projections come from AST; never drop a required line to fit."""
    lines = [dict(b, beat=b['id']) for b in beats]
    groups = {'a': [b for b in beats if b['semantic_role'] == 'hook'],
              'b': [b for b in beats if b['semantic_role'] not in ('hook', 'proof', 'cta')],
              'c': [b for b in beats if b['semantic_role'] in ('proof', 'cta')]}
    segments = {s: ' '.join(b['text'] for b in bs) for s, bs in groups.items()}
    for line in lines:
        line['segment'] = next(s for s, bs in groups.items() if any(b['id'] == line['id'] for b in bs))
    return {'lines': lines, 'segments': segments,
            'segment_est_s': {s: estimate([b['text'] for b in bs]) for s, bs in groups.items()},
            'spoken': ' '.join(b['text'] for b in beats), 'est_s': estimate([b['text'] for b in beats]),
            'awareness': awareness, 'cta': next(b['text'] for b in beats if b['semantic_role'] == 'cta')}


def compile_formula(concept, hook, presets, controls, performance, scene_binding):
    formula = concept['formula']
    angle = presets['angles'][controls['angle']]
    authored = {k: copy.deepcopy(concept[k]) for k in ('sub', 'story', 'chat') if concept.get(k)}
    # BAB authored narrative cannot be reordered into before/after without changing events.
    if authored and formula != 'HSO':
        raise ValueError(f"{concept['id']}/{formula}: authored sub/story/chat cannot honestly fit this ordered contract; explicit copy revision required")
    if concept['id'] == 'C01':
        texts = dict(REVIEWED_C01)
        source = 'reviewed_copy:REVIEW-16/live-C01'
    else:
        generated = make_copy(angle, hook['text'], presets['personas'][controls['persona']],
                              ['sub', 'story', 'cta'], awareness=controls['awareness'])
        texts = {
            'problem': 'Blocking hides one caller.', 'pain': 'Another unwanted call can still arrive.',
            'before': 'Another unfamiliar number can leave you unsure whether to answer.',
            'after': 'There is a next step beyond blocking.',
            'mechanism': 'Sites that sell personal details may list numbers like yours.',
            'feature': 'PersProtect files removal requests and re-checks every 30 days.',
            'advantage': 'You do not have to fill in opt-out forms yourself.',
            'benefit': 'You have a practical next step to manage requests.',
            'story': ' '.join(([authored['story']] if authored.get('story') else []) +
                              (authored.get('chat') or []) + ([authored['sub']] if authored.get('sub') else [])) or generated['story'],
            'offer': REVIEWED_C01['offer'], 'proof': REVIEWED_C01['proof'], 'cta': REVIEWED_C01['cta'],
        }
        source = f"dossier:{concept['dossier_angle']}/video-adaptation"
    texts['hook'] = sentence(hook['text'])
    roles = FORMULAS[formula][:-1] + ['proof', 'cta']
    beats = []
    for role in roles:
        text = sentence(texts[role])
        time_state = 'after' if role in ('after', 'benefit', 'offer', 'proof', 'cta') else 'before'
        visual = {'hook': 'presenter', 'problem': 'blocking', 'pain': 'unwanted_call',
                  'mechanism': 'listings', 'offer': 'requests', 'story': scene_binding['subject']}.get(role, role)
        beats.append({'id': role, 'semantic_role': role, 'line_ids': [role], 'text': text,
                      'source': ', '.join(f"concept:{concept['id']}/{k}" for k in authored) if role == 'story' and authored else source + '/' + role,
                      'visual_subject': visual, 'scene': controls['scene'], 'time_state': time_state,
                      'performance': copy.deepcopy(performance['after' if time_state == 'after' else 'before']),
                      'required': role != 'proof', 'optional': role == 'proof', 'duration_budget_s': estimate([text]),
                      'label_requirements': ['Dramatization'] if role == 'story' and controls.get('disclosure') == 'allow' else []})
    errors = check_roles(beats, formula)
    if errors:
        raise ValueError('; '.join(errors))
    script = project(beats, controls['awareness'])
    if script['est_s'] > controls['duration_target_s'] + 2:
        raise ValueError(f"{concept['id']}: required/authored copy needs ~{script['est_s']} s; duration fit may not drop roles")
    for s in ('a', 'c'):
        if math.ceil(script['segment_est_s'][s] * 1.15) + 1 > 15:
            raise ValueError(f'segment {s}: lipsync upper bound exceeds 15 s; sentence split required')
    return beats, script, authored


def project_static(beats, formula, fmt, density, authored, labels, word_budget, disclosure="omit"):
    """Pure static adaptation of the shared AST; no video contract is changed.

    Authored role lines are mandatory: the long video wording is never a silent
    fallback. Slot order is also reading order in build_concept_prompt.
    """
    required = FORMULAS.get(formula)
    if not required:
        raise ValueError('unknown formula')
    missing = [role for role in required if role != 'hook' and not authored.get(role, '').strip()]
    if missing:
        raise ValueError(f'{formula}: missing required roles: {", ".join(missing)}')
    ast = copy.deepcopy(beats)
    for beat in ast:
        role = beat['semantic_role']
        if role != 'hook':
            beat['text'] = authored.get(role, '').strip()
            beat['source'] = authored.get('_source', 'static-authored') + '/' + role
    errors = check_roles(ast, formula)
    if errors:
        raise ValueError('; '.join(errors))
    body = [b for b in ast if b['semantic_role'] not in ('hook', 'proof', 'cta')]
    result = {'hook': ast[0]['text'], 'labels': list(labels), 'cta': authored['cta']}
    if fmt == 'before_after':
        if formula not in ('BAB', 'contrast'):
            raise ValueError(f'{formula}: before_after capacity lacks ordered roles: ' + ', '.join(required[1:-1]))
        if density not in (None, 'hook_sub_cta'):
            raise ValueError(f'{formula}: before_after density cannot realise required panel roles and cta')
        result['panel_labels'] = [b['text'] for b in body[:2]]
        result['sub'] = ' '.join(b['text'] for b in body[2:])
        result['labels'] = (['Illustrative example'] if disclosure == 'allow' else []) + [x for x in labels if x.startswith('Source:')]
    elif fmt == 'chat_screenshot':
        raise ValueError(f'{formula}: chat_screenshot capacity lacks explicit static role projection')
    elif density in ('hook', 'hook_sub'):
        absent = required[1:] if density == 'hook' else ['cta']
        raise ValueError(f'{formula}: density={density} missing required roles: ' + ', '.join(absent))
    elif density == 'explainer':
        # The full lesson layout needs 2 explanation lines and 2 bullets.
        # Optional AST supports fill short HSO/contrast contracts honestly.
        supporting = [dict(id='support_' + role, semantic_role='support', text=authored[role],
                           source=authored.get('_source', 'static-authored') + '/' + role,
                           required=False, optional=True) for role in ('advantage', 'benefit') if authored.get(role)]
        proof = [b for b in ast if b['semantic_role'] == 'proof' and b['text']]
        tail = body[1:] + proof + supporting
        if len(tail) < 4:
            raise ValueError(f'{formula}: explainer capacity needs authored explanation and bullet roles')
        result.update(sub=body[0]['text'], explain=[b['text'] for b in tail[:2]],
                      bullets=[b['text'] for b in tail[2:4]])
        used = body + [b for b in tail if b not in body][:4-len(body[1:])]
        ast = [ast[0]] + used + [next(b for b in ast if b['semantic_role'] == 'cta')]
    elif fmt == 'story_note' or density == 'story':
        result['story'] = [b['text'] for b in body]
    else:
        result['sub'] = ' '.join(b['text'] for b in body)
    if density != 'explainer':
        ast = [b for b in ast if b['semantic_role'] in required]
    if any(b['semantic_role'] == 'story' for b in body) or result.get('story'):
        if disclosure == 'allow' and 'Dramatization' not in result['labels']:
            result['labels'].append('Dramatization')
    rendered = [result['hook']] + result.get('panel_labels', []) + ([result['sub']] if result.get('sub') else [])
    rendered += result.get('explain', []) + result.get('bullets', []) + result.get('story', []) + [result['cta']] + result['labels']
    words = sum(len(re.findall(r"\b[\w'-]+\b", text)) for text in rendered)
    if words > word_budget:
        raise ValueError(f'{formula}: format capacity {words}/{word_budget} words; required roles may not be dropped')
    return result, ast
