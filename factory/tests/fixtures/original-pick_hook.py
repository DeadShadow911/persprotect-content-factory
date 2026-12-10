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


