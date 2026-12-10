# -*- coding: utf-8 -*-
"""Offline concept library and deterministic, one-axis creative variations."""
from __future__ import annotations

import importlib
import sys
import copy
import hashlib
import itertools
import collections
import contextlib
import io
import os
import re
import json

NEW_AXES = ("archetype", "text_density", "text_side", "framing", "vibe", "brand")
AXES = ("hook", "persona", "style", "scene", "emotion", "format", "ratio") + NEW_AXES
# Keep the historical axes/coverage contract for pinned callers. New plans expose
# the opt-in formula axis through PLANNING_AXES and a separate audit coverage table.
PLANNING_AXES = AXES + ("formula", "model", "text_layout", "typography", "render_style")
WORD_BUDGETS = {"1:1": 60, "9:16": 75, "4:5": 65}
HEADSHOT_PROPS_RE = r'\b(?:table|waist|hands?|mug|tray|forms|laptop|boxes|granddaughter)\b'
DENSITY_SLOTS = {"hook": ["hook"], "hook_sub": ["hook", "sub"],
                 "hook_sub_cta": ["hook", "sub", "cta"],
                 "explainer": ["hook", "sub", "explain", "bullets", "cta"],
                 "story": ["hook", "story"]}


def editorial_variants(concept):
    return dict(zip(concept.get("hook_ids") or [], concept.get("editorial_variants") or []))


def authored_pack_values(concept):
    return concept.get("casting_presets") or (concept.get("hook_ids") if concept.get("editorial_variants") else [])


def axis_defaults(values, presets=None):
    peer = next((key for key, descriptor in (presets or {}).get("archetypes", {}).items() if descriptor.get("default")), "peer")
    result={"archetype": peer, "text_density": None, "text_side": None, "framing": None, "vibe": None, "brand": "off", **values}
    # Legacy snapshots also feed the versioned anim schema; do not add null keys
    # to them. New execution defaults belong only to static format snapshots.
    if values.get('static_execution')==41:
        result.setdefault('text_layout','side_column');result.setdefault('typography','sans');result.setdefault('render_style',result.get('style','iphone_ugc'))
    return result


def effective_medium(presets, values):
    return presets.get("archetypes", {}).get(values.get("archetype"), {}).get("medium") or presets["styles"][values["style"]]["medium"]


def overlay_words(prompt):
    overlay = prompt_sections(prompt).get("TEXT OVERLAY", "")
    return sum(len(re.findall(r"\b[\w'-]+\b", text)) for text in re.findall(r'"([^"]*)"', overlay))


def uses_new_controls(presets, values):
    return (values.get("brand") == "on" or bool(presets.get("archetypes", {}).get(values.get("archetype"), {}).get("prompt"))
            or any(values.get(axis) for axis in ("text_density", "text_side", "framing", "vibe"))
            or values.get('style') in ('flash_lit', 'cinematic', 'vintage_film', 'studio'))


def _new_valid(presets, values):
    """Compatibility of authored controls; semantic audit independently checks rendering."""
    fmt = presets["formats"][values["format"]]
    person = values.get("persona") is not None
    for axis, table in (("archetype", "archetypes"), ("vibe", "vibes")):
        value = values.get(axis)
        if value is not None and value not in presets.get(table, {}):
            return f"Unknown {axis} {value}"
    for axis, choices in (("text_density", DENSITY_SLOTS), ("text_side", ("left", "right", "top", "bottom")),
                          ("framing", ("headshot", "half_body", "full_body")), ("brand", ("on", "off"))):
        if values.get(axis) is not None and values[axis] not in choices:
            return f"Unknown {axis} {values[axis]}"
    archetype = presets.get("archetypes", {}).get(values.get("archetype"), {})
    if archetype.get("person") == "none" and (person or fmt.get("copy_only")):
        return "Object archetype requires a no-person object format and scene"
    if archetype.get("person") == "required" and not person:
        return "Character archetype requires a person format"
    if values.get("emotion") and archetype.get("arc_roles") and presets["emotions"][values["emotion"]]["arc_role"] not in archetype["arc_roles"]:
        return "Archetype conflicts with emotion arc_role; use --change emotion and scene"
    if not person and any(values.get(a) is not None for a in ("text_side", "framing", "vibe")):
        return "text_side, framing and vibe are applicable to person formats only"
    if values["format"] == "ugc_selfie" and values.get("framing") == "full_body":
        return "ugc_selfie never permits full_body"
    if values.get('framing') == 'headshot':
        scene = presets['scenes'].get(values.get('scene'), {})
        visual = scene.get('controlled_visual_illustrated' if effective_medium(presets, values) != 'photo' else 'controlled_visual', scene.get('visual_person', ''))
        if not scene.get('headshot_compatible') or matches(HEADSHOT_PROPS_RE, positive_directives(visual)):
            return 'Headshot cannot preserve the hands, table or body props required by this scene; use --change framing=half_body or --change scene with a headshot-compatible scene'
    density = values.get("text_density")
    if density and density not in fmt.get("concept_text_densities", []):
        return "Text density incompatible with format slots"
    if values.get("style") in ("flash_lit", "cinematic", "vintage_film", "studio") and values["format"] not in ("character_text", "ugc_selfie"):
        return "Lesson photo style is allowed only in character_text and ugc_selfie"
    return None


def _planner():
    module = sys.modules.get("factory.factory") or importlib.import_module("factory")
    return module if hasattr(module, "plan_items") else importlib.import_module("factory.factory")


def load_concepts(presets) -> list:
    return list(presets.get("concepts") or [])


def scene_fits(scene, fmt):
    no_person = fmt in _planner().NO_PERSON_FORMATS
    return scene.get("person") != ("required" if no_person else "none")


# BRIEF-30 (C14): the library has no scene for some angles (fake_sites). A draft
# concept may then declare ONE explicit carrier adaptation for its own base scene
# (`scene_angle_adaptation`: target_angle == concept angle + a written reason).
# It is data-driven (no concept/scene IDs in code, so audits stay invariant under
# ID renames), never applies to approved concepts, alt scenes or --change targets,
# and lapses automatically once a registered scene carries that angle.
AUTHORED_CTAS = ("Take the free check", "Check your email free", "See your real result first", "Try it, 30-day money-back", "Take the free check with PersProtect.")
HONESTY_LABELS = ("Illustrative example", "Dramatization")


def scene_angle_matches(scene, angle, concept=None, presets=None):
    if angle in scene.get("angles", []):
        return True
    c = concept or {}
    bridge = c.get("scene_angle_adaptation")
    if not (c.get("status") == "draft" and scene.get("id") == c.get("scene") and angle == c.get("angle")
            and isinstance(bridge, dict) and set(bridge) == {"target_angle", "reason"}
            and bridge["target_angle"] == angle and isinstance(bridge["reason"], str) and bridge["reason"].strip()):
        return False
    return not any(not s.get('profiles_only') and angle in s.get("angles", []) for s in (presets or {}).get("scenes", {}).values())


def validate_concepts(presets) -> list[str]:
    errors, seen = [], set()
    hooks = {h["id"]: h for h in presets["hooks"]}
    tags = {p.get("dossier") for p in presets["personas"].values()} - {None}
    for table in ("scenes", "emotions"):
        ids = set()
        for key, value in presets.get(table, {}).items():
            if value.get("id") in ids or value.get("id") != key:
                errors.append(f"{table}: duplicate or mismatched id {key}")
            ids.add(value.get("id"))
            if table == "scenes":
                if value.get("person") not in ("required", "none", "optional"):
                    errors.append(f"{key}: invalid person requirement")
                if value.get("person") != "required" and not value.get("still_life"):
                    errors.append(f"{key}: missing still_life")
                for angle in value.get("angles", []):
                    if angle not in presets["angles"]:
                        errors.append(f"{key}: unknown angle {angle}")
    for c in load_concepts(presets):
        if c.get("grid"):
            continue
        cid = c.get("id")
        def error(message):
            errors.append(f"{cid}: {message}")
        if cid in seen:
            error("duplicate id")
        seen.add(cid)
        if c.get("angle") not in presets["angles"]:
            error(f"unknown angle {c.get('angle')}")
        for tag in c.get("personas", []):
            if tag not in tags:
                error(f"unknown persona tag {tag}")
        for eid in [c.get("emotion")] + (c.get("emotion_arc") or []):
            if eid not in presets.get("emotions", {}):
                error(f"unknown emotion {eid}")
        for sid in [c.get("scene")] + c.get("alt_scenes", []):
            scene = presets.get("scenes", {}).get(sid)
            if not scene:
                error(f"unknown scene {sid}")
            else:
                for fmt in c.get("formats", []):
                    if not scene_fits(scene, fmt):
                        error(f"scene {sid} incompatible with format {fmt}")
        for fmt in c.get("formats", []):
            if fmt not in presets["formats"]:
                error(f"unknown format {fmt}")
        for hid in c.get("hook_ids", []):
            h = hooks.get(hid)
            if not h:
                error(f"unknown hook {hid}")
                continue
            if not h.get("use", True):
                error(f"hook {hid} use: false")
            if not c.get("editorial_variants") and h["angle"] != c.get("angle"):
                error(f"hook {hid} of another angle")
            if not c.get("editorial_variants") and c.get("awareness") not in (h.get("awareness") or ["PA"]):
                error(f"hook {hid} of another awareness level")
            if h.get("personas") and not set(c.get("personas", [])) <= set(h["personas"]):
                error(f"hook {hid} incompatible persona tags")
            if h.get("allowed_formats") and not set(c.get("formats", [])) & set(h["allowed_formats"]):
                error(f"hook {hid} incompatible formats")
        if not c.get("hook_ids") or not c.get("formats") or not c.get("personas"):
            error("empty hooks, formats or personas")
    for c in load_concepts(presets):
        if c.get("grid"):
            continue
        cid = c.get("id")
        if c.get("formula") not in ("PAS", "BAB", "HSO", "FAB", "contrast"):
            errors.append(f"{cid}: unknown intended formula")
        if c.get("dossier_angle") not in {"A1", "A2", "A4", "A5", "A8", "A10", "A11", "A16", "A17", "A19", "A20", "A22", "A23", "S10.5"}:
            errors.append(f"{cid}: unknown dossier angle")
        if c.get("status") != ("approved" if c.get("dossier_angle") == "A1" else "draft"):
            errors.append(f"{cid}: status must be draft except A1")
        if not set(c.get("trigger_stack", [])) <= {"Relatability", "Curiosity", "Contrast", "Immediate Relief", "Situational", "Control", "Authority", "Validation", "Convenience"}:
            errors.append(f"{cid}: unknown trigger")
        if "text_slots" in c and c["text_slots"] != ["hook", "cta"]:
            errors.append(f"{cid}: authored text_slots currently supports only hook and CTA; no labels bypass")
        if "fixed_controls" in c and (not isinstance(c["fixed_controls"], dict) or not set(c["fixed_controls"]) <= set(AXES)):
            errors.append(f"{cid}: fixed_controls must name known planning axes")
        if "visual_profile" in c:
            profile_id = c["visual_profile"]
            profiles = presets.get("brand", {}).get("authored_visual_profiles", {})
            profile = profiles.get(profile_id) if isinstance(profile_id, str) else None
            profile_keys = {"id", "headline_font", "layout", "format", "ratio", "text_side", "framing", "medium"}
            if (not isinstance(profile, dict) or set(profile) != profile_keys
                    or any(not isinstance(v, str) or not v.strip() for v in profile.values())
                    or profile.get("id") != profile_id):
                errors.append(f"{cid}: visual_profile must be a complete registered authored design")
            elif (not c.get("casting_presets") or c.get("studio_media") != ["static", "animated"]
                  or c.get("formats") != [profile["format"]] or profile["format"] != "character_text"
                  or profile["ratio"] != "9:16" or profile["medium"] != "photo"
                  or profile["text_side"] != "bottom" or profile["framing"] != "half_body"
                  or any(c.get("fixed_controls", {}).get(k) != profile[k] for k in ("format", "ratio", "text_side", "framing"))
                  or c.get("fixed_controls", {}).get("brand") != "on"):
                errors.append(f"{cid}: visual_profile needs a scoped static/animated photographic casting contract and matching fixed controls")
        if "casting_presets" in c:
            casts = c["casting_presets"]
            if (not isinstance(casts, list) or len(casts) != 4 or len(set(casts)) != 4
                    or any(pid not in presets["personas"] for pid in casts)):
                errors.append(f"{cid}: casting_presets needs four unique registered personas")
            fixed = c.get("studio_fixed") or {}
            if (fixed.get("pack_axis") != "persona" or fixed.get("pack_size") != 4
                    or fixed.get("persona") != (casts[0] if casts else None)
                    or c.get("text_slots") != ["hook", "cta"]):
                errors.append(f"{cid}: casting contract must preserve exact persona-only four-pack and minimal copy")
        if "editorial_variants" in c:
            variants = c["editorial_variants"]
            fixed = c.get("studio_fixed") or {}
            if (not isinstance(variants, list) or len(variants) != 4 or len(c.get("hook_ids") or []) != 4
                    or len(set(c["hook_ids"])) != 4
                    or set(variants) != {"phone number", "email", "home address", "combined personal profile"}
                    or c.get("formats") != ["editorial_contact_card"] or c.get("casting_presets")
                    or fixed.get("pack_axis") != "hook" or fixed.get("pack_size") != 4
                    or c.get("text_slots") != ["hook", "cta"]):
                errors.append(f"{cid}: editorial contract needs four exact ordered semantic bank-hook variants, fixed no-portrait layout and minimal copy")
        if "cta" in c and c["cta"] not in AUTHORED_CTAS:
            errors.append(f"{cid}: cta must be one of the authored CTAs")
        if "copy_labels" in c and (not isinstance(c["copy_labels"], list) or not set(c["copy_labels"]) <= set(HONESTY_LABELS)):
            errors.append(f"{cid}: copy_labels may only add honesty labels")
        if "scene_angle_adaptation" in c and (c.get("status") != "draft" or not scene_angle_matches(
                presets.get("scenes", {}).get(c.get("scene"), {}), c.get("angle"), c, presets)):
            errors.append(f"{cid}: scene_angle_adaptation needs a draft concept, its base scene and no scene for the angle")
        for hid,sid in c.get("hook_scenes", {}).items():
            if hid not in c.get("hook_ids", []) or sid not in presets.get("scenes", {}):
                errors.append(f"{cid}: invalid hook pin {hid}={sid}")
        for sid in [c.get("scene")] + c.get("alt_scenes", []):
            scene = presets.get("scenes", {}).get(sid)
            if scene and not scene_angle_matches(scene, c.get("angle"), c, presets):
                errors.append(f"{cid}: scene {sid} incompatible with angle")
            if scene and "before_after" in c.get("formats", []) and not scene.get("panels"):
                errors.append(f"{cid}: scene {sid} missing panels for before_after")
        if not any(e.startswith(str(cid) + ":") for e in errors):
            for fmt in c["formats"]:
                try:
                    with contextlib.redirect_stderr(io.StringIO()):
                        concept_slots(presets, dict(c, formats=[fmt]), 1, None, presets["models"]["ratios"], {})
                except _planner().GuardrailError:
                    pass
                except (SystemExit, KeyError) as exc:
                    errors.append(f"{cid}: incompatible default {fmt}: {exc}")
    for sid, scene in presets.get("scenes", {}).items():
        for field in ("location", "moment", "props", "cast", "time_state", "screen_text", "visual_person", "visual_object"):
            if field not in scene:
                errors.append(f"{sid}: missing {field}")
        if temporal_state(scene.get("moment", "")) != scene.get("time_state"):
            errors.append(f"{sid}: time_state disagrees with rendered moment")
        if scene.get("time_state") not in ("before", "after", "either"):
            errors.append(f"{sid}: invalid time_state")
        if scene.get("screen_text") not in (None, "Unknown", "Unknown caller"):
            errors.append(f"{sid}: invalid screen_text")
        if scene.get("cast") not in ("hero", "hero+granddaughter"):
            errors.append(f"{sid}: invalid cast")
    for hid, meta in presets.get("hook_meta", {}).items():
        if hid not in hooks or meta.get("cast") not in ("male", "female", "neutral") or not meta.get("subject"):
            errors.append(f"{hid}: invalid hook semantic tags")
    for eid, emotion in presets.get("emotions", {}).items():
        if emotion.get("arc_role") not in ("before", "after", "either"):
            errors.append(f"{eid}: invalid arc_role")
    for sid, style in presets["styles"].items():
        if style.get("medium") not in ("photo", "illustration", "ui"):
            errors.append(f"{sid}: invalid style medium")
    for axis, table in (("archetype", "archetypes"), ("vibe", "vibes")):
        for key, value in presets.get(table, {}).items():
            if value.get("id") != key or "prompt" not in value:
                errors.append(f"{axis}: invalid descriptor {key}")
    for aid, angle in presets["angles"].items():
        if not 2 <= len(angle.get("explain", [])) <= 3 or not 2 <= len(angle.get("bullets", [])) <= 4:
            errors.append(f"{aid}: explanation/bullet count must match lesson")
        from prompt_builder import _number_pairs, check_guardrails
        authored = {key: angle.get(key) for key in ("explain", "bullets", "density_story", "explainer_sub")}
        if _number_pairs(" ".join(angle.get("explain", []) + angle.get("bullets", []))) - _number_pairs(" ".join(angle.get("proof_points", []))):
            errors.append(f"{aid}: explanation/bullet numbers outside proof points")
        try:
            check_guardrails(authored, "", presets["guardrails"], angle.get("proof_points", []), False)
        except _planner().GuardrailError as exc:
            errors.append(f"{aid}: {exc}")
    if presets.get('visual_profiles'):
        from explore import validate_profiles
        errors += validate_profiles(presets)
    return errors + validate_grids(presets)


