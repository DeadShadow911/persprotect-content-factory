# -*- coding: utf-8 -*-
"""PersProtect Static Creative Factory — CLI.

plan | show | ingest | gallery | csv | verdicts | presets   (see README.md / BRIEF.md)
Planner side lives here; ingest/gallery/csv/verdicts live in outputs.py; shared helpers in core.py.
"""
from __future__ import annotations
from production import request_key

import argparse
import copy
import hashlib
import json
import math
import re
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from core import (EXIT_ARGS, EXIT_GUARDRAIL, EXIT_RESULTS, _batch, load_registry, next_batch_id, now_iso, unattended,  # noqa: E402
                  signal_from_stats, state_lock, validate_batch, write_json)
from credits import cmd_credits  # noqa: E402
from export import cmd_export  # noqa: E402
from jobs import cmd_jobs, cmd_results, cmd_status  # noqa: E402
from outputs import cmd_csv, cmd_gallery, cmd_ingest, cmd_verdicts  # noqa: E402
from textcheck import cmd_textcheck, issue_summary  # noqa: E402
from prompt_builder import (PREFIX_RE, GuardrailError, allowed_number_sources, build_prompt, check_guardrails,  # noqa: E402
                            load_presets, make_copy, ratio_token)
from lint import STORY_RE, STORY_TYPES  # noqa: E402

NO_PERSON_FORMATS = {"meme_text", "casting_card", "before_after", "alert_card", "chat_screenshot", "info_grid", "editorial_contact_card"}
PHOTO_STYLES = ["iphone_ugc", "editorial", "dark_dramatic"]
PORTRAIT_STYLES = {"iphone_ugc", "editorial"}   # describe a photographed person; incompatible with no-person formats
PLANNER_VERSION = "2026-10-03.11"


class Parser(argparse.ArgumentParser):
    """argparse errors exit with the project's EXIT_ARGS (3), not argparse's 2 (2 = guardrail)."""

    def error(self, message):
        self.print_usage(sys.stderr)
        print(f"{self.prog}: {message}", file=sys.stderr)
        sys.exit(EXIT_ARGS)


# ---------------- preset lookups ----------------

TIERS = {"winner": 0, "proven": 1, "promising": 2, "season": 3, "test": 4, "plan": 4, "draft": 4, "signal": 4, "dossier": 5, "low_data": 6, "loser": 7}


def in_season(h, today=None):
    """True when the hook has a season window (MM-DD, may wrap the year) and today falls inside it."""
    s = h.get("season")
    if not s:
        return False
    today = (today or now_iso()[:10])[5:]
    a, b = s.get("from", "01-01"), s.get("to", "12-31")
    return a <= today <= b if a <= b else (today >= a or today <= b)


def hook_tier(h, today=None):
    """Queue tier: proven results first (winner, proven, promising), then in-season untested, then the rest."""
    sig = h.get("signal") or "dossier"
    tier = TIERS.get(sig, 5)
    if tier >= 4 and in_season(h, today):
        tier = 3
    return tier


def rank_hooks(hooks, today=None):
    """Stable order: tier, then purchases desc, then CPA asc, then the bank order."""
    def key(ih):
        i, h = ih
        st = h.get("stats") or {}
        return (hook_tier(h, today), -(st.get("purchases") or 0), st.get("cpa") if st.get("cpa") is not None else 10**6, i)
    return [h for _, h in sorted(enumerate(hooks), key=key)]


def explore_sequence(hooks, every=3):
    """Proven hooks first, with every `every`-th slot given to the next untested one, so a spread keeps learning without
    forgetting what sold. Deterministic; a pool without proven hooks is just the ranked order."""
    proven = [h for h in hooks if hook_tier(h) <= 2]
    rest = [h for h in hooks if hook_tier(h) > 2]
    out = []
    while proven or rest:
        if rest and (not proven or (len(out) + 1) % max(2, every) == 0):
            out.append(rest.pop(0))
        else:
            out.append(proven.pop(0))
    return out


def _hooks_for(presets, angle_id, include_losers, awareness=None):
    out = [h for h in presets["hooks"] if h["angle"] == angle_id and h.get('status') != 'draft' and (h.get("use", True) or include_losers)]
    if awareness:
        out = [h for h in out if awareness in (h.get("awareness") or ["PA"])]
    return rank_hooks(out)


def bank_hook(presets, hook_text):
    """The hook bank entry for a text, matched case- and whitespace-insensitively (an operator's 'do you still…  ' is the same hook)."""
    key = " ".join((hook_text or "").split()).casefold()
    hooks = presets['hooks']
    cache = presets.get('_hook_lookup')
    if cache is None or cache[0] is not hooks or cache[1] != len(hooks):
        lookup = {}
        for hook in hooks:
            lookup.setdefault(' '.join(hook['text'].split()).casefold(), hook)
        cache = presets['_hook_lookup'] = (hooks, len(hooks), lookup)
    found = cache[2].get(key)
    if found is not None and ' '.join(found['text'].split()).casefold() == key:
        return found
    # Mutable test libraries may replace text after loading. Rebuild on a miss;
    # an ordinary unknown text is negatively cached for the remaining load.
    if key not in cache[2] or found is not None:
        lookup = {}
        for hook in hooks:
            lookup.setdefault(' '.join(hook['text'].split()).casefold(), hook)
        lookup.setdefault(key, None)
        presets['_hook_lookup'] = (hooks, len(hooks), lookup)
        return lookup[key]
    return None


def hook_awareness(presets, hook_text, wanted=None):
    """The awareness level a hook is written for (dossier tag); `wanted` picks one of several, legacy hooks default to PA.
    An ad-hoc --hook takes the requested level; a bank hook written for another level is an error, never a silent swap."""
    h = bank_hook(presets, hook_text)
    if h is None:
        return wanted or "PA"
    levels = h.get("awareness") or ["PA"]
    if wanted and wanted not in levels:
        raise SystemExit(f"Hook '{hook_text[:50]}' is written for {'/'.join(levels)}, not {wanted}; drop --awareness or pick another hook.")
    return wanted if wanted in levels else levels[0]


def check_static_planning(presets, override):
    if unattended() and (override or presets["models"].get("static_default")) == "chatgpt":
        raise SystemExit("ChatGPT planning refused with FACTORY_UNATTENDED=1; human quota decision required; pass explicit --model default/alt/grid for Higgsfield")


def _model_for(presets, style, override):
    models = presets["models"]
    key = override or models.get("static_default") or ("alt" if style.get("default_model") == "gpt_image_2_5" else "default")
    m = models[key]
    return m["model"], dict(m["params"]), m["cost_credits"]


def default_style(fmt_id):
    if fmt_id in ("alert_card", "chat_screenshot"):
        return "screenshot_ui"
    if fmt_id in ("before_after", "casting_card", "meme_text", "info_grid"):
        return "flat_illustration"
    return "iphone_ugc"


def pick_hook(presets, angle_id, fmt_id, k, include_losers, awareness=None):
    """Hook for (angle, format): prefer the format's hook_types; a casting hook only inside casting_card; optional awareness filter."""
    hooks = _hooks_for(presets, angle_id, include_losers, awareness)
    types = presets["formats"][fmt_id].get("hook_types", [])
    allowed = lambda h: not h.get("allowed_formats") or fmt_id in h["allowed_formats"]   # a recipe pins the formats its evidence came from
    fit = [h for h in hooks if h["type"] in types and allowed(h)]
    pool = fit or [h for h in hooks if h["type"] != "casting" and allowed(h)] or [h for h in hooks if allowed(h)]
    if not pool:
        return None
    seq = explore_sequence(pool, presets.get("criteria", {}).get("explore_every", 3))
    return seq[k % len(seq)]["text"]


def persona_matches(presets, hook_text, persona_id):
    """True when the hook carries no persona tags or the persona's dossier tag is among them."""
    h = bank_hook(presets, hook_text) or {}
    tags = set(h.get("personas") or [])
    persona = presets["personas"].get(persona_id, {})
    return (not persona.get("casting_hook_only") or h.get("casting_hook") is True) and (not tags or
            persona.get("dossier", persona.get("dossier_hypothesis")) in tags)


def persona_for_hook(presets, hook_text, personas, i):
    """A persona that matches the hook's dossier persona tags (P1..P4); falls back to round-robin over all buyer personas."""
    h = bank_hook(presets, hook_text) or {}
    tags = set(h.get("personas") or [])
    personas = [p for p in personas if not presets["personas"][p].get("casting_hook_only") or h.get("casting_hook") is True]
    pool = [p for p in personas if presets["personas"][p].get("dossier") in tags] if tags else []
    if not pool:
        pool = [p for p in personas if presets["personas"][p].get("dossier")] or personas   # buyers only; the dating persona has no dossier tag
    return pool[i % len(pool)]


def compatible_ratios(fmt, requested):
    """Requested ratios that the format allows; empty list when none fit."""
    return [r for r in requested if r in fmt.get("ratios", [])]


def next_concept_number(out: Path, registry: dict, prefix: str, state=None) -> int:
    from core import next_creative_number
    try:
        return next_creative_number(out, registry, prefix, state)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc


