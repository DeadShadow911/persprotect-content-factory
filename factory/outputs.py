# -*- coding: utf-8 -*-
"""Outputs side of the factory: ingest results -> registry/images, gallery + index HTML, csv for the CP sheet."""
from __future__ import annotations

import csv
import html
import os
import re
import sys
import urllib.request
from urllib.parse import urlsplit
from pathlib import Path
try:
    from . import media_cache
except ImportError:
    import media_cache

try:
    from .core import EXIT_RESULTS, _batch, load_registry, now_iso, read_json, write_json, state_lock, ID_RE
    from .imagecheck import check_image, verify_image
    from .textcheck import check_item, issue_summary
except ImportError:
    from core import EXIT_RESULTS, _batch, load_registry, now_iso, read_json, write_json, state_lock, ID_RE
    from imagecheck import check_image, verify_image
    from textcheck import check_item, issue_summary

# ---------------- ingest ----------------

def _file_sha(path):
    """Resolve SHA caching in both script and package import contexts."""
    try:
        from .media_cache import sha
    except ImportError:
        try:
            from media_cache import sha
        except ImportError:
            import hashlib
            return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    return sha(path)


_REVIEW_CONTRACTS = ('static_edit', 'ugc_reference_contract', 'comparison')
_SNAPSHOT_REVIEW_CONTRACTS = ('ugc_image', 'static_edit', 'ugc_reference_contract', 'broll_image', 'comparison')


def human_required(*items):
    """Union of type and saved-contract markers; an emptied contract is still a marker."""
    for item in items:
        snapshot = item.get('effective_snapshot') or {}
        if (item.get('kind') in ('ugc_reference', 'static_edit', 'broll_reference', 'comparison') or
                any(key in item for key in _REVIEW_CONTRACTS) or
                isinstance(snapshot, dict) and any(key in snapshot for key in _SNAPSHOT_REVIEW_CONTRACTS)):
            return True
    return False


def human_contract(item, rec):
    """Require consistent plan/registry types and contracts before accepting any decision."""
    required = human_required(item, rec)
    if not required:
        return False
    kind = item.get('kind')
    if not kind or kind != rec.get('kind'):
        raise ValueError('human review type missing or differs between plan and registry')
    snapshots = [value.get('effective_snapshot') or {} for value in (item, rec)]
    if any(not isinstance(value, dict) for value in snapshots):
        raise ValueError('invalid saved human review contract')
    for left, right, keys in ((item, rec, _REVIEW_CONTRACTS), (*snapshots, _SNAPSHOT_REVIEW_CONTRACTS)):
        for key in keys:
            if key in left or key in right:
                if not left.get(key) or left.get(key) != right.get(key):
                    raise ValueError('human review contract missing or differs: ' + key)
    snapshot = snapshots[0]
    if 'broll_image' in snapshot and kind != 'broll_reference':
        raise ValueError('B-roll image type contradicts saved contract')
    edit = 'static_edit' in item or 'static_edit' in snapshot
    ugc = ('ugc_reference_contract' in item or 'ugc_reference_contract' in snapshot or 'ugc_image' in snapshot)
    if (edit and (ugc or kind not in ('static_edit', 'image')) or
            ugc and kind not in ('ugc_reference', 'image') or
            'ugc_image' in snapshot and kind != 'ugc_reference'):
        raise ValueError('human review type contradicts saved contract')
    return True


def human_approval(rec, bdir):
    from static_edit import human
    human(rec.get('verdict_reviewer'),rec.get('verdict_reason'),existing=True)
    path=Path(bdir)/(rec.get('local_path') or '')
    if (rec.get('verdict')!='approve' or not rec.get('job_id') or rec.get('verdict_job')!=rec['job_id'] or
            not rec.get('verdict_file_sha256') or not _inside(path,Path(bdir)) or
            not path.is_file() or _file_sha(path)!=rec['verdict_file_sha256']):
        raise ValueError('current human approval bound to this PNG SHA required')

def _validated_results(rows, batch):
    if not isinstance(rows, list):
        raise ValueError("results must be a list")
    indexes = {it["index"] for it in batch["items"]}
    results = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("each result must be an object")
        index = row.get("index")
        if type(index) is not int or index not in indexes:
            raise ValueError("each result needs an integer index present in the batch")
        if index in results:
            raise ValueError(f"duplicate result index {index}")
        row = dict(row)
        status = row.get("status")
        if status in ("pending", "in_progress"):
            status = "unknown"
        if status not in ("completed", "failed", "unknown"):
            raise ValueError(f"invalid status for index {index}")
        row["status"] = status
        if status == "completed":
            url = row.get("url")
            if not isinstance(url, str) or not url or any(c.isspace() for c in url):
                raise ValueError(f"completed result {index} needs an HTTPS URL")
            parsed = urlsplit(url)
            from jobs import valid_url
            if not valid_url(url):
                raise ValueError(f"completed result {index} needs an HTTPS URL")
        results[index] = row
    return results


def _valid_image(path):
    try:
        with path.open("rb") as fh:
            head = fh.read(8)
        return head.startswith(bytes.fromhex("89504e470d0a1a0a")) or head.startswith(bytes.fromhex("ffd8ff"))
    except OSError:
        return False


def _inside(path, bdir):
    try:
        return path.resolve().is_relative_to(bdir.resolve())
    except (OSError, ValueError, RuntimeError):
        return False