def parse_changes(values):
    changes = {}
    for value in values or []:
        axis, sep, target = value.partition("=")
        if not sep or axis not in PLANNING_AXES or not target or axis in changes:
            raise SystemExit(f"Invalid --change {value!r}; use distinct axis=value entries ({', '.join(PLANNING_AXES)}).")
        changes[axis] = target
    return changes


def _hook(presets, hid):
    h = next((h for h in presets["hooks"] if h["id"] == hid), None)
    if not h or not h.get("use", True):
        raise SystemExit(f"Unknown or disabled bank hook {hid}; --change hook requires a usable bank id.")
    return h


def _valid(presets, values, awareness=None, tags=None, concept=None, allow_adhoc=False):
    if values.get('static_execution') == 41:
        from static_format_plan import validate
        try: validate(presets, values)
        except ValueError as exc: return str(exc)
        return None
    if (concept or {}).get("grid"):
        return grid_values_error(presets, concept, values)
    if values.get("model") is not None:
        return "model axis is available only for info_grid; use --model"
    fixed = (concept or {}).get("fixed_controls", {})
    for key, value in fixed.items():
        if values.get(key) != value:
            return f"Approved character concept freezes {key}={value}"
    editorial = editorial_variants(concept or {})
    if values.get("format") == "editorial_contact_card" and not editorial:
        return "Editorial contact-card format requires an explicit authored semantic variant contract"
    if editorial:
        h = _planner().bank_hook(presets, values["hook"]) or {}
        if h.get("id") not in editorial or values.get("scene") != concept["scene"] or values.get("_static_formula"):
            return "Authored editorial contract freezes its scene and exact semantic bank-hook choices"
        awareness = (h.get("awareness") or ["PA"])[0]
    casts = (concept or {}).get("casting_presets")
    if casts and (values.get("scene") != concept["scene"] or values.get("emotion") != concept["emotion"]):
        return "Approved character concept freezes its registered scene and expression"
    if casts and values.get("archetype") != axis_defaults({}, presets)["archetype"]:
        return "Approved character concept freezes the default peer archetype"
    if casts and values.get("persona") not in casts:
        return "Persona is not in the approved casting presets"
    if casts and values.get("hook") != _hook(presets, concept["hook_ids"][0])["text"]:
        return "Approved character concept freezes the exact bank hook"
    if casts and values.get("_static_formula"):
        return "Approved character concept freezes authored minimal copy, not formula projection"
    f = _planner()
    from lint import FREE_RE
    if values.get('_static_formula') and values.get('formula') not in ('PAS', 'BAB', 'FAB', 'HSO', 'contrast'):
        return 'Unknown formula; choose PAS, BAB, FAB, HSO or contrast'
    if FREE_RE.search(values.get('hook') or ''):
        return 'Free wording is permitted only in the CTA string; choose another --change hook from the bank'
    for axis, table in (("format", "formats"), ("style", "styles"), ("scene", "scenes"), ("emotion", "emotions"), ("persona", "personas")):
        value = values.get(axis)
        if value is not None and value not in presets.get(table, {}):
            return f"Unknown {axis} {value}"
    fmt = values["format"]
    no_person = fmt in f.NO_PERSON_FORMATS
    if no_person != (values["persona"] is None):
        return f"Format {fmt} requires {'no persona' if no_person else 'a persona'}; use --change"
    if no_person and values.get("emotion") is not None:
        return f"Emotion is not applicable to no-person format {fmt}"
    if not no_person and not values.get("emotion"):
        return f"Format {fmt} requires an emotion; use --change emotion=..."
    reason = _new_valid(presets, axis_defaults(values, presets))
    if reason:
        return reason
    style = values["style"]
    if presets['styles'].get(style, {}).get('static_execution_only'):
        return 'Use a static format and the render_style axis for this lesson style'
    allowed_styles = presets["formats"][fmt].get("concept_styles", f.format_styles(presets, fmt))
    if values.get('_explore') and fmt in ('character_text','ugc_selfie'):
        allowed_styles = list(allowed_styles) + ['natural_daylight','editorial_magazine']
    if (no_person and style in f.PORTRAIT_STYLES) or (not no_person and style not in allowed_styles and not (effective_medium(presets, values) != "photo" and style == "flat_illustration")):
        return f"Style {style} incompatible with format {fmt}; use --change"
    if values["ratio"] not in presets["formats"][fmt]["ratios"]:
        return f"Ratio {values['ratio']} incompatible with format {fmt}; use --change"
    scene = presets.get("scenes", {}).get(values.get("scene"))
    # Saved legacy plans retain their original repair domain. The version-41
    # format branch above and Explore expose the broader execution scene bank.
    if scene and scene.get('profiles_only') and not values.get('_explore'):
        return 'Scene is available through Explore or a static execution format'
    if not scene or not scene_fits(scene, fmt) or not scene_angle_matches(scene, values["angle"], concept, presets):
        return f"Scene {values.get('scene')} incompatible with format {fmt} or angle {values['angle']}"
    if fmt == "before_after" and not scene.get("panels"):
        return f"Scene {scene['id']} has no panels for before_after"
    if scene.get("cast") != "hero":
        if no_person or scene["cast"] not in presets["personas"][values["persona"]].get("casts", []):
            return f"Scene {scene['id']} cast {scene['cast']} incompatible with persona {values['persona']}"
    layout = presets["formats"][fmt].get("layout_prompt_concept", presets["formats"][fmt]["layout_prompt"])
    visual = scene["visual_object" if no_person else "visual_person"]
    if (presets["formats"][fmt].get("copy_only") or matches(r"rendering\s+only\s+the\s+supplied\s+copy", layout)) and matches(DEVICE_RE, scene["moment"] + " " + " ".join(scene["props"]) + " " + visual):
        return "Copy-only layout rejects device scene; requires a typographic scene"
    if values.get("emotion"):
        expression = presets["emotions"][values["emotion"]]
        role = expression_role(expression["face"] + " " + expression["body"], expression.get("mixed_state_justification"))
        state = temporal_state(scene["moment"])
        if state != "either" and role != "either" and state != role:
            return f"Scene {scene['id']} time_state={state} conflicts with emotion {values['emotion']} arc_role={role}"
    h = f.bank_hook(presets, values["hook"])
    if not h:
        if not allow_adhoc or f.unattended():
            return "A usable bank hook is required (unattended is bank-only)"
    else:
        if not h.get("use", True):
            return "A usable bank hook is required"
        expected_angle = h["angle"] if editorial and h["id"] in editorial else values["angle"]
        if h["angle"] != expected_angle or (awareness and awareness not in (h.get("awareness") or ["PA"])):
            return "Hook has another angle or awareness level"
        if h.get("allowed_formats") and fmt not in h["allowed_formats"]:
            return f"Hook {h['id']} incompatible with format {fmt}"
        semantic = presets.get("hook_meta", {}).get(h["id"], {})
        subject = semantic.get("subject", "general")
        if subject != "general" and scene.get("subject") != subject:
            return f"Hook subject={subject} conflicts with scene subject={scene.get('subject')}; repair requires --change hook=... or --change scene=..."
        gender = rendered_gender(presets["personas"][values["persona"]]["look_neutral"]) if values["persona"] else "neutral"
        if semantic.get("cast", "neutral") not in ("neutral", gender):
            return f"Hook cast={semantic['cast']} conflicts with rendered HERO gender={gender}; repair with --change persona=..."
        pin = (concept or {}).get("hook_scenes", {}).get(h["id"])
        if pin and pin != scene["id"]:
            return f"Hook {h['id']} pins scene {pin}; locked scene {scene['id']} cannot be kept"
    # Exact authored casting is a creative hypothesis, not legacy buyer-pool membership.
    # Membership in casts and the bank hook/cast semantics were validated above.
    persona = presets['personas'].get(values['persona'], {})
    custom_cast = persona.get('custom') and persona.get('dossier') is None
    if values.get('_explore') and persona.get('casting_hook_only'):
        return 'Explore excludes casting_hook_only personas'
    if values["persona"] and not values.get('_explore') and (((not casts or custom_cast) and not f.persona_matches(presets, values["hook"], values["persona"])) or (tags and not custom_cast and persona.get("dossier", persona.get("dossier_hypothesis")) not in tags)):
        return "Persona incompatible with hook or concept"
    return None


def _candidates(presets, c, base, axis, ratios):
    if axis in ('text_layout', 'typography', 'render_style'):
        if base.get('static_execution') == 41:
            from static_format_plan import options
            return [base.get(axis)] + options(presets, base, axis)
        return []
    if c.get("grid"):
        return [base.get(axis)] + (ratios if axis == "ratio" else ["grid", "alt", "default", "chatgpt"] if axis == "model" else [])
    if axis == "model":
        return []
    f = _planner()
    if axis == 'formula':
        return [base.get('formula') or c['formula'], 'PAS', 'BAB', 'FAB', 'HSO', 'contrast']
    if axis == "hook":
        return [base[axis]] + [_hook(presets, hid)["text"] for hid in c["hook_ids"]]
    if axis == "persona":
        return [base[axis]] + [pid for pid, p in presets["personas"].items() if p.get("dossier") in c["personas"]]
    if axis == "style":
        styles = [s for s in presets["styles"] if s not in f.PORTRAIT_STYLES] if base["persona"] is None else presets["formats"][base["format"]].get("concept_styles", f.format_styles(presets, base["format"]))
        return [base[axis]] + styles
    if axis == "scene":
        return [base[axis]] + c.get("alt_scenes", []) + [sid for sid, s in presets["scenes"].items() if c["angle"] in s.get("angles", [])]
    if axis == "emotion":
        return [base[axis]] + (c.get("emotion_arc") or []) + list(presets["emotions"])
    if axis == "format":
        return [base[axis]] + c["formats"]
    if axis in NEW_AXES:
        choices = {"archetype": list(presets.get("archetypes", {})), "text_density": list(DENSITY_SLOTS),
                   "text_side": ["left", "right", "top", "bottom"], "framing": ["headshot", "half_body", "full_body"],
                   "vibe": list(presets.get("vibes", {})), "brand": ["off", "on"]}
        return [base.get(axis)] + choices[axis]
    return [base[axis]] + ratios


