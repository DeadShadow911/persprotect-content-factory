"""Что сильнее держится у конкурентов по оценкам AdHeart. Только чтение базы AdRadar, поиски AdHeart не тратятся.

Оценка general ставит сам AdHeart: это сигнал, а не доказательство прибыли. Данные только по доменам из нашего сбора: чужие ниши здесь не видны.
"""
from __future__ import annotations

import collections
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ADRADAR = ROOT.parents[1] / 'adradar'
DB = ADRADAR / 'data' / 'adradar.sqlite'
LABELS = ROOT / 'presets' / 'labels_standard.json'
SQL = """select a.ad_id,a.is_active,a.library_url,a.raw,a.asset_id,b.canonical_name,s.still_path,
 (select value_id from creative_dna_labels l where l.asset_id=a.asset_id and l.dim='format' and l.rank=0),
 (select carrier from creative_dna n where n.asset_id=a.asset_id)
 from ads a left join brands b on b.id=a.brand_id left join assets s on s.asset_id=a.asset_id
 where a.raw like '%"adheart"%' and a.is_active=1"""


def load(db=DB):
    con = sqlite3.connect(f'file:{Path(db).as_posix()}?mode=ro', uri=True)
    try:
        rows = con.execute(SQL).fetchall()
    finally:
        con.close()
    out = []
    for ad, _, url, raw, asset, brand, still, fmt, carrier in rows:
        heart = (json.loads(raw) or {}).get('adheart') or {}
        badges = heart.get('badges') or {}
        if carrier and fmt and badges.get('general') is not None:
            out.append(dict(ad=ad, url=url, asset=asset, brand=brand, still=still, format=fmt, carrier=carrier, score=float(badges['general']), days=heart.get('active_days') or 0, hooks=heart.get('hooks') or []))
    return out


def rank(ads, min_ads=5):
    """По типу креатива и формату: сколько объявлений, средняя оценка, лучшие образцы разных брендов. Меньше min_ads считается шумом."""
    groups = collections.defaultdict(list)
    for a in ads:
        groups[(a['carrier'], a['format'])].append(a)
    rows = []
    for (carrier, fmt), items in groups.items():
        if len(items) < min_ads:
            continue
        best, seen = [], set()
        for a in sorted(items, key=lambda x: -x['score']):
            if a['brand'] not in seen:
                seen.add(a['brand'])
                best.append(a)
        rows.append(dict(carrier=carrier, format=fmt, ads=len(items), brands=len({a['brand'] for a in items}), score=round(sum(a['score'] for a in items) / len(items), 1), best=best[:4]))
    return sorted(rows, key=lambda r: -r['score'])


def hooks(ads):
    return collections.Counter(h for a in ads for h in a['hooks']).most_common()


def cmd_trends(a):
    if not Path(a.db).exists():
        print('нет базы AdRadar: ' + str(a.db), file=sys.stderr)
        return 3
    ads = load(a.db)
    rows = rank(ads, a.min_ads)
    names = json.loads(LABELS.read_text(encoding='utf-8'))['formats']
    if a.json:
        print(json.dumps(dict(ads=len(ads), rows=rows, hooks=hooks(ads)), ensure_ascii=False, indent=1))
        return 0
    print(f'Живых объявлений с оценкой AdHeart: {len(ads)}. Оценка — сигнал сервиса, а не прибыль; только наши конкуренты.')
    for r in rows:
        print(f'{r["carrier"]} · {names.get(r["format"], r["format"])}: оценка {r["score"]}, объявлений {r["ads"]}, брендов {r["brands"]}, лучший {r["best"][0]["brand"]}')
    return 0


def register(actions):
    p = actions.add_parser('trends', help='which formats score highest in AdHeart among our competitors; read only, spends no AdHeart searches')
    p.add_argument('--min-ads', type=int, default=5, help='ignore groups with fewer live ads')
    p.add_argument('--db', default=str(DB), help='AdRadar database')
    p.add_argument('--json', action='store_true', help='machine-readable output')
    p.set_defaults(fn=cmd_trends)
