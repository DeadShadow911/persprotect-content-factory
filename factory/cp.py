"""Creative Producer: evidence → validated weekly bets → quota production → outcomes.

All external writes/paid submissions and all human verdicts are outside this module.
"""
from __future__ import annotations
import argparse
import copy
import html
import io
import json
import re
import sys
from pathlib import Path

from core import HERE, load_registry, now_iso, read_json, state_lock, write_json
from prompt_builder import load_presets, GuardrailError
from cp_runtime import config, week_id, codex_json, digest, SandboxLocked
from cp_context import build_context, history, compact
import cp_library as L
import refs as R


def schema_check(value, schema, path='$'):
    """The small closed JSON-schema vocabulary used by our checked-in contract."""
    types = {'object': dict, 'array': list, 'string': str, 'integer': int}
    wanted = schema.get('type')
    if wanted:
        allowed = wanted if isinstance(wanted, list) else [wanted]
        if not any(type(value) is types[t] for t in allowed):
            raise ValueError(f'{path}: expected {wanted}')
    if 'enum' in schema and value not in schema['enum']:
        raise ValueError(f'{path}: outside enum')
    if isinstance(value, dict):
        props = schema.get('properties', {})
        if missing := set(schema.get('required', [])) - value.keys():
            raise ValueError(f'{path}: missing {sorted(missing)}')
        if schema.get('additionalProperties') is False and (extra := value.keys() - props.keys()):
            raise ValueError(f'{path}: unknown fields {sorted(extra)}')
        for k, v in value.items():
            if k in props:
                schema_check(v, props[k], path + '.' + k)
    if isinstance(value, list):
        if not schema.get('minItems', 0) <= len(value) <= schema.get('maxItems', 10000):
            raise ValueError(f'{path}: invalid array length')
        if schema.get('uniqueItems') and len({compact(v) for v in value}) != len(value):
            raise ValueError(f'{path}: duplicate values')
        for i, v in enumerate(value):
            schema_check(v, schema.get('items', {}), f'{path}[{i}]')
    if isinstance(value, str) and (len(value.strip()) < schema.get('minLength', 0) or
                                  schema.get('pattern') and not re.search(schema['pattern'], value)):
        raise ValueError(f'{path}: invalid string')
    if type(value) is int and not schema.get('minimum', value) <= value <= schema.get('maximum', value):
        raise ValueError(f'{path}: invalid integer')


def source_facts(bet, context):
    pool = [dict(r, kind='own') for r in context['own']] + [dict(r, kind='competitor') for r in context['competitors']]
    facts = []
    for rid in bet['source']['refs']:
        row = next((r for r in pool if r.get('ref_id') == rid), None)
        if not row:
            raise ValueError('source is absent from CONTEXT: ' + rid)
        facts.append(row)
    if not any(r['kind'] == bet['kind'] for r in facts):
        raise ValueError('source has wrong kind')
    # At least one source image is attached (move B: the competitor layout; our own evidence may stay as numbers only).
    if not set(bet['source']['refs']) & {r['id'] for r in bet['refs']}:
        raise ValueError('at least one source reference must be attached to the bet')
    if set(bet['source']['files']) != {f['name'] for f in facts if f['kind'] == 'own'}:
        raise ValueError('source file names differ from evidence')
    if bet['kind'] == 'own' and not any(f['kind'] == 'own' and f.get('ref_id') in {r['id'] for r in bet['refs']} for f in facts):
        raise ValueError('own bet requires an attached own source ref')
    # Numbers may come from source rows and the bet's hook stats (Claude B3).
    hooks = {h['id']: h for h in context.get('hooks', [])}
    rows = facts + [hooks[h] for h in bet.get('hook_ids', []) if h in hooks]
    check_numbers(bet['source']['numbers'], rows)
    prose_rows = rows + rule_numbers(context)
    for field in ('hypothesis_ru', 'keep', 'next_if_win_ru', 'next_if_lose_ru', 'new_evidence', 'draft_hooks', 'values'):
        check_numbers(bet.get(field, ''), prose_rows)
    return facts


def rule_numbers(context):
    """Numbers of the decision rules (winner/proven/promising/stop criteria, target CPA, weekly quota, the 70/30 split) —
    allowed in prose, never as source evidence. Other tables inside constraints (e.g. CP book tiers) are not rules of a bet."""
    c = context.get('constraints', {})
    crit = c.get('criteria', {})
    values = [crit.get('target_cpa_usd')]
    for name in ('winner', 'proven', 'promising', 'loser'):
        values += [v for k, v in (crit.get(name) or {}).items() if k != 'note']
    for key in ('images_per_week', 'images_per_bet', 'quota', 'quota_left', 'quota_used'):
        values.append(c.get(key))
    quota = c.get('quota') or {}
    values += [v for v in quota.values()] if isinstance(quota, dict) else []
    values += [70, 30]
    return [dict(spend=float(v)) for v in values if type(v) in (int, float)]


