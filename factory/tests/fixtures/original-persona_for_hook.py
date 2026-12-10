def persona_for_hook(presets, hook_text, personas, i):
    """A persona that matches the hook's dossier persona tags (P1..P4); falls back to round-robin over all buyer personas."""
    h = bank_hook(presets, hook_text) or {}
    tags = set(h.get("personas") or [])
    pool = [p for p in personas if presets["personas"][p].get("dossier") in tags] if tags else []
    if not pool:
        pool = [p for p in personas if presets["personas"][p].get("dossier")] or personas   # buyers only; the dating persona has no dossier tag
    return pool[i % len(pool)]


