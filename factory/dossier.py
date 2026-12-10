# -*- coding: utf-8 -*-
"""Read-only index of the PersProtect marketing dossier (v2: outputs/dossier-v2-2026-11-06/DOSSIER.md; v1 next to it).

The studio and `learn next` cite the dossier instead of inventing options: angles A1–A24 (§11) with persona, awareness, core
message, mechanism, formula, recommended format, VoC, internal results and compliance; personas P1–P4 (§3) with situational
moments and VoC; the format-by-angle table and visual metaphors (§14); emotional story themes (§13).

dossier angles | angle <A3> | personas | themes   [--json]
"""
from __future__ import annotations

import json
import os
import re
import sys
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("FACTORY_PROJECT_ROOT") or HERE.parent)  # the project root: scripts/, competitors/, outputs/
# Max 06.11.2026: the factory reads the second version (promise table §19, buyers, directions, bundles); the first stays next to it.
DEFAULT_V2 = ROOT / "outputs" / "dossier-v2-2026-11-06" / "DOSSIER.md"
DEFAULT_V1 = ROOT / "outputs" / "research-dossier-2026-10-02" / "DOSSIER.md"
DEFAULT = DEFAULT_V2 if DEFAULT_V2.is_file() else DEFAULT_V1
LABELS = {"type": "type", "persona": "persona", "awareness": "awareness", "core message": "core_message",
          "emotional trigger": "emotional_trigger", "mechanism": "mechanism", "proof assets": "proof", "proof": "proof",
          "formula": "formula", "format": "format", "voc": "voc", "internal test": "internal_test", "compliance": "compliance",
          "more voc (reddit)": "more_voc", "source": "source"}
AWARENESS = (("unaware", "UA"), ("problem", "PA"), ("solution", "SA"), ("product", "PrA"), ("most", "MA"))


def path() -> Path:
    explicit=os.environ.get('FACTORY_DOSSIER')
    if explicit:return Path(explicit)
    if DEFAULT.is_file():return DEFAULT
    if DEFAULT_V1.is_file():return DEFAULT_V1
    return HERE/'review-evidence-2026-10-02/third-pass-dossier-snapshot-20261002.md'


def _key() -> str:
    """Cache key of the current dossier: path, change time and size, so an edit on disk is read again in the same process."""
    p = path()
    try:
        st = p.stat()
        return f"{p}|{st.st_mtime_ns}|{st.st_size}"
    except OSError:
        return f"{p}|missing|0"


@lru_cache(maxsize=8)
def _text(p: str) -> str:
    return Path(p.split("|", 1)[0]).read_text(encoding="utf-8")


def text() -> str:
    return _text(_key())


def section(number: int, body: str | None = None) -> str:
    body = body if body is not None else text()
    m = re.search(rf"^ {{0,3}}##\s+{number}\.\s+[^\n]*\n(.*?)(?=^ {{0,3}}##\s+\d+\.|\Z)", body, re.M | re.S)
    if not m:
        raise ValueError(f"dossier: section {number} not found in {path()}")
    return m.group(1)


def _labelled(line: str) -> dict:
    """'- *Type:* Pain · *Persona:* P1' → {'type': 'Pain', 'persona': 'P1'}; labels unknown to LABELS keep a snake_case key."""
    out = {}
    hits = list(re.finditer(r"\*([A-Za-z][A-Za-z /()'\-]*?):\*\s*", line))
    for i, m in enumerate(hits):
        end = hits[i + 1].start() if i + 1 < len(hits) else len(line)
        value = line[m.end():end].strip().rstrip("·").strip()
        label = m.group(1).strip().lower()
        out[LABELS.get(label, re.sub(r"\W+", "_", label).strip("_"))] = value
    return out


def awareness_codes(value: str) -> list[str]:
    """'Problem → Solution aware' → ['PA', 'SA'] in the order written."""
    low = (value or "").lower()
    found = sorted(((low.find(word), code) for word, code in AWARENESS if word in low), key=lambda x: x[0])
    return [code for _, code in found]


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").replace("**", "")).strip()


