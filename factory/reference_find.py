"""Find real references worth copying the structure of: source adapters plus a pure ranking.

Sources: the read-only AdRadar competitor base, our own creatives, the local reference
registry and stored reference cards. Ranking is pure and deterministic; nothing here
writes to the competitor base or calls the network.
"""
from __future__ import annotations

import base64
import hashlib
import html
import json
import math
import os
import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace

try:
    from . import refs
except ImportError:  # pragma: no cover - plain module import path
    import refs

HERE = Path(__file__).resolve().parent
NICHES = ('ours', 'other', 'all')
DEFAULT_LIMIT = 12
SEASON_RU = {'evergreen': 'кампания круглый год', 'bfcm': 'чёрная пятница'}


# ------------------------------------------------------------------ adradar access

def adradar_root(root=None) -> Path:
    """Explicit root, else FACTORY_ADRADAR_ROOT, else ai-stack/adradar next to the factory."""
    if root is not None:
        return Path(root)
    env = os.environ.get('FACTORY_ADRADAR_ROOT')
    if env and env.strip():
        return Path(env)
    fallback = Path(__file__).resolve().parents[2] / 'adradar'
    if (fallback / 'data' / 'adradar.sqlite').is_file():
        return fallback
    for parent in Path(__file__).resolve().parents:
        candidate = parent / 'adradar'
        if (candidate / 'data' / 'adradar.sqlite').is_file():
            return candidate
    return fallback


def ro_uri(path) -> str:
    """Read-only SQLite URI for a database file."""
    return Path(path).resolve().as_uri() + '?mode=ro'


