"""Offline visual reconnaissance. Profiles are bundles, never independent new axes."""
from __future__ import annotations
from collections import Counter
from copy import deepcopy
import datetime as dt
import hashlib
import itertools
import json
import math
from pathlib import Path

import concepts as C
from core import HERE, now_iso, read_json, load_registry, state_lock, write_json, unattended
from prompt_builder import GuardrailError, load_presets
from production import configure
import refs as R

VERSION = 'explore-profile-v1'
AXES = ('profile_id', 'persona', 'scene', 'style', 'effective_render', 'archetype', 'emotion', 'vibe', 'format', 'ratio', 'framing', 'text_side', 'typography', 'wardrobe')

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()

def recent_memory(out, state):
    rows = []
    for iid, rec in load_registry(Path(state)).get('items', {}).items():
        bid = rec.get('batch_id')
        if not isinstance(bid, str) or Path(bid).name != bid:
            continue
        batch = read_json(Path(out) / bid / 'batch.json', {})
        try:
            created = dt.datetime.fromisoformat(batch['created']).timestamp()
        except (KeyError, TypeError, ValueError):
            continue  # ingested_at is deliberately not used
        rows.append((created, rec.get('index', 0), iid, rec))
    rows.sort(key=lambda r: (r[0], r[1], r[2]))
    return [dict(id=iid, batch_created=created, index=index,
                 **{key: rec[key] for key in ('profile_id', 'persona', 'scene', 'style') if rec.get(key) is not None})
            for created, index, iid, rec in rows[-60:]]

def suitable_refs(presets, angle=None, registry=None):
    rows = (registry if registry is not None else R.registry()).get('items', [])
    mapping = presets['refs_map']['direction_to_angle']
    return sorted([r for r in rows if isinstance(r.get('metadata', {}).get('format'), str) and r['metadata']['format'].startswith('Картинка')
                   and 'layout' in r.get('allowed_roles', [])
                   and r.get('metadata', {}).get('direction') in mapping
                   and (angle is None or angle in mapping[r['metadata']['direction']])], key=lambda r: r['id'])

def effective_render(presets, value):
    archetype = presets['archetypes'][value['archetype']]
    return 'archetype:' + value['archetype'] if archetype.get('render_prompt') else value['style']

def inactive(item):
    result = ['framing', 'text_side'] if item.get('composition_mode') == 'layout_ref' else []
    if item.get('brand') == 'on':
        result.append('typography')
    if item.get('effective_render', '').startswith('archetype:'):
        result.append('style')
    return result

def diversity(presets, items, memory):
    axes = {}
    counts = {ax: Counter(r[ax] for r in memory if r.get(ax) is not None) for ax in ('profile_id', 'persona', 'scene', 'style')}
    for ax in AXES:
        active = [it.get(ax) for it in items if ax not in inactive(it) and it.get(ax) is not None]
        tally = Counter(active)
        axes[ax] = dict(values=len(tally), max_share=max(tally.values(), default=0) / len(active) if active else 0,
                        active=len(active), counts=dict(tally))
    top3={ax:[dict(value=value,memory=count,plan=sum(it.get(ax)==value for it in items))
              for value,count in sorted(counts[ax].items(),key=lambda pair:(-pair[1],pair[0]))[:3]] for ax in ('persona','scene')}
    return dict(axes=axes, memory_records=len(memory),memory_top3=top3,
                memory_matches={ax: sum(bool(c[it.get(ax)]) for it in items if ax not in inactive(it)) for ax, c in counts.items()},
                inactive_axes={it['id']: inactive(it) for it in items if inactive(it)},
                profiles={it['id']: it['profile_id'] for it in items},
                fallbacks={it['id']: it['composition_fallback'] for it in items if it.get('composition_fallback')},
                note='Оси и dHash — диагностика, не доказательство визуального различия или рекламного результата.')