@lru_cache(maxsize=8)
def _angles(p: str) -> tuple:
    body = section(11, _text(p))
    heads = list(re.finditer(r"^\*\*A(\d+)\.\s+(.+?)\*\*\s*$", body, re.M))
    out = []
    for i, h in enumerate(heads):
        block = body[h.end():heads[i + 1].start() if i + 1 < len(heads) else len(body)]
        a = {"id": f"A{h.group(1)}", "title": _clean(h.group(2))}
        for line in block.splitlines():
            line = line.strip()
            if not line.startswith("- "):
                continue
            for k, v in _labelled(line[2:].lstrip("⚠️ ").strip()).items():
                a[k] = (a[k] + " " + v) if k in a else v
        a = {k: _clean(v) if isinstance(v, str) else v for k, v in a.items()}
        a["personas"] = sorted(set(re.findall(r"P[1-4]", a.get("persona", ""))))
        a["awareness_codes"] = awareness_codes(a.get("awareness", ""))
        a["formula_codes"] = re.findall(r"\b(PAS|BAB|FAB|AIDA|PASTOR|HSO|Hook-Story-Offer|SCQA|4Ps|QUEST)\b", a.get("formula", ""))
        a["mentions"] = sorted(set(re.findall(r"PP_0*\d+", " ".join(str(v) for v in a.values()))))
        dont = re.search(r"Do NOT copy[^:]*:\s*(.+)", a.get("compliance", ""))
        a["dont_copy"] = _clean(dont.group(1)) if dont else ""
        out.append(a)
    return tuple(out)


def angles() -> list[dict]:
    rows = [dict(a) for a in _angles(_key())]
    fmt = formats_by_angle()
    for a in rows:
        a["recommended_format"] = fmt.get(a["id"], "")
    return rows


def angle(aid: str) -> dict | None:
    aid = aid.strip().upper()
    return next((a for a in angles() if a["id"] == aid), None)


@lru_cache(maxsize=8)
def _formats(p: str) -> dict:
    body = section(14, _text(p))
    m = re.search(r"### Recommended formats by angle\s*\n(.*?)(?=\n###|\Z)", body, re.S)
    out = {}
    for line in (m.group(1) if m else "").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2:
            mm = re.match(r"A(\d+)\b", cells[0])
            if mm:
                out[f"A{mm.group(1)}"] = _clean(cells[1])
    return out


def formats_by_angle() -> dict:
    return dict(_formats(_key()))


@lru_cache(maxsize=8)
def _metaphors(p: str) -> tuple:
    body = section(14, _text(p))
    m = re.search(r"### Visual metaphors / scenes\s*\n(.*?)(?=\n###|\Z)", body, re.S)
    return tuple(_clean(x[2:]) for x in (m.group(1) if m else "").splitlines() if x.strip().startswith("- "))


def metaphors() -> list[str]:
    return list(_metaphors(_key()))


def _list_after(block: str, marker: str) -> list[str]:
    m = re.search(re.escape(marker) + r"[^\n]*\n(.*?)(?=\n\*\*|\n###|\n\|\s|\Z)", block, re.S)
    if not m:
        return []
    items = []
    for line in m.group(1).splitlines():
        s = line.strip()
        mm = re.match(r"^(?:-|\d+\.)\s+(.*)", s)
        if mm:
            items.append(_clean(mm.group(1)))
    return items


@lru_cache(maxsize=8)
def _personas(p: str) -> tuple:
    body = section(3, _text(p))
    heads = list(re.finditer(r"^###\s+Persona\s+(\d)\s+—\s+(.+?)\s*$", body, re.M))
    out = []
    for i, h in enumerate(heads):
        block = body[h.end():heads[i + 1].start() if i + 1 < len(heads) else len(body)]
        who = re.search(r"\*\*Who they are:\*\*\s*(.+)", block)
        goal = re.search(r"\*\*Main goal:\*\*\s*(.+)", block)
        trig = re.search(r"\*\*Triggers:\*\*\s*(.+)", block)
        out.append(dict(id=f"P{h.group(1)}", title=_clean(h.group(2)), who=_clean(who.group(1)) if who else "",
                        goal=_clean(goal.group(1)) if goal else "", triggers=_clean(trig.group(1)) if trig else "",
                        voc=_list_after(block, "**Voice of Customer:**"),
                        moments=_list_after(block, f"**Situational moments — P{h.group(1)}**")))
        match=re.search(r'\*\*Transformation map[^\n]*\n(.*?)(?=\n\*\*|\Z)',block,re.S)
        mapping={}
        for line in (match[1] if match else '').splitlines():
            cells=[v.strip() for v in line.strip().strip('|').split('|')]
            if len(cells)==3 and cells[0] in ('What they do','How they feel','What they say','Their day','To friends'):
                mapping[cells[0]]=dict(before=cells[1],after=cells[2])
        out[-1]['transformation']=dict(persona=out[-1]['id'],dimensions=mapping,status='hypothesis' if 'hypothesis' in h[2].lower() or h[1]=='4' else 'dossier_editorial_hypothesis',source=str(path())+' §3')
    return tuple(out)