# ---------------- plan ----------------

def slots_for(presets, combos, ratios, strict_ratios):
    """(combo, ratio) pairs: every combo with every compatible requested ratio, ordered first-ratio-of-each-combo first."""
    fits = []
    for combo in combos:
        fmt = presets["formats"][combo[1]]
        fit = compatible_ratios(fmt, ratios)
        if not fit:
            if strict_ratios:
                raise SystemExit(f"Format {combo[1]} allows ratios {', '.join(fmt['ratios'])}; requested {', '.join(ratios)}.")
            continue
        fits.append((combo, fit))
    width = max((len(f) for _, f in fits), default=0)
    # rotate the ratio order per combo so a spread mixes placements (1:1 / 9:16 / 4:5) instead of giving everyone the first ratio
    rotated = [(c, f[i % len(f):] + f[:i % len(f)]) for i, (c, f) in enumerate(fits)]
    return [(c, f[j]) for j in range(width) for c, f in rotated if j < len(f)]


def plan_items(presets, slots, start_no, prefix, allow_risky, model_override, awareness=None):
    """slots: list of ((angle_id, format_id, persona_id|None, style_id, hook_text), ratio). Deterministic, unique ids;
    a repeated (combo, ratio) slot is a re-roll of the same prompt and gets the next v-number."""
    if slots and all(len(slot) > 2 and "effective_snapshot" in slot[2] for slot in slots):
        from concepts import plan_snapshot_items
        return plan_snapshot_items(presets, slots, start_no, prefix, allow_risky, model_override)
    from production import controls
    production = controls(presets)
    items, concept_ids, used_ids, built, seen_slots = [], {}, set(), {}, set()
    next_no = start_no
    for slot in slots:
        combo, ratio = slot[:2]
        extras = slot[2] if len(slot) > 2 else {}
        angle_id, fmt_id, persona_id, style_id, hook_text = combo
        angle, fmt = presets["angles"][angle_id], presets["formats"][fmt_id]
        persona = presets["personas"].get(persona_id) if persona_id else None
        from refs import persona_refs
        production = controls(presets)
        production['refs'] = persona_refs(presets, persona_id, production['refs'])
        style = presets["styles"][style_id]
        key = (angle_id, fmt_id, hook_text)
        if key not in concept_ids:
            concept_ids[key] = f"{prefix}_{next_no:03d}"
            next_no += 1
        concept = concept_ids[key]
        slot_key = (combo, ratio, extras.get("scene"), extras.get("emotion"), extras.get("scene_override"))
        same_prompt = slot_key in seen_slots
        seen_slots.add(slot_key)
        if combo not in built:
            level = hook_awareness(presets, hook_text, awareness)
            meta = bank_hook(presets, hook_text) or {}
            recipe = meta.get("recipe") or {}
            labels = list(fmt.get("fixed_labels", []))
            if production["disclosure"] == "allow":
                labels += fmt.get("disclosure_fixed_labels", [])
            if meta.get("attribution"):
                labels.append(f"Source: {meta['attribution']}")   # dossier 12: a statistic names its source in the ad
            if (meta.get("type") in STORY_TYPES or (not meta and STORY_RE.search(hook_text))) and production["disclosure"] == "allow" and "Dramatization" not in labels:
                labels.append("Dramatization")   # dossier 6/15: a first-person story is labelled, whatever format carries it
            copy = make_copy(angle, hook_text, persona, fmt.get("text_slots", ["hook", "sub", "cta"]),
                             fmt.get("story_style", "paragraph"), labels, level, sub_override=recipe.get("sub"))
            # numbers are whitelisted only from bank hooks and preset lines: an ad-hoc --hook cannot smuggle a rating or a count
            allowed = allowed_number_sources(angle, persona) + ([meta["attribution"]] if meta.get("attribution") else [])
            flags = check_guardrails(copy, hook_text if meta else "", presets["guardrails"], allowed, allow_risky)
            for src in (fmt, meta):
                if src.get("meta_risk") and src["meta_risk"] not in flags:
                    flags.append(src["meta_risk"])
            if persona_id and not persona_matches(presets, hook_text, persona_id):
                flags.append("persona:mismatch")
            built[combo] = (copy, flags)
        copy, flags = built[combo]
        model, params, cost = _model_for(presets, style, model_override)
        v = 1
        while f"{concept}_v{v}_{ratio_token(ratio)}" in used_ids:
            v += 1
        item_id = f"{concept}_v{v}_{ratio_token(ratio)}"
        used_ids.add(item_id)
        recipe = (bank_hook(presets, hook_text) or {}).get("recipe") or {}
        scene = presets.get("scenes", {}).get(extras.get("scene"))
        if recipe.get("scene") and not extras.get("scene_override", bool(scene)):
            scene = None
        emotion = presets.get("emotions", {}).get(extras.get("emotion"))
        items.append({
            **production, "index": len(items), "id": item_id, "concept": concept,
            "angle": angle_id, "format": fmt_id, "persona": persona_id, "style": style_id,
            "hook": hook_text, "copy": copy, "awareness": copy.get("awareness", "PA"), "ratio": ratio, "model": model, "params": params,
            "prompt": build_prompt(angle, fmt, persona, style, hook_text, ratio, copy, presets["guardrails"], recipe, scene=scene, emotion=emotion, prompt_rev=production["prompt_rev"], refs=production["refs"], disclosure=production['disclosure']),
            "hook_id": (bank_hook(presets, hook_text) or {}).get("id"), "signal": (bank_hook(presets, hook_text) or {}).get("signal"),
            "risk_flags": list(flags), "est_credits": cost, "reroll": v > 1, "same_prompt": same_prompt,   # legacy contract: reroll = next v of the same concept
            "kind": "reroll" if same_prompt else ("variation" if v > 1 else "base"),
            **{k: extras.get(k) for k in ("concept_ref", "formula", "scene", "emotion", "parent_id", "changed", "locked", "vary")},
            **({"scene_override": extras.get("scene_override", bool(scene))} if extras else {}),
        })
        from concepts import parent_snapshot
        from copy import deepcopy
        snapshot = parent_snapshot(presets, items[-1])
        snapshot.update(deepcopy(production))
        snapshot['ordinary_prompt_inputs'] = {k: deepcopy(value) for k, value in (
            ('angle', angle), ('fmt', fmt), ('persona', persona), ('style', style),
            ('hook', hook_text), ('ratio', ratio), ('copy', items[-1]['copy']),
            ('guardrails', presets['guardrails']), ('recipe', recipe), ('scene', scene), ('emotion', emotion))}
        items[-1]['effective_snapshot'] = snapshot
    from refs import HIGGSFIELD_REFUSAL
    if any(it.get("refs") and it["model"] != "chatgpt_imagegen" for it in items):
        raise SystemExit(HIGGSFIELD_REFUSAL)
    return items


