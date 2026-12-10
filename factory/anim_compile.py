"""Animated-static v1 contract and deterministic compiler (no browser/processes)."""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRESETS = HERE / 'presets' / 'anim'
VERSION = 'persprotect.animated-static/v2'
COMPILER = 'anim/2.1'
# Legacy rotation set (auto, --vary template); BRIEF-30 UI templates are opt-in only.
AUTO_TEMPLATES = ('A03', 'A01', 'A02', 'A13', 'A04', 'A06', 'A05', 'A10', 'A14')
UI_TEMPLATES = ('A15', 'A16', 'A17')
TEMPLATES = AUTO_TEMPLATES + UI_TEMPLATES
AXES = ('music', 'motion', 'font_profile', 'color_profile', 'template', 'hook', 'art',
        'layout_variant', 'style_profile', 'timing_profile', 'duration_s')
RATIOS = {'9:16': (1080, 1920), '4:5': (1080, 1350), '1:1': (1080, 1080)}
FORMULAS = {'PAS': ['problem', 'mechanism', 'offer', 'proof'],
            'BAB': ['before', 'after', 'offer'], 'contrast': ['before', 'after', 'offer'],
            'FAB': ['feature', 'advantage', 'benefit'], 'HSO': ['story', 'offer', 'proof']}


class Refusal(ValueError):
    def __init__(self, reason, detail='', code=3):
        self.reason, self.code = reason, code
        super().__init__(reason + (': ' + str(detail) if detail else ''))


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def obj(value, keys, required=None, where='object'):
    if not isinstance(value, dict) or set(value) - set(keys) or set(required or keys) - set(value):
        raise Refusal('schema', where + ' unknown/missing keys')


def number(value, low, high, where):
    if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
        raise Refusal('bad_range', where)


def template(tid):
    if tid not in TEMPLATES + ('L0',):
        raise Refusal('unknown_template', tid)
    root = PRESETS / 'templates' / tid
    data = read(root / 'template.json')
    data['_sha256'] = digest({'metadata': data, 'html': file_hash(root / 'template.html'),
                              'shared': file_hash(PRESETS / 'template.js'),
                              'css': file_hash(PRESETS / 'template.css')})
    return data


def profiles():
    return read(PRESETS / 'profiles.json')


def motion_value(motion, t, duration):
    """Canonical camera math; same formula is compiled to zoompan below."""
    kind = motion['preset']
    u = min(1, max(0, t / duration))
    ease = (1 - math.cos(math.pi * u)) / 2
    if kind == 'breathe':
        scale = 1 + motion['amplitude'] * (1 - math.cos(2 * math.pi * (t - motion['phase_s']) / motion['period_s'])) / 2
    elif kind == 'push':
        scale = 1 + (motion['to'] - 1) * ease
    elif kind == 'drift':
        scale = 1 + 2 * max(abs(motion['x']), abs(motion['y']))
    else:
        scale = 1
    return {'scale': scale, 'x': motion.get('x', 0) * (2 * ease - 1),
            'y': motion.get('y', 0) * (2 * ease - 1)}


def camera(kind='breathe', **params):
    defaults = {'none': {}, 'breathe': dict(amplitude=.05, period_s=15, phase_s=0),
                'push': dict(to=1.05), 'drift': dict(x=.02, y=.01), 'pop': {}, 'slide': {}}
    if kind not in defaults:
        raise Refusal('unsupported_effect', kind)
    result = dict(preset=kind, **defaults[kind])
    result.update(params)
    validate_motion(result, camera_only=True)
    return result


