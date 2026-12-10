# -*- coding: utf-8 -*-
"""VIF planner: one product request (static + video, any finite N) -> plan.json + batches + persisted queue.

Static outputs are planned by the existing static planner (factory.py plan, prefix VIF, VIF namespace out/state), so its guardrails,
dossier lint, hook queue and credit cap apply unchanged. Video outputs get a hook from the same ranked bank, a persona, a script built
from the same dossier copy rules (make_copy + angle proof points), a lint pass (lint.py) and one generation job per recipe stage.
Nothing here calls Higgsfield: a plan only estimates (cost hints dated in presets/video/recipes.json); the executor re-quotes and
reserves before any submit.
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from core import now_iso, read_json, state_lock, write_json  # noqa: E402
from prompt_builder import load_presets, make_copy  # noqa: E402
from lint import STORY_RE, STORY_TYPES, lint_item  # noqa: E402
import vif_recipes  # noqa: E402

LEVELS = ["UA", "PA", "SA", "PrA"]
AXES = {"hook", "persona", "awareness", "angle", "voice", "broll"}
MEDIA = {"static", "video"}
DEFAULT_ANGLE = "spam_calls"
WORDS_PER_S = 2.6
PAUSE_PER_LINE_S = 0.35
STATIC_KEYS = {"media", "count", "angle", "format", "awareness", "ratios", "persona", "style", "hook_id", "model"}
VIDEO_KEYS = {"media", "count", "recipe", "angle", "awareness", "persona", "duration_s", "ratio", "reference_ids", "variation_axes", "hook_ids",
              "source_static", "backdrop", "notes", "extra_inserts"}


class PlanError(ValueError):
    pass


def static_planner():
    """factory.py loaded by path as `factory_cli` (the name `factory` is also the package when run from the repo root)."""
    import importlib.util
    mod = sys.modules.get("factory_cli")
    if mod is None:
        spec = importlib.util.spec_from_file_location("factory_cli", HERE / "factory.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules["factory_cli"] = mod
        spec.loader.exec_module(mod)
    return mod


# ---------------- request ----------------

def normalize_request(req, lib, presets) -> dict:
    if not isinstance(req, dict):
        raise PlanError("request must be a JSON object")
    outs = req.get("outputs")
    if not isinstance(outs, list) or not outs:
        raise PlanError("request needs a non-empty outputs list")
    bs = req.get("batch_size", 12)
    if type(bs) is not int or not 1 <= bs <= 12:
        raise PlanError("batch_size must be an integer 1..12 (executor submits at most 12 jobs per group)")
    budget = req.get("budget_credits")
    if budget is not None and (not isinstance(budget, (int, float)) or budget < 0):
        raise PlanError("budget_credits must be a non-negative number")
    rid = req.get("request_id")
    if rid is not None and (not isinstance(rid, str) or not re.match(r"^[A-Za-z0-9][A-Za-z0-9_\-]{2,63}$", rid)):
        raise PlanError("request_id must be 3-64 letters, digits, _ or -")
    norm = []
    for n, o in enumerate(outs):
        if not isinstance(o, dict):
            raise PlanError(f"outputs[{n}] is not an object")
        media = o.get("media")
        if media not in MEDIA:
            raise PlanError(f"outputs[{n}]: media must be static or video, got {media!r}")
        count = o.get("count", 1)
        if type(count) is not int or count < 1 or count > 1000:
            raise PlanError(f"outputs[{n}]: count must be an integer 1..1000")
        keys = STATIC_KEYS if media == "static" else VIDEO_KEYS
        extra = set(o) - (keys | {"disclosure"})
        if extra:
            raise PlanError(f"outputs[{n}]: unknown fields {sorted(extra)} for {media}")
        if o.get("angle") and o["angle"] not in presets["angles"]:
            raise PlanError(f"outputs[{n}]: unknown angle {o['angle']!r}; choose one of {', '.join(presets['angles'])}")
        if o.get("awareness") and o["awareness"] not in LEVELS:
            raise PlanError(f"outputs[{n}]: awareness must be one of {LEVELS}")
        if o.get("persona") and o["persona"] not in presets["personas"]:
            raise PlanError(f"outputs[{n}]: unknown persona {o['persona']!r}")
        disclosure = o.get("disclosure", req.get("disclosure", "omit"))
        if disclosure not in ("omit", "allow"):
            raise PlanError("disclosure must be omit or allow")
        o = dict(o, count=count, disclosure=disclosure)
        if media == "video":
            rec = lib["recipes"].get(o.get("recipe"))
            if rec is None:
                raise PlanError(f"outputs[{n}]: unknown recipe {o.get('recipe')!r}; choose one of {', '.join(sorted(lib['recipes']))}")
            if rec["status"] == "blocked":
                raise PlanError(f"outputs[{n}]: recipe {rec['id']} is blocked: {rec['status_note']}")
            dur = o.get("duration_s", rec["durations"][0] if rec.get("durations") else 15)
            if dur not in rec.get("durations", [dur]):
                raise PlanError(f"outputs[{n}]: duration {dur!r} s not offered by {rec['id']} (allowed {rec['durations']})")
            ratio = o.get("ratio", rec["ratios"][0])
            if ratio not in rec["ratios"]:
                raise PlanError(f"outputs[{n}]: ratio {ratio} not offered by {rec['id']} (allowed {rec['ratios']})")
            axes = o.get("variation_axes", ["hook"])
            if not isinstance(axes, list) or set(axes) - AXES:
                raise PlanError(f"outputs[{n}]: variation_axes must be a list of {sorted(AXES)}")
            refs = o.get("reference_ids", [])
            if not isinstance(refs, list) or not all(isinstance(x, str) and x for x in refs):
                raise PlanError(f"outputs[{n}]: reference_ids must be a list of strings")
            ins = o.get("extra_inserts", [])
            if not isinstance(ins, list) or not all(isinstance(x, str) and Path(x).is_file() for x in ins):
                raise PlanError(f"outputs[{n}]: extra_inserts must be a list of existing local image files (e.g. an approved static)")
            o.update(duration_s=dur, ratio=ratio, variation_axes=axes, reference_ids=refs, extra_inserts=[str(Path(x).resolve()) for x in ins])
        else:
            ratios = o.get("ratios")
            if ratios is not None and (not isinstance(ratios, list) or not ratios):
                raise PlanError(f"outputs[{n}]: ratios must be a non-empty list like [\"1:1\", \"9:16\"]")
        norm.append(o)
    return {"request_id": rid, "title": req.get("title") or "", "budget_credits": budget, "batch_size": bs, "outputs": norm,
            "notes": req.get("notes") or ""}


def parse_order(text: str) -> dict:
    """Chat shorthand: 'static 6 angle=spam_calls ratios=1:1,9:16; video 2 recipe=faceless_voiced_montage duration=15 axes=hook; budget=40'."""
    req = {"outputs": []}
    lists = {"ratios", "axes", "refs", "hooks"}
    rename = {"axes": "variation_axes", "refs": "reference_ids", "duration": "duration_s", "hook": "hook_id", "hooks": "hook_ids"}
    for seg in [s.strip() for s in text.split(";") if s.strip()]:
        toks = seg.split()
        head = toks[0].lower()
        if head in MEDIA:
            o = {"media": head, "count": 1}
            rest = toks[1:]
            if rest and rest[0].isdigit():
                o["count"] = int(rest[0])
                rest = rest[1:]
            for t in rest:
                if "=" not in t:
                    raise PlanError(f"cannot read {t!r} in order segment {seg!r}; use key=value")
                k, v = t.split("=", 1)
                key = rename.get(k, k)
                if k in lists:
                    o[key] = [x for x in v.split(",") if x]
                elif key in ("duration_s", "count"):
                    o[key] = int(v)
                else:
                    o[key] = v
            req["outputs"].append(o)
        else:
            for t in toks:
                if "=" not in t:
                    raise PlanError(f"cannot read {t!r}; start a segment with static/video or use budget=, batch=, title=, id=")
                k, v = t.split("=", 1)
                if k == "budget":
                    req["budget_credits"] = float(v) if "." in v else int(v)
                elif k == "batch":
                    req["batch_size"] = int(v)
                elif k == "title":
                    req["title"] = v
                elif k == "id":
                    req["request_id"] = v
                else:
                    raise PlanError(f"unknown request field {k!r}")
    return req


# ---------------- video creative choices ----------------

def _hook_pool(presets, angle, awareness):
    F = static_planner()
    pool = [h for h in F._hooks_for(presets, angle, False, awareness)
            if h["type"] != "casting" and not h.get("allowed_formats")]
    return F.explore_sequence(pool, presets.get("criteria", {}).get("explore_every", 3))


def _labels_for(recipe, meta, hook, disclosure="omit"):
    labels = list(recipe.get("disclosure_labels", recipe.get("labels", []))) if disclosure == "allow" else []
    if meta.get("attribution"):
        labels.append(f"Source: {meta['attribution']}")
    if (meta.get("type") in STORY_TYPES or (not meta and STORY_RE.search(hook))) and disclosure == "allow" and "Dramatization" not in labels:
        labels.append("Dramatization")
    return labels


def _first_sentence(text: str) -> str:
    m = re.match(r"\s*(.+?[.!?])(\s|$)", text or "")
    return m.group(1) if m else (text or "").strip()


def _terminated(text: str) -> str:
    """A spoken line ends with sentence punctuation, so TTS pauses and captions split there."""
    t = text.strip()
    return t if t[-1:] in ".?!" else t + "."


def build_script(presets, recipe, angle_id, hook_meta, persona_id, awareness, duration_s):
    """Lines by beat, spoken text, estimated length; beats beyond the duration are dropped from the end of the body."""
    angle = presets["angles"][angle_id]
    persona = presets["personas"].get(persona_id) if persona_id else None
    level = awareness or (hook_meta.get("awareness") or ["PA"])[0]
    copy = make_copy(angle, hook_meta["text"], persona, ["hook", "sub", "cta"], awareness=level,
                     sub_override=(hook_meta.get("recipe") or {}).get("sub"))
    proofs = [p for p in angle.get("proof_points", []) if "money-back" not in p or level == "PrA"]
    lines = []
    for beat in recipe["beats"]:
        if beat == "hook":
            lines.append({"beat": "hook", "text": copy["hook"]})
        elif beat == "level_line" and copy.get("sub"):
            lines.append({"beat": "level_line", "text": copy["sub"]})
        elif beat == "proof_1" and proofs:
            lines.append({"beat": "proof_1", "text": proofs[0].rstrip(".") + "."})
        elif beat == "proof_2" and len(proofs) > 1:
            lines.append({"beat": "proof_2", "text": proofs[1].rstrip(".") + "."})
        elif beat == "pain" and angle.get("pains"):
            lines.append({"beat": "pain", "text": angle["pains"][0]})
        elif beat == "chat" and isinstance(angle.get("chat"), list):
            for d, t in angle["chat"]:
                lines.append({"beat": "chat", "speaker": "in" if d == "in" else "out", "text": t})
        elif beat == "problem":
            first = _first_sentence(angle.get("sa_sub") or "") or (angle.get("pains") or [""])[0]
            if first:
                lines.append({"beat": "problem", "text": _terminated(first)})
        elif beat == "mechanism" and angle.get("reveal"):
            lines.append({"beat": "mechanism", "text": _terminated(angle["reveal"])})
        elif beat == "offer" and (angle.get("short_promise") or angle.get("promise")):
            lines.append({"beat": "offer", "text": _terminated(angle.get("short_promise") or angle["promise"])})
        elif beat == "cta" and copy.get("cta"):
            cta = copy["cta"].rstrip(".")
            if recipe.get("spoken_cta"):
                cta = recipe["spoken_cta"].format(cta=cta, cta_lc=cta[:1].lower() + cta[1:])
            lines.append({"beat": "cta", "text": cta + "."})

    def est(ls):
        spoken = [l for l in ls if l["beat"] != "chat"]
        return sum(len(l["text"].split()) for l in spoken) / WORDS_PER_S + PAUSE_PER_LINE_S * len(spoken)
    segs = recipe.get("segments")
    for drop in ("proof_2",) + (() if segs else ("proof_1", "mechanism")):
        if est(lines) <= duration_s:
            break
        lines = [l for l in lines if l["beat"] != drop]
    out = {"lines": lines, "awareness": copy.get("awareness", level), "cta": copy.get("cta")}
    if segs:
        # segmented recipes (sandwich): each segment is one voice job; the spoken order is the segment order
        by_beat = {l["beat"]: l for l in lines}
        ordered, seg_text, seg_est = [], {}, {}
        for sid, beats in segs.items():
            ls = [dict(by_beat[b], segment=sid) for b in beats if b in by_beat]
            if not ls:
                raise ValueError(f"segment {sid} of {recipe['id']} has no line for angle {angle_id}")
            ordered += ls
            seg_text[sid] = " ".join(_terminated(l["text"]) for l in ls)
            seg_est[sid] = round(est(ls), 1)
        out.update(lines=ordered, segments=seg_text, segment_est_s=seg_est)
        lines = ordered
    out["spoken"] = " ".join(_terminated(l["text"]) for l in lines if l["beat"] != "chat")
    out["est_s"] = round(est(lines), 1)
    return out


def lint_script(presets, script, labels, hook_meta):
    copy = {"hook": script["lines"][0]["text"],
            "sub": [l["text"] for l in script["lines"] if l["beat"] in ("level_line", "problem", "mechanism", "offer", "proof_1", "proof_2", "pain")],
            "story": [l["text"] for l in script["lines"] if l["beat"] == "chat"] or None,
            "cta": next((l["text"] for l in script["lines"] if l["beat"] == "cta"), None), "labels": labels}
    from vif_copycheck import validate_video_copy
    issues = lint_item(copy, hook_meta, presets['guardrails'])
    issues += validate_video_copy({'id': 'legacy_script', 'script': script, 'labels': labels,
                                  'hook': script['lines'][0]['text'], 'angle': hook_meta.get('angle')},
                                 presets=presets)['issues']
    return list(dict.fromkeys(f"{f['rule']}: {str(f.get('text', ''))[:60]}" for f in issues if f['level'] == 'block'))


# ---------------- stage jobs ----------------

def _fill(template: str, ctx: dict) -> str:
    return re.sub(r"\{(\w+)\}", lambda m: str(ctx.get(m.group(1), m.group(0))), template)


def cost_hint(hints, model, params, kind, chars=0, duration=0):
    """(credits, source) from dated hints; (None, 'unknown') when no hint exists — such a job is never executable."""
    if kind == "audio":
        per = hints.get(f"{model}|per_char")
        return (round(per * chars, 2), "hint") if per is not None else (None, "unknown")
    if kind == "video":
        per = hints.get(f"{model}|{params.get('resolution')}|per_s")
        return (round(per * duration, 2), "hint") if per is not None else (None, "unknown")
    for key in (f"{model}|{params.get('resolution')}|{params.get('quality')}", f"{model}|{params.get('resolution')}"):
        if key in hints:
            return hints[key], "hint"
    return None, "unknown"


def stage_jobs(lib, presets, recipe, out, start_index):
    if recipe.get('requires_workflow'):
        raise PlanError('physical_hook requires actual-frame QC: use vif.py physical-hook start/lock/keyframe/qc/video/concat')
    persona = presets["personas"].get(out.get("persona") or "", {})
    gender = lib["persona_gender"].get(out.get("persona") or "", "male")
    voice = lib["voices"].get(gender) or lib["voices"]["male"]
    scenes = ((recipe.get("broll_scenes_by_angle") or {}).get(out.get("angle")) or recipe.get("broll_scenes")
              or ["a smartphone on a table, screen dim"])
    ctx = {"look": persona.get("look_neutral") or persona.get("look") or "An ordinary adult, no celebrity likeness",
           "setting": persona.get("setting") or "a kitchen table at home", "script": out["script"]["spoken"],
           "duration": int(out["duration_s"]), "hook": out["hook"]}
    for sid, text in (out["script"].get("segments") or {}).items():
        ctx[f"script_{sid}"] = text
        # upper-bound hint for a lipsync clip of this segment; the executor re-sets it to ceil(real voice length) before quoting
        upper = math.ceil(out["script"]["segment_est_s"][sid] * 1.15) + 1
        if sid in ("a", "c") and upper > 15:
            raise PlanError(f"lipsync segment {sid} exceeds 15 s; split required, never clamp")
        ctx[f"duration_{sid}"] = int(upper)
    jobs, by_stage = [], {}
    for st in recipe["stages"]:
        if st.get("optional") and not out.get("backdrop"):
            continue
        count = st.get("count", 1)
        if st["id"] == "broll":
            count = min(6, max(count, math.ceil(out["duration_s"] / 5)))
        for k in range(count):
            params = {}
            for key, val in (st.get("params") or {}).items():
                params[key] = int(_fill(val, ctx)) if isinstance(val, str) and re.fullmatch(r"\{duration(_\w+)?\}", val) else val
            if "aspect_ratio" in params:
                params["aspect_ratio"] = out["ratio"]
            prompt = _fill(st.get("prompt", ""), dict(ctx, broll_scene=scenes[(k + out.get("broll_offset", 0)) % len(scenes)])) if st.get("prompt") else None
            if st.get("dialogue"):
                params["dialogue"] = [{"text": _fill(d["text"], ctx), "voice_id": voice["voice_id"], "voice_type": "preset"} for d in st["dialogue"]]
            media = dict(st.get("media") or {})
            deps = sorted({i for ref in vif_recipes.stage_refs(st) for i in by_stage.get(ref, [])})
            chars = sum(len(d["text"]) for d in params.get("dialogue", [])) or len(out["script"]["spoken"])
            est, src = cost_hint(lib["cost_hints"], st["model"], params, st["kind"], chars=chars, duration=params.get("duration", out["duration_s"]))
            idx = start_index + len(jobs)
            jobs.append({"index": idx, "id": f"{out['id']}.{st['id']}{k + 1 if count > 1 else ''}", "output_id": out["id"], "stage": st["id"],
                         "kind": st["kind"], "model": st["model"], "params": params, "prompt": prompt, "media": media, "depends_on": deps,
                         "ratio": out["ratio"], "est_credits": est, "cost_source": src,
                         "risk_flags": [voice["risk"]] if st["kind"] == "audio" and voice.get("risk") else []})
            by_stage.setdefault(st["id"], []).append(idx)
    return jobs


def plan_video_outputs(spec, spec_index, lib, presets, next_no):
    F = static_planner()
    recipe = lib["recipes"][spec["recipe"]]
    axes = set(spec["variation_axes"])
    angles = list(presets["angles"])
    personas_all = list(presets["personas"])
    outs, seen = [], {}
    for k in range(spec["count"]):
        angle = spec.get("angle") or (angles[k % len(angles)] if "angle" in axes else DEFAULT_ANGLE)
        awareness = spec.get("awareness") or (LEVELS[k % len(LEVELS)] if "awareness" in axes else None)
        pool = _hook_pool(presets, angle, awareness)
        if spec.get("hook_ids"):
            pool = [h for h in presets["hooks"] if h.get("id") in spec["hook_ids"]] or pool
        if not pool:
            raise PlanError(f"spec {spec_index}: no usable hook for angle {angle} awareness {awareness}")
        start = (k if "hook" in axes else 0) + (k // len(angles) if "angle" in axes and "hook" not in axes else 0)
        chosen, script, labels, lint, skipped = None, None, None, None, []
        for j in range(len(pool)):
            meta = pool[(start + j) % len(pool)]
            persona = spec.get("persona")
            if not persona and recipe.get("needs_person"):
                persona = F.persona_for_hook(presets, meta["text"], personas_all, k if "persona" in axes else 0)
            sc = build_script(presets, recipe, angle, meta, persona, awareness, spec["duration_s"])
            lb = _labels_for(recipe, meta, meta["text"], spec.get("disclosure", "omit"))
            ln = lint_script(presets, sc, lb, meta)
            if not ln:
                chosen, script, labels, lint = meta, sc, lb, ln
                break
            skipped.append({"hook_id": meta.get("id"), "lint": ln})
        if chosen is None:
            raise PlanError(f"spec {spec_index}: every hook for {angle}/{awareness} fails the dossier lint (first: {skipped[0]})")
        key = (chosen["text"], persona, angle, script["awareness"])
        seen[key] = seen.get(key, 0) + 1
        oid = f"VIV_{next_no + len(outs):03d}"
        outs.append({"id": oid, "media": "video", "spec_index": spec_index, "variant": seen[key], "recipe": recipe["id"],
                     "recipe_status": recipe["status"], "template": recipe["template"], "angle": angle, "awareness": script["awareness"],
                     "persona": persona, "hook": chosen["text"], "hook_id": chosen.get("id"), "signal": chosen.get("signal"),
                     "script": script, "labels": labels, "disclosure": spec.get("disclosure", "omit"), "lint": lint, "lint_skipped_hooks": skipped, "duration_s": spec["duration_s"],
                     "ratio": spec["ratio"], "reference_ids": list(spec["reference_ids"]),
                     "evidence": [e.get("reference_id") for e in recipe.get("evidence", [])],
                     "broll_offset": k if "broll" in axes else 0, "backdrop": bool(spec.get("backdrop")),
                     "source_static": spec.get("source_static"), "risk_flags": [],
                     "segment_roles": recipe.get("segment_roles"), "extra_inserts": list(spec.get("extra_inserts") or [])})
        if recipe["template"] == "living_static" and not spec.get("source_static"):
            outs[-1]["risk_flags"].append("needs_source_static")
    return outs


# ---------------- static outputs (existing planner) ----------------

def plan_static_chunk(spec, n, out_dir: Path, state_dir: Path):
    cmd = [sys.executable, str(HERE / "factory.py"), "plan", "--spread", "--n", str(n), "--prefix", "AIF", "--out", str(out_dir), "--state", str(state_dir)]
    for key, flag in (("angle", "--angle"), ("format", "--format"), ("awareness", "--awareness"), ("persona", "--persona"), ("style", "--style"),
                      ("hook_id", "--hook-id"), ("model", "--model"), ("disclosure", "--disclosure")):
        if spec.get(key):
            cmd += [flag, str(spec[key])]
    if spec.get("ratios"):
        cmd += ["--ratios", ",".join(spec["ratios"])]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    if r.returncode != 0:
        raise PlanError(f"static planner refused (exit {r.returncode}): {r.stderr.strip()[:400]}")
    m = re.search(r"-> (.+batch\.json)", r.stdout)
    if not m:
        raise PlanError(f"static planner printed no batch path: {r.stdout[:200]}")
    bpath = Path(m.group(1).strip())
    return json.loads(bpath.read_text(encoding="utf-8")), bpath.parent, r.stderr.strip()


# ---------------- ids ----------------

def _next_id(root: Path, prefix: str, date: str) -> str:
    n = 1
    while (root / f"{prefix}-{date}-{n:03d}").exists():
        n += 1
    return f"{prefix}-{date}-{n:03d}"


def _video_counter(state: Path, take: int) -> int:
    path = state / "vif_counter.json"
    data = read_json(path, {"next_video": 1})
    start = data["next_video"]
    data["next_video"] = start + take
    write_json(path, data)
    return start


# ---------------- plan ----------------

def plan_request(req, out: Path, state: Path, dry: bool = False, research_file=vif_recipes._UNSET) -> dict:
    """Plan a request; a refused/failed plan removes the request and batch dirs it created, so the request_id stays usable."""
    made = []
    try:
        return _plan_request(req, out, state, dry, research_file, made)
    except BaseException:
        import shutil
        for p in reversed(made):
            if not (Path(p) / "plan.json").exists() and not (Path(p) / "jobs.json").exists():
                shutil.rmtree(p, ignore_errors=True)
        raise


def _plan_request(req, out: Path, state: Path, dry, research_file, made: list) -> dict:
    presets = load_presets()
    lib = vif_recipes.load_recipes(research_file=research_file)
    r = normalize_request(req, lib, presets)
    date = now_iso()[:10].replace("-", "")
    out.mkdir(parents=True, exist_ok=True)
    state.mkdir(parents=True, exist_ok=True)
    with state_lock(state):
        queue = read_json(state / "queue.json", {"requests": {}, "batches": []})
        if r["request_id"] and (r["request_id"] in queue["requests"] or (out / "dry" / r["request_id"]).exists()
                                or (out / "requests" / r["request_id"]).exists()):
            raise PlanError(f"request {r['request_id']} is already planned; use a new request_id or `vif.py queue`")
        root = out / ("dry" if dry else "requests")
        root.mkdir(parents=True, exist_ok=True)
        rid = r["request_id"] or _next_id(root, "REQ", date)
        rdir = root / rid
        rdir.mkdir(parents=True)
        made.append(rdir)
        static_out, static_state = (rdir / "static", rdir / "static-state") if dry else (out / "static", state / "static")
        video_root = rdir / "video" if dry else out / "video"
        total_video = sum(o["count"] for o in r["outputs"] if o["media"] == "video")
        next_no = 1 if dry else _video_counter(state, total_video)
        outputs, batches, notes = [], [], []
        for si, spec in enumerate(r["outputs"]):
            if spec["media"] == "static":
                left = spec["count"]
                while left:
                    n = min(left, r["batch_size"])
                    b, bdir, note = plan_static_chunk(spec, n, static_out, static_state)
                    made.append(bdir)
                    if note:
                        notes.append(note)
                    ids = []
                    for it in b["items"]:
                        outputs.append({"id": it["id"], "media": "static", "spec_index": si, "angle": it["angle"], "format": it["format"],
                                        "awareness": it.get("awareness"), "hook": it["hook"], "hook_id": it.get("hook_id"), "ratio": it["ratio"],
                                        "persona": it["persona"], "batch_id": b["batch_id"], "est_credits": it["est_credits"],
                                        "risk_flags": it["risk_flags"]})
                        ids.append(it["id"])
                    batches.append({"batch_id": b["batch_id"], "kind": "static", "dir": str(bdir), "outputs": ids, "jobs": len(b["items"]),
                                    "est_credits": b["est_credits"], "cost_unknown": False})
                    left -= n
            else:
                vouts = plan_video_outputs(spec, si, lib, presets, next_no)
                next_no += len(vouts)
                for c in range(0, len(vouts), r["batch_size"]):
                    chunk = vouts[c:c + r["batch_size"]]
                    video_root.mkdir(parents=True, exist_ok=True)
                    bid = _next_id(video_root, "VIV", date)
                    bdir = video_root / bid
                    made.append(bdir)
                    items = []
                    recipe = lib["recipes"][spec["recipe"]]
                    for o in chunk:
                        jobs = stage_jobs(lib, presets, recipe, o, len(items))
                        items += jobs
                        known = [j["est_credits"] for j in jobs if j["est_credits"] is not None]
                        o["est_credits"] = round(sum(known), 2)
                        o["cost_unknown"] = any(j["est_credits"] is None for j in jobs)
                        o["jobs"] = [j["id"] for j in jobs]
                        o["batch_id"] = bid
                    est = round(sum(j["est_credits"] or 0 for j in items), 2)
                    batch = {"kind": "vif_gen", "batch_id": bid, "request_id": rid, "created": now_iso(), "dry": dry,
                             "recipes_version": lib["version"], "research": lib["research"], "outputs": [o["id"] for o in chunk],
                             "est_credits": est, "items": items}
                    from hf_cli import dependency_review_plan
                    batch['dependency_review']=dependency_review_plan(bdir,items)
                    write_json(bdir / "batch.json", batch)
                    write_json(bdir / "outputs.json", chunk)
                    outputs += chunk
                    batches.append({"batch_id": bid, "kind": "video", "dir": str(bdir), "outputs": [o["id"] for o in chunk], "jobs": len(items),
                                    "est_credits": est, "cost_unknown": any(o["cost_unknown"] for o in chunk),
                                    "dependency_review":batch['dependency_review']})
        running = 0.0
        for b in batches:
            if b["cost_unknown"]:
                b["queue_status"] = "cost_unknown"
            elif r["budget_credits"] is not None and running + b["est_credits"] > r["budget_credits"]:
                b["queue_status"] = "over_budget"
            else:
                b["queue_status"] = "planned"
                running += b["est_credits"]
        plan = {"request_id": rid, "created": now_iso(), "dry": dry, "request": r, "recipes_version": lib["version"], "research": lib["research"],
                "recipe_issues": lib["issues"], "outputs": outputs, "batches": batches, "notes": notes,
                "totals": {"outputs": len(outputs), "static": sum(1 for o in outputs if o["media"] == "static"),
                           "video": sum(1 for o in outputs if o["media"] == "video"),
                           "est_credits": round(sum(b["est_credits"] for b in batches), 2),
                           "est_credits_queued": round(running, 2), "jobs": sum(b["jobs"] for b in batches),
                           "batches": len(batches), "cost_unknown_batches": sum(1 for b in batches if b["cost_unknown"])}}
        write_json(rdir / "request.json", req)
        write_json(rdir / "plan.json", plan)
        if not dry:
            queue["requests"][rid] = {"plan": str(rdir / "plan.json"), "created": plan["created"], "budget_credits": r["budget_credits"]}
            for b in batches:
                queue["batches"].append({"batch_id": b["batch_id"], "request_id": rid, "kind": b["kind"], "dir": b["dir"], "est_credits": b["est_credits"],
                                         "status": b["queue_status"], "updated": now_iso()})
            write_json(state / "queue.json", queue)
    plan["path"] = str(rdir / "plan.json")
    return plan


def summary(plan) -> str:
    t = plan["totals"]
    lines = [f"{plan['request_id']}{' (dry)' if plan['dry'] else ''}: {t['outputs']} outputs ({t['static']} static, {t['video']} video), "
             f"{t['jobs']} generation jobs in {t['batches']} batches, est ~{t['est_credits']} credits (queued {t['est_credits_queued']})"]
    for b in plan["batches"]:
        lines.append(f"  {b['batch_id']:<18} {b['kind']:<6} outputs {len(b['outputs']):>2} jobs {b['jobs']:>3} ~{b['est_credits']:>6} cr  {b['queue_status']}")
        if b.get('dependency_review'):
            lines.append('  Human review required between waves, before dependencies can be sent: '+b['dependency_review']['command'])
    lines.append(f"-> {plan['path']}")
    return "\n".join(lines)


def _performance_text(value):
    return f"{value['face']}; {value['body']}; intensity {value['intensity']}. {value.get('directive', '')}"


def concept_jobs(lib, output, start, parent_stages=()):
    """Creative choices are already resolved. Concept segmentation never uses legacy defaults."""
    from vif_assets import digest
    snap = output['effective_snapshot']
    c, r = snap['controls'], snap['resolved']
    recipe = lib['recipes'][c['recipe']]
    still = recipe['id'] == 'ugc_presenter_sandwich'
    scene = r['scene_binding']
    ctx = {'ratio': c['ratio'], 'look': r['persona_look'], 'location': scene['location'],
           'props': ', '.join(p for p in scene['props'] if 'ear' not in p),
           'archetype': r['archetype']['prompt'], 'vibe': (r.get('vibe') or {}).get('prompt', ''),
           'performance': _performance_text(r['performance_profile']['before'])}
    jobs = []
    by_stage = {}

    def add(stage, kind, model, params, prompt=None, media=None, deps=(), **extra):
        credits, src = cost_hint(lib['cost_hints'], model, params, kind,
                                 chars=sum(len(d['text']) for d in params.get('dialogue', [])), duration=params.get('duration', 0))
        index = start + len(jobs)
        item = {'index': index, 'id': f"{output['id']}.{stage}", 'output_id': output['id'], 'stage': stage,
                'kind': kind, 'model': model, 'params': params, 'prompt': prompt, 'media': media or {},
                'depends_on': list(deps), 'ratio': c['ratio'], 'est_credits': credits, 'cost_source': src,
                'risk_flags': [], 'transforms': {'crop_revision': 'original/v1'},
                'schema_sha256': r['models_schema_sha256'], **extra}
        jobs.append(item)
        by_stage[stage] = index
        return item

    image_params = {'resolution': '2k', 'aspect_ratio': c['ratio']}
    if still:
        import copy
        reference = next((i for i in parent_stages if i['stage'] == 'character'), None)
        reference_required = reference and set(output['changed']) & {'emotion', 'scene', 'archetype', 'vibe'}
        add('character', 'image', 'nano_banana_pro', dict(image_params),
            _fill(lib['concept_prompt_templates']['character'], ctx),
            media={'image_references': ['@' + reference['id']]} if reference_required else {},
            deps=[reference['index']] if reference_required else (), identity_reference=copy.deepcopy(r['identity_ref']))
    for s in ('a', 'b', 'c'):
        v = r['voice']
        add('voice_' + s, 'audio', v['model'], {'stability': v['stability'], 'similarity_boost': v['similarity_boost'],
            'dialogue': [{'text': output['script']['segments'][s], 'voice_id': v['id'], 'voice_type': 'preset'}]}, segment=s)
    if still:
        for s in ('a', 'c'):
            upper = math.ceil(output['script']['segment_est_s'][s] * 1.15) + 1
            if upper > 15:
                raise PlanError(f'lipsync {s} upper bound >15 s; validated split required')
            perf = r['performance_profile']['before' if s == 'a' else 'after']
            add('lipsync_' + s, 'video', 'wan2_7', {'resolution': '720p', 'aspect_ratio': c['ratio'], 'duration': upper},
                _fill(lib['concept_prompt_templates']['lipsync'], dict(ctx, performance=_performance_text(perf))),
                {'start_image': '@character', 'audio_references': ['@voice_' + s]},
                deps=[by_stage['character'], by_stage['voice_' + s]], segment=s, performance=perf)
    beats = r['beats']
    body = [b for b in beats if b['semantic_role'] not in ('hook', 'proof', 'cta')]
    # Three source-specific insert groups; every middle beat has an explicit binding.
    groups = [body[:2], body[2:-1], body[-1:]] if len(body) >= 4 else [[b] for b in body]
    groups = [g for g in groups if g]
    for n, group in enumerate(groups, 1):
        subjects = [b['visual_subject'] for b in group]
        if n == 1:
            visual = scene['moment'] + '; props: ' + ', '.join(scene['props'])
        elif any(s in ('listings', 'feature', 'advantage') for s in subjects):
            visual = 'an own illustrative metaphor of personal-detail listings: plain blank index cards by a closed tablet, no product UI'
        else:
            visual = 'an own illustrative metaphor of requests: hands putting blank paper forms into envelopes, no claimed results or product UI'
        add('insert' + str(n), 'image', 'nano_banana_pro', dict(image_params),
            f"Vertical candid documentary photo at {scene['location']}: {visual}. Natural light, no faces in focus, no readable text, no logos, no captions.",
            beat_ids=[b['id'] for b in group], visual_subject=subjects, source_scene_sha256=scene['facts_sha256'])
    return jobs


def plan_concepts(rows, out, state, dry=False, research_file=vif_recipes._UNSET, disclosure="omit"):
    """Resolve and audit the entire file before IDs, queue or batch writes. One DAG/batch."""
    import copy
    from vif_concepts import resolve_rows
    from vif_assets import bind_stages, digest, forecast
    from vif_copycheck import require_copy
    from vif_audit import audit_outputs
    out, state = Path(out), Path(state)
    presets, lib = load_presets(), vif_recipes.load_recipes(research_file=research_file)
    from production import configure
    presets = configure(presets, disclosure=disclosure)
    try:
        outputs, notes = resolve_rows(rows, presets, lib)
        items = []
        for o in outputs:
            parent_stages = [i for i in items if i['output_id'] == o.get('base_ref')]
            items += concept_jobs(lib, o, len(items), parent_stages)
        bind_stages(items)
        for o in outputs:
            stages = [i for i in items if i['output_id'] == o['id']]
            o['copy_check'] = require_copy(o, stages, presets)
            o['effective_snapshot']['stages'] = copy.deepcopy(stages)
            parent = next((p for p in outputs if p['id'] == o.get('base_ref')), None)
            identity = o['effective_snapshot']['resolved']['identity_ref']
            if parent and 'persona' not in o['changed']:
                identity.update(parent['effective_snapshot']['resolved']['identity_ref'])
            else:
                identity['character_input_sha256'] = next((i['input_sha256'] for i in stages if i['stage'] == 'character'), None)
        audit = audit_outputs(outputs, items, presets)
        if audit['conflicts']:
            raise PlanError('; '.join(audit['conflicts']))
    except ValueError as exc:
        raise PlanError(str(exc)) from exc
    date = now_iso()[:10].replace('-', '')
    # No writes above this line, including on refusal.
    state.mkdir(parents=True, exist_ok=True)
    with state_lock(state):
        root = out / ('dry' if dry else 'requests')
        rid = _next_id(root, 'REQ', date)
        rdir = root / rid
        video_root = rdir / 'video' if dry else out / 'video'
        bid = _next_id(video_root, 'VIV', date)
        bdir = video_root / bid
        first = 1 if dry else _video_counter(state, len(outputs))
        remap = {o['id']: f'VIV_{first + n:03d}' for n, o in enumerate(outputs)}
        for i in items:
            i['output_id'] = remap[i['output_id']]
            i['id'] = i['output_id'] + '.' + i['stage']
            for field, refs in i['media'].items():
                if isinstance(refs, list):
                    i['media'][field] = ['@' + remap[ref[1:].split('.')[0]] + '.' + ref.split('.', 1)[1]
                                         if isinstance(ref, str) and ref.startswith('@VIV_') and '.' in ref else ref for ref in refs]
        bind_stages(items)
        for o in outputs:
            o['id'] = remap[o['id']]
            for key in ('base_ref', 'parent_id'):
                if o[key]: o[key] = remap[o[key]]
            o['batch_id'] = bid
            stages = [i for i in items if i['output_id'] == o['id']]
            o['jobs'] = [i['id'] for i in stages]
            o['est_credits'] = round(sum(i['est_credits'] or 0 for i in stages), 2)
            o['cost_unknown'] = any(i['est_credits'] is None for i in stages)
            o['reused_stages'] = [i['stage'] for i in stages if i['reuse_of'] is not None]
            o['new_stages'] = [i['stage'] for i in stages if i['reuse_of'] is None]
            o['effective_snapshot']['stages'] = copy.deepcopy(stages)
            o['effective_snapshot']['audit']['plan'] = 'pass'
            # IDs participate in copy binding but never in stage content keys.
            o['copy_check'] = require_copy(o, stages, presets)
        est = round(sum(i['est_credits'] or 0 for i in items), 2)
        unknown = any(i['est_credits'] is None for i in items)
        batch = {'kind': 'vif_gen', 'concept_bridge': True, 'batch_id': bid, 'request_id': rid, 'created': now_iso(),
                 'dry': dry, 'recipes_version': lib['version'], 'research': lib['research'], 'outputs': [o['id'] for o in outputs],
                 'outputs_sha256': digest(outputs), 'est_credits': est, 'items': items, 'audit': audit,
                 'forecast': forecast(outputs, items)}
        bmeta = {'batch_id': bid, 'kind': 'video', 'dir': str(bdir), 'outputs': batch['outputs'],
                 'jobs': sum(i['reuse_of'] is None for i in items), 'est_credits': est, 'cost_unknown': unknown,
                 'queue_status': 'cost_unknown' if unknown else 'planned'}
        plan = {'request_id': rid, 'created': now_iso(), 'dry': dry, 'request': {'concept_rows': rows},
                'recipes_version': lib['version'], 'research': lib['research'], 'recipe_issues': lib['issues'],
                'outputs': outputs, 'batches': [bmeta], 'notes': notes, 'audit': audit,
                'totals': {'outputs': len(outputs), 'video': len(outputs), 'static': 0, 'jobs': bmeta['jobs'],
                           'batches': 1, 'est_credits': est, 'est_credits_queued': est, 'cost_unknown_batches': int(unknown)}}
        from hf_cli import dependency_review_plan
        batch['dependency_review']=dependency_review_plan(bdir,items)
        bmeta['dependency_review']=batch['dependency_review']
        write_json(bdir / 'batch.json', batch)
        write_json(bdir / 'outputs.json', outputs)
        write_json(rdir / 'plan.json', plan)
        if not dry:
            queue = read_json(state / 'queue.json', {'requests': {}, 'batches': []})
            queue['requests'][rid] = {'plan': str(rdir / 'plan.json'), 'created': plan['created'], 'budget_credits': None}
            queue['batches'].append(dict(bmeta, request_id=rid, status=bmeta['queue_status'], updated=now_iso()))
            write_json(state / 'queue.json', queue)
    plan['path'] = str(rdir / 'plan.json')
    return plan
