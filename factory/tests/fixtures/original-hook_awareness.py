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