def validate_motion(m, duration=15, ids=(), camera_only=False):
    if not isinstance(m, dict):
        raise Refusal('schema', 'motion')
    kind = m.get('preset')
    keys = {'none': [], 'pop': [], 'slide': [], 'breathe': ['amplitude', 'period_s', 'phase_s'], 'push': ['to'],
            'drift': ['x', 'y'], 'sequential_highlight': ['order', 'at_s', 'fade_s', 'retain'],
            'text_pop': ['at_s'], 'text_slide': ['at_s', 'offset_px']}
    if kind not in keys or (camera_only and kind not in ('none', 'breathe', 'push', 'drift', 'pop', 'slide')):
        raise Refusal('unsupported_effect', kind)
    obj(m, ['preset'] + keys[kind], where='motion')
    if kind == 'breathe':
        number(m['amplitude'], .01, .08, 'amplitude')
        number(m['period_s'], 5, 30, 'period')
        number(m['phase_s'], 0, 30, 'phase')
    if kind == 'push':
        number(m['to'], 1.01, 1.12, 'push.to')
    if kind == 'drift':
        for key in ('x', 'y'):
            number(m[key], -.02, .02, key)
    if kind in ('text_pop', 'text_slide'):
        number(m['at_s'], 0, duration - 4 - (.25 if kind == 'text_pop' else .35), 'reveal final hold')
        if kind == 'text_slide':
            number(m['offset_px'], -32, 32, 'offset')
    if kind == 'sequential_highlight':
        if (not isinstance(m['order'], list) or not m['order'] or len(set(m['order'])) != len(m['order'])
                or not set(m['order']) <= set(ids) or not isinstance(m['at_s'], list)
                or len(m['at_s']) != len(m['order']) or m['at_s'] != sorted(set(m['at_s']))):
            raise Refusal('schema', 'highlight order/times')
        number(m['fade_s'], .25, .4, 'highlight fade')
        for t in m['at_s']:
            number(t, 0, duration - 4 - m['fade_s'], 'highlight final hold')
        if type(m['retain']) is not bool:
            raise Refusal('schema', 'retain')


def keyframes(motion, duration, fps=30):
    validate_motion(motion, duration, camera_only=True)
    return [dict(at_s=i / fps, **motion_value(motion, i / fps, duration))
            for i in range(round(duration * fps))]


def layer_keyframes(layers, duration, fps=30):
    """Canonical independent-layer transforms/opacity at exact frame times."""
    result = {}
    for layer in layers:
        m = layer['motion']
        if m['preset'] == 'none':
            continue
        if m['preset'] in ('breathe', 'push', 'drift'):
            raise Refusal('unsupported_effect', 'use world camera for ' + m['preset'])
        frames = []
        for i in range(round(duration*fps)):
            t = i/fps
            scale, opacity, y = 1, 1, 0
            if m['preset'] == 'sequential_highlight':
                index = m['order'].index(layer['id'])
                # Text retention and highlight retention are independent policies.
                at = layer.get('reveal_at_s', m['at_s'][index])
                opacity = 1 if at == 0 else min(1, max(0, (t-at)/m['fade_s']))
            else:
                d = .25 if m['preset'] == 'text_pop' else .35
                u = min(1, max(0, (t-m['at_s'])/d))
                opacity = u
                if m['preset'] == 'text_pop':
                    scale = .92+.08*u
                else:
                    y = m['offset_px']*(1-u)**3
            frames.append(dict(at_s=t, scale=scale, opacity=opacity, x_px=0, y_px=y))
        result[layer['id']] = frames
    return result


def lint_copy(copy_map, sources, presets):
    """No string bypasses lint; only authored email-check CTA may contain free."""
    from lint import lint_item, FREE_RE
    from prompt_builder import check_guardrails
    issues = []
    labels = [v for k, v in copy_map.items() if k.startswith('label_')]
    meta = next((h for h in presets['hooks'] if h['id'] == sources['hook_id']), {})
    for slot, text in copy_map.items():
        if not isinstance(text, str) or not text.strip() or re.search(r'<[^>]*>|https?://|\\[Nn]|\x00', text):
            raise Refusal('free_text', slot, 2)
        if FREE_RE.search(text) and (slot != 'cta' or text.rstrip('.') not in ('Take the free check', 'Check your email free')):
            raise Refusal('free_scope', slot, 2)
        # Labels and UI strings are checked as body copy, not as bank hook exceptions.
        field = slot if slot in ('hook', 'cta', 'story') else 'sub'
        candidate = {field: text, 'labels': labels}
        issues += [dict(i, slot=slot) for i in lint_item(candidate, meta if slot == 'hook' else {}, presets['guardrails']) if i['level'] == 'block']
        try:
            # Template-owned row ordinals are structural labels, not statistics.
            # They still pass lint_item above, and copy/schema bind them to the
            # fixed ui_strings list. All claim-bearing numbers use the old gate.
            if not (re.fullmatch(r'ui_number_[0-3]', slot) and text in ('1', '2', '3', '4', '01', '02', '03', '04')):
                check_guardrails(candidate, '', presets['guardrails'],
                                 presets['angles'][sources['angle']].get('proof_points', []), False)
        except ValueError as exc:
            issues.append({'slot': slot, 'rule': 'guardrails', 'detail': str(exc)})
    if issues:
        raise Refusal('copy', issues, 2)
    return True