def check_numbers(value, rows):
    if isinstance(value, (list, dict)):
        for v in value.values() if isinstance(value, dict) else value:
            check_numbers(v, rows)
        return
    if not isinstance(value, str):
        return
    allowed = [float(f[k]) for f in rows for k in ('spend', 'purchases', 'cpa', 'days', 'rank') if type(f.get(k)) in (float, int)]
    # Machine identifiers and file names are not measured evidence.
    text = re.sub(r'\b[A-Za-z_][\w.]*\d[\w.]*\b', ' ', value)
    text = re.sub(r'(?<=\d),(?=\d{3}(?:\D|$))', '', text)
    found = [float(n.replace(',', '.')) for n in re.findall(r'\d+(?:[.,]\d+)?', text)]
    if any(not any(abs(n - round(a, d)) < 1e-9 for a in allowed for d in (0, 1, 2)) for n in found):
        raise ValueError('text numbers are not supported by CONTEXT')


def plan_bet(bet, state, out, root=HERE, write=False):
    """Resolve a carrier from existing concepts, then use the unmodified pack oracle."""
    import pack
    import concepts as C
    presets = load_presets(Path(root) / 'presets')
    if bet['vary'] not in C.PLANNING_AXES:
        raise ValueError(f"planner does not implement axis {bet['vary']}; choose an executable axis from CONTEXT")
    refs = R.resolve([r['id'] + ':' + r['role'] for r in bet['refs']], root=root)
    if not bet['hook_ids']:
        raise ValueError('approved hook_ids required for a pack')
    changes = {'format': bet['format'], 'hook': bet['values'][0] if bet['vary'] == 'hook' else bet['hook_ids'][0]}
    if bet['vary'] != 'hook':
        changes[bet['vary']] = bet['values'][0]
    candidates = [c for c in presets['concepts'] if bet['format'] in c['formats'] and
                  (not bet.get('concept') or c['id'] == bet['concept'])]
    if not candidates:
        raise ValueError('unknown or incompatible carrier concept: ' + str(bet.get('concept')))
    errors = []
    for concept in candidates:
        try:
            if bet.get('concept') and bet['vary'] in ('hook', 'persona', 'scene'):
                fixed = {k: v for k, v in changes.items() if k != bet['vary']}
                menu = pack.menu(presets, concept['id'], C.parse_changes([f'{k}={v}' for k, v in fixed.items()]),
                                 bet['ratio'].split(','), companions=False)[0]
                element = next(e for e in menu['elements'] if e['axis'] == bet['vary'])
                allowed = [element['current']['id']] + [v['id'] for v in element['alternatives']]
                if not set(bet['values']) <= set(allowed):
                    raise ValueError(f"{bet['vary']} outside carrier values; allowed ids: {', '.join(str(v) for v in allowed)}")
                # Rebasing on another offered value may narrow the one-factor menu.
                menu = pack.menu(presets, concept['id'], C.parse_changes([f'{k}={v}' for k, v in changes.items()]),
                                 bet['ratio'].split(','), companions=False)[0]
                element = next(e for e in menu['elements'] if e['axis'] == bet['vary'])
                allowed = [element['current']['id']] + [v['id'] for v in element['alternatives']]
                if not set(bet['values']) <= set(allowed):
                    raise ValueError(f"{bet['vary']} outside rebased carrier values; allowed ids: {', '.join(str(v) for v in allowed)}")
            result = pack.plan_pack(presets, concept['id'], C.parse_changes([f'{k}={v}' for k, v in changes.items()]),
                                    bet['ratio'], len(bet['values']), vary=bet['vary'], model='chatgpt',
                                    out=out, state=state, write=write, refs=refs, prompt_rev=2, disclosure='omit',
                                    values=bet['values'], log=io.StringIO())
            bet['concept'] = concept['id']
            return result
        except (SystemExit, GuardrailError, ValueError, KeyError) as exc:
            errors.append(f"{concept['id']}: {exc}")
    raise ValueError('plan_pack refused: ' + '; '.join(errors[:5]))


def signature_of(bet):
    return digest({'vary': bet['vary'], 'base': bet['values'][0],
                   'refs': sorted(set(bet['source']['refs'])), 'files': sorted(set(bet['source']['files']))})


def purchase_evidence(facts):
    return {f.get('ref_id') or f.get('name'): f.get('purchases') for f in facts if f.get('kind') == 'own'}


def outcome_evidence(rows):
    return {r['week'] + '/' + r['id']: r['outcome']['outcome'] for r in rows if
            (r.get('outcome') or {}).get('outcome') in ('win', 'kill') and not r['outcome'].get('stale')}


