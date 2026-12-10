"""Side-effect-free resolution of frozen concept snapshots and one-factor rows."""
from __future__ import annotations
import copy
import math
from concepts import load_concepts, canonical_emotion
from prompt_builder import allowed_number_sources
from vif_assets import digest
from vif_script import compile_formula, project, sentence, estimate
from vif_recipes import concept_capability, concept_segments

AXES = ('hook', 'persona', 'emotion', 'scene', 'archetype', 'vibe', 'recipe', 'voice', 'pacing', 'brand')
ROW_KEYS = {'concept', 'recipe', 'vary', 'n', 'change', 'label', 'base', 'duration_s', 'ratio', 'budget_credits'}
PACING = {'reference': (2.85, 3.7), 'measured': (3.5, 4.2), 'brisk': (2.3, 3.0)}
DEPENDENCIES = {
    'hook': {'hook_meta', 'hook_meta_sha256', 'spoken_hook', 'hook_plate', 'beats', 'segments', 'spoken_sha256', 'plates', 'captions_source', 'timing_plan'},
    'persona': {'persona', 'persona_look', 'identity_ref'},
    'emotion': {'performance_profile', 'performance_by_beat', 'beats'},
    'scene': {'scene_binding', 'beats', 'plates'},
    'archetype': {'archetype'}, 'vibe': {'vibe'}, 'recipe': {'recipe_sha256', 'capability', 'segments'},
    'voice': {'voice'}, 'pacing': {'pacing', 'timing_plan'}, 'brand': {'brand'},
}


def changes(value):
    if value is None:
        return {}
    if isinstance(value, dict):
        result = dict(value)
    elif isinstance(value, list):
        result = {}
        for pair in value:
            if not isinstance(pair, str) or '=' not in pair:
                raise ValueError('change must contain axis=value strings')
            axis, val = pair.split('=', 1)
            if axis in result:
                raise ValueError(f'duplicate change {axis}')
            result[axis] = None if val == 'null' else val
    else:
        raise ValueError('change must be an object or a list of axis=value')
    if set(result) - set(AXES):
        raise ValueError(f'unknown change axes {sorted(set(result) - set(AXES))}')
    if any(v is None and k != 'vibe' for k, v in result.items()):
        raise ValueError('only vibe is nullable')
    return result


