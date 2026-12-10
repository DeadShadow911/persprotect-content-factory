# -*- coding: utf-8 -*-
"""Pure, deterministic prompt builder for the PersProtect static creative factory.

Combines presets (angle × format × persona × style × hook × ratio) into ONE production
image prompt in the fixed section order of the lesson meta-prompt (HERO, ENVIRONMENT,
LIGHTING & RENDER, COMPOSITION, TEXT OVERLAY, TYPOGRAPHY, NEGATIVES). No randomness.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

PRESET_DIR = Path(__file__).resolve().parent / "presets"
PREFIX_RE = re.compile(r"^[A-Z][A-Z0-9]{1,7}$")
ID_RE = re.compile(r"^[A-Z][A-Z0-9]{1,7}_\d{3,}_v\d+_(1x1|9x16|4x5|3x4)$")
DEFAULT_CTA = "Check my exposure"
WORD_RULE_ANGLES = {"scammers", "fake_sites", "identity_theft"}
NUMBER_RE = re.compile(r"\$?\d[\d,.]*\+?")
NUMBER_PAIR_RE = re.compile(r"(\$?\d[\d,]*(?:\.\d+)?\+?)(?:[\s-]+([A-Za-z][A-Za-z-]*))?")
SOURCE_LABEL_RE = re.compile(r"^\s*source\s*:", re.I)
STOP = {"the", "a", "an", "and", "or", "your", "you", "it", "is", "are", "we", "to", "of", "in", "on", "from", "they", "them", "our", "was", "were", "be"}


class GuardrailError(ValueError):
    """Raised when ad copy violates guardrails and --allow-risky is not set."""


DEFAULT_CRITERIA = {"target_cpa_usd": 80, "winner": {"min_purchases": 5, "max_cpa": 80}, "proven": {"min_purchases": 5, "max_cpa": 130},
                    "promising": {"min_purchases": 2, "max_cpa": 130}, "loser": {"min_spend_no_purchase": 150, "max_cpa_with_purchases": 150}, "explore_every": 3}


def load_presets(preset_dir: Path = PRESET_DIR) -> dict:
    out = {}
    for name in ("angles", "formats", "personas", "styles", "hooks", "guardrails", "models"):
        with open(preset_dir / f"{name}.json", encoding="utf-8") as fh:
            out[name] = json.load(fh)
    # Paragraphs share the audited bank, but are never eligible as legacy hooks.
    out['hooks'] = [h for h in out['hooks'] if h.get('route') != 'wall_text']
    # optional presets: the test criterion (winner / proven / promising / loser), the copy brief and the so-yes / so-no examples
    crit = preset_dir / "criteria.json"
    out["criteria"] = json.loads(crit.read_text(encoding="utf-8")) if crit.exists() else dict(DEFAULT_CRITERIA)
    ex = preset_dir / "style_examples.json"
    out["style_examples"] = json.loads(ex.read_text(encoding="utf-8")) if ex.exists() else []
    brief = preset_dir / "brief.txt"
    out["brief"] = brief.read_text(encoding="utf-8") if brief.exists() else ""
    for name, empty in (("scenes", {}), ("emotions", {}), ("concepts", []), ("archetypes", {}), ("vibes", {}), ("brand", {}), ("grids", {"grids": []}), ("visual_profiles", []), ("refs_map", {})):
        path = preset_dir / f"{name}.json"
        out[name] = json.loads(path.read_text(encoding="utf-8")) if path.exists() else empty
    if isinstance(out["concepts"], dict):
        library = out["concepts"]
        out["concepts"] = library["concepts"]
        out["hook_meta"] = library.get("hook_meta", {})
    if "emotions" in out["emotions"]:
        library = out["emotions"]
        out["emotions"] = library["emotions"]
        out["emotion_aliases"] = library.get("aliases", {})
    return out


# ---------- copy ----------

def _shorten(text: str, max_words: int = 12) -> str:
    words = text.split()
    if len(words) <= max_words:
        return text.rstrip(".") + "."
    return " ".join(words[:max_words]).rstrip(",;:") + "."


def _sentence(text: str) -> str:
    text = text.strip()
    return (text[0].upper() + text[1:]).rstrip(".") + ("" if text.endswith(("?", "!")) else ".") if text else ""


def _content_words(text: str) -> set:
    return {w for w in re.findall(r"[a-z']+", text.lower()) if w not in STOP and len(w) > 2}


def _drop_echo(candidate: str, hook: str) -> str:
    """Remove the sentences of a candidate line that restate the hook (3+ shared content words); keeps the level-appropriate rest."""
    hw = _content_words(hook)
    kept = [s for s in re.split(r"(?<=[.!?])\s+", candidate.strip()) if s and len(_content_words(s) & hw) < 3]
    return " ".join(kept).strip()


def apply_word_rule(text, angle_id: str):
    """Scam angles say 'scam', never 'spam' (team decision 01.10.2026). Case-insensitive, case-preserving."""
    if not text or angle_id not in WORD_RULE_ANGLES:
        return text

    def swap(m):
        w = m.group(0)
        return "SCAM" if w.isupper() else ("Scam" if w[0].isupper() else "scam")

    if isinstance(text, list):
        return [re.sub(r"\bspam\b", swap, t, flags=re.IGNORECASE) for t in text]
    return re.sub(r"\bspam\b", swap, text, flags=re.IGNORECASE)


# dossier §6: what the copy must do at each awareness level, and the CTA that matches the first quiz screen
AWARENESS = {
    "UA": {"label": "Unaware", "cta": "Take the free check"},
    "PA": {"label": "Problem aware", "cta": "Take the free check"},
    "SA": {"label": "Solution aware", "cta": "See your real result first"},
    "PrA": {"label": "Product aware", "cta": "Try it, 30-day money-back"},
    "MA": {"label": "Most aware", "cta": "Try it, 30-day money-back"},
}
SA_SUB = "Blocking hides one caller. We ask the sites that sell your number to take it down, and re-check every 30 days."
PRA_SUB = "See your real result before you pay. Removal requests filed for you, re-checked every 30 days."


def make_copy(angle: dict, hook: str, persona, slots: list, story_style: str = "paragraph", labels=None, awareness: str = "PA", sub_override=None, preserve_punctuation=False) -> dict:
    """{hook, sub, cta, story, labels, awareness}. sub depends on the awareness level (reveal / promise / differentiation / proof),
    never echoes the hook; story is a paragraph or 3 chat bubbles (list); labels are the format's fixed captions.
    No disclaimer caption on creatives (Max 02.10.2026): the free step is only ever described as an email check."""
    def sentence(text):
        if preserve_punctuation:
            return _sentence(text)
        text = text.strip()
        return (text[0].upper() + text[1:]).rstrip(".") + "." if text else ""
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
        elif awareness == "MA":
            candidate = angle.get('ma_sub') or angle.get('pra_sub') or PRA_SUB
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
                story = [f"incoming: {sentence(p1)}", f"incoming: {sentence(p2)}", "outgoing: I finally checked which people-search sites were listing my details."]
        else:
            story = f"{sentence(who)} {sentence(p1)} {sentence(p2)} Later I learned how much of my information people-search sites had been listing."
    copy = {"hook": hook, "sub": sub, "cta": AWARENESS[awareness]["cta"] if "cta" in slots else None, "story": story,
            "labels": list(labels or []), "awareness": awareness}
    if awareness=='MA' and 'cta' in slots:copy['cta']=angle.get('ma_cta') or AWARENESS['MA']['cta']
    aid = angle["id"]
    for k in ("sub", "story", "labels"):
        copy[k] = apply_word_rule(copy[k], aid)
    if aid != "spam_calls" and not re.search(r"\bscam", hook, re.I):   # a hook that already bridges spam -> scam keeps both words
        copy["hook"] = apply_word_rule(copy["hook"], aid)
    return copy


# ---------- guardrails ----------

def _texts(copy: dict) -> list:
    out = []
    for k, v in copy.items():
        if k == "tiles":
            for tile in v or []:
                out.extend([tile["title"], *tile["lines"]])
            continue
        if k == "awareness":
            continue
        if isinstance(v, list):
            out.extend(x for x in v if x)
        elif v:
            out.append(v)
    return out


def allowed_number_sources(angle: dict, persona) -> list:
    """Preset-authored strings whose numbers are legitimate in copy: proof points, the angle's own lines, the persona's dramatized story."""
    out = list(angle.get("proof_points") or [])
    out += [angle.get(k) or "" for k in ("reveal", "short_promise", "promise", "sa_sub", "pra_sub")]
    out += [SA_SUB, PRA_SUB]
    if persona:
        out += [persona.get("story_context") or ""] + list(persona.get("situations") or [])
    return [x for x in out if x]


def _number_pairs(text: str) -> set:
    """Numbers with the word they qualify: '30 days' and '30 customers' are different claims."""
    return {(m.group(1), (m.group(2) or "").lower()) for m in NUMBER_PAIR_RE.finditer(text)}


def check_guardrails(copy: dict, hook_text: str, guardrails: dict, proof_points: list, allow_risky: bool) -> list:
    """Brands and forbidden claims (case-insensitive; a 'Source:' attribution label is exempt) and numbers outside the hook / preset lines
    (judged with the word they qualify) block the plan unless allow_risky."""
    flags: list = []
    texts = _texts(copy)
    joined = " ".join(texts)
    # only a label may carry an attribution: "Source: FBI IC3" is exempt, a headline starting with "Source:" is not
    no_source = " ".join(t for t in texts if not (t in (copy.get("labels") or []) and SOURCE_LABEL_RE.match(t)))
    for brand in guardrails.get("forbidden_brands", []):
        acronym = len(brand) <= 4 and brand.isupper()   # UPS, IRS, SSA: only as written, so "ups and downs" and "follow-ups" stay English
        if re.search(rf"(?<![A-Za-z0-9]){re.escape(brand)}(?:s|'s|ed|ing|d)?(?![A-Za-z0-9])", no_source, flags=0 if acronym else re.IGNORECASE):
            flags.append(f"brand:{brand}")
    for claim in guardrails.get("forbidden_claims", []):
        if claim.lower() in no_source.lower():
            flags.append(f"claim:{claim}")
    allowed_pairs = _number_pairs(hook_text) | _number_pairs(" ".join(proof_points))
    for num, word in _number_pairs(joined):
        if (num, word) not in allowed_pairs and f"number:{num}" not in flags:
            flags.append(f"number:{num}")
    if flags and not allow_risky:
        raise GuardrailError(f"Copy violates guardrails ({', '.join(flags)}); re-run with --allow-risky to keep it with risk flags.")
    return flags


# ---------- prompt ----------

def build_prompt(angle: dict, fmt: dict, persona, style: dict, hook: str, ratio: str, copy: dict, guardrails: dict, recipe=None, scene=None, emotion=None, prompt_rev=1, refs=None, disclosure=None) -> str:
    recipe = recipe or {}
    parts = []
    if persona:
        situations = persona.get("situations") or []
        moment = (scene or {}).get("moment") or recipe.get("scene") or (situations[sum(map(ord, hook)) % len(situations)] if situations else None)
        pain = (angle["pains"][0] if angle.get("pains") else angle["label"]).rstrip(".")
        if emotion:
            parts.append(f"HERO: {persona['look']}, {emotion['face']}, {emotion['body']}, dealing with this: {pain}.")
        else:
            parts.append(f"HERO: {persona['look']}, looking {persona['emotion']}, in a natural pose that reads as someone dealing with this: {pain}.")
        props = "one or two props that hint at the problem, such as a phone face down, unopened mail or an open laptop; any phone or laptop screen in the scene is dim, out of focus or turned away, with no readable text on it."
        parts.append(f"ENVIRONMENT: {persona['setting']}; the moment: {moment}; {props}" if moment else f"ENVIRONMENT: {persona['setting']}; {props}")
    else:
        label = fmt["label"].lower()
        article = "an" if label[:1] in "aeiou" else "a"
        parts.append(f"HERO: no people and no faces; the message itself is the hero of {article} {label} ad about {angle['label'].lower()}.")
        parts.append(f"ENVIRONMENT: {scene['still_life']}" if scene and scene.get("still_life") else "ENVIRONMENT: clean, uncluttered background that supports the text.")
    parts.append(f"LIGHTING AND RENDER: {style['prompt']}")
    visual = f" {recipe['visual'].strip()}" if recipe.get("visual") else ""
    if scene and scene.get("visual"):
        visual += f" {scene['visual'].strip()}"
    layout = _disclosure_instructions(fmt['layout_prompt'], copy) if disclosure is not None or prompt_rev >= 2 else fmt['layout_prompt']
    parts.append(f"COMPOSITION: {ratio} frame. {layout}{visual} Leave explicit negative space for the text and keep safe margins of at least 8%.")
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
    return finish_prompt(" ".join(parts), prompt_rev, refs)


def build_concept_prompt(presets: dict, snapshot: dict) -> str:
    if snapshot.get('comparison'):
        from comparisons import render
        return render(presets, snapshot)
    if snapshot.get('surface'):
        from surfaces import render
        return render(presets, snapshot)
    if snapshot.get('diagnostic'):
        from diagnostics import render
        return render(presets, snapshot)
    if snapshot.get('hero_setting'):
        from hero_staging import render
        return render(presets, snapshot)
    if snapshot.get('static_execution') == 41:
        from static_format_plan import prompt
        return prompt(presets, snapshot)
    if snapshot.get('broll_image'):
        from broll_refs import verify_graph
        c=snapshot['broll_image']; g=verify_graph(c['graph'])
        return next(n['prompt'] for n in g['nodes'] if n['id']==c['node'])
    if snapshot.get('ugc_image'):
        from ugc_images import verify_plan
        c=snapshot['ugc_image']; p=verify_plan(c['plan'])
        return next(n['prompt'] for n in p['nodes'] if n['id']==c['node'])
    if snapshot.get('physical_hook'):
        from physical_hook import image_prompt
        return image_prompt(snapshot['physical_hook'])
    if snapshot.get('emotion_hook'):
        from emotion_hook import image_prompt
        return image_prompt(snapshot['emotion_hook'])
    """Render only the resolved snapshot; recipes and persona environments never enter here."""
    if snapshot.get('prompt_rev') == 3:
        return build_concept_prompt_v3(presets, snapshot)
    if snapshot.get('ordinary_prompt_inputs'):
        return build_prompt(**snapshot['ordinary_prompt_inputs'], prompt_rev=snapshot.get('prompt_rev', 1), refs=snapshot.get('refs'), disclosure=snapshot.get('disclosure'))
    if snapshot.get("grid_recipe"):
        return build_grid_prompt(presets, snapshot)
    angle = presets["angles"][snapshot["angle"]]
    fmt = presets["formats"][snapshot["format"]]
    persona = presets["personas"].get(snapshot["persona"])
    emotion = presets["emotions"].get(snapshot["emotion"])
    scene = presets["scenes"][snapshot["scene"]]
    from concepts import effective_medium, uses_new_controls
    controlled = uses_new_controls(presets, snapshot)
    archetype = presets.get("archetypes", {}).get(snapshot.get("archetype"), {})
    medium = effective_medium(presets, snapshot)
    illustrated = medium != "photo"
    copy = snapshot["copy"]
    parts = []
    if persona:
        role = emotion["arc_role"]
        context = scene.get("hero_context") or (f"after {angle['after_context']}, now {emotion['label'].lower()}"
                   if role == "after" else f"during {angle['before_context']}")
        parts.append(f"HERO: {persona['look_neutral']}, {emotion['face']}, {emotion['body']}, {context}.")
        additions = [archetype.get("prompt"), presets.get("vibes", {}).get(snapshot.get("vibe"), {}).get("prompt")]
        if any(additions):
            parts[-1] += " " + " ".join(x for x in additions if x) + " Synthetic adult face with no celebrity likeness."
    else:
        if controlled and archetype.get("person") == "none":
            parts.append(f"HERO: no people; {scene['hero_object']} is the central subject of this {fmt['label'].lower()} ad about {angle['label'].lower()}.")
        else:
            parts.append(f"HERO: no people; the message is the central subject of this {fmt['label'].lower()} ad about {angle['label'].lower()}.")
        if archetype.get("prompt") and not (controlled and archetype.get("person") == "none"):
            parts[-1] += " " + archetype["prompt"]
    screen = (f"SCREEN: any phone screen shows only the generic words '{scene['screen_text']}' and nothing else readable"
              if scene.get("screen_text") and snapshot.get('prompt_rev', 1) == 1 else "SCREEN: no readable text on any screen")
    cast = "; the hero and an adult granddaughter" if persona and scene["cast"] == "hero+granddaughter" else ""
    location = scene.get("location_illustrated", scene["location"]) if illustrated else scene["location"]
    props = scene.get("props_illustrated", scene["props"]) if illustrated else scene["props"]
    moment = scene.get("moment_illustrated", scene["moment"]) if illustrated else scene["moment"]
    if not persona:
        moment = scene.get("moment_object", moment)
        props = scene.get("props_object_illustrated" if illustrated else "props_object", props)
    location = _overlay_instructions(location, copy)
    if snapshot.get('formula_ast') and not copy.get('sub'):
        location = location.replace('beneath the supporting line', 'beneath the supplied overlay')
    moment = _overlay_instructions(moment, copy)
    props = [_overlay_instructions(prop, copy) for prop in props
             if copy.get('cta') or not re.search(r'\bbutton\b', prop, re.I)]
    medium_note = ("; rendering: flat shapes, generic icons and solid colours" if medium == "ui" else
                   "; rendering: simple flat objects with solid colour fills" if medium == "illustration" else "")
    parts.append(f"ENVIRONMENT: {location}{medium_note}; the moment: {moment}; props: {', '.join(props)}{cast}; {screen}.")
    render_style = archetype.get("render_prompt") or presets['styles'][snapshot['style']]['prompt']
    if controlled and not archetype.get("render_prompt"):
        render_style = presets['styles'][snapshot['style']].get('concept_prompt', render_style)
    if snapshot.get('brand') == 'on':
        render_style = render_style.replace('generic system fonts and ', '')
    parts.append(f"LIGHTING AND RENDER: {render_style}")
    layout = fmt.get("layout_prompt_concept", fmt["layout_prompt"])
    if snapshot["format"] == "before_after":
        panels = scene.get("panels_illustrated", scene["panels"]) if illustrated else scene["panels"]
        layout += _panel_instructions(panels, copy)
    visual_key = "visual_person" if persona else "visual_object"
    visual = scene.get(visual_key + "_illustrated", scene[visual_key]) if illustrated else scene[visual_key]
    if snapshot.get("text_density"):
        density_visual_key = "density_visual" if persona else "density_visual_object"
        visual = scene.get(density_visual_key + ("_illustrated" if illustrated else ""), visual)
    if persona and (snapshot.get("text_side") or snapshot.get("framing")):
        layout = fmt["controlled_layout"]
        if snapshot.get("framing"):
            visual = scene.get("controlled_visual_illustrated" if illustrated else "controlled_visual", visual)
            visual = f"Use {snapshot['framing'].replace('_', '-')} framing. {visual}"
        if snapshot.get("text_side"):
            # Replace only the authored headline-position clause; staging props remain.
            visual = re.sub(r"and the headline above the head", "", visual)
            visual = visual.replace("and the window outside the crop", "with the window inside the scene")
            kept = {'headshot': 'the whole head and shoulders', 'half_body': 'the head, torso and required hands', 'full_body': 'the whole silhouette'}.get(snapshot.get('framing'), 'the head and body')
            layout += f" Place the hero away from the {snapshot['text_side']} text area; extended negative space inside the scene on the {snapshot['text_side']}, {kept} kept inside the frame."
    if snapshot.get("text_density"):
        if not (snapshot.get("text_side") or snapshot.get("framing")):
            layout = fmt.get("density_layout", layout)
            if snapshot["format"] == "before_after":
                # The panel descriptions belong to staging, not copy density.
                layout = fmt.get("layout_prompt_concept", fmt["layout_prompt"])
                layout += _panel_instructions(panels, copy)
        layout += " Arrange only the supplied overlay slots with generous readable spacing."
    profile = snapshot.get("visual_profile")
    if profile:
        layout = profile["layout"]
        layout += " Place the hero away from the bottom text area; extended negative space inside the scene on the bottom, the head, torso and required hands kept inside the frame."
    if 'disclosure' in snapshot or snapshot.get('prompt_rev', 1) >= 2:
        layout, visual = (_disclosure_instructions(text, copy) for text in (layout, visual))
    layout, visual = (_overlay_instructions(text, copy) for text in (layout, visual))
    if controlled:
        layout, visual = (_prose(text) for text in (layout, visual))
    parts.append(f"COMPOSITION: {snapshot['ratio']} frame. {layout} {visual} Leave explicit negative space for the text and keep safe margins of at least 8%.")
    overlay = [f'headline: "{copy["hook"]}"']
    if snapshot.get("editorial_focus"):
        overlay.append("Internal semantic graphic focus: " + snapshot["editorial_focus"] + "; represent this category with nontext icon shapes and redacted nontext graphic lines in the fixed contact card, not printed field labels. No invented real personal data, breach counts, search results, scanner scores or we-found-you claim. Internal funnel boundary: free check means known email breaches only, never phone, address or profile lookup; do not print this instruction or an unsolicited disclaimer.")
    if snapshot.get('formula_ast') and copy.get('panel_labels'):
        overlay.extend(f'{side} panel label: "{text}"' for side, text in zip(('left', 'right'), copy['panel_labels']))
    if copy.get("sub"):
        overlay.append(f'subheadline: "{copy["sub"]}"')
    if copy.get("explain"):
        overlay.append("product explanation in these lines: " + "; ".join('"' + line + '"' for line in copy["explain"]))
    if copy.get("bullets"):
        overlay.append("benefit bullets in this order: " + "; ".join('"' + line + '"' for line in copy["bullets"]))
    story = copy.get("story")
    if isinstance(story, list) and (fmt.get("story_style") == "paragraph" or snapshot.get("text_density") == "story"):
        overlay.append('story paragraph: "' + " ".join(story) + '"')
    elif isinstance(story, list):
        bubbles = []
        for line in story:
            direction, _, text = line.partition(": ") if line.startswith(("incoming: ", "outgoing: ")) else ("incoming", "", line)
            bubbles.append(f'{direction} bubble "{text}"')
        overlay.append("chat bubbles in this order: " + "; ".join(bubbles))
    elif story:
        overlay.append(f'story paragraph: "{story}"')
    if copy.get("cta"):
        overlay.append(f'small rounded button: "{copy["cta"]}"')
    overlay.extend(f'label: "{label}"' for label in copy.get("labels") or [])
    parts.append("TEXT OVERLAY: on the overlay only, render exactly these strings and nothing else, " + "; ".join(overlay) + ". Render the text exactly as written, correct spelling, no extra words.")
    face = ", text never over the face" if persona else ""
    if snapshot.get("brand") == "on":
        brand = presets["brand"]
        button = f"; CTA button: {brand['cta_button']}" if copy.get('cta') else ''
        font = profile["headline_font"] if profile else brand["headline_font"]
        parts.append(f"TYPOGRAPHY: {font}; palette: {brand['palette']}{button}; high contrast, clear hierarchy{face}.")
    elif controlled or not copy.get('sub') or not copy.get('cta'):
        hierarchy = ['headline'] + [name for key, name in (('sub', 'subheadline'), ('explain', 'explanation'), ('bullets', 'bullets'), ('story', 'story'), ('cta', 'button'), ('labels', 'labels')) if copy.get(key)]
        parts.append(f"TYPOGRAPHY: bold sans-serif headline, high contrast against the background, clear hierarchy from {' to '.join(hierarchy)}{face}.")
    else:
        parts.append(f"TYPOGRAPHY: bold sans-serif headline, high contrast against the background, clear hierarchy from headline to subheadline to button{face}.")
    brand_negative = "no brand names."
    # Exact registered own-brand CTA only; forbidden brands and copy lint are unchanged.
    if snapshot.get("brand") == "on" and copy.get("cta") == "Take the free check with PersProtect.":
        brand_negative = "no unrequested brand names; render PersProtect only as written in the supplied CTA."
    parts.append(f"NEGATIVES: {presets['guardrails']['style_negatives']}, {brand_negative}")
    if controlled:
        parts = [''.join(piece if index % 2 else
                         re.sub(r'(^[A-Z ]+: |[.!?]\s+)([a-z])', lambda m: m[1] + m[2].upper(), piece)
                         for index, piece in enumerate(re.split(r'("[^"]*")', part))) for part in parts]
    return finish_prompt(" ".join(parts), snapshot.get('prompt_rev', 1), snapshot.get('refs'))


def build_concept_prompt_v3(presets, snapshot):
    """Separate renderer. Rev1/2 remain frozen; rev3 starts with every rev2 protection."""
    from copy import deepcopy
    if snapshot.get('edit_prompt'):
        return snapshot['edit_prompt']
    if snapshot.get('compose_method')=='compose':
        from lessons_static import compose_prompt
        return compose_prompt(presets,snapshot)
    legacy = deepcopy(snapshot)
    legacy['prompt_rev'] = 2
    profile = snapshot.get('exploration_profile') or {}
    if snapshot.get('composition_mode') == 'layout_ref':
        legacy['framing'] = legacy['text_side'] = None
    prompt = build_concept_prompt(presets, legacy)
    # The TYPOGRAPHY section owns the font in rev3, including brand=on.
    prompt = prompt.replace('generic system fonts and ', '')
    if profile.get('wardrobe_prompt') and snapshot.get('persona'):
        prompt=prompt.replace('ENVIRONMENT:', 'Wardrobe: '+profile['wardrobe_prompt']+' ENVIRONMENT:',1)
    if profile.get('lighting'):
        prompt=prompt.replace('COMPOSITION:', 'Light direction: '+profile['lighting']+'. Camera: '+profile.get('camera','DSLR')+'. COMPOSITION:',1)
    typography = profile.get('typography') if snapshot.get('brand') != 'on' else None
    if typography:
        # TYPOGRAPHY owns the font; LIGHTING retains camera, light and render palette.
        prompt = re.sub(r'TYPOGRAPHY: .*?(?=QUALITY:|REFERENCE IMAGES:|NEGATIVES:)',
                        'TYPOGRAPHY: ' + typography.rstrip('.') + '; high contrast and readable hierarchy. ', prompt, count=1)
    hierarchy = ['hook'] + [name for name in ('sub', 'explain', 'bullets', 'story', 'cta') if snapshot.get('copy', {}).get(name)]
    placement=('Place all supplied text inside the text container as on Image 1, never on faces, hands or busy backgrounds. '
               if snapshot.get('composition_mode')=='layout_ref' else
               'Place all supplied text in the empty zone of the scene, never on faces, hands or busy backgrounds. ')
    rule = placement + 'Use a clear ' + ' → '.join(hierarchy) + ' hierarchy; this is a paid social ad, not a poster.'
    if snapshot.get('copy', {}).get('bullets'):
        rule += ' Present the supplied benefits as readable bullets.'
    # Normalize renderer prose, preserving the exact supplied overlay strings.
    prompt=prompt.replace('QUALITY:', rule + ' QUALITY:', 1)
    direction=snapshot.get('research_direction',{})
    if direction.get('persona_reasoning'):
        # Source quotations can contain indentation. This is internal reasoning,
        # not an overlay string; normalize its spacing before joining renderer prose.
        reasoning=re.sub(r' {2,}', ' ',json.dumps(direction['persona_reasoning'],ensure_ascii=False))
        prompt+=' INTERNAL PERSONA REASONING (context only, no additional visible copy): '+reasoning
    if direction:
        staging='RESEARCH STAGING (not visible copy): '
        if direction.get('emotional_arc'):staging+='Use this emotional arc in the facial performance: '+direction['emotional_arc']+'. No promised product outcome. '
        if direction.get('metaphor'):staging+='Visual metaphor, only within the existing scene: '+direction['metaphor']+'. No extra labels or visible text. '
        prompt+=' '+staging
    if snapshot.get('execution_controls_version')==41:
        from static_explore_controls import profile_font
        prompt=profile_font(prompt,snapshot)
    if profile.get('text_layout') or profile.get('typography_profile'):
        from static_explore_controls import prompt_controls
        prompt=prompt_controls(prompt,snapshot)
    return ''.join(piece if index%2 else re.sub(r'\s+',' ',piece)
                   for index,piece in enumerate(re.split(r'("[^"]*")',prompt))).strip()


def _overlay_instructions(text, copy):
    """Condition authored staging clauses on the strings that can actually be drawn."""
    if not copy.get('cta'):
        text = re.sub(r'\s*and place one button beneath them', '', text, flags=re.I)
        text = re.sub(r',?\s*(?:and|with) (?:a separate|one|a) button(?: beneath the supporting line| beneath them| beneath| at the bottom)?', '', text, flags=re.I)
        text = re.sub(r'\s*(?:Keep|place) one button at the bottom and ', 'Keep ', text, flags=re.I)
        text = re.sub(r'\s*and for the button below them', '', text, flags=re.I)
        text = re.sub(r'\s*and (?:a |the )?(?:CTA|button)\b', '', text, flags=re.I)
    if not copy.get('sub'):
        text = re.sub(r'\s*(?:and|with) (?:one |the )?(?:supporting line|supporting copy|supporting text|subheadline)\b', '', text, flags=re.I)
    if not copy.get('story'):
        text = re.sub(r'\s*with the first-person story as a readable paragraph', '', text, flags=re.I)
    if 'Removal requested' not in copy.get('labels', []):
        text = re.sub(r'\s*with a separate Removal requested stamp', '', text, flags=re.I)
    return text


def _disclosure_instructions(text, copy):
    """Keep legacy instructions verbatim when their labels were explicitly supplied."""
    labels = copy.get('labels') or []
    if 'Dramatization' not in labels:
        text = re.sub(r'\s*A small label Dramatization (?:sits|appears) in a corner, clearly readable\.', '', text)
    if 'BEFORE' not in labels:
        text = text.replace(' under the label BEFORE', '')
    if 'AFTER' not in labels:
        text = text.replace(' under the label AFTER', '')
    if 'Removal requested' not in labels:
        text = text.replace(' and stamped Removal requested', '')
    if 'Illustrative example' not in labels:
        text = text.replace('The comparison is an illustrative example of the service, not a real personal result.',
                            'The comparison depicts the service, not a real personal result.')
    return text


def _panel_instructions(panels, copy):
    labels = copy.get('labels', [])
    parts = []
    for side in ('left', 'right'):
        caption = f" under '{panels[side + '_label']}'" if panels[side + '_label'] in labels else ''
        parts.append(f" {side.title()} panel{caption}: {panels[side]}.")
    if panels.get('stamp') in labels:
        parts.append(f" The right panel has the illustrative stamp '{panels['stamp']}'.")
    return ''.join(parts)


def _prose(text):
    """Single safe-margin owner and complete capitalized controlled sentences."""
    text = re.sub(r'Keep all text and essential details within safe margins of at least 8% on every edge\.', '', text, flags=re.I)
    text = re.sub(r'(?:\s+and |\s+with |,?\s*(?:keeping|keep|and keep) |;\s*)safe margins of at least 8%(?: on every edge)?\.', '.', text, flags=re.I)
    text = re.sub(r'\.\.+', '.', text)
    text = re.sub(r'\s+([,.])', r'\1', text).strip(' ,;')
    text = re.sub(r'(^|[.!?]\s+)([a-z])', lambda m: m[1] + m[2].upper(), text)
    return text.rstrip('.') + '.' if text else ''


def ratio_token(ratio: str) -> str:
    return ratio.replace(":", "x")


GRID_OPENING = "Using the following concept, create a mobile-first vertical Pinterest infographic (1080x1920). Divide the layout into distinct sections matching each category. Place the main headline at the top and the subheadings with their bullet points in their own blocks. Each block must look zoom-worthy; keep copy punchy; use icons only if they clarify. Render all text exactly as written, in clean friendly sans-serif, large and readable, US English."
GRID_NEGATIVES = "No government/agency/Medicare imagery; no official forms, registries or agency-looking documents. Any calendar, list or number sequence must be plausible and non-repeating. Icon and visual cues are staging, never extra text."

QUALITY = 'QUALITY: a polished paid social ad, not a generic poster; one clear focal point; every overlay string readable on a phone screen at feed size.'
TEXT_NEGATIVE = 'no readable text anywhere except the TEXT OVERLAY strings: papers, documents, screens, phones, calendars, signs and labels in the scene stay blank, blurred or abstract; never invent names, phone numbers, emails, addresses, dates or prices; no repeated words; no text over hands, faces or busy high-detail areas.'
REFERENCE_SENTENCES = {
    'layout': 'Image {n} is a LAYOUT reference: follow its composition, element placement, spacing and visual hierarchy only. Do not copy its text, logos, brand marks, people or product.',
    'style': 'Image {n} is a STYLE reference: match its color palette, lighting, rendering and typographic feel only. Do not copy its text, logos, layout details or people.',
    'identity': 'Image {n} is the CHARACTER reference: keep this exact person identical (face, hairstyle, age, skin tone, body type); change only pose, expression, wardrobe and scene as described.',
}


def reference_section(refs):
    return 'REFERENCE IMAGES: ' + ' '.join(REFERENCE_SENTENCES[r['role']].format(n=i) for i, r in enumerate(refs, 1))


LAYOUT_COMPOSITION = ('COMPOSITION: {ratio} frame. Copy the layout of Image {n}: the position and size of the person, the container '
                      'that holds the text (card, plate, panel or bubble), the button, the empty space and the reading order. Place the '
                      'TEXT OVERLAY strings inside that container where Image {n} has its text; keep safe margins of at least 8%.')


def layout_composition(prompt, refs):
    """A LAYOUT reference replaces the carrier's own composition text: otherwise the generator follows the written layout and
    ignores the image (live run 06.10: a competitor 'reply card over portrait' came out as the carrier's kitchen with text right)."""
    n = next((i for i, r in enumerate(refs or [], 1) if r.get('role') == 'layout'), None)
    if not n:
        return prompt
    def swap(m):
        return LAYOUT_COMPOSITION.format(ratio=m.group(1), n=n) + ' '
    return re.sub(r'COMPOSITION: (\S+) frame\..*?(?=TEXT OVERLAY:)', swap, prompt, count=1, flags=re.S)


def finish_prompt(prompt, prompt_rev=1, refs=None):
    if prompt_rev == 3:
        return finish_prompt(prompt, 2, refs)
    prompt = layout_composition(prompt, refs)
    additions = ([QUALITY] if prompt_rev == 2 else []) + ([reference_section(refs)] if refs else [])
    if additions:
        prompt = prompt.replace('NEGATIVES:', ' '.join(additions) + ' NEGATIVES:', 1)
    if prompt_rev == 2:
        prompt += ' ' + TEXT_NEGATIVE
    return prompt


def build_grid_prompt(presets, snapshot):
    if snapshot.get('prompt_rev') == 3:
        from copy import deepcopy
        legacy = deepcopy(snapshot)
        legacy['prompt_rev'] = 2
        return build_grid_prompt(presets, legacy)
    g, cp = snapshot['grid_recipe'], snapshot['copy']
    opening = GRID_OPENING
    if snapshot['ratio'] == '4:5':
        opening = opening.replace('vertical Pinterest infographic (1080x1920)', 'portrait Pinterest infographic (1080x1350)')
        opening += ' Use a compact 2x2 grid plus a dominant full-width final tile, with generous readable text zones; keep every supplied string unchanged.'
    look = g['look']
    sections = [opening, look['tile_style'] + '\n' + look['background'],
                look['headline_prefix'] + '"' + cp['hook'] + '"']
    if g.get('lesson39'):
        from lessons_grids import effective_look
        active=effective_look(g)
        sections.insert(1,'ART DIRECTION: '+ '; '.join(k+': '+str(active[k]) for k in
            ('composition','style','palette','emotion','tone','typography','icon_style','headline_style'))+'.')
    cards = []
    for i, (tile, text) in enumerate(zip(g['tiles'], cp['tiles']), 1):
        prefix = tile.get('prompt_prefix', f"CARD {i}" + (' (largest, bottom, teal light)' if tile['dominant'] else '') + ' — title ')
        cue = tile.get('prompt_cue', ' + ' + tile['icon'] + '. Text: ')
        cards.append(prefix + '"' + text['title'] + '"' + cue + ' / '.join('"' + line + '"' for line in text['lines']) + ' Visual: ' + tile['visual'] + '.')
    sections += ['\n'.join(cards), 'CTA button at the very bottom: ' + presets['brand']['cta_button'].replace('solid #', 'solid teal #') + ' "' + cp['cta'] + '".',
                 'Rules: ' + g.get('golden_rules', 'no logos or brand names, no prices, no extra text besides what is written above. Strong hierarchy, high contrast, generous margins, no clutter.') + ' ' + GRID_NEGATIVES + ' Brand palette: ' + presets['brand']['palette'] + '.']
    if g.get('lesson39'):
        sections=[s.replace('Brand palette: '+presets['brand']['palette'], 'Scene palette: '+active['palette']+'; CTA brand color only') for s in sections]
    if cp.get('labels'):
        sections.insert(-1, 'Visible disclosure: ' + ' / '.join('"' + s + '"' for s in cp['labels']) + '.')
    if snapshot.get('prompt_rev', 1) == 2:
        sections.append(QUALITY)
    if snapshot.get('refs'):
        sections.append(reference_section(snapshot['refs']))
    if snapshot.get('prompt_rev', 1) == 2:
        negative = TEXT_NEGATIVE
        allowed = g.get('prop_text', [])
        if allowed:
            negative = negative.replace('the TEXT OVERLAY strings:', 'the supplied headline, tile and CTA strings and ONLY these authored prop strings (' + '; '.join('"' + s + '"' for s in allowed) + '):')
            negative = negative.replace('in the scene stay blank', 'elsewhere in the scene stay blank')
            negative = negative.replace('never invent names', 'beyond those exact prop strings, never invent names')
        sections.append('NEGATIVES: ' + negative)
    return '\n\n'.join(sections)
