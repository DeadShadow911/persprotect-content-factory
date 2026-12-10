"""Offline animated-static packs, CLI and review/export lifecycle."""
from __future__ import annotations

import copy
import csv
import itertools
import json
import re
import shutil
import sys
from pathlib import Path

from anim_compile import (AXES, HERE, Refusal, cache_keys, camera, compile_layers, compile_spec,
                          copy_from_sources, digest, file_hash, keyframes, profiles, read,
                          template, validate_spec, layer_keyframes, TEMPLATES, AUTO_TEMPLATES)
from core import next_batch_id, now_iso, state_lock, write_json

OUT = HERE / 'out-anim'


def inside(path):
    path = Path(path).resolve()
    if not path.is_relative_to(HERE):
        raise Refusal('write_scope', str(path))
    return path


def resolve(concept_id, hook_id=None, presets=None):
    from prompt_builder import load_presets
    from concepts import resolve_snapshot, axis_defaults, _valid
    from concepts import _planner
    f = _planner()
    presets = presets or load_presets()
    concept = next((c for c in presets['concepts'] if c['id'] == concept_id), None)
    if not concept:
        raise Refusal('unknown_concept', concept_id)
    hid = hook_id or concept['hook_ids'][0]
    if hid not in concept['hook_ids']:
        raise Refusal('foreign_hook')
    hook = next((h for h in presets['hooks'] if h['id'] == hid and h.get('use', True)), None)
    if hook is None:
        raise Refusal('unknown_hook')
    fmt = concept['formats'][0]
    no_person = fmt in f.NO_PERSON_FORMATS
    people = [pid for pid, p in presets['personas'].items() if p.get('dossier') in concept['personas']]
    values = axis_defaults(dict(angle=concept['angle'], format=fmt, hook=hook['text'],
                              persona=None if no_person else f.persona_for_hook(presets, hook['text'], people, 0),
                              style=f.default_style(fmt), scene=concept.get('hook_scenes', {}).get(hid, concept['scene']),
                              emotion=None if no_person else concept['emotion'], ratio=presets['formats'][fmt]['ratios'][0]), presets)
    reason = _valid(presets, values, concept['awareness'], concept['personas'], concept)
    if reason:
        raise Refusal('incompatible_cell', reason)
    snapshot = resolve_snapshot(presets, concept, values, 'concept')
    snapshot['concept_ref'] = concept_id
    angle = presets['angles'][concept['angle']]
    roles = dict(angle.get('static_formula_roles', {}), **concept.get('static_formula_roles', {}))
    sources = dict(angle=concept['angle'], angle_label=angle['label'], hook_id=hid,
                   formula=concept['formula'], roles=roles, concept_sha256=digest(concept), roles_sha256=digest(roles))
    return snapshot, sources, concept


def legacy_source(item_id):
    from textcheck import expected_strings
    for approved in (HERE / 'out').glob('*/approved.txt'):
        if item_id not in approved.read_text(encoding='utf-8').split():
            continue
        batch = read(approved.parent / 'batch.json')
        item = next((i for i in batch['items'] if i['id'] == item_id), None)
        paths = [approved.parent / 'img' / (item_id + '.png')]
        path = next((p for p in paths if p.is_file()), None)
        if not item or not path:
            raise Refusal('legacy_source', 'approved item PNG missing')
        return dict(file=str(path.resolve()), sha256=file_hash(path), item_id=item_id,
                    batch=str(approved.parent.resolve()), copy=item['copy'], expected_strings=expected_strings(item))
    raise Refusal('legacy_unapproved', item_id)


def attribution(base, variant, axis, interaction=False):
    if variant['concept_ref'] != base['concept_ref']:
        raise Refusal('foreign_concept')
    changed = []
    for key in AXES:
        if key=='layout_variant' and base['template']!=variant['template']:
            continue  # Template-owned layout ID is a declared derivative.
        a = base['audio'] if key == 'music' else base['effective_snapshot']['hook_id'] if key == 'hook' else base[key]
        b = variant['audio'] if key == 'music' else variant['effective_snapshot']['hook_id'] if key == 'hook' else variant[key]
        if a != b:
            changed.append(key)
    if not changed:
        raise Refusal('no_op')
    if not interaction and changed != [axis]:
        raise Refusal('one_factor', changed)
    derived = []
    if base['copy'] != variant['copy']:
        derived.append('copy')
    if base['layers'] != variant['layers']:
        derived.append('layers')
    if base['template']!=variant['template'] and base['layout_variant']!=variant['layout_variant']:
        derived.append('layout_variant')
    if base['visible_role_manifest']['visible_roles'] != variant['visible_role_manifest']['visible_roles']:
        derived.append('role_visibility')
    if axis in ('font_profile', 'template', 'art') or any(k in changed for k in ('font_profile','template','art')):
        derived.append('layout')
    if any(k in changed for k in ('layout_variant','style_profile','timing_profile','duration_s')):
        derived.extend(['layout'] if 'layout_variant' in changed else ['layers'])
    variant['variation'].update(primary_axis='matrix' if interaction else axis, changed=changed,
                                derived_changed=sorted(set(derived)), locked=[x for x in AXES if x not in changed], interaction=interaction)