def bound_artifact(batch, bdir, rec, job, rows, *, legacy_origin=None, allow_failed=False, registry=None, stamp=None):
    """Verify the exact current job artifact, not just any valid batch PNG."""
    import hashlib
    transaction=read_json(Path(bdir)/'edit-composite-transaction.json',{})
    if transaction and transaction.get('status')!='committed':
        raise ValueError('pending composite transaction: run edit composite for its batch')
    binding=rec.get('artifact_binding')
    legacy = binding is None and legacy_origin is not None
    binding = binding or {}
    item=next((it for it in batch['items'] if it['id']==rec.get('id')),None)
    if item is None:
        raise ValueError('artifact binding: record is not in this batch')
    if human_required(item,rec):
        import jobs as J
        from verdict_tx import validate_job
        journal=J.load_jobs(Path(bdir),batch)
        current=journal['jobs'].get(str(item['index']),{})
        result=_validated_results(rows,batch).get(item['index'])
        ev=J.evidence_map(batch,{item['id']:rec},rows)[item['index']]
        validate_job(batch,item,rec,current,journal,ev)
        if (job!=current or rec.get('blocked') or not result or
                any(result.get(k)!=current.get(k) for k in ('job_id','status','url')) or
                ev['status']=='conflict'):
            raise ValueError(item['id']+': inconsistent human artifact journal/results/registry')
    if (rec.get('batch_id')!=batch['batch_id'] or not rec.get('job_id') or rec.get('job_id')!=job.get('job_id') or
        rec.get('status') not in (('completed','failed') if allow_failed else ('completed',)) or
        rec.get('status')!=job.get('status') or job.get('blocked') or
        any(rec.get(k)!=item.get(k) for k in ('prompt','model','ratio'))):
        raise ValueError(item['id']+': stale artifact job/plan binding')
    result=next((r for r in (rows or []) if r.get('index')==item['index'] and r.get('job_id')==job.get('job_id')),None)
    sources=[s for s in (job,result) if s and s.get('job_id')==rec.get('job_id')]
    native={s['native_path'] for s in sources if s.get('native_path')}
    canonical = 'img/'+item['id']+'.png'
    local = rec.get('local_path') or (canonical if legacy else '')
    expected=next(iter(native)) if len(native)==1 else (local if legacy else canonical)
    path=Path(bdir)/local
    if (len(native)>1 or not sources or local!=expected or
        (not legacy and (binding.get('job')!=rec.get('job_id') or binding.get('path')!=local)) or
        not _inside(path,Path(bdir)) or path.name!=item['id']+'.png' or
        path.resolve().name!=item['id']+'.png' or not path.is_file()):
        raise ValueError(item['id']+': artifact path does not belong to the current job; ingest its result first')
    verified = verify_image(path)
    if not verified['ok'] or verified.get('check')!='png-full':
        raise ValueError(item['id']+': unsafe or invalid PNG binding')
    if rec.get('native_path') and rec['native_path']!=local:
        raise ValueError(item['id']+': artifact path conflicts with the recorded native file')
    for iid, other in (registry or {}).get('items',{}).items():
        if iid == item['id'] or not other.get('local_path'):
            continue
        other_dir = Path(bdir) if other.get('batch_id')==batch['batch_id'] else Path(bdir).parent/other.get('batch_id','')
        other_path = other_dir/other['local_path']
        if other_path.resolve()==path.resolve() or (other_path.is_file() and os.path.samefile(path,other_path)):
            raise ValueError(item['id']+': artifact file is reused by '+iid)
    sha=_file_sha(path)
    if (not legacy and binding.get('sha256')!=sha) or any(s.get('native_sha256') and s['native_sha256']!=sha for s in [rec,*sources]):
        raise ValueError(item['id']+': artifact hash changed since ingest')
    if legacy:
        rec.update(local_path=local, artifact_binding=dict(job=rec['job_id'],path=local,sha256=sha,origin=legacy_origin,at=stamp or now_iso()))
    return path,sha


def _safe_record(rec, bdir):
    if rec.get("local_path") and not _inside(bdir / rec["local_path"], bdir):
        rec["local_path"] = None
        rec["download_error"] = "path escapes batch dir"
        rec["risk_flags"] = list(dict.fromkeys([*rec.get("risk_flags", []), "image_error"]))
        return False
    return True


def _registry(state, bdir):
    registry = load_registry(state)
    invalid = []
    for key, rec in list(registry["items"].items()):
        if not ID_RE.fullmatch(key) or not isinstance(rec, dict) or not ID_RE.fullmatch(str(rec.get("id", key))):
            invalid.append(key)
            del registry["items"][key]
        else:
            _safe_record(rec, bdir)
    if invalid:
        print("Skipped invalid registry ids: " + ", ".join(repr(k) for k in invalid), file=sys.stderr)
    return registry


def _inspect(rec, path):
    verified = verify_image(path)
    try:
        rec["image"] = {**check_image(path, rec["ratio"]), "verified": verified["ok"], "check": verified["check"]}
    except Exception as exc:
        rec["image"] = {"error": str(exc), "verified": verified["ok"], "check": verified["check"]}
    if rec["image"].get("ratio_ok") is False:
        rec["risk_flags"].append("ratio_mismatch")
    if rec["image"].get("error") or not verified["ok"]:
        rec["risk_flags"].append("image_error")
    return verified


def _download(rec, dest, bdir, no_download, force=False):
    rec.pop("image", None)
    rec["risk_flags"] = [f for f in rec.get("risk_flags", []) if f not in ("ratio_mismatch", "image_error")]
    part = dest.with_name(dest.name + ".part")
    if not _inside(dest, bdir) or not _inside(part, bdir):
        rec.update(local_path=None, download_error="path escapes batch dir")
        rec["risk_flags"].append("image_error")
        return
    try:
        part.unlink(missing_ok=True)
        valid = _valid_image(dest) and verify_image(dest)["ok"]
        if force or not valid:
            rec.pop("text_check", None)
            rec["local_path"] = None
            if dest.exists() and not valid:
                verification = _inspect(rec, dest)
                rec["download_error"] = verification["reason"] or "invalid image signature"
            if no_download:
                return
            dest.parent.mkdir(parents=True, exist_ok=True)
            if rec.get("executor") == "chatgpt_codex" or urlsplit(rec["url"]).scheme in ("chatgpt", "external"):
                raise ValueError("local ChatGPT native image missing or invalid; never download")
            urllib.request.urlretrieve(rec["url"], part)
            rec["risk_flags"] = [f for f in rec["risk_flags"] if f not in ("ratio_mismatch", "image_error")]
            verification = _inspect(rec, part)
            if not _valid_image(part) or not verification["ok"]:
                raise ValueError(verification["reason"] or "invalid image signature")
            os.replace(part, dest)
        else:
            _inspect(rec, dest)
        rec["local_path"] = dest.relative_to(bdir).as_posix()
        rec.pop("download_error", None)
        if not no_download and (force or not rec.get("text_check")):
            rec["text_check"] = check_item(rec, dest)
    except Exception as e:
        rec["local_path"] = None
        rec["download_error"] = str(e)
        rec["risk_flags"] = list(dict.fromkeys([*rec["risk_flags"], "image_error"]))
        try:
            part.unlink(missing_ok=True)
        except OSError as cleanup_error:
            rec["download_error"] += f"; temporary file cleanup failed: {cleanup_error}"


_POLICY_CACHE: dict = {}


def _policy_presets():
    """Today's dossier rules (presets/*.json), reloaded only when a preset file changes."""
    folder = Path(__file__).resolve().parent / "presets"
    key = tuple((f.name, f.stat().st_mtime_ns) for f in sorted(folder.glob("*.json")))
    if _POLICY_CACHE.get("key") != key:
        try:
            from .prompt_builder import load_presets
        except ImportError:
            from prompt_builder import load_presets
        _POLICY_CACHE.update(key=key, presets=load_presets())
    return _POLICY_CACHE["presets"]


