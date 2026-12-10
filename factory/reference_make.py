"""From one reference card to a real `reference_copy` batch: plan, human review, dry-run check.

Nothing here sends anything to a generator, approves anything or writes a verdict: `plan` writes a
normal batch, `review` records the exact prompts a human read, `check` repeats the send-time gates
without sending so a person can see what would stop the batch.
"""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path

try:
    from . import copy_bank, core, lesson_models, reference, reference_prompt, refs, surfaces
    from .reference_card import CardError
except ImportError:  # pragma: no cover - script mode
    import copy_bank
    import core
    import lesson_models
    import reference
    import reference_prompt
    import refs
    import surfaces
    from reference_card import CardError

MODEL = 'chatgpt_imagegen'
MODE = 'reference_copy'
RATIOS = ('1:1', '4:5', '9:16', '16:9')
MAX_ITEMS = 6
MIN_EVIDENCE = 12
REFERENCE_LINE = ('Image 1 is a layout reference only: keep its arrangement of areas, take none of its words, '
                  'marks, products or people.')
SCHEMA = dict(job_type=MODEL, params=[dict(name=n) for n in ('prompt', 'aspect_ratio', 'image_references')])


def used_ratio(record, ratio=None):
    """The ratio the compiler actually used: an explicit one, else the measured standard ratio, else 1:1."""
    own = (record.get('measured') or {}).get('ratio')
    return ratio or (own if own in RATIOS else '1:1')


def factory_copy(compile_copy):
    """The factory copy fields of one compiled copy dict: hook, sub, bullets, cta; empty ones are skipped."""
    compile_copy = dict(compile_copy or {})
    copy = {'hook': compile_copy.get('headline')}
    if compile_copy.get('subhead'):
        copy['sub'] = compile_copy['subhead']
    body = compile_copy.get('body')
    if body:
        copy['bullets'] = list(body) if isinstance(body, (list, tuple)) else [body]
    if compile_copy.get('cta'):
        copy['cta'] = compile_copy['cta']
    return copy


def plan_items(record, copies, *, ratio=None, with_ref=None, presets=None, adapted=False):
    """One planned item per copy entry; the prompt comes only from the card compiler and bank copy."""
    if record.get('media') == 'video':
        raise CardError('plan works on image cards; use reference prompt for a video pack')
    used = used_ratio(record, ratio)
    items = []
    for entry in copies:
        compiled = reference.compile_record(record, entry['copy'], ratio=ratio, angle=entry.get('angle'),
                                            adapted=adapted)
        prompt = compiled['prompt']
        if with_ref:
            prompt = REFERENCE_LINE + chr(10) + prompt
            ref_list = refs.resolve([with_ref + ':layout'])
        else:
            ref_list = []
        item = dict(angle=entry['angle'], format=MODE, persona=None, style='reference', scene=None, emotion=None,
                    ratio=used, hook=entry['copy'].get('headline'), hook_id=entry.get('hook_id'),
                    copy=factory_copy(entry['copy']), refs=ref_list, brand='off', prompt=prompt, model=MODEL,
                    params={}, est_credits=0, provider='chatgpt', risk_flags=[], kind=MODE, route='generated',
                    requires_request_review=True,
                    reference_card=dict(id=record['id'], sha256=record['sha256'], source=record.get('source', ''),
                                        adapted=bool(adapted),
                                        prompt_sha256=lesson_models.digest(prompt), fit=compiled['fit'],
                                        unfilled_slots=compiled['unfilled_slots'],
                                        unfilled_roles=compiled['unfilled_roles'], dropped=compiled['dropped']))
        if entry.get('approval'):
            item['copy_approval'] = entry['approval']
        items.append(item)
    return items


def _load_presets(presets=None):
    if presets is not None:
        return presets
    from prompt_builder import load_presets
    return load_presets()


def copies_from_args(*, hooks, sub=None, cta=None, body=None, approved_file=None, presets=None):
    """Bank hooks by id, plus one human-approved copy file for lines that are not in the bank."""
    presets = _load_presets(presets)
    out = []
    for hook_id in hooks or []:
        copy = reference_prompt.bank_copy(hook_id, sub=sub, cta=cta, body=body, presets=presets)
        hook = next((h for h in presets['hooks'] if h.get('id') == hook_id), None)
        out.append(dict(copy=copy, hook_id=hook_id, angle=(hook or {}).get('angle'), approval=None))
    if approved_file:
        data = core.read_json(Path(approved_file))
        if not isinstance(data, dict):
            raise CardError('approved copy file must be a JSON object')
        reviewer, evidence, copy = data.get('reviewer'), data.get('evidence'), data.get('copy')
        if reviewer != 'max' or not isinstance(evidence, str) or len(evidence.strip()) < MIN_EVIDENCE:
            raise CardError('approved copy needs reviewer=max and evidence of at least %d characters' % MIN_EVIDENCE)
        if not isinstance(copy, dict) or not copy.get('headline'):
            raise CardError('approved copy needs a headline')
        if not isinstance(data.get('angle'), str) or not data['angle'].strip():
            raise CardError('approved copy needs an angle')
        approved = factory_copy(copy)
        approval = dict(reviewer='max', evidence=evidence.strip(), copy=approved,
                        sha256=lesson_models.digest(approved))
        copy_bank.approved_fragments(approval)   # refuse a malformed approval exactly as the gate would
        out.append(dict(copy=copy, hook_id=None, angle=data['angle'], approval=approval))
    return out