def summary(data):
    axes = data['axes']
    text = 'Разнообразие: ' + ' · '.join(f"{label}: {axes[key]['values']} (макс. {axes[key]['max_share']:.0%})" for key, label in
                                         [('profile_id', 'профили'), ('effective_render', 'рендеры'), ('archetype', 'архетипы'), ('scene', 'сцены')])
    if data.get('inactive_axes'):
        text += '\nНеактивные оси: ' + ', '.join(sorted({a for v in data['inactive_axes'].values() for a in v}))
    if data.get('fallbacks'):
        text += f"\nБез подходящего layout-ref → controlled: {len(data['fallbacks'])} элементов"
    if not data.get('memory_records'):
        text += '\nпамять недоступна (0 записей с батчами)'
    else:
        text += f"\nЗаписей памяти: {data['memory_records']}"
        text += '\nСовпадения с памятью: ' + ', '.join(f'{k}={v}' for k, v in data['memory_matches'].items())
        for ax,label in (('persona','герои'),('scene','сцены')):
            text += '\nТоп-3 '+label+' (память → план): '+', '.join(f"{r['value']}={r['memory']} → {r['plan']}" for r in data['memory_top3'][ax])
    return text

LIGHT_CONFLICTS = {
    'natural window light': ('at night','at dusk','porch lamp','no windows','windowless','seamless backdrop','park','mailbox'),
    'natural daylight': ('at night','nighttime','lamp-lit'),
    'bright sunlight': ('at night','nighttime','at dusk'),
    'seamless backdrop': ('residential entrance','parked car','public park','residential porch','mailbox'),
    'clean studio portrait': ('residential entrance','parked car','public park','residential porch','mailbox'),
    'deep shadows': ('bright sunlight','bright daylight','even daylight'),
}


def profile_light_conflicts(presets,profile):
    style=presets['styles'].get(profile['style'],{})
    light=(style.get('concept_prompt') or style.get('prompt') or '').lower()
    errors=[]
    for sid in profile['scenes']:
        scene=presets['scenes'].get(sid,{})
        prose=' '.join(str(scene.get(k,'')) for k in ('location','moment','lighting','time_of_day')).lower()
        for directive,conflicts in LIGHT_CONFLICTS.items():
            if directive in light and any(term in prose for term in conflicts):
                errors.append(f"{profile['id']}: lighting conflict {profile['style']} × {sid} ({directive})")
    return errors


def validate_profiles(presets):
    errors = []
    rows = presets.get('visual_profiles', [])
    if len(rows) < 10 or len({p['id'] for p in rows}) != len(rows):
        errors.append('visual_profiles: требуется минимум 10 уникальных профилей')
    required = {'id','label_ru','lesson_ref','formats','personas','scenes','style','archetype','emotions','vibe','framing','text_side','text_density','composition_mode','typography'}
    for p in rows:
        optional={'wardrobe','wardrobe_prompt','negative_space_roi','lighting','camera','text_layout','typography_profile'}
        if set(p)-optional != required or p.get('composition_mode') not in ('controlled','layout_ref') or not isinstance(p.get('typography'), str) or '\n' in p['typography']:
            errors.append(p['id'] + ': неверная схема профиля')
        for pool, table in [('formats','formats'),('personas','personas'),('scenes','scenes'),('emotions','emotions')]:
            if any(x not in presets[table] for x in p[pool]):
                errors.append(p['id'] + ': неизвестные ' + pool)
        if any(presets['personas'].get(x, {}).get('casting_hook_only') for x in p['personas']):
            errors.append(p['id'] + ': casting_hook_only запрещён')
        if p['style'] not in presets['styles'] or p['archetype'] not in presets['archetypes']:
            errors.append(p['id'] + ': неизвестный стиль/архетип')
        if p['vibe'] is not None and (not isinstance(p['vibe'],list) or any(v not in presets['vibes'] for v in p['vibe'])):
            errors.append(p['id'] + ': неизвестный vibe')
        errors.extend(profile_light_conflicts(presets,p))
    if len({p['style'] for p in rows}) < 7 or len({p['archetype'] for p in rows}) < 4:
        errors.append('visual_profiles: не хватает стилей или архетипов')
    return errors

