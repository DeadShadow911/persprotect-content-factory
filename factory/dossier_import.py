"""Deterministic, offline dossier import. Default CLI mode is a read-only diff."""
from __future__ import annotations

import argparse
import copy
import difflib
import json
import re
import unicodedata
from pathlib import Path

PRESETS = Path(__file__).resolve().parent / "presets"
TYPE_MAP = {
    "Problem agitation": "already_happened", "Confession": "story",
    "Contrarian": "myth_bust", "Question": "question", "Bold statement": "reframe",
    "Social proof": "proof", "Data": "data", "Before / After": "reframe",
    "Fear / warning": "fear_warning", "Identity / status": "identity",
    "New mechanism": "curiosity_gap", "Time-to-value": "direct_command",
    "Permission": "permission", "Command": "direct_command", "Situational": "story",
}
ALLOWED_NUMBERS = ("$2,210", "4.8", "2,140", "100,000+", "$7.7 billion",
                   "52.5 billion", "9.9", "Two in three")
AGE_PATTERNS = [
    '\\b(men|women|people|adults|americans)\\s+(aged\\s+)?\\d{2}\\s*\\+',
    '\\bseniors?\\b',
    '\\belderly\\b',
    "\\b(?:are\\s+you|you(?:'re|\\s+are)|if\\s+you(?:'re|\\s+are)?)\\s+(?:over|under|past|above|aged?|turning|older\\s+than)\\s+(?:\\d{2}|fifty|sixty|seventy|eighty|ninety)(?:-(?:one|two|three|four|five|six|seven|eight|nine))?\\b",
    "\\b(?:are\\s+you|you(?:'re|\\s+are))\\s+\\d{2}\\s*\\+",
    "\\byou(?:'ve|\\s+have)?\\s+(?:just\\s+)?turned\\s+(?:\\d{2}|fifty|sixty|seventy|eighty|ninety)(?:-(?:one|two|three|four|five|six|seven|eight|nine))?\\b",
    '\\bin\\s+your\\s+(?:forties|fifties|sixties|seventies|eighties|nineties)\\b',
    '\\b(?:for|to)\\s+(?:people|women|men|adults|anyone|those|folks)\\s+(?:over|aged?|above|under|older\\s+than)\\s+(?:\\d{2}|fifty|sixty|seventy|eighty|ninety)(?:-(?:one|two|three|four|five|six|seven|eight|nine))?\\b',
    '\\baged\\s+(?:\\d{2}|fifty|sixty|seventy|eighty|ninety)(?:-(?:one|two|three|four|five|six|seven|eight|nine))?\\b',
    '\\battention[:,!]|\\battention\\s+(?:seniors|retirees|everyone|all)\\b|\\bcalling\\s+(?:all|everyone)\\b',
]
VIEWER_PATTERNS = [
    "\\byou(?:'ve| have) been (?:hacked|scammed)\\b",
    '\\byou were scammed\\b',
    '\\byour\\s+(?:phone\\s+|home\\s+|email\\s+|personal\\s+)?(?:number|address|data|info|information|details|name|profile|email|ssn|listing)s?\\s+(?:is|are|was|were|has\\s+been|have\\s+been|is\\s+being|are\\s+being|got|get)\\s+(?:already\\s+|still\\s+|now\\s+|currently\\s+|being\\s+)?(?:on|listed|for\\s+sale|sold|out\\s+there|exposed|leaked|public|online|everywhere|up|all\\s+over|in\\s+the\\s+open)\\b',
    '\\byour\\s+(?:phone\\s+|home\\s+|email\\s+|personal\\s+)?(?:number|address|data|info|information|details|name|profile|email|ssn|listing)s?\\s+(?:has|have|had)\\s+(?:already\\s+|just\\s+)?(?:leaked|been\\s+(?:leaked|sold|exposed|stolen|listed|hacked|copied))\\b',
    "\\byou(?:'re|\\s+are)\\s+(?:on|listed\\s+on|in)\\s+(?:the\\s+|a\\s+)?(?:lists?|sites?|databases?)\\b",
    '\\bwe\\s+found\\s+(?:you|your)\\b',
    '\\bsomeone\\s+(?:sold|is\\s+selling|has\\s+sold)\\s+your\\b',
    '\\b(?:scammers|thieves|criminals|strangers|they|callers)\\s+(?:already\\s+|now\\s+)?(?:have|know|got|bought|found|hold)\\s+your\\b',
]
SITE_PATTERN = r"\b\d{2,}\s*\+?\s*(?:sites|brokers|websites)\b"


