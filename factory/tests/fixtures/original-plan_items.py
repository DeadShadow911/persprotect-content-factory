def plan_items(presets, slots, start_no, prefix, allow_risky, model_override, awareness=None):
    """slots: list of ((angle_id, format_id, persona_id|None, style_id, hook_text), ratio). Deterministic, unique ids;
    a repeated (combo, ratio) slot is a re-roll of the same prompt and gets the next v-number."""
    items, concept_ids, used_ids, built, seen_slots = [], {}, set(), {}, set()
    next_no = start_no
    for combo, ratio in slots:
        angle_id, fmt_id, persona_id, style_id, hook_text = combo
        angle, fmt = presets["angles"][angle_id], presets["formats"][fmt_id]
        persona = presets["personas"].get(persona_id) if persona_id else None
        style = presets["styles"][style_id]
        key = (angle_id, fmt_id, hook_text)
        if key not in concept_ids:
            concept_ids[key] = f"{prefix}_{next_no:03d}"
            next_no += 1
        concept = concept_ids[key]
        same_prompt = (combo, ratio) in seen_slots
        seen_slots.add((combo, ratio))
        if combo not in built:
            level = hook_awareness(presets, hook_text, awareness)
            meta = bank_hook(presets, hook_text) or {}
            recipe = meta.get("recipe") or {}
            labels = list(fmt.get("fixed_labels", []))
            if meta.get("attribution"):
                labels.append(f"Source: {meta['attribution']}")   # dossier 12: a statistic names its source in the ad
            if (meta.get("type") in STORY_TYPES or (not meta and STORY_RE.search(hook_text))) and "Dramatization" not in labels:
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
        items.append({
            "index": len(items), "id": item_id, "concept": concept,
            "angle": angle_id, "format": fmt_id, "persona": persona_id, "style": style_id,
            "hook": hook_text, "copy": copy, "awareness": copy.get("awareness", "PA"), "ratio": ratio, "model": model, "params": params,
            "prompt": build_prompt(angle, fmt, persona, style, hook_text, ratio, copy, presets["guardrails"], (bank_hook(presets, hook_text) or {}).get("recipe")),
            "hook_id": (bank_hook(presets, hook_text) or {}).get("id"), "signal": (bank_hook(presets, hook_text) or {}).get("signal"),
            "risk_flags": list(flags), "est_credits": cost, "reroll": v > 1, "same_prompt": same_prompt,
        })
    return items


