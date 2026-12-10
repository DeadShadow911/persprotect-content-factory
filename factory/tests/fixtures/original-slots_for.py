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