def validate_bet(raw, context, state, out, root=HERE):
    schema = read_json(Path(root) / 'presets/cp_bet.schema.json')['properties']['bets']['items']
    schema_check(raw, schema)
    bet = copy.deepcopy(raw)
    facts = source_facts(bet, context)
    R.resolve([r['id'] + ':' + r['role'] for r in bet['refs']], root=root)
    own_refs = {r.get('ref_id') for r in context['own']}
    if bet['kind'] == 'competitor' and any(r['role'] == 'identity' and r['id'] not in own_refs for r in bet['refs']):
        raise ValueError('competitor people cannot be copied: layout/style only')
    p = load_presets(Path(root) / 'presets')
    crit = p['criteria']
    if [float(x) for x in re.findall(r'\d+(?:\.\d+)?', bet['win'])] != [crit['winner']['min_purchases'], crit['winner']['max_cpa']]:
        raise ValueError('win must match criteria.json')
    if [float(x) for x in re.findall(r'\d+(?:\.\d+)?', bet['kill'])] != [crit['loser']['min_spend_no_purchase']]:
        raise ValueError('kill must match criteria.json')
    # Natural-language model output cannot redefine how outcomes are computed.
    bet['win_rule'], bet['kill_rule'] = crit['winner'], {'spend': crit['loser']['min_spend_no_purchase'], 'purchases': 0}
    if bet['vary'] in bet['keep']:
        raise ValueError('vary axis cannot also be kept')
    if bet['media'] == 'static' and bet['images'] != len(bet['values']):
        raise ValueError('images must equal static pack values')
    if bet['images'] > config(root)['images_per_bet']:
        raise ValueError('images exceeds images_per_bet preset')
    hooks = {h['id']: h for h in p['hooks']}
    # Validate every draft before any guarded/plan-only early return.
    from cp_commands import validate_hook
    for draft in bet['draft_hooks']:
        validate_hook(draft['text'], draft['angle'], root)
    pp056_copy = any(str(f.get('name', '')).upper().startswith('PP_056') for f in facts) and any(
        re.search(r'\b(?:text|copy|verbatim)\b|текст|дослов', keep, re.I) for keep in bet['keep'])
    drafts = {h['text'] for h in bet['draft_hooks']}
    wanted = set(bet['hook_ids']) | (set(bet['values']) if bet['vary'] == 'hook' else set())
    for hid in wanted:
        if hid in drafts:
            continue
        if hid not in hooks or not hooks[hid].get('use', True) or hooks[hid].get('status') == 'draft':
            raise ValueError('hook is absent or draft/use=false: ' + hid)
    if bet['vary'] == 'hook' and not set(bet['values']) <= set(bet['hook_ids']) | drafts:
        raise ValueError('hook axis values must be declared in hook_ids')
    if bet['kind'] == 'own':
        from textcheck import exact_text
        base = hooks.get(bet['values'][0] if bet['vary'] == 'hook' else next(iter(bet['hook_ids']), None))
        source_hooks = [f.get('hook_text') for f in facts if f['kind'] == 'own' and f.get('hook_text') and
                        f.get('ref_id') in {r['id'] for r in bet['refs']}]
        if not base or not source_hooks or not any(exact_text([base['text']], [text]) for text in source_hooks):
            raise ValueError('first hook value is not the unchanged selling source hook')
    bet['source']['facts'] = facts
    from lesson_research import journey
    bet.update(journey(bet))
    bet['evidence_sha256'] = digest(purchase_evidence(facts))
    bet['signature'] = signature_of(bet)
    past = history(state)
    bet['evidence_outcomes'] = outcome_evidence(past)
    for prior in past:
        outcome = (prior.get('outcome') or {}).get('outcome')
        if signature_of(prior) == bet['signature'] and (prior.get('human_rejected') or outcome == 'kill'):
            old = purchase_evidence(prior.get('source', {}).get('facts', []))
            current = purchase_evidence(facts)
            delta = any(type(current[k]) in (int, float) and type(old.get(k)) in (int, float) and current[k] > old[k] for k in current)
            related = {r['week'] + '/' + r['id'] for r in past if
                       set(r['source']['refs']) & set(bet['source']['refs']) and
                       (r['week'], r['id']) != (prior['week'], prior['id'])}
            new_outcome = any(k in related and (prior.get('evidence_outcomes') or {}).get(k) != v for k, v in bet['evidence_outcomes'].items())
            if not bet.get('new_evidence') or not (delta or new_outcome):
                raise ValueError('rejected/killed bet repeated without new evidence')
    if pp056_copy:
        bet.update(status='blocked_by_guardrails', reason='PP_056: дословный текст с возрастом/шагами удержан до решения Max')
        return bet
    if bet['media'] == 'video_edit' and (bet['move'] != 'V' or bet['vary'] != 'hook' or not any(f.get('frame') for f in facts)):
        raise ValueError('video_edit requires move V, hook axis and an own video source frame')
    if bet['draft_hooks']:
        bet['status'] = 'needs_hook_approval'
        bet['reason'] = 'Новые тексты только черновики; нужны слова Max и повторное планирование'
        return bet
    if bet['media'] != 'static':
        bet['status'] = 'plan_only'
        bet['reason'] = 'Видео: план/цена; деньги только по go Max. video_edit не монтируется автоматически.'
        return bet
    try:
        plan_bet(bet, state, out, root, write=False)
    except (ValueError, GuardrailError) as exc:
        if any(word in str(exc).lower() for word in ('guardrail', 'compliance', 'lint', 'age_callout', 'number', 'free ')):
            bet.update(status='blocked_by_guardrails', reason=str(exc))
        else:
            raise
    else:
        bet['status'] = 'ready'
    return bet