def copy_policy(rec) -> list:
    """Re-check the copy printed on a generated image against TODAY's dossier lint and guardrails (04.10.2026: 14 early
    images carried copy the current rules block; an approval must not ship them). Mirrors factory.plan: lint blocks +
    brand/claim/number guardrail flags. Returns blocking rule names; [] when clean or when the record has no copy."""
    copy = rec.get("copy")
    if not isinstance(copy, dict) or not copy:
        return []
    try:
        from .lint import lint_item
        from .prompt_builder import allowed_number_sources, check_guardrails
    except ImportError:
        from lint import lint_item
        from prompt_builder import allowed_number_sources, check_guardrails
    presets = _policy_presets()
    hook_text = rec.get("hook") or ""
    meta = next((h for h in presets["hooks"] if h["text"].strip().casefold() == hook_text.strip().casefold()), None)
    from lint import quiz_strings
    findings = lint_item(copy, meta, presets["guardrails"], quiz_strings(rec))
    if rec.get('hero_setting') or (rec.get('effective_snapshot') or {}).get('hero_setting'):
        from lint import authority_findings
        findings.extend(authority_findings(copy))
    if (rec.get('effective_snapshot') or {}).get('surface') or (rec.get('effective_snapshot') or {}).get('diagnostic'):
        from lint import authority_findings
        from surfaces import shame_findings
        findings.extend(authority_findings(copy) + shame_findings(copy))
    for field in ("explain", "bullets"):
        for line in copy.get(field, []) or []:
            findings.extend(lint_item({"sub": line}, {}, presets["guardrails"]))
    rules = {f"lint:{f['rule']}" for f in findings if f.get("level") == "block"}
    angle = presets["angles"].get(rec.get("angle"), {}) if isinstance(presets.get("angles"), dict) else {}
    persona = presets["personas"].get(rec.get("persona")) if rec.get("persona") else None
    formula = bool((rec.get("effective_snapshot") or {}).get("formula_ast"))
    if formula:  # mirror concepts.plan_snapshot_items: formula copy may only quote the angle's proof points (REVIEW-32 P1-2)
        allowed = list(angle.get("proof_points", []))
    else:
        allowed = allowed_number_sources(angle, persona) + ([meta["attribution"]] if meta and meta.get("attribution") else [])
    diagnostic = (rec.get('effective_snapshot') or {}).get('diagnostic')
    if diagnostic:  # lesson 7: answer options of the live quiz ("10+", "2–5 years") are product UI, compiled and gated by diagnostics.flags
        allowed = allowed + [x for r in diagnostic.get('rows', []) for x in [r.get('text', ''), *r.get('options', [])]]
    flags = check_guardrails(copy, hook_text if meta and not formula else "", presets["guardrails"], allowed, True)
    rules |= {f for f in flags if f.split(":")[0] in ("brand", "claim", "number")}
    return sorted(rules)


def _qa(rec, bdir=Path("."), *, item=None, allow_pending_review=False):
    try:
        if item is None:
            batch = read_json(Path(bdir)/'batch.json', {})
            item = next((it for it in batch.get('items', []) if it.get('id') == rec.get('id')), {})
        from comparisons import is_comparison
        if is_comparison(item) or is_comparison(rec):
            from comparison_qa import gate
            try:
                gate(item, bdir)
                return ['ok'] if not copy_policy(rec) else ['copy_policy']
            except (ValueError, OSError, KeyError, TypeError):
                return ['comparison_qa_or_blind']
        edit = any(value.get('kind') == 'static_edit' or 'static_edit' in value or
                   isinstance(value.get('effective_snapshot'), dict) and 'static_edit' in value['effective_snapshot']
                   for value in (item, rec))
        if edit:
            human_contract(item, rec)
    except (ValueError, OSError, KeyError, TypeError, AttributeError):
        return ['human_review_contract']
    if edit:
        try:
            from static_edit import gate, PendingHumanReview
            gate(rec,bdir)
            return ['ok']
        except PendingHumanReview:
            return ['ok'] if allow_pending_review else ['static_edit_qa']
        except (ValueError,OSError,KeyError,TypeError):
            return ['static_edit_qa']
    if rec.get('kind') == 'external_image' or str(rec.get('model', '')).startswith('external:'):
        try:
            from external_images import check_record
            check_record(rec, bdir)
        except (ValueError, OSError, KeyError, TypeError):
            return ['external_binding']
    checked = rec.get('text_check')
    status = checked.get('status') if isinstance(checked, dict) else None
    if status == 'recovered':
        from textcheck import valid_recovery
        status = 'pass' if valid_recovery(rec, Path(bdir) / (rec.get('local_path') or '')) else 'fail'
    text_flags = ["text_fail"] if status == "fail" else []
    from production import forbidden_text, ocr_groups
    if forbidden_text(rec, _policy_presets()['guardrails'], rec.get('copy', {}), rec.get('prompt', ''), checked):
        text_flags.append('forbidden_text')
    if rec.get('copy') and (status not in ('pass', 'fail') or not list(ocr_groups(checked))):
        text_flags.append('text_unchecked')
    if rec.get("status") == "failed":
        return ["failed", *text_flags]
    if not rec.get("local_path") or not (Path(bdir) / rec["local_path"]).is_file():
        return ["no_file", *text_flags]
    flags = text_flags + [f for f in ("ratio_mismatch", "image_error") if f in rec.get("risk_flags", [])]
    image = rec.get("image", {})
    if image.get("ratio_ok") is False and "ratio_mismatch" not in flags:
        flags.append("ratio_mismatch")
    if image.get("error") and "image_error" not in flags:
        flags.append("image_error")
    if image.get("verified") is not True:
        flags.append("not_verified")
    elif image.get("check") != "png-full":
        flags.append("jpeg_not_verified")  # marker-only check is not a decode; never counts as ready
    if copy_policy(rec):
        flags.append("copy_policy")  # printed copy breaks today's dossier rules: never ready, never in an album
    return flags or ["ok"]


@media_cache.command
def ready(rec, bdir=Path("."), *, item=None):
    """Return readiness and its blocking reason; relative files use the batch dir."""
    if rec.get("status") != "completed":
        return False, "not_completed"
    try:
        if item is None:
            batch = read_json(Path(bdir)/'batch.json', {})
            item = next((it for it in batch.get('items', []) if it.get('id') == rec.get('id')), {})
        required = human_contract(item, rec)
    except (ValueError, OSError, TypeError, AttributeError):
        return False, 'human_review_contract'
    if required:
        try:
            import jobs as J
            batch=read_json(Path(bdir)/'batch.json')
            journal=J.load_jobs(Path(bdir),batch)
            bound_artifact(batch,Path(bdir),rec,journal['jobs'].get(str(item['index']),{}),
                           read_json(Path(bdir)/'results.json'))
        except (ValueError,OSError,KeyError,TypeError,AttributeError):
            return False,'human_artifact_binding'
        try:human_approval(rec,bdir)
        except (ValueError,OSError,TypeError):return False,'human_sha_approval_required'
    qa = _qa(rec, bdir, item=item)
    if qa != ["ok"]:
        return False, ",".join(qa)
    if (rec.get("verdict") != "approve" or not rec.get("job_id")
            or rec.get("verdict_job") != rec.get("job_id")):
        return False, "stale_verdict"
    if 'verdict_file_sha256' in rec:
        import hashlib
        path = Path(bdir)/rec.get('local_path', '')
        if not rec['verdict_file_sha256'] or not path.is_file() or _file_sha(path) != rec['verdict_file_sha256']:
            return False, 'unbound_or_changed_verdict_file'
    return True, None