def personas() -> list[dict]:
    return [dict(p) for p in _personas(_key())]


def benefit_chains():
    """Preserve the authored three-step reasoning; it is not new customer evidence."""
    body=section(1);rows=[]
    for m in re.finditer(r'- \*\*Feature: (.*?)\*\*(.*?)(?=\n- \*\*Feature:|\Z)',body,re.S):
        steps=re.findall(r'→ "([^"]+)"',m[2])
        emotional=re.search(r'Emotional payoff: (.*?)\*\*',m[2])
        if steps or emotional:
            rows.append(dict(id='B'+str(len(rows)+1),feature=m[1],so_what=steps,functional=steps[0] if steps else '',emotional=emotional[1] if emotional else '',status='dossier_reasoning_hypothesis',source=str(path())+' §1',evidence=m[2].strip()))
    return rows


@lru_cache(maxsize=8)
def _themes(p: str) -> tuple:
    body = section(13, _text(p))
    heads = list(re.finditer(r"^\*\*(\d+)\.\s+(.+?)\*\*\s*$", body, re.M))
    out = []
    for i, h in enumerate(heads):
        block = body[h.end():heads[i + 1].start() if i + 1 < len(heads) else len(body)]
        t = {"id": f"T{h.group(1)}", "title": _clean(h.group(2))}
        for line in block.splitlines():
            if line.strip().startswith("- "):
                t.update(_labelled(line.strip()[2:]))
        t = {k: _clean(v) if isinstance(v, str) else v for k, v in t.items()}
        t["personas"] = sorted(set(re.findall(r"P[1-4]", t.get("best_persona", ""))))
        out.append(t)
    return tuple(out)


def themes() -> list[dict]:
    return [dict(t) for t in _themes(_key())]


# ---------------------------------------------------------------- version 2 (06.11.2026): promises, directions, bundles
# The second version keeps the markup of §1–§18 and adds §19–§24. Every function below returns an empty result on the first
# version, so the old file reads exactly as before.

DIRECTIONS = ("SP", "SC", "LK", "DB", "FS", "ID")
PROMISE_STATUSES = ("ok", "hedge", "unknown", "no", "owner-ok")
NON_US = ("AU", "CA", "GB", "UK", "NZ", "T1")


def _section_or_empty(number: int, body: str) -> str:
    try:
        return section(number, body)
    except ValueError:
        return ""


def _cells(line: str) -> list[str]:
    """One markdown table row → cells; a pipe written as \\| inside a cell stays part of the cell."""
    raw = line.strip()
    if raw.startswith("|"):
        raw = raw[1:]
    if raw.endswith("|") and not raw.endswith("\\|"):
        raw = raw[:-1]
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", raw)]


@lru_cache(maxsize=8)
def _promises(p: str) -> tuple:
    body = _text(p)
    if not re.search(r"^ {0,3}##\s+19\.\s", body, re.M):
        return ()
    sec = section(19, body)
    out = []
    for line in sec.splitlines():
        if not re.match(r"^\s*\|\s*PR\d+\s*\|", line):
            if re.match(r"^\s*\|?\s*PR\d+\b", line):
                raise ValueError(f"dossier §19: a promise row is not a table row: {line.strip()[:80]}")
            continue
        cells = _cells(line)
        if len(cells) != 8:
            raise ValueError(f"dossier §19: row {cells[0]} has {len(cells)} cells, need exactly 8 (a | inside a cell is written \\|)")
        pid, say, status, countries, never, reality, source, decided = cells
        status = status.strip("` *").lower()
        if status not in PROMISE_STATUSES:
            raise ValueError(f"dossier §19: {pid} has status {status!r}, allowed {', '.join(PROMISE_STATUSES)}")
        pattern = never.strip().strip("`").strip()
        regex = None
        if pattern and pattern not in ("—", "-"):
            try:
                regex = re.compile(pattern, re.I)
            except re.error as exc:
                raise ValueError(f"dossier §19: {pid} pattern does not compile: {exc}") from exc
        out.append(dict(id=pid.strip(), say=_clean(say), status=status, countries=_clean(countries), never=pattern if regex else "",
                        regex=regex, reality=_clean(reality), source=_clean(source), decided=_clean(decided)))
    if not out:
        raise ValueError("dossier §19 exists but no promise row was read: the table is broken")
    return tuple(out)