def spread_combos(presets, n, include_losers, ratios, angle_filter=None, format_filter=None, awareness=None):
    """Round-robin over angles × formats × personas with hooks matched to the format. Deterministic, no exact duplicates.
    Formats that cannot render any requested ratio are skipped (an explicit --format that cannot is an error)."""
    angles = [angle_filter] if angle_filter else list(presets["angles"])
    formats = [f for f in ([format_filter] if format_filter else [f for f in presets["formats"] if not presets["formats"][f].get("opt_in")]) if compatible_ratios(presets["formats"][f], ratios)]
    if not formats:
        raise SystemExit(f"No format can render ratios {', '.join(ratios)}" + (f" (format {format_filter} allows {', '.join(presets['formats'][format_filter]['ratios'])})." if format_filter else "."))
    personas = list(presets["personas"])
    combos, seen, i, pair_k = [], set(), 0, {}
    while len(combos) < n and i < n * 20:
        a = angles[i % len(angles)]
        f = formats[(i // len(angles) + i % len(angles)) % len(formats)]   # a single-angle spread walks every format, not every second one
        if f == "casting_card" and not any(h["type"] == "casting" for h in _hooks_for(presets, a, include_losers, awareness)):
            f = "before_after" if (not format_filter and "before_after" in formats) else f
        k = pair_k.get((a, f), 0)   # the k-th hook for THIS angle x format: every pair starts at the top of its queue
        pair_k[(a, f)] = k + 1
        h = pick_hook(presets, a, f, k, include_losers, awareness)
        if h:
            p = None if f in NO_PERSON_FORMATS else persona_for_hook(presets, h, personas, i)
            s = default_style(f) if f in NO_PERSON_FORMATS else format_styles(presets, f)[i % len(format_styles(presets, f))]
            combo = (a, f, p, s, h)
            if combo not in seen:
                seen.add(combo)
                combos.append(combo)
        i += 1
    return combos


def vary_combo(presets, combo, k):
    """k-th variation of a combo for re-rolls: person formats rotate persona and photo style, no-person formats rotate the
    render style, so a repeated slot still yields a different prompt (the same concept, next v-number)."""
    if k == 0:
        return combo
    angle_id, fmt_id, persona_id, style_id, hook_text = combo
    if fmt_id in NO_PERSON_FORMATS:
        # only render looks that make sense without a person: UI / typographic / low-key — never a portrait style
        looks = [default_style(fmt_id)] + [s for s in ("dark_dramatic", "flat_illustration", "screenshot_ui") if s != default_style(fmt_id)]
        return (angle_id, fmt_id, None, looks[k % len(looks)], hook_text)
    personas = [p for p in presets["personas"] if presets["personas"][p].get("dossier") and persona_matches(presets, hook_text, p)] or list(presets["personas"])
    styles = format_styles(presets, fmt_id)
    base_p = personas.index(persona_id) if persona_id in personas else 0
    base_s = styles.index(style_id) if style_id in styles else 0
    return (angle_id, fmt_id, personas[(base_p + k) % len(personas)], styles[(base_s + k) % len(styles)], hook_text)


def format_styles(presets, fmt_id):
    """Photo styles a person format may use (presets/formats.json → styles); default: every photo style."""
    allowed = presets["formats"][fmt_id].get("styles") or PHOTO_STYLES
    return [s for s in allowed if s in presets["styles"]] or PHOTO_STYLES


def fill_slots(presets, slots, n, variants):
    """Spread contract: exactly n items. Each (combo, ratio) slot is repeated `variants` times; when the unique slots run out,
    the remainder cycles over them again as re-rolls with a varied persona/style. Returns (slots, unique_count)."""
    if not slots:
        return [], 0
    base = [s for s in slots for _ in range(variants)]
    out = []
    for i in range(n):
        combo, ratio = base[i % len(base)]
        out.append((vary_combo(presets, combo, i // len(base)), ratio))
    return out, len(slots)


def lint_items(items, presets, allow_risky):
    """Dossier compliance gate (factory/lint.py). Blocks become risk flags with --allow-risky; warnings always become risk flags."""
    try:
        from lint import lint_item
    except ImportError:
        return items, []
    blocks = []
    hooks = {h["text"]: h for h in presets["hooks"]}
    for it in items:
        from lint import quiz_strings
        findings = lint_item(it["copy"], hooks.get(it["hook"]), presets["guardrails"], quiz_strings(it))
        for field in ("explain", "bullets"):
            for line in it["copy"].get(field, []):
                findings.extend(lint_item({"sub": line}, {}, presets["guardrails"]))
        for f in findings:
            tag = f"lint:{f['rule']}"
            if tag not in it["risk_flags"]:
                it["risk_flags"].append(tag)
            if f["level"] == "block" and not allow_risky:
                blocks.append(f"{it['id']}: {f['rule']} - {str(f.get('text', ''))[:60]}")
    return items, blocks


def presets_fingerprint() -> str:
    """sha256 over presets/*.json + prompt_builder.py + factory.py: which rules produced a batch."""
    h = hashlib.sha256()
    for path in sorted((HERE / "presets").glob("*.json")) + [HERE / "prompt_builder.py", HERE / "factory.py"]:
        h.update(path.name.encode()); h.update(path.read_bytes())
    return h.hexdigest()[:12]


def parse_ratios(text, presets):
    ratios = []
    for r in (x.strip() for x in text.split(",")):
        if r and r not in ratios:
            ratios.append(r)
    bad = [r for r in ratios if r not in presets["models"]["ratios"]]
    if not ratios or bad:
        raise SystemExit(f"--ratios must list one or more of {', '.join(presets['models']['ratios'])}; got '{text}'.")
    return ratios


def cmd_plan(a):
    if getattr(a,'vary_person',None):
        from lessons_static import cmd
        return cmd(a)
    if getattr(a, 'explore', False):
        from explore import cmd_explore
        return cmd_explore(a)
    presets = load_presets()
    out, state = Path(a.out), Path(a.state)
    notice = None
    try:
        from production import cli_controls
        parent = find_parent(out, a.from_id) if getattr(a, "cmd", None) == "iterate" else None
        presets = cli_controls(a, presets, parent)
        check_static_planning(presets, a.model)
        concept_plan = any(getattr(a, name, None) for name in ("concept", "concepts", "from_file"))
        if concept_plan:
            incompatible = [name for name in ("spread", "hook", "hook_id", "angle", "format", "persona", "style", "awareness") if getattr(a, name, None)]
            if incompatible:
                raise SystemExit("Concept planning is incompatible with " + ", ".join("--" + x.replace("_", "-") for x in incompatible) + "; use --change axis=value.")
            if a.variants != 1:
                raise SystemExit("Concept planning requires --variants 1; use --vary for distinct prompts.")
        if a.n < 1 or a.variants < 1:
            raise SystemExit("--n and --variants must be at least 1.")
        if not PREFIX_RE.match(a.prefix):
            raise SystemExit("--prefix must be 2-8 uppercase letters or digits starting with a letter, e.g. AIF.")
        ratios = parse_ratios(a.ratios, presets)
        for name, val, table in (("angle", a.angle, "angles"), ("format", a.format, "formats"), ("persona", a.persona, "personas"), ("style", a.style, "styles")):
            if val and val not in presets[table]:
                raise SystemExit(f"Unknown --{name} '{val}'; choose one of {', '.join(presets[table])}.")
        if getattr(a, "hook_id", None):
            lib = next((h for h in presets["hooks"] if h.get("id") == a.hook_id), None)
            if not lib:
                raise SystemExit(f"Unknown --hook-id {a.hook_id}; see `python factory/factory.py hooks rank`.")
            a.hook = lib["text"]
        if a.hook:
            lib = bank_hook(presets, a.hook)
            if lib:
                a.hook = lib["text"]   # snap to the bank spelling so level, persona tags and attribution apply
            elif unattended():
                raise SystemExit("Unattended run (FACTORY_UNATTENDED): only hooks from presets/hooks.json can be planned; an ad-hoc --hook needs a human.")
            if lib and lib.get('status') == 'draft':
                raise SystemExit('Draft hook requires human approval before plan, including --include-losers.')
            if lib and not lib.get("use", True) and not a.include_losers:
                raise SystemExit("This hook is a known loser (use: false); pass --include-losers to plan it anyway.")
        if a.format == "info_grid":
            raise SystemExit("info_grid is opt-in via --concept C17/C18; use pack --concept C17 --size 1")
        if a.style and a.style in PORTRAIT_STYLES and (a.format in NO_PERSON_FORMATS or (a.spread and not a.format)):
            raise SystemExit(f"Style {a.style} describes a photographed person; use it only with person formats "
                             f"({', '.join(sorted(set(presets['formats']) - NO_PERSON_FORMATS))}).")
        if a.style in ("flash_lit", "cinematic", "vintage_film", "studio") and a.format not in ("character_text", "ugc_selfie"):
            raise SystemExit("Lesson photo styles are allowed only with --format character_text or ugc_selfie.")
        if a.style and a.format and a.format not in NO_PERSON_FORMATS and a.style in PHOTO_STYLES and a.style not in format_styles(presets, a.format):
            raise SystemExit(f"Format {a.format} allows styles {', '.join(format_styles(presets, a.format))}, not {a.style}.")
        if concept_plan or getattr(a, "cmd", None) == "iterate":
            from concepts import concept_slots, iteration_slots, load_concepts, parse_changes, validate_concepts
            change = parse_changes(a.change)
            if concept_plan:
                errors = validate_concepts(presets)
                if errors:
                    raise SystemExit("Invalid concept library: " + "; ".join(errors))
                slots, row_spans = [], []
                for request in concept_requests(a, presets, change, ratios):
                    card = next((c for c in load_concepts(presets) if c["id"] == request["concept"]), None)
                    if card is None:
                        raise SystemExit(f"Unknown concept {request['concept']}")
                    lo = len(slots)
                    slots.extend(concept_slots(presets, card, request["n"], request["vary"], request["ratios"], request["change"]))
                    row_spans.append((request["label"], request["base"], lo, len(slots)))
            else:
                parent = find_parent(out, a.from_id)
                a.prefix = parent["id"].split("_", 1)[0]
                slots = iteration_slots(presets, parent, a.n, a.vary, ratios, change)
                a.awareness = parent.get("awareness", "PA")
        elif getattr(a, "vary", None) or getattr(a, "change", None):
            raise SystemExit("--vary and --change require --concept or iterate.")
        elif a.spread:
            combos = spread_combos(presets, a.n, a.include_losers, ratios, a.angle, a.format, a.awareness)
            if a.persona or a.style or a.hook:
                people = list(presets["personas"])
                combos = list(dict.fromkeys((x[0], x[1], a.persona or (persona_for_hook(presets, a.hook, people, k) if a.hook and x[2] else x[2]),
                                             a.style or x[3], a.hook or x[4]) for k, x in enumerate(combos)))
            slots, unique = fill_slots(presets, slots_for(presets, combos, ratios, strict_ratios=False), a.n, a.variants)
            if not slots:
                raise SystemExit("Nothing to plan for this selection: no usable hook or no compatible ratio.")
            if unique * a.variants < a.n:
                notice = f"note: only {unique} unique hook/format/ratio combinations for this selection; {a.n - unique * a.variants} of {a.n} items are re-rolls with a varied persona or style."
        else:
            if not a.angle or not a.format:
                raise SystemExit("Pass --angle and --format, or use --spread.")
            style = a.style or default_style(a.format)
            hook = a.hook or pick_hook(presets, a.angle, a.format, 0, a.include_losers, a.awareness)
            if not hook:
                raise SystemExit(f"No usable hook for angle {a.angle}; pass --hook.")
            persona = a.persona if a.persona else (None if a.format in NO_PERSON_FORMATS else persona_for_hook(presets, hook, list(presets["personas"]), 0))
            slots = [s for s in slots_for(presets, [(a.angle, a.format, persona, style, hook)], ratios, strict_ratios=True) for _ in range(a.variants)]
        # numbering is reserved under BOTH locks (batch ids live in out/, concept counter in state/)
        with __import__("core").numbering_lock(out, state), state_lock(out):
            registry = load_registry(state)
            items = plan_items(presets, slots, next_concept_number(out, registry, a.prefix, state), a.prefix, a.allow_risky, a.model, a.awareness)
            if concept_plan and any(label or base for label, base, _, _ in row_spans):
                attribute_experiments(items, row_spans)
            if concept_plan or getattr(a, "cmd", None) == "iterate":
                existing = {request_key(i): i["id"] for _, batch in planned_batches(out)
                            for i in batch["items"] if i["id"].startswith(a.prefix + "_")}
                for item in items:
                    if request_key(item) in existing:
                        raise SystemExit(f"Prompt already planned as {existing[request_key(item)]}; duplicate refused")
            if getattr(a, "cmd", None) == "iterate":
                reserve_iterations(items, parent, out, registry)
            if not concept_plan and getattr(a, "cmd", None) != "iterate":
                existing = {request_key(i): (i["id"], batch["batch_id"]) for _, batch in planned_batches(out) for i in batch["items"]}
                repeats = []
                for item in items:
                    if request_key(item) in existing:
                        iid, source = existing[request_key(item)]
                        item["repeat_of"] = iid
                        repeats.append(f"{iid} in {source}")
                if repeats:
                    print(f"note: {len(repeats)} of {len(items)} prompts were already planned ({', '.join(dict.fromkeys(repeats))}); this batch repeats them", file=sys.stderr)
            items, lint_blocks = lint_items(items, presets, a.allow_risky)
            if lint_blocks:
                raise GuardrailError("Dossier compliance lint blocked the plan: " + "; ".join(lint_blocks[:3]) + " (fix the preset or pass --allow-risky to keep with risk flags)")
            est = sum(i["est_credits"] for i in items)
            cap = a.max_credits if a.max_credits is not None else presets["models"].get("max_credits_per_batch", 60)
            if est > cap:
                raise SystemExit(f"Batch would cost ~{est} credits, above the cap of {cap} (presets/models.json max_credits_per_batch); "
                                 f"lower --n or pass --max-credits {math.ceil(est)} explicitly.")
            created = now_iso()
            batch_id = next_batch_id(out, created[:10].replace("-", ""))
            batch = {"batch_id": batch_id, "created": created, "prefix": a.prefix, "presets_hash": presets_fingerprint(),
                     "planner_version": PLANNER_VERSION, "est_credits": sum(i["est_credits"] for i in items), "items": items}
            __import__('core').reserve_numbers(out, items, state)
            write_json(out / batch_id / "batch.json", batch)
    except GuardrailError as e:
        print(str(e), file=sys.stderr)
        return EXIT_GUARDRAIL
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return EXIT_ARGS
    except TimeoutError as e:
        print(str(e), file=sys.stderr)
        return EXIT_RESULTS
    except SystemExit as e:
        if isinstance(e.code, str):
            print(e.code, file=sys.stderr)
            return EXIT_ARGS
        raise
    if notice:
        print(notice, file=sys.stderr)
    print(f"{batch_id}: {len(items)} items, {len({i['concept'] for i in items})} concepts, ~{batch['est_credits']} credits -> {out / batch_id / 'batch.json'}")
    return 0


def cmd_redo(a):
    """Reserve fresh item identities for failed results, without copying jobs."""
    source, bdir = _batch(a), Path(a.batch)
    out, state = Path(a.out), Path(a.state)
    presets = load_presets()
    try:
        check_static_planning(presets, a.model)
        with __import__("core").numbering_lock(out, state), state_lock(out), state_lock(bdir):
            registry = load_registry(state)
            requested = {x for value in (a.ids or []) for x in value.split(",") if x}
            source_ids = {i["id"] for i in source["items"]}
            if requested - source_ids:
                raise SystemExit("Unknown --ids: " + ", ".join(sorted(requested - source_ids)))
            selected = []
            for parent in source["items"]:
                rec = registry["items"].get(parent["id"], {})
                if rec.get("batch_id") != source["batch_id"]:
                    continue
                reasons = []
                if rec.get("text_check", {}).get("status") == "fail":
                    reasons.append("text_fail: " + issue_summary(rec["text_check"]))
                if "image_error" in rec.get("risk_flags", []) or rec.get("image", {}).get("error"):
                    reasons.append("image_error: " + str(rec.get("download_error") or rec.get("image", {}).get("error") or "invalid image"))
                if reasons and (not requested or parent["id"] in requested):
                    selected.append((parent, "; ".join(reasons)))
            if not selected:
                raise SystemExit("No failed items selected for redo.")
            all_ids = set(registry.get("items", {})) | source_ids
            for _, batch in planned_batches(out):
                all_ids.update(i["id"] for i in batch["items"])
            items = []
            for parent, reason in selected:
                item = copy.deepcopy(parent)
                pattern = re.compile(rf"^{re.escape(parent['concept'])}_v(\d+)_")
                version = max((int(m.group(1)) for iid in all_ids for m in [pattern.match(iid)] if m), default=0) + 1
                item.update(index=len(items), id=f"{parent['concept']}_v{version}_{ratio_token(parent['ratio'])}",
                            kind="reroll", reroll=True, same_prompt=True, parent_id=parent["id"],
                            redo_reason=reason, prompt_cache_reason="redo of failed item: " + reason,
                            changed={}, locked=[], vary=None)
                item["risk_flags"] = [f for f in item["risk_flags"] if f not in ("image_error", "text_fail", "ratio_mismatch")]
                item["model"], item["params"], item["est_credits"] = _model_for(presets, {}, a.model)
                item["model_reason"] = "redo after text_fail"
                if item.get("effective_snapshot", {}).get("grid_recipe"):
                    item["effective_snapshot"]["model"] = a.model or presets["models"]["static_default"]
                from production import cli_controls, controls
                prod = controls(cli_controls(a, presets, parent))
                old_rev = parent.get('prompt_rev', parent.get('effective_snapshot', {}).get('prompt_rev', 1))
                if prod['refs'] != parent.get('refs', []) or prod['prompt_rev'] != old_rev:
                    from prompt_builder import build_concept_prompt, finish_prompt
                    snap = item.get('effective_snapshot')
                    if snap:
                        snap.update(prod)
                        item['prompt'] = build_concept_prompt(presets, snap)
                    elif old_rev == 1:
                        item['prompt'] = finish_prompt(parent['prompt'], prod['prompt_rev'], prod['refs'])
                    else:
                        raise SystemExit('redo: changing a legacy revision-2 prompt requires a new plan')
                    item.update(same_prompt=False, kind='variation')
                item.update(prod)
                if item.get('effective_snapshot'):
                    item['effective_snapshot'].update(prod)
                if item.get('refs') and item['model'] != 'chatgpt_imagegen':
                    raise SystemExit(__import__('refs').HIGGSFIELD_REFUSAL)
                all_ids.add(item["id"])
                items.append(item)
            est = sum(i["est_credits"] for i in items)
            cap = a.max_credits if a.max_credits is not None else presets["models"].get("max_credits_per_batch", 60)
            if est > cap:
                raise SystemExit(f"Batch would cost ~{est} credits, above the cap of {cap}; pass --max-credits {math.ceil(est)} explicitly.")
            created = now_iso()
            batch_id = next_batch_id(out, created[:10].replace("-", ""))
            batch = {"batch_id": batch_id, "created": created, "prefix": source.get("prefix", "AIF"),
                     "presets_hash": presets_fingerprint(), "planner_version": PLANNER_VERSION,
                     "parent_batch": source["batch_id"], "est_credits": est, "items": items}
            validate_batch(batch)
            __import__('core').reserve_numbers(out, items, state)
            write_json(out / batch_id / "batch.json", batch)
    except (OSError, ValueError, TimeoutError) as exc:
        print(str(exc), file=sys.stderr)
        return EXIT_RESULTS
    except SystemExit as exc:
        if isinstance(exc.code, str):
            print(exc.code, file=sys.stderr)
            return EXIT_ARGS
        raise
    print(f"{batch_id}: {len(items)} redo items, ~{est} credits -> {out / batch_id / 'batch.json'}")
    return 0


def concept_requests(a, presets, change, ratios):
    """Validate an entire multi-concept request before reserving or writing a batch."""
    if getattr(a, "from_file", None):
        if a.vary or change:
            raise SystemExit("--from-file carries vary/change per row; remove CLI --vary/--change.")
        try:
            rows = json.loads(Path(a.from_file).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise SystemExit(f"Cannot read --from-file: {exc}")
        if not isinstance(rows, list) or not rows:
            raise SystemExit("--from-file must contain a nonempty list of concept requests")
    else:
        ids = a.concepts.split(",") if getattr(a, "concepts", None) else [a.concept]
        ids = [cid.strip() for cid in ids]
        if not all(ids) or len(ids) != len(set(ids)):
            raise SystemExit("--concepts requires distinct, nonempty concept ids")
        rows = [dict(concept=cid, vary=a.vary, n=a.n, change=change, ratios=ratios) for cid in ids]
    from concepts import PLANNING_AXES as AXES, parse_changes
    requests = []
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or set(row) - {"concept", "vary", "n", "change", "ratios", "label", "base"}:
            raise SystemExit(f"Invalid plan row {i + 1}: expected concept/vary/n/change/ratios[/label/base]")
        cid, n, vary = row.get("concept"), row.get("n", 1), row.get("vary")
        if not isinstance(cid, str) or not cid or type(n) is not int or n < 1 or vary is not None and vary not in AXES:
            raise SystemExit(f"Invalid plan row {i + 1}: concept, positive integer n and known vary required")
        changes = row.get("change", {})
        if isinstance(changes, dict):
            changes = [f"{key}={value if value is not None else 'none'}" for key, value in changes.items()]
        if not isinstance(changes, list) or not all(isinstance(x, str) for x in changes):
            raise SystemExit(f"Invalid change in plan row {i + 1}")
        selected = row.get("ratios", ratios)
        if isinstance(selected, list) and all(isinstance(x, str) for x in selected):
            selected = ",".join(selected)
        if not isinstance(selected, str):
            raise SystemExit(f"Invalid ratios in plan row {i + 1}")
        label, base = row.get("label"), row.get("base")
        if label is not None and (not isinstance(label, str) or not label):
            raise SystemExit(f"Invalid label in plan row {i + 1}")
        if base is not None and base not in [r.get("label") for r in requests]:
            raise SystemExit(f"Plan row {i + 1}: base '{base}' must name the label of an EARLIER row")
        requests.append(dict(concept=cid, n=n, vary=vary, change=parse_changes(changes), ratios=parse_ratios(selected, presets), label=label, base=base))
    if len([r["label"] for r in requests if r["label"]]) != len({r["label"] for r in requests if r["label"]}):
        raise SystemExit("Plan row labels must be unique")
    return requests


def attribute_experiments(items, row_spans):
    """One-factor designs from --from-file: an item of a row with `base` records what differs from the FIRST item of the base row,
    computed from the effective snapshots (never from the request), so CP and results can attribute the outcome to the changed axis."""
    from concepts import AXES, PLANNING_AXES, snapshot_diff
    first = {label: items[lo] for label, base, lo, hi in row_spans if label and hi > lo}
    for label, base, lo, hi in row_spans:
        for item in items[lo:hi]:
            item["experiment"] = label
            if base:
                ref = first[base]
                diff = {k: v for k, v in snapshot_diff(ref["effective_snapshot"], item["effective_snapshot"]).items()}
                item["base_ref"] = ref["id"]
                item["changed"] = diff
                axes = PLANNING_AXES if item['effective_snapshot'].get('formula_ast') else AXES
                item["locked"] = [x for x in axes if x not in diff]
                if diff:
                    item["kind"] = "variation"


def planned_batches(out):
    batches = []
    for path in Path(out).glob("*/batch.json"):
        try:
            batch = validate_batch(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError) as e:
            raise SystemExit(f"Cannot read planned batch {path} ({e}); fix it before planning again.")
        batches.append((path, batch))
    return sorted(batches, key=lambda pair: (pair[1]["created"], pair[0].parent.name), reverse=True)


def find_parent(out, item_id):
    for _, batch in planned_batches(out):
        for item in batch["items"]:
            if item["id"] == item_id:
                return item
    raise SystemExit(f"Unknown item id {item_id}")


def reserve_iterations(items, parent, out, registry):
    """Same creative takes a fresh version across every placement and planned/ingested item."""
    all_ids = set(registry.get("items", {}))
    for _, batch in planned_batches(out):
        all_ids.update(i["id"] for i in batch["items"])
    pattern = re.compile(rf"^{re.escape(parent['concept'])}_v(\d+)_")
    next_v = max((int(m.group(1)) for iid in all_ids for m in [pattern.match(iid)] if m), default=0) + 1
    for item in items:
        if (item["angle"], item["format"], item["hook"]) == (parent["angle"], parent["format"], parent["hook"]):
            item["concept"] = parent["concept"]
            item["id"] = f"{parent['concept']}_v{next_v}_{ratio_token(item['ratio'])}"
            item["reroll"] = item.get("kind") == "reroll"
            next_v += 1


def concept_line(item):
    fields = [f"concept {item['concept_ref']}" if item.get("concept_ref") else None, (item["formula"] + " (" + item.get("formula_status", "intended") + ")") if item.get("formula") else None,
              f"scene {item['scene']}" if item.get("scene") else None, item.get("emotion")]
    if item.get("parent_id"):
        changes = ", ".join(f"{axis}: {values[0]}→{values[1]}" for axis, values in (item.get("changed") or {}).items())
        fields.append(f"from {item['parent_id']} ({changes})")
    if item.get("kind"):
        fields.append(item["kind"] + (" (" + ", ".join(item.get("changed") or {}) + ")" if item.get("changed") else ""))
    if item.get("experiment"):
        fields.append(f"exp {item['experiment']}" + (f" vs {item['base_ref']}" if item.get("base_ref") else ""))
    return " · ".join(str(x) for x in fields if x)


def cmd_concepts(a):
    from concepts import concept_slots, load_concepts, validate_concepts, audit_concepts, print_audit, print_transitions
    presets = load_presets()
    cards = load_concepts(presets)
    if a.action == "list":
        if a.json:
            hooks = {h["id"]: h for h in presets["hooks"]}
            print(json.dumps([dict(c, n_hooks=len(c["hook_ids"]), best_hook_signal=hooks.get(c["hook_ids"][0], {}).get("signal")) for c in cards], ensure_ascii=False, indent=1))
        else:
            for c in cards:
                h = next(h for h in presets["hooks"] if h["id"] == c["hook_ids"][0])
                print(f"{c['id']} {c['status']:8} {c['dossier_angle']:3} {c['angle']:14} {c['formula']:8} {c.get('scene') or ('grid ' + str(c.get('grid', ''))[:3] if c.get('grid') else '-')} {c.get('emotion') or '-':13} {len(c['hook_ids'])} {h.get('signal', '-'):9} {c['name']}")
        return 0
    if a.action == "audit":
        result = audit_concepts(presets)
        if a.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print_audit(result)
        if not a.json and not result["rules"]["library_validation"]:
            print_transitions(presets)
        return EXIT_GUARDRAIL if result["conflicts"] else 0
    errors = validate_concepts(presets)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return EXIT_ARGS
    try:
        if a.action == "show":
            card = next((c for c in cards if c["id"] == a.id), None)
            if card is None:
                raise SystemExit(f"Unknown concept {a.id}")
            print(json.dumps(card, ensure_ascii=False, indent=2))
            slots = concept_slots(presets, card, 1, None, presets["models"]["ratios"], {})
            print(plan_items(presets, slots, 1, "AIF", False, None, card["awareness"])[0]["prompt"])
            return 0
        blocked = False
        print("concept format             guardrail/lint")
        for c in cards:
            for fmt in c["formats"]:
                card = dict(c, formats=[fmt])
                try:
                    slots = concept_slots(presets, card, 1, None, presets["models"]["ratios"], {})
                    items = plan_items(presets, slots, 1, "AIF", False, None, c["awareness"])
                    _, blocks = lint_items(items, presets, False)
                    result = "; ".join(blocks) if blocks else "OK"
                    blocked |= bool(blocks)
                except GuardrailError as e:
                    result, blocked = str(e), True
                print(f"{c['id']:7} {fmt:18} {result}")
        result = audit_concepts(presets)
        print_audit(result)
        print_transitions(presets)
        return EXIT_GUARDRAIL if blocked or result["conflicts"] else 0
    except SystemExit as e:
        if isinstance(e.code, str):
            print(e.code, file=sys.stderr)
            return EXIT_ARGS
        raise


# ---------------- show / presets ----------------

def cmd_show(a):
    b = _batch(a)
    print(f"{b['batch_id']}  created {b['created']}  items {len(b['items'])}  ~{b['est_credits']} credits")
    if b.get('diversity'):
        from explore import summary
        print(summary(b['diversity']))
        print('Отпечаток входов: ' + b['input_fingerprint'])
    if b.get("pack", {}).get("base_ref"):
        from pack import base_readiness
        p = b["pack"]
        ready, reason = base_readiness(load_registry(Path(a.state))["items"].get(p["base_ref"]), p["base_batch"], Path(a.batch).parent / p["base_batch"])
        print(f"база {p['base_ref']} из {p['base_batch']}: {'готова' if ready else 'не готова'} ({reason})")
    for i in b["items"]:
        flags = f"  ⚠ {', '.join(i['risk_flags'])}" if i["risk_flags"] else ""
        if i.get("repeat_of"):
            flags += f"  ⚠ repeat of {i['repeat_of']}"
        reroll = ("  " + i["kind"]) if i.get("kind") else ("  (re-roll)" if i.get("reroll") else "")
        print(f"[{i['index']:2}] {i['id']:<18} {i['angle']}/{i['format']}/{i['persona'] or '-'}/{i['style']}  {i.get('awareness', 'PA')}  {i['model']} {i['ratio']}  {i['est_credits']}cr{flags}{reroll}\n     {i['hook']}")
        detail = concept_line(i)
        if detail:
            print(f"     {detail}")
    return 0


def cmd_presets(a):
    import html
    presets = load_presets()
    angles, formats = presets["angles"], presets["formats"]
    rows = [(ang["label"], len(_hooks_for(presets, aid, False)), list(formats)) for aid, ang in angles.items()]
    print(f"{'angle':<22}{'hooks':>6}  formats")
    for label, n, fs in rows:
        print(f"{label:<22}{n:>6}  {', '.join(fs)}")
    if a.html:
        out = Path(a.out) / "presets.html"
        cells = "".join(f"<tr><td>{html.escape(l)}</td><td>{n}</td><td>{html.escape(', '.join(fs))}</td></tr>" for l, n, fs in rows)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(f"<title>Factory presets</title><style>body{{font-family:system-ui;background:#0d1630;color:#eee;padding:24px}}td,th{{padding:6px 10px;border-bottom:1px solid #345;text-align:left}}</style><h1>Presets: angles × formats</h1><table><tr><th>Angle</th><th>Usable hooks</th><th>Formats</th></tr>{cells}</table>", encoding="utf-8")
        print(f"-> {out}")
    return 0


def cmd_hooks(a):
    """hooks rank: the queue the planner draws from (proven first, in-season, then exploration); hooks refresh: recompute signals from stats."""
    if a.action in ('draft', 'approve'):
        from cp_commands import cmd_hook_mutation
        return cmd_hook_mutation(a)
    presets = load_presets()
    crit = presets["criteria"]
    if a.format and a.format not in presets["formats"]:
        print(f"Unknown --format '{a.format}'; choose one of {', '.join(presets['formats'])}", file=sys.stderr)
        return EXIT_ARGS
    if a.action == "refresh":
        changed = 0
        for h in presets["hooks"]:
            if h.get('status') == 'draft':
                continue
            st = h.get("stats")
            if not st:
                continue
            sig = signal_from_stats(st, crit)
            use = sig in ("winner", "proven", "promising") or (sig == "low_data" and bool(h.get("use")))
            if h.get("signal") != sig or bool(h.get("use")) != use:
                h["signal"], h["use"] = sig, use
                changed += 1
        if changed:
            (HERE / "presets" / "hooks.json").write_text(json.dumps(presets["hooks"], ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(f"hooks refresh: {changed} hook(s) changed under criteria {crit.get('version', '')}")
        return 0
    hooks = presets["hooks"]
    if a.angle:
        hooks = [h for h in hooks if h["angle"] == a.angle]
    if a.awareness:
        hooks = [h for h in hooks if a.awareness in (h.get("awareness") or ["PA"])]
    if a.format:
        types = presets["formats"][a.format]["hook_types"]
        hooks = [h for h in hooks if h["type"] in types and (not h.get("allowed_formats") or a.format in h["allowed_formats"])]
    if not a.include_losers:
        hooks = [h for h in hooks if h.get("use", True)]
    ranked = rank_hooks(hooks)
    if a.json:
        print(json.dumps([{k: h.get(k) for k in ("id", "signal", "stats", "season", "angle", "type", "awareness", "personas", "allowed_formats", "text")} for h in ranked], ensure_ascii=False, indent=1))
        return 0
    print(f"{'id':5} {'signal':9} {'buys':>4} {'spend':>7} {'cpa':>6} {'to':10} {'s':1} {'angle':14} {'type':15} text")
    for h in ranked:
        st = h.get("stats") or {}
        cpa = f"{st['cpa']:.0f}" if st.get("cpa") else "-"
        print(f"{h.get('id', ''):5} {h.get('signal', ''):9} {st.get('purchases', 0) or 0:>4} {st.get('spend', 0) or 0:>7.0f} {cpa:>6} {(st.get('period') or {}).get('to') or '':10} "
              f"{'*' if in_season(h) else ' '} {h['angle']:14} {h['type']:15} {h['text'][:70]}" + ("  [recipe]" if h.get("recipe") else ""))
    print(f"{len(ranked)} hook(s); tiers: winner > proven > promising > in-season (*) > test/plan/draft > dossier > low_data; "
          f"every {crit.get('explore_every', 3)}rd slot explores an untested hook")
    return 0


def cmd_lint(a):
    try:
        from lint import cmd_lint as _lint
    except ImportError:
        print("factory/lint.py is not available yet.", file=sys.stderr)
        return EXIT_ARGS
    return _lint(a)


# ---------------- main ----------------

MANUAL = HERE / "HERMES.md"


def manual_gaps(parser=None) -> list:
    """Commands and planning axes that factory/HERMES.md does not mention (`name` in backticks). Empty = the chat manual is complete."""
    from concepts import PLANNING_AXES
    text = MANUAL.read_text(encoding="utf-8") if MANUAL.exists() else ""
    sub = next(a for a in (parser or build_parser())._actions if isinstance(a, argparse._SubParsersAction))
    names = [f"command:{n}" for n in sub.choices if f"`{n}" not in text]
    return names + [f"axis:{x}" for x in PLANNING_AXES if f"`{x}`" not in text]


def cmd_capabilities(a):
    """Self-description for chat agents (Hermes): commands with their options, planning axes, concepts, defaults, manual status.
    Generated from the code, so it cannot drift from what the factory really does."""
    from concepts import PLANNING_AXES
    presets = load_presets()
    parser = build_parser()
    sub = next(x for x in parser._actions if isinstance(x, argparse._SubParsersAction))
    commands = {name: sorted({o for act in sp_._actions for o in act.option_strings if o not in ("-h", "--help")})
                for name, sp_ in sub.choices.items()}
    def actions_tree(parser):
        nested = next((a for a in parser._actions if isinstance(a, argparse._SubParsersAction)), None)
        return {name: {"options": sorted({o for a in child._actions for o in a.option_strings if o not in ("-h", "--help")}),
                       "actions": actions_tree(child)} for name, child in nested.choices.items()} if nested else {}
    command_actions = {name: actions_tree(child) for name, child in sub.choices.items() if actions_tree(child)}
    concepts = [{"id": c["id"], "status": c.get("status"), "name": c.get("name"), "angle": c.get("angle"), "formats": c.get("formats"),
                 "formula": c.get("formula")} for c in (presets.get("concepts") or {}).get("concepts", [])] if isinstance(presets.get("concepts"), dict) else                [{"id": c["id"], "status": c.get("status"), "name": c.get("name"), "angle": c.get("angle"), "formats": c.get("formats"),
                 "formula": c.get("formula")} for c in (presets.get("concepts") or [])]
    from executors.chatgpt_codex import availability
    chatgpt_route = availability()
    gaps = manual_gaps(parser)
    out = {"planner_version": PLANNER_VERSION, "presets_hash": presets_fingerprint(), "manual": str(MANUAL),
           "manual_sha256": hashlib.sha256(MANUAL.read_bytes()).hexdigest()[:12] if MANUAL.exists() else None,
           "manual_complete": not gaps, "manual_gaps": gaps, "commands": commands, "planning_axes": list(PLANNING_AXES),
           "command_actions": command_actions, "formats": list(presets["formats"]), "chatgpt_route": chatgpt_route,
           "docs": str(HERE / "AGENTS.md"), "concepts": concepts, "defaults": {"pack_size": 4, "pack_size_allowed": "3-4", "model": presets["models"].get("static_default", "chatgpt"), "brand": "on in chat: pass --change brand=on (code default is off; lesson axes need it in pack)",
                                               "money_gate": "chatgpt: gen --confirm-images N; Higgsfield: gen --confirm-credits N; only after Max pressed Generate for that pack"}}
    out["refs"] = __import__("refs").capabilities()
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
    else:
        print(f"factory {PLANNER_VERSION} presets {out['presets_hash']} · manual {'OK' if not gaps else 'MISSING ' + ', '.join(gaps)}")
        for name, opts in commands.items():
            print(f"  {name}: {' '.join(opts)}")
        print("  formats: " + ", ".join(presets["formats"]))
        print("  chatgpt: " + chatgpt_route["reason"])
        print("  axes: " + ", ".join(PLANNING_AXES))
        print("  concepts: " + ", ".join(f"{c['id']}({c['status']})" for c in concepts))
    return 0 if not gaps else EXIT_ARGS


def build_parser():
    p = Parser(prog="factory", description="PersProtect static creative factory")
    sp = p.add_subparsers(dest="cmd", required=True, parser_class=Parser)

    def common(x):
        x.add_argument("--out", default=str(HERE / "out"), help='output root for planned batches and local artifacts'); x.add_argument("--state", default=str(HERE / "state"), help='registry and journal state root')

    from production import add_arguments
    from refs import register as register_refs
    register_refs(sp)
    from lessons import register as register_lessons
    register_lessons(sp)
    from lessons_static import register as register_lesson_statics
    register_lesson_statics(sp, common)
    from static_format_commands import register as register_formats
    register_formats(sp, common)
    from lessons_grids import register as register_grids
    register_grids(sp)
    s = sp.add_parser("plan"); common(s); add_arguments(s)
    s.add_argument('--explore', action='store_true', help='visual reconnaissance: exactly N PNG, balanced profiles, ChatGPT only')
    s.add_argument('--profiles', help='explore: comma-separated visual profile IDs')
    s.add_argument('--seed', type=int, default=0, help='explore deterministic tie-break seed')
    s.add_argument('--no-refs', action='store_true', help='explore: controlled composition for every profile')
    s.add_argument('--method', choices=['direct','compose'], default='direct', help='explore: complete ad or textless hero for compose')
    s.add_argument('--model-route', choices=['auto'], help='show model advice and cost requirements; never auto-spend')
    s.add_argument('--model-task', choices=['text_heavy','prompt_adherence','prompt_test','alternative_render','native','illustration','angles','edit'], help='explicit task for --model-route auto; recommendation only')
    s.add_argument('--text-layout',help='explore: override the profile layout default with a static text layout')
    s.add_argument('--typography',help='explore: override the profile font default, including brand=on')
    s.add_argument('--with-grids', action='store_true', help='explore: approved grids only, at most 20 percent')
    s.add_argument('--lighting',choices=['soft window light','soft studio light','natural daylight','low-key practical light'],help='explore: choose profile lighting')
    s.add_argument('--camera',choices=['smartphone','DSLR','film'],help='explore: choose profile camera')
    s.add_argument("--angle", help='angle ID from presets'); s.add_argument("--format", help='format ID from presets'); s.add_argument("--persona", help='persona ID from presets'); s.add_argument("--style", help='style ID from presets')
    s.add_argument("--hook", help='hook text from the bank'); s.add_argument("--hook-id", help="a bank hook by id (see `hooks rank`)"); s.add_argument("--ratios", default="1:1,9:16,4:5", help='comma-separated aspect ratios')
    s.add_argument("--variants", type=int, default=1, help="re-rolls of the same prompt per (combo, ratio)")
    s.add_argument("--spread", action="store_true", help="fill exactly --n items across angles × formats (filters: --angle, --format)")
    s.add_argument("--n", type=int, default=12, help="spread only: exact number of items")
    s.add_argument("--model", choices=["default", "alt", "grid", "chatgpt"], help='static profile: omitted uses chatgpt; default=Nano Banana Pro, alt=GPT Image 2.5, grid=GPT Image 2'); s.add_argument("--allow-risky", action="store_true", help='keep flagged copy only with explicit user consent')
    s.add_argument("--include-losers", action="store_true", help='include disabled hooks only with explicit user consent'); s.add_argument("--prefix", default="AIF", help='creative ID prefix')
    s.add_argument("--max-credits", type=int, help="explicit credit cap for this batch (default: presets/models.json max_credits_per_batch)")
    s.add_argument("--awareness", choices=["UA", "PA", "SA", "PrA", "MA"], help="dossier awareness level: only hooks tagged for it, copy and CTA matched to it")
    from concepts import PLANNING_AXES as AXES
    selection = s.add_mutually_exclusive_group()
    selection.add_argument("--concept", help='source concept ID')
    selection.add_argument("--concepts", help="comma-separated concept ids; --n per concept, one batch")
    selection.add_argument("--from-file", help="JSON list of {concept,vary,n,change,ratios}; one batch")
    s.add_argument("--vary", choices=AXES, help='axis to vary independently')
    s.add_argument("--change", nargs="+", action="extend", default=[], help='axis=value base overrides; repeat or pass several')
    s.set_defaults(fn=cmd_plan)
    from pack import cmd_pack, cmd_album
    from static_exec import cmd_gen
    from outputs import cmd_verdict
    s = sp.add_parser("pack"); common(s); add_arguments(s)
    s.add_argument('--mode', choices=['test','showcase'], default='test', help='test: one execution axis; showcase: pairwise distance >=3 and an untried format')
    s.add_argument("action", nargs="?", choices=["options", "like"], help='operation to perform'); s.add_argument("id", nargs="?", help='concept or creative ID for the selected operation')
    s.add_argument("--batch", help="source batch directory for pack like")
    s.add_argument("--concept", help='source concept ID'); s.add_argument("--size", type=int, default=4, help='pack slots including the base (recommended 3-4)')
    mode = s.add_mutually_exclusive_group()
    mode.add_argument("--vary", choices=AXES, help='axis to vary independently'); mode.add_argument("--mix", help='comma-separated axes, one per variation')
    s.add_argument("--change", nargs="+", action="extend", default=[], help='axis=value base overrides; repeat or pass several')
    s.add_argument("--model", choices=["default", "alt", "grid", "chatgpt"], help='static profile: omitted uses chatgpt; default=Nano Banana Pro, alt=GPT Image 2.5, grid=GPT Image 2'); s.add_argument("--ratios", help="comma-separated ratios; default 1:1, or parent ratio for like")
    s.add_argument("--max-credits", type=int, help='explicit planning cap; increase only after explicit user consent'); s.add_argument("--json", action="store_true", help='print structured JSON')
    s.add_argument("--rebase", action="store_true", help='plan a new paid base instead of reusing; generation needs separate consent')
    s.add_argument("--axis", choices=AXES, help='filter the options menu to this axis'); s.add_argument("--all", action="store_true", help='show all alternatives instead of top five')
    s.set_defaults(fn=cmd_pack)
    s = sp.add_parser("gen", help="spends credits only after explicit user consent", description="Generate this batch: spends credits only after explicit user consent."); common(s)
    s.add_argument("--batch", required=True, help='batch directory'); s.add_argument("--confirm-credits", type=int, help='credit amount approved for this batch; gen spends credits only after explicit user consent')
    s.add_argument("--confirm-images", type=int, help="number of ChatGPT images authorized for this send; quota gate, no Higgsfield credits")
    s.add_argument("--meaning", default="", help="карточка смысла со ссылками на досье (factory.py meaning check); без неё новая партия не отправляется")
    s.add_argument("--no-meaning", default="", help="осознанный обход проверки смысла: причина пишется в meaning.json партии")
    s.add_argument("--geo", default="", help="страна аудитории, например US или AU,CA,GB: обещание удаления только для US")
    s.add_argument('--parallel', type=int, choices=(1, 2, 3, 4), default=1,
                   help='сколько картинок ChatGPT запускать одновременно (1–4); по умолчанию 1, студия отправляет пак целиком (до 4)')
    s.add_argument("--timeout", type=float, default=600, help='maximum wait in seconds'); s.add_argument("--interval", type=float, default=5, help='seconds between status polls')
    s.set_defaults(fn=cmd_gen)
    s = sp.add_parser("album"); common(s)
    s.add_argument('--page', type=int, help='stable album page, starting at 1; only after generation ends')
    s.add_argument('--per-page', type=int, default=10, help='images per page, 1–10')
    s.add_argument("--batch", required=True, help='batch directory'); s.add_argument("--json", action="store_true", help='print structured JSON'); s.set_defaults(fn=cmd_album)
    s = sp.add_parser("verdict"); common(s)
    s.add_argument("--batch", required=True, help='batch directory')
    ids = s.add_mutually_exclusive_group(required=True)
    ids.add_argument('--id', help='single creative ID')
    ids.add_argument('--ids', help='comma-separated creative IDs; atomic group verdict')
    s.add_argument("--v", choices=["approve", "reject", "rework"], required=True, help='human verdict to record')
    s.add_argument("--reason", default="", help='human verdict reason'); s.add_argument("--reviewer", default="max", help='human reviewer name'); s.add_argument("--more", help='rework follow-up axis=value controls; prints a free pack like command')
    s.set_defaults(fn=cmd_verdict)
    from outputs import cmd_bind_legacy
    s = sp.add_parser('bind-legacy', help='bind verified historical PNGs to their own completed jobs; never approves')
    common(s)
    s.add_argument('--batch', required=True, help='batch directory containing historical PNGs')
    s.add_argument('--dry', action='store_true', help='report eligible bindings without changing registry')
    s.set_defaults(fn=cmd_bind_legacy)
    from dupes import cmd_dupes
    s = sp.add_parser('dupes'); common(s)
    s.add_argument('--batch', required=True, help='batch directory')
    s.add_argument('--against-registry', type=int, default=200, help='maximum historical images to compare, 0 disables')
    s.add_argument('--json', action='store_true', help='print diagnostic visual_warnings')
    s.set_defaults(fn=cmd_dupes)
    s = sp.add_parser("iterate"); common(s); add_arguments(s)
    parent = s.add_mutually_exclusive_group(required=True)
    parent.add_argument("--from", dest="from_id", help='parent creative ID')
    parent.add_argument('--vary-person', help='approved PNG: layout/style preserved, new hero, at most two edits')
    s.add_argument("--n", type=int, default=4, help='number of planned variants or items')
    s.add_argument("--vary", choices=AXES, help='axis to vary independently')
    s.add_argument("--change", nargs="+", action="extend", default=[], help='axis=value base overrides; repeat or pass several')
    s.add_argument("--ratios", default="1:1,9:16,4:5", help='comma-separated aspect ratios')
    s.add_argument("--max-credits", type=int, help='explicit planning cap; increase only after explicit user consent')
    s.add_argument("--model", choices=["default", "alt", "grid", "chatgpt"], help="static profile; omitted uses static_default=chatgpt")
    s.set_defaults(fn=cmd_plan, concept=None, angle=None, format=None, persona=None, style=None, hook=None, hook_id=None,
                   spread=False, variants=1, model=None, allow_risky=False, include_losers=False, prefix="AIF", awareness=None)
    s = sp.add_parser("concepts"); common(s)
    s.add_argument("action", choices=["list", "show", "check", "audit"], help='operation to perform')
    s.add_argument("id", nargs="?", help='concept or creative ID for the selected operation'); s.add_argument("--json", action="store_true", help='print structured JSON'); s.set_defaults(fn=cmd_concepts)
    s = sp.add_parser("textcheck"); common(s)
    s.add_argument("--batch", required=True, help='batch directory'); s.add_argument("--force", action="store_true", help='repeat the local text check'); s.set_defaults(fn=cmd_textcheck)
    s = sp.add_parser("redo"); common(s); add_arguments(s, disclosure=False)
    s.add_argument("--batch", required=True, help='batch directory'); s.add_argument("--model", choices=["default", "alt", "grid", "chatgpt"], help='static profile: omitted uses chatgpt; default=Nano Banana Pro, alt=GPT Image 2.5, grid=GPT Image 2')
    s.add_argument("--ids", nargs="+", help='creative IDs to include'); s.add_argument("--max-credits", type=int, help='explicit planning cap; increase only after explicit user consent'); s.set_defaults(fn=cmd_redo)
    for name, fn in (("show", cmd_show), ("ingest", cmd_ingest), ("gallery", cmd_gallery), ("csv", cmd_csv), ("verdicts", cmd_verdicts),
                     ("jobs", cmd_jobs), ("status", cmd_status), ("results", cmd_results), ("credits", cmd_credits), ("export", cmd_export)):
        s = sp.add_parser(name); common(s); s.add_argument("--batch", required=True, help='batch directory'); s.set_defaults(fn=fn)
        if name == "ingest":
            s.add_argument("--results", help='local results JSON to ingest'); s.add_argument("--no-download", action="store_true", help='use local files without downloading')
        if name == "verdicts":
            s.add_argument("--file", help="verdicts.json exported from the gallery (default: <batch>/verdicts.json)")
        if name == "jobs":
            s.add_argument("--merge-file", help="raw JSON output of generate_image_batch or jobs_wait")
            s.add_argument("--attempt", help="comma-separated indexes about to be submitted (register BEFORE calling the service)")
            s.add_argument("--release", help="comma-separated indexes with unknown outcome that a human verified have NO job in Higgsfield")
            s.add_argument("--note", help="with --release: what was checked")
            s.add_argument("--for-attempt", help="with --merge-file: the attempt id printed by --attempt that this response answers (required for submission responses)")
            s.add_argument("--resolve", help="a BLOCKED index (conflicting sources): record which job is real, with --job and --note")
            s.add_argument("--job", help="with --resolve: the job id that a human verified in Higgsfield")
        if name == "status":
            s.add_argument("--json", action="store_true", help='print structured JSON')
        if name == "credits":
            s.add_argument("--transactions", required=True, help="raw JSON output of the Higgsfield `transactions` tool")
        if name == "export":
            s.add_argument("--all-verified", action="store_true", help="export every completed, verified, flag-free file (default: only ready = approved)")
            s.add_argument("--zip", action="store_true", help="also write <batch_id>.zip next to the batch")
    s = sp.add_parser("presets"); common(s); s.add_argument("--html", action="store_true", help='write a local presets HTML page'); s.set_defaults(fn=cmd_presets)
    s = sp.add_parser("lint"); common(s); s.add_argument("--batch", required=True, help='batch directory'); s.set_defaults(fn=cmd_lint)
    s = sp.add_parser("hooks"); common(s); s.add_argument("action", choices=["rank", "refresh", "draft", "approve"], help='operation to perform'); s.add_argument("--angle", help='angle ID from presets'); s.add_argument("--awareness", choices=["UA", "PA", "SA", "PrA", "MA"], help='awareness level used to filter hooks')
    s.add_argument('id', nargs='?', help='draft hook ID for human approval')
    s.add_argument('--text', help='English draft hook text; approve: require this exact reviewed text (refuse if changed)')
    s.add_argument('--source', help='source bet ID for a draft')
    s.add_argument('--by', choices=['max'], help='human approval, only after explicit words of Max')
    s.add_argument('--evidence', help='Max’s own words approving this exact draft text')
    s.add_argument("--format", help='format ID from presets'); s.add_argument("--include-losers", action="store_true", help='include disabled hooks only with explicit user consent'); s.add_argument("--json", action="store_true", help='print structured JSON'); s.set_defaults(fn=cmd_hooks)
    s = sp.add_parser("capabilities"); common(s); s.add_argument("--json", action="store_true", help='print structured JSON'); s.set_defaults(fn=cmd_capabilities)
    from anim import register as register_anim
    register_anim(sp)
    from learn import register as register_learn
    register_learn(sp)
    from dossier import register as register_dossier
    register_dossier(sp)
    from studio import register as register_studio
    register_studio(sp)
    from cp_commands import register as register_personas
    register_personas(sp)
    from cp import register as register_cp
    register_cp(sp)
    import lesson_local
    lesson_local.register(sp,common)
    import lesson_research
    lesson_research.register(sp)
    from console import register as register_console
    register_console(sp)
    import lesson_workflows
    lesson_workflows.register(sp,common)
    import lesson_voice
    lesson_voice.register(sp,common)
    import lesson_presets
    lesson_presets.register(sp,common)
    import etalon
    etalon.register(sp)
    import meaning
    meaning.register(sp)
    import hero_staging, external_images, cadence, fal_provider, surfaces, diagnostics, comparisons, lesson_hypothesis, static_edit, wall_text, explainer, format_catalog, reference, pain_matrix, infographic, callout, longread
    for module in (hero_staging, external_images, cadence, fal_provider, surfaces, diagnostics, comparisons, lesson_hypothesis, static_edit, wall_text, explainer, format_catalog, reference, pain_matrix, infographic, callout, longread):
        module.register(sp,common)
    return p


from media_cache import command as media_command


@media_command
def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    p = build_parser()
    used,abbreviated=set(),set()
    def record_actions(parser):
        original=parser._parse_optional
        def optional(token):
            result=original(token)
            if result and result[0] is not None:
                used.add(result[0].dest)
                if token.split('=',1)[0]!=result[1]:abbreviated.add(token.split('=',1)[0])
            return result
        parser._parse_optional=optional
        for action in parser._actions:
            if isinstance(action,argparse._SubParsersAction):
                for child in action.choices.values():record_actions(child)
    record_actions(p)
    try:
        a = p.parse_args(argv)
    except SystemExit as exc:
        # New --model-route makes old forbidden --mod ambiguous. Explore must
        # still return its normal argument refusal without touching any batch.
        if '--explore' in (argv if argv is not None else sys.argv[1:]) and exc.code==EXIT_ARGS:return EXIT_ARGS
        raise
    a._explicit_dests=used
    a._abbreviated_options=abbreviated
    if getattr(a,'batch',None) and getattr(a,'state',None):
        from verdict_tx import recover
        from core import read_json
        try:
            composite_recovery = a.cmd == 'edit' and getattr(a, 'edit_action', None) == 'composite'
            with state_lock(Path(a.state),allow_pending=True,allow_composite=composite_recovery):
                pending=read_json(Path(a.state)/'verdict-transaction.json',{})
            if pending and pending.get('status')!='committed':
                if a.cmd=='bind-legacy' and a.dry:
                    raise ValueError('pending verdict transaction: --dry refuses recovery without writing')
                recover(a.state,a.batch)
        except (OSError,ValueError,TimeoutError) as exc:
            print(str(exc),file=sys.stderr)
            return EXIT_RESULTS
    if a.cmd == "gallery" and a.out == str(HERE / "out"):
        a.out = str(Path(a.batch).resolve().parent)  # index.html lives next to the batch folders
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
