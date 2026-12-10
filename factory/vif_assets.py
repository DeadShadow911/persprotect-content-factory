"""Content addressed stage DAG and fail-closed verified media reuse."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
from core import read_json, write_json


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest()


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def stage_payload(item, items):
    payload = {k: item.get(k) for k in ('kind', 'model', 'params', 'prompt', 'transforms', 'schema_sha256', 'identity_reference')}
    def normalized(ref):
        if isinstance(ref, str) and ref.startswith('@'):
            found = next((i for i in items if i['id'] == ref[1:] or
                          (i.get('output_id') == item.get('output_id') and i['stage'] == ref[1:])), None)
            if found is None or found['index'] >= item['index']:
                raise ValueError('missing/future media stage reference')
            return {'input_sha256': found['input_sha256']}
        return ref
    payload['media'] = {k: [normalized(r) for r in v] if isinstance(v, list) else normalized(v)
                        for k, v in (item.get('media') or {}).items()}
    return payload | {
        'inputs': [items[i]['input_sha256'] for i in item.get('depends_on', [])]}


def bind_stages(items):
    """Keep logical stages, alias unchanged paid work to an earlier canonical stage."""
    seen = {}
    for item in items:
        key = digest(stage_payload(item, items))
        item['input_sha256'] = key
        item['key'] = key
        item.setdefault('hint_credits', item['est_credits'])
        item['reuse_of'] = seen.get(key)
        if item['reuse_of'] is not None:
            item['est_credits'] = 0
        else:
            seen[key] = item['index']
            item['est_credits'] = item['hint_credits']
    return items


def canonical_index(items, index):
    seen = set()
    while items[index].get('reuse_of') is not None:
        if index in seen:
            raise ValueError('cyclic reuse reference')
        seen.add(index)
        source = items[index]['reuse_of']
        if type(source) is not int or not 0 <= source < index:
            raise ValueError('reuse must reference an earlier stage in this batch')
        if items[source].get('input_sha256') != items[index].get('input_sha256'):
            raise ValueError('reuse fingerprint differs from source')
        index = source
    return index


def validate_bindings(items):
    for item in items:
        if digest(stage_payload(item, items)) != item.get('input_sha256'):
            raise ValueError(f"{item['id']}: stage input binding changed; re-plan")
        canonical_index(items, item['index'])


def trusted_media(bdir, item, record):
    """Only immutable, fully probed own/licensed files are accepted, including crop revisions."""
    if not record or record.get('rights') not in ('own_generated', 'licensed'):
        raise ValueError(f"{item['id']}: media rights/provenance unverified")
    if record.get('input_sha256') != item.get('input_sha256') or not record.get('job_id'):
        raise ValueError(f"{item['id']}: stale media provenance")
    root = Path(bdir).resolve()
    path = (root / record.get('path', '')).resolve()
    if not path.is_relative_to(root) or not path.is_file() or file_hash(path) != record.get('sha256'):
        raise ValueError(f"{item['id']}: media file/hash changed")
    if not record.get('probe') or not record.get('bytes') or path.stat().st_size != record['bytes']:
        raise ValueError(f"{item['id']}: media probe/size absent or stale")
    return path


def cache_verified(state, bdir, item, record):
    path = trusted_media(bdir, item, record)
    # The cache stores provenance, never grants trust to an unverified prompt match.
    cache = Path(state) / 'assets' / (item['input_sha256'] + '.json')
    write_json(cache, dict(record, absolute_path=str(path), batch_dir=str(Path(bdir).resolve())))


def forecast(outputs, items):
    return [{'id': o['id'], 'label': o.get('label'),
             'new_stages': [i['stage'] for i in items if i['output_id'] == o['id'] and i.get('reuse_of') is None],
             'reused_stages': [i['stage'] for i in items if i['output_id'] == o['id'] and i.get('reuse_of') is not None],
             'credits': round(sum(i['est_credits'] or 0 for i in items if i['output_id'] == o['id']), 2)} for o in outputs]
