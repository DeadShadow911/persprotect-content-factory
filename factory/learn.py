# -*- coding: utf-8 -*-
"""Learning loop: what worked in the ads → the studio's recommendations (what to make next and why).

learn sync    read-only network: PostHog (Meta per ad, all time + weeks), the admin tag registry (/admin/creatives-p), admin
              creatives/stats (Stripe) and the competitor monitor's winners → state/learn/snapshot-<date>.json + latest.json
learn report  offline: concepts with the CP book score (Result 1–5) and their best file version; tag slices measured per FILE
              with the number of independent concepts, the leading concept's share, CPA without it, and tag coverage
learn next    offline: the 70/30 plan (Max 05.10) — own concepts with CP score 4 → 3 → 2, competitor scam / scam-calls winners,
              untested dossier angles as a reserve
learn show    offline: one concept or file

Honesty rules (Codex REVIEW-35): numbers are Meta pixel purchases from PostHog (the source the project judges ads by, Max
19.09); a tag slice is an observation, never a cause — «повторяется на N концептах» only says it holds on several independent
concepts without the leader, not that it transfers; a corrected copy of a winner is a new hypothesis and does not inherit its CPA. Nothing here
changes the planner's hook queue: the studio shows this evidence next to its options, the human decides.

Money and writes: none. The only network is reading (admin GET, PostHog query) in `learn sync`. Writes only state/learn/.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("FACTORY_PROJECT_ROOT") or HERE.parent)  # the project root: scripts/, competitors/, outputs/
sys.path.insert(0, str(HERE))
from core import EXIT_ARGS, EXIT_RESULTS, now_iso, read_json, signal_from_stats, write_json  # noqa: E402

DASH = "—"
SCHEMA = 2
KEEP_SNAPSHOTS = 10
STALE_DAYS = 3
DIMS = ("quiz", "angle", "pain", "hook_type", "exec_format", "style", "emotion", "persona", "has_face", "text_density",
        "offer", "cta_type", "media_type")
DIM_RU = {"quiz": "направление (квиз)", "angle": "угол (тег)", "pain": "боль", "hook_type": "тип хука", "exec_format": "формат исполнения",
          "style": "стиль", "emotion": "эмоция рекламы", "persona": "аудитория", "has_face": "есть лицо", "text_density": "объём текста",
          "offer": "оффер", "cta_type": "CTA", "media_type": "видео/статика"}
# CS.ALIASES of sheets/concept_sync.gs: Guardio copies whose file names do not follow PP_<number>.
ALIASES = (("GW3b", ("pp_gw_husband_joke",)), ("GW8a", ("pp_gw8a",)), ("GW18", ("pp_gw_wasthisyou",)), ("GW8b", ("pp_gw_casting",)))
PP_RE = re.compile(r"^\s*PP_(\d+)(?=$|[-_.\s(])", re.I)
FACTORY_RE = re.compile(r"\b((?:AIF|VIV)_\d{3,}_v\d+)(?:_(1x1|9x16|4x5|3x4))?", re.I)
EXT_RE = re.compile(r"\.(mp4|mov|m4v|png|jpe?g|webp|gif)$", re.I)
PASSED = ("2", "3", "4", "5")


# ---------------------------------------------------------------- config

def learn_map(preset_dir: Path = HERE / "presets") -> dict:
    return json.loads((preset_dir / "learn_map.json").read_text(encoding="utf-8"))


def criteria(preset_dir: Path = HERE / "presets") -> dict:
    return json.loads((preset_dir / "criteria.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- names

def norm_name(name) -> str:
    """Ad name / Drive title → join key: NFKC, lower case, no extension, no ' (1)' copy suffix."""
    s = unicodedata.normalize("NFKC", str(name or "")).strip().lower()
    s = EXT_RE.sub("", s).strip()
    s = re.sub(r"\s*\(\d+\)$", "", s).strip()
    return EXT_RE.sub("", s).strip()


def concept_id_of(name):
    """Port of conceptIdOf (sheets/concept_sync.gs): PP_036_v3.mp4 → PP_036, PP_38-100_… → PP_38 (leading zeros matter),
    Guardio copies by prefix (whole prefix, then end or a separator). None when the name follows no scheme."""
    m = PP_RE.match(str(name or ""))
    if m:
        return "PP_" + m.group(1)
    s = str(name or "").strip().lower()
    for cid, prefixes in ALIASES:
        for p in prefixes:
            if s.startswith(p) and re.match(r"^($|[-_.\s(])", s[len(p):]):
                return cid
    return None


def factory_id_of(name):
    """AIF_039_v9_1x1.png → 'AIF_039_v9_1x1' (or 'AIF_039_v9' without a ratio); VIV_… the same; None otherwise."""
    m = FACTORY_RE.search(str(name or ""))
    if not m:
        return None
    base = re.sub(r"_v(\d+)$", r"_v\1", m.group(1).upper().replace("_V", "_v"))
    return f"{base}_{m.group(2)}" if m.group(2) else base


def group_key(name):
    """Concept a file belongs to: a PP/alias id, a factory item id, or OTHER:<name> (kept, so no spend is silently dropped)."""
    return concept_id_of(name) or factory_id_of(name) or ("OTHER:" + norm_name(name))


def kind_of(key: str) -> str:
    if key.startswith("PP_"):
        return "pp"
    if key.startswith(("AIF_", "VIV_")):
        return "factory"
    if key.startswith("OTHER:"):
        return "other"
    return "alias"


# ---------------------------------------------------------------- metrics and the CP score

def aggregate(rows) -> dict:
    """Port of aggregate() in concept_sync.gs (plus revenue)."""
    m = dict(spend=0.0, impressions=0.0, clicks=0.0, leads=0.0, purchases=0.0, revenue=0.0, n_ads=len(rows), first_day="", last_day="")
    for a in rows:
        for k in ("spend", "impressions", "clicks", "leads", "purchases", "revenue"):
            m[k] += float(a.get(k) or 0)
        fd, ld = a.get("first_day") or "", a.get("last_day") or ""
        if fd and (not m["first_day"] or fd < m["first_day"]):
            m["first_day"] = fd
        if ld and ld > m["last_day"]:
            m["last_day"] = ld
    m["spend"] = round(m["spend"] * 100) / 100
    m["purchases"] = int(round(m["purchases"]))
    m["cpa"] = m["spend"] / m["purchases"] if m["purchases"] else None
    m["cpc"] = m["spend"] / m["clicks"] if m["clicks"] else None
    m["cpl"] = m["spend"] / m["leads"] if m["leads"] else None
    m["ctr"] = m["clicks"] / m["impressions"] if m["impressions"] else None
    m["cpm"] = m["spend"] / m["impressions"] * 1000 if m["impressions"] else None
    return m


def _money(v):
    return "—" if v is None else f"${v:,.2f}".replace(",", " ")


def score_result(m: dict, rule: dict) -> dict:
    """Port of scoreResult (sheets/concept_sync.gs, rule of Max 21.09.2026) — the CP book score: '1' missed the benchmarks;
    '2'–'5' passed, step by spend; '—' not launched or too little data. CPA decides: with purchases at CPA ≤ max_cpa expensive
    CPC/lead are only warnings. NB: '2' can be one purchase — it is the CP score, not the factory winner criterion."""
    spend = m.get("spend") or 0
    if spend <= 0:
        return dict(score=DASH, fails=[], warns=[], reason="не запускался")

    def over(v, lim):
        return spend >= lim if v is None else v > lim

    soft = []
    if over(m.get("cpc"), rule["max_cpc"]):
        soft.append(f"CPC {_money(m.get('cpc'))} > ${rule['max_cpc']}")
    if over(m.get("cpl"), rule["max_cpl"]):
        soft.append(f"Cost/Lead {_money(m.get('cpl'))} > ${rule['max_cpl']}")
    if rule.get("max_cpm") and m.get("cpm") is not None and m["cpm"] > rule["max_cpm"]:
        soft.append(f"CPM {_money(m.get('cpm'))} > ${rule['max_cpm']}")
    if (m.get("purchases") or 0) > 0:
        if m["cpa"] > rule["max_cpa"]:
            return dict(score="1", fails=[f"CPA {_money(m['cpa'])} > ${rule['max_cpa']}"] + soft, warns=[], reason="мимо бенчмарков")
        tier = next((t for t in rule["tiers"] if spend > t[0]), rule["tiers"][-1])
        return dict(score=str(tier[1]), fails=[], warns=soft, reason=f"CPA в бенчмарке, расход ${round(spend)}")
    if spend >= rule["max_cpa"]:
        return dict(score="1", fails=[f"0 покупок при ${spend:.2f} ≥ ${rule['max_cpa']}"] + soft, warns=[], reason="мимо бенчмарков")
    if spend >= rule["min_spend_early"] and soft:
        return dict(score="1", fails=soft, warns=[], reason="ранние сигналы мимо бенчмарков")
    return dict(score=DASH, fails=[], warns=soft, reason=f"мало данных: ${spend:.2f}, 0 покупок")


# ---------------------------------------------------------------- weeks: change of observed metrics

def week_start(day: str) -> str:
    d = dt.date.fromisoformat(day[:10])
    return (d - dt.timedelta(days=d.weekday())).isoformat()


def trend_of(weeks: dict, today: str, cfg: dict) -> dict:
    """The last `weeks` complete weeks against the complete weeks BEFORE them (non-overlapping windows). An observed change of
    metrics, not a proven cause: budget, GEO, variations and the funnel move at the same time («усталость» is a hypothesis)."""
    n, ratio, min_spend = cfg.get("weeks", 2), cfg.get("cpa_ratio", 1.5), cfg.get("min_spend", 150)
    current = dt.date.fromisoformat(week_start(today))
    recent = {(current - dt.timedelta(weeks=i)).isoformat() for i in range(1, n + 1)}
    r_sp = sum(v[0] for w, v in weeks.items() if w in recent)
    r_pu = sum(v[1] for w, v in weeks.items() if w in recent)
    e_sp = sum(v[0] for w, v in weeks.items() if w < min(recent))
    e_pu = sum(v[1] for w, v in weeks.items() if w < min(recent))
    out = dict(recent_weeks=sorted(recent), recent=dict(spend=round(r_sp, 2), purchases=int(r_pu), cpa=(r_sp / r_pu if r_pu else None)),
               earlier=dict(spend=round(e_sp, 2), purchases=int(e_pu), cpa=(e_sp / e_pu if e_pu else None)))
    if r_sp == 0:
        out["state"] = "не крутится"
    elif r_sp < min_spend or e_pu < 5:
        out["state"] = "мало данных"
    elif r_pu == 0 or (out["recent"]["cpa"] or 0) > ratio * out["earlier"]["cpa"]:
        out["state"] = "ухудшение"
    elif out["recent"]["cpa"] < out["earlier"]["cpa"] / ratio:
        out["state"] = "улучшение"
    else:
        out["state"] = "держится"
    return out


# ---------------------------------------------------------------- analysis

def _tag_value(rec, dim):
    if dim == "quiz":
        return rec.get("quiz")
    if dim == "media_type":
        return rec.get("media_type")
    v = (rec.get("tags") or {}).get(dim)
    if isinstance(v, bool):
        return "да" if v else "нет"
    return None if v in ("", "not_specified") else v


def snapshot_hash(snap) -> str:
    return hashlib.sha256(json.dumps(snap, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def analyze(snap: dict, preset_dir: Path = HERE / "presets", state_dir: Path | None = None) -> dict:
    """Files (an ad name merged over its placements) → concepts. Tags stay on the file that carries them."""
    cfg, crit = learn_map(preset_dir), criteria(preset_dir)
    rule = crit["cp_result"]
    today = snap.get("date") or now_iso()[:10]
    raw_ads = [a for a in snap.get("ads") or [] if a.get("name")]
    ads, seen_ids, dup = [], set(), 0
    for a in raw_ads:  # one row per ad id: a repeated id would be counted twice (Codex fix-review, impl #8)
        if a.get("id") and a["id"] in seen_ids:
            dup += 1
            continue
        seen_ids.add(a.get("id"))
        ads.append(a)
    check = ((snap.get("sources") or {}).get("posthog") or {}).get("check") or dict(check_posthog(ads, snap.get("weekly") or []), recomputed=True)
    completeness = dict(check=check, duplicate_ad_ids=dup)
    reg = {}
    for r in snap.get("registry") or []:
        reg.setdefault(norm_name(r.get("name")), r)
    tags_ok = bool((snap.get("sources") or {}).get("admin", {}).get("ok")) and bool(reg)
    by_ad = {}
    files = defaultdict(list)
    for a in ads:
        files[norm_name(a["name"])].append(a)
        by_ad[a.get("id")] = norm_name(a["name"])
    weekly = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0]))
    for w in snap.get("weekly") or []:
        f = by_ad.get(w.get("ad_id"))
        if f is None:
            continue
        cell = weekly[f][str(w.get("week"))[:10]]
        cell[0] += float(w.get("spend") or 0)
        cell[1] += float(w.get("purchases") or 0)
    file_rows = []
    for key, rows in files.items():
        m = aggregate(rows)
        if m["spend"] <= 0 and not m["purchases"]:
            continue
        rec = reg.get(key)
        name = max(rows, key=lambda r: float(r.get("spend") or 0))["name"]
        file_rows.append(dict(
            key=key, name=name, concept=group_key(name), placements=len(rows), spend=m["spend"], purchases=m["purchases"], cpa=m["cpa"],
            clicks=m["clicks"], leads=m["leads"], impressions=m["impressions"], first_day=m["first_day"], last_day=m["last_day"],
            active=any(str(r.get("status") or "").upper() == "ACTIVE" and (r.get("last_day") or "") >= _days_ago(today, 3) for r in rows),
            tags={d: _tag_value(rec, d) for d in DIMS} if rec else {}, tagged=bool(rec),
            hook_text=((rec or {}).get("tags") or {}).get("hook_text"), first_scene=((rec or {}).get("tags") or {}).get("first_scene"),
            summary=((rec or {}).get("tags") or {}).get("summary"),
            weeks={w: (round(v[0], 2), int(round(v[1]))) for w, v in sorted(weekly[key].items())}))
    concepts = []
    by_concept = defaultdict(list)
    for f in file_rows:
        by_concept[f["concept"]].append(f)
    for cid, fs in by_concept.items():
        m = aggregate(fs)
        m["n_ads"] = sum(f["placements"] for f in fs)
        weeks = defaultdict(lambda: [0.0, 0])
        for f in fs:
            for w, (sp, pu) in f["weeks"].items():
                weeks[w][0] += sp
                weeks[w][1] += pu
        versions = sorted(fs, key=lambda f: (-f["purchases"], f["cpa"] or 1e9, -f["spend"]))
        best = versions[0]
        tag_mix = {}
        for d in DIMS:
            mix = defaultdict(float)
            for f in fs:
                v = f["tags"].get(d)
                if v is not None:
                    mix[str(v)] += f["spend"]
            total = sum(mix.values())
            if total:
                top = max(mix.items(), key=lambda kv: kv[1])
                tag_mix[d] = dict(value=top[0] if top[1] / total >= 0.67 else "mixed",
                                  shares={k: round(v / total, 2) for k, v in sorted(mix.items(), key=lambda kv: -kv[1])})
        quiz = (best["tags"] or {}).get("quiz") or (tag_mix.get("quiz") or {}).get("value")
        concepts.append(dict(
            id=cid, kind=kind_of(cid), spend=m["spend"], purchases=m["purchases"], cpa=m["cpa"], clicks=m["clicks"], leads=m["leads"], impressions=m["impressions"],
            n_ads=m["n_ads"], n_files=len(fs), first_day=m["first_day"], last_day=m["last_day"], active=any(f["active"] for f in fs),
            cp_score=score_result(m, rule), signal=signal_from_stats(dict(spend=m["spend"], purchases=m["purchases"], cpa=m["cpa"]), crit),
            trend=trend_of({w: tuple(v) for w, v in weeks.items()}, today, cfg.get("fatigue", {})),
            best_version=dict(name=best["name"], spend=best["spend"], purchases=best["purchases"], cpa=best["cpa"], tags=best["tags"],
                              hook_text=best["hook_text"], first_scene=best["first_scene"], summary=best["summary"]),
            versions=[dict(name=f["name"], spend=f["spend"], purchases=f["purchases"], cpa=f["cpa"], active=f["active"]) for f in versions[:8]],
            tag_mix=tag_mix, files_tagged=sum(1 for f in fs if f["tagged"]),
            factory_angle=cfg["quiz_to_angle"].get(quiz) or cfg["pain_to_angle"].get((best["tags"] or {}).get("pain"))))
    concepts.sort(key=lambda c: (-c["spend"], c["id"]))
    tot_spend = sum(f["spend"] for f in file_rows)
    tot_buys = sum(f["purchases"] for f in file_rows)
    tagged_spend = sum(f["spend"] for f in file_rows if f["tagged"])
    global_cpa = tot_spend / tot_buys if tot_buys else None
    cp_of = {c["id"]: c["cp_score"]["score"] for c in concepts}
    slices = {d: tag_slice(file_rows, d, global_cpa, cfg, cp_of) for d in DIMS} if tags_ok else {}
    return dict(
        schema=SCHEMA, date=today, observed_at=snap.get("observed_at"), sources=snap.get("sources", {}), snapshot_sha256=snapshot_hash(snap),
        totals=dict(spend=round(tot_spend, 2), purchases=tot_buys, cpa=global_cpa, ads=len(ads), files=len(file_rows), concepts=len(concepts),
                    tagged_files=sum(1 for f in file_rows if f["tagged"]), tagged_spend_share=(tagged_spend / tot_spend if tot_spend else 0)),
        tags_ok=tags_ok, completeness=completeness, concepts=concepts, files=file_rows, slices=slices, factory_items=factory_items(concepts, state_dir),
        competitors=snap.get("competitors") or {}, stale=is_stale(snap))


def _days_ago(day: str, n: int) -> str:
    return (dt.date.fromisoformat(day[:10]) - dt.timedelta(days=n)).isoformat()


def tag_slice(files, dim, global_cpa, cfg, cp_of):
    """One row per tag value, measured over the FILES that carry it (a winner's tags are not lent to its losing siblings).
    Independence is counted in concepts: the label says whether the value holds without its leading concept."""
    k = cfg.get("smoothing_k", 5)
    share_cap = cfg.get("concentration_share", 0.6)
    rows = defaultdict(list)
    for f in files:
        v = f["tags"].get(dim)
        if v is not None:
            rows[str(v)].append(f)
    out = []
    for v, fs in rows.items():
        sp = sum(f["spend"] for f in fs)
        pu = sum(f["purchases"] for f in fs)
        per_c = defaultdict(lambda: [0.0, 0])
        for f in fs:
            per_c[f["concept"]][0] += f["spend"]
            per_c[f["concept"]][1] += f["purchases"]
        lead_id, (lead_sp, lead_pu) = max(per_c.items(), key=lambda kv: (kv[1][1], kv[1][0]))
        share = (lead_pu / pu) if pu else (lead_sp / sp if sp else 0)
        rest_sp, rest_pu = sp - lead_sp, pu - lead_pu
        with_buys = sum(1 for c in per_c.values() if c[1])
        passed = sum(1 for cid in per_c if cp_of.get(cid) in PASSED)
        if with_buys >= 3 and rest_pu >= 10 and share <= share_cap:
            label = f"повторяется на {with_buys} концептах"
        elif pu and share > share_cap:
            label = f"держится на {lead_id}"
        elif pu:
            label = "мало независимых данных"
        else:
            label = "нет покупок"
        out.append(dict(value=v, files=len(fs), concepts=len(per_c), with_purchases=with_buys, passed=passed, spend=round(sp, 2),
                        purchases=pu, cpa=(sp / pu if pu else None), cpa_without_leader=(rest_sp / rest_pu if rest_pu else None),
                        leader=lead_id, leader_share=round(share, 3), smoothed_cpa=((sp + k * global_cpa) / (pu + k) if global_cpa else None),
                        label=label))
    # Compare like with like: CPA without the leading concept (a one-concept value falls back to its own CPA), no purchases last.
    def key(r):
        v = r["cpa_without_leader"] if r["cpa_without_leader"] is not None else r["cpa"]
        return (r["label"] == "нет покупок", v if v is not None else 1e9, -r["spend"])
    out.sort(key=key)
    return out


def slice_row(analysis, dim, value):
    for r in (analysis.get("slices") or {}).get(dim) or []:
        if r["value"] == str(value):
            return r
    return None


def factory_items(concepts, state_dir):
    """Factory files that reached the ads (ad name = file name): numbers joined to the item's concept, hook and axes."""
    out = []
    reg = read_json(Path(state_dir) / "registry.json", {"items": {}}) if state_dir else {"items": {}}
    items = reg.get("items") or {}
    for c in concepts:
        if c["kind"] != "factory":
            continue
        rec = items.get(c["id"]) or next((v for k, v in items.items() if k.startswith(c["id"] + "_")), None)
        out.append(dict(id=c["id"], spend=c["spend"], purchases=c["purchases"], cpa=c["cpa"], cp_score=c["cp_score"]["score"],
                        concept_ref=(rec or {}).get("concept_ref"), hook_id=(rec or {}).get("hook_id"),
                        axes={k: (rec or {}).get(k) for k in ("emotion", "scene", "persona", "format", "style", "archetype", "formula", "ratio")},
                        known=bool(rec)))
    return out


def _norm_text(s):
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKC", str(s or "")).casefold()).strip()


def hook_evidence(analysis, text, min_len=12):
    """Files whose admin-tagged on-screen hook text IS this hook (the same words, punctuation and case aside). A longer text that
    merely starts with it is a different creative and stays unknown (Codex REVIEW-35 #5, impl #8). Returns {files, concepts, spend,
    purchases, cpa} or None. The tag text comes from the admin's AI tagger — an observation, not a verified identity."""
    want = _norm_text(text)
    if len(want) < min_len:
        return None
    hits = [f for f in analysis.get("files") or [] if f.get("hook_text") and _norm_text(f["hook_text"]) == want]
    if not hits:
        return None
    sp = sum(f["spend"] for f in hits)
    pu = sum(f["purchases"] for f in hits)
    return dict(files=[f["name"] for f in sorted(hits, key=lambda f: -f["purchases"])][:6], concepts=sorted({f["concept"] for f in hits}),
                spend=round(sp, 2), purchases=pu, cpa=(sp / pu if pu else None))


# ---------------------------------------------------------------- the plan (70/30)

def dossier_status():
    """None when the dossier index reads; otherwise a human reason (the plan then says that bans and angles are missing)."""
    try:
        import dossier
        dossier.angles()
        return None
    except Exception as exc:  # noqa: BLE001
        return f"досье недоступно ({type(exc).__name__}: {exc}) — запреты и углы досье не показаны"


def dossier_links():
    """PP ids mentioned per dossier angle (internal test / format notes) and the angle records. Empty without the dossier."""
    try:
        import dossier
        angles = dossier.angles()
    except Exception:  # noqa: BLE001 — the plan still works without the dossier, it just cannot cite it (dossier_status says so)
        return {}, {}
    by_pp, info = defaultdict(list), {}
    for a in angles:
        info[a["id"]] = a
        for pp in a.get("mentions") or []:
            by_pp[pp].append(a["id"])
    return by_pp, info


def factory_links(presets, analysis):
    """PP concept → factory hooks whose on-screen text appears in that concept's files → factory concepts using those hooks."""
    by_concept = defaultdict(set)
    for h in presets.get("hooks") or []:
        ev = hook_evidence(analysis, h.get("text"))
        for cid in (ev or {}).get("concepts") or []:
            by_concept[cid].add(h["id"])
    concepts_by_hook = defaultdict(list)
    for c in presets.get("concepts") or []:
        for hid in c.get("hook_ids") or []:
            concepts_by_hook[hid].append(c["id"])
    return {k: sorted(v) for k, v in by_concept.items()}, concepts_by_hook


def dont_copy_for(pp, angle_ids, dinfo):
    """Compliance lines that name this concept (e.g. A3 «Do NOT copy from PP_036 …»), wherever in the dossier they are."""
    lines = []
    for a in dinfo.values():
        if pp in (a.get("mentions") or []) and a.get("dont_copy") and pp in a.get("compliance", ""):
            lines.append(f"{a['id']}: {a['dont_copy']}")
    for aid in angle_ids:
        c = dinfo.get(aid, {}).get("compliance")
        if c and not any(line.startswith(aid + ":") for line in lines):
            lines.append(f"{aid}: {c}")
    return lines


def own_bases(analysis, presets):
    """Own concepts with the CP score 4 → 3 → 2 (Max 05.10), each with the version that actually sold and its factory link."""
    by_pp, dinfo = dossier_links()
    hooks_by_pp, concepts_by_hook = factory_links(presets, analysis)
    rank = {"5": 0, "4": 0, "3": 1, "2": 2}
    own = [c for c in analysis["concepts"] if c["kind"] in ("pp", "alias") and c["cp_score"]["score"] in rank]
    own.sort(key=lambda c: (rank[c["cp_score"]["score"]], -c["purchases"], c["cpa"] or 1e9))
    rows = []
    for c in own:
        hooks = hooks_by_pp.get(c["id"], [])
        fconcepts = sorted({fc for h in hooks for fc in concepts_by_hook.get(h, [])})
        angles = by_pp.get(c["id"], [])
        rows.append(dict(
            id=c["id"], cp_score=c["cp_score"]["score"], spend=c["spend"], purchases=c["purchases"], cpa=c["cpa"], active=c["active"],
            trend=c["trend"]["state"], best_version=c["best_version"], n_files=c["n_files"], factory_angle=c["factory_angle"],
            dossier_angles=angles, dont_copy=dont_copy_for(c["id"], angles, dinfo), factory_hooks=hooks, factory_concepts=fconcepts,
            winner_rule=c["signal"]))
    return rows


def competitor_rows(analysis, limit=None):
    cfg = learn_map()
    include = set((cfg.get("competitor_directions") or {}).get("include") or [])
    rows = []
    for w in (analysis.get("competitors") or {}).get("winners") or []:
        tags = w.get("tags") or {}
        if include and tags.get("direction") not in include:
            continue
        rows.append(dict(key=w.get("creative_key"), brand=w.get("brand"), tier=w.get("tier"), signal=w.get("why"), title=w.get("title"),
                         text=(w.get("text") or "")[:220], direction=tags.get("direction"), format=tags.get("format"),
                         hook=tags.get("hook"), first_frame=tags.get("first_frame"), promise=tags.get("promise"),
                         library_url=w.get("library_url"), days=w.get("days")))
    rows.sort(key=lambda r: (0 if r["tier"] == "winner" else 1, 0 if r["direction"] == "Спам-звонки" else 1, -(r["days"] or 0)))
    out, seen = [], defaultdict(int)
    for r in rows:  # one brand must not fill the list: at most 2 per brand
        if seen[r["brand"]] < 2:
            out.append(r)
            seen[r["brand"]] += 1
    return out[:limit] if limit else out


def season_state(window, today_mmdd, soon_days=21):
    """'on' inside the window, 'soon' within soon_days before it, else None. Windows are MM-DD and may wrap the year."""
    if not window:
        return None
    a, b = window["from"], window["to"]
    inside = (a <= today_mmdd <= b) if a <= b else (today_mmdd >= a or today_mmdd <= b)
    if inside:
        return "on"
    y = 2001
    t = dt.date(y, int(today_mmdd[:2]), int(today_mmdd[3:]))
    start = dt.date(y, int(a[:2]), int(a[3:]))
    if start < t:
        start = dt.date(y + 1, start.month, start.day)
    return "soon" if (start - t).days <= soon_days else None


def explore_angles(analysis, presets):
    """Dossier angles not yet tried (no PP concept with spend cited by the angle), plus any angle whose season is on or near."""
    cfg = learn_map()
    by_pp, dinfo = dossier_links()
    seasons = cfg.get("seasons", {})
    today = (analysis.get("date") or now_iso()[:10])[5:]
    used = defaultdict(list)
    for c in presets.get("concepts") or []:
        if c.get("dossier_angle"):
            used[c["dossier_angle"]].append(c["id"])
    ran = {c["id"] for c in analysis.get("concepts") or [] if c["spend"] > 0}
    tested = {aid for pp, angles in by_pp.items() if pp in ran for aid in angles}
    rows = []
    for aid, a in dinfo.items():
        s = season_state(seasons.get(aid), today)
        rows.append(dict(id=aid, title=a.get("title"), type=a.get("type"), personas=a.get("personas"), core=a.get("core_message"),
                         format=a.get("recommended_format") or a.get("format"), voc=(a.get("voc") or "")[:200],
                         factory_angles=cfg["dossier_angles"].get(aid) or [], factory_concepts=used.get(aid, []), tested=aid in tested,
                         season=(dict(state=s, why=seasons[aid]["why"], window=f"{seasons[aid]['from']}..{seasons[aid]['to']}") if s else None)))
    rows.sort(key=lambda r: (r["season"] is None, r["tested"], bool(r["factory_concepts"]), int(r["id"][1:])))
    return [r for r in rows if not r["tested"] or r["season"]]


def plan_next(analysis: dict, presets: dict, n: int = 10) -> dict:
    from cadence import schedule
    cfg = learn_map()
    quota = cfg.get("quota", {"own": 0.7, "competitor": 0.3})
    n_own = max(1, round(n * quota.get("own", 0.7)))
    n_comp = max(0, n - n_own)
    own = own_bases(analysis, presets)
    comp = competitor_rows(analysis)
    for r in own:
        r["action"] = _own_action(r)
    warnings = [w for w in (dossier_status(),) if w]
    if not analysis.get("tags_ok"):
        warnings.append("теги реестра админки не прочитаны — связь с хуками завода и срезы недоступны")
    return dict(date=analysis["date"], stale=analysis["stale"], snapshot_sha256=analysis["snapshot_sha256"], quota=quota,
                own=own[:n_own], competitor=comp[:n_comp], competitor_total=len(comp), explore=explore_angles(analysis, presets)[:6],
                warnings=warnings, cadence=schedule())


def _own_action(r):
    head = {"ухудшение": "свежие исполнения того же механизма (метрики ухудшаются)", "держится": "вариации вокруг работающего",
            "улучшение": "вариации вокруг работающего (метрики улучшаются)", "не крутится": "перезапуск свежими исполнениями",
            "мало данных": "вариации вокруг работающего"}.get(r["trend"], "вариации")
    if r["factory_concepts"]:
        return (f"{head}; в заводе: концепт {', '.join(r['factory_concepts'])} (хук {', '.join(r['factory_hooks'])}; "
                f"связь по тексту хука из AI-разметки админки, не проверенная идентичность)")
    return f"{head}; концепта в заводе нет — нужен новый концепт (задача разработки, черновик — studio)"


# ---------------------------------------------------------------- snapshot I/O

def learn_dir(state_dir) -> Path:
    return Path(state_dir) / "learn"


def load_latest(state_dir):
    return read_json(learn_dir(state_dir) / "latest.json")


def load_snapshot(state_dir, sha256=None, date=None):
    """A pinned snapshot: by hash (any kept file) or by date. The studio pins the snapshot an order was built on."""
    d = learn_dir(state_dir)
    paths = sorted(d.glob("snapshot-*.json"), reverse=True)
    if date:
        paths = [p for p in paths if p.name == f"snapshot-{date}.json"]
    for p in paths:
        snap = read_json(p)
        if not sha256 or snapshot_hash(snap) == sha256:
            return snap
    return None


def is_stale(snap, today=None):
    d = (snap or {}).get("date")
    if not d:
        return True
    today = today or now_iso()[:10]
    return (dt.date.fromisoformat(today) - dt.date.fromisoformat(d)).days > STALE_DAYS


def pin_snapshot(state_dir, snap) -> str:
    """Keep this exact snapshot under state/learn/pins/<sha256>.json (never pruned): orders pin the data they were built on."""
    sha = snapshot_hash(snap)
    path = learn_dir(state_dir) / "pins" / f"{sha}.json"
    if not path.exists():
        write_json(path, snap)
    return sha


def load_pin(state_dir, sha):
    path = learn_dir(state_dir) / "pins" / f"{sha}.json"
    snap = read_json(path)
    return snap if snap is not None and snapshot_hash(snap) == sha else None


def save_snapshot(state_dir, snap):
    d = learn_dir(state_dir)
    write_json(d / f"snapshot-{snap['date']}.json", snap)
    write_json(d / "latest.json", snap)
    olds = sorted(d.glob("snapshot-*.json"))
    for p in olds[:-KEEP_SNAPSHOTS]:
        p.unlink()
    return d / "latest.json"


# ---------------------------------------------------------------- network (sync only)

def _purchase_expr(field, action, number):
    return ("sum(toFloat(extract(coalesce(" + field + ",''), '\"" + action + "\",\\\\s*\"value\":\\\\s*\"(" + number + ")')))")


ADS_SQL = "\n".join([
    "select a.name as ad_name, a.id as ad_id, a.effective_status as ad_status, a.adset_id as adset_id, c.name as campaign_name,",
    "  coalesce(s.spend,0) as spend, coalesce(s.impressions,0) as impressions, coalesce(s.clicks,0) as clicks,",
    "  coalesce(s.leads,0) as leads, coalesce(s.purchases,0) as purchases, coalesce(s.revenue,0) as revenue,",
    "  s.first_day as first_day, s.last_day as last_day",
    "from (select id, argMax(name, updated_time) as name, argMax(effective_status, updated_time) as effective_status,",
    "        argMax(campaign_id, updated_time) as campaign_id, argMax(adset_id, updated_time) as adset_id from metaads_ads group by id) a",
    "left join (select ad_id, sum(toFloat(spend)) as spend, sum(toFloat(impressions)) as impressions, sum(toFloat(clicks)) as clicks,",
    "        " + _purchase_expr("actions", "offsite_conversion.fb_pixel_lead", "\\\\d+") + " as leads,",
    "        " + _purchase_expr("actions", "offsite_conversion.fb_pixel_purchase", "\\\\d+") + " as purchases,",
    "        " + _purchase_expr("action_values", "offsite_conversion.fb_pixel_purchase", "[0-9.]+") + " as revenue,",
    "        min(date_start) as first_day, max(date_start) as last_day",
    "      from metaads_ad_stats group by ad_id) s on s.ad_id = a.id",
    "left join (select id, argMax(name, updated_time) as name from metaads_campaigns group by id) c on c.id = a.campaign_id",
    "limit 50000"])

WEEKLY_SQL = "\n".join([
    "select ad_id, toStartOfWeek(toDate(date_start), 1) as week, sum(toFloat(spend)) as spend,",
    "  " + _purchase_expr("actions", "offsite_conversion.fb_pixel_purchase", "\\\\d+") + " as purchases",
    "from metaads_ad_stats group by ad_id, week limit 200000"])


def _secrets_dir() -> Path:
    return Path(os.environ.get("USERPROFILE") or Path.home()) / ".nexpanse"


def posthog_query(sql: str) -> list[dict]:
    import urllib.request
    cfg = json.loads((_secrets_dir() / "posthog.json").read_text(encoding="utf-8"))
    host = cfg.get("host", "eu.posthog.com").rstrip("/")
    host = host if host.startswith("http") else "https://" + host
    body = json.dumps({"refresh": "force_blocking", "query": {"kind": "HogQLQuery", "query": sql}}).encode()
    req = urllib.request.Request(f"{host}/api/projects/{cfg['project_id']}/query/", data=body,
                                 headers={"Authorization": "Bearer " + cfg["api_key"], "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        d = json.loads(r.read())
    return [dict(zip(d["columns"], row)) for row in d["results"]]


def _num(v):
    try:
        return float(v) if v not in (None, "") else 0.0
    except (TypeError, ValueError):
        return 0.0


def fetch_posthog():
    ads = []
    for r in posthog_query(ADS_SQL):
        ads.append(dict(name=str(r.get("ad_name") or ""), id=str(r.get("ad_id") or ""), status=str(r.get("ad_status") or ""),
                        adset=str(r.get("adset_id") or ""), campaign=str(r.get("campaign_name") or ""),
                        spend=_num(r.get("spend")), impressions=_num(r.get("impressions")), clicks=_num(r.get("clicks")),
                        leads=_num(r.get("leads")), purchases=_num(r.get("purchases")), revenue=_num(r.get("revenue")),
                        first_day=str(r.get("first_day") or "")[:10], last_day=str(r.get("last_day") or "")[:10]))
    weekly = [dict(ad_id=str(r.get("ad_id") or ""), week=str(r.get("week") or "")[:10], spend=_num(r.get("spend")), purchases=_num(r.get("purchases")))
              for r in posthog_query(WEEKLY_SQL) if _num(r.get("spend")) or _num(r.get("purchases"))]
    return ads, weekly


def check_posthog(ads, weekly):
    """The two queries must agree on totals (same table, different grain). Weekly rows of ads that the ads query does not know
    (no ad card in metaads_ads) are counted as orphans and shown in the report; the rest must match to $1 and to the purchase."""
    ids = {a.get("id") for a in ads}
    orphan = [w for w in weekly if w.get("ad_id") not in ids]
    a_sp, w_sp = sum(a["spend"] for a in ads), sum(w["spend"] for w in weekly)
    a_pu, w_pu = sum(a["purchases"] for a in ads), sum(w["purchases"] for w in weekly)
    o_sp, o_pu = sum(w["spend"] for w in orphan), sum(w["purchases"] for w in orphan)
    ok = abs(a_sp - (w_sp - o_sp)) <= 1.0 and abs(a_pu - (w_pu - o_pu)) <= 0.5
    return dict(ok=ok, ads_spend=round(a_sp, 2), weekly_spend=round(w_sp, 2), ads_purchases=a_pu, weekly_purchases=w_pu,
                orphans=dict(rows=len(orphan), ads=len({w.get("ad_id") for w in orphan}), spend=round(o_sp, 2), purchases=o_pu))


def _admin():
    sys.path.insert(0, str(ROOT / "scripts"))
    import pp_api  # noqa: E402 — lives outside the factory, owns the admin credentials
    c = pp_api.AdminClient()
    c.login()
    return c


def parse_registry(html: str) -> tuple[list[dict], int]:
    """Port of parseRegistry (concept_sync.gs): the RSC stream of /admin/creatives-p → records. Returns (records, skipped) —
    a record that does not parse is counted, not silently dropped (Codex REVIEW-35 #14)."""
    txt, skipped = "", 0
    for m in re.finditer(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', html):
        try:
            txt += json.loads('"' + m.group(1) + '"')
        except ValueError:
            skipped += 1
    recs, marker = [], '{"drive":{'
    pos = txt.find(marker)
    while pos >= 0:
        end = _match_brace(txt, pos)
        if end > pos:
            try:
                recs.append(json.loads(txt[pos:end + 1]))
            except ValueError:
                skipped += 1
            pos = txt.find(marker, end)
        else:
            skipped += 1
            pos = txt.find(marker, pos + 1)
    return recs, skipped


def _match_brace(s, start):
    depth, in_str, i = 0, False, start
    while i < len(s):
        ch = s[i]
        if in_str:
            if ch == "\\":
                i += 1
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def slim_registry(recs):
    out = []
    for r in recs:
        d, m = r.get("drive") or {}, r.get("media") or {}
        if not d.get("title"):
            continue
        out.append(dict(name=d["title"], owner=d.get("owner"), drive_id=d.get("id"), view_url=d.get("view_url"),
                        media={"width": m.get("width"), "height": m.get("height"), "type": m.get("type"),
                               "duration": m.get("duration_sec")} if m else None,
                        media_type=m.get("type"), ratio=m.get("aspect_ratio"),
                        duration=m.get("duration_sec"), quiz=(r.get("sorted") or {}).get("quiz"), tagged_at=r.get("tagged_at"),
                        human_edited=r.get("human_edited"), tags={k: v for k, v in (r.get("tags") or {}).items() if k not in ("strengths", "weaknesses")}))
    return out


def fetch_admin(since="2026-06-01", today=None):
    c = _admin()
    st, html = c._request("/admin/creatives-p")
    if st != 200:
        raise RuntimeError(f"admin /admin/creatives-p HTTP {st}")
    recs, skipped = parse_registry(html)
    registry = slim_registry(recs)
    if not registry:
        raise RuntimeError("admin registry parsed 0 records (page format changed?)")
    today = today or now_iso()[:10]
    stats = c.get_json(f"/api/admin/creatives/stats?period={since}..{today}")
    stripe = [dict(name=s.get("name"), spend=s.get("spend"), subs=s.get("subs"), cpa=s.get("cpa"), ctr=s.get("ctr"), hook_rate=s.get("hookRate"),
                   regs=s.get("regs"), revenue=s.get("revenue")) for s in stats.get("stats") or []]
    return registry, stripe, dict(stats_period=stats.get("period"), registry_skipped=skipped)


def fetch_competitors():
    import sqlite3
    sys.path.insert(0, str(ROOT))
    from competitors import sheet_export  # noqa: E402 — the monitor owns the winner logic; we only read its payload
    db = ROOT / "competitors" / "data" / "monitor.sqlite"
    conn = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        p = sheet_export.build_payload(conn)
    finally:
        conn.close()
    tags = json.loads((ROOT / "competitors" / "data" / "creative_tags.json").read_text(encoding="utf-8")).get("items", {})
    keep = ("creative_key", "brand", "tier", "why", "title", "text", "theme", "format", "days", "rank", "copies", "funnel", "funnel_type", "library_url")
    rows = []
    for w in p.get("winners") or p.get("main", {}).get("winners") or []:
        if w.get("tier") not in ("winner", "rising"):
            continue
        r = {k: w.get(k) for k in keep}
        r["tags"] = tags.get(w.get("creative_key")) or {}
        rows.append(r)
    return dict(date=p.get("date"), winners=rows, note="competitor winner = top by impressions in the Ad Library + days live + copies; NOT their CPA")


def sync(state_dir, fetchers=None, today=None, log=print) -> int:
    """Read the sources and save a snapshot. PostHog is mandatory (it carries the Meta numbers) and must pass its totals check;
    the admin and the competitor monitor degrade to `failed` (then tag slices / competitor rows are marked unavailable)."""
    f = dict(posthog=fetch_posthog, admin=fetch_admin, competitors=fetch_competitors)
    f.update(fetchers or {})
    today = today or now_iso()[:10]
    sources = {}
    try:
        ads, weekly = f["posthog"]()
    except Exception as e:  # noqa: BLE001
        log(f"learn sync: PostHog недоступен ({type(e).__name__}: {e}); снимок не обновлён")
        return EXIT_RESULTS
    check = check_posthog(ads, weekly)
    if not ads or not check["ok"]:
        log(f"learn sync: PostHog ответил неполно ({check}); снимок не обновлён")
        return EXIT_RESULTS
    sources["posthog"] = dict(ok=True, ads=len(ads), weeks=len(weekly), check=check)
    registry, stripe = [], []
    try:
        registry, stripe, meta = f["admin"](today=today)
        sources["admin"] = dict(ok=True, registry=len(registry), stripe=len(stripe), **meta)
    except Exception as e:  # noqa: BLE001
        sources["admin"] = dict(ok=False, error=f"{type(e).__name__}: {e}"[:300])
    comp = {}
    try:
        comp = f["competitors"]()
        sources["competitors"] = dict(ok=True, winners=len(comp.get("winners") or []), date=comp.get("date"))
    except Exception as e:  # noqa: BLE001
        sources["competitors"] = dict(ok=False, error=f"{type(e).__name__}: {e}"[:300])
    snap = dict(schema=SCHEMA, date=today, observed_at=now_iso(), sources=sources, ads=ads, weekly=weekly, registry=registry,
                stripe=stripe, competitors=comp)
    path = save_snapshot(state_dir, snap)
    bad = [k for k, v in sources.items() if not v.get("ok")]
    log(f"learn sync: {len(ads)} объявлений, ${sum(a['spend'] for a in ads):,.0f}, {int(sum(a['purchases'] for a in ads))} покупок Meta; "
        f"реестр {len(registry)}, Stripe {len(stripe)}, виннеров конкурентов {len((comp or {}).get('winners') or [])}"
        + (f"; не прочитано: {', '.join(bad)}" if bad else "") + f" → {path}")
    return 0


# ---------------------------------------------------------------- rendering (Russian)

def fmt_cpa(v):
    return "—" if v is None else f"${v:,.0f}".replace(",", " ")


def fmt_usd(v):
    return f"${v:,.0f}".replace(",", " ")


def render_report(a, dims=None, top=12) -> str:
    t = a["totals"]
    comp = a.get("completeness") or {}
    orphans = (comp.get("check") or {}).get("orphans") or {}
    lines = [f"Что работает в рекламе — снимок {a['date']} (Meta по PostHog, всё время; кабинет Ilham)" + ("  ⚠ снимок старше 3 дней — learn sync" if a["stale"] else ""),
             f"Итого: {fmt_usd(t['spend'])}, {t['purchases']} покупок, CPA {fmt_cpa(t['cpa'])}; файлов {t['files']}, концептов {t['concepts']}; "
             f"теги реестра есть у {t['tagged_files']} файлов ({t['tagged_spend_share']:.0%} расхода)"]
    bad = [k for k, v in (a.get("sources") or {}).items() if not v.get("ok")]
    if bad:
        lines.append("⚠ не прочитано: " + ", ".join(bad) + ("; срезы по тегам недоступны" if not a["tags_ok"] else ""))
    if orphans.get("rows"):
        lines.append(f"⚠ в недельных данных PostHog {fmt_usd(orphans['spend'])} ({int(orphans['purchases'])} пок.) по {orphans['ads']} объявлениям без карточки "
                     "объявления — в отчёт не вошли")
    if comp.get("check") and not comp["check"].get("ok"):
        lines.append("⚠ суммы PostHog по объявлениям и по неделям не сходятся — снимок неполный, выводы предварительные")
    if comp.get("duplicate_ad_ids"):
        lines.append(f"⚠ повторных строк объявлений в снимке: {comp['duplicate_ad_ids']} — учтены один раз")
    lines += ["", "Концепты (оценка CP по правилу книги: 2–5 прошёл, 1 мимо, — рано; «2» может быть одной покупкой):"]
    for c in [c for c in a["concepts"] if c["kind"] != "other"][:top]:
        bv = c["best_version"]
        lines.append(f"  {c['id']:10} CP {c['cp_score']['score']}  {fmt_usd(c['spend']):>8} · {c['purchases']:>3} пок. · CPA {fmt_cpa(c['cpa']):>6}"
                     f" · {'идёт' if c['active'] else 'стоп'} · {c['trend']['state']}"
                     + (f" · продавала {bv['name']} ({bv['purchases']} пок.)" if c["n_files"] > 1 and bv["purchases"] else ""))
    if a["tags_ok"]:
        for d in dims or ("quiz", "hook_type", "exec_format", "style", "emotion", "persona"):
            rows = a["slices"].get(d) or []
            if not rows:
                continue
            lines += ["", f"Срез «{DIM_RU.get(d, d)}» — по файлам; наблюдение, не причина:"]
            for r in rows[:8]:
                lines.append(f"  {str(r['value'])[:22]:22} файлов {r['files']:>3}, концептов {r['concepts']:>2} (с покупками {r['with_purchases']}) · "
                             f"{fmt_usd(r['spend']):>8} · {r['purchases']:>3} пок. · CPA {fmt_cpa(r['cpa']):>6}"
                             f" · без лидера {fmt_cpa(r['cpa_without_leader']):>6} · {r['label']}")
    lines.append("")
    if a.get("factory_items"):
        lines.append("Файлы завода в рекламе:")
        for it in a["factory_items"]:
            lines.append(f"  {it['id']}: {fmt_usd(it['spend'])}, {it['purchases']} пок., CPA {fmt_cpa(it['cpa'])}, концепт {it['concept_ref']}, хук {it['hook_id']}")
    else:
        lines.append("Файлов завода (AIF_/VIV_) в рекламе пока нет — учёт по осям завода начнётся с первых запусков (имя объявления = имя файла).")
    return "\n".join(lines)


def render_next(p) -> str:
    q = p["quota"]
    lines = [f"Что делать дальше — по снимку {p['date']}" + ("  ⚠ снимок старше 3 дней — learn sync" if p["stale"] else ""),
             f"Доли (решение Max 05.10, по производственным усилиям): {q.get('own', .7):.0%} — развивать свои концепты с оценкой CP 4 → 3 → 2; "
             f"{q.get('competitor', .3):.0%} — механики виннеров конкурентов.", ""]
    lines += [f"⚠ {w}" for w in p.get("warnings") or []]
    if p.get('cadence'):
        lines.append(p['cadence']['label']+'; '+p['cadence']['window']+' '+p['cadence']['timezone']+
                     '. Выполнение и пропуски: '+p['cadence']['status_command'])
    lines += ["Свои (оценка CP — книга CP; «2» бывает и одной покупкой; история ≠ «сейчас»):"]
    for r in p["own"]:
        bv = r["best_version"]
        lines.append(f"  {r['id']} · CP {r['cp_score']} · {fmt_usd(r['spend'])}, {r['purchases']} пок., CPA {fmt_cpa(r['cpa'])} · {'идёт' if r['active'] else 'стоп'} · {r['trend']}")
        lines.append(f"     продавала: {bv['name']} ({bv['purchases']} пок., CPA {fmt_cpa(bv['cpa'])})" + (f" · хук «{bv['hook_text'][:80]}»" if bv.get("hook_text") else ""))
        if r["dossier_angles"]:
            lines.append("     досье: " + ", ".join(r["dossier_angles"]))
        for d in r["dont_copy"][:1]:
            lines.append(f"     нельзя: {d[:170]}")
        lines.append(f"     → {r['action']}")
    lines += ["", f"Конкуренты (сигнал — место в выдаче по показам, дни и копии; не их CPA; подходящих {p['competitor_total']}):"]
    for r in p["competitor"]:
        lines.append(f"  {r['brand']} · {r['tier']} · {r['signal']} · {r['direction']} · {r['format']}")
        lines.append(f"     хук: «{(r['hook'] or r['title'] or '')[:100]}» → адаптировать механику под угол досье; текст и материалы не копировать")
    if p["explore"]:
        lines += ["", "Резерв — углы досье без своих тестов (и сезонные):"]
        for r in p["explore"]:
            s = r["season"]
            lines.append(f"  {r['id']} {r['title']}" + (f" · сезон {s['window']} ({'идёт' if s['state'] == 'on' else 'скоро'}): {s['why']}" if s else "")
                         + (f" · в заводе: {', '.join(r['factory_concepts'])}" if r["factory_concepts"] else ""))
    return "\n".join(lines)


def find_concept(a, ident):
    ident_u = str(ident).strip().upper()
    for c in a["concepts"]:
        if c["id"].upper() == ident_u:
            return c
    key = norm_name(ident)
    for f in a["files"]:
        if f["key"] == key:
            return f
    return None


# ---------------------------------------------------------------- CLI

def cmd_learn(a):
    state = Path(a.state)
    if a.action == "sync":
        return sync(state)
    snap = load_latest(state)
    if not snap:
        print("Снимка нет: сначала `python factory.py learn sync` (чтение PostHog и админки).", file=sys.stderr)
        return EXIT_RESULTS
    an = analyze(snap, state_dir=state)
    if a.action == "report":
        dims = [d.strip() for d in (a.dim or "").split(",") if d.strip()] or None
        if dims and any(d not in DIMS for d in dims):
            print(f"Неизвестный срез; есть: {', '.join(DIMS)}", file=sys.stderr)
            return EXIT_ARGS
        if a.json:
            out = {k: an[k] for k in ("date", "observed_at", "sources", "totals", "stale", "tags_ok", "factory_items", "snapshot_sha256")}
            out["concepts"] = [{k: c[k] for k in ("id", "kind", "spend", "purchases", "cpa", "active", "cp_score", "signal", "trend", "best_version",
                                                  "versions", "tag_mix", "factory_angle", "n_files")} for c in an["concepts"][: a.top or 40]]
            out["slices"] = {d: an["slices"].get(d, []) for d in (dims or DIMS)}
            print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
        else:
            print(render_report(an, dims, a.top or 12))
        return 0
    if a.action == "next":
        from prompt_builder import load_presets
        plan = plan_next(an, load_presets(), a.n)
        print(json.dumps(plan, ensure_ascii=False, indent=1, default=str) if a.json else render_next(plan))
        return 0
    if a.action == "show":
        if not a.id:
            print("learn show <концепт или имя файла>", file=sys.stderr)
            return EXIT_ARGS
        c = find_concept(an, a.id)
        if not c:
            print(f"{a.id}: в снимке {an['date']} нет такого концепта/файла", file=sys.stderr)
            return EXIT_RESULTS
        print(json.dumps(c, ensure_ascii=False, indent=1, default=str))
        return 0
    return EXIT_ARGS


def register(sp):
    s = sp.add_parser("learn", help="learning loop: Meta/admin results → what works (sync reads the network, the rest is offline)")
    s.add_argument("--out", default=str(HERE / "out"), help="output root (unused; accepted for symmetry)")
    s.add_argument("--state", default=str(HERE / "state"), help="state root; snapshots live in <state>/learn/")
    s.add_argument("action", choices=["sync", "report", "next", "show"], help="sync = read PostHog/admin/competitors; report/next/show = offline")
    s.add_argument("id", nargs="?", help="show: concept id (PP_036, GW8a, AIF_039_v9) or an ad/file name")
    s.add_argument("--json", action="store_true", help="print structured JSON")
    s.add_argument("--dim", help="report: comma-separated slices (" + ",".join(DIMS) + ")")
    s.add_argument("--top", type=int, help="report: how many concepts to list")
    s.add_argument("--n", type=int, default=10, help="next: directions to propose (split 70/30)")
    s.set_defaults(fn=cmd_learn)