def candidate_values(presets, profiles, hooks, seed):
    """Bounded deterministic pool: at most 512 valid values per profile."""
    pools = {}
    for profile in profiles:
        pool = []
        # Walk hooks first, rotating all the small profile pools by hook ordinal.
        for k, hook in enumerate(hooks):
            for fmt in profile['formats']:
                ratios = presets['formats'][fmt]['ratios']
                for j, scene in enumerate(profile['scenes']):
                    for l, persona in enumerate(profile['personas'] or [None]):
                        emotions = profile['emotions'] or [None]
                        rotated = emotions[(k+j+l) % len(emotions):] + emotions[:(k+j+l) % len(emotions)]
                        for emotion in rotated:
                            value = dict(angle=hook['angle'], format=fmt, persona=persona, scene=scene, style=profile['style'],
                                         archetype=profile['archetype'], emotion=emotion, vibe=(profile['vibe'] or [None])[(k+j+l) % len(profile['vibe'] or [None])],
                                         framing=profile['framing'], text_side=profile['text_side'], text_density=profile['text_density'],
                                         hook=hook['text'], ratio=ratios[(k+j+l) % len(ratios)], brand='off', _explore=True)
                            if C._valid(presets, value, awareness=(hook.get('awareness') or ['PA'])[0]) is None:
                                value.update(profile_id=profile['id'], effective_render=effective_render(presets, value), hook_id=hook['id'])
                                pool.append(value)
                                break
                        if len(pool) >= 512:
                            break
                    if len(pool) >= 512:
                        break
                if len(pool) >= 512:
                    break
            if len(pool) >= 512:
                break
        if pool:
            pools[profile['id']] = pool
    return pools