def _write_approved(b, bdir, registry):
    approved, blocked = [], []
    for it in b["items"]:
        rec = registry["items"].get(it["id"], {})
        is_ready, reason = ready(rec, bdir, item=it)
        if is_ready:
            approved.append(it["id"])
        elif rec.get("verdict") == "approve":
            if rec.get("text_check", {}).get("status") == "fail":
                reason += "; text_fail: " + issue_summary(rec["text_check"])
            blocked.append(it["id"] + ": " + reason)
    for name, lines in (("approved.txt", approved), ("approved-blocked.txt", blocked)):
        (bdir / name).write_text("\n".join(lines) + ("\n" if lines else ""),
                                 encoding="utf-8", newline="\n")


@media_cache.command
def cmd_ingest(a):
    b = _batch(a)
    bdir = Path(a.batch)
    rpath = Path(a.results) if a.results else bdir / "results.json"
    if not rpath.exists():
        print(f"Results file not found: {rpath}", file=sys.stderr)
        return EXIT_RESULTS
    try:
        results = _validated_results(read_json(rpath), b)
    except (ValueError, OSError) as e:
        print(f"Invalid results: {' '.join(str(e).splitlines())}.", file=sys.stderr)
        return EXIT_RESULTS
    state = Path(a.state)
    try:
        with state_lock(bdir), state_lock(Path(a.state)):
            # A composite may have rebound the result while ingest waited for
            # these locks. Never write a pre-lock native SHA back to the registry.
            results = _validated_results(read_json(rpath), b)
            registry = _registry(state, bdir)
            img = bdir / "img"
            done = 0
            for it in b["items"]:
                existing = registry["items"].get(it["id"])
                if it["index"] not in results and existing is not None:
                    done += existing.get("status") == "completed"
                    continue
                from_file = it["index"] in results
                r = results.get(it["index"], {"status": "unknown", "url": None, "job_id": None, "error": "no result"})
                rec = dict(it)
                rec.update({"batch_id": b["batch_id"], "job_id": None, "status": "unknown", "url": None,
                            "error": None, "local_path": None, "verdict": None})
                rec.update(existing or {})
                # provenance for the journal: only ingest's own fallback means "never submitted"; a row from any results file never does
                rec["never_submitted"] = (not from_file) and (existing or {}).get("never_submitted", True)
                # a result's identity is its job AND its url: a new job, or a new url for the same job, is a new result
                # (the old file and any approval must never be reused for it)
                job_changed = bool(r.get("job_id")) and bool(existing and existing.get("job_id")) and r["job_id"] != existing["job_id"]
                # a renewed signed url (same host and path, different query) is the same file; a different path is a different result
                url_key = lambda u: (urlsplit(u).netloc, urlsplit(u).path)
                url_changed = bool(r.get("url")) and bool(existing and existing.get("url")) and url_key(r["url"]) != url_key(existing["url"])
                new_result = (existing is not None and r["status"] in ("completed", "failed")
                              and bool(existing.get("job_id") or existing.get("url"))
                              and (job_changed or url_changed))
                if new_result:
                    rec.pop('artifact_binding',None)
                    rec.pop("text_check", None)
                    previous = {key: existing.get(key) for key in
                                ("job_id", "url", "local_path", "verdict")}
                    previous["replaced_at"] = now_iso()
                    rec["history"] = (list(rec.get("history", [])) + [previous])[-10:]
                    rec["verdict"] = rec["verdict_job"] = rec["verdict_at"] = None
                    rec["job_id"] = r.get("job_id")
                    if r["status"] == "failed":
                        rec["local_path"] = rec["url"] = None
                if (r["status"] in ("completed", "failed")
                        and not ((existing or {}).get("job_id")
                                 and (existing or {}).get("status") in ("completed", "failed"))):
                    rec["verdict"] = rec["verdict_job"] = rec["verdict_at"] = None
                if not (rec["status"] == "completed" and r["status"] == "unknown"):
                    rec.update({key: r[key] for key in ("status", "url", "job_id", "error") if key in r})
                if r.get("executor") == "chatgpt_codex":
                    from executors.chatgpt_codex import RESULT_FIELDS
                    rec.update({k: r[k] for k in RESULT_FIELDS if k in r})
                rec["ingested_at"] = now_iso()
                if rec["local_path"] and not (bdir / rec["local_path"]).is_file():
                    rec["local_path"] = None
                if rec["status"] == "completed" and rec.get("url") and rec.get("download_error") != "path escapes batch dir":
                    dest = bdir / rec["local_path"] if rec["local_path"] else img / f"{it['id']}.png"
                    _download(rec, dest, bdir, a.no_download,
                              force=new_result or bool(rec.get("history") and not rec["local_path"]))
                    if rec.get('local_path'):
                        import hashlib
                        artifact=bdir/rec['local_path']
                        sha=media_cache.sha(artifact)
                        expected=r.get('native_path') or 'img/'+it['id']+'.png'
                        if rec['local_path']==expected and (not r.get('native_sha256') or r['native_sha256']==sha):
                            binding=dict(job=rec['job_id'],path=expected,sha256=sha)
                            # Re-ingesting the same job must not bless changed bytes.
                            if not rec.get('artifact_binding') or rec['artifact_binding']==binding:
                                rec['artifact_binding']=binding
                    done += 1
                registry["items"][it["id"]] = rec
            nums = [int(m.group(1)) for k in registry["items"] for m in [re.match(r"^[A-Z0-9]+_(\d{3,})_", k)] if m]
            registry["next_concept"] = max(registry.get("next_concept", 1), max(nums, default=0) + 1)
            write_json(state / "registry.json", registry)
            _write_approved(b, bdir, registry)
    except (ValueError,TimeoutError) as e:
        print(" ".join(str(e).splitlines()), file=sys.stderr)
        return EXIT_RESULTS
    print(f"{b['batch_id']}: {done}/{len(b['items'])} completed, registry {len(registry['items'])} items -> {state / 'registry.json'}")
    _regenerate(a, bdir)
    return 0


# ---------------- gallery ----------------

