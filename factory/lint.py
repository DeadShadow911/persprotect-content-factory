"""Offline compliance gate for rendered factory copy (dossier rules; hardened 02.10.2026 after the Codex review).

Every rule is a block unless noted; a winner/signal/test hook keeps its wording with a warning only for the word list.
Creatives carry no disclaimer caption (Max 02.10.2026), so nothing here checks or asks for one.
Rules read their patterns from presets/guardrails.json so a preset change needs no code change.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

PRESETS = Path(__file__).resolve().parent / "presets"
FIELDS = ("hook", "sub", "story", "cta", "labels", "tiles")
CALL_WORDS = re.compile(r"\b(?:calls?|callers?|calling|called|rang|rings?|ringing|robocalls?|voicemails?|dialed|phone\s+calls?)\b", re.I)
NEGATION = re.compile(r"\b(?:can't|cannot|can\s+not|won't|will\s+not|don't|do\s+not|doesn't|does\s+not|never|no\s+one|nobody|not|isn't|aren't|wasn't|weren't|without)\b", re.I)
DENIAL = re.compile(r"\b(?:never|don't|do\s+not|won't|cannot|can't|no\s+one\s+can|nobody\s+can|nobody\s+will|we\s+don't)\s+(?:promise|claim|say|guarantee|pretend|tell|suggest|expect)\b", re.I)
CLAUSE_SPLIT = re.compile(r"[:;,]|\s[-–—]\s")
FREE_RE = re.compile(r"\bfree\b|\bno\s+cost\b|\bat\s+no\s+charge\b|\bcosts?\s+nothing\b|\bfree\s+of\s+charge\b|\bcomplimentary\b|\bwithout\s+paying\b|\bfor\s+nothing\b", re.I)
NUMWORDS = r"(?:one|two|three|four|five|six|seven|eight|nine|ten|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|billion|dozens?|\d[\d,.]*)"
# statistics and social proof always need a source; "hundreds of calls" in a story is scale, not a statistic
STAT_RE = re.compile(r"\b(?:millions?|billions?|percent|stars?)\b|%|\b" + NUMWORDS + r"\s+(?:of|in|out\s+of)\s+(?:every\s+)?" + NUMWORDS + r"\b"
                     r"|\b" + NUMWORDS + r"\s+(?:happy\s+|satisfied\s+|real\s+)?(?:customers?|members?|users?|people|reviews?|clients?|subscribers?|families|ratings?|americans)\b", re.I)
SCALE_RE = re.compile(r"\b(?:hundreds?|thousands?)\b", re.I)
SUPERLATIVE = re.compile(r"\b(?:costliest|biggest|largest|highest|lowest|fastest|safest|strongest|smartest|easiest|cheapest|simplest|best|"
                         r"most\s+(?:common|reported|frequent|expensive|trusted|reliable|effective|complete|popular|advanced)|#\s?1|number\s+one|leading|top[\s-]rated|"
                         r"(?:the|first\s+and)\s+only)\b", re.I)
STORY_VERBS = (r"(?:used|checked|almost|found|kept|paid|got|was|were|had|thought|didn't|never|finally|searched|lost|wired|answered|blocked|ignored|signed|"
               r"subscribed|joined|learned|realized|realised|tried|called|asked|told|saw|noticed|moved|opened|received|sent|stopped|started|decided|discovered|woke|fell|knew)")
STORY_RE = re.compile(r"\bI\s+" + STORY_VERBS + r"\b|\bwe\s+" + STORY_VERBS.replace("didn't|never|", "") + r"\b|\bmy\s+(?:listings?|name|number|mom|dad|grandma|grandpa|grandson|granddaughter|husband|wife|address|email|phone|savings)\b"
                      r"|\b(?:she|he|they|mom|dad|grandma|grandpa|my\s+\w+)\s+" + STORY_VERBS + r"\b", re.I)
STORY_TYPES = {"story", "story_irony"}
UNSURE = re.compile(r"\b(?:whether|if|may|might|could|can't\s+tell|cannot\s+tell|not\s+sure|unsure|probably|likely|often|usually|"
                    r"sometimes|chances\s+are|no\s+way\s+to\s+know|we\s+don't\s+know)\b", re.I)
SCOPE_WORDS = re.compile(r"\b(?:phone|telephone|mobile|cell|landline|numbers?|address(?:es)?|who\s+sells|sites?|listings?|brokers?|dark\s+web|ssn|social\s+security|names?|relatives|callers?)\b", re.I)
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
SOFT_SIGNALS = {"winner", "signal", "test"}


def strings(value, where):
    if isinstance(value, str):
        yield where, value
    elif isinstance(value, list):
        for i, child in enumerate(value):
            yield from strings(child, f"{where}[{i}]")
    elif isinstance(value, dict):
        for key, child in value.items():
            yield from strings(child, f"{where}.{key}")


def sentence_of(text: str, pos: int) -> str:
    """The sentence of `text` that contains character position `pos`."""
    start = 0
    for s in SENTENCE_SPLIT.split(text.strip()):
        idx = text.find(s, start)
        if idx <= pos < idx + len(s):
            return s
        start = idx + len(s)
    return text


def _first_match(patterns, scan):
    for pattern in patterns or []:
        m = re.search(pattern, scan, re.I)
        if m:
            return m
    return None


def sentence_spans(text):
    out, start = [], 0
    for s in SENTENCE_SPLIT.split(text.strip()):
        idx = text.find(s, start)
        out.append((idx, s))
        start = idx + len(s)
    return out


def negated_before(sent: str, pos: int) -> bool:
    """True when the claim at `pos` is denied in its own clause: a negation within two words before it ('we can't stop every call'),
    or a denial verb earlier in the clause ('we never promise that calls will stop'). 'Do not wait: get free removal' is a promise:
    the colon starts a new clause. The window is four words so 'we cannot take you off the lists' covers 'off the lists' too."""
    clause = CLAUSE_SPLIT.split(sent[:pos])[-1]
    if DENIAL.search(clause):
        return True
    words = re.findall(r"[A-Za-z']+", clause)
    return bool(NEGATION.search(" ".join(words[-4:])))


def _asserted_match(patterns, scan):
    """A match of any pattern inside a sentence that is not denied in its clause."""
    for _, sent in sentence_spans(scan):
        for pattern in patterns or []:
            m = re.search(pattern, sent, re.I)
            if m and not negated_before(sent, m.start()):
                return m
    return None


def authority_findings(value):
    """Visible/spoken text only; never scan negative production instructions."""
    pattern = (r'\b(?:doctor|physician|lawyer|attorney|professor|journalist|specialist|expert|'
               r'certified|licensed|accredited|board.certified|ph\.?d|award.winning|'
               r'testimonial|customer review|as seen (?:on|in)|featured (?:on|in)|'
               r'appeared (?:on|in)|media appearance)\b|'
               r'\b(?:врач\w*|эксперт\w*|профессор\w*|юрист\w*|дипломирован\w*|'
               r'сертифицирован\w*|квалификац\w*|награжд[её]н\w*|лауреат\w*|'
               r'отзыв\w*|показан\w* на|выступал\w* на|появлял\w* на)\b')
    return [dict(level='block', rule='authority_claim', where=where, text=text,
                 fix='Use a visual set only; remove authority and testimonial assertions.')
            for where, text in strings(value, '') if re.search(pattern, text, re.I)]


def quiz_strings(item) -> frozenset:
    """The verbatim quiz strings an item may show: only a lesson-7 diagnostic preview, only the questions and answers of its own selected
    rows, and only those that are word for word in the reviewed, hash-pinned quiz snapshot. Every other route gets an empty set."""
    snapshot=((item or {}).get('effective_snapshot') or {})
    if (item or {}).get('ugc_reference_contract'):
        from ugc_images import validate_paid
        try:
            node=validate_paid(item)
            first=item['ugc_reference_contract']['plan']['card']['product']['first_screen']
            return frozenset(node.get('exact_text',[])) & frozenset([first['text'],*first.get('options',[])])
        except (ValueError,KeyError,TypeError):return frozenset()
    if snapshot.get('ugc_image'):
        from ugc_images import compiled_copy
        try:
            copy=compiled_copy(item)
            first=snapshot['ugc_image']['plan']['card']['product']['first_screen']
            return frozenset(copy) & frozenset([first['text'],*first.get('options',[])])
        except (ValueError,KeyError,TypeError): return frozenset()
    d = snapshot.get('diagnostic') or {}
    if (item or {}).get('kind') != 'diagnostic_preview' or not d.get('rows'):
        return frozenset()
    try:
        import diagnostic_quiz as Q
        pinned = {x for f in Q.snapshot()['funnels'].values() for q in f['questions'] for x in [q['text'], *q['options']]}
    except (ImportError, ValueError, KeyError, OSError):
        return frozenset()
    return frozenset(x for r in d['rows'] for x in [r.get('text'), *(r.get('options') or [])] if isinstance(x, str) and x in pinned)


def quiz_verbatim(text: str, word: str, quiz=frozenset()) -> bool:
    """True only for a word Max exempted for quiz strings (presets/diagnostics.json → quiz_lint_exempt_words) inside a string of this
    item's own selected quiz rows (`quiz_strings`). Ad copy (hook, CTA, bank lines) and other routes are never exempt."""
    if text not in quiz:
        return False
    try:
        from diagnostics import catalogue
        return word.lower() in {w.lower() for w in catalogue().get('quiz_lint_exempt_words') or []}
    except (ImportError, ValueError, KeyError, OSError):
        return False


def lint_item(copy: dict, hook_meta: dict | None, guardrails: dict, quiz=frozenset()) -> list[dict]:
    issues: list[dict] = []
    meta = hook_meta or {}
    soft_hook = meta.get("signal") in SOFT_SIGNALS
    labels = [t for _, t in strings(copy.get("labels"), "labels")]
    has_source = any(re.match(r"\s*source\s*:", t, re.I) for t in labels) or bool(meta.get("source_checked"))  # решение Max 05.11.2026 (D3): цифра с источником в карточке смысла
    has_dramatization = any(re.search(r"\bdramatization\b", t, re.I) for t in labels)
    # Max 06.11.2026 (документ на согласование): разрешённое его словом — предупреждение, а не запрет (guardrails.json → owner_ok)
    owner_ok = guardrails.get("owner_ok") or {}
    ok_rules = set(owner_ok.get("rules") or [])
    ok_words = {w.lower() for w in owner_ok.get("words") or []}

    def add(level, rule, where, text, fix):
        issues.append(dict(level=level, rule=rule, where=where, text=text, fix=fix))

    for field in FIELDS:
        for where, text in strings(copy.get(field), field):
            if field == "tiles" and FREE_RE.search(text):
                add("block", "free_outside_cta", where, text, "Free is permitted only in CTA.")
            scan = text.replace("’", "'").replace("‘", "'")
            undotted = re.sub(r"(?<=[A-Za-z])\.(?=[A-Za-z])", "", scan)   # P.I.I. -> PII
            # 1. words the dossier bans (plural-tolerant, hyphen or space inside the word); a proven hook only warns;
            #    a promise phrase ('calls will stop') that the sentence itself denies ('we never promise that…') passes
            for word in guardrails.get("forbidden_words", []):
                wm = word and re.search(r"(?<!\w)" + re.escape(word).replace(r"\-", r"[\s-]?") + r"(?:s|es)?(?!\w)", undotted, re.I)
                if wm and re.search(r"stop|calls", word) and negated_before(sentence_of(undotted, wm.start()), wm.start() - undotted.find(sentence_of(undotted, wm.start()))):
                    continue
                if wm and field == "labels" and quiz_verbatim(text, word, quiz):
                    continue                  # Max 19.10.2026: an exempt word inside a verbatim string of the reviewed quiz snapshot
                if wm:
                    add("warn" if (field == "hook" and soft_hook) or word.lower() in ok_words else "block", "forbidden_words", where, text,
                        f"Replace '{word}' with plain, supported wording.")
            # 2. age call-outs (Meta personal attributes); statistics such as "Over 60, phone scams cost the most" stay allowed
            if _first_match(guardrails.get("age_callout_patterns"), scan):
                add("block", "age_callout", where, text, "Remove the viewer age call-out; use a statistic instead.")
            # 3. facts about this viewer's data, unless asked as a question or hedged / denied in the claim's own clause
            for _, sent in sentence_spans(scan):
                m = _first_match(guardrails.get("viewer_fact_patterns"), sent)
                if m and not (sent.rstrip().endswith("?") or UNSURE.search(CLAUSE_SPLIT.split(sent[:m.start()])[-1]) or negated_before(sent, m.start())):
                    add("block", "viewer_fact", where, text, "Use may / usually / often, or ask it as a question.")
                    break
            # 4. site counts
            pattern = guardrails.get("site_count_pattern")
            if pattern and re.search(pattern, scan, re.I):
                add("warn" if "site_count" in ok_rules else "block", "site_count", where, text, "Say sites that sell your number; omit site counts.")
            # 5. outcome promises (calls stop, never again, silent, say goodbye); an honest negation passes
            # «Silence unknown callers» — название настройки телефона, а не обещание тишины (Max 05.11.2026)
            if _asserted_match(guardrails.get("outcome_patterns"), re.sub(r"\bsilence\s+(?:unknown|junk)\s+callers\b", "", scan, flags=re.I)):
                add("warn" if "outcome_promise" in ok_rules else "block", "outcome_promise", where, text,
                    "Fewer listings, fewer ways to reach you; never promise the calls stop.")
            # 6. removal stated as a result instead of a request; an honest negation passes
            if _asserted_match(guardrails.get("removal_fact_patterns"), scan):
                add("block", "removal_fact", where, text, "Say removal requests (we ask the sites to take it down), not removal as a fact.")
            # 7. "free" (or no cost) anywhere in a string that also talks about removal: removal is never free and creatives carry no
            #    disclaimer (Max 02.10.2026); a denial in the clause ('removal requests are not free') passes
            free_hits = [(off, sent, fm) for off, sent in sentence_spans(scan) for fm in [FREE_RE.search(sent)] if fm and not negated_before(sent, fm.start())]
            if free_hits and re.search(r"\bremov|\btaken\s+down\b|\bdeleted?\b", scan, re.I):
                add("block", "free_removal", where, text, "Keep 'free' away from removal wording: the free step is an email check.")
            # 8. the free step is an email breach check only: nothing about numbers, addresses, names, sites or SSN in the same string
            if free_hits and SCOPE_WORDS.search(scan):
                add("block", "free_scope", where, text, "The free step checks an email against known breaches; nothing about numbers, addresses or sites.")
            # 8b. no free product, trial or protection exists: only the email check is free
            if _asserted_match(guardrails.get("free_product_patterns"), scan):
                add("block", "free_product", where, text, "There is no free trial or free protection; only the email check is free.")
            # 9. Medicare only as the quoted fake caller, in a sentence about calls
            for mm in re.finditer(r"\bMedicare\b", scan, re.I):
                s, e = mm.span()
                quoted = s > 0 and e < len(scan) and (scan[s - 1], scan[e]) in {("'", "'"), ('"', '"'), ("“", "”")}
                sent = sentence_of(scan, s)
                if not (quoted and re.search(r"\bfake\b", sent, re.I) and CALL_WORDS.search(sent)):
                    add("block", "medicare", where, text, "Use fake 'Medicare' calls (quoted, as the fake caller); no implied affiliation.")
                    break
            # 10. scanning, checking or looking up a number or address, anyone's (an email address is the allowed free step)
            stripped = re.sub(r"\be-?mail\s+address(?:es)?\b", "email", scan, flags=re.I)
            if (re.search(r"\bscan(?:s|ned|ning)?\b", stripped, re.I) and re.search(r"\b(?:numbers?|phones?|addresses|address)\b", stripped, re.I)) \
                    or _asserted_match(guardrails.get("lookup_patterns"), stripped):
                add("block", "phone_address_scan", where, text, "Describe an email breach check only; the product never looks up a number or address.")
            # 10b. AI-voice fear is not a reason to buy (dossier 14: removal does nothing against voice cloning)
            if _first_match(guardrails.get("ai_voice_patterns"), scan):
                add("block", "ai_voice", where, text, "Do not sell on AI-voice or deepfake fear; removal does nothing against voice cloning.")
            # 11. jargon: say "sites that sell your number"
            if re.search(r"\bdata[\s-]brokers?\b", scan, re.I):
                add("warn" if field != "hook" or soft_hook else "block", "data_broker", where, text, "Say sites that sell your number.")
    hook = copy.get("hook") or ""
    if isinstance(hook, list):
        hook = " ".join(str(x) for x in hook)
    story_hook = meta.get("type") in STORY_TYPES or (not meta and STORY_RE.search(hook))
    statistic = ((meta.get("type") in {"data", "proof"} and re.search(r"\d", hook)) or STAT_RE.search(hook) or SUPERLATIVE.search(hook)
                 or (not story_hook and SCALE_RE.search(hook)))
    if statistic and not has_source:
        add("block", "number_source", "hook", hook, "Attribute the statistic or superlative: hooks.json → attribution renders a 'Source: …' label.")
    if meta.get('quality_bar'):
        from lesson_research import warnings
        issues.extend(warnings(copy))
    return issues


def lint_batch(batch) -> dict:
    """Return {items: [{id, issues}], blocks, warnings}; no files are changed.

    Embedded guardrails/hooks can freeze a batch's policy; otherwise use current presets.
    Each item may embed hook_meta, otherwise its rendered hook is matched exactly.
    """
    guards = batch.get("guardrails")
    if guards is None:
        guards = json.loads((PRESETS / "guardrails.json").read_text(encoding="utf-8"))
    hooks = batch.get("hooks")
    if hooks is None:
        hooks = json.loads((PRESETS / "hooks.json").read_text(encoding="utf-8"))
    by_text = {h["text"]: h for h in hooks}
    items = []
    for i, item in enumerate(batch.get("items", [])):
        rendered = item.get("copy", {})
        meta = item.get("hook_meta")
        if meta is None:
            meta = by_text.get(rendered.get("hook", item.get("hook", "")), {})
        issues = lint_item(rendered, meta, guards, quiz_strings(item))
        if item.get('hero_setting') or item.get('effective_snapshot', {}).get('hero_setting'):
            issues.extend(authority_findings(rendered))
        if item.get('effective_snapshot', {}).get('surface') or item.get('effective_snapshot', {}).get('diagnostic'):
            from surfaces import shame_findings
            issues.extend(authority_findings(rendered) + shame_findings(rendered))
        items.append({"id": item.get("id", item.get("index", i)), "issues": issues})
    all_issues = [issue for item in items for issue in item["issues"]]
    return {"items": items, "blocks": sum(i["level"] == "block" for i in all_issues),
            "warnings": sum(i["level"] == "warn" for i in all_issues)}


def cmd_lint(a):
    path = Path(a.batch)
    if path.is_dir():
        path = path / "batch.json"
    result = lint_batch(json.loads(path.read_text(encoding="utf-8")))
    print("id · level · rule · text")
    for item in result["items"]:
        for issue in item["issues"]:
            print(" · ".join(str(v).replace("\n", " ") for v in
                             (item["id"], issue["level"], issue["rule"], issue["text"])))
    print(f"{result['blocks']} block(s), {result['warnings']} warning(s)")
    return 2 if result["blocks"] else 0