def validate_week(raw, context, state, out, root=HERE):
    schema = read_json(Path(root) / 'presets/cp_bet.schema.json')
    # Validate envelope first; per-bet errors are retained individually.
    envelope = copy.deepcopy(schema)
    envelope['properties']['bets'] = {'type': 'array'}
    schema_check(raw, envelope)
    if raw['week'] != context['week'] or len(raw['bets']) != context['n']:
        raise ValueError('week or requested bet count differs from CONTEXT')
    result = dict(week=raw['week'], summary_ru=raw['summary_ru'], needs_ru=raw.get('needs_ru'),
                  created_at=now_iso(), context_sha256=digest(context), bets=[], rejected=[], production_ready=True)
    seen = set()
    for row in raw['bets']:
        try:
            if not isinstance(row, dict):
                raise ValueError('bet must be an object')
            if row.get('id') in seen:
                raise ValueError('duplicate bet id')
            seen.add(row.get('id'))
            result['bets'].append(validate_bet(row, context, state, out, root))
        except (ValueError, KeyError, TypeError, SystemExit) as exc:
            result['rejected'].append(dict(id=row.get('id') if isinstance(row, dict) else None, reason=str(exc), proposal=row))
    summary_rows = [f for b in result['bets'] for f in b['source']['facts']]
    used_hooks = {h for b in result['bets'] for h in b['hook_ids']}
    summary_rows += [h for h in context['hooks'] if h['id'] in used_hooks]
    summary_rows += rule_numbers(context)
    for key in ('summary_ru', 'needs_ru'):
        try:
            check_numbers(raw.get(key, ''), summary_rows)
        except ValueError:
            # Fail closed on the text, not on the bets: the reader sees that the numbers there are unverified.
            result.setdefault('warnings', []).append(f'{key}: numbers not found in CONTEXT; treat them as unverified')
            if key == 'summary_ru':
                result['summary_ru'] = '⚠ В резюме стратега есть числа, которых нет в данных, — не опирайтесь на них. ' + result['summary_ru']
    statics = [b for b in result['bets'] if b['media'] == 'static' and b['status'] in ('ready', 'needs_hook_approval')]
    total = sum(b['images'] for b in statics)
    own = sum(b['images'] for b in statics if b['kind'] == 'own')
    result['mix'] = dict(images=total, own=own, competitor=total-own, target_own=.7 * total, tolerance=1)
    if total and abs(own - .7 * total) > 1 + 1e-9:
        # 70/30 is Max's split of production effort over time (05.10), not a weekly stop: one failed competitor bet must not
        # freeze the ready own bets. The deviation is shown in the brief and the next week is asked to rebalance.
        result.setdefault('warnings', []).append(
            f'70/30: своих {own} из {total} картинок (цель ≈ {round(.7 * total, 1)}) — следующей неделе '
            + ('добавить свои статичные ставки' if own < .7 * total else 'добавить ставки по виннерам конкурентов'))
    return result


def _source_line(f):
    """One readable line per source for Max (the full JSON stays in bets.json)."""
    if f.get('kind') == 'own':
        cpa = f'${f["cpa"]:.2f}' if isinstance(f.get('cpa'), (int, float)) else '—'
        score = (f.get('cp_score') or {}).get('score')
        first = f.get('first_scene') or ''
        return (f"{f.get('name')} ({f.get('concept')}): {f.get('purchases')} покупок Meta, CPA {cpa}"
                + (f', оценка CP {score}' if score else '') + (f'; первые секунды: {first}' if first else '')
                + (f" — {f['view_url']}" if f.get('view_url') else ''))
    return (f"конкурент {f.get('brand')}: в топе страницы {f.get('days')} дн., место {f.get('rank')}; «{(f.get('text') or '')[:90]}»"
            + (f" ({f.get('ref_id')})" if f.get('ref_id') else ''))


def _value_label(value, vary, hooks):
    if vary == 'hook' and value in hooks:
        return f'{value} «{hooks[value]}»'
    return str(value)


def brief(doc, hooks=None):
    hooks = hooks or {}
    lines = [f"# Ставки {doc['week']}", '', doc['summary_ru'], '', 'Это гипотезы. Recommended не заменяет вердикт человека.']
    for w in doc.get('warnings') or []:
        lines.append('⚠ ' + w)
    for b in doc['bets']:
        lines += ['', f"## {b['id']} — {b['status']}", b['hypothesis_ru'],
                  'Основание: ' + b['source']['numbers']]
        lines += ['Источник: ' + _source_line(f) for f in b['source']['facts']]
        lines += ['Сохраняем: ' + ', '.join(b['keep']),
                  'Меняем только ' + b['vary'] + ':'] + ['  — ' + _value_label(v, b['vary'], hooks) for v in b['values']]
        lines += ['Win: ' + b['win'] + '; kill: ' + b['kill'], 'При win: ' + b['next_if_win_ru'], 'При проигрыше: ' + b['next_if_lose_ru']]
        if b.get('reason'):
            lines.append(b['reason'])
    for b in doc['rejected']:
        lines += ['', f"Отклонена {b['id']}: {b['reason']}"]
    return '\n'.join(lines) + '\n'


def week(state, out, n=5, dry=False, root=HERE, runner=codex_json):
    if not 1 <= n <= 20:
        raise ValueError('n must be 1..20')
    context = build_context(state, root, n)
    folder = Path(state) / 'cp/weeks' / context['week']
    with state_lock(Path(state) / 'cp/week-operation'):
        if (folder / 'bets.json').exists() and not dry:
            raise ValueError('week already saved; use --dry to inspect a new proposal without overwriting history')
        attachments = []
        for row in context['own'][:4] + context['competitors'][:2]:
            rid = row.get('ref_id')
            if rid and rid not in context['attached_refs']:
                attachments.append(R.checked_path(R.record(rid, root), root))
                context['attached_refs'].append(rid)
        if len(compact(context).encode('utf-8')) > 40000:
            raise ValueError('context exceeds 40 KB')
        prompt = (Path(root) / 'presets/cp_strategist.md').read_text(encoding='utf-8') + '\nCONTEXT\n' + compact(context)
        prompt += '\nJSON_SCHEMA\n' + compact(read_json(Path(root) / 'presets/cp_bet.schema.json'))
        raw = runner(prompt, attachments, state, model=config(root)['strategist_model'], effort=config(root).get('strategist_effort'))
        doc = validate_week(raw, context, state, out, root)
        if not dry:
            save_week(folder, doc, context, root)
        return doc