def copy_from_sources(snapshot, sources, tmpl):
    obj(sources, ['angle', 'angle_label', 'hook_id', 'formula', 'roles', 'concept_sha256', 'roles_sha256'])
    if digest(sources['roles']) != sources['roles_sha256'] or sources['formula'] not in FORMULAS:
        raise Refusal('source_tamper', 'authored roles')
    snap = snapshot['copy']
    out = {}
    for name in ('hook', 'sub', 'cta'):
        if not snap.get(name):
            raise Refusal('missing_role', name)
        out[name] = snap[name]
    if not tmpl.get('omit_kicker'):
        out['kicker'] = sources['angle_label']
    for i, label in enumerate(snap.get('labels', [])):
        out[f'label_{i}'] = label
    for role in FORMULAS[sources['formula']]:
        value = sources['roles'].get(role)
        if role == 'proof' and tmpl['id'] == 'A05' and not value:
            continue
        if not isinstance(value, str) or not value.strip():
            raise Refusal('missing_role', role)
        out[role] = value
    for slot, text in tmpl['ui_strings'].items():
        out['ui_' + slot] = text
    # BRIEF-30: UI templates (A15/A16) and A04 `message` read extra authored
    # concept/angle roles (item_0..2, sender, message). They take the identical
    # lint and hash gates. Only roles OUTSIDE the formula are considered here, so
    # legacy templates (whose role_map is a subset of the formula roles) keep the
    # exact previous copy map, an unsupported formula still reaches the
    # `incompatible_cell` refusal in layers(), and A05's optional proof stays optional.
    formula_roles = set(FORMULAS[sources['formula']])
    mapped = tmpl['role_map'].get(sources['formula'], [])
    for role in sorted((set(mapped) | set(tmpl.get('authored_extra_roles', []))) - formula_roles - set(out)):
        value = sources['roles'].get(role)
        if isinstance(value, str) and value.strip():
            out[role] = value
        elif role in mapped:
            raise Refusal('missing_role', role)
    return out


def compile_layers(tmpl, ratio, copy_map, formula, art=None, layout_variant=None,
                   timing_profile='overview', duration_s=15, motion=None):
    from anim_layout import layers
    return layers(tmpl, ratio, copy_map, formula, art, layout_variant, timing_profile, duration_s, motion)


