"""Generator style presets (lesson 1, L1.24): captured Higgsfield preset schemas and the live-verified Canvas transport.

Facts: `HIGGSFIELD-FACTS-execute_preset-2026-10-08.json` (input schema) and
`HIGGSFIELD-FACTS-execute_preset-live-2026-10-09.json` (live run approved by Max: 8 credits charged,
credits = (end - start) * target_fps * perFrameByResolution[resolution]; execute_preset -> job_ids,
jobs_wait -> result_url, download -> sha256). Planning quotes by that formula; `submit` registers a durable
attempt before any transport and refuses a repeat while an outcome is unknown; the result is fetched, probed,
hashed and judged by a human separately. Nothing here calls the network by itself: the MCP call is made by
Claude (or a transport passed in tests) with the exact request written to `mcp-request.json`.
"""
from pathlib import Path
from copy import deepcopy
import json
import math
import re
import sys
from core import read_json, write_json, state_lock, now_iso, unattended
from lesson_models import sha, digest
HERE = Path(__file__).resolve().parent
CATALOG = HERE / 'presets/higgsfield-presets-2026-10-08.json'
CANVAS = HERE / 'HIGGSFIELD-FACTS-execute_preset-2026-10-08.json'
LIVE = HERE / 'HIGGSFIELD-FACTS-execute_preset-live-2026-10-09.json'
AGENT = re.compile(r'claude|codex|agent|assistant|hermes|бот|агент', re.I)
UNCAPTURED = ['image_generator_preset_schema']


def catalog():
    result = read_json(CATALOG); captured = read_json(CANVAS)
    for row in result['items']:
        row['schema_status'] = 'captured' if row['id'] == captured['preset']['id'] else 'needs_schema_snapshot'
    result['execution_schema'] = ('Canvas source_video/config captured; quote formula and job/result transport verified live 09.10.2026. '
                                  'Other IDs need their own schema snapshot (get_preset_instructions) before planning.')
    return result


def live_facts():
    live = read_json(LIVE)
    for key in ('preset', 'request', 'cost', 'job', 'result'):
        if key not in live:
            raise ValueError('live transport facts incomplete: ' + key)
    return live


def per_frame(captured, resolution):
    pricing = captured['execution']['pricing']['x-frame-rate-pricing']
    value = pricing['perFrameByResolution'].get(resolution)
    if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
        raise ValueError('no verified per-frame price for resolution ' + str(resolution))
    return value


def quote(captured, config, live=None):
    """Credits by the live-verified formula; the schema must still reproduce the charged live run."""
    live = live or live_facts()
    if live['preset']['id'] != captured['preset']['id']:
        raise ValueError('live facts belong to another preset')
    lc = live['request']['config']
    expected = (lc['end_seconds'] - lc['start_seconds']) * lc['target_fps'] * per_frame(captured, lc['resolution'])
    if abs(expected - live['cost']['charged_credits']) > 1e-9:
        raise ValueError('pricing schema no longer reproduces the charged live run; capture new facts before planning')
    credits = (config['end_seconds'] - config['start_seconds']) * config['target_fps'] * per_frame(captured, config['resolution'])
    if not math.isfinite(credits) or credits <= 0:
        raise ValueError('invalid quote')
    return credits


