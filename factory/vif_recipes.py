# -*- coding: utf-8 -*-
"""Video recipe registry of the VIF layer: built-ins (presets/video/recipes.json) + research recipes (research/recipes.json).

A recipe = editor template + generation stages + script beats + honest capability status.
Research recipes are merged, never trusted blindly:
* an entry with the id of a built-in only adds evidence / beats / structure / labels (status stays the built-in's);
* an entry with `base: <built-in id>` is a variant: it inherits template, stages and status of the base;
* an entry with its own `template` that the editor does not support is kept as `blocked` with the reason;
* research can never set `production_tested` (only a QA-passed run through the executor can) — that claim becomes an issue.
"""
from __future__ import annotations

import copy as _copy
import hashlib
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
VIDEO_PRESETS = HERE / "presets" / "video"
RESEARCH_IMPORT = VIDEO_PRESETS / "recipes_research.json"
STATUSES = ("production_tested", "implemented_offline_tested", "blocked")
TEMPLATES = ("talking_presenter", "sandwich", "montage", "chat", "text_motion", "living_static")
KINDS = ("image", "video", "audio")
BEATS = ("hook", "level_line", "problem", "mechanism", "offer", "proof_1", "proof_2", "chat", "pain", "cta")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9_\-]{1,63}$")
_UNSET = object()

# Explicit concept adaptation. Legacy stage/segment definitions remain untouched.
CONCEPT_CAPABILITIES = {
    'ugc_presenter_sandwich': {'formats': ['character_text', 'ugc_selfie', 'story_note'],
                               'identity_policy': 'exact_character_asset_for_hook', 'segmented': True},
    'faceless_voiced_montage': {'formats': ['character_text', 'ugc_selfie', 'story_note', 'before_after'],
                                'identity_policy': 'frozen_presenter_reference', 'segmented': True},
}


def concept_capability(recipe):
    cap = CONCEPT_CAPABILITIES.get(recipe['id'])
    if not cap or recipe.get('status') == 'blocked':
        raise ValueError(f"{recipe['id']}: concept formula/scene adaptation unavailable; use sandwich or voiced montage")
    return _copy.deepcopy(cap)


def concept_segments(beats):
    return {'a': [b['id'] for b in beats if b['semantic_role'] == 'hook'],
            'b': [b['id'] for b in beats if b['semantic_role'] not in ('hook', 'proof', 'cta')],
            'c': [b['id'] for b in beats if b['semantic_role'] in ('proof', 'cta')]}