def variant(base, axis, value, presets=None):
    result = copy.deepcopy(base)
    if not base['editable_text'] and axis not in ('music', 'motion', 'duration_s'):
        raise Refusal('legacy_not_editable', axis)
    if axis == 'music':
        from anim_music import track
        music = track(value)
        result['audio']['track_id'] = value
        result['music_ref'] = dict(sha256=music['sha256'], license_sha256=music['license_sha256'])
    elif axis == 'motion':
        camera_kinds=('breathe','push','drift','none')
        if not camera_pixels(base) and base['motion']['preset'] in camera_kinds and value in camera_kinds and value!=base['motion']['preset']:
            raise Refusal('no_visual_change','camera moves only a solid no-art canvas; use pop/slide')
        result['motion'] = camera(value)
        result['keyframes'] = keyframes(result['motion'], result['canvas']['duration_s'])
    elif axis in ('font_profile', 'color_profile'):
        table = profiles()[axis]
        if table[base[axis]] == table[value]:
            raise Refusal('no_op', 'identical profile')
        result[axis] = value
    elif axis in ('layout_variant', 'style_profile', 'timing_profile', 'duration_s'):
        if axis in ('style_profile','timing_profile') and value not in profiles()[axis]:
            raise Refusal('unknown_profile',axis)
        if axis == 'duration_s':
            if value not in (15,20):raise Refusal('duration')
            result['canvas']['duration_s']=value
        result[axis]=value
    elif axis == 'art':
        from anim_art import record, reference
        result['art'] = reference(record(value))
        if base['art'] and result['art']['sha256'] == base['art']['sha256']:
            raise Refusal('no_op', 'same art pixels')
        result['layers'] = compile_layers(template(result['template']['id']), result['canvas']['ratio'],
                                         result['copy'], result['copy_sources']['formula'], result['art'])
    elif axis == 'template':
        tmpl = template(value)
        if value == 'L0' or base['copy'] != copy_from_sources(base['effective_snapshot'], base['copy_sources'], tmpl):
            # Different template UI labels are declared layer/copy derivatives;
            # authored concept strings themselves remain byte-identical.
            if value == 'L0':
                raise Refusal('incompatible_cell', 'template needs approved baked source')
        result['template'] = dict(id=value, version=tmpl['version'], sha256=tmpl['_sha256'])
        result['layout_variant'] = tmpl['default_layout']
        result['copy'] = copy_from_sources(result['effective_snapshot'], result['copy_sources'], tmpl)
        from anim_art import compatible, layout_policy
        # A template-only variant keeps its art. Changing the art kind needs a new
        # pack, not an undeclared second factor.
        if result['art'] and result['art']['art_id'] not in [i['art_id'] for i in compatible(result['effective_snapshot'], layout_policy(tmpl,result['layout_variant']), result['canvas']['ratio'])]:
            raise Refusal('incompatible_cell', 'template variant requires different art; create a new pack')
        result['layers'] = compile_layers(tmpl, result['canvas']['ratio'], result['copy'], result['copy_sources']['formula'], result['art'])
    elif axis == 'hook':
        from production import configure
        from prompt_builder import load_presets
        presets = configure(presets or load_presets(), disclosure=base.get('disclosure', 'omit'))
        snap, sources, _ = resolve(base['concept_ref'], value, presets)
        # Freeze the previous body copy; change only the hook and mandatory provenance labels.
        from concepts import resolve_snapshot
        from prompt_builder import load_presets
        ps = presets or load_presets()
        c = next(c for c in ps['concepts'] if c['id'] == base['concept_ref'])
        snap = resolve_snapshot(ps, c, snap, 'concept', base['effective_snapshot']['copy'])
        snap['concept_ref'] = base['concept_ref']
        result.update(effective_snapshot=snap, effective_snapshot_sha256=digest(snap), copy_sources=sources)
        tmpl = template(result['template']['id'])
        result['copy'] = copy_from_sources(snap, sources, tmpl)
        result['layers'] = compile_layers(tmpl, result['canvas']['ratio'], result['copy'], sources['formula'], result['art'])
    else:
        raise Refusal('unknown_axis')
    result['layers'] = compile_layers(template(result['template']['id']),result['canvas']['ratio'],result['copy'],
        result['copy_sources']['formula'],result['art'],result['layout_variant'],result['timing_profile'],
        result['canvas']['duration_s'],result['motion'])
    result['keyframes'] = keyframes(result['motion'],result['canvas']['duration_s'])
    result['layer_keyframes'] = layer_keyframes(result['layers'], result['canvas']['duration_s'])
    from anim_layout import metadata, visual_style_signature
    result.update(metadata(result))
    if axis in ('style_profile','color_profile') and visual_style_signature(base)==visual_style_signature(result):
        raise Refusal('no_visual_change')
    attribution(base, result, axis)
    validate_spec(result, presets)
    return result


