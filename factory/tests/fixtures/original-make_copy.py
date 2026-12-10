def make_copy(angle: dict, hook: str, persona, slots: list, story_style: str = "paragraph", labels=None, awareness: str = "PA", sub_override=None) -> dict:
    """{hook, sub, cta, story, labels, awareness}. sub depends on the awareness level (reveal / promise / differentiation / proof),
    never echoes the hook; story is a paragraph or 3 chat bubbles (list); labels are the format's fixed captions.
    No disclaimer caption on creatives (Max 02.10.2026): the free step is only ever described as an email check."""
    awareness = awareness if awareness in AWARENESS else "PA"
    sub = None
    if "sub" in slots and sub_override:   # a proven hook's recipe carries the line that worked next to it
        sub = _shorten(_drop_echo(sub_override, hook) or sub_override, 26)
    elif "sub" in slots:
        if awareness == "UA":
            candidate = angle.get("reveal") or angle.get("short_promise") or angle["promise"]
        elif awareness == "SA":
            candidate = angle.get("sa_sub") or SA_SUB
        elif awareness == "PrA":
            candidate = angle.get("pra_sub") or PRA_SUB
        else:
            candidate = angle.get("short_promise") or angle["promise"]
        trimmed = _drop_echo(candidate, hook)
        if not trimmed and awareness == "UA":   # the hook restated the whole reveal: stay on the problem (a pain), never jump to the solution
            trimmed = _drop_echo((angle.get("pains") or [""])[0], hook)
        if not trimmed:   # the whole line restated the hook: fall back to the promise, then to a proof point
            trimmed = _drop_echo(angle.get("short_promise") or angle["promise"], hook) or (angle.get("proof_points") or [candidate])[0]
        sub = _shorten(trimmed, 26)   # preset-authored lines (reveal / differentiation) are kept whole; they are already short
    story = None
    if "story" in slots:
        pains = angle.get("pains", [])
        who = (persona or {}).get("story_context") or "I thought my information was private"
        p1 = pains[0] if pains else "it started with one call"
        p2 = pains[1] if len(pains) > 1 else "then it kept happening"
        if story_style == "bubbles":
            chat = angle.get("chat")
            if isinstance(chat, list) and len(chat) == 3 and all(isinstance(c, list) and len(c) == 2 for c in chat):
                story = [f"{'incoming' if d == 'in' else 'outgoing'}: {t}" for d, t in chat]
            else:
                story = [f"incoming: {_sentence(p1)}", f"incoming: {_sentence(p2)}", "outgoing: I finally checked which people-search sites were listing my details."]
        else:
            story = f"{_sentence(who)} {_sentence(p1)} {_sentence(p2)} Later I learned how much of my information people-search sites had been listing."
    copy = {"hook": hook, "sub": sub, "cta": AWARENESS[awareness]["cta"] if "cta" in slots else None, "story": story,
            "labels": list(labels or []), "awareness": awareness}
    aid = angle["id"]
    for k in ("sub", "story", "labels"):
        copy[k] = apply_word_rule(copy[k], aid)
    if aid != "spam_calls" and not re.search(r"\bscam", hook, re.I):   # a hook that already bridges spam -> scam keeps both words
        copy["hook"] = apply_word_rule(copy["hook"], aid)
    return copy


# ---------- guardrails ----------

