"""Bounded evidence package and history shared by strategist and weekly reports."""
import json
from pathlib import Path
from core import HERE, load_registry, read_json
import learn
from cp_library import library
from cp_runtime import config, iso_week, quota_snapshot, digest
from prompt_builder import load_presets


def history(state):
    outcomes = read_json(Path(state) / 'cp/outcomes.json', {}).get('bets', {})
    registry = load_registry(Path(state))['items']
    rows = []
    for path in sorted((Path(state) / 'cp/weeks').glob('*/bets.json'), reverse=True):
        doc = read_json(path)
        for bet in doc.get('bets', []):
            row = {k: bet.get(k) for k in ('id', 'kind', 'source', 'hypothesis_ru', 'vary', 'values', 'format', 'ratio', 'status', 'signature', 'evidence_sha256', 'evidence_outcomes')}
            row.update(week=doc['week'], outcome=outcomes.get(doc['week'] + '/' + bet['id']))
            decisions = [registry.get(i, {}).get('verdict') for run in bet.get('runs', []) for i in run.get('item_ids', [])]
            rejected = any(v == 'reject' or isinstance(v, dict) and v.get('v', v.get('verdict')) == 'reject' for v in decisions)
            row['human_rejected'] = rejected or bet.get('human_verdict') == 'reject'
            rows.append(row)
    return rows


def compact(data):
    return json.dumps(data, ensure_ascii=False, separators=(',', ':'))


_carrier_cache = {}


def carriers(p):
    """Compact executable default menus, identical to pack options (one axis)."""
    import copy
    import pack
    import concepts
    key = digest({k: v for k, v in p.items() if not k.startswith('_')})
    if key not in _carrier_cache:
        rows = []
        for c in concepts.load_concepts(p):
            try:
                menu, _, slot, _ = pack.menu(p, c['id'], companions=False)
            except (ValueError, SystemExit, KeyError):
                continue  # no executable base, so not a carrier
            axes = {e['axis']: e for e in menu['elements'] if e['axis'] in ('hook', 'persona', 'scene')}
            rows.append(dict(id=c['id'], status=c.get('status'), formats=c['formats'],
                             base={k: slot[2]['effective_snapshot'].get(k) for k in ('format', 'ratio')} |
                                  {k: e['current']['id'] for k, e in axes.items()},
                             values={k: list(dict.fromkeys([e['current']['id']] + [v['id'] for v in e['alternatives']])) for k, e in axes.items()}))
        _carrier_cache.clear()
        _carrier_cache[key] = rows
    return copy.deepcopy(_carrier_cache[key])


def build_context(state, root=HERE, n=5):
    root, state = Path(root), Path(state)
    p = load_presets(root / 'presets')
    snap = learn.load_latest(state)
    if not snap:
        raise ValueError('learn snapshot missing; run learn sync first')
    report = learn.analyze(snap, root / 'presets', state)
    sources = library(root)
    own_refs = {learn.norm_name(r.get('name')): r for r in sources if r['kind'] == 'own'}
    scores = {c['id']: c['cp_score'] for c in report['concepts']}
    own = []
    for row in sorted(report['files'], key=lambda f: (-f['purchases'], f['cpa'] if f['cpa'] is not None else 1e12)):
        if row['purchases'] <= 0:
            continue
        ref = own_refs.get(row['key'], {})
        own.append({k: row.get(k) for k in ('name', 'concept', 'spend', 'purchases', 'cpa', 'tags', 'hook_text', 'first_scene')} |
                   dict(ref_id=ref.get('ref_id'), allowed_roles=ref.get('allowed_roles', []),
                        frame=ref.get('frame'), view_url=ref.get('view_url'), cp_score=scores.get(row['concept'])))
    patterns = [dict(dimension=d, **r) for d, rows in report['slices'].items() for r in rows
                if r['label'].startswith(('повторяется', 'держится на'))]
    competitors = sorted((r for r in sources if r['kind'] == 'competitor' and r.get('tier') in ('winner', 'rising')),
                         key=lambda r: (-(r.get('days') or 0), r.get('rank') or 1e9))
    competitors = [{k: r.get(k) for k in ('ref_id', 'brand', 'creative_key', 'days', 'rank', 'text', 'format', 'funnel', 'direction', 'allowed_roles', 'tier')} for r in competitors]
    hooks = []
    for h in p['hooks']:
        evidence = learn.hook_evidence(report, h['text']) or h.get('stats') or {}
        cpa = evidence.get('cpa')
        hooks.append(dict(id=h['id'], text=h['text'], angle=h['angle'], use=bool(h.get('use', True)),
                          signal=h.get('signal'), cpa=round(cpa, 2) if isinstance(cpa, float) else cpa, purchases=evidence.get('purchases')))
    hooks.sort(key=lambda h: (not h['use'], -(h.get('purchases') or 0), h['id']))
    cfg = config(root)
    quota = quota_snapshot(state)
    current_used = quota['used']
    data = dict(week=iso_week(), n=n, snapshot=dict(date=report['date'], sha256=report['snapshot_sha256'], stale=report['stale'],
                    completeness=report['completeness'], purchases='Meta pixel; CPA = total spend / purchases; USD'),
                own=own[:12], patterns=patterns[:10], competitors=competitors[:10], hooks=hooks[:45],
                bets=history(state)[:20], attached_refs=[], carriers=carriers(p),
                constraints=dict(criteria=p['criteria'], quota=cfg, quota_used=current_used,
                                 forbidden_visible=p['guardrails'].get('forbidden_visible'),
                                 rules=['Без непрошенных приписок; free только в CTA', 'Новый хук только draft, use=false до слов Max',
                                        'Одна ось; 70/30 по статичным картинкам, допуск 1',
                                        'Возраст/шаги из PP_056 дословно: blocked_by_guardrails до решения Max',
                                        'Видео и video_edit: только план, без автоматических трат и монтажа'],
                                 observation='Закономерность не доказывает причину; конкурентные дни/место не CPA'),
                formats=list(p['formats']), personas=list(p['personas']), scenes=list(p['scenes']),
                ctas=list(__import__('concepts').AUTHORED_CTAS),
                planner=dict(axes=list(__import__('concepts').PLANNING_AXES),
                             bases=[dict(id=c['id'], formats=c['formats'], hook_ids=c['hook_ids'], persona=c.get('personas'), scene=c.get('scene')) for c in p['concepts']]))
    # Never split JSON or its Unicode. Drop lowest priority whole records, keeping
    # an explicit omission count and all safety constraints / data provenance.
    data['omitted'] = {}
    from lesson_research import compact_context
    data['dossier']=compact_context()
    for key, minimum in (('bets', 3), ('planner', 0), ('hooks', 12), ('competitors', 3), ('patterns', 2), ('own', 3)):
        rows = data[key]['bases'] if key == 'planner' else data[key]
        while len(compact(data).encode('utf-8')) > 39000 and len(rows) > minimum:
            rows.pop()
            data['omitted'][key] = data['omitted'].get(key, 0) + 1
    if len(compact(data).encode('utf-8')) > 40000:
        raise ValueError('context exceeds 40 KB; evidence has oversized text fields')
    return data