def plan(concept_id, tid='A03', ratio='9:16', vary=None, size=4, matrix=False,
         source_id=None, track_id='mixkit_1210', presets=None, identity=None,
         layout_variant=None, style_profile='light', timing_profile='overview', duration_s=15, seed=0, motion='breathe',mode=None,art_id=None,disclosure='omit'):
    from anim_music import load, track, verify, decoded_identity
    if (mode is None and size not in (3,4)) or (mode is not None and (mode not in ('test','showcase') or size not in (1,2,3,4))):
        raise Refusal('pack_size', '3–4')
    from production import configure
    from prompt_builder import load_presets
    presets = configure(presets or load_presets(), disclosure=disclosure)
    snapshot, sources, concept = resolve(concept_id, presets=presets)
    from anim_art import compatible, select, layout_policy
    if mode=='showcase':
        if matrix or source_id or art_id or timing_profile=='slow20':raise Refusal('showcase_controls')
        recipes=[('A05','numbered_stack'),('A10','two_plus_one'),('A14','paper_editorial'),('A04','poster')]
        specs=[]
        for t,layout in recipes[:size]:
            item=compile_spec(snapshot,sources,t,ratio,track_id,camera(motion),concept=concept,
                layout_variant=layout,style_profile=style_profile,timing_profile=timing_profile,duration_s=duration_s)
            item['variation'].update(pack_mode='showcase',interaction=True,seed=int(seed))
            if specs:attribution(specs[0],item,'matrix',True)
            validate_spec(item,presets);specs.append(item)
        from anim_render import preflight
        preflight(specs)
        return specs
    if tid == 'auto':
        candidates = [t for t in AUTO_TEMPLATES if ratio in template(t)['ratios'] and sources['formula'] in template(t)['role_map']]
        candidates = [t for t in candidates if template(t)['no_art'] or compatible(snapshot,template(t),ratio,concept)]
        # Stable rotation by batch seed; no random state or new asset requests.
        tid = candidates[int(seed)%len(candidates)] if candidates else None
        if tid is None:
            raise Refusal('incompatible_cell', 'no template for formula/ratio')
    source = legacy_source(source_id) if tid == 'L0' and source_id else None
    if tid == 'L0' and source is None:
        raise Refusal('legacy_source', '--source approved static ID required')
    from anim_art import record,reference
    art_ref=reference(record(art_id)) if art_id else 'auto'
    base = compile_spec(snapshot, sources, tid, ratio, track_id, legacy=source, concept=concept,art=art_ref,
        layout_variant=layout_variant,style_profile=style_profile,timing_profile=timing_profile,duration_s=duration_s,
        motion=camera(motion))
    base['variation']['seed']=int(seed)
    if source:
        base['motion_scope'] = 'frame'
    validate_spec(base, presets)
    from anim_render import preflight
    preflight([base])
    records = load()['tracks']
    for record in records:
        if verify(record)['status'] != 'PASS':
            raise Refusal('music_tamper', record['track_id'])
    track(track_id)
    axes = vary.split(',') if isinstance(vary, str) else list(vary or ['motion'])
    if not axes or any(a not in AXES for a in axes) or len(set(axes)) != len(axes):
        raise Refusal('unknown_axis', axes)
    if mode=='test' and (len(axes)!=1 or matrix):raise Refusal('test_one_axis','test requires exactly one --vary axis')
    base['variation']['pack_mode']='test' if len(axes)==1 and not matrix else 'comparisons'
    options = dict(music=[t['track_id'] for t in records if t['track_id'] != track_id],
                   motion=[m for m in ['push','drift','none','pop','slide','breathe'] if m!=motion], font_profile=['bold', 'compact'],
                   color_profile=['brand_dark', 'accent_soft'],
                   # BRIEF-30: A15/A16 never enter auto/template rotations of existing packs.
                   template=[t for t in AUTO_TEMPLATES if t != tid and sources['formula'] in template(t)['role_map']
                             and (not base['art'] or base['art']['art_id'] in [i['art_id'] for i in compatible(snapshot,layout_policy(template(t),template(t)['default_layout']),ratio,concept)])],
                   art=[i['art_id'] for i in compatible(snapshot, layout_policy(template(tid),base['layout_variant']), ratio, concept)
                        if not base['art'] or i['art_id'] != base['art']['art_id']],
                   hook=[h for h in concept['hook_ids'] if h != sources['hook_id']])
    from anim_layout import UI_LAYOUTS
    legacy_base = (tid, base['layout_variant']) not in UI_LAYOUTS
    # BRIEF-31: a style-only alias (A16 `paper` = `flat` boxes + paper grain) is never
    # offered as a composition test, and neither is its target when the base is the alias.
    aliases = template(tid).get('style_only_layouts', {})
    same = {base['layout_variant'], aliases.get(base['layout_variant'], base['layout_variant'])}
    options.update(layout_variant=[v for v in template(tid)['layout_variants'] if v not in same and v not in aliases
                                   and not (legacy_base and (tid, v) in UI_LAYOUTS)],
        style_profile=[v for v in profiles()['style_profile'] if v!=style_profile and (v!='photo-dark' or base['art'])],
        timing_profile=[v for v in profiles()['timing_profile'] if v!=timing_profile and (v!='slow20' or duration_s==20)],
        duration_s=[20 if duration_s==15 else 15])
    if not camera_pixels(base) and motion in ('breathe','push','drift','none'):
        options['motion']=['pop','slide']
    specs = [base]
    if matrix:
        # Keep the phase-1 bounded discovery matrix; the expanded art/template
        # combinations are requested as independent packs.
        templates = [tid] + [t for t in ('A03', 'A02', 'A13') if t != tid and sources['formula'] in template(t)['role_map']]
        music_ids = [track_id] + [t['track_id'] for t in records if t['track_id'] != track_id]
        cells=[]
        for t in templates:
            domain=('breathe','push','drift','none') if compatible(snapshot,template(t),ratio,concept) else ('none','pop','slide')
            cells.extend(itertools.product([t],concept['hook_ids'],domain,music_ids))
        if len(cells) > 200 or tid == 'L0':
            raise Refusal('matrix_limit_or_legacy')
        identities = [(identity or decoded_identity)(track(t)) for t in music_ids]
        if len(set(identities)) != len(identities):
            raise Refusal('no_op', 'matrix contains identical decoded audio')
        specs = []
        for t, h, m, music in cells:
            snap, src, _ = resolve(concept_id, h, presets)
            item = compile_spec(snap, src, t, ratio, music, camera(m), concept=concept)
            item['variation']['pack_mode']='comparisons'
            if specs:
                try:
                    attribution(specs[0], item, 'matrix', True)
                except Refusal as exc:
                    if exc.reason != 'no_op':
                        raise
                    raise Refusal('matrix_no_op') from exc
            else:
                item['variation']['interaction'] = True
            validate_spec(item, presets)
            specs.append(item)
    else:
        counters = {a: 0 for a in axes}
        audio_seen = {(identity or decoded_identity)(track(track_id))} if 'music' in axes else set()
        for i in range(size - 1):
            axis = axes[i % len(axes)]
            index = counters[axis]
            if index >= len(options[axis]) and mode=='test':break
            if index >= len(options[axis]):
                raise Refusal('insufficient_variants', axis)
            value = options[axis][index]
            counters[axis] += 1
            if axis == 'music':
                audio_id = (identity or decoded_identity)(track(value))
                if audio_id in audio_seen:
                    raise Refusal('no_op', 'same decoded audio')
                audio_seen.add(audio_id)
            if mode=='test':
                while True:
                    try:
                        candidate=variant(base,axis,value,presets)
                        preflight([candidate])
                        if axis=='layout_variant' and candidate['visible_role_manifest']['visible_roles']!=base['visible_role_manifest']['visible_roles']:
                            raise Refusal('test_role_visibility','layout must freeze roles')
                        specs.append(candidate);break
                    except Refusal as exc:
                        if exc.reason not in ('missing_art','missing_hero','missing_art_roi','incompatible_art','incompatible_cell','incompatible_layout','capacity','no_visual_change','test_role_visibility'):raise
                        index=counters[axis]
                        if index>=len(options[axis]):break
                        value=options[axis][index];counters[axis]+=1
            else:specs.append(variant(base, axis, value, presets))
    preflight(specs)
    return specs


