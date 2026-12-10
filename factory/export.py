# -*- coding: utf-8 -*-
"""Export: a handoff package for CP — copies of ready (or all verified) files under their final names + manifest.csv + zip.

No external action: the operator uploads the folder/zip to Drive and pastes manifest rows into the CP book by hand (or a later step with a "go").
"""
from __future__ import annotations

import csv
import shutil
import sys
import zipfile
from pathlib import Path
from media_cache import command

try:
    from .core import EXIT_ARGS, EXIT_RESULTS, _batch, load_registry, now_iso, write_json
    from .outputs import _qa, ready, human_contract
except ImportError:
    from core import EXIT_ARGS, EXIT_RESULTS, _batch, load_registry, now_iso, write_json
    from outputs import _qa, ready, human_contract

COLUMNS = ["file", "concept", "hook", "angle", "format", "persona", "style", "ratio", "model", "job_id", "verdict", "qa", "prompt", "source_batch"]


@command
def select(batch: dict, registry: dict, bdir: Path, mode: str) -> tuple[list, list]:
    """mode 'ready' → only ready records (approved + verified); 'verified' → every completed, verified, flag-free record. Returns (rows, skipped)."""
    rows, skipped = [], []
    from pack import referenced_base
    source = referenced_base(bdir, batch)
    sources = [source] if source else []
    sources.extend((bdir, batch, it) for it in batch["items"])
    for source_dir, source_batch, it in sources:
        bdir = source_dir
        rec = registry["items"].get(it["id"])
        if not rec:
            skipped.append((it["id"], "not ingested")); continue
        if rec.get("batch_id") != source_batch["batch_id"]:
            skipped.append((it["id"], "missing or stale job binding")); continue
        try:
            required = human_contract(it, rec)
        except ValueError:
            skipped.append((it['id'],'human_review_contract'));continue
        if mode == "ready" or rec.get('kind') == 'external_image' or required:
            ok, reason = ready(rec, bdir, item=it)
        else:
            qa = _qa(rec, bdir, item=it)
            ok, reason = (rec.get("status") == "completed" and qa == ["ok"]), ("not_completed" if rec.get("status") != "completed" else ",".join(qa))
        if not ok:
            skipped.append((it["id"], reason)); continue
        src = (bdir / rec["local_path"]).resolve()
        if not src.is_relative_to(bdir.resolve()) or not src.is_file():
            skipped.append((it["id"], "file missing or outside the batch")); continue
        if not required and rec.get('executor') == 'chatgpt_codex' and rec.get('upscaled_path'):
            from imagecheck import verify_image, read_dimensions
            import hashlib
            upscale = (bdir / rec['upscaled_path']).resolve()
            from static_ratios import dims
            target = dims(it['ratio'])
            if (upscale.is_relative_to(bdir.resolve()) and upscale.is_file() and verify_image(upscale)['ok']
                    and read_dimensions(upscale) == target and hashlib.sha256(upscale.read_bytes()).hexdigest() == rec.get('upscaled_sha256')):
                src = upscale
        rows.append({"file": f"{it['id']}.png", "src": src, "concept": it["concept"], "hook": it["hook"], "angle": it["angle"], "format": it["format"],
                     "persona": it.get("persona") or "", "style": it["style"], "ratio": it["ratio"], "model": it["model"], "job_id": rec.get("job_id") or "",
                     "verdict": rec.get("verdict") or "", "qa": ",".join(_qa(rec, bdir, item=it)), "prompt": it["prompt"], "source_batch": source_batch["batch_id"],
                     **({'origin':rec['origin']} if rec.get('origin') else {})})
    return rows, skipped


@command
def cmd_export(a):
    """export --batch <dir> [--all-verified] [--zip]  → <batch>/export/{files, manifest.csv, manifest.json}[, <batch_id>.zip]"""
    b = _batch(a)
    bdir = Path(a.batch)
    from core import warn_duplicate_ids
    warn_duplicate_ids(bdir.parent, [it['id'] for it in b['items']])
    registry = load_registry(Path(a.state))
    mode = "verified" if getattr(a, "all_verified", False) else "ready"
    rows, skipped = select(b, registry, bdir, mode)
    if not rows:
        stale = [p for p in (bdir / "export", bdir / f"{b['batch_id']}.zip") if p.exists()]
        if stale:  # REVIEW-32 P1-3: an old package with now-blocked files must not stay where a handoff would pick it up
            stamp = now_iso().replace(":", "").replace("-", "")[:15]
            for p in stale:
                p.rename(p.with_name(f"{p.stem}.invalidated-{stamp}{p.suffix}"))
            print(f"previous export package invalidated (renamed *.invalidated-{stamp}): no file is ready any more", file=sys.stderr)
        print(f"Nothing to export in mode '{mode}': " + "; ".join(f"{i}: {why}" for i, why in skipped[:4]), file=sys.stderr)
        return EXIT_RESULTS
    out = bdir / "export"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir()
    for r in rows:
        shutil.copyfile(r["src"], out / r["file"])
    with open(out / "manifest.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(COLUMNS)
        for r in rows:
            w.writerow([("'" + str(r[c])) if str(r[c]).startswith(("=", "+", "-", "@")) else r[c] for c in COLUMNS])
    write_json(out / "manifest.json", {"batch_id": b["batch_id"], "mode": mode, "exported_at": now_iso(), "presets_hash": b.get("presets_hash"),
                                       "files": [{k: v for k, v in r.items() if k != "src"} for r in rows],
                                       "skipped": [{"id": i, "reason": why} for i, why in skipped]})
    from cadence import record_completion
    record_completion(b, bdir, rows, skipped, mode)
    msg = f"{b['batch_id']}: exported {len(rows)} file(s) ({mode}) -> {out}"
    if skipped:
        msg += f"; skipped {len(skipped)} (" + "; ".join(f"{i}: {why}" for i, why in skipped[:3]) + (", …" if len(skipped) > 3 else "") + ")"
    if getattr(a, "zip", False):
        zpath = bdir / f"{b['batch_id']}.zip"
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
            for p in sorted(out.iterdir()):
                z.write(p, p.name)
        msg += f"; zip -> {zpath}"
    print(msg)
    return 0
