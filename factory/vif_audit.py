"""Independent plan-level semantic audit. Final pixels/speech/human remain pending 17b."""
from __future__ import annotations
import json
from pathlib import Path
from concepts import positive_directives
from prompt_builder import load_presets
from vif_assets import digest, validate_bindings, canonical_index
from vif_copycheck import require_copy
from vif_script import check_roles


def audit_outputs(outputs, items, presets=None):
    from vif_concepts import attribution
    presets = presets or load_presets()
    conflicts, warnings = [], []
    by_id = {o['id']: o for o in outputs}
    try:
        validate_bindings(items)
    except ValueError as exc:
        conflicts.append(str(exc))
    for o in outputs:
        prefix = o['id'] + ': '
        snap = o.get('effective_snapshot')
        if not snap:
            conflicts.append(prefix + 'legacy_unverified: no concept snapshot')
            continue
        c, r = snap['controls'], snap['resolved']
        stages = [i for i in items if i['output_id'] == o['id']]
        def fail(message): conflicts.append(prefix + message)
        for issue in check_roles(r['beats'], c['formula']): fail(issue)
        if r.get('formula_status') != 'implemented': fail('formula not implemented')
        if digest(r['spoken_hook']) != digest(o['script']['lines'][0]['text']): fail('hook speech mismatch')
        if r['persona'].get('dossier') not in snap['concept']['authored']['personas']: fail('persona dossier cast mismatch')
        hook = r['hook_meta']
        expected_hook = next((h for h in presets['hooks'] if h['id'] == c['hook']), None)
        if hook != expected_hook or digest(hook) != r['hook_meta_sha256']: fail('hook metadata/ID mismatch')
        if not hook.get('use', True) or hook['angle'] != c['angle']: fail('hook disabled/wrong angle')
        meta = presets.get('hook_meta', {}).get(c['hook'], {})
        gender = 'female' if c['persona'].startswith(('woman', 'mom', 'grandma')) else 'male'
        if meta.get('cast', 'neutral') not in ('neutral', gender): fail('hook cast vs persona conflict')
        scene = r['scene_binding']
        original = presets['scenes'].get(c['scene'])
        if not original or scene['facts'] != original or scene['facts_sha256'] != digest(original): fail('scene facts not resolved')
        if scene.get('adaptation') != 'split_action_to_broll' or scene.get('unfulfilled'): fail('scene adaptation incomplete')
        pin = snap['concept']['authored'].get('hook_scenes', {}).get(c['hook'])
        if pin and pin != c['scene']: fail('hook scene pin not met')
        if meta.get('subject') not in (None, 'general', 'identity', scene.get('subject')): fail('hook subject vs scene conflict')
        if scene['time_state'] == 'after': fail('after scene cannot realise problem/before')
        for b in r['beats']:
            perf = b['performance']
            if perf['arc_role'] not in ('either', b['time_state']): fail('emotion/beat time-state conflict: ' + b['id'])
            if r['performance_by_beat'].get(b['id']) != perf: fail('performance projection mismatch')
            if b['scene'] != c['scene']: fail('beat scene mismatch')
            if not b.get('visual_subject') or not b.get('source'): fail('beat visual/source absent')
        if r['archetype'].get('person') == 'none': fail('object archetype cannot perform presenter')
        if r['archetype'].get('arc_roles') and r['performance_profile']['before']['arc_role'] not in r['archetype']['arc_roles']:
            fail('archetype conflicts with emotion arc')
        if r['persona'] != presets['personas'].get(c['persona']): fail('persona snapshot differs from preset')
        if r['archetype'] != presets['archetypes'].get(c['archetype']): fail('archetype snapshot differs from preset')
        for field in ('sub', 'story', 'chat'):
            value = r.get('authored_copy', {}).get(field)
            if value:
                texts = value if isinstance(value, list) else [value]
                if any(t not in o['script']['spoken'] for t in texts): fail('authored copy omitted: ' + field)
        for st in stages:
            if st['stage'] == 'character' or st['stage'].startswith('lipsync'):
                target = r['performance_profile']['after' if st.get('segment') == 'c' else 'before']
                positive = positive_directives(st.get('prompt') or '')
                for emotion in presets['emotions'].values():
                    phrase = emotion['face'].removeprefix('looking ')
                    if phrase != target['face'].removeprefix('looking ') and phrase in positive:
                        fail('competing emotion directive: ' + emotion['id'])
            if st['stage'] == 'character':
                prompt = st['prompt'] or ''
                for fact in [r['persona_look'], scene['location'], r['performance_profile']['before']['face'],
                             r['performance_profile']['before']['body'], r['archetype'].get('prompt', ''), (r.get('vibe') or {}).get('prompt', '')]:
                    if fact and fact not in prompt: fail('character prompt omits resolved identity/scene/performance')
                if 'calm and slightly worried' in prompt: fail('legacy hard-coded emotion')
            if st['stage'].startswith('lipsync'):
                if not 0 < st['params'].get('duration', 0) <= 15: fail('lipsync duration upper bound >15/missing')
                perf = r['performance_profile']['before' if st['segment'] == 'a' else 'after']
                if perf['face'] not in (st['prompt'] or '') or perf['body'] not in (st['prompt'] or ''):
                    fail('lipsync omits resolved emotion')
            if st['stage'].startswith('insert'):
                bs = [b for b in r['beats'] if b['id'] in st.get('beat_ids', [])]
                if not bs or [b['visual_subject'] for b in bs] != st.get('visual_subject'):
                    fail('B-roll beat/visual subject mismatch')
                if st.get('source_scene_sha256') != scene['facts_sha256']: fail('B-roll source scene mismatch')
                prompt = st['prompt'] or ''
                if scene['location'] not in prompt: fail('B-roll location omitted')
                if 'mechanism' in st.get('beat_ids', []) and 'listings' not in prompt: fail('mechanism B-roll does not depict listings')
                if 'offer' in st.get('beat_ids', []) and 'requests' not in prompt: fail('offer B-roll does not depict requests')
        body_ids = {b['id'] for b in r['beats'] if b['semantic_role'] not in ('hook', 'proof', 'cta')}
        covered = {bid for st in stages if st['stage'].startswith('insert') for bid in st.get('beat_ids', [])}
        if body_ids != covered: fail('B-roll does not cover every body beat')
        timing = r.get('timing_plan', {})
        if not 0 <= timing.get('first_word_s', 99) <= .5: fail('first word planned >0.5 s')
        if timing.get('reference_median_avg_shot_s') != 2.85: fail('Guardio reference missing/mislabelled')
        if o['script']['est_s'] > c['duration_target_s'] + 2: fail('duration cannot fit required copy')
        for shot in timing.get('broll_shots', []):
            if shot['duration_s'] > r['pacing']['max_broll_shot_s']: fail('planned B-roll shot exceeds pacing bound')
        if abs(o['script']['est_s'] - c['duration_target_s']) > 2:
            warnings.append(prefix + 'estimated duration differs from target >2 s; measured timing/human pending')
        parent = by_id.get(o.get('base_ref'))
        if o.get('base_ref') and not parent: fail('parent missing/ambiguous')
        if parent:
            try:
                changed, locked, derived = attribution(parent['effective_snapshot'], snap, list(o['changed']))
                if changed != o['changed'] or locked != o['locked'] or derived != o['derived_changed']:
                    fail('attribution metadata differs from actual diff')
                if set(changed) <= {'hook', 'brand', 'pacing'}:
                    own_character = next((st for st in stages if st['stage'] == 'character'), None)
                    parent_character = next((st for st in items if st['output_id'] == parent['id'] and st['stage'] == 'character'), None)
                    if own_character and parent_character and canonical_index(items, own_character['index']) != canonical_index(items, parent_character['index']):
                        fail('identity not locked to exact same character stage')
            except ValueError as exc: fail(str(exc))
        try:
            require_copy(o, stages, presets, checked=bool(o.get('copy_check')))
        except ValueError as exc: fail(str(exc))
    return {'status': 'fail' if conflicts else 'pass', 'conflicts': conflicts, 'warnings': warnings,
            'final': 'pending_17b', 'human': 'pending'}


def cmd_audit(a):
    from core import read_json
    from vif_copycheck import gate_batch
    bdir = Path(a.batch)
    try:
        batch = read_json(bdir / 'batch.json')
        outputs = read_json(bdir / 'outputs.json', [])
        gate_batch(batch, outputs)
        result = audit_outputs(outputs, batch['items'])
    except (ValueError, KeyError, TypeError) as exc:
        result = {'status': 'fail', 'conflicts': [str(exc)], 'final': 'pending_17b', 'human': 'pending'}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 2 if result['conflicts'] else 0