def camera_pixels(spec):
    return bool(spec['source'] or any(l['type']=='image' and (l['group']=='world' or l['group'].startswith('surface:')) for l in spec['layers']))


def save_pack(specs, out=OUT, state=None):
    out = inside(out)
    for spec in specs:
        validate_spec(spec)
    from anim_render import preflight
    measurements=preflight(specs)
    from core import numbering_lock, next_creative_number, reserve_numbers
    with numbering_lock(out, state), state_lock(out):
        batch_id = next_batch_id(out, now_iso()[:10].replace('-', ''))
        batch = out / batch_id
        seq = f'{next_creative_number(out, state=state):03d}'
        base_id = f"AIF_{seq}_v1_{specs[0]['canvas']['ratio'].replace(':', 'x')}"
        saved = []
        for index, spec in enumerate(specs):
            spec = copy.deepcopy(spec)
            spec['id'] = f"AIF_{seq}_v{index+1}_{spec['canvas']['ratio'].replace(':', 'x')}"
            spec['variation'].update(pack_id=batch_id, parent_id=base_id if index else None)
            validate_spec(spec)
            saved.append(spec)
        pack = dict(version=1, batch_id=batch_id, created=now_iso(), credits=0, specs=saved,
                    pack_mode=saved[0]['variation']['pack_mode'],interaction=saved[0]['variation']['interaction'],
                    spec_hashes={s['id']: digest(s) for s in saved}, verdicts={})
        pack['capacity_preflight']=measurements
        reserve_numbers(out, saved, state)
        for spec in saved:
            write_json(batch / 'specs' / (spec['id'] + '.json'), spec)
        write_json(batch / 'pack.json', pack)
        with (batch / 'concepts.csv').open('w', encoding='utf-8', newline='') as fh:
            writer = csv.writer(fh)
            writer.writerow(['id', 'concept', 'template', 'ratio', 'parent', 'changed', 'interaction', 'spec_sha256'])
            for s in saved:
                v = s['variation']
                writer.writerow([s['id'], s['concept_ref'], s['template']['id'], s['canvas']['ratio'],
                                 v['parent_id'], ','.join(v['changed']), v['interaction'], digest(s)])
    return batch