def promises() -> list[dict]:
    """§19: one row per promise. Empty on the first version of the dossier; a broken table raises ValueError."""
    return [dict(r) for r in _promises(_key())]


def is_v2() -> bool:
    """The second version is the one with §19. A broken §19 raises instead of silently switching the rules off."""
    return bool(re.search(r"^ {0,3}##\s+19\.\s", text(), re.M)) and bool(promises())


COUNTRY = {"US": "US", "USA": "US", "UNITED STATES": "US", "AMERICA": "US",
           "AU": "AU", "AUSTRALIA": "AU", "CA": "CA", "CANADA": "CA", "GB": "GB", "UK": "GB", "UNITED KINGDOM": "GB",
           "BRITAIN": "GB", "GREAT BRITAIN": "GB", "ENGLAND": "GB", "NZ": "NZ", "NEW ZEALAND": "NZ", "T1": "T1"}
# A promise to remove a person's data at the sites that sell it. The object must be personal data or the sellers themselves
# (ревью 06.11: «Take your phone off silent» и «Delete suspicious texts» удалением данных не считаются).
_PERSONAL = (r"(?:(?:your|their|his|her|my)\s+(?:personal\s+|private\s+|phone\s+)?(?:data|info(?:rmation)?|details|numbers?|"
             r"address(?:es)?|names?|listings?|profiles?|records?))")
_SELLERS = r"(?:people[\s-]search\s+sites?|data[\s-]brokers?|brokers?|sites?\s+that\s+sell|(?:the|those|these)\s+lists?)"
_DATA_OBJECT = r"(?:" + _PERSONAL + r"|" + _SELLERS + r")"
REMOVAL_CLAIM = re.compile(
    r"\b(?:remov\w*|eras\w*|delet\w*|scrub\w*|wip(?:e|es|ed|ing))\b[^.?!;:]{0,50}?" + _DATA_OBJECT
    + r"|" + _PERSONAL + r"[^.?!;:]{0,40}?\b(?:removed|erased|deleted|scrubbed|taken\s+down|gone)\b"
    + r"|\b(?:take|takes|taking|took|get|gets|getting|pull|pulls|pulling)\s+" + _PERSONAL + r"\s+(?:down|off)\b"
    + r"|\boff\s+(?:the|those|their|these)\s+(?:lists?|sites?)\b|\bremoval\s+requests?\b", re.I)
# «ask them to take it down» — удаление, только если в той же фразе названы продавцы или данные человека
_TAKE_IT_DOWN = re.compile(r"\b(?:take|takes|taking|took)\s+(?:it|them|that|this)\s+(?:down|off)\b", re.I)

CALLS_CLAIM = re.compile(
    r"\b(?:persprotect|we|it)\s+(?:will\s+|can\s+|helps?\s+(?:to\s+)?)?(?:stops?|blocks?|ends?|cuts?|silences?|filters?)\s+"
    r"(?:the\s+|all\s+|your\s+|those\s+)?(?:spam\s+|scam\s+|robo\s*|unwanted\s+|nuisance\s+)?(?:calls?|texts?|callers?|robocalls?)\b"
    r"|\b(?:the\s+|your\s+|my\s+)?(?:spam\s+|scam\s+)?(?:calls?|texts?)\s+(?:will\s+)?(?:stop(?:ped)?|end(?:ed)?|disappear(?:ed)?|went\s+away|go\s+away)\b"
    r"|\bno\s+more\s+(?:spam\s+|scam\s+)?(?:calls?|texts?)\b"
    r"|\bfewer\s+(?:spam\s+|scam\s+)?(?:calls?|texts?)\b",
    re.I)
_DATA_OBJECT_RE = re.compile(_DATA_OBJECT, re.I)


def removal_claim(scan: str):
    """First not-denied promise to remove a person's data in the text, or None."""
    for m in REMOVAL_CLAIM.finditer(scan):
        if not _negated(scan, m.start()):
            return m
    for m in _TAKE_IT_DOWN.finditer(scan):
        if _DATA_OBJECT_RE.search(_sentence(scan, m.start())) and not _negated(scan, m.start()):
            return m
    return None