def save_week(folder, doc, context, root):
    """Prepare everything before publishing a week; recover interrupted commits."""
    import tempfile
    from cp_commands import stage_draft
    presets = Path(root) / 'presets'
    with state_lock(presets):
        journal = presets / 'cp-week-transaction.json'
        pending = read_json(journal)
        if pending:
            committed = read_json(Path(pending['folder']) / 'bets.json', {})
            if committed.get('transaction_id') != pending['id']:
                write_json(presets / 'hooks.json', pending['hooks'])
            journal.unlink()
        bank = read_json(presets / 'hooks.json')
        before = copy.deepcopy(bank)
        for b in doc['bets']:
            mapping = {h['text']: stage_draft(bank, h['text'].strip(), h['angle'], b['id'])['id'] for h in b['draft_hooks']}
            b['draft_hook_ids'] = list(mapping.values())
            if b['vary'] == 'hook':
                b['values'] = [mapping.get(v, v) for v in b['values']]
                b['hook_ids'] = list(dict.fromkeys(b['hook_ids'] + b['values']))
            b['signature'] = signature_of(b)
        import uuid
        doc['transaction_id'] = uuid.uuid4().hex
        folder.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.week-', dir=folder.parent) as tmp:
            stage = Path(tmp)
            write_json(stage / 'context.json', context)
            write_json(stage / 'bets.json', doc)
            (stage / 'brief.md').write_text(brief(doc, {h['id']: h['text'] for h in context.get('hooks', [])}), encoding='utf-8')
            write_json(journal, dict(id=doc['transaction_id'], folder=str(folder.resolve()), hooks=before))
            try:
                write_json(presets / 'hooks.json', bank)
                stage.rename(folder)
            except BaseException:
                write_json(presets / 'hooks.json', before)
                journal.unlink()
                raise
            journal.unlink()


def load_week(state, value=None):
    path = Path(state) / 'cp/weeks' / week_id(value) / 'bets.json'
    doc = read_json(path)
    if doc is None:
        raise ValueError('week not found: ' + str(path))
    return path, doc


def produce(state, out, value=None, bet_id=None, all_bets=False, limit=None, root=HERE, meaning_gate=None):
    if bool(bet_id) == bool(all_bets):
        raise ValueError('choose --bet ID or --all')
    if limit is not None and limit < 1:
        raise ValueError('limit must be positive')
    with state_lock(Path(state) / 'cp/produce-operation'):
        path, doc = load_week(state, value)
        selected = [b for b in doc['bets'] if all_bets or b['id'] == bet_id]
        if not selected:
            raise ValueError('bet not found')
        reports = []
        for bet in selected:
            if bet['status'] == 'needs_hook_approval':
                bank = {h['id']: h for h in load_presets(Path(root) / 'presets')['hooks']}
                if all(bank.get(h, {}).get('use') for h in bet.get('draft_hook_ids', [])) and bet.get('draft_hook_ids'):
                    if bet['media'] == 'static':
                        plan_bet(bet, Path(state), Path(out), root, write=False)
                        bet['status'] = 'ready'
                    else:
                        bet['status'] = 'plan_only'
                    write_json(path, doc)
            if bet['media'] != 'static':
                result = video_plan(bet, state, out, root) if bet['status'] == 'plan_only' else dict(status=bet['status'], reason=bet.get('reason'))
                bet['video_plan'] = result
                write_json(path, doc)
                reports.append(dict(id=bet['id'], **result))
                continue
            if bet['status'] != 'ready' or not doc.get('production_ready'):
                reports.append(dict(id=bet['id'], status=bet['status'], reason=bet.get('reason')))
                continue
            if not bet.get('runs'):
                planned = plan_bet(bet, Path(state), Path(out), root, write=True)
                batch = planned['batch']
                if not batch:
                    raise ValueError('CP pack did not produce a batch')
                bdir = Path(out) / batch['batch_id']
                batch['cp'] = dict(week=doc['week'], bet_id=bet['id'])
                write_json(bdir / 'batch.json', batch)
                base_ref = batch.get('pack', {}).get('base_ref')
                ids = [it['id'] for it in batch['items']]
                bet['runs'] = [dict(batch=str(bdir.resolve()), item_ids=ids, items_sha256=digest(batch['items']),
                                   base_ref=base_ref, base_batch=batch.get('pack', {}).get('base_batch'))]
                write_json(path, doc)  # bind before any submission
            run = bet['runs'][0]
            bdir = Path(run['batch'])
            if meaning_gate is not None:
                meaning_gate(bdir)  # Max 06.11.2026: без карточки смысла со ссылками на досье креатив не генерируется
            from executors.chatgpt_codex import submit_batch
            result = submit_batch(bdir, state, quota='cp', max_images=limit)
            reports.append(dict(id=bet['id'], **result))
            import jobs
            import outputs
            import textcheck
            args = argparse.Namespace(batch=str(bdir), state=str(state), out=str(out), results=None, no_download=True,
                                      force=bool(result.get('submitted')))
            if jobs.cmd_results(args) or outputs.cmd_ingest(args) or textcheck.cmd_textcheck(args):
                raise ValueError('results/ingest/textcheck failed; inspect batch before continuing')
            if result.get('status') == 'sandbox_locked':
                break
            if config(root)['critic']:
                from cp_critic import critic
                critic(bdir, state, root)
            if result.get('unknown') or result.get('rejected') or result.get('refused'):
                break
        return reports