def load_pack(batch, check_music=True):
    batch = inside(batch)
    pack = read(batch / 'pack.json')
    if pack.get('version') != 1 or not pack.get('specs') or len(pack['specs']) > 200:
        raise Refusal('pack_schema')
    ids = [s['id'] for s in pack['specs']]
    if len(set(ids)) != len(ids):
        raise Refusal('duplicate_id')
    for spec in pack['specs']:
        validate_spec(spec, check_music=check_music)
        if (digest(spec) != pack['spec_hashes'].get(spec['id'])
                or read(batch / 'specs' / (spec['id'] + '.json')) != spec):
            raise Refusal('spec_tamper')
        if spec['variation']['pack_id'] != pack['batch_id']:
            raise Refusal('attribution_tamper')
    base = pack['specs'][0]
    if pack.get('pack_mode',base['variation']['pack_mode'])!=base['variation']['pack_mode']:raise Refusal('pack_mode_tamper')
    if pack.get('interaction',base['variation']['interaction'])!=base['variation']['interaction'] or any(s['variation']['pack_mode']!=base['variation']['pack_mode'] for s in pack['specs']):raise Refusal('pack_mode_tamper')
    if base['variation']['changed'] or base['variation']['primary_axis'] is not None:raise Refusal('root_attribution')
    if base['variation']['pack_mode']=='test':
        axes={s['variation']['primary_axis'] for s in pack['specs'][1:]}
        if len(axes)>1 or any(s['variation']['interaction'] for s in pack['specs']):raise Refusal('test_one_axis')
    for spec in pack['specs'][1:]:
        v = copy.deepcopy(spec['variation'])
        attribution(base, spec, v['primary_axis'], v['interaction'])
        if v != spec['variation'] or v['parent_id'] != base['id']:
            raise Refusal('attribution_tamper')
    return pack


def export_pack(batch, prototype=False):
    from anim_music import track, export_gate
    from anim_qa import aggregate
    batch = inside(batch)
    pack = load_pack(batch)
    from core import warn_duplicate_ids
    warn_duplicate_ids(batch.parent, [s['id'] for s in pack['specs']])
    qa = read(batch / 'qa.json') if (batch / 'qa.json').exists() else {}
    verdicts = read(batch / 'verdicts.json') if (batch / 'verdicts.json').exists() else {}
    records = []
    for spec in pack['specs']:
        validate_spec(spec)
        music = track(spec['audio']['track_id'])
        export_gate(music, prototype)
        iid = spec['id']
        media = batch / (iid + '.mp4')
        if not media.is_file():
            raise Refusal('missing_render', iid, 4)
        checks = qa.get(iid, {})
        current_hash = file_hash(media)
        if not checks or checks.get('spec_sha256') != digest(spec) or checks.get('media_sha256') != current_hash:
            raise Refusal('qa_stale', iid, 4)
        from production import text_qa_policy
        checks['text'] = text_qa_policy(spec, checks.get('text'), spec.get('copy', {}), require_evidence=True)
        required = ['technical', 'audio', 'layout', 'copy', 'text'] + ([] if prototype else ['rights'])
        status = aggregate({k: checks.get(k, {'status': 'UNVERIFIED'}) for k in required})
        # Prototype is an explicit review artifact; failures still block. Missing OCR
        # or unverified placement evidence is printed and preserved in the manifest.
        if status == 'FAIL' or (not prototype and status != 'PASS'):
            raise Refusal('qa_export_gate', f'{iid}: {status}', 4)
        verdict = verdicts.get(iid)
        if not prototype and (not verdict or verdict['v'] != 'approve' or verdict.get('media_sha256') != current_hash
                or not verdict.get('reviewer') or not verdict.get('at')
                or re.search(r'claude|codex|agent|assistant', verdict['reviewer'], re.I)):
            raise Refusal('human_verdict_required', iid, 4)
        records.append(dict(name=('PROTOTYPE_' if prototype else '') + iid + '.mp4', id=iid,
                            concept=spec['concept_ref'], variation=spec['variation'], spec_sha256=digest(spec),
                            canvas=spec['canvas'],template=spec['template'],layout_variant=spec['layout_variant'],
                            style_profile=spec['style_profile'],timing_profile=spec['timing_profile'],
                            effective_capabilities=spec['effective_capabilities'],visible_role_manifest=spec['visible_role_manifest'],
                            media_sha256=current_hash, music=music, qa=checks, human=verdict, prototype=prototype))
    dest = batch / ('export-prototype' if prototype else 'export')
    dest.mkdir(exist_ok=True)
    for record in records:
        shutil.copyfile(batch / (record['id'] + '.mp4'), dest / record['name'])
    write_json(dest / 'manifest.json', dict(batch_id=pack['batch_id'], prototype=prototype, items=records))
    return dest