def calls_claim(scan: str):
    """First not-denied promise that calls or texts stop (or are blocked by us), or None. Uses _negated like removal_claim."""
    for m in CALLS_CLAIM.finditer(scan):
        if not _negated(scan, m.start()):
            return m
    return None


def countries(geo) -> set:
    """'Canada', 'AU+CA', ['GB'] → {'CA'}, {'AU','CA'}, {'GB'}; an unknown name stays as written in upper case (it is not the US)."""
    items = geo if isinstance(geo, (list, tuple, set)) else re.split(r"[,/+;]|\band\b", str(geo or ""))
    out = set()
    for raw in items:
        name = re.sub(r"\s+", " ", str(raw)).strip().upper()
        if name:
            out.add(COUNTRY.get(name, name))
    return out


def _sentence(scan: str, start: int) -> str:
    a = max(scan.rfind(".", 0, start), scan.rfind("!", 0, start), scan.rfind("?", 0, start), scan.rfind("\n", 0, start)) + 1
    ends = [i for i in (scan.find(".", start), scan.find("!", start), scan.find("?", start), scan.find("\n", start)) if i >= 0]
    return scan[a:min(ends) if ends else len(scan)]


_NEGATION = re.compile(r"\b(?:never|not|don't|do\s+not|doesn't|does\s+not|won't|will\s+not|can't|cannot|no\s+one|nobody)\b", re.I)
# «don't worry», «not only», «don't just» не отрицают утверждение после них (ревью 06.11)
_NOT_A_DENIAL = re.compile(r"\b(?:don't|do\s+not|doesn't|does\s+not|not)\s+(?:just|only|merely|simply|worry|panic|wait|stress|forget)\b", re.I)


def _negated(scan: str, start: int) -> bool:
    """The claim is denied inside its own clause, before it: 'We never promise that calls will stop.'
    A negation in another clause ('Don't worry, your calls will stop.') or of another verb ('We don't just check monthly') is not a denial."""
    sent_start = max(scan.rfind(".", 0, start), scan.rfind("!", 0, start), scan.rfind("?", 0, start), scan.rfind("\n", 0, start)) + 1
    before = scan[sent_start:start]
    clause = re.split(r"[,;:—–]|\s-\s|\bbut\b", before)[-1]
    clause = _NOT_A_DENIAL.sub(" ", clause)
    return bool(_NEGATION.search(clause))


def promise_findings(text: str, geo=None, require_geo: bool = False) -> list[dict]:
    """Copy against the promise table §19 (only on the second version; the first returns nothing).
    A pattern of a row with status no / unknown / hedge blocks, owner-ok warns; a sentence that denies the claim before it passes.
    geo: countries of the audience. A promise to remove data for any audience that is not only the US blocks (promise_geo);
    with require_geo a removal promise without any geo blocks too (promise_geo_missing).
    A promise that calls or texts stop (or are blocked) for any audience not only the US blocks (promise_geo_calls)."""
    out = []
    if not is_v2():
        return out
    scan = (text or "").replace("’", "'").replace("‘", "'")
    if not scan.strip():
        return out
    for row in promises():
        if row["regex"] is None or row["status"] == "ok":
            continue
        for m in row["regex"].finditer(scan):
            if _negated(scan, m.start()):
                continue
            level = "warn" if row["status"] == "owner-ok" else "block"
            out.append(dict(level=level, rule="promise_" + row["id"], text=m.group(0),
                            fix=f"{row['id']} ({row['status']}): {row['say']}"))
            break
    removal = removal_claim(scan)
    if removal:
        codes = countries(geo)
        row = next((r for r in promises() if re.search(r"\bAU\b", r["countries"])), None)
        if codes - {"US"}:
            out.append(dict(level="block", rule="promise_geo", text=", ".join(sorted(codes - {"US"})),
                            fix=(row["id"] + ": " if row else "") + "removal is US-only; outside the US talk about leaks, passwords, scams, the assistant"))
        elif require_geo and not codes:
            out.append(dict(level="block", rule="promise_geo_missing", text=removal.group(0),
                            fix="removal is US-only: name the audience, geo: US (an ad for AU, CA, GB cannot promise removal)"))
    calls = calls_claim(scan)
    if calls:
        codes = countries(geo)
        if codes - {"US"}:
            out.append(dict(level="block", rule="promise_geo_calls", text=calls.group(0),
                            fix="PR11: outside the US nothing stops calls or texts; talk about leaks, alerts, fake emails, the assistant"))
    return out