def open_readonly(root):
    """Open the AdRadar database read-only; the competitor base is never written to."""
    root = Path(root)
    db_path = root / 'data' / 'adradar.sqlite'
    if not root.is_dir() or not db_path.is_file():
        raise ValueError('competitor base not found: ' + str(db_path))
    conn = sqlite3.connect(ro_uri(db_path), uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def load_modules(root=None):
    """Import the AdRadar services lazily from the project root on sys.path."""
    root = Path(root) if root is not None else adradar_root()
    text = str(root)
    if text not in sys.path:
        sys.path.insert(0, text)
    try:
        from adradar.services import creative_library, label_standard, samples, semantic
    except ImportError as exc:
        raise ValueError('competitor base code not found: ' + text) from exc
    return SimpleNamespace(creative_library=creative_library, semantic=semantic,
                           label_standard=label_standard, samples=samples)


def label_tables(*, root=None, modules=None):
    """Direction ids, angle ids and the 39 public formats, as the ranking filters expect."""
    mods = modules if modules is not None else load_modules(root)
    vocab = mods.label_standard.VOCAB
    return SimpleNamespace(directions=vocab['directions'], angles=vocab['angles'],
                           formats=mods.label_standard.public_formats())


def semantic_ready(*, root=None, conn=None, modules=None) -> bool:
    """True when the AdRadar meaning index can answer queries; never raises."""
    base = Path(root) if root is not None else adradar_root()
    mods = modules if modules is not None else load_modules(base)
    own_conn = conn is None
    if own_conn:
        conn = open_readonly(base)
    try:
        return bool(mods.semantic.index_ready(conn))
    except Exception:  # noqa: BLE001 - an unusable index is simply not ready
        return False
    finally:
        if own_conn:
            conn.close()


def _media_path(base, rel):
    if not rel:
        return None
    return (Path(base) / 'data' / 'media' / str(rel))


def _hex(value):
    return str(value).strip().lower() if value else ''


# ------------------------------------------------------------------ rows

def _label_rows(conn):
    """asset_id -> (direction ids by rank, angle ids by rank)."""
    out = {}
    try:
        rows = conn.execute("SELECT asset_id, dim, value_id, rank FROM creative_dna_labels "
                            "WHERE dim IN ('direction','angle') ORDER BY asset_id, rank").fetchall()
    except sqlite3.Error:
        return out
    for row in rows:
        entry = out.setdefault(row['asset_id'], {'direction': [], 'angle': []})
        dim = row['dim']
        if dim in entry and row['value_id'] not in entry[dim]:
            entry[dim].append(row['value_id'])
    return out


def _asset_rows(conn):
    out = {}
    try:
        rows = conn.execute('SELECT asset_id, still_path, video_path, transcript, phash FROM assets').fetchall()
    except sqlite3.Error:
        return out
    for row in rows:
        out[row['asset_id']] = row
    return out


def _meaning_map(conn, mods, query):
    if not query:
        return {}
    try:
        if not mods.semantic.index_ready(conn):
            return {}
        found = mods.semantic.search_meaning(conn, query) or []
    except Exception:  # noqa: BLE001 - a broken index falls back to the plain word filter
        return {}
    out = {}
    for item in found:
        out[item.get('asset_id')] = (item.get('score'), item.get('snippet'))
    return out


def _adradar_rows(conn, base, mods, query):
    formats = {row.get('slug'): row.get('ru') for row in mods.label_standard.public_formats()}
    vocab = mods.label_standard.VOCAB
    directions = vocab['directions']
    angles = vocab['angles']
    labels = _label_rows(conn)
    assets = _asset_rows(conn)
    try:
        samples = set(mods.samples.sample_brand_ids(conn) or [])
    except Exception:  # noqa: BLE001
        samples = set()
    meanings = _meaning_map(conn, mods, query)

    rows = []
    for creative in mods.creative_library._creatives(conn) or []:
        asset_id = creative.get('asset_id')
        analysis = creative.get('analysis') or {}
        asset = assets.get(asset_id)
        if asset is None:
            continue
        still = _media_path(base, asset['still_path'])
        video = _media_path(base, asset['video_path'])
        still_ok = still is not None and still.is_file()
        video_ok = video is not None and video.is_file()
        kind = creative.get('media_kind')
        if kind == 'video':
            if video_ok:
                media, still_out, video_out = 'video', (still if still_ok else None), video
            elif still_ok:
                media, still_out, video_out = 'video_still_only', still, None
            else:
                continue
        elif kind in ('image', 'carousel'):
            if not still_ok:
                continue
            media, still_out, video_out = kind, still, None
        else:
            continue

        asset_labels = labels.get(asset_id) or {'direction': [], 'angle': []}
        direction_ids = asset_labels['direction']
        angle_ids = asset_labels['angle']
        slugs = [slug for slug in (analysis.get('formats') or []) if slug]
        hooks = analysis.get('hooks') or {}
        meaning, snippet = meanings.get(asset_id, (None, None))
        rows.append({
            'source': 'adradar', 'id': asset_id, 'brand': creative.get('brand'), 'media': media,
            'duration_sec': creative.get('duration_sec'), 'started': creative.get('started'),
            'live': bool(creative.get('live')), 'days': creative.get('days'),
            'kept': bool(creative.get('long_running')), 'copies': creative.get('ads'),
            'formats': slugs, 'formats_ru': [formats.get(slug) or slug for slug in slugs],
            'directions': direction_ids,
            'directions_ru': [(directions.get(i) or {}).get('label_ru') or i for i in direction_ids],
            'angles': angle_ids,
            'angles_ru': [(angles.get(i) or {}).get('label_ru') or i for i in angle_ids],
            'hook': hooks.get('spoken') or hooks.get('text_overlay') or '',
            'summary': analysis.get('summary') or '', 'mechanic': analysis.get('mechanic') or '',
            'awareness': analysis.get('awareness') or '', 'library_url': creative.get('library_url'),
            'still': str(still_out) if still_out else None,
            'video': str(video_out) if video_out else None,
            'transcript': asset['transcript'], 'phash': asset['phash'],
            'sample': creative.get('brand_id') in samples,
            'meaning': meaning, 'snippet': snippet,
        })
    return rows


def adradar_rows(*, root=None, query=None, conn=None, modules=None) -> list[dict]:
    """One row per analysed AdRadar creative; rows without a usable file are skipped."""
    base = Path(root) if root is not None else adradar_root()
    mods = modules if modules is not None else load_modules(base)
    own_conn = conn is None
    if own_conn:
        conn = open_readonly(base)
    try:
        return _adradar_rows(conn, base, mods, query)
    except sqlite3.Error as exc:
        raise ValueError('competitor base read failed: ' + str(exc)) from exc
    finally:
        if own_conn:
            conn.close()


def own_rows(*, root=None, conn=None, min_purchases=2) -> list[dict]:
    """Our own creatives with at least min_purchases purchases and a thumbnail on disk."""
    base = Path(root) if root is not None else adradar_root()
    own_conn = conn is None
    if own_conn:
        conn = open_readonly(base)
    try:
        records = conn.execute('SELECT key, name, thumb_path, purchases, spend, live, first_day, last_day, '
                               'title, body, cta FROM own_creatives').fetchall()
    except sqlite3.Error as exc:
        raise ValueError('competitor base read failed: ' + str(exc)) from exc
    finally:
        if own_conn:
            conn.close()
    out = []
    for rec in records:
        purchases = rec['purchases'] or 0
        if purchases < min_purchases:
            continue
        thumb = _media_path(base, rec['thumb_path'])
        if thumb is None or not thumb.is_file():
            continue
        name = rec['name'] or ''
        spend = rec['spend'] or 0
        body = rec['body'] or ''
        out.append({
            'source': 'own', 'id': rec['key'], 'name': name, 'brand': 'PersProtect',
            'media': 'video' if Path(name).suffix.lower() in ('.mp4', '.mov', '.m4v') else 'image',
            'purchases': purchases, 'spend': spend, 'cpa': round(spend / purchases, 2) if purchases else None,
            'live': bool(rec['live']), 'still': str(thumb), 'video': None,
            'hook': rec['title'] or (body.splitlines()[0] if body.splitlines() else ''),
            'formats': [], 'formats_ru': [], 'directions': [], 'directions_ru': [],
            'angles': [], 'angles_ru': [], 'days': None, 'kept': False, 'copies': None,
        })
    return sorted(out, key=lambda row: str(row['id']))


def registry_rows(root=None) -> list[dict]:
    """Local reference-registry rows; labels and brand come from stored metadata."""
    base = Path(root) if root is not None else HERE
    out = []
    for rec in refs.registry(base).get('items', []):
        meta = rec.get('metadata') or {}
        source = str(rec.get('source') or '')
        origin = source.partition(':')[0]
        if origin not in ('competitor', 'own', 'lesson'):
            origin = 'competitor'
        fmt = meta.get('format')
        direction = meta.get('direction')
        angle = meta.get('angle')
        out.append({
            'source': 'refs', 'id': rec.get('id'), 'brand': meta.get('brand'),
            'media': 'image', 'still': str((base / rec['path']).resolve()), 'video': None,
            'origin': origin,
            'formats': [fmt] if fmt else [], 'formats_ru': [],
            'directions': [direction] if direction else [], 'directions_ru': [],
            'angles': [angle] if angle else [], 'angles_ru': [],
            'hook': meta.get('text') or '', 'days': meta.get('days'), 'live': None,
            'kept': False, 'copies': None,
        })
    return out


def library_rows(state) -> list[dict]:
    """Rows for the public visual-formats library saved under the state folder."""
    import reference_library as L
    try:
        fits = {row['token']: row.get('fit') for row in L.formats(state)}
    except ValueError:
        fits = {}
    out = []
    for entry in L.entries(state):
        first = (entry['formats'] or [None])[0]
        out.append({
            'source': 'library', 'id': 'L:' + entry['file'], 'brand': entry['brand'],
            'media': entry['media'], 'vf': list(entry['formats']), 'formats': list(entry['formats']),
            'formats_ru': [], 'offers': list(entry['offers']), 'season': entry['season'],
            'favorite': bool(entry['favorite']), 'fit': fits.get(first, 'yes') if first else 'yes',
            'url': entry['url'], 'still': None, 'video': None, 'category': '',
            'tags': [], 'summary': '', 'hook': '', 'days': None, 'live': None, 'kept': False,
            'copies': None, 'meaning': None, 'snippet': None, 'directions': [], 'directions_ru': [],
            'angles': [], 'angles_ru': [], 'sample': False,
        })
    return sorted(out, key=lambda row: str(row['id']))


def runneth_rows(state) -> list[dict]:
    """Rows for the saved Runneth library index under the state folder."""
    import reference_library as L
    out = []
    for item in L.runneth_rows(state):
        url = str(item.get('url') or '')
        active = bool(item.get('active'))
        out.append({
            'source': 'runneth', 'id': 'N:' + hashlib.sha1(url.encode('utf-8')).hexdigest()[:16],
            'brand': item.get('brand'), 'category': item.get('category'), 'media': item.get('media'),
            'live': active, 'active': active, 'tags': list(item.get('tags') or []),
            'summary': item.get('summary') or '', 'url': url, 'still': None, 'video': None,
            'formats': [], 'vf': [], 'offers': [], 'season': None, 'favorite': False, 'fit': None,
            'hook': '', 'days': None, 'kept': False, 'copies': None, 'meaning': None, 'snippet': None,
            'directions': [], 'directions_ru': [], 'angles': [], 'angles_ru': [], 'sample': False,
        })
    return sorted(out, key=lambda row: str(row['id']))


def card_rows(state) -> list[dict]:
    """Rows for already stored reference cards; the picture is the file or the first frame."""
    folder = Path(state) / 'reference' / 'cards'
    out = []
    for path in sorted(folder.glob('*.json')) if folder.exists() else []:
        try:
            record = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        card = record.get('card') or {}
        what = card.get('what_it_is') or {}
        strategy = card.get('strategy') or {}
        media = record.get('media') or 'image'
        if media == 'video':
            frames = record.get('frames') or []
            still = frames[0].get('path') if frames else None
            medium, fmt = None, what.get('format')
        else:
            still = record.get('file')
            medium, fmt = what.get('medium'), None
        out.append({
            'source': 'cards', 'id': record.get('id'), 'media': media, 'medium': medium, 'format': fmt,
            'looks_like': what.get('looks_like') or '', 'summary': card.get('summary_ru') or '',
            'mechanic': strategy.get('mechanic') or '', 'why_it_stops': strategy.get('why_it_stops') or '',
            'structure': (card.get('layout') or {}).get('structure') or '',
            'still': still, 'video': record.get('file') if media == 'video' else None,
            'source_text': record.get('source') or '', 'hook': '', 'brand': None,
            'vf': list(what.get('visual_formats') or []),
            'formats': [], 'formats_ru': [], 'directions': [], 'directions_ru': [],
            'angles': [], 'angles_ru': [], 'days': None, 'live': None, 'kept': False, 'copies': None,
        })
    return out


# ------------------------------------------------------------------ labels / filters

def _label_entries(table):
    if isinstance(table, dict):
        return list(table.items())
    return [((row.get('slug') or row.get('id')), row) for row in table]


def resolve_label(value, table):
    """Match a direction/angle id or a format slug/code by id, Russian or English name."""
    text = str(value).strip().lower()
    options = []
    for key, info in _label_entries(table):
        names = {str(key).lower()}
        if isinstance(info, dict):
            names |= {str(v).lower() for v in info.values() if isinstance(v, str)}
        names.discard('')
        options.append((key, names))
    for key, names in options:
        if text in names:
            return key
    allowed = ', '.join(str(key) for key, _ in options)
    raise ValueError('unknown label %r; allowed: %s' % (value, allowed))


def _text(row, *keys):
    return ' '.join(str(row.get(key) or '') for key in keys).lower()


def apply_filters(rows, *, media=None, query=None, direction=None, angle=None, fmt=None, brand=None,
                  min_days=None, live=None, kept=None, niches='ours', medium=None, tables=None,
                  vf=None, category=None, season=None, offer=None, fit=None, any_fit=False):
    """Keep the rows a person asked for; label values are resolved against the project glossary."""
    if niches not in NICHES:
        raise ValueError('unknown niches %r; allowed: %s' % (niches, ', '.join(NICHES)))
    if any(v is not None for v in (direction, angle, fmt)) and tables is None:
        tables = label_tables()
    direction_id = resolve_label(direction, tables.directions) if direction is not None else None
    angle_id = resolve_label(angle, tables.angles) if angle is not None else None
    fmt_slug = resolve_label(fmt, tables.formats) if fmt is not None else None
    words = [w for w in str(query or '').lower().split()] if query else []
    vf_key = str(vf).strip().lower() if vf is not None else None
    vf_norm = vf_key.replace('-', ' ').replace('_', ' ') if vf_key is not None else None
    category_key = str(category).strip().lower() if category is not None else None
    season_key = str(season).strip().lower() if season is not None else None
    offer_key = str(offer).strip().lower() if offer is not None else None

    out = []
    for row in rows:
        sample = bool(row.get('sample'))
        if niches == 'ours' and sample:
            continue
        if niches == 'other' and not sample:
            continue
        if media == 'image' and row.get('media') not in ('image', 'carousel'):
            continue
        if media == 'video' and row.get('media') != 'video':
            continue
        if direction_id is not None and direction_id not in (row.get('directions') or []):
            continue
        if angle_id is not None and angle_id not in (row.get('angles') or []):
            continue
        if fmt_slug is not None and fmt_slug not in (row.get('formats') or []):
            continue
        if vf_key is not None:
            if row.get('source') == 'runneth':
                tags = [str(t).lower().replace('-', ' ').replace('_', ' ') for t in (row.get('tags') or [])]
                if vf_norm not in tags:
                    continue
            else:
                tokens = [str(t).lower() for t in (row.get('vf') or row.get('formats') or [])]
                if vf_key not in tokens:
                    continue
        if category_key is not None and category_key not in str(row.get('category') or '').lower():
            continue
        if season_key is not None and str(row.get('season') or '').lower() != season_key:
            continue
        if offer_key is not None:
            offers = [str(item).lower() for item in (row.get('offers') or [])]
            if offer_key not in offers:
                continue
        if fit is not None:
            if (row.get('fit') or '') != fit:
                continue
        elif row.get('source') == 'library' and not any_fit and row.get('fit') == 'no':
            continue
        if brand and brand.lower() not in str(row.get('brand') or '').lower():
            continue
        if min_days is not None and (row.get('days') or 0) < min_days:
            continue
        if live is not None and bool(row.get('live')) != bool(live):
            continue
        if kept is not None and bool(row.get('kept')) != bool(kept):
            continue
        if medium is not None and (row.get('medium') or row.get('format')) != medium:
            continue
        if words:
            haystack = _text(row, 'hook', 'summary', 'mechanic', 'brand', 'looks_like', 'snippet', 'category')
            haystack += ' ' + ' '.join(str(item) for item in (row.get('tags') or []))
            if not (row.get('meaning') or 0) > 0 and not all(word in haystack for word in words):
                continue
            if row.get('source') == 'runneth':
                row['match_share'] = sum(1 for word in words if word in haystack) / len(words)
        out.append(row)
    return out


# ------------------------------------------------------------------ ranking

def plural(n, one, few, many):
    """Russian plural form for a count: 1 день, 2 дня, 5 дней, 11 дней, 21 день."""
    n = abs(int(n or 0))
    if n % 100 in (11, 12, 13, 14):
        return many
    if n % 10 == 1:
        return one
    if n % 10 in (2, 3, 4):
        return few
    return many


def _query_mode(rows) -> bool:
    return any(row.get('meaning') is not None for row in rows)


def score(row, *, query=False) -> float:
    """Higher is better. Longevity is capped at 180 days, copies at 10, meaning 0..1.

    Own creatives rank by purchases (capped at 20) and being live; everyone else by
    meaning, longevity, being live and copies. A meaning query shifts the weight to meaning.
    """
    if row.get('source') == 'own':
        purchases_part = min(float(row.get('purchases') or 0), 20) / 20
        alive = 1.0 if row.get('live') else 0.0
        return 0.7 * purchases_part + 0.3 * alive
    if row.get('source') == 'library':
        base = 0.6 if row.get('favorite') else 0.3
        return base + 0.4 * float(row.get('meaning') or 0)
    if row.get('source') == 'runneth':
        base = 0.3 if row.get('active') else 0.1
        return base + 0.7 * float(row.get('match_share') or 0)
    longevity = min(row.get('days') or 0, 180) / 180
    alive = 1.0 if row.get('live') else 0.0
    copies = min(row.get('copies') or 1, 10) / 10
    meaning = float(row.get('meaning') or 0)
    if query:
        return 0.75 * meaning + 0.15 * longevity + 0.05 * alive + 0.05 * copies
    return 0.45 * meaning + 0.35 * longevity + 0.1 * alive + 0.1 * copies


def why(row) -> str:
    """Measured facts first, then the match; never a claim about profit."""
    if row.get('source') == 'library':
        parts = ['пример вида ' + str((row.get('vf') or row.get('formats') or [''])[0] or 'формат')]
        season = row.get('season')
        if season:
            parts.append(SEASON_RU.get(str(season).lower(), str(season)))
        if row.get('favorite'):
            parts.append('любимое Alysha')
        return ', '.join(parts)
    if row.get('source') == 'runneth':
        parts = ['библиотека Runneth']
        if row.get('active'):
            parts.append('активна')
        if row.get('category'):
            parts.append(str(row['category']))
        for tag in row.get('tags') or []:
            parts.append(str(tag))
        return ', '.join(parts)
    if row.get('source') == 'own':
        parts = ['%d %s' % (row.get('purchases') or 0, plural(row.get('purchases') or 0, 'покупка', 'покупки', 'покупок'))]
        if row.get('cpa'):
            parts.append('CPA $%g' % row['cpa'])
        if row.get('live'):
            parts.append('живой')
    else:
        parts = []
        if row.get('days') is not None:
            parts.append('держит %d %s' % (row['days'], plural(row['days'], 'день', 'дня', 'дней')))
        if row.get('copies'):
            parts.append('%d %s' % (row['copies'], plural(row['copies'], 'копия', 'копии', 'копий')))
        if row.get('live'):
            parts.append('живой')
    facts = ', '.join(parts)
    if row.get('meaning') and row.get('snippet'):
        match = 'совпало: ' + str(row['snippet'])[:80]
        return (facts + '; ' + match) if facts else match
    if not facts:
        return row.get('summary') or 'без измеренных фактов'
    return facts


def _phash_near(a, b, distance=6):
    if not a or not b or len(str(a)) != 16 or len(str(b)) != 16:
        return False
    try:
        return (int(str(a), 16) ^ int(str(b), 16)).bit_count() <= distance
    except ValueError:
        return False


def _duplicate(row, kept):
    if _hex(row.get('phash')) and any(_phash_near(row.get('phash'), k.get('phash')) for k in kept):
        return True
    if row.get('source') == 'own':
        return False
    hook = str(row.get('hook') or '').strip().lower()
    return bool(hook) and any(str(k.get('hook') or '').strip().lower() == hook for k in kept)


def _first_format(row):
    """The token a row is grouped by: its first vf, its first format, or its first tag."""
    tokens = row.get('formats') or row.get('vf') or []
    if tokens:
        return tokens[0]
    tags = row.get('tags') or []
    return tags[0] if tags else None


def pick(rows, *, limit=12, per_brand=2, per_format=3, query=None) -> list[dict]:
    """Varied, deterministic short list: score desc, limited per brand and per first format.

    Near-duplicate phash and equal hooks are skipped; our own creatives keep their shared
    headlines and are only limited by id and phash. When the rows come from two or more sources,
    a first pass takes up to ceil(limit / sources) from each source, then fills up by score.
    A second pass refills ignoring only the per-format cap when the first pass leaves fewer than
    limit rows.
    """
    use_query = _query_mode(rows) if query is None else bool(query)
    ordered = sorted(rows, key=lambda row: (-score(row, query=use_query), str(row.get('id'))))
    brands, formats = {}, {}
    kept = []

    def allowed(row, use_format):
        brand = row.get('brand')
        if row.get('source') != 'own' and brand and brands.get(brand, 0) >= per_brand:
            return False
        first = _first_format(row)
        if use_format and first and formats.get(first, 0) >= per_format:
            return False
        return True

    def take(row, use_format):
        brand = row.get('brand')
        if brand:
            brands[brand] = brands.get(brand, 0) + 1
        first = _first_format(row)
        if first:
            formats[first] = formats.get(first, 0) + 1
        out = dict(row)
        out['score'] = round(score(row, query=use_query), 3)
        out['why'] = why(row)
        kept.append(out)

    def fresh(row):
        return not any(kept_row.get('id') == row.get('id') for kept_row in kept)

    sources = {row.get('source') for row in ordered}
    if len(sources) >= 2:
        quota = math.ceil(limit / len(sources))
        per_source = {}
        for row in ordered:
            if len(kept) >= limit:
                break
            source = row.get('source')
            if per_source.get(source, 0) >= quota:
                continue
            if not fresh(row) or not allowed(row, True) or _duplicate(row, kept):
                continue
            take(row, True)
            per_source[source] = per_source.get(source, 0) + 1

    for use_format in (True, False):
        if len(kept) >= limit:
            break
        for row in ordered:
            if len(kept) >= limit:
                break
            if not fresh(row):
                continue
            if not allowed(row, use_format):
                continue
            if _duplicate(row, kept):
                continue
            take(row, use_format)
    return kept


# ------------------------------------------------------------------ HTML sheet

def _default_thumb(path):
    try:
        try:
            from . import reference_measure
        except ImportError:  # pragma: no cover
            import reference_measure
        data, mime = reference_measure.prepare_image(path, 360)
        return 'data:%s;base64,%s' % (mime, base64.b64encode(data).decode())
    except Exception:  # noqa: BLE001 - a missing picture never breaks the sheet
        return ''


# `Формат` means the project's list of 39; saved pages get `Вид` from their own vocabulary.
SOURCE_WORD = {'adradar': 'конкурент', 'own': 'наш', 'library': 'библиотека', 'runneth': 'Runneth'}


def _view_label(row):
    """The view label of a row: Вид for saved pages, Формат only for the competitor base."""
    if row.get('source') in ('library', 'runneth'):
        return 'Вид:', [str(value) for value in (row.get('vf') or row.get('tags') or [])]
    return 'Формат:', [str(value) for value in (row.get('formats_ru') or [])]


def _card_html(row, thumb):
    path = row.get('still')
    image = ''
    if path:
        try:
            uri = thumb(path)
        except Exception:  # noqa: BLE001
            uri = ''
        if uri:
            image = '<img class="pic" src="%s" alt="">' % html.escape(uri, quote=True)
    elif row.get('url'):
        url = html.escape(str(row['url']), quote=True)
        if row.get('media') == 'video':
            image = '<video class="pic" src="%s#t=1" preload="metadata" controls></video>' % url
        else:
            image = '<img class="pic" src="%s" alt="">' % url
    facts = why(row)
    measure = facts
    duration = ''
    if row.get('media') == 'video' and row.get('duration_sec'):
        duration = ', %g с' % float(row['duration_sec'])
    meta = '%s%s' % (html.escape(str(row.get('media') or '')), html.escape(duration))
    brand = html.escape(str(row.get('brand') or 'без бренда'))
    source_word = SOURCE_WORD.get(str(row.get('source') or ''))
    if source_word:
        brand += ' · ' + html.escape(source_word)
    label, values = _view_label(row)
    lines = [
        '<figure class="card">', image,
        '<figcaption>',
        '<div class="brand">%s</div>' % brand,
        '<div class="facts">%s</div>' % html.escape(measure),
        '<div class="meta">%s</div>' % meta,
    ]
    if values:
        lines.append('<div class="labels">%s %s</div>' % (html.escape(label), html.escape(', '.join(values))))
    lines += [
        '<div class="labels">Направление: %s</div>' % html.escape(', '.join(row.get('directions_ru') or [])),
        '<div class="labels">Угол: %s</div>' % html.escape(', '.join(row.get('angles_ru') or [])),
        '<div class="hook">%s</div>' % html.escape(str(row.get('hook') or '')),
        '<code class="take">python factory.py reference take %s</code>' % html.escape(str(row.get('id') or '')),
        '</figcaption>', '</figure>',
    ]
    return '\n'.join(lines)


def sheet_html(rows, *, title, thumb=None) -> str:
    """A single self-contained HTML page with one card per row; any thumb failure is silent."""
    thumb = thumb or _default_thumb
    cards = '\n'.join(_card_html(row, thumb) for row in rows)
    return """<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%s</title>
<style>
:root { --bg: #f6f6f4; --fg: #1b1b1b; --muted: #5c5c5c; --card: #ffffff; --line: #dcdcd8; }
@media (prefers-color-scheme: dark) {
  :root { --bg: #15161a; --fg: #ececec; --muted: #a5a5a5; --card: #1e2026; --line: #33353d; }
}
body { background: var(--bg); color: var(--fg); font: 15px/1.45 system-ui, sans-serif; margin: 0; padding: 16px; }
h1 { font-size: 20px; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 14px; }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 10px; margin: 0; overflow: hidden; }
.card .pic { display: block; width: 100%%; height: 260px; object-fit: contain; background: var(--bg); }
figcaption { padding: 10px; }
.brand { font-weight: 600; }
.facts { color: var(--muted); }
.meta, .labels, .why { color: var(--muted); font-size: 13px; }
.hook { margin: 6px 0; }
.take { display: block; margin-top: 8px; padding: 4px 6px; background: var(--bg); border: 1px solid var(--line);
        border-radius: 6px; user-select: all; font-size: 12px; overflow-wrap: anywhere; }
</style>
</head>
<body>
<h1>%s</h1>
<div class="grid">
%s
</div>
</body>
</html>
""" % (html.escape(title), html.escape(title), cards)