def register(subparsers):
    parser = subparsers.add_parser('anim', help='local animated-static packs (0 credits)')
    actions = parser.add_subparsers(dest='anim_action', required=True)
    pack = actions.add_parser('pack')
    from production import add_arguments
    add_arguments(pack, refs=False)
    pack.add_argument('--concept', required=True, help='source concept ID')
    pack.add_argument('--template', default='A03', choices=list(TEMPLATES)+['auto','L0'], help='render template ID')
    pack.add_argument('--ratio', default='9:16', choices=['9:16', '4:5', '1:1'], help='output aspect ratio')
    pack.add_argument('--vary', default='motion', help='axes: '+', '.join(AXES)+'; base + independent variants')
    pack.add_argument('--size', type=int, default=4, help='pack slots including the base (recommended 3-4)')
    pack.add_argument('--mode',choices=['test','showcase'],default='test', help='test for one-factor variants, showcase for combined executions')
    pack.add_argument('--dry', action='store_true', help='check and plan without committing a batch')
    pack.add_argument('--matrix', action='store_true', help='print supported template and ratio combinations')
    pack.add_argument('--source', help='approved static ID for L0')
    pack.add_argument('--track', default='mixkit_1210', help='registered music track ID')
    pack.add_argument('--out', default=str(OUT), help='output root for planned batches and local artifacts')
    pack.add_argument('--state', help='shared factory state for creative numbering (default: factory/state, independent of --out)')
    pack.add_argument('--layout-variant', help='layout supported by the template')
    pack.add_argument('--art',help='registered base art ID; no ingest or fallback')
    pack.add_argument('--style-profile',default='light',choices=list(profiles()['style_profile']), help='registered visual style profile')
    pack.add_argument('--timing-profile',default='overview',choices=list(profiles()['timing_profile']), help='registered timing profile')
    pack.add_argument('--duration-s',type=int,default=15,choices=[15,20], help='duration in seconds')
    pack.add_argument('--seed',type=int,help='auto-template rotation; default next batch number')
    pack.add_argument('--motion',default='breathe',choices=['breathe','push','drift','none','pop','slide'], help='background motion preset')
    for action in ('render', 'still', 'qa', 'album', 'verdict', 'export'):
        p = actions.add_parser(action)
        p.add_argument('--batch', required=True, help='batch directory')
        if action in ('render', 'still'):
            p.add_argument('--only', nargs='+', help='render only these creative IDs')
            if action == 'render':
                p.add_argument('--jobs', type=int, default=1, help='parallel local render workers')
        elif action == 'verdict':
            p.add_argument('--still', action='store_true', help='bind the human verdict to the settled PNG hash')
            p.add_argument('--id', required=True, help='creative ID')
            p.add_argument('--v', choices=['approve', 'reject', 'rework'], required=True, help='human verdict to record')
            p.add_argument('--reviewer', default='max', help='human reviewer name')
            p.add_argument('--reason', default='', help='human verdict reason')
        elif action == 'export':
            p.add_argument('--prototype', action='store_true', help='export marked prototype files only on explicit request')
            p.add_argument('--stills', action='store_true', help='export human-approved PNGs with four QA PASS; no music gate')
    music = actions.add_parser('music')
    mus = music.add_subparsers(dest='music_action', required=True)
    for action in ('list', 'import', 'inspect', 'approve', 'block', 'audit'):
        p = mus.add_parser(action)
        if action in ('inspect', 'approve', 'block'):
            p.add_argument('--track', required=True, help='registered music track ID')
        if action == 'list':
            p.add_argument('--approved', action='store_true', help='list only approved music')
            p.add_argument('--platform', default='meta', help='target advertising platform')
        elif action == 'audit':
            p.add_argument('--batch', help='batch directory')
        elif action == 'approve':
            p.add_argument('--by', required=True, help='human granting license approval')
            p.add_argument('--note', required=True, help='evidence or explanation for this operation')
        elif action == 'import':
            for arg in ('file', 'license-file', 'track-id', 'title', 'artist', 'source', 'source-url', 'license-name', 'license-version'):
                p.add_argument('--' + arg, required=True, help='local asset metadata: ' + arg)
            p.add_argument('--paid-ads-allowed', action='store_true', help='license evidence permits paid advertising')
            p.add_argument('--platforms', default='', help='comma-separated licensed platforms')
            p.add_argument('--attribution', default='', help='required attribution text')
            p.add_argument('--content-id-note', default='', help='Content ID rights evidence')
    art = actions.add_parser('art')
    art_actions = art.add_subparsers(dest='art_action', required=True)
    for action in ('list', 'inspect', 'verify','add'):
        p = art_actions.add_parser(action)
        if action == 'inspect':
            p.add_argument('--art', required=True, help='registered art ID')
        elif action == 'verify':
            p.add_argument('--art', help='omit to OCR and verify every registered art')
        elif action=='add':
            for arg in ('file','kind','ratio','roi','art-id','scene','families','provenance','visual-by','visual-note'):
                p.add_argument('--'+arg,required=True, help='local asset metadata: ' + arg)
            p.add_argument('--visual-checked',action='store_true',required=True, help='explicit human confirmation of visual review')
            p.add_argument('--persona-id', help='registered persona ID');p.add_argument('--casting-label', help='human casting label')
            p.add_argument('--text-review',help='explicit reviewed_false_positive evidence JSON; never from visual flags')
    actions.add_parser('capabilities', help='anim axes, templates, readability and art actions')
    parser.set_defaults(fn=cmd_anim)


def ensure_ffmpeg():
    """Chat agents (Hermes) run without ffmpeg on PATH; fall back to the Hermes-bundled build so render/qa work from chat."""
    import glob, os
    if shutil.which('ffmpeg') and shutil.which('ffprobe'):
        return
    base = os.environ.get('LOCALAPPDATA', '')
    for d in sorted(glob.glob(os.path.join(base, 'hermes', 'tools', 'ffmpeg-*', 'bin')), reverse=True):
        if os.path.isfile(os.path.join(d, 'ffmpeg.exe')):
            os.environ['PATH'] = d + os.pathsep + os.environ.get('PATH', '')
            return