def resolve_snapshot(presets, c, values, source, frozen_copy=None):
    """Copy, staging and expression are resolved before any prompt is rendered."""
    if c.get("grid"):
        return grid_snapshot(presets, c, values, source)
    from prompt_builder import make_copy
    from production import controls
    f = _planner()
    v = axis_defaults(copy.deepcopy(values), presets)
    v.update(controls(presets))
    allow_disclosure = v["disclosure"] == "allow" or presets.get('_preserve_legacy_labels', False)
    from refs import persona_refs
    v['refs'] = persona_refs(presets, v.get('persona'), v['refs'])
    v["medium"] = effective_medium(presets, v)
    if c.get("visual_profile"):
        v["visual_profile"] = copy.deepcopy(presets["brand"]["authored_visual_profiles"][c["visual_profile"]])
    v["emotion"] = canonical_emotion(presets, v.get("emotion"))
    meta = f.bank_hook(presets, v["hook"]) or {}
    fmt = presets["formats"][v["format"]]
    v["hook_id"] = meta.get("id")
    v["scene_source"] = source
    v["emotion_source"] = "concept" if v["emotion"] else None
    v["awareness"] = (meta.get("awareness") or ["PA"])[0] if c.get("editorial_variants") else c.get("awareness") or "PA"
    if c.get("editorial_variants"):
        v["editorial_focus"] = editorial_variants(c)[meta["id"]]
        v["editorial_hook_angle"] = meta["angle"]
    if frozen_copy is not None:
        v["copy"] = copy.deepcopy(frozen_copy)
        v["copy"]["hook"] = v["hook"]
        if c.get("editorial_variants"):
            v["copy"]["awareness"] = v["awareness"]
        labels = [label for label in v["copy"].get("labels", []) if not label.startswith("Source:")]
        if meta.get("attribution"):
            labels.append("Source: " + meta["attribution"])
        if (meta.get("type") in f.STORY_TYPES or f.STORY_RE.search(v["hook"])) and allow_disclosure and "Dramatization" not in labels:
            labels.append("Dramatization")
        from production import forbidden_text
        v["copy"]["labels"] = labels if allow_disclosure else [
            label for label in labels if not forbidden_text({}, presets['guardrails'], label)]
    else:
        labels = list(fmt.get("fixed_labels", []))
        if allow_disclosure:
            labels += fmt.get("disclosure_fixed_labels", [])
        if v["format"] == "before_after":
            panels = presets["scenes"][v["scene"]]["panels"]
            labels = [panels["left_label"], panels["right_label"]]
            if allow_disclosure:
                labels.append("Illustrative example")
            if panels.get("stamp"):
                labels.append(panels["stamp"])
        if meta.get("attribution"):
            labels.append("Source: " + meta["attribution"])
        if (meta.get("type") in f.STORY_TYPES or f.STORY_RE.search(v["hook"]) or "story" in fmt.get("text_slots", [])) and allow_disclosure and "Dramatization" not in labels:
            labels.append("Dramatization")
        # Persona variation changes appearance only, never the story text.
        v["copy"] = make_copy(presets["angles"][v["angle"]], v["hook"], None,
                              c.get("text_slots", fmt.get("text_slots", ["hook", "sub", "cta"])), fmt.get("story_style", "paragraph"), labels,
                              v["awareness"], sub_override=meta.get("recipe", {}).get("sub"), preserve_punctuation=True)
        if "story" in fmt.get("text_slots", []) and c.get("story") and v["format"] != "chat_screenshot":
            v["copy"]["story"] = re.split(r"(?<=[.!?])\s+", c["story"])
        if "sub" in fmt.get("text_slots", []) and c.get("sub"):
            v["copy"]["sub"] = c["sub"]
        if v["format"] == "chat_screenshot" and c.get("chat"):
            v["copy"]["story"] = list(c["chat"])
        # BRIEF-30 draft concepts (C13-C15): an authored CTA from the fixed CTA set and
        # extra honesty labels. Labels are only ever ADDED, never replace mandatory ones.
        if c.get("cta") and v["copy"].get("cta"):
            v["copy"]["cta"] = c["cta"]
        for label in (c.get("disclosure_copy_labels", c.get("copy_labels", [])) if allow_disclosure else []):
            if label not in v["copy"]["labels"]:
                v["copy"]["labels"].append(label)
    if v["format"] == "before_after":
        panels = presets["scenes"][v["scene"]]["panels"]
        labels = [panels["left_label"], panels["right_label"]]
        if allow_disclosure:
            labels.append("Illustrative example")
        if panels.get("stamp"):
            labels.append(panels["stamp"])
        if meta.get("attribution"):
            labels.append("Source: " + meta["attribution"])
        v["copy"]["labels"] = labels
        for label in (c.get("disclosure_copy_labels", c.get("copy_labels", [])) if allow_disclosure else []):
            if label not in v["copy"]["labels"]:
                v["copy"]["labels"].append(label)
    if v.get("text_density"):
        # Density rebuilds just the copy slots, retaining mandatory labels.
        slots = DENSITY_SLOTS[v["text_density"]]
        angle = presets["angles"][v["angle"]]
        fresh = make_copy(angle, v["hook"], None, slots, "paragraph", v["copy"].get("labels"),
                          v["awareness"], sub_override=meta.get("recipe", {}).get("sub"), preserve_punctuation=True)
        if "story" in slots:
            fresh["story"] = re.split(r"(?<=[.!?])\s+", angle["density_story"])
            if allow_disclosure and "Dramatization" not in fresh["labels"]:
                fresh["labels"].append("Dramatization")
        if "explain" in slots:
            fresh["explain"] = list(angle["explain"])
            fresh["bullets"] = list(angle["bullets"])
            fresh["sub"] = angle["explainer_sub"]
            fresh["cta"] = "Check your email free"
        v["copy"] = fresh
    # Concept copy follows the CTA-only free policy; legacy build_prompt is unchanged.
    from lint import FREE_RE
    angle = presets['angles'][v['angle']]
    if FREE_RE.search(v['copy'].get('sub') or ''):
        v['copy']['sub'] = angle['explainer_sub']
    story = v['copy'].get('story')
    if story and FREE_RE.search(' '.join(story) if isinstance(story, list) else story):
        if fmt.get('story_style') == 'bubbles':
            v['copy']['story'] = [line if not FREE_RE.search(line) else 'outgoing: I want help with removal requests.' for line in story]
        elif uses_new_controls(presets, v):
            v['copy']['story'] = re.split(r'(?<=[.!?])\s+', angle['density_story'])
        else:
            joined = ' '.join(story) if isinstance(story, list) else story
            joined = re.sub(r'[^.!?]*\bfree\b[^.!?]*[.!?]', ' I wanted help with forms at the sites that list me.', joined, flags=re.I).strip()
            v['copy']['story'] = re.split(r'(?<=[.!?])\s+', joined) if isinstance(story, list) else joined
    if v.get('_static_formula'):
        from vif_script import compile_formula, project_static
        # Static has explicitly revised per-role copy. Give that adaptation its
        # own source identity so reviewed video-only C01 and authored narratives
        # remain frozen, then use exactly the same ordered formula compiler.
        adapted = {k: copy.deepcopy(value) for k, value in c.items() if k not in ('sub', 'story', 'chat')}
        adapted.update(id=str(c.get('id') or 'parent') + '/static', formula=v['formula'])
        controls = dict(v, duration_target_s=120)
        # The video compiler requires a presenter for its intermediate generated
        # story. That story is replaced by authored static roles before projection;
        # this binding never enters the object-format effective snapshot.
        if controls.get('persona') is None:
            controls['persona'] = next(pid for pid, p in presets['personas'].items() if p.get('dossier') in c.get('personas', []))
        performance = {'before': {}, 'after': {}}
        try:
            beats, _, _ = compile_formula(adapted, {'text': v['hook']}, presets, controls, performance,
                                          presets['scenes'][v['scene']])
            authored = dict(angle.get('static_formula_roles', {}), **c.get('static_formula_roles', {}))
            if v['format'] == 'story_note' or v.get('text_density') == 'story':
                authored.update(angle.get('static_formula_story_roles', {}))
                authored.update(c.get('static_formula_story_roles', {}))
            authored['_source'] = 'concept:' + str(c.get('id')) + '/static; ' + c.get('static_formula_source', angle.get('static_formula_source', ''))
            if beats and beats[0].get('semantic_role') == 'hook':
                beats[0]['text'] = v['hook']   # static overlay keeps the bank hook verbatim (proven spelling); the video compiler adds a spoken period
            v['copy'], v['formula_ast'] = project_static(beats, v['formula'], v['format'], v.get('text_density'),
                                                        authored, v['copy'].get('labels', []), WORD_BUDGETS[v['ratio']], disclosure=v['disclosure'])
        except (ValueError, KeyError) as exc:
            raise SystemExit(f"{c.get('id')}/{v['formula']}: {exc}") from exc
    return v


def snapshot_diff(old, new):
    old, new = axis_defaults(old), axis_defaults(new)
    return {a: [old.get(a), new.get(a)] for a in PLANNING_AXES if old.get(a) != new.get(a)}


def prompt_sections(prompt):
    names = r"HERO|ENVIRONMENT|LIGHTING AND RENDER|COMPOSITION|TEXT OVERLAY|TYPOGRAPHY|QUALITY|REFERENCE IMAGES|NEGATIVES"
    return dict(zip(re.findall(r"(" + names + r"): ", prompt), re.split(r"(?:" + names + r"): ", prompt)[1:]))


def parent_snapshot(presets, parent):
    if parent.get("effective_snapshot"):
        result = copy.deepcopy(parent["effective_snapshot"])
        result["emotion"] = canonical_emotion(presets, result.get("emotion"))
        return axis_defaults(result, presets)
    # Pre-snapshot batches include BRIEF-9 metadata that did not describe actual staging.
    f = _planner()
    result = axis_defaults({a: parent.get(a) for a in ("angle",) + AXES if a in parent or a not in NEW_AXES}, presets)
    persona = presets["personas"].get(result["persona"])
    recipe = (f.bank_hook(presets, parent["hook"]) or {}).get("recipe", {})
    sections = prompt_sections(parent["prompt"])
    result.update(scene=None, scene_source="legacy:" + hashlib.sha256(sections["ENVIRONMENT"].encode()).hexdigest()[:16],
                  emotion=persona["emotion"] if persona else None, emotion_source="persona_default" if persona else None,
                  copy=copy.deepcopy(parent["copy"]), hook_id=parent.get("hook_id"), awareness=parent.get("awareness", "PA"),
                  legacy_sections=sections, legacy_recipe=recipe.get("scene"),
                  legacy_scene_candidate=parent.get("scene") if parent.get("scene") and not (recipe.get("scene") and parent.get("scene_override") is False) else None)
    result["emotion"] = canonical_emotion(presets, result["emotion"])
    used_emotion = canonical_emotion(presets, parent.get("emotion"))
    if used_emotion and presets["emotions"].get(used_emotion, {}).get("face", "__missing__") in sections["HERO"]:
        result["emotion"] = used_emotion
        result["emotion_source"] = "legacy_concept"
    return result


def _slots(presets, c, base, n, vary, ratios, change, parent=None, frozen_copy=None):
    from static_formats import enabled
    if enabled(base, change) or vary in ('text_layout', 'typography', 'render_style'):
        from static_format_plan import slots
        return slots(presets, c, base, n, vary, ratios, change, parent)
    if c.get("grid"):
        return grid_slots(presets, c, base, n, vary, ratios, change, parent)
    from prompt_builder import build_concept_prompt
    base = axis_defaults(base, presets)
    base.setdefault('formula', c.get('formula'))
    if vary == 'formula' or 'formula' in change or (parent and parent.get('formula_status') == 'implemented'):
        base['_static_formula'] = True
    if n < 1:
        raise SystemExit("--n must be at least 1")
    if vary and vary not in PLANNING_AXES:
        raise SystemExit(f"Unknown variation axis {vary}")
    if vary in change:
        raise SystemExit(f"--change overrides varied axis {vary}; choose one operation per axis.")
    base["emotion"] = canonical_emotion(presets, base.get("emotion"))
    requested_base = dict(base)
    change = dict(change)
    lesson_style = change.get('style') in ('flash_lit', 'cinematic', 'vintage_film', 'studio')
    lesson_style_sweep = vary == 'style' and base['format'] in ('character_text', 'ugc_selfie')
    if "brand" not in change and (vary in NEW_AXES[:-1] or set(change) & set(NEW_AXES[:-1]) or lesson_style or lesson_style_sweep):
        base["brand"] = "on"
    if "emotion" in change:
        change["emotion"] = canonical_emotion(presets, change["emotion"])
    original = parent_snapshot(presets, parent) if parent else None
    for axis, value in change.items():
        if axis not in PLANNING_AXES:
            raise SystemExit(f"Unknown change axis {axis}")
        base[axis] = _hook(presets, value)["text"] if axis == "hook" else (None if value.lower() in ("none", "null") else value)
    if base["format"] in _planner().NO_PERSON_FORMATS:
        if vary in ("persona", "emotion") or any(a in change and change[a].lower() not in ("none", "null") for a in ("persona", "emotion")):
            raise SystemExit("persona and emotion are not applicable to no-person formats")
        base["persona"] = base["emotion"] = None
    h = _planner().bank_hook(presets, base["hook"]) or {}
    pin = c.get("hook_scenes", {}).get(h.get("id"))
    if pin and (vary == "scene" or "scene" in change):
        raise SystemExit(f"Hook {h['id']} pins scene {pin}; --vary scene/--change scene is unavailable")
    if not parent and pin:
        base["scene"] = pin
    if parent and not base.get("scene"):
        recipe_scene = next((sid for sid, s in presets["scenes"].items() if s.get("source_recipe") == h.get("id")), None)
        base["scene"] = pin or original.get("legacy_scene_candidate") or recipe_scene or c.get("scene") or next((sid for sid,s in presets["scenes"].items() if base["angle"] in s["angles"] and scene_fits(s,base["format"])), None)
    allow_adhoc = bool(parent and base["hook"] == parent["hook"])
    if parent and not original.get("scene") and not pin and "scene" not in change:
        if _valid(presets, base, c.get("awareness"), c.get("personas"), c, allow_adhoc):
            for sid in presets["scenes"]:
                candidate = dict(base, scene=sid)
                if not _valid(presets, candidate, c.get("awareness"), c.get("personas"), c, allow_adhoc):
                    base = candidate
                    break
    reason = _valid(presets, base, c.get("awareness"), c.get("personas"), c, allow_adhoc)
    if reason:
        if reason.startswith("Copy-only"):
            target_axis = next((axis for axis in ("format", "scene") if axis in change), None)
            repair = transition_changes(presets,c,requested_base,target_axis,base[target_axis]) if target_axis else None
            if repair:
                reason += "; repair: " + " ".join(f"--change {axis}={value if value is not None else 'none'}" for axis,value in repair.items())
        raise SystemExit(reason)
    source = "change" if "scene" in change else "hook_pin" if pin and not parent else "parent" if parent else "concept"
    frozen = (original["copy"] if original else frozen_copy) if not ({"format", "text_density"} & change.keys()) else None
    try:
        baseline = resolve_snapshot(presets, c, base, source, frozen)
    except SystemExit:
        if vary != 'formula':
            raise
        # An incompatible intended base (e.g. PAS on split panels) is never
        # emitted; the first successfully projected candidate owns attribution.
        baseline = resolve_snapshot(presets, c, dict(base, _static_formula=False), source, frozen)
    if not original:
        original = baseline
    values = _candidates(presets, c, base, vary, ratios) if vary else [None]
    slots, seen_values, seen_prompts = [], set(), set()
    for value in values:
        if value in seen_values:
            continue
        seen_values.add(value)
        current = dict(base)
        if vary:
            current[vary] = value
        reason = _valid(presets, current, c.get("awareness"), c.get("personas"), c, allow_adhoc and current["hook"] == parent["hook"])
        if reason:
            print(f"skip {c.get('id') or 'parent'} {vary}={value}: {reason}", file=sys.stderr)
            continue
        frozen = baseline["copy"] if current["format"] == baseline["format"] else None
        try:
            snapshot = resolve_snapshot(presets, c, current, "vary" if vary == "scene" and value != base["scene"] else source, frozen)
        except SystemExit as exc:
            if vary != 'formula':
                raise
            print(f"skip formula={value}: {exc}", file=sys.stderr)
            continue
        prompt = build_concept_prompt(presets, snapshot)
        if uses_new_controls(presets, snapshot) and overlay_words(prompt) > WORD_BUDGETS[snapshot["ratio"]]:
            print(f"skip {vary}={value}: overlay exceeds {WORD_BUDGETS[snapshot['ratio']]} word budget; use --change text_density=hook_sub", file=sys.stderr)
            continue
        if prompt in seen_prompts or (parent and prompt == parent["prompt"]):
            print(f"skip {vary}={value}: the change does not alter the prompt", file=sys.stderr)
            continue
        if not parent and not slots:
            # The batch base is the first emitted snapshot. A budget/compatibility
            # rejection must never leave attribution tied to an un-emitted item.
            original = snapshot
        changed = snapshot_diff(original, snapshot)
        if parent and original.get("legacy_sections"):
            old_sections, new_sections = original["legacy_sections"], prompt_sections(prompt)
            if old_sections["ENVIRONMENT"] != new_sections["ENVIRONMENT"]:
                changed["staging"] = ["legacy", snapshot["scene"]]
            if old_sections["HERO"] != new_sections["HERO"] and "emotion" not in changed:
                changed["emotion"] = ["persona_default:" + str(original["emotion"]), snapshot["emotion"]]
            if old_sections["COMPOSITION"] != new_sections["COMPOSITION"]:
                changed["composition"] = ["legacy", snapshot["format"] + ":" + snapshot["scene"]]
            if old_sections["TEXT OVERLAY"] != new_sections["TEXT OVERLAY"] and not ({"hook", "format"} & changed.keys()):
                changed["copy"] = [original["copy"], snapshot["copy"]]
        elif original["copy"] != snapshot["copy"] and not ({"hook", "format", "scene", "text_density", "brand", "formula"} & changed.keys()):
            changed["copy"] = [original["copy"], snapshot["copy"]]
        if parent and not changed:
            print(f"skip {vary}={value}: nothing to change", file=sys.stderr)
            continue
        kind = "iteration" if parent else "variation" if changed else "base"
        active_axes = PLANNING_AXES if snapshot.get('formula_ast') else AXES
        actual_axes = [a for a in active_axes if a in changed]
        actual_vary = vary if vary in actual_axes else None
        extras = {"effective_snapshot": snapshot, "concept_ref": c.get("id"), "formula": snapshot.get('formula') or c.get("formula"), "formula_status": "implemented" if snapshot.get('formula_ast') else "intended" if c.get("formula") else None,
                  "parent_id": parent.get("id") if parent else None, "changed": changed,
                  "locked": [a for a in active_axes if a not in changed], "vary": actual_vary, "kind": kind}
        combo = tuple(current[a] for a in ("angle", "format", "persona", "style", "hook"))
        slots.append((combo, current["ratio"], extras))
        seen_prompts.add(prompt)
        if len(slots) == n:
            break
    if not slots:
        raise SystemExit("nothing to change: the change does not alter the prompt" if parent else "No compatible distinct variations")
    if vary and len(slots) < n:
        print(f"note: axis {vary} has only {len(slots)} compatible distinct prompts; stopped before {n}, no repeats.", file=sys.stderr)
    return slots