def video_plan(bet, state, out, root=HERE):
    if bet['media'] == 'video_edit':
        return dict(status='plan_only', edit='Заменить только плашку заголовка', hooks=bet['hook_ids'],
                    sources=bet['source']['facts'], keep=bet['keep'], price=None,
                    reason='Монтаж и оценка его стоимости — CP вручную; автоматического исполнения нет')
    if not bet.get('recipe'):
        return dict(status='plan_only', price=None, reason='Нужен recipe из vif.py recipes list для точной цены',
                    command='python vif.py plan --request <request.json> --dry')
    if bet['vary'] not in ('hook', 'persona'):
        return dict(status='plan_refused', price=None, reason='VIF поддерживает точные значения ставки по hook/persona; другая ось требует отдельного плана CP')
    hooks = {h['id']: h for h in load_presets(Path(root) / 'presets')['hooks']}
    if not bet['hook_ids'] or any(not hooks.get(h, {}).get('use') for h in bet['hook_ids']):
        raise ValueError('video plan needs approved bank hooks')
    angle = hooks[bet['hook_ids'][0]]['angle']
    specs = []
    for value in bet['values']:
        spec = dict(media='video', count=1, recipe=bet['recipe'], ratio=bet['ratio'], angle=angle,
                    hook_ids=[value if bet['vary'] == 'hook' else bet['hook_ids'][0]], variation_axes=['hook'],
                    reference_ids=bet['source']['refs'])
        if bet['vary'] == 'persona':
            spec['persona'] = value
        specs.append(spec)
    request = dict(title=bet['hypothesis_ru'], outputs=specs, notes='CP dry quote only; money requires go Max', disclosure='omit')
    folder = Path(state) / 'cp/video-plans' / (bet['id'] + '-' + digest(request)[:12])
    saved = read_json(folder / 'quote.json')
    if saved:
        return saved
    write_json(folder / 'request.json', request)
    # The existing VIF CLI owns both validation and price. --dry cannot submit.
    import subprocess
    video_out = Path(out) / 'cp-video' / folder.name
    result = subprocess.run([sys.executable, '-B', str(HERE / 'vif.py'), 'plan', '--request', str(folder / 'request.json'), '--dry',
                             '--out', str(video_out), '--state', str(Path(state) / 'cp-video'), '--research', 'none'],
                            stdin=subprocess.DEVNULL, capture_output=True, encoding='utf-8', timeout=60)
    plans = sorted(video_out.rglob('plan.json')) if result.returncode == 0 else []
    plan = read_json(plans[-1], {}) if plans else {}
    answer = dict(status='plan_only' if result.returncode == 0 else 'plan_refused', quote=result.stdout,
                  price=plan.get('totals', {}).get('est_credits'), price_type='estimate_credits; no spending authorized',
                  plan=str(plans[-1]) if plans else None, reason=result.stderr, code=result.returncode)
    write_json(folder / 'quote.json', answer)
    return answer