def cmd_anim(a):
    ensure_ffmpeg()
    try:
        if a.anim_action == 'pack':
            seed=a.seed if a.seed is not None else int(next_batch_id(inside(a.out),now_iso()[:10].replace('-','')).rsplit('-',1)[1])
            specs = plan(a.concept, a.template, a.ratio, a.vary, a.size, a.matrix, a.source, a.track,
                layout_variant=a.layout_variant,style_profile=a.style_profile,timing_profile=a.timing_profile,
                duration_s=a.duration_s,seed=seed,motion=a.motion,mode=None if a.matrix else a.mode,art_id=a.art,disclosure=a.disclosure or 'omit')
            print(json.dumps({'credits': 0, 'specs': specs}, ensure_ascii=False, indent=1) if a.dry else str(save_pack(specs, a.out, a.state)))
        elif a.anim_action == 'render':
            from anim_render import render_batch
            print(json.dumps(render_batch(a.batch, a.only, a.jobs), ensure_ascii=False))
        elif a.anim_action == 'still':
            from anim_still import still_batch, CHECKS
            from anim_qa import aggregate
            results = still_batch(a.batch, a.only)
            print(json.dumps(results, ensure_ascii=False, indent=1))
            selected = {i:r for i,r in results.items() if not a.only or i in a.only}
            status = aggregate({i:{'status':r['status']} for i,r in selected.items()})
            return 4 if status == 'FAIL' else 5 if status == 'UNVERIFIED' else 0
        elif a.anim_action == 'qa':
            from anim_qa import qa_batch, aggregate
            results = qa_batch(a.batch)
            print(json.dumps(results, ensure_ascii=False, indent=1))
            status = aggregate({i: {'status': r['status']} for i, r in results.items()})
            return 4 if status == 'FAIL' else 5 if status == 'UNVERIFIED' else 0
        elif a.anim_action == 'export':
            if a.stills:
                if a.prototype:
                    raise Refusal('incompatible_export', '--stills has no prototype bypass')
                from anim_still import export_stills
                print(export_stills(a.batch))
            else:
                print(export_pack(a.batch, a.prototype))
        elif a.anim_action == 'album':
            batch = inside(a.batch)
            # Video batches keep the music gate exactly as before; a stills-only
            # batch (BRIEF-30) has no music, so only its own still QA is shown.
            video = any(batch.glob('*.mp4'))
            pack = load_pack(batch, check_music=video)
            qa=read(batch/'qa.json') if (batch/'qa.json').is_file() else {}
            still_qa=read(batch/'stills'/'qa.json') if (batch/'stills'/'qa.json').is_file() else {}
            mode=pack['specs'][0]['variation']['pack_mode'];n=len(pack['specs'])
            axis=pack['specs'][1]['variation']['primary_axis'] if n>1 else 'без альтернатив'
            print(f"{pack['specs'][0]['concept_ref']} · "+(f'показ {n} исполнений · interaction=true' if mode=='showcase' else f'тест {axis} · база + {n-1}' if mode=='test' else 'независимые сравнения с базой'))
            for spec in pack['specs'][:4]:
                media = batch / (spec['id'] + '.mp4')
                still = batch / 'stills' / (spec['id'] + '.png')
                if video and not media.exists():
                    raise Refusal('missing_render', spec['id'], 4)
                if not video and not still.exists():
                    raise Refusal('missing_still' if (batch / 'stills').is_dir() else 'missing_render', spec['id'], 4)
                if video:
                    print(album_caption(spec,qa.get(spec['id'],{})))
                    print('MEDIA:' + str(media.resolve()))
                if still.exists():
                    print(still_caption(spec, still_qa.get(spec['id'], {})))
                    print('MEDIA:' + str(still.resolve()))
            if video:
                if not (batch / 'sheet.jpg').exists():
                    raise Refusal('missing_sheet', code=4)
                print('MEDIA:' + str((batch / 'sheet.jpg').resolve()))
        elif a.anim_action == 'verdict':
            if a.still:
                from anim_still import record_verdict
                record_verdict(a.batch, a.id, a.v, a.reviewer, a.reason)
                print(a.id + ': ' + a.v)
                return 0
            batch = inside(a.batch)
            pack = load_pack(batch)
            if a.id not in [s['id'] for s in pack['specs']] or re.search(r'claude|codex|agent|assistant', a.reviewer, re.I):
                raise Refusal('human_verdict_required', code=4)
            media = batch / (a.id + '.mp4')
            path = batch / 'verdicts.json'
            with state_lock(batch):
                data = read(path) if path.exists() else {}
                data[a.id] = dict(v=a.v, reviewer=a.reviewer, reason=a.reason, at=now_iso(), media_sha256=file_hash(media))
                write_json(path, data)
            print(a.id + ': ' + a.v)
        elif a.anim_action == 'music':
            return cmd_music(a)
        elif a.anim_action == 'art':
            from anim_art import load, record, verify, add_art
            if a.art_action=='add':
                def metadata(value):
                    return json.loads(value) if value.lstrip().startswith('{') else read(Path(value))
                data=add_art(a.file,a.kind,a.ratio,metadata(a.roi),a.art_id,a.scene,a.families.split(','),metadata(a.provenance),
                    a.visual_checked,a.visual_by,a.visual_note,a.persona_id,a.casting_label,
                    text_review=read(Path(a.text_review)) if a.text_review else None)
                print(json.dumps(data,ensure_ascii=False,indent=1));return 0
            items = [record(a.art)] if getattr(a,'art',None) else load()['items']
            if a.art_action == 'list':
                data = items
            elif a.art_action == 'inspect':
                data = dict(art=items[0], integrity=verify(items[0]))
            else:
                data = {i['art_id']:verify(i, text=True) for i in items}
            print(json.dumps(data, ensure_ascii=False, indent=1))
            if a.art_action == 'verify':
                statuses = [r['status'] for r in data.values()]
                return 4 if 'FAIL' in statuses else 5 if 'UNVERIFIED' in statuses else 0
        elif a.anim_action == 'capabilities':
            print(json.dumps(dict(axes=AXES,templates=list(TEMPLATES)+['auto','L0'],
                art_actions=['list','inspect','verify','add'],pack_modes=['test','showcase'],
                art_kinds=['background','surface','hero','object'],art_requirements={t:template(t).get('art_requirements',{}) for t in TEMPLATES},
                surface_geometry='frontal affine rectangle; perspective/skew refused',
                readability=read(HERE/'presets'/'anim'/'readability.json'),
                profiles=profiles(),layouts={t:template(t)['layout_variants'] for t in TEMPLATES},duration_s=[15,20],
                layout_ratios={t:template(t).get('layout_ratios',{}) for t in TEMPLATES},
                style_only_layouts={t:template(t)['style_only_layouts'] for t in TEMPLATES if template(t).get('style_only_layouts')},
                art_cost_credits=0), ensure_ascii=False, indent=1))
        return 0
    except Refusal as exc:
        print(str(exc), file=sys.stderr)
        return exc.code
    except (OSError, ValueError, KeyError, __import__('subprocess').SubprocessError) as exc:
        print('anim unavailable/invalid input: ' + str(exc), file=sys.stderr)
        return 4


