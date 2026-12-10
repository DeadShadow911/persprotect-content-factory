"""Reuse the same send journal across repeated UGC packaging and review completion."""
from copy import deepcopy
from core import read_json, write_json, state_lock
from ugc_refs import local_path


def statuses(batch):
    jobs = read_json(batch.parent / 'jobs.json', {}) or {}
    rows = jobs.get('jobs', {})
    return [r.get('status') for r in (rows.values() if isinstance(rows, dict) else rows)]


def unresolved(batch):
    return any(s in ('unknown', 'submitting') for s in statuses(batch))


def reuse(path, request):
    from lesson_models import validate
    from provider_request import plan_hash, planned_payload, expand, check_text
    with state_lock(path.parent):
        batch = read_json(path)
        if not batch:
            raise ValueError('cached batch missing; do not create a replacement send opportunity')
        item = batch['items'][0]
        validate(batch)
        review = request.get('request_review')
        if review and review != item.get('request_review'):
            if any(s not in ('planned', 'pending') for s in statuses(path)):
                raise ValueError('cannot replace review after a send attempt; existing journal retained')
            candidate = deepcopy(item)
            candidate['request_review'] = review
            check_text(candidate['model'], expand(planned_payload(candidate, batch, path.parent)), candidate)
            candidate['request_plan_sha256'] = plan_hash(candidate)
            batch['items'][0] = candidate
            validate(batch)
            write_json(path, batch)
        return dict(batch, path=str(path))