def compile_spec(snapshot, sources, tid='A03', ratio='9:16', track_id='mixkit_1210',
                 motion=None, font_profile='standard', color_profile='brand_light', legacy=None, art='auto', concept=None,
                 layout_variant=None, style_profile='light', timing_profile='overview', duration_s=15):
    from vif_brand import PALETTE, font_records
    from anim_music import track
    music = track(track_id)
    tmpl = template(tid)
    if tid=='L0' and (style_profile!='light' or font_profile!='standard' or color_profile!='brand_light' or timing_profile!='overview'):
        raise Refusal('legacy_not_editable','baked source has no style/timing controls')
    if ratio not in tmpl['ratios']:
        raise Refusal('incompatible_ratio', ratio)
    cp = copy_from_sources(snapshot, sources, tmpl)
    prof = profiles()
    from anim_art import select, validate, layout_policy
    layout_variant = layout_variant or tmpl['default_layout']
    art_policy = layout_policy(tmpl, layout_variant)
    if layout_variant=='text_only' or (layout_variant is None and tmpl['default_layout']=='text_only'):
        if art not in ('auto',None):raise Refusal('incompatible_art','text_only requires no-art')
        art=None
    else:
        art = select(snapshot, art_policy, ratio, concept) if art == 'auto' else art
    validate(art, snapshot, art_policy, ratio, concept)
    layout_variant = layout_variant or tmpl['default_layout']
    if style_profile not in prof['style_profile'] or timing_profile not in prof['timing_profile']:
        raise Refusal('unknown_profile')
    if duration_s not in (15, 20) or (timing_profile == 'slow20' and duration_s != 20):
        raise Refusal('incompatible_timing', 'slow20 requires 20 seconds')
    if style_profile == 'photo-dark' and art is None:
        raise Refusal('missing_art', 'photo-dark')
    spec = dict(version=VERSION, compiler=COMPILER, id=None, disclosure=snapshot.get('disclosure', 'omit'),
                canvas=dict(width=RATIOS[ratio][0], height=RATIOS[ratio][1], fps=30,
                            duration_s=duration_s, ratio=ratio, placement=ratio), concept_ref=snapshot['concept_ref'],
                effective_snapshot=copy.deepcopy(snapshot), effective_snapshot_sha256=digest(snapshot),
                copy_sources=copy.deepcopy(sources), copy=cp,
                template=dict(id=tid, version=tmpl['version'], sha256=tmpl['_sha256']),
                brand=dict(palette=PALETTE, fonts=font_records()),
                font_profile=font_profile, color_profile=color_profile,
                layout_variant=layout_variant, style_profile=style_profile, timing_profile=timing_profile,
                duration_s=duration_s,
                profiles_sha256=digest(prof), placement_sha256=digest(read(PRESETS / 'placements.json')),
                motion_scope='world', supersampling=1.5, art=art,
                readability_sha256=digest(read(PRESETS / 'readability.json')),
                art_selection_sha256=digest(read(PRESETS / 'art_selection.json')),
                motion=motion or camera(), editable_text=tid != 'L0', source=legacy,
                layers=compile_layers(tmpl, ratio, cp, sources['formula'], art, layout_variant, timing_profile, duration_s, motion),
                audio=dict(track_id=track_id, offset_s=music.get('suggested_offset_s', 0), fade_in_s=.4, fade_out_s=1.2,
                           target_lufs=-18, max_true_peak_dbtp=-1.5),
                music_ref=dict(sha256=music['sha256'], license_sha256=music['license_sha256']),
                variation=dict(pack_id=None, parent_id=None, primary_axis=None, changed=[], derived_changed=[],
                               locked=list(AXES), seed=0, interaction=False,pack_mode='test'), qa={})
    spec['keyframes'] = keyframes(spec['motion'], duration_s)
    spec['layer_keyframes'] = layer_keyframes(spec['layers'], duration_s)
    from anim_layout import metadata
    spec.update(metadata(spec))
    return spec


