def spread_combos(presets, n, include_losers, ratios, angle_filter=None, format_filter=None, awareness=None):
    """Round-robin over angles × formats × personas with hooks matched to the format. Deterministic, no exact duplicates.
    Formats that cannot render any requested ratio are skipped (an explicit --format that cannot is an error)."""
    angles = [angle_filter] if angle_filter else list(presets["angles"])
    formats = [f for f in ([format_filter] if format_filter else list(presets["formats"])) if compatible_ratios(presets["formats"][f], ratios)]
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