GALLERY_CSS = """body{margin:0;background:#0d1630;color:#f1f3f8;font-family:system-ui,sans-serif;padding:20px}h1{font-size:22px;margin:0 0 4px}
.sub{color:#9ba7c7;font-size:13px;margin-bottom:14px}.chips{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:14px}.chips button,.v button{font:inherit;font-size:12px;padding:4px 10px;border-radius:999px;border:1px solid #2b3a63;background:#16213f;color:#f1f3f8;cursor:pointer}
.chips button[aria-pressed=true]{background:#f5c518;color:#0d1630;border-color:#f5c518}.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:14px}
.card{background:#16213f;border:1px solid #2b3a63;border-radius:6px;overflow:hidden}.card.approve{border-color:#3ecf8e}.card.reject{border-color:#ff6b6b;opacity:.6}.card.rework{border-color:#ff9f43}
.img{aspect-ratio:1;background:#1d2a4d;display:flex;align-items:center;justify-content:center}.img img{max-width:100%;max-height:100%;object-fit:contain}
.meta{padding:10px 12px;display:flex;flex-direction:column;gap:6px}.id{font-family:monospace;font-size:11px;color:#9ba7c7}.hook{font-weight:700;font-size:14px}
.tags{display:flex;flex-wrap:wrap;gap:4px}.tag{font-size:11px;padding:1px 7px;border-radius:999px;border:1px solid #2b3a63;color:#9ba7c7}.tag.risk{color:#ff6b6b;border-color:#ff6b6b}
.v{display:flex;gap:6px}.v button[data-on=true]{background:#f5c518;color:#0d1630}details{font-size:12px;color:#9ba7c7}pre{white-space:pre-wrap;font-size:11px}
.counts{font-size:13px;color:#9ba7c7;margin-bottom:10px}.tools{display:flex;gap:8px;margin-bottom:14px}.tools button{font:inherit;font-size:12px;padding:6px 12px;border-radius:6px;border:1px solid #2b3a63;background:#16213f;color:#f1f3f8;cursor:pointer}"""

GALLERY_JS = """(function(){var root=document.getElementById('gallery'),batch=root.dataset.batchId,K=root.dataset.storageKey;var V={};
document.querySelectorAll('.card').forEach(function(el){V[el.dataset.id]=el.dataset.verdict?{v:el.dataset.verdict,job:el.dataset.job,file_sha256:el.dataset.verdictFileSha256||null}:null});
try{var stored=JSON.parse(localStorage.getItem(K)||'{}');document.querySelectorAll('.card').forEach(function(el){var id=el.dataset.id,x=stored&&stored[id];if(x===null)V[id]=null;else if(x&&x.job===el.dataset.job&&x.file_sha256===el.dataset.fileSha256&&['approve','reject','rework'].includes(x.v))V[id]=x;else if(x)delete stored[id]});localStorage.setItem(K,JSON.stringify(V))}catch(e){}
function save(){try{localStorage.setItem(K,JSON.stringify(V))}catch(e){}}
function paint(){var c={approve:0,reject:0,rework:0};document.querySelectorAll('.card').forEach(function(el){var id=el.dataset.id,v=V[id]&&V[id].v;el.classList.remove('approve','reject','rework');if(v){el.classList.add(v);c[v]++}
el.querySelectorAll('.v button').forEach(function(b){b.dataset.on=String(b.dataset.v===v)})});document.getElementById('counts').textContent='Approve '+c.approve+' · Reject '+c.reject+' · Rework '+c.rework}
document.querySelectorAll('.v button').forEach(function(b){b.addEventListener('click',function(){var el=b.closest('.card'),id=el.dataset.id;V[id]=(V[id]&&V[id].v===b.dataset.v)?null:{v:b.dataset.v,job:el.dataset.job,file_sha256:el.dataset.fileSha256||null};save();paint()})});
document.querySelectorAll('.chips button').forEach(function(b){b.addEventListener('click',function(){document.querySelectorAll('.chips button').forEach(function(x){x.setAttribute('aria-pressed','false')});b.setAttribute('aria-pressed','true');
var k=b.dataset.k,v=b.dataset.f;document.querySelectorAll('.card').forEach(function(el){el.hidden=!(v==='all'||el.dataset[k]===v)})})});
document.getElementById('copy').addEventListener('click',function(){var ids=Array.from(document.querySelectorAll('.card[data-ready=\"1\"]')).filter(function(el){var x=V[el.dataset.id];return x&&x.v==='approve'&&x.job===el.dataset.job}).map(function(el){return el.dataset.id}).join('\\n');navigator.clipboard&&navigator.clipboard.writeText(ids).catch(function(){});this.textContent='Copied '+ids.split('\\n').filter(Boolean).length+' IDs'});
document.getElementById('export').addEventListener('click',function(){var a=document.createElement('a');a.href='data:application/json,'+encodeURIComponent(JSON.stringify({batch_id:batch,verdicts:V},null,1));a.download='verdicts.json';a.click()});paint()})();"""


def tile_text(item):
    return "\n".join(t["title"] + ": " + " / ".join(t["lines"]) for t in item.get("copy", {}).get("tiles", []))


def _escape(value):
    return html.escape(str(value), quote=True)