def validate_config(schema, values):
    if not isinstance(values, dict): raise ValueError('preset config must be an object')
    fields = schema['config']; allowed = set(fields) - {'x-time-range'}
    if set(values) - allowed: raise ValueError('unknown preset config field')
    result = deepcopy(values)
    for field in allowed:
        rule = fields[field]
        if 'REQUIRED' in rule and field not in result: raise ValueError('required preset config: ' + field)
        if field not in result:
            default = re.search(r'default ([^,)]+)', rule)
            if default: result[field] = default[1]
            continue
        value = result[field]
        if rule.startswith('number>=0'):
            ok = type(value) in (int, float) and math.isfinite(value) and value >= 0
        elif re.match(r'\d+\.\.\d+ integer', rule):
            lo, hi = map(int, re.match(r'(\d+)\.\.(\d+)', rule).groups()); ok = type(value) is int and lo <= value <= hi
        elif rule.startswith('color'):
            ok = isinstance(value, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', value) is not None
        elif '|' in rule:
            ok = isinstance(value, str) and value in rule.split(' ')[0].split('|')
        else: raise ValueError('unsupported captured config rule; need a schema adapter: ' + field)
        if not ok: raise ValueError('invalid preset config: ' + field)
    limits = re.search(r'\[(\d+),(\d+)\]', fields['x-time-range'])
    if not limits: raise ValueError('unknown captured time-range schema')
    lo, hi = map(int, limits.groups())
    if not lo <= result['end_seconds'] - result['start_seconds'] <= hi: raise ValueError('preset duration outside captured range')
    return result


def video_source(source):
    """Use a fetched job's existing SHA/probe/rights/journal, never an unbound UUID."""
    import hf_cli, jobs
    if not isinstance(source, dict) or set(source) != {'batch', 'index', 'review'}: raise ValueError('Canvas needs source batch/index and a hash-bound human video review; PNG is incompatible')
    bdir = Path(source['batch']).resolve(); batch, _ = hf_cli.load_gen_batch(bdir)
    index = source['index']
    if type(index) is not int or not 0 <= index < len(batch['items']): raise ValueError('invalid source index')
    item = batch['items'][index]
    if item.get('kind') != 'video': raise ValueError('Canvas requires source_video, not an image')
    journal = jobs.load_jobs(bdir, hf_cli._mini(batch)); record = read_json(bdir / 'media.json', {}).get(str(index))
    path = hf_cli.verify_source(bdir, item, record, journal)
    info = record['probe']; duration = info.get('duration')
    if not info.get('video') or type(duration) not in (int, float) or not math.isfinite(duration) or duration <= 0: raise ValueError('source requires a verified video probe/duration')
    if not hf_cli.UUID_RE.fullmatch(record['job_id']): raise ValueError('invalid video_job UUID')
    review = source['review']
    if not isinstance(review, dict) or review.get('video_sha256') != record['sha256'] or review.get('verdict') != 'approve' or review.get('full_video') is not True or not all(review.get(k) for k in ('reviewer', 'reviewed_at', 'evidence')): raise ValueError('current human approval of the source video is required')
    return dict(batch=str(bdir), index=index, path=str(path), sha256=record['sha256'], media_id=record['job_id'], media_type='video_job', duration=duration, review=deepcopy(review))


def request_hash(request, source_sha256, schema_sha256):
    return digest(dict(request=request, source_sha256=source_sha256, schema_sha256=schema_sha256))


def plan(spec, out, state):
    snapshot = catalog(); preset = next((p for p in snapshot['items'] if p['id'] == spec.get('preset_id')), None)
    if not preset: raise ValueError('unknown/deleted preset ID in dated snapshot')
    if spec.get('route') != 'execute_preset' or spec.get('model'): raise ValueError('preset compatibility with a generation model is not captured; only execute_preset route')
    captured = read_json(CANVAS)
    if preset['id'] != captured['preset']['id']: raise ValueError('needs_schema_snapshot: нужен снимок схемы для preset_id ' + preset['id'])
    if set(spec) - {'preset_id', 'route', 'source', 'config', 'slot_selections', 'slot_values', 'choice_values'}: raise ValueError('unknown preset request field; Canvas requires a video source')
    schema = captured['execution']['input_schema']
    for field in ('slot_selections', 'slot_values', 'choice_values'):
        if spec.get(field, {}) != schema[field]: raise ValueError('unknown preset ' + field)
    config = validate_config(schema, spec.get('config', {})); source = video_source(spec.get('source'))
    if config['end_seconds'] > source['duration']: raise ValueError('preset range exceeds source video duration')
    request = dict(preset_id=preset['id'], media={'source_video': [dict(id=source['media_id'], type=source['media_type'])]}, config=config,
                   slot_selections={}, slot_values={}, choice_values={})
    live = live_facts()
    credits = quote(captured, config, live)
    result = dict(operation='execute_preset', preset=preset, source=source, request=request, schema_snapshot=captured, schema_sha256=sha(CANVAS),
                  catalog_sha256=sha(CATALOG), live_facts_sha256=sha(LIVE), captured_at=snapshot['captured_at'], planning_status='priced', est_credits=credits,
                  requires_amount_consent=True, automatic_spend=False,
                  price_hint=dict(credits=credits, verified=True, formula=live['cost']['formula_verified'], note='verified against the live run of 09.10.2026'),
                  execution_blocker=None)
    result.update(quote_contract=dict(tool='pricing schema x-frame-rate-pricing', status='priced', transport_verified=True, source=LIVE.name,
                                      binding='exact request + source SHA + schema SHA; explicit amount consent equal to the quote before submit'),
                  result_contract=dict(chain=['job_id', 'file', 'sha256', 'human_verdict'], transport_verified=True, tools=[live['job']['wait_tool'], 'download'],
                                       result_url_pattern=live['job']['result_url_pattern'],
                                       approval='separate human verdict on the fetched file hash; never inherit source approval'),
                  uncaptured=list(UNCAPTURED),
                  uncaptured_note='Image-generator presets of the catalogue need their own schema snapshot; the planning/submit/fetch/review route is the same.')
    result['request_sha256'] = request_hash(request, source['sha256'], result['schema_sha256'])
    bdir = Path(out) / ('PRESET-' + result['request_sha256'][:12])
    write_json(bdir / 'preset-plan.json', result)
    result['plan_dir'] = str(bdir)
    return result


def load_plan(plan_dir):
    bdir = Path(plan_dir)
    saved = read_json(bdir / 'preset-plan.json', None)
    if not isinstance(saved, dict) or saved.get('operation') != 'execute_preset': raise ValueError('preset plan not found: ' + str(bdir / 'preset-plan.json'))
    if saved.get('schema_sha256') != sha(CANVAS) or saved.get('live_facts_sha256') != sha(LIVE): raise ValueError('schema/live facts changed since planning; re-plan')
    source = saved['source']
    current = video_source(dict(batch=source['batch'], index=source['index'], review=source['review']))
    if current['sha256'] != source['sha256'] or current['media_id'] != source['media_id']: raise ValueError('source video changed since planning; re-plan')
    if saved['request_sha256'] != request_hash(saved['request'], source['sha256'], saved['schema_sha256']): raise ValueError('plan request changed; re-plan')
    captured = read_json(CANVAS)
    if abs(quote(captured, saved['request']['config']) - saved['est_credits']) > 1e-9: raise ValueError('quote changed; re-plan')
    return bdir, saved


def batch_for(bdir, saved):
    import hf_cli
    live = live_facts()
    batch = dict(batch_id=bdir.name, kind='vif_gen', operation='execute_preset', created=now_iso(), est_credits=saved['est_credits'],
                 items=[dict(index=0, id=bdir.name, kind='video', model=live['job']['model'], operation='execute_preset', request=deepcopy(saved['request']),
                             input_sha256=saved['request_sha256'], est_credits=saved['est_credits'], source=deepcopy(saved['source']))])
    existing = read_json(bdir / 'batch.json', None)
    if existing is None:
        write_json(bdir / 'batch.json', batch)
    elif {k: v for k, v in existing.items() if k != 'created'} != {k: v for k, v in batch.items() if k != 'created'}:
        raise ValueError('existing preset batch differs from the plan')
    loaded, _ = hf_cli.load_gen_batch(bdir)
    return loaded


def submit(plan_dir, state, confirm_credits, evidence, transport=None):
    """Durable attempt before transport; exact amount consent; unknown outcome never resubmits."""
    import hf_cli, jobs
    if unattended(): raise ValueError('explicit human consent required; unattended refused')
    if not isinstance(evidence, str) or not evidence.strip(): raise ValueError('human consent evidence required')
    bdir, saved = load_plan(plan_dir)
    try:
        amount = float(confirm_credits)
    except (TypeError, ValueError):
        raise ValueError('confirm_credits must be the exact quoted amount') from None
    if not math.isfinite(amount) or abs(amount - saved['est_credits']) > 1e-9:
        raise ValueError(f"confirm_credits must equal the quote {saved['est_credits']:g}")
    with state_lock(bdir):
        batch = batch_for(bdir, saved)
        journal = jobs.load_jobs(bdir, hf_cli._mini(batch))
        evidence_map = jobs.evidence_map(hf_cli._mini(batch), {}, read_json(bdir / 'results.json', None))
        refused, attempt = jobs.register_attempt(journal, [0], evidence_map)
        if attempt is None:
            raise ValueError('attempt refused: ' + '; '.join(f'index {i}: {why}' for i, why in refused))
        jobs.save_jobs(bdir, journal, {0})
        approvals = read_json(bdir / 'preset-approvals.json', [])
        approvals.append(dict(attempt=attempt, credits=amount, evidence=evidence.strip(), at=now_iso()))
        write_json(bdir / 'preset-approvals.json', approvals)
        request = dict(tool='execute_preset', arguments=deepcopy(saved['request']), attempt=attempt,
                       then=f"jobs_wait on the returned job ids; python factory.py style-preset merge --plan {bdir} --file response.json --for-attempt {attempt}")
        write_json(bdir / 'mcp-request.json', dict(request, created=now_iso()))
    result = dict(plan_dir=str(bdir), batch_id=batch['batch_id'], attempt=attempt, credits=amount, request=request,
                  next=f"python factory.py style-preset merge --plan {bdir} --file response.json --for-attempt {attempt}")
    if transport is None:
        return result
    try:
        response = transport(request['arguments'])
    except Exception:  # noqa: BLE001 - a transport failure is an unknown outcome; never log a credential
        return dict(result, status='unknown', note='transport failed; the attempt stays open — inspect show_generations before any release')
    merged = merge_response(bdir, response, for_attempt=attempt)
    return dict(result, status='merged', merged=merged)


def normalize_payload(payload, journal, for_attempt=None):
    """Rows for index 0 only. A submission response may bind the first job to the open attempt; later responses may only
    describe the job already bound — a foreign UUID is reported, never adopted, and a URL is derived only for the bound job."""
    import hf_cli, jobs
    live = live_facts()
    submission = isinstance(payload, dict) and isinstance(payload.get('job_ids'), list) and 'jobs' not in payload
    if for_attempt is not None and not submission:
        raise ValueError('a submission response for an attempt must be the execute_preset answer {"job_ids": [...]}; a jobs_wait answer cannot bind a job')
    if submission and for_attempt is None:
        raise ValueError('an execute_preset answer binds a job only with --for-attempt of the open attempt')
    if submission:
        rows = [dict(index=0, job_id=j, status='queued') for j in payload['job_ids']]
    else:
        rows, _ = jobs.extract_rows(payload)
        rows = [deepcopy(r) for r in rows if isinstance(r, dict)]
    record = journal['jobs'].get('0') or {}
    bound = record.get('job_id')
    accepted, rejected = [], []
    for row in rows:
        row.setdefault('index', 0)
        row['job_id'] = row.get('job_id') or row.get('id')
        row.pop('id', None)
        status = str(row.get('status', '')).lower()
        row['status'] = hf_cli.STATUS_MAP.get(status, status)
        if row['index'] != 0:
            rejected.append(dict(row, why='this preset batch has one position')); continue
        if for_attempt is None and (not bound or row.get('job_id') != bound):
            rejected.append(dict(row, why='job is not the one bound to this plan; a jobs_wait response cannot adopt a foreign job')); continue
        if for_attempt is not None and bound and row.get('job_id') != bound:
            rejected.append(dict(row, why='attempt already bound to another job')); continue
        if row['status'] == 'completed' and not (row.get('url') or row.get('result_url')) and row.get('job_id') and row['job_id'] == (bound or row['job_id']):
            row['url'] = live['job']['result_url_pattern'].replace('<job_id>', row['job_id'])
            row['url_source'] = 'live facts result_url_pattern'
        accepted.append(row)
    return accepted, rejected


def merge_response(plan_dir, payload, for_attempt=None):
    import hf_cli, jobs
    bdir = Path(plan_dir)
    if not (bdir / 'batch.json').is_file():
        raise ValueError('response describes no job of this plan: nothing has been submitted yet')
    with state_lock(bdir):
        batch, _ = hf_cli.load_gen_batch(bdir)
        journal = jobs.load_jobs(bdir, hf_cli._mini(batch))
        open_attempt = next((a['id'] for a in (journal['jobs'].get('0') or {}).get('attempts', []) if a.get('outcome') is None), None)
        if for_attempt is not None and for_attempt != open_attempt:
            raise ValueError(f'attempt {for_attempt} is not the open attempt of this plan ({open_attempt})')
        rows, rejected = normalize_payload(payload, journal, for_attempt)
        if not rows and rejected:
            raise ValueError('response describes no job of this plan: ' + '; '.join(r['why'] for r in rejected))
        report = jobs.merge_rows(journal, rows, {0}, for_attempt=for_attempt)
        jobs.save_jobs(bdir, journal, {0})
        return dict(report=report, rejected=rejected, jobs=deepcopy(journal['jobs']), status=jobs.batch_status(hf_cli._mini(batch), journal))


def fetch_result(plan_dir, state, download=None):
    """Download, probe and hash the result; an unverifiable existing record is dropped and fetched again, never kept."""
    import hf_cli, jobs
    bdir = Path(plan_dir)
    with state_lock(bdir):
        batch, _ = hf_cli.load_gen_batch(bdir)
        journal = jobs.load_jobs(bdir, hf_cli._mini(batch))
        media = read_json(bdir / 'media.json', {}) or {}
        record = media.get('0')
        if record is not None:
            try:
                hf_cli.verify_source(bdir, batch['items'][0], record, journal)
            except (ValueError, hf_cli.ArgError):
                media.pop('0'); write_json(bdir / 'media.json', media)
    report = hf_cli.fetch_batch(bdir, download=download, log=lambda *_: None, state=state)
    media = read_json(bdir / 'media.json', {}) or {}
    if media.get('0') is not None:
        hf_cli.verify_source(bdir, batch['items'][0], media['0'], jobs.load_jobs(bdir, hf_cli._mini(batch)))
    return dict(report=report, media=media)


def review_result(plan_dir, verdict, reviewer, evidence):
    """Separate human verdict on the fetched bytes; shaped so the result can be the source of the next pass."""
    import hf_cli, jobs
    if unattended() or not str(reviewer).strip() or AGENT.search(str(reviewer)) or not str(evidence).strip(): raise ValueError('human reviewer and evidence required')
    if verdict not in ('approve', 'reject'): raise ValueError('verdict: approve | reject')
    bdir = Path(plan_dir)
    with state_lock(bdir):
        batch, _ = hf_cli.load_gen_batch(bdir)
        journal = jobs.load_jobs(bdir, hf_cli._mini(batch))
        record = read_json(bdir / 'media.json', {}).get('0')
        path = hf_cli.verify_source(bdir, batch['items'][0], record, journal)
        review = dict(video_sha256=sha(path), verdict=verdict, full_video=True, reviewer=str(reviewer).strip(), reviewed_at=now_iso(),
                      evidence=str(evidence).strip(), job_id=record['job_id'], plan_dir=str(bdir))
        write_json(bdir / 'preset-review.json', review)
    return review


def status(plan_dir):
    import hf_cli, jobs
    bdir = Path(plan_dir)
    saved = read_json(bdir / 'preset-plan.json', {})
    result = dict(plan_dir=str(bdir), est_credits=saved.get('est_credits'), approvals=read_json(bdir / 'preset-approvals.json', []),
                  media=read_json(bdir / 'media.json', {}), review=read_json(bdir / 'preset-review.json', None))
    if (bdir / 'batch.json').is_file():
        batch, _ = hf_cli.load_gen_batch(bdir)
        journal = jobs.load_jobs(bdir, hf_cli._mini(batch))
        result['journal'] = jobs.batch_status(hf_cli._mini(batch), journal)
        result['jobs'] = journal['jobs']
    return result


def cmd(a):
    try:
        if a.action == 'list': result = catalog()
        elif a.action == 'image-list':
            import soul_styles; result = soul_styles.cmd_list()
        elif a.action == 'image-plan':
            import soul_styles; result = soul_styles.image_plan(read_json(Path(a.file)), a.out, a.state)
        elif a.action == 'plan': result = plan(read_json(Path(a.file)), a.out, a.state)
        elif a.action == 'submit': result = submit(a.plan, a.state, a.confirm_credits, a.evidence)
        elif a.action == 'merge': result = merge_response(a.plan, read_json(Path(a.file)), a.for_attempt)
        elif a.action == 'fetch': result = fetch_result(a.plan, a.state)
        elif a.action == 'review': result = review_result(a.plan, a.verdict, a.reviewer, a.evidence)
        else: result = status(a.plan)
        print(json.dumps(result, ensure_ascii=False, indent=2)); return 0
    except (ValueError, KeyError, OSError, TypeError) as exc: print(str(exc), file=sys.stderr); return 3


def register(sp, common):
    p = sp.add_parser('style-preset', help='captured video preset schemas; live-verified Canvas quote, durable submit, fetch and human verdict'); sub = p.add_subparsers(dest='action', required=True)
    helps = {'list': 'preset catalogue with schema status', 'plan': 'priced execute_preset plan from an approved fetched video',
             'submit': 'spends credits only after explicit user consent: register the attempt and write the exact MCP request',
             'merge': 'record the MCP response (execute_preset or jobs_wait) into the journal', 'fetch': 'download, probe and hash the result',
             'review': 'separate human verdict on the fetched result', 'status': 'journal, media and review of a preset plan',
             'image-list': 'Soul 2.0 image styles (captured catalogue and soul_2 schema)',
             'image-plan': 'text-free plate in a Soul style for a persona and angle: quote, Max review and amount consent before any send'}
    for name, text in helps.items():
        s = sub.add_parser(name, help=text); common(s); s.set_defaults(fn=cmd)
        if name == 'plan': s.add_argument('--file', required=True, help='preset ID, execute_preset route, config and approved fetched video source JSON')
        if name == 'image-plan': s.add_argument('--file', required=True, help='JSON: style (ID or name), persona, angle, ratio 1:1|9:16, quality')
        if name in ('submit', 'merge', 'fetch', 'review', 'status'): s.add_argument('--plan', required=True, help='PRESET-… directory written by style-preset plan')
        if name == 'submit':
            s.add_argument('--confirm-credits', required=True, help='exact quoted credits; spends credits only after explicit user consent')
            s.add_argument('--evidence', required=True, help='the words of the human who approved this amount')
        if name == 'merge':
            s.add_argument('--file', required=True, help='raw MCP response JSON (execute_preset job_ids or jobs_wait jobs)')
            s.add_argument('--for-attempt', help='attempt id printed by submit; required for the submission response')
        if name == 'review':
            s.add_argument('--verdict', required=True, help='approve or reject')
            s.add_argument('--reviewer', required=True, help='human reviewer, never an agent')
            s.add_argument('--evidence', required=True, help='what the human saw and decided')