def close(state, value=None, root=HERE):
    import learn
    path, doc = load_week(state, value)
    snap = learn.load_latest(Path(state))
    if not snap:
        raise ValueError('learn snapshot missing; run learn sync first')
    analysis = learn.analyze(snap, Path(root) / 'presets', Path(state))
    crit = load_presets(Path(root) / 'presets')['criteria']
    # Exact exported names are the evidence boundary, not all planned AIF IDs.
    results = {}
    for bet in doc['bets']:
        names = set()
        since = {}
        base_excluded = False
        for run in bet.get('runs', []):
            bdir = Path(run['batch'])
            base_excluded |= bool(run.get('base_ref'))
            ids = set(run['item_ids']) - {run.get('base_ref')}
            for manifest in (bdir / 'export').glob('manifest.json'):
                data = read_json(manifest, {})
                rows = data.get('items', data.get('files', []))
                for r in rows:
                    ident = learn.factory_id_of(r.get('id') or r.get('file') or r.get('name'))
                    if ident in ids:
                        name = learn.norm_name(r.get('file') or r.get('name') or ident)
                        names.add(name)
                        exported = str(data.get('exported_at') or '')[:10]
                        # Undated legacy exports cannot prove the measurement window.
                        if re.fullmatch(r'\d{4}-\d{2}-\d{2}', exported):
                            since[name] = min(since.get(name, exported), exported)
            # Existing export creates a directory of files; exact byte-checked
            # export names are also available without interpreting its CSV.
            for f in (bdir / 'export').glob('AIF_*.png'):
                if f.stem in ids:
                    names.add(learn.norm_name(f.name))
        raw_matches = [a for a in snap.get('ads', []) if learn.norm_name(a.get('name')) in names]
        scoped, unscoped = [], []
        for a in raw_matches:
            start = since.get(learn.norm_name(a.get('name')))
            first, last = a.get('first_day'), a.get('last_day')
            if start and last and last < start:
                continue
            if not start or not first or first < start:
                unscoped.append(a)
            else:
                scoped.append(a)
        # Lifetime aggregates crossing export cannot be split honestly. Wait for
        # a scoped snapshot instead of counting old spend or guessing a delta.
        sliced = learn.analyze(dict(snap, ads=scoped), Path(root) / 'presets', Path(state))
        matched = sliced['files']
        raw_matches = scoped + unscoped
        unknown_spend = any(a.get('spend') is None for a in raw_matches)
        unknown_purchases = any(a.get('purchases') is None for a in raw_matches)
        incomplete_metrics = unknown_spend or unknown_purchases or bool(unscoped)
        spend = sum(f['spend'] for f in matched) if matched else None
        purchases = sum(f['purchases'] for f in matched) if matched else None
        if unknown_spend or unscoped:
            spend = None
        if unknown_purchases or unscoped:
            purchases = None
        cpa = spend / purchases if purchases and spend is not None else None
        outcome = ('идёт' if incomplete_metrics else 'не запущено' if not matched else 'win' if purchases >= crit['winner']['min_purchases'] and cpa <= crit['winner']['max_cpa']
                   else 'kill' if purchases == 0 and spend >= crit['loser']['min_spend_no_purchase'] or
                                  purchases > 0 and cpa > crit['loser']['max_cpa_with_purchases'] else 'идёт')
        if analysis['stale'] or not analysis['completeness']['check'].get('ok', False):
            outcome = 'идёт' if matched or incomplete_metrics else 'не запущено'
        results[doc['week'] + '/' + bet['id']] = dict(week=doc['week'], id=bet['id'], outcome=outcome, spend=spend,
            purchases=purchases, cpa=cpa, files=[f['name'] for f in matched],
            next='Обновить learn: неполные цифры расхода/покупок' if incomplete_metrics else bet['next_if_win_ru'] if outcome == 'win' else bet['next_if_lose_ru'] if outcome == 'kill' else 'Продолжить наблюдение' if matched else 'Передать на ручной вердикт и запуск',
            snapshot_sha256=analysis['snapshot_sha256'], date=analysis['date'], stale=analysis['stale'], completeness=analysis['completeness'])
        results[doc['week'] + '/' + bet['id']]['incomplete_metrics'] = incomplete_metrics
        results[doc['week'] + '/' + bet['id']].update(
            export_dates=since, unscoped_ads=[a.get('id') for a in unscoped],
            scope_note='Только файлы ставки с даты экспорта; база не учтена' if base_excluded else 'Только файлы ставки с даты экспорта')
    with state_lock(Path(state) / 'cp'):
        data = read_json(Path(state) / 'cp/outcomes.json', {'bets': {}})
        data['bets'].update(results)
        data['updated_at'] = now_iso()
        write_json(Path(state) / 'cp/outcomes.json', data)
    return results


def gallery(state, value=None, root=HERE):
    path, doc = load_week(state, value)
    registry = load_registry(Path(state))['items']
    esc = lambda s: html.escape(str(s))
    parts = ['<!doctype html><meta charset="utf-8"><title>Ставки CP</title><style>body{font:17px system-ui;margin:2rem;background:#f5f5f5}section{background:white;padding:1rem;margin:1rem 0}img{max-width:240px;max-height:420px}article{display:inline-block;vertical-align:top;width:270px;padding:1rem}pre{white-space:pre-wrap}button{padding:.7rem}</style>',
             '<h1>Ставки ' + esc(doc['week']) + '</h1><p>' + esc(doc['summary_ru']) + '</p>',
             '<p>Recommended — рекомендация, одобряет человек. Галерея ничего не отправляет.</p>']
    for bet in doc['bets']:
        parts += ['<section><h2>' + esc(bet['id']) + '</h2><p>' + esc(bet['hypothesis_ru']) + '</p><pre>' + esc(bet['source']['numbers']) + '</pre>']
        for rid in bet['source']['refs']:
            try:
                file = R.checked_path(R.record(rid, root), root)
                parts.append(f'<figure><img src="{esc(file.as_uri())}"><figcaption>{esc(rid)}</figcaption></figure>')
            except (ValueError, OSError) as exc:
                parts.append('<p>' + esc(exc) + '</p>')
        for run in bet.get('runs', []):
            bdir = Path(run['batch'])
            rows = [registry.get(i, {'id': i}) for i in run['item_ids']]
            rows.sort(key=lambda r: -(r.get('critic') or {}).get('rank_score', 0))
            for rec in rows:
                image_dir = bdir
                if rec['id'] == run.get('base_ref') and run.get('base_batch'):
                    image_dir = bdir.parent / run['base_batch']
                file = (image_dir / (rec.get('local_path') or ('img/' + rec['id'] + '.png'))).resolve()
                if not image_dir.resolve().is_relative_to(bdir.parent.resolve()) or not file.is_relative_to(image_dir.resolve()):
                    continue
                parts += ['<article><h3>' + esc(rec['id']) + '</h3>', f'<img src="{esc(file.as_uri())}">' if file.exists() else '<p>Ещё не создано</p>',
                          '<pre>' + esc(compact({'critic': rec.get('critic'), 'OCR': rec.get('text_check')})) + '</pre>']
                for verdict in ('approve', 'reject', 'rework'):
                    cmd = f'python factory.py verdict --batch "{image_dir}" --id {rec["id"]} --v {verdict} --reviewer max'
                    parts.append('<button type="button" title="Скопировать команду; выполнить вручную" '
                                 'onclick="navigator.clipboard.writeText(this.nextElementSibling.textContent)">verdict ' + verdict + '</button><pre>' + esc(cmd) + '</pre>')
                parts.append('</article>')
        parts.append('</section>')
    target = path.parent / 'gallery.html'
    target.write_text('\n'.join(parts), encoding='utf-8')
    return str(target)