def cmd_gallery(a):
    b = _batch(a)
    bdir = Path(a.batch)
    registry = _registry(Path(a.state), bdir)
    cards = []
    for it in b["items"]:
        rec = registry["items"].get(it["id"], {})
        src = rec.get("local_path") or rec.get("url") or ""
        import hashlib
        path=bdir/(rec.get('local_path') or '')
        viewed_sha=(media_cache.sha(path) if _inside(path,bdir) and path.is_file() and verify_image(path)['ok'] else '')
        tags = [it["angle"], it["format"], it["persona"] or "", it["style"], it.get("awareness") or "", it["model"], it["ratio"]]
        tag_html = "".join(f'<span class="tag">{_escape(t)}</span>' for t in tags if t)
        qa = _qa(rec, bdir, item=it, allow_pending_review=True)
        hidden = next((f for f in qa if f in ('human_review_contract', 'static_edit_qa')), None)
        flags = dict.fromkeys([*it["risk_flags"], *rec.get("risk_flags", []), *[f for f in qa if f in ("ratio_mismatch", "image_error", "forbidden_text", "text_unchecked", "external_binding", "human_review_contract", "static_edit_qa")],
                               *[f"copy_policy: {rule}" for rule in copy_policy(rec)]])
        tag_html += "".join(f'<span class="tag risk">{_escape(f)}</span>' for f in flags)
        text_check = rec.get("text_check", {})
        if text_check.get("status") == "fail":
            tag_html += f'<span class="tag risk">текст: {_escape(issue_summary(text_check))}</span>'
        elif text_check.get("status") != "pass":
            tag_html += '<span class="tag">текст не проверен</span>'
        image = rec.get("image", {})
        dimensions = (f' · {_escape(image["width"])}×{_escape(image["height"])}'
                      if "width" in image and "height" in image else "")
        img_tag = f'<img alt="{_escape(it["id"])}" src="{_escape(src)}">' if src else '<span class="sub">no image yet</span>'
        if hidden:img_tag = f'<span class="sub">{_escape(hidden)}</span>'
        detail = [it.get("concept_ref"), (it["formula"] + " (intended)") if it.get("formula") else None,
                  it.get("kind", "reroll" if it.get("reroll") else "base") + (" (" + ", ".join(it.get("changed") or {}) + ")" if it.get("changed") else "")]
        if it.get("scene"):
            from prompt_builder import load_presets
            detail.append(load_presets().get("scenes", {}).get(it["scene"], {}).get("label", it["scene"]))
        detail.append(it.get("emotion"))
        if rec.get('origin'):
            origin=rec['origin']
            detail.append(origin.get('source','')+' · '+origin.get('original_file','')+' · SHA '+origin.get('sha256',''))
        if it.get("parent_id"):
            detail.append("⤷ " + it["parent_id"] + " (" + ", ".join(it.get("changed") or {}) + ")")
        if it.get("brand") == "on" or it.get("archetype") not in (None, "peer") or any(it.get(key) for key in ("text_density", "text_side", "framing", "vibe")):
            detail.extend(f"{key}={it[key]}" for key in ("archetype", "text_density", "text_side", "framing", "vibe", "brand", "model_reason") if it.get(key) is not None)
        if rec.get("low_res"):
            detail.append("low_res · native " + "×".join(map(str, rec.get("native_size", []))))
        detail = " · ".join(x for x in detail if x)
        concept_detail = '<div class="sub">' + _escape(detail) + '</div>' if detail else ""
        cards.append(
            f'<article class="card" data-id="{_escape(it["id"])}" data-job="{_escape(rec.get("job_id") or "")}" data-verdict="{_escape(rec.get("verdict") or "")}" data-file-sha256="{viewed_sha}" data-verdict-file-sha256="{_escape(rec.get("verdict_file_sha256") or "")}" data-ready="{int(ready(rec, bdir)[0])}" data-angle="{_escape(it["angle"])}" data-format="{_escape(it["format"])}">'
            f'<div class="img">{img_tag}</div>'
            f'<div class="meta"><div class="id">{_escape(it["id"])} · {_escape(rec.get("status", "not ingested"))}{dimensions}</div><div class="hook">{_escape(it["hook"])}</div>'
            + ('<pre class="tiles">' + _escape(tile_text(it)) + '</pre>' if tile_text(it) else '')
            + f'{concept_detail}<div class="sub">{_escape(rec.get("download_error") or "")}</div><div class="tags">{tag_html}</div><div class="v"><button data-v="approve">Approve</button><button data-v="reject">Reject</button><button data-v="rework">Rework</button></div>'
            f'<details><summary>prompt</summary><pre>{_escape(it["prompt"])}</pre></details></div></article>')
    angles = sorted({i["angle"] for i in b["items"]})
    formats = sorted({i["format"] for i in b["items"]})
    chips = '<button data-k="angle" data-f="all" aria-pressed="true">all</button>' + "".join(f'<button data-k="angle" data-f="{_escape(x)}" aria-pressed="false">{_escape(x)}</button>' for x in angles) + "".join(f'<button data-k="format" data-f="{_escape(x)}" aria-pressed="false">{_escape(x)}</button>' for x in formats)
    page = (f"<!doctype html><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>{_escape(b['batch_id'])} · gallery</title><style>{GALLERY_CSS}</style>"
            f"<h1>{_escape(b['batch_id'])}</h1><div class='sub'>{_escape(len(b['items']))} items · ~{_escape(b['est_credits'])} credits · created {_escape(b['created'])}</div>"
            f"<div class='counts' id='counts'></div><div class='tools'><button id='copy'>Copy approved IDs</button><button id='export'>Export verdicts JSON</button></div>"
            f"<div class='chips'>{chips}</div><div class='grid' id='gallery' data-batch-id='{_escape(b['batch_id'])}' data-storage-key='factory-verdicts-{_escape(b['batch_id'])}'>{''.join(cards)}</div><script>{GALLERY_JS}</script>")
    (bdir / "gallery.html").write_text(page, encoding="utf-8", newline="\n")
    write_index(Path(a.out) if a.out else bdir.parent, registry)
    print(f"-> {bdir / 'gallery.html'}")
    return 0


def write_index(out: Path, registry: dict) -> None:
    rows, tot_items, tot_credits = [], 0, 0
    for bdir in sorted(p for p in out.iterdir() if p.is_dir() and (p / "batch.json").exists()):
        path = bdir / "batch.json"
        try:
            b = read_json(path)
            done = sum(1 for i in b["items"] if registry["items"].get(i["id"], {}).get("status") == "completed")
            credits = tot_credits + b["est_credits"]
            row = f"<tr><td><a href='{_escape(bdir.name)}/gallery.html'>{_escape(b['batch_id'])}</a></td><td>{_escape(b.get('created', ''))}</td><td>{_escape(len(b['items']))}</td><td>{_escape(done)}</td><td>{_escape(b['est_credits'])}</td></tr>"
        except (ValueError, OSError, KeyError, TypeError, AttributeError) as e:
            print(f"Warning: skipping {path}: {' '.join(str(e).splitlines())}", file=sys.stderr)
            continue
        tot_items += len(b["items"])
        tot_credits = credits
        rows.append(row)
    (out / "index.html").write_text(
        f"<!doctype html><meta charset='utf-8'><title>Factory batches</title><style>{GALLERY_CSS}td,th{{padding:6px 10px;border-bottom:1px solid #2b3a63;text-align:left}}a{{color:#f5c518}}</style>"
        f"<h1>Factory batches</h1><div class='sub'>{_escape(len(rows))} batches · {_escape(tot_items)} items · ~{_escape(tot_credits)} credits</div>"
        f"<table><tr><th>batch</th><th>created</th><th>items</th><th>completed</th><th>credits</th></tr>{''.join(rows)}</table>", encoding="utf-8", newline="\n")


# ---------------- verdicts ----------------

VERDICTS = ("approve", "reject", "rework")