def concept_slots(presets, concept, n, vary, ratios, change):
    if concept.get("grid"):
        g = grid_recipe(presets, concept["grid"])
        fits = [r for r in ratios if r in presets["formats"]["info_grid"]["ratios"]]
        if not fits:
            raise SystemExit("info_grid supports 9:16 and 4:5; use --ratios 9:16")
        h = _hook(presets, g["hook_id"])
        base = axis_defaults(dict(angle=g["angle"], format="info_grid", persona=None, emotion=None, scene=None, style="flat_illustration", hook=h["text"], ratio=fits[0], formula=None, model=presets["models"].get("static_default", "grid")), presets)
        return grid_slots(presets, concept, base, n, vary, ratios, change or {})
    f = _planner()
    fmt = concept["formats"][0]
    hook = next((_hook(presets, hid)["text"] for hid in concept["hook_ids"] if not _hook(presets, hid).get("allowed_formats") or fmt in _hook(presets, hid)["allowed_formats"]), None)
    if hook is None:
        raise SystemExit(f"No concept hook fits {fmt}")
    people = [pid for pid,p in presets["personas"].items() if p.get("dossier") in concept["personas"]]
    fits = f.compatible_ratios(presets["formats"][fmt], ratios)
    if not fits:
        raise SystemExit(f"No requested ratio fits {fmt}")
    no_person = fmt in f.NO_PERSON_FORMATS
    base = axis_defaults({"angle": concept["angle"], "format": fmt, "hook": hook,
            "persona": None if no_person else f.persona_for_hook(presets, hook, people, 0),
            "style": f.default_style(fmt), "scene": concept.get("scene_by_format", {}).get(fmt, concept["scene"]), "emotion": None if no_person else concept["emotion"], "ratio": fits[0]}, presets)
    fixed_ratio = concept.get("fixed_controls", {}).get("ratio")
    if fixed_ratio and fixed_ratio not in fits:
        raise SystemExit(f"Approved character concept requires requested ratio {fixed_ratio}; no silent substitution")
    base.update(concept.get("fixed_controls", {}))
    if concept.get("casting_presets"):
        base["persona"] = concept["casting_presets"][0]
    return _slots(presets, concept, base, n, vary or "hook", ratios, change or {})


def iteration_slots(presets, parent, n, vary, ratios, change):
    if not vary and not change and parent.get('effective_snapshot'):
        from production import controls
        prod = controls(presets)
        original = parent['effective_snapshot']
        changed = {key: [original.get(key, default), prod[key]]
                   for key, default in (('refs', []), ('prompt_rev', 1))
                   if original.get(key, default) != prod[key]}
        if changed:
            snapshot = copy.deepcopy(original)
            snapshot.update(prod)
            extras = dict(effective_snapshot=snapshot, concept_ref=parent.get('concept_ref'),
                          formula=parent.get('formula'), formula_status=parent.get('formula_status'),
                          parent_id=parent['id'], changed=changed, locked=list(PLANNING_AXES), vary=None, kind='iteration')
            return [(tuple(snapshot[a] for a in ('angle', 'format', 'persona', 'style', 'hook')), snapshot['ratio'], extras)]
    c = next((dict(c) for c in load_concepts(presets) if c["id"] == parent.get("concept_ref")), None)
    if c is None:
        c = {"id": parent.get("concept_ref"), "formula": parent.get("formula"), "angle": parent["angle"], "awareness": parent.get("awareness", "PA"),
             "formats": list(presets["formats"]), "hook_ids": [h["id"] for h in presets["hooks"] if h["angle"] == parent["angle"] and h.get("use", True)],
             "personas": [p.get("dossier") for p in presets["personas"].values() if p.get("dossier")], "alt_scenes": [], "emotion_arc": None,
             "hook_scenes": {hid:sid for card in load_concepts(presets) for hid,sid in card.get("hook_scenes", {}).items()}}
    if not vary and not change:
        raise SystemExit("nothing to change")
    snapshot = parent_snapshot(presets, parent)
    base = {a: snapshot.get(a) for a in ("angle",) + PLANNING_AXES}
    if c.get("grid") and vary != "model" and "model" not in change:
        base["model"] = presets["models"].get("static_default", "grid")
    return _slots(presets, c, base, n if vary else 1, vary, ratios, change, parent)


def plan_snapshot_items(presets, slots, start_no, prefix, allow_risky, model_override):
    if slots and all(s[2]['effective_snapshot'].get('static_execution') == 41 for s in slots):
        from static_format_plan import item
        return [dict(item(presets, s[2]['effective_snapshot'], i, start_no, prefix), **{k:v for k,v in s[2].items() if k!='effective_snapshot'}) for i,s in enumerate(slots)]
    from prompt_builder import build_concept_prompt, check_guardrails, allowed_number_sources, ratio_token
    f = _planner()
    items, numbers, versions, prompts = [], {}, collections.Counter(), set()
    for _, _, extras in slots:
        snapshot = copy.deepcopy(extras["effective_snapshot"])
        if snapshot.get("grid_recipe") and extras.get("vary") == "model" and model_override:
            raise SystemExit("model variation cannot be combined with --model; use --change model=profile")
        if snapshot.get("grid_recipe") and model_override:
            snapshot["model"] = model_override
        fmt, persona = presets["formats"][snapshot["format"]], presets["personas"].get(snapshot["persona"])
        meta = f.bank_hook(presets, snapshot["hook"]) or {}
        allowed = (list(presets['angles'][snapshot['angle']].get('proof_points', [])) if snapshot.get('formula_ast') else
                   allowed_number_sources(presets["angles"][snapshot["angle"]], persona) + ([meta["attribution"]] if meta.get("attribution") else []))
        flags = check_guardrails(snapshot["copy"], snapshot["hook"] if meta and not snapshot.get('formula_ast') else "", presets["guardrails"], allowed, allow_risky)
        flags += [src["meta_risk"] for src in (fmt,meta) if src.get("meta_risk") and src["meta_risk"] not in flags]
        prompt = build_concept_prompt(presets, snapshot)
        prompt_key = (prompt, snapshot.get("model")) if snapshot.get("grid_recipe") else prompt
        if prompt_key in prompts:
            continue
        prompts.add(prompt_key)
        key = (snapshot["angle"], snapshot["format"], snapshot["hook"])
        if key not in numbers:
            numbers[key] = f"{prefix}_{start_no + len(numbers):03d}"
        concept = numbers[key]
        token = ratio_token(snapshot["ratio"])
        versions[(concept,token)] += 1
        text_model = snapshot.get("text_density") in ("explainer", "story")
        selection = model_override or presets["models"].get("static_default") or ("alt" if text_model else None)
        model,params,cost = f._model_for(presets,presets["styles"][snapshot["style"]],selection)
        if snapshot.get("grid_recipe"):
            model, params, cost = f._model_for(presets, presets["styles"][snapshot["style"]], model_override or snapshot["model"])
        items.append({**{k:snapshot.get(k) for k in ("angle",)+AXES+("hook_id","copy","awareness","scene_source","emotion_source")},
                      **extras, **{k: snapshot[k] for k in ("prompt_rev", "disclosure", "refs") if k in snapshot}, "effective_snapshot":snapshot, "index":len(items), "id":f"{concept}_v{versions[(concept,token)]}_{token}",
                      "concept":concept,"prompt":prompt,"signal":meta.get("signal"),"model":model,"params":params,
                      "model_reason": "text_density=" + snapshot["text_density"] if text_model else "override" if model_override else "style default",
                      "est_credits":cost,"risk_flags":flags,"reroll":False,"same_prompt":False})
    from refs import HIGGSFIELD_REFUSAL
    if any(it.get("refs") and it["model"] != "chatgpt_imagegen" for it in items):
        raise SystemExit(HIGGSFIELD_REFUSAL)
    return items


RULES = (
    'formula_roles_in_overlay', 'formula_format_capacity', 'formula_attribution',
    'instruction_without_string', 'free_outside_cta', 'framing_vs_scene', 'studio_vs_location', 'two_font_sources', 'prose_hygiene', 'object_hero', 'persona_hair_override', 'stylized_likeness',
    "archetype_vs_emotion", "archetype_vs_cast", "stylized_vs_medium", "expert_authority_costume", "text_density_vs_slots",
    "text_density_vs_model", "overlay_word_budget", "text_side_vs_composition", "framing_vs_format", "brand_typography", "synthetic_face",
    "screen_Unknown_vs_unreadable", "recipe_gender_vs_persona", "scene_phone_face_down_vs_recipe_pose",
    "scene_vs_persona_setting", "relaxed_scene_vs_before_emotion", "recipe_fixed_emotion", "selfie_fixed_emotion",
    "doctor_hook_vs_weeks_later_scene", "scene_no_status_words_vs_Removal_requested_stamp", "persona_fixed_emotion",
    "after_emotion_vs_present_pain", "scene_subject_vs_fixed_listing_panels", "cast_vs_persona",
    "temporal_text_vs_state", "emotion_text_vs_role", "hook_subject_vs_cast", "screen_allowlist_vs_surface", "hook_subject_vs_panels", "grammar_context", "thin_staging",
    "person_text_in_object_prompt", "photo_terms_in_nonphoto_style", "screen_visible_vs_pose",
    "effective_snapshot_truth", "attribution_truth", "duplicate_prompt", "lint_guardrail", "library_validation",
)
SECTION_AXES = {
    "HERO": {"persona", "emotion", "format", "archetype", "vibe", "scene"}, "ENVIRONMENT": {"scene", "style", "archetype", "text_density"},
    "LIGHTING AND RENDER": {"style", "archetype", "brand"}, "COMPOSITION": {"scene", "format", "ratio", "style", "archetype", "text_side", "framing", "text_density"},
    "QUALITY": set(), "REFERENCE IMAGES": set(),
    "TEXT OVERLAY": {"hook", "format", "scene", "copy", "text_density", "formula"}, "TYPOGRAPHY": {"format", "persona", "brand", "text_density"}, "NEGATIVES": set(),
}
SECTION_AXES['COMPOSITION'].add('text_layout')
SECTION_AXES['TYPOGRAPHY'].add('typography')
SECTION_AXES['LIGHTING AND RENDER'].add('render_style')
# Brand activation also selects the controlled prose branch; legacy bytes remain frozen.
for _section in SECTION_AXES:
    SECTION_AXES[_section].add('brand')


# Semantic patterns deliberately consume rendered section text, never identifiers.
CURRENT_RE = r"\b(?:has|have)\s+just\s+(?:answered|picked\s+up)\b|\b(?:yet\s+)?another\s+(?:unknown\s+)?call\b|\bwhile\s+(?:the\s+)?phone\s+rings\b|\b(?:waiting|awaiting)\s+(?:for\s+)?(?:the\s+)?doctor(?:'s)?\b|\b(?:at\s+dawn|unfamiliar\s+caller\s+rings)\b"
AFTER_RE = r"\bweeks?\s+(?:later|after)\b|\bafter\s+the\s+(?:incident|near[- ]miss)\b"
PAST_RE = r"\b(?:recalls|remembering|in\s+a\s+flashback)\b"
AFTER_EMOTION_RE = r"\b(?:relieved|at\s+ease|calm|peaceful|in\s+control|relaxed\s+shoulders|unhurried)\b"
BEFORE_EMOTION_RE = r"\b(?:annoyed|worried|embarrassed|ashamed|tired|skeptical|tense\s+shoulders|lowered\s+gaze|slightly\s+shaken)\b"
DEVICE_RE = r"\b(?:phone|tablet|laptop|call[- ]log)\b"
LIGHT_RE = r"\b(?:light|lamp|sunlight|shadow|dawn)\b"
PERSON_TEXT_RE = r"\b(?:hero|person|hands|sits|seated|faces?)\b"
PHOTO_TERMS_RE = r"\b\d{2}\s?mm\b|lens|bokeh|depth of field|lamp light|soft shadow|matte paper|grain|photo(?:graph)?"
HIDDEN_SCREEN_POSE_RE = r"\bat\s+the\s+ear\b|\bface[- ]down\b|\bscreen[- ]side\s+down\b|\bturned\s+away\b|\bscreen[- ]away\b"