def _validate_spec(spec, presets=None, check_music=True):
    from prompt_builder import load_presets
    from vif_brand import PALETTE, font_records
    if spec.get('disclosure', 'omit') not in ('omit', 'allow'):
        raise Refusal('schema', 'disclosure')
    if spec.get('disclosure', 'omit') != spec.get('effective_snapshot', {}).get('disclosure', 'omit'):
        raise Refusal('snapshot_tamper', 'disclosure')
    obj({k:v for k,v in spec.items() if k != 'disclosure'}, ['version', 'compiler', 'id', 'canvas', 'concept_ref', 'effective_snapshot',
               'effective_snapshot_sha256', 'copy_sources', 'copy', 'template', 'brand', 'font_profile',
               'color_profile', 'profiles_sha256', 'placement_sha256', 'motion_scope', 'supersampling', 'motion', 'editable_text',
               'source', 'layers', 'audio', 'music_ref', 'variation', 'qa', 'keyframes', 'layer_keyframes',
               'art', 'readability_sha256', 'art_selection_sha256', 'layout_variant', 'style_profile',
               'timing_profile', 'duration_s', 'transform_groups', 'art_rois', 'surface_anchor',
               'visible_role_manifest', 'effective_capabilities'])
    if spec['version'] != VERSION or spec['compiler'] != COMPILER:
        raise Refusal('version')
    obj(spec['canvas'], ['width', 'height', 'fps', 'duration_s', 'ratio', 'placement'])
    c = spec['canvas']
    if c['ratio'] not in RATIOS or (c['width'], c['height']) != RATIOS[c['ratio']] or c['fps'] != 30 or c['placement'] != c['ratio']:
        raise Refusal('canvas')
    if c['duration_s'] not in (15, 20) or spec['duration_s'] != c['duration_s']:
        raise Refusal('duration')
    if spec['timing_profile'] not in profiles()['timing_profile'] or (spec['timing_profile']=='slow20' and c['duration_s']!=20):
        raise Refusal('incompatible_timing')
    if spec['style_profile'] not in profiles()['style_profile']:
        raise Refusal('unknown_profile')
    if spec['style_profile']=='photo-dark' and not spec['art']:
        raise Refusal('missing_art')
    number(spec['supersampling'], 1, 2, 'supersampling')
    if spec['id'] is not None and not re.fullmatch(r'AIF_\d{3,}_v\d+_(9x16|4x5|1x1)', spec['id']):
        raise Refusal('id')
    if not isinstance(spec['effective_snapshot'], dict) or digest(spec['effective_snapshot']) != spec['effective_snapshot_sha256']:
        raise Refusal('snapshot_tamper')
    obj({k:v for k,v in spec['effective_snapshot'].items() if k not in ('prompt_rev', 'disclosure', 'refs')}, ['angle', 'archetype', 'awareness', 'brand', 'concept_ref', 'copy',
        'emotion', 'emotion_source', 'format', 'framing', 'hook', 'hook_id', 'medium', 'persona', 'ratio',
        'scene', 'scene_source', 'style', 'text_density', 'text_side', 'vibe'], where='snapshot')
    obj(spec['effective_snapshot']['copy'], ['awareness', 'cta', 'hook', 'labels', 'story', 'sub'], where='snapshot.copy')
    frozen_copy = spec['effective_snapshot']['copy']
    if not isinstance(frozen_copy['labels'], list) or not all(isinstance(label, str) for label in frozen_copy['labels']):
        raise Refusal('schema', 'snapshot.copy.labels')
    if spec['effective_snapshot'].get('concept_ref') != spec['concept_ref']:
        raise Refusal('concept_tamper')
    obj(spec['template'], ['id', 'version', 'sha256'])
    tmpl = template(spec['template']['id'])
    if spec['template'] != dict(id=tmpl['id'], version=tmpl['version'], sha256=tmpl['_sha256']):
        raise Refusal('template_tamper')
    if c['ratio'] not in tmpl['ratios']:
        raise Refusal('incompatible_ratio')
    obj(spec['brand'], ['palette', 'fonts'])
    if spec['brand'] != dict(palette=PALETTE, fonts=font_records()):
        raise Refusal('brand_tamper')
    prof = profiles()
    if digest(prof) != spec['profiles_sha256']:
        raise Refusal('profile_tamper')
    if digest(read(PRESETS / 'placements.json')) != spec['placement_sha256']:
        raise Refusal('placement_tamper')
    if digest(read(PRESETS / 'readability.json')) != spec['readability_sha256']:
        raise Refusal('readability_tamper')
    if digest(read(PRESETS / 'art_selection.json')) != spec['art_selection_sha256']:
        raise Refusal('art_selection_tamper')
    for name in ('font_profile', 'color_profile'):
        if spec[name] not in prof[name]:
            raise Refusal('unknown_profile', name)
    if spec['motion_scope'] not in ('world', 'frame'):
        raise Refusal('motion_scope')
    if tmpl['id'] != 'L0' and spec['motion_scope'] != 'world':
        raise Refusal('motion_scope', 'editable copy stays pinned')
    validate_motion(spec['motion'], c['duration_s'], camera_only=True)
    if spec['keyframes'] != keyframes(spec['motion'], c['duration_s']):
        raise Refusal('keyframe_tamper')
    expected = copy_from_sources(spec['effective_snapshot'], spec['copy_sources'], tmpl)
    if spec['copy'] != expected:
        raise Refusal('unknown_string_slot_or_copy_tamper')
    lint_copy(expected, spec['copy_sources'], presets or load_presets())
    from anim_art import validate as validate_art
    ps = presets or load_presets()
    concept = next((i for i in ps['concepts'] if i['id'] == spec['concept_ref']), None)
    if not concept:
        raise Refusal('unknown_concept')
    sources=spec['copy_sources'];angle=ps['angles'][concept['angle']]
    authored=dict(angle.get('static_formula_roles',{}),**concept.get('static_formula_roles',{}))
    bank_hook=next((h for h in ps['hooks'] if h['id']==sources['hook_id'] and h.get('use',True)),None)
    if (not bank_hook or sources['hook_id'] not in concept['hook_ids'] or
            spec['effective_snapshot']['hook_id']!=sources['hook_id'] or expected['hook']!=bank_hook['text']):
        raise Refusal('source_tamper','authored bank hook')
    if (sources['concept_sha256']!=digest(concept) or sources['roles']!=authored or
            sources['formula']!=concept['formula'] or sources['angle']!=concept['angle'] or
            sources['angle_label']!=angle['label']):
        raise Refusal('source_tamper','current authored concept/roles')
    from anim_art import layout_policy
    validate_art(spec['art'], spec['effective_snapshot'], layout_policy(tmpl,spec['layout_variant']), c['ratio'], concept)
    expected_layers = compile_layers(tmpl, c['ratio'], expected, spec['copy_sources']['formula'], spec['art'],
                                    spec['layout_variant'], spec['timing_profile'], c['duration_s'], spec['motion'])
    from anim_layout import metadata
    for name, value in metadata(spec).items():
        if spec[name] != value:
            raise Refusal('capability_tamper', name)
    if not isinstance(spec['layers'], list) or len(spec['layers']) != len(expected_layers):
        raise Refusal('layer_tamper')
    for layer, expected_layer in zip(spec['layers'], expected_layers):
        obj(layer, expected_layer.keys())
        if {k:v for k,v in layer.items() if k != 'motion'} != {k:v for k,v in expected_layer.items() if k != 'motion'}:
            raise Refusal('layer_tamper')
        if layer['id'] in ('background', 'source', 'art') and layer['motion'] != {'preset': 'none'}:
            raise Refusal('layer_tamper', 'camera controls the background/source')
        validate_motion(layer['motion'], c['duration_s'], [x['id'] for x in spec['layers']])
        if (tmpl['id']=='A17' or expected_layer.get('field_highlight')) and layer['motion'] != expected_layer['motion']:
            raise Refusal('layer_tamper', 'template-owned task/field timing')
        if layer['id']=='hook' or layer['group']=='labels':
            if layer['motion']!={'preset':'none'}:
                raise Refusal('first_frame', 'hook and labels must be fully visible from t=0')
    if any(e['settled_hold_s']<4 for e in spec['visible_role_manifest']['entries']):
        raise Refusal('timing_readability', 'required role settled hold below 4 seconds')
    if spec['layer_keyframes'] != layer_keyframes(spec['layers'], c['duration_s']):
        raise Refusal('keyframe_tamper', 'layer keyframes')
    obj(spec['audio'], ['track_id', 'offset_s', 'fade_in_s', 'fade_out_s', 'target_lufs', 'max_true_peak_dbtp'])
    a = spec['audio']
    if not isinstance(a['track_id'], str) or not re.fullmatch(r'[A-Za-z0-9_-]+', a['track_id']):
        raise Refusal('track_id')
    for key in ('offset_s', 'fade_in_s', 'fade_out_s'):
        number(a[key], 0, 3600 if key == 'offset_s' else c['duration_s'] / 2, key)
    if a['target_lufs'] != -18 or a['max_true_peak_dbtp'] != -1.5:
        raise Refusal('audio_target')
    obj(spec['music_ref'], ['sha256', 'license_sha256'])
    from anim_music import track, verify
    music = track(a['track_id'])
    if music.get('duration_s') is not None and a['offset_s'] + c['duration_s'] > music['duration_s']:
        raise Refusal('music_segment', 'offset + duration exceeds track')
    if check_music and (spec['music_ref'] != dict(sha256=music['sha256'], license_sha256=music['license_sha256']) or verify(music)['status'] != 'PASS'):
        raise Refusal('music_tamper')
    v = spec['variation']
    obj(v, ['pack_id', 'parent_id', 'primary_axis', 'changed', 'derived_changed', 'locked', 'seed', 'interaction','pack_mode'])
    if v['pack_mode'] not in ('test','showcase','comparisons') or (v['pack_mode']=='showcase' and not v['interaction']):raise Refusal('pack_mode')
    if type(v['seed']) is not int or type(v['interaction']) is not bool:
        raise Refusal('variation')
    if (v['primary_axis'] not in (None, 'matrix') + AXES or not isinstance(v['changed'], list)
            or not set(v['changed']) <= set(AXES) or not isinstance(v['derived_changed'], list)
            or not set(v['derived_changed']) <= {'layout', 'copy', 'layers','role_visibility','layout_variant'} or not isinstance(v['locked'], list)
            or set(v['locked']) != set(AXES) - set(v['changed'])):
        raise Refusal('variation')
    if not v['interaction'] and v['changed'] != ([] if v['primary_axis'] is None else [v['primary_axis']]):
        raise Refusal('one_factor')
    if not isinstance(spec['qa'], dict):
        raise Refusal('qa')
    if spec['qa']:
        obj(spec['qa'], ['technical', 'audio', 'layout', 'copy', 'text', 'rights'])
        if any(not isinstance(r, dict) or r.get('status') not in ('PASS', 'FAIL', 'UNVERIFIED') for r in spec['qa'].values()):
            raise Refusal('qa')
    if type(spec['editable_text']) is not bool or spec['editable_text'] != (tmpl['id'] != 'L0'):
        raise Refusal('editable_text')
    if tmpl['id'] == 'L0':
        if spec['style_profile']!='light' or spec['font_profile']!='standard' or spec['color_profile']!='brand_light' or spec['timing_profile']!='overview':
            raise Refusal('legacy_not_editable')
        obj(spec['source'], ['file', 'sha256', 'item_id', 'batch', 'copy', 'expected_strings'])
        source = spec['source']
        path = Path(source['file']).resolve()
        if not path.is_relative_to(HERE / 'out') or not path.is_file() or file_hash(path) != source['sha256']:
            raise Refusal('legacy_source')
        source_batch = Path(source['batch']).resolve()
        if not source_batch.is_relative_to(HERE / 'out') or path.parent != source_batch / 'img':
            raise Refusal('legacy_source')
        approved = source_batch / 'approved.txt'
        if not approved.is_file() or source['item_id'] not in approved.read_text(encoding='utf-8').split():
            raise Refusal('legacy_unapproved')
        if spec['motion_scope'] != 'frame' or spec['motion']['preset'] not in ('none', 'breathe', 'push', 'drift'):
            raise Refusal('legacy_effect')
        from textcheck import expected_strings
        item = next((i for i in read(source_batch / 'batch.json')['items'] if i['id'] == source['item_id']), None)
        if not item or item['copy'] != source['copy'] or expected_strings(item) != source['expected_strings']:
            raise Refusal('legacy_copy_tamper')
        if item.get('concept_ref') != spec['concept_ref']:
            raise Refusal('legacy_concept_unverified')
        source_map = {}
        for k, value in source['copy'].items():
            for i, text in enumerate(value if isinstance(value, list) else [value]):
                if text:
                    source_map[k if k in ('hook', 'sub', 'cta') else ('label_' if k == 'labels' else k + '_') + str(i)] = text
        lint_copy(source_map, spec['copy_sources'], presets or load_presets())
    elif spec['source'] is not None:
        raise Refusal('unexpected_source')
    return spec