def normalized(text):
    return "".join(c for c in unicodedata.normalize("NFKC", text).casefold() if c.isalnum())


def section(text, number):
    match = re.search(rf"^##\s+{number}\.\s+[^\n]*\n(.*?)(?=^##\s+\d+\.|\Z)", text, re.M | re.S)
    if not match:
        raise ValueError(f"Missing dossier section {number}")
    return match.group(1)


def angle_for(text):
    for pattern, angle in (
        (r"breach|SSN|password|leak", "leaks"),
        (r"toll|package|delivery|text|link", "fake_sites"),
        (r"account|login|identity", "identity_theft"),
        (r"scam|scammer|fooled|grandson|grandma|bank|fraud|romance|stupid|fault", "scammers"),
        (r"address|search|listed|exposed|lists|look up|findable|find", "data_brokers"),
    ):
        if re.search(pattern, text, re.I):
            return angle
    return "spam_calls"


def parse_dossier(text):
    hooks, heading, grounding = [], "", ""
    for line in section(text, 12).splitlines():
        if line.startswith("### "):
            heading = re.sub(r"\s*\(\d+\)\s*$", "", line[4:]).strip()
            grounding = ""
        elif line.startswith("*Grounding:*"):
            grounding = line[len("*Grounding:*"):].strip()
        else:
            match = re.match(r'^\s*(\d+)\.\s+["“](.*?)["”](?=\s*(?:\[|\(|🔒|\*|$))(.*)$', line)
            if not match:
                continue
            number, hook, tail = match.groups()
            kind = next((v for k, v in TYPE_MAP.items() if heading.startswith(k)), None)
            if kind is None:
                raise ValueError(f"Unknown hook section: {heading}")
            note = tail.strip()
            usable = True
            if "🔒" in line:
                usable = False
                note += " | Needs a real proof asset (locked)."
            if kind in {"proof", "data"}:
                remaining = hook
                for allowed in ALLOWED_NUMBERS:
                    remaining = re.sub(r"(?<!\w)" + re.escape(allowed) + r"(?!\w)", "", remaining, flags=re.I)
                remaining = re.sub(r"\b(?:over|under|aged?|out of|in)\s+\d{1,2}\b", "", remaining, flags=re.I)
                if re.search(r"\d", remaining):
                    usable = False
                    note += " | Contains a number outside the allowed list; proof required."
                if grounding:
                    note += " | Source: " + grounding
            hooks.append({
                "text": hook, "angle": angle_for(hook), "type": kind,
                "awareness": list(dict.fromkeys(re.findall(r"\b(?:UA|PA|SA|PrA)\b", " ".join(re.findall(r"\[([^]]+)\]", tail))))) or ["PA"],
                "personas": list(dict.fromkeys(re.findall(r"\bP[1-4]\b", " ".join(re.findall(r"\[([^]]+)\]", tail))))),
                "exposure_rule": bool(re.search(r"\(exposure rule\)|\b(?:address|search|exposed|listed)\b|what['’]s out there", line, re.I)),
                "medicare": bool(re.search(r"\bMedicare\b", hook, re.I)),
                "source": f"dossier 2026-10-02 §12 #{number} {heading}",
                "signal": "dossier", "use": usable, "note": note,
            })
    if not hooks:
        raise ValueError("No numbered hooks found")
    messaging = section(text, 9)
    words = re.search(r"Words to avoid:\*\*\s*(.+)", messaging)
    if not words:
        raise ValueError("Missing Words to avoid paragraph")
    # Parentheses contain editorial explanations, including commas, not copy phrases.
    words = re.sub(r"\([^)]*\)", "", words.group(1))
    forbidden = [w for v in words.split(",") for w in re.split(r"\s*/\s*", v.strip().rstrip(".").strip(' \"“”').lower())
                 if w and not w.startswith("any ")]
    table = messaging.split("So yes / so no", 1)
    if len(table) != 2:
        raise ValueError("Missing So yes / so no table")
    examples = []
    started = False
    for line in table[1].splitlines():
        if line.startswith("|"):
            cells = [s.strip() for s in line.strip().strip("|").split("|")]
            if len(cells) == 2 and cells[0].lower() != "so yes" and not re.fullmatch(r"[-: ]+", cells[0]):
                examples.append(dict(zip(("yes", "no"), (s.strip('\"“”') for s in cells))))
            started = True
        elif started:
            break
    brief = re.search(r"^```[^\n]*\n(.*?)^```", section(text, 15), re.M | re.S)
    if not brief:
        raise ValueError("Missing copy brief code block")
    return {"hooks": hooks, "forbidden_words": forbidden, "style_examples": examples, "brief": brief.group(1)}


