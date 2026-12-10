"""CP source images. External inputs are read-only; copies live in assets/refs."""
from __future__ import annotations
import datetime as dt
import json
import sqlite3
import sys
import tempfile
import urllib.request
from contextlib import closing
from pathlib import Path

from core import HERE, now_iso, read_json
import learn
import refs


def library(root=HERE, kind=None):
    rows = []
    for rec in refs.registry(root)['items']:
        for source, meta in rec.get('origins', {rec['source']: rec.get('metadata', {})}).items():
            origin = source.partition(':')[0]
            if origin not in ('own', 'competitor') or kind and origin != kind:
                continue
            rows.append(dict(meta, ref_id=rec['id'], source=source, kind=origin,
                             path=rec['path'], sha256=rec['sha256'], allowed_roles=rec['allowed_roles']))
    return rows


def competitor_meta(row):
    data = {k: row.get(k) for k in ('brand', 'creative_key', 'tier', 'days', 'rank', 'text', 'format', 'funnel', 'direction')}
    data['direction'] = row.get('direction') or (row.get('tags') or {}).get('direction') or row.get('theme')
    data['observed_at'] = row.get('observed_at') or now_iso()
    return data


def import_competitors(directory, root=HERE):
    directory = Path(directory).resolve()
    rows = read_json(directory / 'refs.json')
    if not isinstance(rows, list):
        raise ValueError('refs.json must contain a list')
    result = dict(imported=[], errors=[])
    for row in rows:
        try:
            path = (directory / row['file'].replace('\\', '/')).resolve()
            if not path.is_relative_to(directory):
                raise ValueError('reference path escapes import directory')
            meta = competitor_meta(row)
            rec = refs.add(path, ['layout', 'style'], f"competitor:{row['brand']}:{row['creative_key']}",
                           root=root, metadata=meta)
            result['imported'].append(rec['id'])
        except (ValueError, OSError, KeyError) as exc:
            result['errors'].append(dict(file=row.get('file'), reason=str(exc)))
    result['imported'] = list(dict.fromkeys(result['imported']))
    return result


def download(url):
    if not isinstance(url, str) or not url.startswith('https://'):
        raise ValueError('preview must use HTTPS')
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'PersProtect-CP/1'}), timeout=45) as response:
        if not response.url.startswith('https://'):
            raise ValueError('insecure preview redirect')
        data = response.read(25 * 1024 * 1024 + 1)
    if len(data) > 25 * 1024 * 1024:
        raise ValueError('preview exceeds 25 MiB')
    return data


def register_download(url, source, meta, root, fetch):
    data = fetch(url)
    if not (data.startswith(b'\x89PNG\r\n\x1a\n') or data.startswith(b'\xff\xd8')):
        raise ValueError('preview is not PNG/JPEG')
    folder = Path(root) / 'state/cp/downloads'
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        path = Path(tmp) / ('preview.png' if data.startswith(b'\x89PNG') else 'preview.jpg')
        path.write_bytes(data)
        return refs.add(path, ['layout', 'style'], source, root=root, metadata=meta)


def sync_own(state, min_purchases=2, top=30, root=HERE, fetch=download):
    if min_purchases < 0 or top < 1:
        raise ValueError('min-purchases >= 0 and top >= 1 required')
    snap = learn.load_latest(Path(state))
    if not snap:
        raise ValueError('learn snapshot missing; run learn sync first')
    report = learn.analyze(snap, Path(root) / 'presets', Path(state))
    registry = {learn.norm_name(r['name']): r for r in snap.get('registry', [])}
    # Top is a hard download bound (also permits a three-file live rehearsal).
    files = sorted((f for f in report['files'] if f['purchases'] >= min_purchases), key=lambda f: -f['spend'])[:top]
    scores = {c['id']: c['cp_score'] for c in report['concepts']}
    result = dict(imported=[], errors=[], snapshot_sha256=report['snapshot_sha256'])
    for row in files:
        rec = registry.get(row['key'], {})
        try:
            did = rec.get('drive_id')
            if not isinstance(did, str) or not __import__('re').fullmatch(r'[A-Za-z0-9_-]+', did):
                raise ValueError('no drive_id in snapshot; run learn sync')
            meta = {k: row.get(k) for k in ('name', 'concept', 'spend', 'purchases', 'cpa', 'tags', 'hook_text', 'first_scene', 'summary')}
            meta.update(PP=learn.concept_id_of(row['name']), cp_score=scores.get(row['concept']),
                        drive_id=did, view_url=rec.get('view_url'), media=rec.get('media'),
                        frame=rec.get('media_type') == 'video' or Path(row['name']).suffix.lower() in ('.mp4', '.mov', '.m4v'),
                        snapshot_sha256=report['snapshot_sha256'], observed_at=snap.get('observed_at'), date=snap.get('date'))
            ref = register_download(f'https://drive.google.com/thumbnail?id={did}&sz=w2000', 'own:' + row['name'], meta, root, fetch)
            result['imported'].append(ref['id'])
        except (OSError, ValueError) as exc:
            result['errors'].append(dict(file=row['name'], reason=str(exc)))
    return result


def competitor_rows(root=HERE, days=30):
    if days < 1:
        raise ValueError('days must be positive')
    project = Path(root).parent
    sys.path.insert(0, str(project))
    from competitors import adlib, classify, signals, store
    db = project / 'competitors/data/monitor.sqlite'
    cutoff = (dt.date.fromisoformat(now_iso()[:10]) - dt.timedelta(days=days)).isoformat()
    with closing(sqlite3.connect(db.resolve().as_uri() + '?mode=ro', uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        day = store.latest_date(conn)
        if not day or day < cutoff:
            raise ValueError('competitor snapshot older than --days; refresh monitor first')
        current = store.snapshot(conn, day)
    cfg = adlib.load_config()
    own = {b['brand'] for b in cfg['brands'] if b.get('own')}
    ads = [dict(r, funnel=classify.canonical_funnel(r.get('link_url') or r.get('funnel'))) for r in current['ads']]
    # Same creatives/tier functions as sheet_export; historical snapshots only
    # add historical ad_ids, not tier/rank/days. Avoid building unrelated sheets.
    winners = signals.creatives(ads, current['page_counts'], day, cfg)
    tags = read_json(project / 'competitors/data/creative_tags.json', {}).get('items', {})
    directions = learn.learn_map(Path(root) / 'presets')['competitor_directions']['include']
    rows = []
    for r in winners:
        direction = (tags.get(r.get('creative_key')) or {}).get('direction') or r.get('direction') or r.get('theme')
        if r.get('tier') in ('winner', 'rising') and r['brand'] not in own and direction in directions:
            rows.append(dict(r, direction=direction, observed_at=day))
    return rows


def sync_competitors(days=30, root=HERE, fetch=download, rows=None):
    result = dict(imported=[], errors=[])
    for row in competitor_rows(root, days) if rows is None else rows:
        try:
            meta = competitor_meta(row)
            ref = register_download(row.get('preview_url'), f"competitor:{row['brand']}:{row['creative_key']}", meta, root, fetch)
            result['imported'].append(ref['id'])
        except (OSError, ValueError, KeyError) as exc:
            result['errors'].append(dict(creative_key=row.get('creative_key'), reason=str(exc)))
    return result
