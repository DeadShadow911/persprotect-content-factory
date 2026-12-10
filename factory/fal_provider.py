"""Offline fal adapter. No HTTP implementation; transport must be explicitly supplied.

USD reservations/attempts are separate from Higgsfield credits. Every attempted
index is durable before transport; unknown outcomes permanently hold their amount.
"""
from copy import deepcopy
from decimal import Decimal, InvalidOperation
import json
import os
from pathlib import Path
import sys
import uuid
from core import read_json, write_json, state_lock, now_iso, unattended
import provider_request as G

HERE = Path(__file__).resolve().parent


def config():
    return read_json(HERE/'presets/fal.json')


def load_key():
    # No environment-token, CLI-token or repository-config fallback.
    profile = os.environ.get('USERPROFILE')
    if not profile:
        raise ValueError('provider_key_required')
    try:
        row = read_json(Path(profile)/'.nexpanse/fal.json')
        key = row.get('api_key') if isinstance(row, dict) else None
    except (ValueError, OSError):
        raise ValueError('provider_key_required') from None
    if not isinstance(key, str) or not key.strip():
        raise ValueError('provider_key_required')
    return key.strip()


def money(value):
    if isinstance(value, bool) or value is None:
        raise ValueError('positive finite USD amount required')
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        raise ValueError('positive finite USD amount required') from None
    if not amount.is_finite() or amount <= 0 or amount.as_tuple().exponent < -6:
        raise ValueError('positive finite USD amount required (at most 6 decimal places)')
    return amount


def argv(payload):
    return [part for key, value in payload.items() for part in
            ('--'+key, json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value)]


def binding(batch):
    return G.digest({k:v for k,v in batch.items() if k not in ('plan_sha256', 'path')})


def plan(spec, out, sweep=False):
    if set(spec)-{'model','prompt','params','copy','textless','request_reviews'}:
        raise ValueError('unknown fal request fields; these text-only models accept no media/identity references')
    cfg = config(); name = spec.get('model')
    if name not in cfg['models'] or sweep and name != 'kling':
        raise ValueError('fal model/cfg sweep unavailable')
    model = cfg['models'][name]
    prompt = spec.get('prompt')
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError('explicit fal prompt required')
    if not spec.get('copy') and spec.get('textless') is not True:
        raise ValueError('fal requires bank copy or explicit textless mode')
    params = dict(model['defaults'], **spec.get('params', {}))
    if name == 'kling' and type(params.get('duration')) is int:
        params['duration'] = str(params['duration'])
    schema = dict(job_type='fal:'+name, params=model['params'])
    steps = list(cfg['cfg_sweep'].items()) if sweep else [('single', params.get('cfg_scale'))]
    reviews = spec.get('request_reviews') or [None]*len(steps)
    if len(reviews) != len(steps):
        raise ValueError('one exact request review per plan position required')
    bid = 'FAL-'+uuid.uuid4().hex[:12]; bdir = Path(out)/bid
    items = []
    from copy_bank import allowed_copy
    from hero_staging import require_clean
    from lint import lint_item
    from prompt_builder import load_presets, check_guardrails
    p = load_presets()
    for index, (level, scale) in enumerate(steps):
        values = deepcopy(params)
        if sweep: values['cfg_scale'] = scale
        payload = dict(prompt=prompt, **values)
        G.decode(argv(payload), schema)
        item = dict(index=index, id=bid+'-'+str(index), model='fal:'+name, kind=model['kind'],
                    prompt=prompt, params=values, copy=spec.get('copy') or {}, textless=spec.get('textless', False),
                    media={}, bound_media=[], lesson_adapter=True, request_review=reviews[index], cfg_level=level)
        allowed_copy(item); require_clean(item['copy'])
        check_guardrails(item['copy'], item['copy'].get('hook', ''), p['guardrails'],
                         [s for a in p['angles'].values() for s in a.get('proof_points', [])], False)
        if any(r['level'] == 'block' for r in lint_item(item['copy'], {}, p['guardrails'])):
            raise ValueError('fal bank copy blocked by lint')
        item['request_plan_sha256'] = G.plan_hash(item)
        if item['request_review']:
            G.check_text(item['model'], payload, item)
        items.append(item)
    price = model.get('price_usd')
    total = float(money(price)*len(items)) if price is not None else None
    result = dict(batch_id=bid, request_id=bid, kind='fal_plan', provider='fal.ai', model=name,
                  endpoint=model['endpoint'], schema=schema, config_sha256=G.digest(cfg), items=items,
                  created=now_iso(), total_usd=total, unit_usd=price, currency='USD',
                  planning_status='priced' if price is not None else 'quote_required',
                  execution_blocker='provider_key_required', requires_amount_consent=True,
                  live_verified=False, automatic_spend=False)
    result['plan_sha256'] = binding(result)
    write_json(bdir/'batch.json', result)
    write_json(bdir/'request-preview.json', [G.review_document(i, dict(prompt=i['prompt'], **i['params'])) for i in items])
    return dict(result, path=str(bdir/'batch.json'))