def matches(pattern, text):
    return bool(re.search(pattern, text, re.I))


def canonical_emotion(presets, value):
    return presets.get("emotion_aliases", {}).get(value, value)


def temporal_state(text):
    # An explicitly remembered past layer is not a new current incident.
    current = matches(CURRENT_RE, text) and not matches(PAST_RE, text)
    after = matches(AFTER_RE, text)
    return "conflict" if current and after else "before" if current else "after" if after else "either"


def expression_role(text, mixed=False):
    after, before = matches(AFTER_EMOTION_RE, text), matches(BEFORE_EMOTION_RE, text)
    if after and before:
        # Authored mixed-state explanation is required; enum 'either' is insufficient.
        return "after" if mixed else "conflict"
    return "after" if after else "before" if before else "either"


def rendered_gender(text):
    male = matches(r"\b(?:man|male|grandfather|grandpa|widower|dad)\b", text)
    female = matches(r"\b(?:woman|female|grandmother|grandma|mom)\b", text)
    return "conflict" if male and female else "male" if male else "female" if female else "neutral"


def subject_evidence(subject, text):
    patterns = {
        "recurrence": r"\b(?:calendar|recurring|monthly|re[- ]check|thirtieth)\b",
        "paperwork": r"\b(?:forms|paperwork|questionnaire|captchas|photocopy)\b",
        "blocker_source": r"\b(?:caller|blocking|crossed[- ]out)\b.*\b(?:source|listing|request)\b",
        "missed_call": r"\bdoctor(?:'s)?\b",
        "move": r"\b(?:move|moving|unpacked|new\s+(?:home|keys))\b",
        "identity": r"\b(?:phone\s+book|listing|decades|one\s+number)\b",
        "romance": r"\b(?:romance|love|romantic)\b",
        "dnc": r"\b(?:door|soliciting|Do\s+Not\s+Call)\b",
        "morning": r"\b(?:dawn|breakfast|morning|coffee)\b",
        "removal": r"\b(?:listing|request)\b",
        "recovery": r"\b(?:later|after|help|quiet|dark\s+screen)\b",
        "blocking": r"\b(?:phone|call|notification|checklist|blocking)\b",
    }
    return subject in (None, "general") or matches(patterns.get(subject, re.escape(subject)), text)


def positive_directives(text):
    """Remove explicit negations, retaining positive claims in other clauses."""
    text = re.sub(r'no agency, FTC or police resemblance', '', text, flags=re.I)
    return re.sub(r'\b(?:no|without|never|not)\s+[^,.;]+', '', text, flags=re.I)


def controlled_semantic_flags(sec, item, scene):
    """Rendered checks for the lesson branch; the frozen compatibility branch is exempt."""
    hits = []
    overlay = sec.get('TEXT OVERLAY', '')
    directions = ' '.join(v for k, v in sec.items() if k not in ('TEXT OVERLAY', 'NEGATIVES'))
    slots = {'cta': r'small rounded button:\s*"[^"]+"', 'sub': r'subheadline:\s*"[^"]+"',
             'story': r'story paragraph:|chat bubbles in this order:', 'labels': r'label:\s*"[^"]+"',
             'explain': r'product explanation in these lines:', 'bullets': r'benefit bullets in this order:'}
    terms = {'cta': r'\b(?:button|CTA)\b', 'sub': r'\b(?:subheadline|supporting line|supporting copy|supporting text)\b',
             'story': r'\b(?:story paragraph|first-person story|chat bubbles)\b',
             'labels': r'\b(?:small label|panel under)\b',
             'explain': r'\bexplanation\b', 'bullets': r'\b(?:bullets?|bullet list)\b'}
    if any(not matches(slots[key], overlay) and matches(pattern, directions) for key, pattern in terms.items()):
        hits.append('instruction_without_string')
    overlay_strings = re.findall(r'"([^"]*)"', overlay)
    for caption in re.findall(r"(?:panel under|stamp|label)\s+'([^']+)'", directions, re.I):
        if caption not in overlay_strings:
            hits.append('instruction_without_string')
    from lint import FREE_RE
    outside_cta = re.sub(r'small rounded button:\s*"[^"]*"', '', overlay, flags=re.I)
    if FREE_RE.search(' '.join(re.findall(r'"([^"]*)"', outside_cta))):
        hits.append('free_outside_cta')
    comp = sec.get('COMPOSITION', '')
    if item.get('framing') == 'headshot' and (not scene.get('headshot_compatible') or matches(HEADSHOT_PROPS_RE + r'|\b(?:whole silhouette|head and body|torso)\b', positive_directives(comp + ' ' + sec.get('ENVIRONMENT', '')))):
        hits.append('framing_vs_scene')
    lighting = sec.get('LIGHTING AND RENDER', '')
    if matches(r'seamless backdrop', lighting) and matches(r'\b(?:kitchen|porch|room|office|nook)\b', sec.get('ENVIRONMENT', '')):
        hits.append('studio_vs_location')
    if matches(r'Geist', sec.get('TYPOGRAPHY', '')) and matches(r'generic system fonts', lighting):
        hits.append('two_font_sources')
    unquoted = re.sub(r'"[^"]*"', '', ' '.join(sec.values()))
    unquoted = re.sub(r"(?<!\w)'[^']*'(?!\w)", '', unquoted)
    from prompt_builder import TEXT_NEGATIVE, QUALITY
    unquoted = unquoted.replace(TEXT_NEGATIVE, "")
    unquoted = unquoted.replace(QUALITY.removeprefix('QUALITY: '), "")
    if (re.search(r'(?:^|[.!?]\s+)[a-z]', unquoted) or matches(r'(?:^|[.!?]\s+)(?:headshot|half-body|full-body) framing\.', comp)
            or len(re.findall(r'safe margins', unquoted, re.I)) != 1):
        hits.append('prose_hygiene')
    hero = sec.get('HERO', '')
    if matches(r'\bno people\b', hero) and not matches(r'the message is the central subject', hero):
        if scene.get('hero_object', '') not in hero or len(re.findall(r'central subject', hero)) != 1 or matches(r'\bor\b', hero):
            hits.append('object_hero')
    if matches(r'sculptural silver curls', hero):
        hits.append('persona_hair_override')
    return list(dict.fromkeys(hits))


