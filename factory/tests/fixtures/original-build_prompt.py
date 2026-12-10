def build_prompt(angle: dict, fmt: dict, persona, style: dict, hook: str, ratio: str, copy: dict, guardrails: dict, recipe=None) -> str:
    recipe = recipe or {}
    parts = []
    if persona:
        situations = persona.get("situations") or []
        moment = recipe.get("scene") or (situations[sum(map(ord, hook)) % len(situations)] if situations else None)
        pain = (angle["pains"][0] if angle.get("pains") else angle["label"]).rstrip(".")
        parts.append(f"HERO: {persona['look']}, looking {persona['emotion']}, in a natural pose that reads as someone dealing with this: {pain}.")
        props = "one or two props that hint at the problem, such as a phone face down, unopened mail or an open laptop; any phone or laptop screen in the scene is dim, out of focus or turned away, with no readable text on it."
        parts.append(f"ENVIRONMENT: {persona['setting']}; the moment: {moment}; {props}" if moment else f"ENVIRONMENT: {persona['setting']}; {props}")
    else:
        label = fmt["label"].lower()
        article = "an" if label[:1] in "aeiou" else "a"
        parts.append(f"HERO: no people and no faces; the message itself is the hero of {article} {label} ad about {angle['label'].lower()}.")
        parts.append("ENVIRONMENT: clean, uncluttered background that supports the text.")
    parts.append(f"LIGHTING AND RENDER: {style['prompt']}")
    visual = f" {recipe['visual'].strip()}" if recipe.get("visual") else ""
    parts.append(f"COMPOSITION: {ratio} frame. {fmt['layout_prompt']}{visual} Leave explicit negative space for the text and keep safe margins of at least 8%.")
    overlay = [f'headline: "{copy["hook"]}"']
    if copy.get("sub"):
        overlay.append(f'subheadline: "{copy["sub"]}"')
    story = copy.get("story")
    if isinstance(story, list):
        bubbles = []
        for s in story:
            direction, _, text = s.partition(": ") if s.startswith(("incoming: ", "outgoing: ")) else ("incoming", "", s)
            bubbles.append(f'{direction} bubble "{text}"')
        overlay.append("chat bubbles in this order: " + "; ".join(bubbles))
    elif story:
        overlay.append(f'story paragraph: "{story}"')
    if copy.get("cta"):
        overlay.append(f'small rounded button: "{copy["cta"]}"')
    for label in copy.get("labels") or []:
        overlay.append(f'label: "{label}"')
    parts.append("TEXT OVERLAY: render exactly these strings and nothing else, " + "; ".join(overlay) + ". Render the text exactly as written, correct spelling, no extra words.")
    face = ", text never over the face" if persona else ""
    parts.append(f"TYPOGRAPHY: bold sans-serif headline, high contrast against the background, clear hierarchy from headline to subheadline to button{face}.")
    parts.append(f"NEGATIVES: {guardrails['style_negatives']}, no brand names.")
    return " ".join(parts)