def checked_batch(bdir):
    batch = read_json(Path(bdir)/'batch.json')
    if not isinstance(batch, dict) or batch.get('provider') != 'fal.ai' or binding(batch) != batch.get('plan_sha256'):
        raise ValueError('fal frozen plan changed; re-plan and review')
    cfg = config(); model = cfg['models'][batch['model']]
    if (batch['config_sha256'] != G.digest(cfg) or batch['endpoint'] != model['endpoint']
            or batch['schema'] != dict(job_type='fal:'+batch['model'], params=model['params'])):
        raise ValueError('fal schema/price configuration changed; re-plan and reconfirm')
    return batch


def status(bdir):
    batch = checked_batch(bdir)
    row = read_json(Path(bdir)/'fal-attempts.json', dict(batch_id=batch['batch_id'], attempts=[]))
    if not isinstance(row, dict) or row.get('batch_id') != batch['batch_id'] or not isinstance(row.get('attempts'), list):
        raise ValueError('invalid fal attempt journal')
    indexes = [r['index'] for r in row['attempts']]
    if len(indexes) != len(set(indexes)) or any(i not in range(len(batch['items'])) for i in indexes):
        raise ValueError('invalid fal attempt indexes')
    return row


def submit(bdir, state, confirm_usd, evidence, transport=None):
    bdir = Path(bdir)
    with state_lock(bdir):
        batch = checked_batch(bdir)
        if batch['total_usd'] is None:
            raise ValueError('quote_required: configure a verified USD price before planning')
        if unattended() or not isinstance(evidence, str) or not evidence.strip() or money(confirm_usd) != money(batch['total_usd']):
            raise ValueError('explicit human consent to this plan and exact USD amount required')
        if transport is None:
            raise ValueError('provider transport unavailable; offline adapter only')
        journal = status(bdir)
        attempted = {r['index'] for r in journal['attempts']}
        pending = [i for i in batch['items'] if i['index'] not in attempted]
        result = dict(submitted=[], unknown=[], held_usd=0)
        # Preflight every position before any reservation or transport.
        hashes = {}
        for item in pending:
            payload = dict(prompt=item['prompt'], **item['params'])
            hashes[item['index']] = G.validate(item['model'], argv(payload), batch['schema'], batch, item, bdir)
        key = load_key() if pending else None
        for item in pending:
            # Re-read before each attempt; transport callbacks cannot change the next request.
            if checked_batch(bdir) != batch:
                raise ValueError('fal plan changed before send')
            payload = dict(prompt=item['prompt'], **item['params'])
            G.validate(item['model'], argv(payload), batch['schema'], batch, item, bdir, expected=hashes[item['index']])
            attempt = dict(index=item['index'], request_sha256=hashes[item['index']], amount_usd=batch['unit_usd'],
                           status='submitting', at=now_iso(), approval=dict(amount_usd=confirm_usd, evidence=evidence))
            journal['attempts'].append(attempt)
            write_json(bdir/'fal-attempts.json', journal)  # durable USD hold BEFORE transport
            try:
                answer = G.start_fal(transport, endpoint=batch['endpoint'], payload=payload, key=key,
                                     schema=batch['schema'], batch=batch, item=item, bdir=bdir, expected=hashes[item['index']])
                if not isinstance(answer, dict) or not isinstance(answer.get('request_id'), str) or not answer['request_id'].strip():
                    raise ValueError('unknown provider response')
                attempt.update(status='submitted', request_id=answer['request_id'])
                result['submitted'].append(item['index'])
            except Exception:
                # Never log a transport exception: it could contain the credential.
                attempt['status'] = 'unknown'; result['unknown'].append(item['index'])
            write_json(bdir/'fal-attempts.json', journal)
        result['held_usd'] = float(sum((money(r['amount_usd']) for r in journal['attempts']), Decimal(0)))
        return result


def cmd(a):
    try:
        if a.cmd == 'cfg': result = plan(read_json(Path(a.file)), a.out, sweep=True)
        elif a.action == 'models': result = config()
        elif a.action == 'plan': result = plan(read_json(Path(a.file)), a.out)
        elif a.action == 'status': result = status(a.batch)
        else: result = submit(a.batch, a.state, a.confirm_usd, a.evidence)
        print(json.dumps(result, ensure_ascii=False, indent=2)); return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(str(exc), file=sys.stderr); return 3


def register(sp, common):
    p = sp.add_parser('fal', help='offline fal.ai schemas, plans and USD attempt status')
    sub = p.add_subparsers(dest='action', required=True)
    for name in ('models', 'plan', 'status', 'submit'):
        p = sub.add_parser(name, help='offline fal '+name); common(p); p.set_defaults(fn=cmd)
        if name == 'plan': p.add_argument('--file', required=True, help='local request JSON with model, prompt, params and exact reviews')
        if name in ('status', 'submit'): p.add_argument('--batch', required=True, help='fal plan directory')
        if name == 'submit':
            p.add_argument('--confirm-usd', required=True, help='exact USD total; only after explicit human consent')
            p.add_argument('--evidence', required=True, help='human amount approval; live transport is not installed')
    p = sp.add_parser('cfg', help='Kling guidance comparison without generation')
    sub = p.add_subparsers(dest='action', required=True)
    p = sub.add_parser('sweep', help='three plan positions: low, mid, high; same prompt')
    common(p); p.set_defaults(fn=cmd)
    p.add_argument('--file', required=True, help='local Kling request JSON')
