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