@media_cache.command
def cmd_verdicts(a):
    """Merge batch-wrapped or legacy flat verdicts; write approved.txt."""
    b = _batch(a)
    bdir = Path(a.batch)
    vpath = Path(a.file) if a.file else bdir / "verdicts.json"
    if not vpath.exists():
        print(f"Verdicts file not found: {vpath}", file=sys.stderr)
        return EXIT_RESULTS
    data = read_json(vpath)
    if isinstance(data, dict) and ("batch_id" in data or "verdicts" in data):
        if data.get("batch_id") != b["batch_id"]:
            print("Invalid verdicts: batch_id does not match this batch.", file=sys.stderr)
            return EXIT_RESULTS
        data = data.get("verdicts")
    if not isinstance(data, dict) or any((v.get("v") not in VERDICTS or not isinstance(v.get("job"), str)) if isinstance(v, dict) else (v not in VERDICTS and v is not None) for v in data.values()):
        print("Invalid verdicts: expected an object {id: approve|reject|rework|null}.", file=sys.stderr)
        return EXIT_RESULTS
    try:
        with state_lock(bdir), state_lock(Path(a.state)):
            registry = _registry(Path(a.state), bdir)
            import jobs as J
            journal=J.load_jobs(bdir,b)
            result_rows=read_json(bdir/'results.json',[]) or []
            ids = {it["id"] for it in b["items"]}
            unknown = sorted(set(data) - ids)
            if unknown:
                print(f"Invalid verdicts: ids not in this batch: {', '.join(unknown[:5])}.", file=sys.stderr)
                return EXIT_RESULTS
            counts = {k: 0 for k in VERDICTS}
            stale, premature, applied = [], [], 0
            evidence = None
            for it in b["items"]:
                if it["id"] in data:
                    rec = registry["items"].setdefault(it["id"], dict(it, batch_id=b["batch_id"], status="unknown", url=None, job_id=None, error=None, local_path=None))
                    try:
                        required = human_contract(it, rec)
                    except ValueError:
                        stale.append(it['id']);continue
                    if not rec.get("job_id") or rec.get("status") not in ("completed", "failed"):
                        premature.append(it["id"])
                        continue
                    value = data[it["id"]]
                    if isinstance(value, dict) and value["job"] != (rec.get("job_id") or ""):
                        stale.append(it["id"])
                        continue
                    if not isinstance(value, dict) and value is not None and rec.get("history"):
                        stale.append(it["id"])  # a flat legacy verdict can not be tied to a result that was replaced
                        continue
                    # Only the viewed SHA can bind an import. Legacy exports
                    # record a decision without approving today's unseen bytes.
                    import hashlib
                    path = bdir / rec['local_path'] if rec.get('local_path') else None
                    file_sha = (_file_sha(path)
                                if path and path.is_file() and path.suffix.lower()=='.png'
                                and _inside(path,bdir) and verify_image(path)['ok'] else None)
                    if isinstance(value,dict) and 'file_sha256' in value and value['file_sha256'] != file_sha:
                        stale.append(it['id'])
                        continue
                    if isinstance(value,dict) and value.get('v')=='approve' and rec.get('status')=='failed':
                        stale.append(it['id'])  # approve is forbidden for a failed job, as in `verdict`
                        continue
                    edit_review=None
                    from comparisons import is_comparison
                    if is_comparison(it) and isinstance(value, dict) and value.get('v') == 'approve':
                        try:
                            from comparison_qa import gate
                            gate(it, bdir)
                        except (ValueError, OSError, KeyError, TypeError):
                            stale.append(it['id']); continue
                    if is_comparison(it) and value == 'approve':
                        stale.append(it['id']); continue
                    if required and value is not None:
                        try:
                            from static_edit import human
                            if not isinstance(value,dict):raise ValueError('human SHA decision required')
                            human(value.get('reviewer'),value.get('reason'))
                            if not file_sha or value.get('file_sha256')!=file_sha:
                                raise ValueError('import requires the viewed PNG SHA')
                        except (OSError,ValueError):
                            stale.append(it['id']);continue
                    if it.get('static_edit') and value is not None:
                        try:
                            from static_edit import decision,human,digest
                            if not isinstance(value,dict) or value.get('spec_sha256')!=digest(it):
                                raise ValueError('import requires exact edit specification SHA')
                            human(value.get('reviewer'),value.get('reason'))
                            if value['v']=='approve':
                                edit_review=decision(it,bdir,value.get('file_sha256'),value.get('reviewer'),value.get('reason'),state=a.state)
                        except (OSError,ValueError):
                            stale.append(it['id']);continue
                    if isinstance(value,dict) and value.get('file_sha256'):
                        job=journal['jobs'].get(str(it['index'])) or next((r for r in result_rows if r.get('index')==it['index'] and r.get('job_id')==rec['job_id']),{})
                        try:
                            if job.get('job_id') in journal.get('disputed_jobs',[]):raise ValueError('disputed artifact job')
                            # Same current-job check as `verdict` (REVIEW-38-r4 #1): conflicting jobs/results/registry
                            # evidence must never produce a bound, export-ready approve through the gallery import.
                            from verdict_tx import validate_job
                            if evidence is None:
                                evidence = J.evidence_map(b, registry['items'], result_rows)
                            validate_job(b, it, rec, job, journal, evidence[it['index']])
                            # Same binding rules as `verdict` (BRIEF-38-fix3): a pre-wave-38 record is bound to the viewed PNG
                            # at import, and a failed job with its own PNG may still be rejected or sent to rework.
                            bound_artifact(b,bdir,rec,job,result_rows,
                                           legacy_origin='failed_at_import' if rec.get('status')=='failed' else 'legacy_at_import',
                                           allow_failed=value.get('v') in ('reject','rework'),registry=registry)
                        except (OSError,ValueError):
                            stale.append(it['id']);continue
                    rec["verdict"] = value["v"] if isinstance(value, dict) else value
                    rec.pop('edit_human',None)
                    if edit_review:rec['edit_human']=edit_review
                    # Every imported row replaces its decision provenance, including
                    # legacy/null rows: never bind an old person's evidence to new bytes.
                    rec['verdict_reviewer']=value.get('reviewer') if isinstance(value,dict) else None
                    rec['verdict_reason']=value.get('reason') if isinstance(value,dict) else None
                    rec["verdict_job"] = rec["job_id"] if rec["verdict"] is not None else None
                    viewed_sha=value.get('file_sha256') if isinstance(value,dict) else None
                    rec['verdict_file_sha256'] = viewed_sha if rec['verdict'] is not None else None
                    rec['verdict_file_binding_reason'] = (None if viewed_sha or rec['verdict'] is None
                                                         else 'legacy import without viewed SHA: без привязки')
                    applied += 1
                    rec["verdict_at"] = now_iso() if rec["verdict"] is not None else None
            for it in b["items"]:
                v = registry["items"].get(it["id"], {}).get("verdict")
                if v in counts:
                    counts[v] += 1
            _write_approved(b, bdir, registry)
            if stale:
                print(f"stale ({len(stale)}): " + ", ".join(stale), file=sys.stderr)
            if premature:
                print(f"premature ({len(premature)}): " + ", ".join(premature), file=sys.stderr)
            write_json(Path(a.state) / "registry.json", registry)
    except TimeoutError as e:
        print(" ".join(str(e).splitlines()), file=sys.stderr)
        return EXIT_RESULTS
    print(f"{b['batch_id']}: approve {counts['approve']} · reject {counts['reject']} · rework {counts['rework']} -> {bdir / 'approved.txt'}")
    if applied:
        _regenerate(a, bdir)
    return EXIT_RESULTS if not applied else 0