def validate_rows(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError('from-file needs a non-empty JSON array')
    out, labels = [], set()
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or set(row) - ROW_KEYS:
            raise ValueError(f'row {i}: unknown fields or not an object')
        r = dict(row)
        budget = r.get('budget_credits')
        if budget is not None and (type(budget) not in (int, float) or not math.isfinite(budget) or budget <= 0):
            raise ValueError('budget_credits must be positive and finite')
        label = r.get('label', f'row-{i + 1}')
        if not isinstance(label, str) or not label.strip() or label in labels:
            raise ValueError('labels must be unique non-empty strings')
        if r.get('base') is not None and r['base'] not in labels:
            raise ValueError(f'{label}: missing/future base {r["base"]}')
        if not r.get('base') and (not r.get('concept') or not r.get('recipe')):
            raise ValueError(f'{label}: independent row needs concept and recipe')
        if type(r.get('n', 1)) is not int or not 1 <= r.get('n', 1) <= 1000:
            raise ValueError('n must be 1..1000')
        if r.get('vary') is not None and r['vary'] not in AXES:
            raise ValueError(f'vary must be one axis from {AXES}')
        r['change'] = changes(r.get('change'))
        if r.get('vary') in r['change']:
            raise ValueError('cannot vary and change the same axis')
        if r.get('base') and len(r['change']) + bool(r.get('vary')) > 1:
            raise ValueError('one-factor child accepts exactly one primary axis')
        r['label'], r['n'] = label, r.get('n', 1)
        out.append(r)
        labels.add(label)
    return out


def profile(presets, concept, emotion):
    if emotion == 'worried_low_intensity':
        first = dict(presets['emotions']['worried'], intensity=.2,
                     directive='Subtle worry, low intensity; no broad smile.')
        last = dict(presets['emotions'][concept['emotion_arc'][-1]], intensity=.4)
    elif emotion == concept['id'].lower() + '_arc':
        first = dict(presets['emotions'][concept['emotion_arc'][0]], intensity=.4)
        last = dict(presets['emotions'][concept['emotion_arc'][-1]], intensity=.4)
    else:
        eid = canonical_emotion(presets, emotion)
        if eid not in presets['emotions']:
            raise ValueError(f'unknown emotion/profile {emotion}')
        first = dict(presets['emotions'][eid], intensity=.4)
        last = dict(presets['emotions'][concept['emotion_arc'][-1]], intensity=.4)
    if first['arc_role'] == 'after':
        raise ValueError(f'{emotion}: after emotion cannot perform problem/before; use worried_low_intensity')
    return {'before': first, 'after': last}


def validate_controls(p, concept, controls, recipe):
    cap = concept_capability(recipe)
    if not set(concept['formats']) & set(cap['formats']):
        raise ValueError('concept formats have no honest video capability mapping')
    if controls['persona'] not in p['personas']:
        raise ValueError(f"unknown persona {controls['persona']}")
    persona = p['personas'][controls['persona']]
    # Changing a persona is allowed within the declared dossier cast; never alter voice/scene.
    if persona.get('dossier') not in concept['personas']:
        raise ValueError('persona outside concept dossier cast')
    if controls['scene'] not in p['scenes']:
        raise ValueError(f"unknown scene {controls['scene']}")
    scene = p['scenes'][controls['scene']]
    if controls['angle'] not in scene['angles'] or scene['person'] == 'none':
        raise ValueError('scene incompatible with concept presenter')
    if scene['time_state'] == 'after':
        raise ValueError('after-scene conflicts with before/problem beats')
    if controls['brand'] not in ('on', 'off') or controls['pacing'] not in PACING:
        raise ValueError('invalid brand/pacing')
    if controls['voice'] != 'sterling_fixed':
        raise ValueError('voice variation unavailable: no verified alternate delivery/voice profile; cannot truthfully vary voice')
    arch = p['archetypes'].get(controls['archetype'])
    if not arch or arch.get('person') == 'none' or arch.get('medium') == 'illustration':
        raise ValueError('archetype incompatible with realistic presenter capability')
    perf = profile(p, concept, controls['emotion'])
    if arch.get('arc_roles') and perf['before']['arc_role'] not in arch['arc_roles']:
        raise ValueError('archetype conflicts with before emotion arc; explicit new revision required')
    if controls['vibe'] is not None and controls['vibe'] not in p['vibes']:
        raise ValueError('unknown vibe')
    if controls['ratio'] not in recipe['ratios'] or controls['duration_target_s'] not in recipe['durations']:
        raise ValueError('duration/ratio not offered by recipe')
    hook = next((h for h in p['hooks'] if h['id'] == controls['hook']), None)
    if not hook or not hook.get('use', True):
        raise ValueError(f"unknown/disabled hook {controls['hook']}")
    if hook['angle'] != controls['angle'] or controls['awareness'] not in hook.get('awareness', [controls['awareness']]):
        raise ValueError('hook angle/awareness incompatible')
    if hook.get('personas') and persona.get('dossier') not in hook['personas']:
        raise ValueError('hook dossier persona tags incompatible')
    if hook.get('allowed_formats') and not set(hook['allowed_formats']) & set(cap['formats']) & set(concept['formats']):
        raise ValueError('hook static format has no mapped recipe capability')
    meta = p.get('hook_meta', {}).get(hook['id'], {})
    cast = meta.get('cast', 'neutral')
    gender = 'female' if controls['persona'].startswith(('woman', 'mom', 'grandma')) else 'male'
    if cast not in ('neutral', gender):
        raise ValueError('hook cast conflicts with persona')
    pin = concept.get('hook_scenes', {}).get(hook['id'])
    if pin and pin != controls['scene']:
        raise ValueError(f'hook scene pin requires {pin}; cannot silently change scene')
    if meta.get('subject') not in (None, 'general', 'identity', scene.get('subject')):
        raise ValueError('hook subject conflicts with scene')
    return hook, scene, perf, cap


def scene_binding(scene):
    return {'id': scene['id'], 'location': scene['location'], 'props': copy.deepcopy(scene['props']),
            'cast': scene['cast'], 'cast_roles': scene.get('cast_roles', {}), 'subject': scene.get('subject'),
            'time_state': scene['time_state'], 'camera': 'eye-level half-body, static camera',
            'presenter': 'Direct address after the illustrative moment; props at table level, mouth unobstructed.',
            'illustrative_beats': ['problem', 'pain', 'story', 'before'],
            'moment': scene['moment'], 'screen_text': scene.get('screen_text'),
            'adaptation': 'split_action_to_broll', 'facts_sha256': digest(scene),
            'facts': copy.deepcopy(scene), 'unfulfilled': [], 'verification': 'plan_only; human/frame review pending'}


def brand_snapshot(p, enabled):
    return {'enabled': enabled, 'preset': copy.deepcopy(p['brand']), 'preset_sha256': digest(p['brand']),
            'font': {'family': 'Geist', 'file': None, 'sha256': None, 'status': 'pending_17b_packaging'},
            'palette': {'ink': '#16181B', 'body': '#363B41', 'accent': '#0E93B8', 'accent_light': '#16AAD2',
                        'surface': '#FBFCFD', 'surface_alt': '#F4F6F8', 'danger': '#C23B3B', 'success': '#0E8A5E', 'white': '#FFFFFF'},
            'cta': {'fill': '#0E93B8', 'text': '#FFFFFF', 'radius_px': 24}, 'render_status': 'pending_17b'}


def resolved_snapshot(p, lib, concept, controls, parent=None):
    recipe = lib['recipes'].get(controls['recipe'])
    if not recipe:
        raise ValueError('unknown recipe')
    hook, scene, perf, cap = validate_controls(p, concept, controls, recipe)
    if parent:
        snapshot = copy.deepcopy(parent)
        resolved = snapshot['resolved']
        beats = resolved['beats']
        for b in beats:
            if b['semantic_role'] == 'hook':
                b['text'] = sentence(hook['text'])
                b['duration_budget_s'] = estimate([b['text']])
            b['scene'] = controls['scene']
            b['performance'] = copy.deepcopy(perf['after' if b['time_state'] == 'after' else 'before'])
        script = project(beats, controls['awareness'])
    else:
        binding = scene_binding(scene)
        beats, script, authored = compile_formula(concept, hook, p, controls, perf, binding)
        resolved = {'beats': beats, 'authored_copy': authored,
                    'authored_source_map': {k: {'source': f"concept:{concept['id']}/{k}", 'copy': copy.deepcopy(v)} for k, v in authored.items()},
                    'formula_status': 'implemented', 'formula_roles': [b['semantic_role'] for b in beats],
                    'labels': ['Actor portrayal · AI-generated', 'Dramatization', 'Illustrative B-roll'] if controls.get('disclosure') == 'allow' else [],
                    'label_requirements': ['Actor portrayal · AI-generated', 'Dramatization', 'Illustrative B-roll'] if controls.get('disclosure') == 'allow' else [],
                    'copy_policy': {'guardrails': copy.deepcopy(p['guardrails']),
                                    'number_sources': allowed_number_sources(p['angles'][controls['angle']], p['personas'][controls['persona']])},
                    'caption_policy': {'max_words': 4, 'max_chars': 26, 'cta_mode': 'spoken_and_plate'},
                    'models_schema_sha256': digest({'status': 'schema checked by executor before quote', 'models': [s['model'] for s in recipe['stages']]}),
                    'demo': 'unavailable: no verified real product UI',
                    'trigger_bindings': {t: ['hook', 'story' if concept['formula'] == 'HSO' else 'problem'] for t in concept.get('trigger_stack', [])}}
        snapshot = {'schema': 'persprotect.video-effective/v1',
                    'concept': {'id': concept['id'], 'revision_sha256': digest(concept), 'status': concept['status'],
                                'source': concept['source'], 'dossier_angle': concept['dossier_angle'], 'title': concept['name'],
                                'authored': copy.deepcopy(concept)}, 'resolved': resolved,
                    'audit': {'plan': 'pending', 'final': 'pending_17b', 'human': 'pending'}}
        if hook.get('attribution'):
            resolved['labels'].append('Source: ' + hook['attribution'])
            resolved['label_requirements'].append('Source: ' + hook['attribution'])
    persona = p['personas'][controls['persona']]
    resolved.update(hook_meta=copy.deepcopy(hook), hook_meta_sha256=digest(hook), spoken_hook=script['lines'][0]['text'],
                    hook_plate=hook['text'], persona=copy.deepcopy(persona), persona_look=persona.get('look_neutral') or persona['look'],
                    scene_binding=scene_binding(scene), performance_profile=perf,
                    performance_by_beat={b['id']: b['performance'] for b in beats},
                    archetype=copy.deepcopy(p['archetypes'][controls['archetype']]),
                    vibe=copy.deepcopy(p['vibes'].get(controls['vibe'])),
                    voice={'id': lib['voices']['male']['voice_id'], 'model': 'elevenlabs_v4',
                           'stability': .45, 'similarity_boost': .8, 'rate': 1.0, 'verified': 'historical_ASR_only; listening pending'},
                    brand=brand_snapshot(p, controls['brand'] == 'on'),
                    pacing={'mean_shot_target_s': PACING[controls['pacing']][0], 'max_broll_shot_s': PACING[controls['pacing']][1], 'speech_rate_change': False},
                    segments=[{'id': s, 'role': 'aroll' if s in ('a', 'c') else 'inserts', 'beat_ids': ids,
                               'text_sha256': digest(script['segments'][s])} for s, ids in concept_segments(beats).items()],
                    spoken_sha256=digest(script['spoken']), body_sha256=digest([b['text'] for b in beats if b['id'] != 'hook']),
                    cta=script['cta'], plates=[hook['text'], script['cta']] + ([scene['screen_text']] if scene.get('screen_text') else []),
                    captions_source=script['spoken'], recipe_sha256=digest({'recipe': recipe, 'contract': 'concept-isolated-hook/v1'}), capability=cap)
    resolved['policy_sha256'] = digest(resolved['copy_policy'])
    shots = []
    offset = script['segment_est_s']['a']
    for b in beats:
        if b['semantic_role'] in ('hook', 'proof', 'cta'): continue
        length = b['duration_budget_s']
        count = max(1, math.ceil(length / PACING[controls['pacing']][0]))
        for n in range(count):
            shots.append({'beat_id': b['id'], 'visual_subject': b['visual_subject'],
                          'start_s': round(offset + n * length / count, 2), 'duration_s': round(length / count, 2)})
        offset += length
    resolved['timing_plan'] = {'first_word_s': 0.0, 'status': 'estimated; measured alignment pending',
                               'reference_median_avg_shot_s': 2.85, 'broll_shots': shots,
                               'segments_est_s': copy.deepcopy(script['segment_est_s'])}
    if not parent or parent['controls']['persona'] != controls['persona']:
        resolved['identity_ref'] = {'asset_id': 'character', 'sha256': digest({'look': resolved['persona_look']}),
                                    'status': 'planned_identity_input; verified media hash pending'}
    snapshot['controls'] = copy.deepcopy(controls)
    return snapshot, script


def attribution(parent, child, declared):
    changed = {a: [parent['controls'][a], child['controls'][a]] for a in AXES if parent['controls'][a] != child['controls'][a]}
    if not changed:
        raise ValueError('no-op iteration; no distinct effective variation')
    if len(changed) != 1 or set(changed) != set(declared):
        raise ValueError('one-factor attribution differs from declared axis')
    axis = next(iter(changed))
    diff = [k for k in sorted(set(parent['resolved']) | set(child['resolved'])) if parent['resolved'].get(k) != child['resolved'].get(k)]
    if set(diff) - DEPENDENCIES[axis]:
        raise ValueError(f'undeclared resolved diff: {sorted(set(diff) - DEPENDENCIES[axis])}')
    if 'beats' in diff:
        allowed = {'hook': {'text', 'duration_budget_s'}, 'emotion': {'performance'}, 'scene': {'scene'}}[axis]
        for before, after in zip(parent['resolved']['beats'], child['resolved']['beats']):
            bdiff = {k for k in before if before[k] != after[k]}
            if bdiff - allowed or (axis == 'hook' and bdiff and before['id'] != 'hook'):
                raise ValueError('undeclared body/formula beat change')
    return changed, [a for a in AXES if a not in changed], diff


def candidates(axis, p, c, controls, lib):
    if axis == 'hook': return c['hook_ids']
    if axis == 'persona': return [k for k, v in p['personas'].items() if v.get('dossier') in c['personas']]
    if axis == 'scene': return [c['scene']] + c.get('alt_scenes', [])
    if axis == 'emotion': return [c['id'].lower() + '_arc', 'worried_low_intensity'] + list(p['emotions'])
    if axis == 'archetype': return list(p['archetypes'])
    if axis == 'vibe': return list(p['vibes'])
    if axis == 'brand': return ['off', 'on']
    if axis == 'pacing': return list(PACING)
    if axis == 'recipe': return ['ugc_presenter_sandwich', 'faceless_voiced_montage']
    raise ValueError('voice variation unavailable: no verified alternate voice profile')


def resolve_rows(rows, p, lib):
    rows = validate_rows(rows)
    concepts = {c['id']: c for c in load_concepts(p)}
    outputs, bases, notes, effective_keys = [], {}, [], set()
    for row in rows:
        parent = bases.get(row.get('base'))
        if parent:
            c = concepts[parent['effective_snapshot']['concept']['id']]
            controls = copy.deepcopy(parent['effective_snapshot']['controls'])
            for field, old in [('concept', c['id']), ('recipe', controls['recipe']),
                               ('ratio', controls['ratio']), ('duration_s', controls['duration_target_s'])]:
                if field in row and row[field] != old:
                    raise ValueError(f'{field} assertion differs from parent; use explicit change/new base')
        else:
            c = concepts.get(row.get('concept'))
            if c is None: raise ValueError('unknown concept')
            personas = [k for k, v in p['personas'].items() if v.get('dossier') in c['personas']]
            persona = 'grandpa_68' if 'grandpa_68' in personas else personas[0]
            controls = {'angle': c['angle'], 'awareness': c['awareness'], 'formula': c['formula'],
                        'hook': c['hook_ids'][0], 'persona': persona, 'scene': c['hook_scenes'].get(c['hook_ids'][0], c['scene']),
                        'emotion': c['id'].lower() + '_arc', 'archetype': 'peer', 'vibe': None, 'brand': 'off',
                        'recipe': row['recipe'], 'voice': 'sterling_fixed', 'pacing': 'reference',
                        'ratio': row.get('ratio', '9:16'), 'duration_target_s': row.get('duration_s', 25)}
        from production import controls as production_controls
        controls['disclosure'] = production_controls(p)['disclosure']
        controls.update(row['change'])
        vary = row.get('vary')
        choices = candidates(vary, p, c, controls, lib) if vary else [None]
        emitted, skipped = [], []
        for value in choices:
            candidate = dict(controls, **({vary: value} if vary else {}))
            base = parent or (emitted[0] if emitted else None)
            try:
                snap, script = resolved_snapshot(p, lib, c, candidate, base['effective_snapshot'] if base else None)
                if base:
                    declared = [vary] if vary else list(row['change'])
                    changed, locked, derived = attribution(base['effective_snapshot'], snap, declared)
                else:
                    changed, locked, derived = {}, list(AXES), []
                creative_key = digest({'controls': snap['controls'], 'resolved': snap['resolved']})
                if creative_key in effective_keys:
                    raise ValueError('duplicate effective content; reroll is unavailable')
                output = {'id': f'VIV_{len(outputs) + len(emitted) + 1:03d}', 'media': 'video',
                          'label': row['label'], 'kind': 'variation' if base else 'base',
                          'experiment': {'label': row['label'], 'base': row.get('base'), 'vary': vary},
                          'base_ref': base['id'] if base else None, 'parent_id': base['id'] if base else None,
                          'changed': changed, 'locked': locked, 'derived_changed': derived,
                          'effective_snapshot': snap, 'disclosure': candidate['disclosure'], 'script': script, 'labels': snap['resolved']['labels'],
                          'recipe': candidate['recipe'], 'template': lib['recipes'][candidate['recipe']]['template'],
                          'recipe_status': 'concept_plan_only; exact variant untested',
                          'angle': c['angle'], 'awareness': c['awareness'], 'persona': candidate['persona'],
                          'hook': snap['resolved']['spoken_hook'], 'hook_id': candidate['hook'],
                          'duration_s': candidate['duration_target_s'], 'ratio': candidate['ratio'],
                          'segment_roles': {'a': 'aroll', 'b': 'inserts', 'c': 'aroll'},
                          'reference_ids': [], 'local_only': bool(base and set(changed) <= {'brand', 'pacing'})}
                from vif_copycheck import require_copy
                require_copy(output, [], p)
                emitted.append(output)
                effective_keys.add(creative_key)
                if len(emitted) >= row['n']: break
            except ValueError as exc:
                if not vary: raise
                skipped.append(f'{vary}={value}: {exc}')
        if not emitted:
            raise ValueError(f"{row['label']}: no compatible distinct candidate: {'; '.join(skipped)}")
        if len(emitted) < row['n']:
            notes.append(f"{row['label']}: emitted {len(emitted)}/{row['n']}; candidates exhausted; " + '; '.join(skipped))
        outputs.extend(emitted)
        bases[row['label']] = emitted[0]
    return outputs, notes