# Утверждение в строках → обещание из §19, на которое карточка обязана сослаться (ревью 06.11: ссылка на любое PR ничего не доказывает).
CLAIM_PROMISES = (
    ("PR02", "removal"),
    ("PR01", re.compile(r"\bfree\b[^.?!]{0,40}\b(?:check|scan|look)\b|\b(?:check|scan)\b[^.?!]{0,30}\bfree\b", re.I)),
    ("PR17", re.compile(r"\balerts?\b|\bnotif(?:y|ies|ication)\b", re.I)),
    ("PR18", re.compile(r"\bpasswords?\b", re.I)),
    ("PR16", re.compile(r"\b(?:ai\s+)?assistant\b", re.I)),
    ("PR09", re.compile(r"\bmoney[\s-]back\b|\brefund\b", re.I)),
)


def claimed_promises(text: str) -> list[str]:
    """Which promises of §19 the copy makes, so a card has to cite exactly them. Empty on the first version."""
    if not is_v2():
        return []
    scan = (text or "").replace("’", "'").replace("‘", "'")
    known = {r["id"] for r in promises()}
    out = []
    for pid, test in CLAIM_PROMISES:
        if pid not in known:
            continue
        hit = removal_claim(scan) if test == "removal" else next((m for m in test.finditer(scan) if not _negated(scan, m.start())), None)
        if hit:
            out.append(pid)
    return out


def _heads(number: int, pattern: str, p: str) -> list[tuple[str, str]]:
    body = _section_or_empty(number, _text(p))
    heads = list(re.finditer(pattern, body, re.M))
    return [(h.group(1), body[h.end():heads[i + 1].start() if i + 1 < len(heads) else len(body)]) for i, h in enumerate(heads)]


@lru_cache(maxsize=8)
def _passports(p: str) -> tuple:
    return tuple((code, block) for code, block in _heads(22, r"^###\s+(SP|SC|LK|DB|FS|ID)\b[^\n]*$", p))


def passports() -> dict:
    """§22: direction passport text by direction code."""
    return {code: block.strip() for code, block in _passports(_key())}


@lru_cache(maxsize=8)
def _bundles(p: str) -> tuple:
    out = []
    for lid, block in _heads(23, r"^###\s+(L\d+)\b[^\n]*$", p):
        line = next((x for x in block.splitlines() if re.search(r"direction", x, re.I)), block[:300])
        out.append(dict(id=lid, directions=sorted(set(re.findall(r"\b(SP|SC|LK|DB|FS|ID)\b", line))), text=block.strip()))
    return tuple(out)


def bundles() -> list[dict]:
    """§23: bundles L1… with the directions they serve."""
    return [dict(b) for b in _bundles(_key())]


def refs() -> dict:
    """Every id a meaning card may cite: angles A…, personas P…, promises PR…, bundles L…, direction passports."""
    return {"A": {a["id"] for a in angles()}, "P": {p["id"] for p in personas()}, "PR": {r["id"] for r in promises()},
            "L": {b["id"] for b in bundles()}, "D": set(passports())}


def ref_kind(ref: str) -> str:
    m = re.fullmatch(r"(PR|A|P|L)\d+", str(ref).strip())
    return m.group(1) if m else ""


PASSPORT_KEEP = ("sells now", "the person thinks", "real cause", "pain in their words (payer", "payers, after purchase",
                 "wants right after", "offer", "quiz route", "route", "feature", "strongest angle", "angle status", "forbidden",
                 "no data yet", "status")
BUNDLE_KEEP = ("direction", "chain", "fix before reuse")
BUYER_KEEP = ("20.2", "20.5", "20.6")
RULE_KEEP = ("24.1", "24.2", "24.3")


def _nosource(line: str) -> str:
    """Source tags [path:line] are for people; the model needs the words."""
    return re.sub(r"\s*\[[^\]\n]{2,240}\]", "", line).rstrip()


def _bullets(block: str, keep: tuple) -> list[str]:
    out = []
    for line in block.splitlines():
        m = re.match(r"\s*-\s+\*\*([^*]+)\*\*", line)
        if m and m.group(1).strip().lower().startswith(keep):
            out.append(_nosource(line.strip()))
    return out


