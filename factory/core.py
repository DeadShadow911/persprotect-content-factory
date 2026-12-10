# -*- coding: utf-8 -*-
"""Shared helpers for the static creative factory (paths, json, registry, exit codes)."""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
from pathlib import Path
from contextlib import contextmanager

HERE = Path(__file__).resolve().parent
EXIT_GUARDRAIL, EXIT_ARGS, EXIT_RESULTS = 2, 3, 4


@contextmanager
def state_lock(state_dir: Path, timeout_s: float = 10.0, stale_s: float = 600.0, *, allow_pending=False, on_wait=None, allow_composite=False):
    """Serialize writers with an OS lock; stale_s is unused compatibility input."""
    import time

    state_dir.mkdir(parents=True, exist_ok=True)
    path = state_dir / ".lock"
    deadline = time.monotonic() + timeout_s
    fd = os.open(path, os.O_CREAT | os.O_RDWR)
    locked = False
    try:
        if os.name == "nt":
            import msvcrt
        else:
            import fcntl
        while True:
            try:
                os.lseek(fd, 0, os.SEEK_SET)
                if os.name == "nt":
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                else:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                locked = True
                break
            except OSError:
                if on_wait:
                    on_wait()
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"state is locked by another factory process ({path})")
                time.sleep(0.1)
        # Every registry writer uses this lock. Check AFTER acquisition so a
        # writer which arrived before a WAL was prepared cannot miss it.
        pending = read_json(state_dir / 'verdict-transaction.json', {})
        if pending and pending.get('status') != 'committed' and not allow_pending:
            raise ValueError('pending verdict transaction: recover its batch before writing')
        if not allow_composite:
            composite = read_json(state_dir / 'edit-composite-transaction.json', {})
            if composite and composite.get('status') != 'committed':
                raise ValueError('pending composite transaction: run edit composite for its batch')
        yield
    finally:
        try:
            if locked:
                os.lseek(fd, 0, os.SEEK_SET)
                if os.name == "nt":
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def unattended() -> bool:
    """Unattended (headless) run: only bank hooks may be planned. FACTORY_UNATTENDED=1 (any value except empty/0) turns it on;
    one rule for factory.py and concepts.py, so `true`/`yes` cannot slip an ad-hoc hook past one of them."""
    return os.environ.get("FACTORY_UNATTENDED", "").strip() not in ("", "0")


def now_iso() -> str:
    fixed = os.environ.get("FACTORY_NOW")
    if fixed:
        return fixed
    tz = dt.timezone(dt.timedelta(hours=3))
    return dt.datetime.now(tz).replace(microsecond=0).isoformat()