def cmd_verdict(a):
    """One chat verdict, bound to the current journal AND ingested result."""
    return cmd_bound_verdict(a)


def cmd_bind_legacy(a):
    import json
    from verdict_tx import bind_legacy
    try:
        report = bind_legacy(_batch(a),Path(a.batch),Path(a.state),dry=a.dry)
        print(json.dumps(report,ensure_ascii=False,indent=2))
        return EXIT_RESULTS if report['refused'] else 0
    except (OSError,ValueError,TimeoutError) as exc:
        print(str(exc),file=sys.stderr)
        return EXIT_RESULTS


def cmd_bound_verdict(a):
    from verdict_tx import commit
    from pack import referenced_base, followup_command
    try:
        b, bdir, state = _batch(a), Path(a.batch), Path(a.state)
        ids = a.ids.split(',') if getattr(a,'ids',None) else [a.id]
        if getattr(a,'more',None) and (a.v != 'rework' or len(ids)!=1):
            raise ValueError('--more requires single --id and --v rework')
        if len(ids)==1 and b.get('pack',{}).get('base_ref')==ids[0]:
            bdir,b,_ = referenced_base(bdir,b)
            # As before wave 38: the follow-up and the gallery/CSV regeneration use the batch that owns the base.
            import argparse
            a = argparse.Namespace(**vars(a)); a.batch = str(bdir)
        followup=followup_command(a) if getattr(a,'more',None) else None
        decisions = commit(b,bdir,state,ids,a.v,a.reason,a.reviewer)
        _regenerate(a,bdir)
        for iid,decision in decisions.items():
            print(f"{iid}: {a.v} (job {decision['job']}) · файл {decision['file_sha256'] or 'без привязки к файлу'}")
            if a.v=='approve':
                rec=load_registry(state)['items'][iid]
                ok,why=ready(rec,bdir)
                if not ok:
                    print(f"warning: {iid} is approved but NOT ready ({why}); it will not be exported"
                          + (f" — copy breaks today's rules: {', '.join(copy_policy(rec))}" if 'copy_policy' in why else ''),file=sys.stderr)
        if followup:
            print('follow-up: ' + followup)
        return 0
    except (OSError,ValueError,TimeoutError) as exc:
        print(str(exc),file=sys.stderr); return EXIT_RESULTS
    except SystemExit as exc:
        if not isinstance(exc.code,str):
            raise
        print(exc.code,file=sys.stderr); return EXIT_RESULTS


def _regenerate(a, bdir):
    """Derived artifacts (gallery, index, csv) always reflect the registry: rebuilt after ingest and after verdicts."""
    import argparse
    try:
        from .core import HERE
    except ImportError:
        from core import HERE
    a = argparse.Namespace(**vars(a))
    if not getattr(a, "out", None) or str(a.out) == str(HERE / "out"):
        a.out = str(Path(bdir).resolve().parent)
    Path(a.out).mkdir(parents=True, exist_ok=True)
    cmd_gallery(a)
    cmd_csv(a)


# ---------------- csv ----------------

def _csv_cell(value):
    text = str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@")) else text


def cmd_csv(a):
    b = _batch(a)
    bdir = Path(a.batch)
    registry = _registry(Path(a.state), bdir)
    by_concept: dict[str, dict] = {}
    for it in b["items"]:
        c = by_concept.setdefault(it["concept"], {"concept": it["concept"], "hook": it["hook"], "angle": it["angle"], "format": it["format"],
                                                   "persona": it["persona"] or "", "style": it["style"], "files": [], "status": set(), "qa": [], "verdicts": set(), **{k: it.get(k) or "" for k in ("concept_ref", "formula", "scene", "emotion", "parent_id")}})
        rec = registry["items"].get(it["id"], {})
        c["qa"].extend(_qa(rec, bdir, item=it))
        c["verdicts"].add(rec.get("verdict") or "")
        c["files"].append(it["id"]); c["status"].add(registry["items"].get(it["id"], {}).get("status") or "planned")
    extra_columns = ["concept_ref", "formula", "scene", "emotion", "parent_id"]
    new_columns = ["archetype", "text_density", "text_side", "framing", "vibe", "brand", "model_reason"]
    if any(it.get("brand") == "on" or it.get("archetype") not in (None, "peer") or any(it.get(key) for key in ("text_density", "text_side", "framing", "vibe")) for it in b["items"]):
        extra_columns += new_columns
    for concept, summary in by_concept.items():
        group = [it for it in b["items"] if it["concept"] == concept]
        for key in ("hook", "angle", "format", "persona", "style", *extra_columns):
            values = {str(it.get(key) or "") for it in group}
            summary[key] = next(iter(values)) if len(values) == 1 else "mixed"
    has_tiles = any(tile_text(it) for it in b["items"])
    if has_tiles:
        extra_columns.append("tiles")
        for c in by_concept.values():
            c["tiles"] = "\n".join(tile_text(it) for it in b["items"] if it["concept"] == c["concept"])
    path = bdir / "concepts.csv"
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["concept", "hook", "angle", "format", "persona", "style", "files", "status", "drive_folder", "author", "qa", "verdict", *extra_columns])
        for c in by_concept.values():
            w.writerow([_csv_cell(value) for value in [c["concept"], c["hook"], c["angle"], c["format"], c["persona"], c["style"], " ".join(c["files"]), "/".join(sorted(c["status"])), "", "AI Factory", ",".join(c["qa"]), next(iter(c["verdicts"])) if len(c["verdicts"]) == 1 else "mixed", *[c[k] for k in extra_columns]]])
    item_columns = ["id", "concept", "concept_ref", "kind", "parent_id", "vary", "changed", "locked", "hook_id", "persona", "style", "format", "ratio", "scene", "scene_source", "emotion", "formula", "awareness"]
    if any(it.get("brand") == "on" or it.get("archetype") not in (None, "peer") or any(it.get(key) for key in ("text_density", "text_side", "framing", "vibe")) for it in b["items"]):
        item_columns += new_columns
    if any(it.get("experiment") for it in b["items"]):
        item_columns += ["experiment", "base_ref"]   # one-factor designs from plan --from-file (label/base)
    if has_tiles:
        item_columns.append("tiles")
    with open(bdir / "items.csv", "w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(item_columns)
        for item in b["items"]:
            row = dict(item)
            if has_tiles:
                row["tiles"] = tile_text(item)
            row["kind"] = item.get("kind") or ("reroll" if item.get("reroll") else "base")
            row["changed"] = ";".join(f"{axis}:{pair[0]}>{pair[1]}" for axis, pair in (item.get("changed") or {}).items())
            row["locked"] = ";".join(item.get("locked") or [])
            writer.writerow([_csv_cell(row.get(key) if row.get(key) is not None else "") for key in item_columns])
    print(f"-> {path} ({len(by_concept)} concepts); items.csv ({len(b['items'])} items)")
    return 0