def _subsections(number: int, keep: tuple, body: str) -> list[str]:
    sec = _section_or_empty(number, body)
    out = []
    for m in re.finditer(r"^###\s+(\S+)[^\n]*\n(.*?)(?=^###\s|\Z)", sec, re.M | re.S):
        if m.group(1).startswith(keep):
            out.append(_nosource(m.group(0).strip()))
    return out


def prompt_block() -> str:
    """What the meaning model reads from the second version, without source tags: the promise table §19, the key lines of the
    direction passports §22, the chain of each bundle §23, the buyers' words and rules §20, the scroller rules, outside the US and
    live topics §24, the product for copywriters §25, the situations with honest bridges §26, the whole stories in 12 words §27,
    and the situations ranked by evidence §28, and live topics outside the US §29.
    Empty on the first version, so the prompt stays byte-identical there."""
    if not is_v2():
        return ""
    body = text()
    rows = ["## Dossier v2: read this before you answer (it overrides older wording above)",
            "Cite ids: in every direction add `dossier` — a list of the dossier ids you relied on: one angle A…, one persona P…, "
            "the bundle L… for that direction if one exists, and every promise PR… behind a claim in your lines. "
            "Name the audience in `geo` on every direction whose lines promise removal (US: removal is US-only); for AU, CA, GB no removal at all.",
            "### Promise table (§19): say only what a row allows; status no / unknown means not in this ad"]
    for r in promises():
        rows.append(f"- {r['id']} [{r['status']}; {r['countries'] or 'all'}] {r['say']}" + (f" — never: {r['never']}" if r["never"] else ""))
    sec22 = _section_or_empty(22, body).splitlines()
    sec23 = _section_or_empty(23, body).splitlines()
    passports_ = _passports(_key())
    if passports_:
        rows.append("### Direction passports (§22)")
        for code, block in passports_:
            head = next((x for x in sec22 if re.match(r"###\s+" + code + r"\b", x)), "### " + code)
            rows.append("#" + head)
            rows.extend(_bullets(block, PASSPORT_KEEP))
    bundles_ = bundles()
    if bundles_:
        rows.append("### Bundles (§23)")
        for b in bundles_:
            head = next((x for x in sec23 if re.match(r"###\s+" + b["id"] + r"\b", x)), "### " + b["id"])
            rows.append("#" + _nosource(head))
            rows.extend(_bullets(b["text"], BUNDLE_KEEP))
    for number, title, keep in ((20, "Our buyers (§20)", BUYER_KEEP), (24, "Rules: one thought, outside the US, live topics (§24)", RULE_KEEP)):
        parts = _subsections(number, keep, body)
        if parts:
            rows.append(f"### {title}")
            rows.extend(parts)
    sec25 = _subsections(25, ("25.1", "25.2", "25.3"), body)
    if sec25:
        rows.append("### Product for copywriters (§25)")
        rows.extend(sec25)
    sec26 = _section_or_empty(26, body)
    rows26 = [line.strip() for line in sec26.splitlines() if line.strip().startswith("| S")]
    if rows26:
        rows.append("### Situations and honest bridges (§26)")
        head26 = next((line.strip() for line in sec26.splitlines() if line.strip().startswith("| ID |")), "")
        if head26:
            rows.append(_nosource(head26))
        rows.extend(_nosource(line) for line in rows26)
    sec27 = _subsections(27, ("27.1", "27.2", "27.3", "27.4", "27.5", "27.6", "27.7", "27.8"), body)
    if sec27:
        rows.append("### Whole stories in 12 words (§27): the moment, PersProtect's step, the result — Max's format")
        rows.extend(sec27)
    sec28 = _section_or_empty(28, body)
    lines28 = [line.strip() for line in sec28.splitlines()]
    table28 = [l for l in lines28 if l.startswith("| S")]
    choose28 = [l for l in lines28 if l[:3] in ("1. ", "2. ", "3. ", "4. ", "5. ", "6. ")]
    if table28:
        rows.append("### What to take next outside the US (§28): situations ranked by evidence; choose directions from the top rows")
        head28 = next((l for l in lines28 if l.startswith("| ID |")), "")
        if head28:
            rows.append(_nosource(head28))
        rows.extend(_nosource(l) for l in table28 + choose28)
    sec29 = _section_or_empty(29, body)
    lines29 = [line.strip() for line in sec29.splitlines()]
    table29 = [l for l in lines29 if l.startswith("| T")]
    if table29:
        rows.append("### Live topics outside the US (§29): a country row only for an ad for that country; a worldwide ad takes rows marked all or the universal shape")
        rule29 = next((l for l in lines29 if l.startswith("**Rules:**")), "")
        if rule29:
            rows.append(_nosource(rule29))
        head29 = next((l for l in lines29 if l.startswith("| # |")), "")
        if head29:
            rows.append(_nosource(head29))
        rows.extend(_nosource(l) for l in table29)
        ww29 = next((l for l in lines29 if l.startswith("**For a worldwide ad now:**")), "")
        if ww29:
            rows.append(_nosource(ww29))
    return "\n".join(rows)