def write_json(path: Path, data) -> None:
    """Atomic: write <name>.<pid>.tmp then os.replace, so a crash never leaves a half-written batch/registry
    and two writers never share a temp file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


ID_RE = re.compile(r"^[A-Z][A-Z0-9]{1,7}_\d{3,}_v\d+_(1x1|9x16|16x9|4x5|5x4|3x4|4x3|3x2|2x3|21x9)$")


def validate_batch(b) -> dict:
    """Schema check for batch.json before anything trusts its ids or paths. Raises ValueError with a reason."""
    if not isinstance(b, dict) or not isinstance(b.get("batch_id"), str) or not b["batch_id"]:
        raise ValueError("batch_id missing")
    items = b.get("items")
    if not isinstance(items, list) or not items:
        raise ValueError("items missing or empty")
    seen_id = set()
    for pos, it in enumerate(items):
        if not isinstance(it, dict):
            raise ValueError(f"item {pos} is not an object")
        if type(it.get("index")) is not int or it["index"] != pos:
            raise ValueError(f"item {pos} has index {it.get('index')!r}; indexes must be integers 0..n-1 in order")
        iid = it.get("id")
        if not isinstance(iid, str) or not ID_RE.fullmatch(iid):
            raise ValueError(f"item {pos} has an invalid id {iid!r}")
        if iid in seen_id:
            raise ValueError(f"duplicate id {iid}")
        seen_id.add(iid)
        for key in ("prompt", "model", "ratio", "concept", "angle", "format", "hook", "style"):
            if key == "hook" and it.get("hook") == "" and (it.get("textless") is True or it.get("kind") == "ugc_reference"):
                continue  # no hook by design: textless keyframe (lesson 6); UGC frame keeps exact screen text in copy.labels (lesson 8)
            if not isinstance(it.get(key), str) or not it[key]:
                raise ValueError(f"item {iid} lacks {key}")
        if "persona" not in it or not (it["persona"] is None or isinstance(it["persona"], str)):
            raise ValueError(f"item {iid} lacks persona (string or null)")
        if not isinstance(it.get("risk_flags"), list) or not isinstance(it.get("copy"), dict) or not isinstance(it.get("params"), dict):
            raise ValueError(f"item {iid} lacks risk_flags/copy/params")
        if type(it.get("est_credits")) not in (int, float):
            raise ValueError(f"item {iid} lacks est_credits")
    if not isinstance(b.get("est_credits"), (int, float)):
        raise ValueError("est_credits missing")
    if not isinstance(b.get("created"), str) or not b["created"]:
        raise ValueError("created missing")
    return b


def read_json(path: Path, default=None):
    if not path.exists():
        return default
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh)


def load_registry(state: Path) -> dict:
    return read_json(state / "registry.json", {"items": {}, "next_concept": 1})


def next_batch_id(out: Path, date: str) -> str:
    n = 1
    while (out / f"AIF-{date}-{n:03d}").exists():
        n += 1
    return f"AIF-{date}-{n:03d}"


def numbering_root(out):
    out = Path(out).resolve()
    return out.parent.parent if out.name == 'static' else out.parent


def output_roots(out):
    root = numbering_root(out)
    return list(dict.fromkeys([root / 'out', root / 'out-anim', root / 'out-vif/static', Path(out).resolve()]))


def numbering_state(out, state=None):
    root = HERE
    state = Path(state).resolve() if state is not None else root / 'state'
    # The conventional VIF static state shares the factory allocator.
    if state == root / 'state-vif/static':
        return root / 'state'
    return state


def numbering_lock(out, state=None):
    """Lock the persistent allocator, independent of the output directory."""
    return state_lock(numbering_state(out, state))


def numbered_records(out):
    for root in output_roots(out):
        if not root.exists():
            continue
        for name in ('batch.json', 'pack.json', 'registry.json'):
            for path in sorted(root.rglob(name)):
                try:
                    data = read_json(path)
                    rows = data.get('specs', data.get('items'))
                    if not isinstance(rows, (list, dict)):
                        raise ValueError('items/specs missing')
                    ids = rows.keys() if isinstance(rows, dict) else [it['id'] for it in rows]
                    for iid in ids:
                        yield str(iid), root, path
                except (ValueError, TypeError, KeyError, OSError) as exc:
                    raise ValueError(f'Cannot read planned batch {path} ({exc}); repair before planning') from exc


def next_creative_number(out, registry=None, prefix='AIF', state=None):
    """Read under numbering_lock; reserve_numbers commits before writing a plan."""
    root = numbering_root(out)
    registries = [registry or {}]
    allocator = numbering_state(out, state)
    paths = [root / 'state/registry.json', root / 'state-vif/static/registry.json', allocator / 'registry.json']
    if allocator == HERE / 'state':
        paths.append(HERE / 'state-vif/static/registry.json')
    for p in dict.fromkeys(paths):
        registries.append(read_json(p, {}))
    pattern = re.compile(rf'^{re.escape(prefix)}_(\d{{3,}})(?:_|$)')
    ids = [iid for iid, _, _ in numbered_records(out)]
    if allocator == HERE / 'state' and root != HERE:
        ids += [iid for iid, _, _ in numbered_records(HERE / 'out')]
    ids += [iid for reg in registries for iid in reg.get('items', {})]
    nums = [int(m[1]) for iid in ids if (m := pattern.match(iid))]
    numbering = read_json(numbering_state(out, state) / 'numbering.json', {})
    return max([1, numbering.get('next', {}).get(prefix, 1),
                *(reg.get('next_concept', 1) for reg in registries), *(n + 1 for n in nums)])


def reserve_numbers(out, items, state=None):
    """Durable high-water marks under numbering_lock; a crash may leave a gap."""
    path = numbering_state(out, state) / 'numbering.json'
    data = read_json(path, {'version': 1, 'next': {}})
    for item in items:
        match = re.match(r'^([A-Z][A-Z0-9]{1,7})_(\d{3,})_', item['id'])
        if not match:
            raise ValueError('invalid numbered creative id: ' + item['id'])
        prefix, number = match.groups()
        data['next'][prefix] = max(data['next'].get(prefix, 1), int(number) + 1)
    write_json(path, data)


def warn_duplicate_ids(out, ids):
    current = Path(out).resolve()
    wanted = set(ids)
    for iid, root, path in numbered_records(out):
        if iid in wanted and root != current:
            print(f'warning: duplicate creative id {iid} in another output root: {path}', file=sys.stderr)


def _batch(a):
    p = Path(a.batch) / "batch.json"
    if not p.exists():
        print(f"Batch file not found: {p}", file=sys.stderr)
        raise SystemExit(EXIT_ARGS)
    try:
        return validate_batch(read_json(p))
    except (ValueError, OSError) as e:
        print(f"Invalid batch {p}: {e}", file=sys.stderr)
        raise SystemExit(EXIT_ARGS)


def signal_from_stats(st, c):
    """Hook/concept signal from Meta numbers under presets/criteria.json (Max 06.10, was 87 from 30.09): winner 5+ purchases at CPA <= 80,
    proven 5+ at <= 130, promising 2+ at <= 130, loser $150 without a purchase or CPA above $150, otherwise low_data."""
    sp, pu, cpa = st.get("spend") or 0, st.get("purchases") or 0, st.get("cpa")
    if pu >= c["winner"]["min_purchases"] and cpa is not None and cpa <= c["winner"]["max_cpa"]:
        return "winner"
    if pu >= c["proven"]["min_purchases"] and cpa is not None and cpa <= c["proven"]["max_cpa"]:
        return "proven"
    if pu >= c["promising"]["min_purchases"] and cpa is not None and cpa <= c["promising"]["max_cpa"]:
        return "promising"
    if (pu == 0 and sp >= c["loser"]["min_spend_no_purchase"]) or (pu >= 2 and cpa is not None and cpa > c["loser"]["max_cpa_with_purchases"]):
        return "loser"
    return "low_data"