def merge_hooks(existing, incoming):
    merged = copy.deepcopy(existing)
    by_text = {normalized(h["text"]): h for h in merged}
    ids = {h.get("id") for h in merged}
    number = 1
    added, updated = [], 0
    for hook in incoming:
        key = normalized(hook["text"])
        if key in by_text:
            current = by_text[key]
            changed = False
            for field in ("awareness", "personas", "exposure_rule"):
                if field not in current:
                    current[field] = copy.deepcopy(hook[field])
                    changed = True
            updated += changed
        else:
            current = copy.deepcopy(hook)
            while f"H{number:03}" in ids:
                number += 1
            current["id"] = f"H{number:03}"
            ids.add(current["id"])
            merged.append(current)
            by_text[key] = current
            added.append(current)
    return merged, added, updated


def json_text(value, indent=2):
    return json.dumps(value, ensure_ascii=False, indent=indent) + "\n"


def json_indent(path):
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    match = re.search(r'\n([ \t]+)\S', text)
    return match.group(1) if match else 2


def union(existing, incoming):
    return list(dict.fromkeys([*existing, *incoming]))


def import_dossier(dossier, preset_dir=PRESETS, write=False):
    preset_dir = Path(preset_dir)
    parsed = parse_dossier(Path(dossier).read_text(encoding="utf-8"))
    existing = json.loads((preset_dir / "hooks.json").read_text(encoding="utf-8"))
    guards = json.loads((preset_dir / "guardrails.json").read_text(encoding="utf-8"))
    merged, added, updated = merge_hooks(existing, parsed["hooks"])
    for key, incoming in (("forbidden_words", parsed["forbidden_words"]), ("age_callout_patterns", AGE_PATTERNS),
                          ("viewer_fact_patterns", VIEWER_PATTERNS)):
        guards[key] = union(guards.get(key, []), incoming)
    previous = guards.get("site_count_pattern", "")
    guards["site_count_pattern"] = (previous if SITE_PATTERN in previous else
                                    f"(?:{previous})|(?:{SITE_PATTERN})" if previous else SITE_PATTERN)
    counts = {"parsed": len(parsed["hooks"]), "added": len(added), "updated": updated,
              "skipped_locked": sum("🔒" in h["note"] for h in parsed["hooks"])}
    report = "# Dossier import\n\n" + "\n".join(f"- {k}: {v}" for k, v in counts.items())
    report += "\n\nLocked hooks are retained with use=false; existing use/signal are preserved.\n\nFirst 10 added hooks:\n"
    report += "\n".join(f"- {h['text']}" for h in added[:10])
    report += "\n\nForbidden words:\n" + "\n".join(f"- {w}" for w in parsed["forbidden_words"]) + "\n"
    files = {"hooks.json": json_text(merged, json_indent(preset_dir / "hooks.json")),
             "guardrails.json": json_text(guards, json_indent(preset_dir / "guardrails.json")),
             "style_examples.json": json_text(parsed["style_examples"], json_indent(preset_dir / "style_examples.json")), "brief.txt": parsed["brief"]}
    # Preserve the last change report on a no-op run, so --write is byte-idempotent.
    changed = any(not (preset_dir / name).exists() or (preset_dir / name).read_text(encoding="utf-8") != value
                  for name, value in files.items())
    if changed or not (preset_dir / "CHANGES-dossier.md").exists():
        files["CHANGES-dossier.md"] = report
    diffs = []
    for name, value in files.items():
        path = preset_dir / name
        before = path.read_text(encoding="utf-8") if path.exists() else ""
        if before != value:
            diffs.extend(difflib.unified_diff(before.splitlines(True), value.splitlines(True),
                                             fromfile=name, tofile=name))
            if write:
                path.write_text(value, encoding="utf-8", newline="\n")
    return {**counts, "diff": "".join(diffs)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dossier", type=Path, required=True)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args(argv)
    result = import_dossier(args.dossier, write=args.write)
    print(result["diff"] or "No changes.")
    print(json.dumps({k: v for k, v in result.items() if k != "diff"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