# ---------------------------------------------------------------- CLI

def _short(a: dict) -> str:
    return (f"{a['id']:4} {a['title'][:52]:52} · {a.get('type', '')[:22]:22} · {','.join(a['personas']) or '-':5} · "
            f"{'/'.join(a['awareness_codes']) or '-':6} · {a.get('formula', '')[:10]}")


def cmd_dossier(a):
    try:
        return _cmd_dossier(a)
    except (OSError, ValueError) as exc:
        print(f"досье недоступно: {path()} ({type(exc).__name__}: {exc}); путь задаёт FACTORY_DOSSIER", file=sys.stderr)
        return 4


def _cmd_dossier(a):
    if a.action == "angles":
        rows = angles()
        print(json.dumps(rows, ensure_ascii=False, indent=1) if a.json else "\n".join(_short(r) for r in rows))
        return 0
    if a.action == "angle":
        row = angle(a.id or "")
        if not row:
            print(f"нет угла {a.id!r}; есть A1–A{len(angles())}", file=sys.stderr)
            return 3
        if a.json:
            print(json.dumps(row, ensure_ascii=False, indent=1))
        else:
            for k in ("id", "title", "type", "persona", "awareness", "core_message", "emotional_trigger", "mechanism", "proof", "formula",
                      "format", "recommended_format", "voc", "internal_test", "compliance", "source"):
                if row.get(k):
                    print(f"{k}: {row[k]}")
        return 0
    if a.action == "personas":
        rows = personas()
        if a.json:
            print(json.dumps(rows, ensure_ascii=False, indent=1))
        else:
            for p in rows:
                print(f"{p['id']} {p['title']}: {p['who'][:160]}")
                for m in p["moments"][:9]:
                    print(f"   · {m}")
        return 0
    if a.action == "themes":
        rows = themes()
        print(json.dumps(rows, ensure_ascii=False, indent=1) if a.json else "\n".join(f"{t['id']} {t['title']} · {t.get('arc', '')} · {','.join(t['personas'])}" for t in rows))
        return 0
    if a.action == "promises":
        rows = [{k: v for k, v in r.items() if k != "regex"} for r in promises()]
        if not rows:
            print(f"в этом досье нет таблицы обещаний §19 (первая версия): {path()}", file=sys.stderr)
            return 3
        print(json.dumps(rows, ensure_ascii=False, indent=1) if a.json else "\n".join(f"{r['id']:5} {r['status']:9} {r['say'][:90]}" for r in rows))
        return 0
    if a.action == "refs":
        rows = {k: sorted(v, key=lambda x: (len(x), x)) for k, v in refs().items()}
        print(json.dumps(rows, ensure_ascii=False, indent=1) if a.json else "\n".join(f"{k}: {' '.join(v) or '—'}" for k, v in rows.items()))
        return 0
    return 3


def register(sp):
    s = sp.add_parser("dossier", help="read-only index of the marketing dossier (angles A1–A24, personas, formats, themes, promises, refs)")
    s.add_argument("--out", default=str(HERE / "out"), help="output root (unused; accepted for symmetry)")
    s.add_argument("--state", default=str(HERE / "state"), help="state root (unused; accepted for symmetry)")
    s.add_argument("action", choices=["angles", "angle", "personas", "themes", "promises", "refs"], help="what to show")
    s.add_argument("id", nargs="?", help="angle: dossier angle id, e.g. A3")
    s.add_argument("--json", action="store_true", help="print structured JSON")
    s.set_defaults(fn=cmd_dossier)