def register(sp):
    p = sp.add_parser('cp', help='Creative Producer: library, evidence, bets and quota production')
    sub = p.add_subparsers(dest='cp_action', required=True)
    lib = sub.add_parser('library', help='read-only sources, local reference library')
    actions = lib.add_subparsers(dest='library_action', required=True)
    s = actions.add_parser('import-competitors', help='offline import from existing refs.json')
    s.add_argument('--dir', default=str(HERE.parent / 'outputs/competitor-static-refs-2026-10-04'), help='read-only source directory')
    s = actions.add_parser('sync-own', help='download own Drive previews (network read only)')
    s.add_argument('--min-purchases', type=int, default=2, help='minimum Meta purchases per file')
    s.add_argument('--top', type=int, default=30, help='maximum files, ranked by spend among eligible files')
    s = actions.add_parser('sync-competitors', help='download current monitor winner/rising previews')
    s.add_argument('--days', type=int, default=30, help='maximum age of monitor snapshot in days')
    s = actions.add_parser('list', help='show reference IDs, origins and evidence')
    group = s.add_mutually_exclusive_group()
    group.add_argument('--own', action='store_true', help='only own sources')
    group.add_argument('--competitor', action='store_true', help='only competitor sources')
    s.add_argument('--json', action='store_true', help='structured JSON')
    for s in actions.choices.values():
        s.add_argument('--state', default=str(HERE / 'state'), help='factory state directory')
        s.set_defaults(fn=cmd_cp)
    for name in ('context', 'week', 'produce', 'critic', 'gallery', 'close'):
        s = sub.add_parser(name, help={'context': 'bounded evidence JSON', 'week': 'propose and validate weekly bets', 'produce': 'generate static bets within agent quota', 'critic': 'vision checks; never human approval', 'gallery': 'write local weekly HTML', 'close': 'join exported names to Meta outcomes'}[name])
        s.add_argument('--state', default=str(HERE / 'state'), help='factory state directory')
        s.add_argument('--out', default=str(HERE / 'out'), help='static batch output directory')
        if name == 'context':
            s.add_argument('--json', action='store_true', help='structured context JSON (<=40 KB)')
        if name == 'week':
            s.add_argument('--n', type=int, default=5, help='requested number of bets')
            s.add_argument('--dry', action='store_true', help='call strategist and validate without saving bets or drafts')
        if name in ('produce', 'gallery', 'close'):
            s.add_argument('--week', help='ISO week YYYY-Www (default current week)')
        if name == 'produce':
            g = s.add_mutually_exclusive_group(required=True)
            g.add_argument('--bet', help='one saved bet ID')
            g.add_argument('--all', action='store_true', help='all executable bets in this week')
            s.add_argument('--limit', type=int, help='maximum NEW images per bet this call (e.g. 1 for rehearsal)')
            s.add_argument('--meaning', default='', help='карточка смысла со ссылками на досье для этих ставок (factory.py meaning check)')
            s.add_argument('--no-meaning', default='', help='осознанный обход проверки смысла: причина пишется в meaning.json партии')
            s.add_argument('--geo', default='', help='страна аудитории, например US или AU,CA,GB: обещание удаления только для US')
        if name == 'critic':
            s.add_argument('--batch', required=True, help='batch directory with generated images')
        s.set_defaults(fn=cmd_cp)


def cmd_cp(a):
    try:
        state, out = Path(a.state), Path(getattr(a, 'out', HERE / 'out'))
        if a.cp_action == 'library':
            if a.library_action == 'import-competitors':
                result = L.import_competitors(a.dir)
            elif a.library_action == 'sync-own':
                result = L.sync_own(state, a.min_purchases, a.top)
            elif a.library_action == 'sync-competitors':
                result = L.sync_competitors(a.days)
            else:
                result = L.library(kind='own' if a.own else 'competitor' if a.competitor else None)
        elif a.cp_action == 'context':
            result = build_context(state)
        elif a.cp_action == 'week':
            result = week(state, out, a.n, a.dry)
        elif a.cp_action == 'produce':
            import meaning as MEANING
            result = produce(state, out, a.week, a.bet, a.all, a.limit,
                             meaning_gate=lambda bdir: MEANING.send_gate(bdir, a.meaning, a.no_meaning, geo=a.geo))
        elif a.cp_action == 'critic':
            from cp_critic import critic
            result = critic(Path(a.batch), state)
        elif a.cp_action == 'gallery':
            result = gallery(state, a.week)
        else:
            result = close(state, a.week)
        print(compact(result) if getattr(a, 'json', False) else json.dumps(result, ensure_ascii=False, indent=1))
        if isinstance(result, list) and any(isinstance(r, dict) and (r.get('unknown') or r.get('refused') or
                            r.get('rejected') or r.get('status') == 'sandbox_locked') for r in result):
            return 4
        return 4 if isinstance(result, dict) and result.get('errors') else 0
    except SandboxLocked as exc:
        print(compact(dict(status='sandbox_locked', reason=str(exc))))
        return 4
    except (OSError, ValueError, TypeError, KeyError, TimeoutError, SystemExit) as exc:
        print(str(exc), file=sys.stderr)
        return 3