def plan(n, angle=None, profiles=None, seed=0, no_refs=False, out=None, state=None, presets=None, ref_registry=None, brand='off', method='direct', model_route=None, with_grids=False,lighting=None,camera=None,model_task=None,text_layout=None,typography=None):
    if unattended():
        raise ValueError('ChatGPT planning refused with FACTORY_UNATTENDED=1; human quota decision required')
    if type(n) is not int or not 4 <= n <= 60:
        raise ValueError('--n: число PNG от 4 до 60')
    if brand not in ('off','on'):
        raise ValueError('brand: off | on')
    if model_task and model_route!='auto':raise ValueError('model-task requires model-route auto')
    if model_task:
        from lessons_static import advice
        advice({'model_task':model_task})
    if method not in ('direct','compose') or model_route not in (None,'auto') or (method=='compose' and with_grids):
        raise ValueError('invalid method/model route; compose and grids cannot be combined')
    import factory as F
    if not hasattr(F, 'rank_hooks'):
        from factory import factory as F
    presets = configure(presets or load_presets(), 3)
    if text_layout or typography:
        from static_explore_controls import profiles as override_profiles
        presets=override_profiles(presets,text_layout,typography)
    if lighting is not None and lighting not in ('soft window light','soft studio light','natural daylight','low-key practical light'):raise ValueError('unsupported lighting choice')
    if camera is not None and camera not in ('smartphone','DSLR','film'):raise ValueError('unsupported camera choice')
    if lighting or camera:
        presets=deepcopy(presets)
        for profile in presets['visual_profiles']:
            if lighting:profile['lighting']=lighting
            if camera:profile['camera']=camera;profile.setdefault('lighting','soft studio light')
    errors = validate_profiles(presets)
    if errors:
        raise ValueError('; '.join(errors))
    if angle and angle not in presets['angles']:
        raise ValueError('неизвестное направление ' + angle)
    selected = profiles.split(',') if isinstance(profiles, str) else profiles
    all_profiles = presets['visual_profiles']
    if selected and set(selected) - {p['id'] for p in all_profiles}:
        raise ValueError('неизвестные профили: ' + ','.join(sorted(set(selected) - {p['id'] for p in all_profiles})))
    selected_profiles = [p for p in all_profiles if not selected or p['id'] in selected]
    date = now_iso()[:10]
    hooks = F.rank_hooks([h for h in presets['hooks'] if h.get('status') != 'draft' and h.get('use', True) and (not angle or h['angle'] == angle)], date)
    memory = recent_memory(out or HERE/'out', state or HERE/'state')
    registry = ref_registry if ref_registry is not None else R.registry()
    refs = suitable_refs(presets, angle, registry)
    inputs = dict(version=VERSION, presets=digest({k: v for k, v in presets.items() if not k.startswith('_')}),
                  memory=digest(memory), refs=digest(registry), ranking_date=date, n=n, angle=angle,
                  profiles=sorted(selected or [p['id'] for p in all_profiles]), seed=seed, no_refs=no_refs, brand=brand,
                  method=method,model_route=model_route,with_grids=with_grids,lighting=lighting,camera=camera)
    if model_task: inputs['model_task']=model_task
    fingerprint = digest(inputs)
    pools = candidate_values(presets, selected_profiles, hooks, seed)
    from lesson_research import recommended_formats
    format_preferences={a:recommended_formats(a) for a in presets['angles']}
    quota = math.ceil(n / len(pools)) if pools else 0
    needed = dict(effective_render=min(n,7), archetype=min(n,4), scene=min(n,8), profile_id=4)
    for axis, need in needed.items():
        possible = {v[axis] for pool in pools.values() for v in pool}
        if len(possible) < need:
            raise GuardrailError(f'Не хватает {axis}: доступно {len(possible)}, требуется {need} после фильтров')
    if len({v['hook_id'] for pool in pools.values() for v in pool}) * math.ceil(n/6) < n:
        raise GuardrailError('Не хватает совместимых хуков для квоты ceil(N/6)')
    profiles_by_id = {p['id']: p for p in selected_profiles}
    history = {ax: Counter(row[ax] for row in memory if row.get(ax) is not None) for ax in ('profile_id','persona','scene','style')}
    ranks = {h['id']: i for i,h in enumerate(hooks)}
    untested = {h['id'] for h in hooks if F.hook_tier(h, date) > 2}
    built, invalid = {}, set()
    # Bounded restarts are search, not a proof of impossibility.
    for attempt in range(12):
        counts = {ax: Counter() for ax in AXES}
        hook_counts, used, result, used_refs = Counter(), set(), [], set()
        for slot in range(n):
            available = [pid for pid in pools if counts['profile_id'][pid] < quota]
            explore_slot = (slot+1)%3 == 0
            def has_untested(pid):
                return any(v['hook_id'] in untested and digest(v) not in used | invalid
                           and hook_counts[v['hook_id']] < math.ceil(n/6) for v in pools[pid])
            available.sort(key=lambda pid: (explore_slot and not has_untested(pid), counts['profile_id'][pid],
                           -sum(counts[ax][pools[pid][0][ax]] == 0 and len(counts[ax]) < needed.get(ax,0) for ax in ('effective_render','archetype')),
                           history['profile_id'][pid], digest([fingerprint,attempt,slot,pid])))
            chosen = None
            for pid in available:
                pool = [v for v in pools[pid] if digest(v) not in used | invalid and hook_counts[v['hook_id']] < math.ceil(n/6)]
                pool = [v for v in pool if all(counts[ax][v[ax]]==0 or need-len(counts[ax]) < n-slot for ax,need in needed.items())]
                def score(v):
                    new = sum(counts[ax][v[ax]] == 0 and len(counts[ax]) < need for ax, need in needed.items())
                    penalty = sum(history[ax][v.get(ax)] / 60 for ax in history if not (ax=='style' and v['effective_render'].startswith('archetype:'))) + sum(counts[ax][v.get(ax)] for ax in ('persona','scene','emotion','vibe') if v.get(ax) is not None)
                    preferred = v['hook_id'] in untested if (slot+1)%3 == 0 else v['hook_id'] not in untested
                    return (not preferred, -new, v['format'] not in format_preferences[v['angle']], penalty, hook_counts[v['hook_id']], ranks[v['hook_id']], digest([fingerprint,attempt,slot,v]))
                for v in sorted(pool, key=score):
                    key = digest(v)
                    profile = profiles_by_id[pid]
                    if key not in built:
                        snapshot = C.resolve_snapshot(presets, {'awareness':(next(h for h in hooks if h['id']==v['hook_id']).get('awareness') or ['PA'])[0]}, v, 'explore')
                        snapshot.update(exploration_profile=deepcopy(profile), composition_mode='controlled', brand=brand,execution_controls_version=41)
                        extras = dict(effective_snapshot=snapshot, profile_id=pid, effective_render=v['effective_render'], composition_mode='controlled', typography=profile['typography'],wardrobe=profile.get('wardrobe'))
                        try:
                            items = C.plan_snapshot_items(presets, [(None,None,extras)], 1, 'AIF', False, 'chatgpt')
                        except GuardrailError:
                            invalid.add(key)
                            continue
                        item = items[0]
                        item, lint = F.lint_items([item], presets, False)
                        if lint or C.conflict_flags(presets, item[0]):
                            invalid.add(key)
                            continue
                        built[key] = item[0]
                    chosen = deepcopy(built[key])
                    chosen['ratio'] = chosen['effective_snapshot']['ratio'] = next((r for r in ['1:1','4:5','9:16'][slot%3:] + ['1:1','4:5','9:16'][:slot%3] if r in presets['formats'][chosen['format']]['ratios']), chosen['ratio'])
                    if profile['composition_mode'] == 'layout_ref':
                        lesson_used=sum(r.get('source','').startswith('lesson:') and r['id'] in used_refs for r in refs)
                        fit = [r for r in refs if r['id'] not in used_refs and chosen['angle'] in presets['refs_map']['direction_to_angle'][r['metadata']['direction']]
                               and (not r.get('source','').startswith('lesson:') or (lesson_used<n//2 and r['metadata'].get('lesson_format') in ('character_text',chosen['format']) and chosen['persona']))] if not no_refs and method!='compose' else []
                        if fit:
                            ref = fit[0]
                            R.checked_path(ref)
                            chosen['refs'] = [dict(id=ref['id'], role='layout', path=ref['path'], sha256=ref['sha256'])]
                            chosen['composition_mode'] = 'layout_ref'
                            used_refs.add(ref['id'])
                        else:
                            chosen['composition_fallback'] = 'no_refs' if no_refs else 'не хватает подходящих уникальных референсов'
                    chosen['refs']=R.persona_refs(presets,chosen.get('persona'),chosen.get('refs',[]))
                    chosen['effective_snapshot'].update(refs=deepcopy(chosen.get('refs', [])), composition_mode=chosen['composition_mode'])
                    from prompt_builder import build_concept_prompt
                    chosen['prompt'] = build_concept_prompt(presets, chosen['effective_snapshot'])
                    if C.conflict_flags(presets, chosen) or C.overlay_words(chosen['prompt']) > C.WORD_BUDGETS[chosen['ratio']]:
                        invalid.add(key); chosen = None; continue
                    used.add(key)
                    for ax in AXES:
                        if chosen.get(ax) is not None:
                            counts[ax][chosen[ax]] += 1
                    hook_counts[chosen['hook_id']] += 1
                    break
                if chosen:
                    break
            if not chosen:
                break
            result.append(chosen)
        if len(result) == n and all(len(counts[ax]) >= need for ax,need in needed.items()):
            break
    else:
        raise GuardrailError('Поиск исчерпан: ограниченный пул/12 попыток не нашли план; нехватка не доказана')
    if len(result) != n:
        raise GuardrailError('Поиск исчерпан: нет полного плана; нехватка не доказана')
    for i,it in enumerate(result):
        it.update(index=i, id=f'AIF_{i+1:03d}_v1_{it["ratio"].replace(":","x")}', concept=f'AIF_{i+1:03d}')
    if with_grids:
        from lessons_grids import mix_approved
        result=mix_approved(result,presets,state or HERE/'state')
        for i,it in enumerate(result):it.update(index=i,id=f'AIF_{i+1:03d}_v1_{it["ratio"].replace(":","x")}',concept=f'AIF_{i+1:03d}')
    if model_route=='auto':
        from lessons_static import advice
        for item in result:item['model_advice']=advice(dict(item,model_task=model_task))
    planned = dict(mode='explore', items=result, inputs=inputs, input_fingerprint=fingerprint, seed=seed,
                eligible_refs=len(refs), profile_quota=quota, hook_quota=math.ceil(n/6), memory=memory,
                diversity=diversity(presets,result,memory), est_credits=0,format_preferences=format_preferences,critic='on' if n<=24 else 'off')
    from lesson_research import apply
    planned=apply(planned,presets)
    from lesson_rubric import assign
    for item in planned['items']:assign(item)
    if method=='compose':
        from lessons_static import prepare_compose
        planned=prepare_compose(planned)
    return planned

def save_plan(plan_, out, state, prefix='AIF'):
    """Reserve IDs once, then freeze prompts. Used by CLI and Studio."""
    import core
    out, state = Path(out), Path(state)
    with core.numbering_lock(out,state), state_lock(out):
        result = deepcopy(plan_)
        start = core.next_creative_number(out, load_registry(state), prefix, state)
        for index,it in enumerate(result['items']):
            it.update(index=index, id=f'{prefix}_{start+index:03d}_v1_{it["ratio"].replace(":","x")}', concept=f'{prefix}_{start+index:03d}')
        result.update(batch_id=core.next_batch_id(out,now_iso()[:10].replace('-','')), created=now_iso(), prefix=prefix,
                      planner_version=VERSION, presets_hash=result['inputs']['presets'])
        result['diversity'] = diversity(load_presets(),result['items'],result.get('memory',[]))
        core.reserve_numbers(out,result['items'],state)
        write_json(out/result['batch_id']/'batch.json',result)
        return result

def cmd_explore(a):
    import sys
    try:
        from prompt_builder import PREFIX_RE
        if not PREFIX_RE.fullmatch(a.prefix):
            raise ValueError('invalid --prefix; use 2–8 uppercase letters/digits')
        if getattr(a,'_abbreviated_options',set()):
            raise ValueError('--explore: сокращения флагов запрещены: '+', '.join(sorted(a._abbreviated_options)))
        forbidden={'variants','ratios','format','hook','hook_id','concept','concepts','from_file','spread','vary','model','allow_risky','include_losers','persona','style','change','ref','grid_style_ref','prompt_rev','awareness','max_credits','disclosure'}
        conflicts=getattr(a,'_explicit_dests',set()) & forbidden
        if conflicts:
            raise ValueError('--explore несовместим с ' + ', '.join(sorted(conflicts)))
        print(f"Подходящих layout-референсов: {len(suitable_refs(load_presets(),a.angle))}")
        result = save_plan(plan(a.n,a.angle,a.profiles,a.seed,a.no_refs,a.out,a.state,method=a.method,model_route=a.model_route,with_grids=a.with_grids,lighting=a.lighting,camera=a.camera,model_task=getattr(a,'model_task',None),text_layout=getattr(a,'text_layout',None),typography=getattr(a,'typography',None)),a.out,a.state,a.prefix)
        print(f"{result['batch_id']}: {len(result['items'])} PNG · ChatGPT по подписке · 0 кр.")
        print(summary(result['diversity']))
        return 0
    except GuardrailError as exc:
        print(str(exc),file=sys.stderr); return 2
    except (ValueError, SystemExit) as exc:
        print(str(exc),file=sys.stderr); return 3