def semantic_flags(presets, item):
    if item.get('prompt_rev') == 3 and item.get('composition_mode') == 'layout_ref':
        item = dict(item, framing=None, text_side=None)
    if item.get("format") == "info_grid":
        return grid_semantic_flags(presets, item)
    sec = prompt_sections(item["prompt"])
    hero, env, comp, overlay = (sec.get(k, "") for k in ("HERO", "ENVIRONMENT", "COMPOSITION", "TEXT OVERLAY"))
    scene = presets["scenes"].get(item.get("scene"), {})
    emotion = presets["emotions"].get(canonical_emotion(presets, item.get("emotion")), {})
    fmt = presets["formats"].get(item.get("format"), {})
    hook = presets.get("hook_meta", {}).get(item.get("hook_id"), {})
    hits = []
    snapshot = item.get('effective_snapshot') or {}
    ast = snapshot.get('formula_ast')
    if ast or item.get('formula_status') == 'implemented':
        from vif_script import check_roles, FORMULAS
        formula = item.get('formula') or snapshot.get('formula')
        if not ast or formula != snapshot.get('formula') or check_roles(ast, formula):
            hits.append('formula_roles_in_overlay')
        else:
            # Only quoted overlay strings count: staging and AST metadata are
            # deliberately excluded from this independent rendered-text oracle.
            text = ' '.join(re.findall(r'"([^"]*)"', overlay))
            cursor = 0
            for role in FORMULAS[formula]:
                line = next((b['text'] for b in ast if b['semantic_role'] == role), '')
                pos = text.find(line, cursor) if line else -1
                if pos < 0:
                    hits.append('formula_roles_in_overlay')
                    break
                cursor = pos + len(line)
        if (overlay_words(item['prompt']) > WORD_BUDGETS.get(item.get('ratio'), 0)
                or item.get('text_density') in ('hook', 'hook_sub')
                or item.get('format') == 'before_after' and item.get('formula') not in ('BAB', 'contrast')):
            hits.append('formula_format_capacity')
    state = temporal_state(env)
    if state == "conflict" or scene.get("time_state") != state:
        hits.append("temporal_text_vs_state")
    has_person = not matches(r"\bno people\b", hero)
    medium = effective_medium(presets, item)
    typography = sec.get("TYPOGRAPHY", "")
    expression = expression_role(hero, emotion.get("mixed_state_justification")) if has_person else "either"
    aspirational = matches(r"in-control version of the viewer", hero)
    expert = matches(r"trustworthy plain-clothes explainer", hero)
    if (aspirational or expert) and expression not in ("after", "either"):
        hits.append("archetype_vs_emotion")
    if (aspirational or expert or matches(r"animated-series character|unusual, memorable but respectful look", hero)) and not has_person:
        hits.append("archetype_vs_cast")
    lighting = re.sub(r"\bno photographic rendering\b", "", sec.get("LIGHTING AND RENDER", ""), flags=re.I)
    if matches(r"illustrated animated-series character", hero) and (medium == "photo" or matches(r"Use .*?(?:photo|DSLR|realistic skin)", lighting)):
        hits.append("stylized_vs_medium")
    costume = positive_directives(hero + ' ' + env + ' ' + comp)
    if expert and matches(r"\b(?:uniform|badge|lanyard|police|FTC|official|government|agency|investigator|detective|agent|seal|federal)\b", costume):
        hits.append("expert_authority_costume")
    likeness = positive_directives(hero + ' ' + env + ' ' + comp + ' ' + lighting)
    franchise_name = re.search(r'\b[A-Z][a-z]+(?:[ -][A-Z][A-Za-z0-9]+){1,4}\s+(?:character|protagonist|franchise)\b', likeness)
    if matches(r'animated-series character', hero) and (franchise_name or matches(r'\b(?:famous|recognizable|celebrity|well-known character|Disney|Pixar|Marvel|Batman|Superman|Hogwarts|Harry Potter|Mickey Mouse|Pokemon|Pokémon|Star Wars|SpongeBob)\b', likeness)):
        hits.append('stylized_likeness')
    if has_person and presets.get("archetypes", {}).get(item.get("archetype"), {}).get("prompt") and not matches(r"Synthetic adult face with no celebrity likeness", hero):
        hits.append("synthetic_face")
    density = item.get("text_density")
    if density:
        rendered_slots = {name for name, pattern in {"hook":r"headline:", "sub":r"subheadline:", "cta":r"small rounded button:",
                          "story":r"story paragraph:", "explain":r"product explanation in these lines:", "bullets":r"benefit bullets in this order:"}.items() if matches(pattern, overlay)}
        expected_slots = set(DENSITY_SLOTS.get(density, []))
        if ast and density == 'story':
            expected_slots.add('cta')
        if density not in fmt.get("concept_text_densities", []) or rendered_slots != expected_slots:
            hits.append("text_density_vs_slots")
        if density in ("explainer", "story") and item.get("model") not in ("gpt_image_2_5", "chatgpt_imagegen"):
            hits.append("text_density_vs_model")
        if density == "explainer":
            explanation = re.search(r"product explanation in these lines: (.*?)(?=; benefit bullets|; small rounded button|\. Render)", overlay)
            bullets = re.search(r"benefit bullets in this order: (.*?)(?=; small rounded button|; label:|\. Render)", overlay)
            if not explanation or not bullets or not 2 <= len(re.findall(r'"[^"]*"', explanation.group(1))) <= 3 or not 2 <= len(re.findall(r'"[^"]*"', bullets.group(1))) <= 4:
                hits.append("text_density_vs_slots")
    if uses_new_controls(presets, item) and overlay_words(item["prompt"]) > WORD_BUDGETS.get(item.get("ratio"), 0):
        hits.append("overlay_word_budget")
    side = item.get("text_side")
    if side:
        spaces = re.findall(r"negative space inside the scene on the (left|right|top|bottom)", comp, re.I)
        conflicts = {"left":r"hero (?:at|on) the left", "right":r"hero (?:at|on) the right",
                     "top":r"hero (?:at|on) the top|hero above the (?:headline|text)", "bottom":r"hero (?:at|on) the bottom|hero below the (?:headline|text)"}
        if not has_person or spaces != [side] or not matches(r"(?:head and body|whole head and shoulders|head, torso and required hands|whole silhouette) kept inside the frame", comp) or matches(conflicts.get(side, r"(?!)"), comp):
            hits.append("text_side_vs_composition")
    framing = item.get("framing")
    if framing:
        framings = set(re.findall(r"\b(headshot|half-body|full-body)\b", comp, re.I))
        format_layout = fmt.get("layout_prompt_concept", fmt.get("layout_prompt", ""))
        if not has_person or framings != {framing.replace("_", "-")} or framing == "full_body" and matches(r"selfie", comp + " " + format_layout):
            hits.append("framing_vs_format")
    brand_keys = ['headline_font', 'palette'] + (['cta_button'] if matches(r'small rounded button:\s*"[^"]+"', overlay) else [])
    brand = dict(presets["brand"])
    if snapshot.get("visual_profile"):
        brand["headline_font"] = snapshot["visual_profile"].get("headline_font", "")
    if snapshot.get('execution_controls_version')==41 and snapshot.get('exploration_profile',{}).get('typography'):
        brand['headline_font']=snapshot['exploration_profile']['typography'].rstrip('.')
    if item.get("brand") == "on" and any(str(brand.get(key, "")) not in typography for key in brand_keys):
        hits.append("brand_typography")
    controlled_hits = controlled_semantic_flags(sec, item, scene)
    if has_person and uses_new_controls(presets, item):
        look = presets['personas'].get(item.get('persona'), {}).get('look_neutral', '')
        additions = hero.replace(look, '') if look else hero
        additions = additions.replace('preserving the specified hair and age', '')
        if matches(r'\b(?:hair|curls|bald|teenage|younger|older|years? old)\b', positive_directives(additions)):
            controlled_hits.append('persona_hair_override')
    hits.extend(controlled_hits if uses_new_controls(presets, item) else
                [rule for rule in controlled_hits if rule in ('instruction_without_string', 'free_outside_cta')])
    outside_negatives = " ".join(text for name, text in sec.items() if name != "NEGATIVES")
    if item.get('prompt_rev') == 3:
        outside_negatives = outside_negatives.replace('never on faces, hands or busy backgrounds', '')
    if not has_person and matches(PERSON_TEXT_RE, outside_negatives):
        hits.append("person_text_in_object_prompt")
    if medium != "photo" and matches(PHOTO_TERMS_RE, hero + " " + env + " " + comp):
        hits.append("photo_terms_in_nonphoto_style")
    staging = hero + " " + env + " " + comp
    screen_allowlist = matches(r"\bSCREEN:\s*(?!no\s+readable\b)[^.]*\b(?:shows?|display\w*|only|allow\w*)\b", env)
    # Remove negative screen directives only; a separate visibility instruction
    # still conflicts even if the same prompt also prohibits readable lettering.
    visibility_text = re.sub(r"\bno\s+readable\s+text\s+on\s+any\s+screen\b|\bnot\s+visible\b", "", staging, flags=re.I)
    screen_visible = matches(r"\bscreen\b[^.]*\b(?:visible|legible|readable|toward\s+the\s+camera)\b", visibility_text)
    if matches(HIDDEN_SCREEN_POSE_RE, staging) and (screen_allowlist or screen_visible):
        hits.append("screen_visible_vs_pose")
    role = expression_role(hero, emotion.get("mixed_state_justification")) if has_person else "either"
    if has_person:
        if role == "conflict" or emotion.get("arc_role") != role:
            hits.append("emotion_text_vs_role")
        if state != "either" and role != "either" and role != state:
            hits.append("relaxed_scene_vs_before_emotion")
        if state == "before" and matches(r"\b(?:weeks?\s+after|after\s+(?:a|an|the)\s+)", hero):
            hits.append("after_emotion_vs_present_pain")
        # The complete HERO also catches accidental fixed expressions in neutral appearance.
        actual_role = expression_role(hero, emotion.get("mixed_state_justification"))
        if actual_role == "conflict" or (role == "after" and actual_role == "before"):
            hits.append("persona_fixed_emotion")
    gender = rendered_gender(hero) if has_person else "neutral"
    expected = hook.get("cast", "neutral")
    headline = item.get("copy", {}).get("hook", "")
    if matches(r"^\s*He\s+(?:thought|felt|was|almost)\b", headline): expected = "male"
    if matches(r"^\s*She\s+(?:thought|felt|was|almost)\b", headline): expected = "female"
    if expected != "neutral" and gender != expected:
        hits.append("hook_subject_vs_cast")
    roles = scene.get("cast_roles", {})
    if has_person and roles.get("hero", "neutral") not in ("neutral", gender):
        hits.append("cast_vs_persona")
    # These patterns identify the hero/group, rather than an incidental possessive pronoun.
    if gender == "male" and matches(r"\b(?:two\s+women|a\s+woman\s+in\s+her|she\s+has\s+just\s+picked\s+up|hero\s+grandmother)\b", env):
        hits.append("recipe_gender_vs_persona")
    if gender == "female" and matches(r"\b(?:two\s+men|hero\s+grandfather)\b", env):
        hits.append("cast_vs_persona")
    if has_person and matches(r"\btwo\s+(?:women|men)\b", env) and len(roles) < 2:
        hits.append("cast_vs_persona")
    readable = matches(r"(?:shows?|says?|display(?:s|ing)?)\s+(?:only\s+)?(?:the\s+generic\s+words?\s+)?['\"]?(Unknown(?:\s+caller)?)", env)
    # Only a ban on device lettering conflicts with that device's allowlist;
    # unreadable names on a separate listing/calendar remain permitted.
    ban = matches(r"\b(?:no\s+readable\s+text\s+on\s+(?:it|any\s+screen)|(?:all\s+)?screen\s+(?:lettering|text).*?(?:illegible|unreadable)|(?:phone|tablet|screen).*?completely\s+blurred\s+and\s+unreadable)\b", env)
    if readable and ban: hits.append("screen_Unknown_vs_unreadable")
    if readable and "on the overlay only" not in overlay.lower(): hits.append("screen_allowlist_vs_surface")
    if (fmt.get("copy_only") or matches(r"rendering\s+only\s+the\s+supplied\s+copy", comp)) and matches(DEVICE_RE, env + " " + comp):
        hits.append("screen_allowlist_vs_surface")
    if matches(r"face[- ]down", env) and matches(r"phone\s+(?:at\s+the\s+ear|face[- ]up)", comp):
        hits.append("scene_phone_face_down_vs_recipe_pose")
    if matches(r"\bporch\b", env) and matches(r"\b(?:kitchen|kitchen\s+table)\b", env): hits.append("scene_vs_persona_setting")
    if matches(r"tired,\s*knowing\s+look", env) and not matches(r"tired.*knowing", hero): hits.append("recipe_fixed_emotion")
    if matches(r"worried\s+or\s+relieved\s+face", comp): hits.append("selfie_fixed_emotion")
    if matches(r"no\s+readable\s+details\s+or\s+status\s+words|no\s+status\s+words", env) and matches(r"Removal\s+requested", comp):
        hits.append("scene_no_status_words_vs_Removal_requested_stamp")
    subject = hook.get("subject", "general")
    derived_subject = None
    if matches(r"\b(?:30\s+days|monthly|re[- ]check|listings\s+come\s+back)\b", headline):
        derived_subject = "recurrence"
    elif matches(r"\b(?:opt[- ]out\s+forms|captchas|faxing\s+your\s+ID|DIY)\b", headline):
        derived_subject = "paperwork"
    elif matches(r"\bblocking\b.*\b(?:source|removal)\b", headline):
        derived_subject = "blocker_source"
    if derived_subject and subject != derived_subject:
        hits.append("hook_subject_vs_panels")
        subject = derived_subject
    panels = scene.get("panels") or {}
    if subject != "general" and (scene.get("subject") != subject or (panels and matches(r"Left\s+panel", comp) and panels.get("subject") != subject) or not subject_evidence(subject, env + " " + comp)):
        hits.append("hook_subject_vs_panels")
    if subject == "missed_call" and (not matches(r"doctor", env) or state == "after"): hits.append("doctor_hook_vs_weeks_later_scene")
    # A competing panel directive in any format's rendered composition is checked
    # independently of the authored panel fields and independent of scene identity.
    panel_listing = matches(r"(?:broker|people[- ]search|source)\s+(?:listing|profile).*?\b(?:left|right)\b|\b(?:left|right)\s+(?:half|panel).*?(?:broker|people[- ]search)\s+(?:listing|profile)", comp)
    if panel_listing and scene.get("subject") not in ("identity", "removal", "blocker_source"):
        hits.append("scene_subject_vs_fixed_listing_panels")
    if panels and matches(r"Left\s+panel", comp):
        rendered_panels = re.search(r"Left panel\b.*?(?=Leave explicit|$)", comp, re.I)
        panel_text = rendered_panels.group(0) if rendered_panels else ""
        if not subject_evidence(panels.get("subject"), panel_text):
            hits.append("scene_subject_vs_fixed_listing_panels")
    if matches(r"[?!]\.|\bweeks\s+after\s+[A-Z].*?\.\s+.*?,\s*now", hero + " " + overlay): hits.append("grammar_context")
    props = re.search(r"\bprops:\s*([^;]+)", env, re.I)
    prop_count = len(props.group(1).split(", ")) if props else 0
    words = len(re.findall(r"\b[\w'-]+\b", env))
    if words < (45 if has_person else 25) or (has_person and (prop_count < 2 or (medium == "photo" and (not matches(LIGHT_RE, env) or len(re.findall(r"\b(?:glass|ceramic|linen|cotton|paper|aluminium|steel|wooden|brass|wicker|cloth-bound|cardboard)\b", env, re.I)) < 2)))):
        hits.append("thin_staging")
    return list(dict.fromkeys(hits))


def conflict_flags(presets, item):
    if item.get('comparison') or item.get('kind') == 'comparison' or item.get('effective_snapshot', {}).get('comparison'):
        from comparisons import flags
        return flags(presets, item)
    if item.get('static_edit'):
        from static_edit import flags
        return flags(item)
    if item.get('effective_snapshot', {}).get('surface'):
        from surfaces import flags
        return flags(presets, item)
    if item.get('effective_snapshot', {}).get('diagnostic'):
        from diagnostics import flags
        return flags(presets, item)
    if item.get('effective_snapshot', {}).get('static_execution') == 41:
        from static_format_plan import flags
        return flags(presets, item)
    if item.get('effective_snapshot',{}).get('broll_image'):
        from broll_refs import validate_image_item
        try:
            validate_image_item(item)
            return []
        except (ValueError, KeyError, TypeError, OSError):
            return ['broll_reference_contract']
    if item.get('effective_snapshot',{}).get('ugc_image'):
        from ugc_images import generation_flags
        return generation_flags(item)
    if item.get('effective_snapshot',{}).get('emotion_hook'):
        from emotion_hook import keyframe_flags as emotion_flags
        return emotion_flags(item)
    if item.get('effective_snapshot',{}).get('physical_hook'):
        from physical_hook import keyframe_flags
        return keyframe_flags(item)
    if item.get('method')=='compose' or item.get('kind')=='vary_person':
        from lessons_static import static_flags
        return static_flags(presets,item)
    """Independent rendered semantic oracle plus snapshot integrity."""
    from prompt_builder import build_concept_prompt
    snapshot = item.get('effective_snapshot') or {}
    if snapshot.get('ordinary_prompt_inputs'):
        # Ordinary plans have no authored concept scene/emotion contract. Freeze
        # their actual builder inputs and apply the existing copy lint separately.
        inputs = snapshot['ordinary_prompt_inputs']
        correct = (build_concept_prompt(presets, snapshot) == item['prompt']
                   and all(inputs[k] == item[k] for k in ('hook', 'ratio', 'copy'))
                   and all(snapshot.get(k) == item.get(k) for k in ('prompt_rev', 'refs', 'disclosure')))
        return [] if correct else ['effective_snapshot_truth']
    hits = semantic_flags(presets, item)
    snapshot = item.get("effective_snapshot")
    if not snapshot or build_concept_prompt(presets, snapshot) != item["prompt"] or any(snapshot.get(a) != item.get(a) for a in AXES):
        hits.append("effective_snapshot_truth")
    concept = next((c for c in load_concepts(presets) if c["id"] == item.get("concept_ref")), {})
    registered_profile = presets.get("brand", {}).get("authored_visual_profiles", {}).get(concept.get("visual_profile"))
    if snapshot and (snapshot.get("visual_profile") or registered_profile):
        if (not registered_profile or snapshot.get("visual_profile") != registered_profile
                or any(snapshot.get(key) != registered_profile[key] for key in ("format", "ratio", "text_side", "framing"))
                or effective_medium(presets, snapshot) != registered_profile["medium"]
                or snapshot.get("scene") != concept.get("scene")
                or snapshot.get("emotion") != concept.get("emotion")
                or any(snapshot.get(key) != value for key, value in concept.get("fixed_controls", {}).items())):
            hits.append("effective_snapshot_truth")
    if snapshot and (snapshot.get("editorial_focus") or item.get("format") == "editorial_contact_card"):
        concept = next((c for c in load_concepts(presets) if c["id"] == item.get("concept_ref")), {})
        variants = editorial_variants(concept)
        hook = _planner().bank_hook(presets, snapshot.get("hook")) or {}
        if (not variants or variants.get(hook.get("id")) != snapshot.get("editorial_focus")
                or snapshot.get("editorial_hook_angle") != hook.get("angle")
                or snapshot.get("awareness") != (hook.get("awareness") or ["PA"])[0]
                or snapshot.get("copy", {}).get("awareness") != snapshot.get("awareness")
                or item.get("copy", {}).get("awareness") != snapshot.get("awareness")):
            hits.append("effective_snapshot_truth")
    return list(dict.fromkeys(hits))


def attribution_flags(a, b):
    if a.get("format") == b.get("format") == "info_grid":
        old, new = a["effective_snapshot"], b["effective_snapshot"]
        axes = set(snapshot_diff(old, new))
        return [] if len(axes) == 1 and axes <= {"ratio", "model"} and old["copy"] == new["copy"] and old["grid_recipe"] == new["grid_recipe"] else ["attribution_truth"]
    axes = {axis for axis in PLANNING_AXES if axis != "model" and a.get(axis) != b.get(axis)}
    sections_a, sections_b = prompt_sections(a["prompt"]), prompt_sections(b["prompt"])
    differences = {name for name in sections_a if sections_a[name] != sections_b[name]}
    if axes == {'formula'} and (differences != {'TEXT OVERLAY'} or a.get('model') != b.get('model')):
        return ['formula_attribution']
    if len(axes) != 1 or any(not (SECTION_AXES[name] & axes) for name in differences):
        return ["attribution_truth"]
    if axes == {"hook"} and differences != {"TEXT OVERLAY"}:
        return ["attribution_truth"]
    return []


def explicit_candidates(presets, c, base, axis, ratios):
    if axis in ('text_layout', 'typography', 'render_style'):
        return _candidates(presets, c, base, axis, ratios)
    """Every CLI target, including values outside the concept's default sweep."""
    if c.get("grid"):
        return _candidates(presets, c, base, axis, ratios)
    if axis == "model":
        return []
    if axis == "hook":
        if c.get("editorial_variants"):
            return [_hook(presets, hid)["text"] for hid in c["hook_ids"]]
        return [h["text"] for h in presets["hooks"] if h.get("use", True)]
    if axis in NEW_AXES:
        return _candidates(presets, c, base, axis, ratios)
    table = {"persona":"personas", "style":"styles", "scene":"scenes", "emotion":"emotions", "format":"formats"}.get(axis)
    return list(presets[table]) if table else list(presets["models"]["ratios"])


def audit_concepts(presets):
    """Use a fresh repair memo for each immutable audit invocation."""
    previous = presets.get('_repair_memo')
    presets['_repair_memo'] = {}
    try:
        return _audit_concepts(presets)
    finally:
        if previous is None:
            presets.pop('_repair_memo', None)
        else:
            presets['_repair_memo'] = previous


