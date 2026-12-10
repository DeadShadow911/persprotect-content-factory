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