def sha256_file(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def stage_refs(stage: dict) -> list:
    """Stage ids referenced as @id in a stage's media spec."""
    out = []
    for v in (stage.get("media") or {}).values():
        for x in (v if isinstance(v, list) else [v]):
            if isinstance(x, str) and x.startswith("@"):
                out.append(x[1:])
    return out


def validate_recipe(r: dict) -> list:
    """Problems of a fully-resolved recipe (empty list = usable)."""
    bad = []
    if not isinstance(r.get("id"), str) or not ID_RE.match(r["id"]):
        bad.append(f"bad id {r.get('id')!r}")
    if r.get("status") not in STATUSES:
        bad.append(f"status {r.get('status')!r} not in {STATUSES}")
    if r.get("template") not in TEMPLATES:
        bad.append(f"template {r.get('template')!r} is not supported by the editor ({', '.join(TEMPLATES)})")
    if not isinstance(r.get("stages", []), list):
        bad.append("stages is not a list")
        return bad
    seen = set()
    for st in r.get("stages", []):
        if not isinstance(st, dict) or not isinstance(st.get("id"), str) or st.get("kind") not in KINDS or not isinstance(st.get("model"), str):
            bad.append(f"stage {st!r:.60} needs id, kind ({'/'.join(KINDS)}) and model")
            continue
        for ref in stage_refs(st):
            if ref not in seen:
                bad.append(f"stage {st['id']} uses @{ref} before it is produced")
        seen.add(st["id"])
    for b in r.get("beats", []):
        if b not in BEATS:
            bad.append(f"beat {b!r} not in {BEATS}")
    for k in ("durations", "ratios", "labels"):
        if not isinstance(r.get(k, []), list):
            bad.append(f"{k} is not a list")
    segs = r.get("segments")
    if segs is not None:
        grouped = [b for v in segs.values() for b in v] if isinstance(segs, dict) else None
        if grouped is None or sorted(grouped) != sorted(r.get("beats", [])):
            bad.append("segments must group exactly the recipe beats")
        for st in r.get("stages", []):
            if isinstance(st, dict) and st.get("segment") is not None and st["segment"] not in (segs or {}):
                bad.append(f"stage {st.get('id')} uses unknown segment {st['segment']!r}")
    return bad


def _check_evidence(ev, where) -> list:
    if not isinstance(ev, list):
        return [f"{where}: evidence must be a list"]
    bad = []
    for i, e in enumerate(ev):
        if not isinstance(e, dict) or not isinstance(e.get("reference_id"), str) or not e["reference_id"]:
            bad.append(f"{where}: evidence[{i}] needs a reference_id")
            continue
        if "timestamps" in e and not isinstance(e["timestamps"], list):
            bad.append(f"{where}: evidence[{i}].timestamps must be a list")
        if "url" in e and e["url"] is not None and not (isinstance(e["url"], str) and e["url"].startswith(("http://", "https://"))):
            bad.append(f"{where}: evidence[{i}].url is not an http(s) url")
    return bad


def _entries(payload):
    if isinstance(payload, dict) and isinstance(payload.get("recipes"), list):
        return payload["recipes"]
    if isinstance(payload, list):
        return payload
    raise ValueError("research recipes must be a list or {\"recipes\": [...]}")


# research schema persprotect-video-recipe/v1-candidate -> merge entries
RESEARCH_BASE = {"ugc_talking_head_ui_sandwich": "ugc_presenter_sandwich", "faceless_voiced_ui_montage": "faceless_voiced_montage",
                 "living_static_text_story": "living_static", "motion_graphic_ui_card": "text_motion_graphic",
                 "staged_dialogue_two_roles": "staged_dialogue_story"}
# research beat ids (research/recipes.json) -> planner beats; 'demo' has no product UI recording yet, so it is spoken as the offer (what the product does)
RESEARCH_BEAT_MAP = {"hook": "hook", "problem": "problem", "mechanism": "mechanism", "demo": "offer", "offer": "offer", "cta": "cta"}
# Guardio refs close with a spoken CTA ('tap/click the link below'), not an end card (research global_rules.observed_guardio_constants.cta)
SPOKEN_CTA = "Tap the link below and {cta_lc}"
IMPLEMENTED_MODIFIERS = {"hook_stack_variants": "planner variation_axes ['hook'] keeps the body lines fixed and rotates hooks from the ranked bank"}
RESEARCH_KEEP = ("priority", "why", "beats", "target_duration_s", "edit_grammar", "awareness", "hook_archetypes", "variation_axes",
                 "required_capabilities", "research_feasibility", "evidence_gap", "honesty", "audio", "caption_rule", "observed_pattern",
                 "example_copy_ok", "honest_tier_content", "live_action_variant_evidence", "method", "kind")


def adapt_v1(e: dict, builtin_ids) -> tuple[dict | None, dict | None]:
    """(merge entry, modifier) for one v1 research recipe; plain entries pass through unchanged."""
    if "recipe_id" not in e:
        return e, None
    rid = e["recipe_id"]
    ev = []
    for g in e.get("guardio_evidence") or []:
        if not isinstance(g, dict):
            ev.append(g)
            continue
        ts = g.get("timestamps") or {}
        ev.append({"reference_id": g.get("ref_id"), "role": g.get("role"),
                   "timestamps": [{"beat": k, "start": v[0], "end": v[1]} for k, v in ts.items() if isinstance(v, list) and len(v) == 2]
                   if isinstance(ts, dict) else ts})
    research = {k: e[k] for k in RESEARCH_KEEP if k in e}
    if e.get("kind"):
        return None, {"id": rid, "label": e.get("name_ru") or rid, "kind": e["kind"], "evidence": ev, "research": research,
                      "implemented": rid in IMPLEMENTED_MODIFIERS, "how": IMPLEMENTED_MODIFIERS.get(rid, "not implemented in the planner/editor yet")}
    out = {"id": rid, "label": e.get("name_ru") or rid, "evidence": ev, "research": research}
    if rid in builtin_ids:
        return out, None
    if rid in RESEARCH_BASE:
        out["base"] = RESEARCH_BASE[rid]
        bdef = (builtin_ids.get(out["base"]) if isinstance(builtin_ids, dict) else None) or {}
        beats = [RESEARCH_BEAT_MAP[b["id"]] for b in e.get("beats") or [] if isinstance(b, dict) and b.get("id") in RESEARCH_BEAT_MAP]
        if len(set(beats)) >= 3 and "hook" in beats and not bdef.get("segments"):
            out["beats"] = list(dict.fromkeys(beats))     # the research beat order drives the script (segmented bases keep theirs)
        if bdef.get("template") in ("montage", "sandwich", "talking_presenter"):
            out["spoken_cta"] = SPOKEN_CTA
    else:
        caps = ", ".join(e.get("required_capabilities") or []) or "capabilities not listed"
        out.update(template=None, status="blocked", status_note=f"research recipe without an implemented base; needs: {caps}")
    return out, None


MERGE_KEYS = ("label", "beats", "spoken_cta", "structure", "labels", "durations", "ratios", "broll_scenes", "broll_scenes_by_angle", "script_lines", "edit_notes", "hooks",
              "variation_axes", "notes")


def merge_research(base: dict, payload) -> tuple[dict, list]:
    """(recipes, issues). `base` maps id -> built-in recipe; payload is the parsed research file."""
    recipes = _copy.deepcopy(base)
    issues = []
    try:
        entries = _entries(payload)
    except ValueError as e:
        return recipes, [str(e)]
    modifiers = {}
    for n, e in enumerate(entries):
        where = f"research[{n}]"
        if not isinstance(e, dict):
            issues.append(f"{where}: not an object")
            continue
        e, mod = adapt_v1(e, base)
        if mod:
            modifiers[mod["id"]] = mod
            continue
        rid = e.get("id")
        if not isinstance(rid, str) or not ID_RE.match(rid):
            issues.append(f"{where}: missing or invalid id {rid!r}")
            continue
        where = f"research[{n}] {rid}"
        ev_bad = _check_evidence(e.get("evidence", []), where)
        if ev_bad:
            issues.extend(ev_bad)
            continue
        if e.get("status") == "production_tested":
            issues.append(f"{where}: research cannot claim production_tested; status ignored")
        if rid in base:
            r = recipes[rid]
        elif e.get("base") is not None:
            if e["base"] not in base:
                issues.append(f"{where}: base {e['base']!r} is not a built-in recipe")
                continue
            r = _copy.deepcopy(base[e["base"]])
            r.update({"id": rid, "base": e["base"], "evidence": [], "status_note": f"variant of {e['base']} (research): " + base[e["base"]]["status_note"]})
        else:
            tpl = e.get("template")
            r = {"id": rid, "label": e.get("label") or rid, "template": tpl, "stages": [], "beats": ["hook", "level_line", "cta"], "durations": [15],
                 "ratios": ["9:16"], "labels": [], "structure": [], "needs_person": bool(e.get("needs_person")), "evidence": [],
                 "status": "blocked", "status_note": e.get("status_note") or (f"research recipe without a built-in base; template {tpl!r} "
                 + ("is supported but has no stages/offline test yet" if tpl in TEMPLATES else "is not supported by the editor"))}
            if tpl not in TEMPLATES:
                r["template"] = "text_motion"
                r["unsupported_template"] = tpl
        for k in MERGE_KEYS:
            if k in e:
                r[k] = e[k]
        if "research" in e:
            r["research"] = e["research"]
        r["evidence"] = list(r.get("evidence", [])) + list(e.get("evidence", []))
        if e.get("status") == "blocked" and rid in base:
            r["status"], r["status_note"] = "blocked", e.get("status_note") or "marked blocked by research"
        r["source"] = "builtin+research" if rid in base else "research"
        bad = validate_recipe(r)
        if bad:
            issues.append(f"{where}: " + "; ".join(bad))
            if rid not in base:
                continue
            recipes[rid] = _copy.deepcopy(base[rid])   # a bad overlay never corrupts a built-in
            continue
        recipes[rid] = r
    merge_research.modifiers = modifiers
    return recipes, issues


def load_recipes(preset_dir: Path = VIDEO_PRESETS, research_file=_UNSET) -> dict:
    """{"recipes": {id: recipe}, "voices", "cost_hints", "persona_gender", "issues", "version", "research"}.
    research_file: path, None (built-ins only) or unset (= presets/video/recipes_research.json when it exists)."""
    data = json.loads((preset_dir / "recipes.json").read_text(encoding="utf-8"))
    base, issues = {}, []
    for r in data["recipes"]:
        r = dict(r, evidence=list(r.get("evidence", [])), source="builtin")
        bad = validate_recipe(r)
        if bad:
            issues.append(f"builtin {r.get('id')}: " + "; ".join(bad))
            continue
        base[r["id"]] = r
    if research_file is _UNSET:
        research_file = preset_dir / "recipes_research.json" if (preset_dir / "recipes_research.json").exists() else None
    recipes, research_info = base, None
    merge_research.modifiers = {}
    if research_file is not None:
        p = Path(research_file)
        try:
            payload = json.loads(p.read_text(encoding="utf-8-sig"))
            recipes, more = merge_research(base, payload)
            issues += more
            research_info = {"file": str(p), "sha256": sha256_file(p)}
        except (OSError, ValueError) as e:
            issues.append(f"research file {p} unreadable: {e}")
    return {"recipes": recipes, "voices": data.get("voices", {}), "cost_hints": data.get("cost_hints", {}),
            "concept_prompt_templates": data.get("concept_prompt_templates", {}),
            "persona_gender": data.get("persona_gender", {}), "issues": issues, "modifiers": dict(merge_research.modifiers), "version": data.get("version"), "research": research_info}


def import_research(src, dest=RESEARCH_IMPORT) -> dict:
    """Validate research/recipes.json and store the accepted entries (plus provenance) where load_recipes picks them up."""
    src = Path(src)
    payload = json.loads(src.read_text(encoding="utf-8-sig"))
    base = load_recipes(research_file=None)["recipes"]
    merged, issues = merge_research(base, payload)
    mods = dict(getattr(merge_research, "modifiers", {}))
    rid = lambda e: e.get("id") or e.get("recipe_id")
    accepted = [e for e in _entries(payload) if isinstance(e, dict) and (rid(e) in merged or rid(e) in mods)]
    accepted_ids = [rid(e) for e in accepted]
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".tmp")
    tmp.write_text(json.dumps({"source": str(src), "source_sha256": sha256_file(src), "recipes": accepted, "issues": issues},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(dest)
    return {"imported": accepted_ids, "issues": issues, "dest": str(dest)}