def _audit_concepts(presets):
    """Enumerate all candidates, explicit one-axis commands and printed repairs.

    Rejected transitions are checked and reported, not emitted as creatives. Intrinsic
    metadata contradictions are audited even when a candidate cannot be planned.
    """
    f = _planner()
    counts = collections.Counter({rule:0 for rule in RULES})
    by_concept = {c["id"]:collections.Counter(items=0,conflicts=0) for c in load_concepts(presets)}
    by_axis = {a:collections.Counter(items=0,conflicts=0) for a in PLANNING_AXES}
    records, notes, coverage, interactions = [], [], [], []
    formula_coverage = []
    total = pairs = 0
    def record(hits, **data):
        if hits:
            counts.update(hits)
            records.append(dict(flags=hits, **data))
            if data.get("concept") in by_concept: by_concept[data["concept"]]["conflicts"] += 1
            if data.get("axis") in by_axis: by_axis[data["axis"]]["conflicts"] += 1
    for error in validate_concepts(presets): record(["library_validation"],error=error)
    # Metadata may never certify its own truth or hide a late candidate.
    for sid,scene in presets["scenes"].items():
        if temporal_state(scene["moment"]) != scene["time_state"]:
            record(["temporal_text_vs_state"], scene=sid, error="declared time_state disagrees with rendered moment")
    for eid,emotion in presets["emotions"].items():
        role = expression_role(emotion["face"] + " " + emotion["body"],emotion.get("mixed_state_justification"))
        if role == "conflict" or role != emotion["arc_role"]:
            record(["emotion_text_vs_role"], emotion=eid,error="declared arc_role disagrees with face/body")
    # Render every library scene, including subjects with no currently listed hook.
    # This keeps status/surface/composition mutations visible even if transitions reject them.
    from prompt_builder import build_concept_prompt
    for sid,scene in presets["scenes"].items():
        casts = ["grandpa_68"] if scene["person"] == "required" else [None] if scene["person"] == "none" else [None, "grandpa_68"]
        for person in casts:
            fmt = "character_text" if person else "before_after" if scene.get("panels") else "alert_card"
            role = temporal_state(scene["moment"])
            emotion = next((eid for eid,e in presets["emotions"].items() if e["arc_role"] == (role if role in ("before","after") else "either")), "determined") if person else None
            # Every cast branch and style medium is rendered even when it is not
            # currently an explicit concept transition. No dormant staging escape.
            for style in presets["styles"]:
                labels = list(presets['formats'][fmt].get('fixed_labels', []))
                if fmt == 'before_after':
                    panels = scene['panels']
                    labels = [panels['left_label'], panels['right_label'], 'Illustrative example']
                    if panels.get('stamp'): labels.append(panels['stamp'])
                snap = dict(angle=scene["angles"][0],format=fmt,persona=person,emotion=emotion,scene=sid,style=style,ratio="1:1",hook="Illustrative staging",copy=dict(hook="Illustrative staging",labels=labels))
                probe = dict(snap,prompt=build_concept_prompt(presets,snap),effective_snapshot=snap)
                total += 1
                record(conflict_flags(presets,probe),scene=sid,style=style,persona=person,scope="library rendered scene")
    for c in load_concepts(presets):
        if c.get('grid'):
            for axis in AXES:
                candidates = presets['formats']['info_grid']['ratios'] if axis == 'ratio' else []
                coverage.append(dict(concept=c['id'], format='info_grid', axis=axis, checked=len(candidates), available=len(candidates), explicit_checked=len(candidates), explicit_available=len(candidates), accepted=len(candidates), repairs_checked=0, transitions=[]))
            for ratio in presets['formats']['info_grid']['ratios']:
                for model in ('grid', 'alt', 'default', 'chatgpt'):
                    try:
                        slot = concept_slots(presets, c, 1, None, [ratio], {'model': model})[0]
                        item = f.plan_items(presets, [slot], 1, 'AIF', False, None)[0]
                        total += 1; by_concept[c['id']]['items'] += 1
                        _, blocks = f.lint_items([item], presets, False)
                        record(conflict_flags(presets, item) + (['lint_guardrail'] if blocks else []), concept=c['id'], ratio=ratio, model=model)
                    except (SystemExit, ValueError) as exc:
                        record(['library_validation'], concept=c['id'], error=str(exc))
            continue
        for fmt in c["formats"]:
            card = dict(c,formats=[fmt]+[x for x in c["formats"] if x != fmt])
            try:
                with contextlib.redirect_stderr(io.StringIO()):
                    baseline_slot = concept_slots(presets,card,1,None,presets["models"]["ratios"],{})[0]
                base = baseline_slot[2]["effective_snapshot"]
            except (SystemExit, KeyError, TypeError) as exc:
                record(["library_validation"],concept=c["id"],format=fmt,error=str(exc));continue
            if base.get('persona'):
                for sid, scene in presets['scenes'].items():
                    if c['angle'] not in scene.get('angles', []) or not scene_fits(scene, fmt):
                        continue
                    for side, framing in itertools.product(('left', 'right', 'top', 'bottom'), ('headshot', 'half_body', 'full_body')):
                        values = dict(base, scene=sid, text_side=side, framing=framing, brand='on')
                        reason = _valid(presets, values, c['awareness'], c['personas'], card)
                        interactions.append(dict(concept=c['id'], format=fmt, scene=sid, text_side=side,
                                                 framing=framing, accepted=not reason, reason=reason))
                        if reason:
                            continue
                        snap = resolve_snapshot(presets, card, values, 'interaction')
                        slot = (tuple(values[a] for a in ('angle', 'format', 'persona', 'style', 'hook')), values['ratio'],
                                dict(effective_snapshot=snap, concept_ref=c['id']))
                        try:
                            item = f.plan_items(presets, [slot], 1, 'AIF', False, None)[0]
                            total += 1
                            hits = conflict_flags(presets, item)
                            _, blocks = f.lint_items([item], presets, False)
                            if blocks: hits.append('lint_guardrail')
                            record(hits, concept=c['id'], format=fmt, scene=sid, text_side=side,
                                   framing=framing, scope='side/framing/scene interaction')
                        except f.GuardrailError:
                            interactions[-1].update(accepted=False, reason='copy guardrail rejected interaction')
            for axis in AXES:
                stderr = io.StringIO()
                candidates = list(dict.fromkeys(_candidates(presets,card,base,axis,presets["models"]["ratios"])))
                try:
                    with contextlib.redirect_stderr(stderr):
                        slots = concept_slots(presets,card,len(candidates),axis,presets["models"]["ratios"],{})
                    items = f.plan_items(presets,slots,1,"AIF",False,None,c["awareness"])
                except (SystemExit, f.GuardrailError, KeyError, TypeError) as exc:
                    items = []
                    notes.append(dict(concept=c["id"],format=fmt,axis=axis,error=str(exc)))
                seen = set()
                for item in items:
                    total += 1
                    hits = conflict_flags(presets,item)
                    try:
                        _,blocks = f.lint_items([item],presets,False)
                        if blocks: hits.append("lint_guardrail")
                    except f.GuardrailError: hits.append("lint_guardrail")
                    if item["prompt"] in seen: hits.append("duplicate_prompt")
                    seen.add(item["prompt"])
                    expected = snapshot_diff(items[0]["effective_snapshot"],item["effective_snapshot"])
                    if item["changed"] != expected or set(item["locked"]) != set(AXES)-expected.keys() or item["vary"] != (axis if axis in expected else None): hits.append("attribution_truth")
                    by_concept[c["id"]]["items"] += 1;by_axis[axis]["items"] += 1
                    record(hits,concept=c["id"],format=fmt,axis=axis,id=item["id"])
                for a,b in itertools.combinations(items,2):
                    pairs += 1;record(attribution_flags(a,b),concept=c["id"],format=fmt,axis=axis)
                checked = explicit_checked = repairs_checked = accepted = 0
                targets = list(dict.fromkeys(candidates + explicit_candidates(presets,card,base,axis,presets["models"]["ratios"])))
                transitions = []
                for target in targets:
                    checked += target in candidates; explicit_checked += 1
                    value = (f.bank_hook(presets,target) or {}).get("id",target) if axis == "hook" else target
                    changes = {axis:str(value) if value is not None else "none"}
                    try:
                        with contextlib.redirect_stderr(io.StringIO()):
                            slots = _slots(presets,card,{a:base[a] for a in ("angle",)+AXES},1,None,presets["models"]["ratios"],changes)
                        reason = None;accepted += 1
                    except (SystemExit, KeyError) as exc:
                        reason = str(exc); slots = []
                    repair = None
                    # Printed transitions use default candidates; the audit executes every
                    # one of those repair sets, with no user-plan n limit.
                    if reason and target in candidates and target != base[axis]:
                        repair = transition_changes(presets,card,base,axis,target)
                        if repair:
                            repairs_checked += 1
                            normalized = {a:str(v) if v is not None else "none" for a,v in repair.items()}
                            try:
                                with contextlib.redirect_stderr(io.StringIO()):
                                    slots = _slots(presets,card,{a:base[a] for a in ("angle",)+AXES},1,None,presets["models"]["ratios"],normalized)
                            except (SystemExit, KeyError) as exc:
                                record(["lint_guardrail"],concept=c["id"],format=fmt,axis=axis,error="broken repair: " + str(exc))
                    if slots:
                        try:
                            emitted = f.plan_items(presets,slots,1,"AIF",False,None,c["awareness"])
                            for item in emitted:
                                total += 1;by_concept[c["id"]]["items"] += 1;by_axis[axis]["items"] += 1
                                hits = conflict_flags(presets,item)
                                _,blocks = f.lint_items([item],presets,False)
                                if blocks:hits.append("lint_guardrail")
                                record(hits,concept=c["id"],format=fmt,axis=axis,target=value,repair=repair)
                        except f.GuardrailError:
                            # Explicit copy rejected by existing claim guardrails is unavailable.
                            reason = "copy guardrail rejected target"
                    transitions.append(dict(target=value,reason=reason,repair=repair))
                coverage.append(dict(concept=c["id"],format=fmt,axis=axis,checked=checked,available=len(candidates),explicit_checked=explicit_checked,explicit_available=len(targets),accepted=accepted,repairs_checked=repairs_checked,transitions=transitions))
                notes.append(dict(concept=c["id"],format=fmt,axis=axis,count=len(items),skips=stderr.getvalue()))
    # Formula controls are opt-in. Enumerate every concept/format/formula/density,
    # including refusals, without changing the pinned legacy coverage contract.
    for c in load_concepts(presets):
        if c.get('grid'):
            for formula in ('PAS', 'BAB', 'FAB', 'HSO', 'contrast'):
                formula_coverage.append(dict(concept=c['id'], format='info_grid', axis='formula', formula=formula, text_density=None, checked=1, available=1, accepted=False, reason='info_grid has authored tiles; formula axis is fixed'))
            continue
        for fmt in c['formats']:
            card = dict(c, formats=[fmt])
            densities = [None] + presets['formats'][fmt].get('concept_text_densities', [])
            for density in densities:
                emitted = []
                for formula in ('PAS', 'BAB', 'FAB', 'HSO', 'contrast'):
                    changes = {'formula': formula}
                    if density:
                        changes['text_density'] = density
                    row = dict(concept=c['id'], format=fmt, axis='formula', formula=formula, text_density=density,
                               checked=1, available=1, accepted=False)
                    try:
                        with contextlib.redirect_stderr(io.StringIO()):
                            slots = concept_slots(presets, card, 1, None, presets['models']['ratios'], changes)
                            items = f.plan_items(presets, slots, 1, 'AIF', False, None)
                            _, blocks = f.lint_items(items, presets, False)
                        if blocks:
                            row['reason'] = 'lint guardrail rejected copy: ' + '; '.join(blocks)
                        else:
                            row['accepted'] = True
                            for item in items:
                                total += 1
                                by_axis['formula']['items'] += 1
                                by_concept[c['id']]['items'] += 1
                                record(conflict_flags(presets, item), concept=c['id'], format=fmt, axis='formula', formula=formula, text_density=density)
                                emitted.append(item)
                    except (SystemExit, f.GuardrailError) as exc:
                        row['reason'] = str(exc)
                    formula_coverage.append(row)
                for a, b in itertools.combinations(emitted, 2):
                    pairs += 1
                    record(attribution_flags(a, b), concept=c['id'], format=fmt, axis='formula', text_density=density)
    profile_coverage = []
    if presets.get('visual_profiles'):
        from explore import plan
        from pathlib import Path
        from prompt_builder import build_concept_prompt
        try:
            explored = plan(24,no_refs=True,presets=presets,out=Path('__audit_missing__'),state=Path('__audit_missing__'))
            for item in explored['items']:
                profile_coverage.append(dict(profile=item['profile_id'],mode='controlled'))
                record(conflict_flags(presets,item),profile=item['profile_id'])
                if item['effective_snapshot']['exploration_profile']['composition_mode']=='layout_ref':
                    candidate = copy.deepcopy(item)
                    candidate.update(composition_mode='layout_ref',refs=[dict(role='layout',id='R000',path='audit-only',sha256='audit-only')])
                    candidate['effective_snapshot'].update(composition_mode='layout_ref',refs=candidate['refs'])
                    candidate['prompt']=build_concept_prompt(presets,candidate['effective_snapshot'])
                    record(conflict_flags(presets,candidate),profile=item['profile_id'],mode='layout_ref')
                    profile_coverage.append(dict(profile=item['profile_id'],mode='layout_ref'))
                total+=1
        except (ValueError,SystemExit) as exc:
            record(['library_validation'],error='visual profiles: '+str(exc))
    from static_format_audit import audit as format_audit
    execution_coverage=format_audit(presets)
    for error in execution_coverage['records']:record(['static_execution'],**error)
    return dict(items=total,pairs=pairs,conflicts=len(records),rules=dict(counts),by_concept=by_concept,by_axis=by_axis,records=records,notes=notes,coverage=coverage,interaction_coverage=interactions,formula_coverage=formula_coverage,profile_coverage=profile_coverage,execution_coverage=execution_coverage)


def print_audit(result):
    print(f"audit: {result['items']} items, {result['pairs']} pairs, {result['conflicts']} conflicts")
    for rule,count in result["rules"].items():
        print(f"rule {rule}: {count}")
    for label,key in (("concept","by_concept"),("axis","by_axis")):
        for name,counts in result[key].items():
            print(f"{label} {name}: {counts['conflicts']}/{counts['items']}")
    for row in result.get("coverage", []):
        print(f"coverage {row['concept']} {row['format']} {row['axis']}: {row['checked']} / {row['available']}; explicit {row['explicit_checked']} / {row['explicit_available']}; repairs {row['repairs_checked']}")
    rows = result.get('formula_coverage', [])
    print(f"formula coverage: {sum(r['checked'] for r in rows)} / {sum(r['available'] for r in rows)}; accepted {sum(r['accepted'] for r in rows)}; refused {sum(not r['accepted'] for r in rows)}")
    for record in result["records"]:
        print("conflict " + str(record))