def plan(record, copies, *, out, state, ratio=None, with_ref=None, adapted=False):
    """Write the planned items as a real `reference_copy` batch through the ordinary batch writer."""
    import lessons_static
    items = plan_items(record, copies, ratio=ratio, with_ref=with_ref, adapted=adapted)
    return lessons_static.save_items(items, out, state, MODE)


def review(bdir, state, reviewer, evidence, ids=None):
    """Record the human reading of the exact final prompts; the request hash is the one the send gate recomputes."""
    import provider_request
    bdir, state = Path(bdir), Path(state)
    surfaces.check_reviewer(reviewer, evidence)
    with core.state_lock(bdir), core.state_lock(state):
        batch = core.read_json(bdir / 'batch.json')
        if not isinstance(batch, dict) or batch.get('mode') != MODE:
            raise ValueError('reference review applies to %s batches' % MODE)
        ledger_path = state / 'prompt-reviews.json'
        ledger = core.read_json(ledger_path, [])
        if not isinstance(ledger, list):
            raise ValueError('invalid prompt-reviews.json')
        reviewed = []
        for item in batch['items']:
            if ids and item['id'] not in ids:
                continue
            if lesson_models.digest(item['prompt']) != item['reference_card']['prompt_sha256']:
                raise ValueError(item['id'] + ': the prompt changed after planning; re-plan')
            payload = provider_request.planned_payload(item, batch, bdir)
            if 'aspect_ratio' not in payload:
                payload['aspect_ratio'] = item['ratio']
            document = provider_request.review_document(item, payload)
            record = dict(document, reviewed_by='max' if reviewer.strip().lower() == 'max' else 'human',
                          reviewer=reviewer.strip(), evidence=evidence.strip(), reviewed_at=core.now_iso(),
                          prompt_sha256=lesson_models.digest(item['prompt']), item_id=item['id'])
            item['request_review'] = record
            ledger.append(dict(record, batch_id=batch['batch_id']))
            reviewed.append(item['id'])
        if not reviewed:
            raise ValueError('nothing to review')
        core.write_json(bdir / 'batch.json', batch)
        core.write_json(ledger_path, ledger)
    return dict(batch_id=batch['batch_id'], reviewed=reviewed, reviewer=reviewer.strip())


def _ref_path(ref):
    rec = refs.record(ref['id'])
    return str((Path(refs.HERE) / rec['path']).resolve())


def _reasons(item, batch, bdir, presets, schema):
    """Every send-time gate for one item, as plain reason strings; a single item never raises here."""
    import outputs
    import pack
    import production
    import provider_request
    reasons = []
    try:
        production.check_submission([item], presets['guardrails'])
    except Exception as exc:  # noqa: BLE001 - the reason is the message, never a crash
        reasons.append(str(exc))
    try:
        for rule in outputs.copy_policy(item):
            reasons.append('copy_policy: ' + rule)
    except Exception as exc:  # noqa: BLE001
        reasons.append('copy_policy: ' + str(exc))
    try:
        _, blocks = pack.planner().lint_items([deepcopy(item)], presets, False)
    except Exception as exc:  # noqa: BLE001
        blocks = ['lint: ' + str(exc)]
    reasons.extend(blocks)
    actual = deepcopy(item)
    actual['params'] = {'aspect_ratio': item['ratio']}
    args = ['--prompt', item['prompt'], '--aspect_ratio', item['ratio']]
    try:
        for ref in item.get('refs') or []:
            args += ['--image_references', _ref_path(ref)]
    except Exception as exc:  # noqa: BLE001
        reasons.append('refs: ' + str(exc))
        return reasons
    try:
        provider_request.validate(MODEL, args, schema, batch, actual, bdir,
                                  copied_refs=None if item.get('refs') else [])
    except Exception as exc:  # noqa: BLE001
        message = str(exc)
        reasons.append(('not reviewed yet: ' + message) if not item.get('request_review') else message)
    return reasons


def check(bdir, *, presets=None):
    """The same gates the factory runs before sending, without sending: {items, bad:{item_id:[reasons]}}."""
    presets = _load_presets(presets)
    bdir = Path(bdir)
    batch = core.read_json(bdir / 'batch.json')
    if not isinstance(batch, dict) or not isinstance(batch.get('items'), list):
        raise ValueError('batch.json with items required: ' + str(bdir))
    bad = {}
    for item in batch['items']:
        reasons = _reasons(item, batch, bdir, presets, SCHEMA)
        if reasons:
            bad[item['id']] = reasons
    return dict(items=len(batch['items']), bad=bad)