def validate_spec(spec, presets=None, check_music=True):
    """Malformed JSON values always produce a refusal, never a parser traceback."""
    try:
        return _validate_spec(spec, presets, check_music)
    except Refusal:
        raise
    except (TypeError, KeyError, IndexError, AttributeError, OverflowError, ValueError) as exc:
        raise Refusal('schema', str(exc)) from exc


def cache_keys(spec, track, toolchain=None):
    visual = {k: v for k, v in spec.items() if k not in ('id', 'audio', 'music_ref', 'variation', 'qa')}
    visual['measurement_policy']='capacity-dom/v1'
    visual['renderer_hashes']={name:file_hash(PRESETS/name) for name in ('template.js','template.css')}
    visual['font_profile'] = profiles()['font_profile'][spec['font_profile']]
    visual['color_profile'] = profiles()['color_profile'][spec['color_profile']]
    raster = {k: v for k, v in visual.items() if k not in ('motion', 'keyframes', 'layer_keyframes', 'motion_scope', 'supersampling')}
    if any(l.get('surface') for l in spec['layers']):
        raster['contrast_motion'] = spec['motion']
    video = digest({'visual': visual, 'toolchain': toolchain or {'compiler': COMPILER}})
    return dict(raster=digest(raster), video=video,
                mux=digest({'video': video, 'audio': spec['audio'], 'track': track['sha256'],
                            'decoded_audio': track.get('decoded_sha256'), 'license': track['license_sha256'],
                            'platforms': track['platforms'], 'compiler': COMPILER}))