def transition_changes(presets, c, base, axis, target):
    memo = presets.get('_repair_memo')
    key = (json.dumps(c, sort_keys=True), base.get('format'), axis)
    target_key = (json.dumps({a: base.get(a) for a in ('angle',) + AXES}, sort_keys=True), target)
    group = memo.setdefault(key, {}) if memo is not None else {}
    if target_key in group:
        return copy.deepcopy(group[target_key])
    result = _transition_changes(presets, c, base, axis, target)
    if memo is not None:
        group[target_key] = copy.deepcopy(result)
    return result


def _transition_changes(presets, c, base, axis, target):
    """Find a concrete executable repair, keeping the requested target locked."""
    f = _planner()
    target = canonical_emotion(presets, target) if axis == "emotion" else target
    requested = dict(base, **{axis: target})
    formats = [requested["format"]]
    if axis in ("persona", "emotion") and requested["format"] in f.NO_PERSON_FORMATS:
        formats = [fmt for fmt in c["formats"] if fmt not in f.NO_PERSON_FORMATS]
    elif axis in ("ratio", "style", "scene"):
        formats += [fmt for fmt in c["formats"] if fmt not in formats]
    hooks = [requested["hook"]] if axis == "hook" else list(dict.fromkeys([requested["hook"]] + [_hook(presets,h)["text"] for h in c["hook_ids"]]))
    scenes = [target] if axis == "scene" else list(dict.fromkeys([requested["scene"]] + [sid for sid,s in presets["scenes"].items() if c["angle"] in s["angles"]]))
    for fmt in formats:
        if fmt not in presets["formats"]: continue
        no_person = fmt in f.NO_PERSON_FORMATS
        if axis in ("persona", "emotion") and target is not None and no_person: continue
        people = [None] if no_person else ([target] if axis == "persona" else list(dict.fromkeys([requested["persona"]] + [pid for pid,p in presets["personas"].items() if p.get("dossier") in c["personas"]])))
        emotions = [None] if no_person else ([target] if axis == "emotion" else list(dict.fromkeys([requested["emotion"], c["emotion"]] + list(presets["emotions"]))))
        ratios = [target] if axis == "ratio" else list(dict.fromkeys([requested["ratio"]] + presets["formats"][fmt]["ratios"]))
        styles = [target] if axis == "style" else list(dict.fromkeys([requested["style"], f.default_style(fmt)]))
        for hook,scene in itertools.product(hooks,scenes):
            # Subject and hook-pin constraints prune the large emotion/cast cross product.
            h = f.bank_hook(presets,hook) or {}
            subject = presets.get("hook_meta", {}).get(h.get("id"), {}).get("subject", "general")
            s = presets["scenes"].get(scene,{})
            if subject != "general" and s.get("subject") != subject: continue
            pin = c.get("hook_scenes", {}).get(h.get("id"))
            if pin and pin != scene: continue
            for person,emotion,ratio,style in itertools.product(people,emotions,ratios,styles):
                v = dict(requested,format=fmt,hook=hook,scene=scene,persona=person,emotion=emotion,ratio=ratio,style=style)
                if v.get(axis) != target or _valid(presets,v,c.get("awareness"),c.get("personas"),c): continue
                changes = {a:(f.bank_hook(presets,v[a])["id"] if a == "hook" else v[a]) for a in AXES if base[a] != v[a]}
                # Exact explicit execution including pinned-scene restrictions must succeed.
                try:
                    with contextlib.redirect_stderr(io.StringIO()):
                        _slots(presets,c,{a:base[a] for a in ("angle",)+AXES},1,None,[ratio],{a:str(x) if x is not None else "none" for a,x in changes.items()})
                except (SystemExit, KeyError): continue
                return changes
    return None


def print_transitions(presets):
    f = _planner()
    for c in load_concepts(presets):
        with contextlib.redirect_stderr(io.StringIO()):
            slot = concept_slots(presets,c,1,None,["1:1","9:16","4:5"],{})[0]
        base = slot[2]["effective_snapshot"]
        for axis in AXES:
            with contextlib.redirect_stderr(io.StringIO()):
                try:
                    slots = concept_slots(presets,c,len(set(_candidates(presets,c,base,axis,["1:1","9:16","4:5"]))),axis,["1:1","9:16","4:5"],{})
                    available = [s[2]["effective_snapshot"][axis] for s in slots if s[2]["effective_snapshot"][axis] != base[axis]]
                except SystemExit:
                    available = []
            display = [(f.bank_hook(presets,x) or {}).get("id",x) if axis == "hook" else x for x in available]
            print(f"transition {c['id']} {axis}: one-axis {display or 'unavailable'}")
            for target in dict.fromkeys(_candidates(presets,c,base,axis,["1:1","9:16","4:5"])):
                if target == base[axis] or target in available:
                    continue
                changes = transition_changes(presets,c,base,axis,target)
                label = (f.bank_hook(presets,target) or {}).get("id",target) if axis == "hook" else target
                args = [f"{a}={value if value is not None else 'none'}" for a,value in (changes or {}).items()]
                instruction = " ".join("--change " + ("'" + arg.replace("'", "''") + "'" if any(ch.isspace() for ch in arg) else arg) for arg in args)
                if changes:
                    spare_axis = next(a for a in AXES if a not in changes and (a not in ("persona", "emotion") or base["persona"] is not None))
                    instruction = f"--vary {spare_axis} --n 1 " + instruction
                print(f"  {axis}={label}: {instruction or 'no compatible --change set within this concept'}")


GRID_FRAMEWORKS = {'routine_challenge', 'facts_collection', 'test_grid', 'decision_map', 'myths_facts', 'metaphor'}


def grid_recipe(presets, gid):
    return next(g for g in presets.get('grids', {}).get('grids', []) if g.get('id') == gid)


def validate_grids(presets):
    errors, seen = [], set()
    hooks = {h['id']: h for h in presets['hooks']}
    for g in presets.get('grids', {}).get('grids', []):
        gid = g.get('id')
        def error(message): errors.append(f'{gid}: {message}')
        if not gid or gid in seen: error('missing or duplicate grid id')
        seen.add(gid)
        if g.get('framework') not in GRID_FRAMEWORKS: error('unknown framework')
        if g.get('status') not in ('approved', 'draft'): error('invalid status')
        h = hooks.get(g.get('hook_id'))
        if not h or not h.get('use', True) or h['angle'] != g.get('angle') or g.get('awareness') not in h.get('awareness', ['PA']): error('incompatible bank hook')
        if h and h.get('allowed_formats') and 'info_grid' not in h['allowed_formats']: error('hook excludes info_grid')
        if g.get('cta') not in AUTHORED_CTAS: error('unknown CTA')
        if not isinstance(g.get('look'), dict) or not all(g['look'].get(k) for k in ('background', 'tile_style', 'palette', 'lighting', 'final_tile')): error('missing look fields')
        tiles = g.get('tiles')
        if not isinstance(tiles, list) or not 4 <= len(tiles) <= 6:
            error('tile count must be 4..6'); continue
        for i, t in enumerate(tiles):
            title = t.get('title')
            if not isinstance(title, str) or not title.strip() or len(title.split()) > 4: error(f'tile {i+1} title must have 1..4 words')
            lines = t.get('lines')
            if not isinstance(lines, list) or not 1 <= len(lines) <= 3 or any(not isinstance(s, str) or not s.strip() or len(s.split()) > 9 for s in lines): error(f'tile {i+1} needs 1..3 lines of 1..9 words')
            if type(t.get('dominant')) is not bool or t['dominant'] != (i == len(tiles)-1): error('only the last tile must be dominant')
            if not all(isinstance(t.get(k), str) and t[k].strip() for k in ('icon', 'visual')): error('missing staging visual/icon')
        props = g.get('prop_text', [])
        if not isinstance(props, list) or any(not isinstance(s, str) or not s.strip() or len(s.split()) > 6 for s in props): error('prop_text must be a list of 1..6-word strings')
        elif props:
            # Prop text is visible on the image, so it passes the same brand/claim/number guardrails as copy.
            from prompt_builder import check_guardrails
            flags = check_guardrails({'sub': ' / '.join(props)}, '', presets['guardrails'], [], True)
            if flags: error('prop_text blocked: ' + ', '.join(flags))
        if type(g.get('prop_numbers', False)) is not bool: error('prop_numbers must be boolean')
        final = ' '.join(tiles[-1].get('lines', []))
        if not re.search(r'removal requests?.*(?:for you|sent)|request removal for you|re-?check(?:ed)? every 30 days', final, re.I): error('last tile must name the product mechanism')
    ids = collections.Counter(c.get('id') for c in load_concepts(presets))
    for c in load_concepts(presets):
        if not c.get('grid'): continue
        if ids[c.get('id')] > 1: errors.append(f"{c['id']}: duplicate concept id")
        if c['grid'] not in seen: errors.append(f"{c['id']}: unknown grid"); continue
        g = grid_recipe(presets, c['grid'])
        if c.get('formats') != ['info_grid'] or c.get('hook_ids') != [g['hook_id']] or any(c.get(k) != g.get(k) for k in ('status', 'awareness', 'angle', 'personas', 'dossier_angle')): errors.append(f"{c['id']}: concept must match grid recipe")
    return errors


def grid_values_error(presets, c, values):
    g = grid_recipe(presets, c['grid'])
    if values.get('format') != 'info_grid' or values.get('ratio') not in ('9:16', '4:5'): return 'info_grid requires 9:16 or 4:5'
    if values.get('model') not in ('grid', 'alt', 'default', 'chatgpt'): return 'unknown grid model profile'
    if values.get('hook') != _hook(presets, g['hook_id'])['text']: return 'grid hook is fixed by authored recipe'
    if any(values.get(a) is not None for a in ('persona', 'emotion', 'scene', 'formula', 'text_density', 'text_side', 'framing', 'vibe')): return 'info_grid supports ratio and model only; staging/copy axes are fixed'
    return None


def grid_snapshot(presets, c, values, source):
    from production import controls
    prod = controls(presets)
    parent = (presets.get('_like_parent') or {}).get('effective_snapshot') or {}
    if (parent.get('grid_recipe') and parent.get('grid') == c['grid']
            and prod['prompt_rev'] == parent.get('prompt_rev', 1)
            and not presets.get('_disclosure_explicit')):
        frozen = copy.deepcopy(parent)
        frozen.update({a: values[a] for a in PLANNING_AXES if a in values})
        frozen.update(prod)
        return frozen
    g = copy.deepcopy(grid_recipe(presets, c['grid']))
    v = axis_defaults(copy.deepcopy(values), presets)
    v.update(controls(presets))
    if v['disclosure'] == 'allow':
        for tile in g['tiles']:
            tile['lines'].extend(tile.get('disclosure_lines', []))
    v.update(grid=c['grid'], grid_recipe=g, medium='illustration', scene_source=source, emotion_source=None, hook_id=g['hook_id'], awareness=g['awareness'])
    v['copy'] = dict(hook=_hook(presets, g['hook_id'])['text'], cta=g['cta'], awareness=g['awareness'], tiles=[{k:t[k] for k in ('title', 'lines', 'dominant')} for t in g['tiles']])
    return v


def grid_slots(presets, c, base, n, vary, ratios, change, parent=None):
    from prompt_builder import build_concept_prompt
    if n < 1: raise SystemExit('--n must be at least 1')
    if (vary and vary not in ('ratio', 'model')) or set(change)-{'ratio', 'model', 'brand'}: raise SystemExit('info_grid supports --vary ratio/model and --change ratio/model only; persona/scene/text_side/framing/formula are fixed')
    if 'brand' in change and change['brand'] != base.get('brand', 'off'): raise SystemExit('info_grid brand palette is fixed')
    if vary in change: raise SystemExit('cannot override the varied axis')
    values = dict(base, **change)
    reason = grid_values_error(presets, c, values)
    if reason: raise SystemExit(reason)
    baseline = grid_snapshot(presets, c, values, 'concept')
    candidates = _candidates(presets, c, values, vary, ratios) if vary else [None]
    slots, seen = [], set()
    for target in candidates:
        current = dict(values)
        if vary: current[vary] = target
        reason = grid_values_error(presets, c, current)
        if reason: continue
        snap = grid_snapshot(presets, c, current, 'concept')
        key = (build_concept_prompt(presets, snap), snap['model'])
        if key in seen: continue
        seen.add(key)
        changed = snapshot_diff(baseline, snap)
        extras = dict(effective_snapshot=snap, concept_ref=c['id'], formula=None, formula_status=None, parent_id=parent.get('id') if parent else None, changed=changed, locked=[a for a in PLANNING_AXES if a not in changed], vary=vary if changed else None, kind='variation' if changed else 'base')
        slots.append((tuple(snap[a] for a in ('angle','format','persona','style','hook')), snap['ratio'], extras))
        if len(slots) == n: break
    if not slots: raise SystemExit('No compatible grid variation')
    return slots


def grid_semantic_flags(presets, item):
    from prompt_builder import build_grid_prompt
    cp = item.get('copy', {})
    snap = item.get('effective_snapshot') or {}
    if not snap.get('grid_recipe'): return ['effective_snapshot_truth']
    texts = [cp.get('hook', '')] + [s for t in cp.get('tiles', []) for s in [t['title'], *t['lines']]] + [cp.get('cta', '')]
    quoted = re.findall(r'"([^"\n]*)"', item['prompt'])
    # All overlay strings must appear exactly once; staging is authored separately.
    hits = [] if all(quoted.count(s) == 1 for s in texts) else ['instruction_without_string']
    card = next((c for c in load_concepts(presets) if c.get('id') == item.get('concept_ref')), None)
    expected_grid = grid_recipe(presets, card['grid']) if card else None
    allowed_grids = [expected_grid]
    if expected_grid and (snap.get('prompt_rev', 1) == 1 or snap.get('disclosure') == 'allow'):
        legacy = copy.deepcopy(expected_grid)
        for tile in legacy['tiles']:
            tile['lines'].extend(tile.pop('disclosure_lines', []))
        allowed_grids.append(legacy)
        restored = copy.deepcopy(expected_grid)
        for tile in restored['tiles']:
            tile['lines'].extend(tile.get('disclosure_lines', []))
        allowed_grids.append(restored)
    if not card or snap.get('grid_recipe') not in allowed_grids: hits.append('effective_snapshot_truth')
    if cp != snap.get('copy') or item['prompt'] != build_grid_prompt(presets, snap): hits.append('effective_snapshot_truth')
    profile = presets['models'].get(snap.get('model'), {})
    params = item.get('params')
    allowed_params = (profile.get('params'), dict(profile.get('params', {}), aspect_ratio=item.get('ratio')))
    if item.get('model') != profile.get('model') or params not in allowed_params or item.get('est_credits') != profile.get('cost_credits'): hits.append('effective_snapshot_truth')
    from lint import FREE_RE
    if any(FREE_RE.search(s) for s in texts[:-1]): hits.append('free_outside_cta')
    return hits