def cmd_music(a):
    import anim_music as m
    if a.music_action == 'list':
        data = [t for t in m.load()['tracks'] if not a.approved or
                (t['status'] == 'approved' and a.platform in t['platforms'])]
    elif a.music_action == 'import':
        data = m.import_track(a.file, a.license_file, a.track_id, a.title, a.artist, a.source,
                              a.source_url, a.license_name, a.license_version, a.paid_ads_allowed,
                              a.platforms.split(',') if a.platforms else [], a.attribution, a.content_id_note)
    elif a.music_action == 'inspect':
        t = m.track(a.track)
        data = dict(track=t, integrity=m.verify(t), measurements=m.inspect_file(t['file']))
    elif a.music_action in ('approve', 'block'):
        data = m.set_status(a.track, 'approved' if a.music_action == 'approve' else 'blocked',
                            getattr(a, 'by', None), getattr(a, 'note', None))
    else:
        tracks = [m.track(s['audio']['track_id']) for s in load_pack(a.batch)['specs']] if a.batch else m.load()['tracks']
        data = {t['track_id']: m.verify(t, production=True) for t in tracks}
        print(json.dumps(data, ensure_ascii=False, indent=1))
        return 6 if any(r['status'] != 'PASS' for r in data.values()) else 0
    print(json.dumps(data, ensure_ascii=False, indent=1))
    return 0


def still_caption(spec, qa):
    """One album line per settled PNG (BRIEF-30): its own four-check QA, no music."""
    roles = spec['visible_role_manifest']
    return (f"{spec['id']} · статика PNG {spec['canvas']['width']}×{spec['canvas']['height']} · {spec['template']['id']}/{spec['layout_variant']} · "
            f"QA {qa.get('status', 'UNVERIFIED')} (technical/layout/copy/text) · видны: {','.join(roles['visible_roles'])} · "
            "музыка не нужна · 0 кредитов · approve/rework — решение человека (verdict --still)")


def album_caption(spec,qa):
    names={'A05':'Карта процесса','A10':'Услуга в 3 блоках','A14':'Редакционная карточка','A04':'Плакат'}
    v=spec['variation'];base=v['parent_id'] is None
    change='база' if base else ', '.join(f'{axis}={spec[axis] if axis not in ("music","hook") else spec["audio"]["track_id"] if axis=="music" else spec["effective_snapshot"]["hook_id"]}' for axis in v['changed'])
    title=names.get(spec['template']['id'],spec['template']['id']) if v['pack_mode']=='showcase' else change
    roles=spec['visible_role_manifest'];status=qa.get('status','UNVERIFIED');rights=qa.get('rights',{}).get('status','UNVERIFIED')
    return (f"{spec['id']} · {title} · {spec['layout_variant']} · QA {status}; права {rights} · "
            f"видны: {','.join(roles['visible_roles'])}; опущены: {','.join(roles['omitted_roles']) or 'нет'} · "
            + (f"изменено: {change}; derived: {','.join(v['derived_changed'])}; interaction=true · " if v['interaction'] else '')
            + '0 image credits · approve/rework — решение человека')
