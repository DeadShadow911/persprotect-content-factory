# -*- coding: utf-8 -*-
"""VIF editor: editable timeline JSON -> ffmpeg render.

Timeline (timeline.json, version 1) — everything a human may want to change lives here, render is a pure function of it:
  canvas {width, height, fps}; sources {sid: {path, kind video|image|audio|color, sha256, provenance}};
  video [{src, in, out, fit cover|blur_fill|blur_full, motion {type push_in|pull_out, from, to}|null, section}] played back to back;
  audio [{src, in, out, at, gain_db}] mixed (loudness-normalized, AAC 48 kHz) — none = silent video, no audio stream;
  captions {source, cues [{start, end, text}]}; overlays [{text, start, end, style, pos?}]; styles {name: ASS style fields};
  sections [{name hook|body|cta, start, end}]; script; labels; rehearsal + disclosure (local editing rehearsal flag).
Typography is exact: text is typeset by libass from timeline.ass (font file copied next to the render), never drawn by a model.
Output: <id>.mp4 1080x1920 H.264 High yuv420p 30 fps (+ AAC 48 kHz stereo when there is audio), +faststart.
"""
from __future__ import annotations

import copy as _copy
import hashlib
import html
import json
import math
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from core import now_iso, write_json  # noqa: E402

W, H, FPS = 1080, 1920, 30
FONT_FILES = {"Arial": ["C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"]}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp"}
AUDIO_EXT = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac"}

# ASS colours are &HAABBGGRR (AA = transparency)
DEFAULT_STYLES = {
    "captions": {"font": "Arial", "size": 66, "bold": True, "primary": "&H00FFFFFF", "outline_color": "&H00000000", "back": "&H64000000",
                 "border_style": 1, "outline": 5, "shadow": 1, "align": 2, "margin_l": 90, "margin_r": 90, "margin_v": 560},
    "hook": {"font": "Arial", "size": 74, "bold": True, "primary": "&H00FFFFFF", "outline_color": "&H00000000", "back": "&H28000000",
             "border_style": 3, "outline": 18, "shadow": 0, "align": 8, "margin_l": 90, "margin_r": 90, "margin_v": 300},
    "label": {"font": "Arial", "size": 36, "bold": False, "primary": "&H30FFFFFF", "outline_color": "&H00000000", "back": "&H00000000",
              "border_style": 1, "outline": 2, "shadow": 0, "align": 2, "margin_l": 60, "margin_r": 60, "margin_v": 290},
    "cta": {"font": "Arial", "size": 70, "bold": True, "primary": "&H00141414", "outline_color": "&H00FFFFFF", "back": "&H00FFFFFF",
            "border_style": 3, "outline": 22, "shadow": 0, "align": 2, "margin_l": 120, "margin_r": 120, "margin_v": 760},
    "card": {"font": "Arial", "size": 84, "bold": True, "primary": "&H00FFFFFF", "outline_color": "&H00000000", "back": "&H00000000",
             "border_style": 1, "outline": 0, "shadow": 0, "align": 5, "margin_l": 110, "margin_r": 110, "margin_v": 0},
    "card_small": {"font": "Arial", "size": 64, "bold": True, "primary": "&H00FFFFFF", "outline_color": "&H00000000", "back": "&H00000000",
                   "border_style": 1, "outline": 0, "shadow": 0, "align": 5, "margin_l": 120, "margin_r": 120, "margin_v": 0},
    "chat_in": {"font": "Arial", "size": 54, "bold": False, "primary": "&H00141414", "outline_color": "&H00EAEAEA", "back": "&H00EAEAEA",
                "border_style": 3, "outline": 20, "shadow": 0, "align": 7, "margin_l": 90, "margin_r": 300, "margin_v": 0},
    "chat_out": {"font": "Arial", "size": 54, "bold": False, "primary": "&H00FFFFFF", "outline_color": "&H00FF7A0A", "back": "&H00FF7A0A",
                 "border_style": 3, "outline": 20, "shadow": 0, "align": 9, "margin_l": 300, "margin_r": 90, "margin_v": 0},
}


class TimelineError(ValueError):
    pass


# ---------------- small helpers ----------------

def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def probe(path) -> dict:
    import hf_cli
    return hf_cli.ffprobe(path) or {}


def kind_of(path) -> str:
    ext = Path(path).suffix.lower()
    return "image" if ext in IMAGE_EXT else "audio" if ext in AUDIO_EXT else "video"


def _wrap(text, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > width:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    return lines


def _norm_tokens(text):
    return [t for t in re.sub(r"[^a-z0-9' ]+", " ", text.lower().replace("-", "")).split() if t]


# ---------------- captions ----------------

def captions_from_words(words, max_words=4, max_chars=26, max_gap=0.5) -> list:
    """Short burned-in caption cues from timed words (ASR of the real speech, optionally with script spelling, see align_script)."""
    cues, cur = [], []

    def flush():
        if cur:
            cues.append({"start": round(cur[0]["s"], 3), "end": round(cur[-1]["e"], 3), "text": " ".join(w["w"] for w in cur)})
    for w in words:
        if not str(w.get("w", "")).strip():
            continue
        if cur:
            text = " ".join(x["w"] for x in cur + [w])
            if len(cur) >= max_words or len(text) > max_chars or w["s"] - cur[-1]["e"] > max_gap or cur[-1]["w"][-1:] in ".?!":
                flush()
                cur = []
        cur.append({"w": str(w["w"]).strip(), "s": float(w["s"]), "e": float(w["e"])})
    flush()
    for a, b in zip(cues, cues[1:]):   # hold a caption until the next one when the pause is short (no flicker)
        if 0 < b["start"] - a["end"] < 0.3:
            a["end"] = round(b["start"] - 0.01, 3)
    return cues


def align_script(script_text, words, homophones=()) -> dict:
    """Timed words with the script's spelling where speech and script agree (incl. listed homophones such as 'Purse Protect' for
    'PersProtect'); where the speech differs, the ASR words are kept (captions show what is actually said) and listed as mismatches."""
    import difflib
    script_tokens = script_text.split()
    s_norm = [" ".join(_norm_tokens(t)) for t in script_tokens]
    a_norm = [" ".join(_norm_tokens(w["w"])) for w in words]
    hom = {tuple(_norm_tokens(a)): tuple(_norm_tokens(b)) for a, b in homophones}
    out, mismatches = [], []
    sm = difflib.SequenceMatcher(a=s_norm, b=a_norm, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            for k in range(i2 - i1):
                out.append(dict(words[j1 + k], w=script_tokens[i1 + k]))
            continue
        spoken = tuple(t for x in a_norm[j1:j2] for t in x.split())
        written = tuple(t for x in s_norm[i1:i2] for t in x.split())
        if j2 > j1 and hom.get(spoken) == written:
            span = words[j1:j2]
            out.append({"w": " ".join(script_tokens[i1:i2]), "s": span[0]["s"], "e": span[-1]["e"], "homophone": " ".join(w["w"] for w in span)})
            continue
        if j2 > j1 and i2 > i1 and "".join(spoken) == "".join(written):
            # same letters, different token split (ASR "opt" + "-out" for the script's "opt-out"): keep the script spelling
            span = words[j1:j2]
            out.append({"w": " ".join(script_tokens[i1:i2]), "s": span[0]["s"], "e": span[-1]["e"], "asr_split": " ".join(w["w"] for w in span)})
            continue
        if j2 > j1:
            out.extend(words[j1:j2])
        mismatches.append({"script": " ".join(script_tokens[i1:i2]), "speech": " ".join(w["w"] for w in words[j1:j2]),
                           "at": words[j1]["s"] if j2 > j1 else None})
    return {"words": out, "mismatches": mismatches}


# ---------------- sources / timeline ----------------

def _add_source(tl, path, kind=None, provenance=None):
    path = str(Path(path).resolve())
    for sid, s in tl["sources"].items():
        if s.get("path") == path:
            return sid
    sid = f"S{len(tl['sources']) + 1}"
    p = probe(path)
    tl["sources"][sid] = {"path": path, "kind": kind or kind_of(path), "sha256": sha256_file(path), "bytes": Path(path).stat().st_size,
                          "duration": p.get("duration"), "width": (p.get("video") or {}).get("width"), "height": (p.get("video") or {}).get("height"),
                          "provenance": provenance or {}}
    return sid


def _fit_for(src) -> str:
    w, h = src.get("width"), src.get("height")
    if not w or not h:
        return "cover"
    return "cover" if abs(w / h - W / H) < 0.04 else "blur_fill"


def _new(inputs, template):
    return {"version": 1, "id": inputs["id"], "title": inputs.get("title", inputs["id"]), "template": template, "created": now_iso(),
            "rehearsal": bool(inputs.get("rehearsal")), "disclosure": inputs.get("disclosure") or "",
            "canvas": {"width": W, "height": H, "fps": FPS}, "sources": {}, "video": [], "audio": [],
            "captions": {"source": "none", "cues": []}, "overlays": [], "styles": _copy.deepcopy(DEFAULT_STYLES), "sections": [],
            "script": inputs.get("script") or {}, "labels": list(inputs.get("labels") or []), "notes": inputs.get("notes", "")}


def _line_spans(script, words, duration):
    """(beat, start, end) per spoken script line from timed words (token counts); even split when there are no words."""
    lines = [l for l in (script or {}).get("lines", []) if l.get("beat") != "chat"]
    if not lines:
        return []
    if not words:
        step = duration / len(lines)
        return [(l["beat"], round(i * step, 3), round((i + 1) * step, 3)) for i, l in enumerate(lines)]
    spans, k = [], 0
    for i, l in enumerate(lines):
        n = max(1, len(_norm_tokens(l["text"])))
        chunk = words[k:k + n] or words[-1:]
        k += n
        spans.append([l["beat"], chunk[0]["s"], chunk[-1]["e"]])
    spans[0][1] = 0.0
    for a, b in zip(spans, spans[1:]):
        mid = round((a[2] + b[1]) / 2, 3)
        a[2], b[1] = mid, mid
    spans[-1][2] = duration
    return [tuple(s) for s in spans]


def _sections(spans, duration):
    if not spans:
        return [{"name": "hook", "start": 0.0, "end": round(min(3.0, duration), 3)}, {"name": "body", "start": round(min(3.0, duration), 3), "end": round(max(3.0, duration - 3.0), 3)},
                {"name": "cta", "start": round(max(3.0, duration - 3.0), 3), "end": duration}]
    hook_end = spans[0][2]
    cta_start = spans[-1][1] if spans[-1][0] == "cta" else duration
    return [{"name": "hook", "start": 0.0, "end": round(hook_end, 3)}, {"name": "body", "start": round(hook_end, 3), "end": round(cta_start, 3)},
            {"name": "cta", "start": round(cta_start, 3), "end": round(duration, 3)}]


def _common_overlays(tl, inputs, duration):
    hook_end = next(s["end"] for s in tl["sections"] if s["name"] == "hook")
    cta_start = next(s["start"] for s in tl["sections"] if s["name"] == "cta")
    if inputs.get("hook"):
        tl["overlays"].append({"text": inputs["hook"], "start": 0.0, "end": round(max(1.6, min(hook_end + 0.3, duration)), 3), "style": "hook"})
    if inputs.get("cta") and cta_start < duration:
        tl["overlays"].append({"text": inputs["cta"], "start": round(max(0.0, min(cta_start, duration - 1.5)), 3), "end": duration, "style": "cta"})
    for lb in tl["labels"]:
        tl["overlays"].append({"text": lb, "start": 0.0, "end": duration, "style": "label"})


def build_timeline(template, inputs, out_dir) -> dict:
    tl = _new(inputs, template)
    words = inputs.get("words") or []
    if template == "talking_presenter":
        t = 0.0
        for c in inputs["clips"]:
            sid = _add_source(tl, c["path"], "video", c.get("provenance"))
            dur = round(c["out"] - c["in"], 3)
            tl["video"].append({"src": sid, "in": c["in"], "out": c["out"], "fit": _fit_for(tl["sources"][sid]), "motion": None})
            tl["audio"].append({"src": sid, "in": c["in"], "out": c["out"], "at": round(t, 3), "gain_db": 0})
            t += dur
        duration = round(t, 3)
    elif template == "sandwich":
        # Guardio sandwich: A-roll lipsync clip (its own speech) / voice-over on B-roll inserts / A-roll lipsync clip
        t = 0.0
        for k, seg in enumerate(inputs["segments"]):
            if seg["role"] == "aroll":
                sid = _add_source(tl, seg["path"], "video", seg.get("provenance"))
                dur = round(seg["out"] - seg["in"], 3)
                tl["video"].append({"src": sid, "in": seg["in"], "out": seg["out"], "fit": _fit_for(tl["sources"][sid]), "motion": None,
                                    "segment": seg.get("segment"), "role": "aroll"})
                asid = _add_source(tl, seg["audio"]["path"], "audio", seg["audio"].get("provenance")) if seg.get("audio") else sid
                a_in = seg["audio"]["in"] if seg.get("audio") else seg["in"]
                tl["audio"].append({"src": asid, "in": a_in, "out": round(a_in + dur, 3), "at": round(t, 3), "gain_db": 0})
            else:
                v = seg["voice"]
                vsid = _add_source(tl, v["path"], "audio", v.get("provenance"))
                dur = round(v["out"] - v["in"], 3)
                tl["audio"].append({"src": vsid, "in": v["in"], "out": v["out"], "at": round(t, 3), "gain_db": 0})
                stills = seg["stills"]
                n = max(1, min(len(stills), int(round(dur / 1.6)) or 1))   # Guardio inserts run ~1.5-3 s each
                cuts = [round(dur * i / n, 3) for i in range(n + 1)]
                for i in range(n):
                    path = stills[i % len(stills)]
                    ssid = _add_source(tl, path, "image", (seg.get("still_provenance") or {}).get(str(path)))
                    a, b = (1.0, 1.08) if (i + k) % 2 == 0 else (1.08, 1.0)
                    tl["video"].append({"src": ssid, "in": 0.0, "out": round(cuts[i + 1] - cuts[i], 3), "fit": _fit_for(tl["sources"][ssid]),
                                        "motion": {"type": "push_in" if a < b else "pull_out", "from": a, "to": b},
                                        "segment": seg.get("segment"), "role": "insert"})
            t += dur
        duration = round(t, 3)
    elif template == "montage":
        t = 0.0
        for v in inputs["voice"]:
            sid = _add_source(tl, v["path"], "audio", v.get("provenance"))
            tl["audio"].append({"src": sid, "in": v["in"], "out": v["out"], "at": round(t, 3), "gain_db": 0})
            t += v["out"] - v["in"]
        duration = round(t, 3)
        spans = _line_spans(inputs.get("script"), words, duration) or [("body", 0.0, duration)]
        stills = inputs["stills"]
        # one shot per spoken line, long lines split into ~3 s sub-shots (Guardio median shot 2.85 s, research stats.json)
        max_shot = float(inputs.get("max_shot_s") or 3.2)
        k = 0
        for beat, s, e in spans:
            parts = max(1, int(round((e - s) / max_shot))) if len(stills) > 1 else 1
            edges = [round(s + (e - s) * i / parts, 3) for i in range(parts + 1)]
            for p0, p1 in zip(edges, edges[1:]):
                path = stills[k % len(stills)]
                sid = _add_source(tl, path, "image", (inputs.get("still_provenance") or {}).get(str(path)))
                a, b = (1.0, 1.08) if k % 2 == 0 else (1.08, 1.0)
                tl["video"].append({"src": sid, "in": 0.0, "out": round(p1 - p0, 3), "fit": _fit_for(tl["sources"][sid]),
                                    "motion": {"type": "push_in" if a < b else "pull_out", "from": a, "to": b}, "beat": beat})
                k += 1
    elif template == "chat":
        script = inputs["script"]
        lines = script["lines"]
        t = 2.4
        bubbles = []
        y = 560
        for l in [l for l in lines if l["beat"] == "chat"]:
            wrapped = _wrap(l["text"], 24)
            bubbles.append({"text": "\\N".join(wrapped), "start": round(t, 3), "style": "chat_in" if l.get("speaker") == "in" else "chat_out",
                            "pos": [90 if l.get("speaker") == "in" else W - 90, y]})
            y += 70 * len(wrapped) + 90
            t += 0.9 + 0.045 * len(l["text"])
        chat_end = t + 1.2
        level = next((l["text"] for l in lines if l["beat"] == "level_line"), None)
        level_end = chat_end + (3.2 if level else 0)
        duration = round(max(float(inputs.get("duration") or 0), level_end + 2.6), 3)
        cta_start = round(duration - 2.6, 3)
        for b in bubbles:
            tl["overlays"].append(dict(b, end=round(chat_end, 3)))
        if level:
            tl["overlays"].append({"text": "\\N".join(_wrap(level, 22)), "start": round(chat_end, 3), "end": cta_start, "style": "card_small"})
        if inputs.get("backdrop"):
            sid = _add_source(tl, inputs["backdrop"], "image", inputs.get("backdrop_provenance"))
            tl["video"].append({"src": sid, "in": 0.0, "out": duration, "fit": "blur_full", "motion": {"type": "push_in", "from": 1.0, "to": 1.05}})
        else:   # no backdrop stage: plain dark background, nothing generated
            tl["sources"]["BG"] = {"kind": "color", "color": inputs.get("background", "#141a2e"), "path": None, "provenance": {"generated_by": "ffmpeg lavfi color"}}
            tl["video"].append({"src": "BG", "in": 0.0, "out": duration, "fit": "cover", "motion": None})
        tl["sections"] = [{"name": "hook", "start": 0.0, "end": 2.4}, {"name": "body", "start": 2.4, "end": cta_start}, {"name": "cta", "start": cta_start, "end": duration}]
        if inputs.get("hook"):
            tl["overlays"].append({"text": "\\N".join(_wrap(inputs["hook"], 16)), "start": 0.0, "end": 2.4, "style": "card"})
        if inputs.get("cta"):
            tl["overlays"].append({"text": inputs["cta"], "start": cta_start, "end": duration, "style": "cta"})
        for lb in tl["labels"]:
            tl["overlays"].append({"text": lb, "start": 0.0, "end": duration, "style": "label"})
    elif template == "text_motion":
        lines = [l for l in inputs["script"]["lines"] if l["beat"] != "chat"]
        weights = [max(1.6, len(l["text"].split()) / 2.6 + 0.6) for l in lines]
        duration = round(float(inputs.get("duration") or sum(weights)), 3)
        scale = duration / sum(weights)
        tl["sources"]["BG"] = {"kind": "color", "color": inputs.get("background", "#0d1630"), "path": None, "provenance": {"generated_by": "ffmpeg lavfi color"}}
        tl["video"].append({"src": "BG", "in": 0.0, "out": duration, "fit": "cover", "motion": None})
        t = 0.0
        for l, wgt in zip(lines, weights):
            d = wgt * scale
            text = inputs["hook"] if l["beat"] == "hook" and inputs.get("hook") else l["text"]
            style = "card" if l["beat"] in ("hook", "cta") else "card_small"
            tl["overlays"].append({"text": "\\N".join(_wrap(text, 15 if style == "card" else 22)), "start": round(t, 3), "end": round(t + d, 3),
                                   "style": style, "fade": [150, 150]})
            t += d
        tl["sections"] = _sections([(l["beat"], o["start"], o["end"]) for l, o in zip(lines, tl["overlays"])], duration)
        for lb in tl["labels"]:
            tl["overlays"].append({"text": lb, "start": 0.0, "end": duration, "style": "label"})
    elif template == "living_static":
        duration = float(inputs.get("duration") or 8)
        sid = _add_source(tl, inputs["static"], "image", inputs.get("static_provenance"))
        tl["video"].append({"src": sid, "in": 0.0, "out": duration, "fit": _fit_for(tl["sources"][sid]), "motion": {"type": "push_in", "from": 1.0, "to": 1.06}})
        tl["sections"] = [{"name": "hook", "start": 0.0, "end": duration}]
        for lb in tl["labels"]:
            tl["overlays"].append({"text": lb, "start": 0.0, "end": duration, "style": "label"})
    else:
        raise TimelineError(f"unknown template {template}")
    tl["duration"] = duration
    if template in ("talking_presenter", "montage", "sandwich"):
        tl["sections"] = _sections(_line_spans(inputs.get("script"), words, duration), duration)
        _common_overlays(tl, inputs, duration)
        if words:
            tl["captions"] = {"source": inputs.get("words_source", "asr"), "cues": [c for c in captions_from_words(words) if c["start"] < duration]}
        else:
            tl["captions"] = {"source": "pending_asr", "cues": []}
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    if inputs.get('concept_snapshot'):
        import vif_brand
        try:
            tl = vif_brand.apply(tl, inputs)
        except ValueError as exc:
            raise TimelineError(str(exc)) from exc
    write_json(out_dir / "timeline.json", tl)
    return tl


def load_timeline(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def validate_timeline(tl) -> list:
    bad = []
    if tl.get('concept_snapshot'):
        import vif_brand
        bad.extend(vif_brand.validate(tl))
    d = tl.get("duration") or 0
    for sid, s in tl.get("sources", {}).items():
        if s.get("kind") != "color" and not (s.get("path") and Path(s["path"]).exists()):
            bad.append(f"source {sid} file missing: {s.get('path')}")
    total = 0.0
    for i, v in enumerate(tl.get("video", [])):
        if v.get("src") not in tl.get("sources", {}):
            bad.append(f"video[{i}] uses unknown source {v.get('src')}")
        if not (v.get("out", 0) > v.get("in", 0)):
            bad.append(f"video[{i}] out {v.get('out')} must be after in {v.get('in')}")
        total += v.get("out", 0) - v.get("in", 0)
    if abs(total - d) > 0.05:
        bad.append(f"video segments last {round(total, 3)} s but duration is {d}")
    for i, a in enumerate(tl.get("audio", [])):
        if a.get("src") not in tl.get("sources", {}):
            bad.append(f"audio[{i}] uses unknown source {a.get('src')}")
        if not (a.get("out", 0) > a.get("in", 0)):
            bad.append(f"audio[{i}] out must be after in")
        if a.get("at", 0) + a.get("out", 0) - a.get("in", 0) > d + 0.05:
            bad.append(f"audio[{i}] runs past the end ({a.get('at', 0) + a['out'] - a['in']} > {d})")
    for kind, items in (("overlay", tl.get("overlays", [])), ("caption", tl.get("captions", {}).get("cues", []))):
        for i, o in enumerate(items):
            if o.get("end", 0) > d + 0.05 or o.get("start", 0) < 0 or o.get("end", 0) <= o.get("start", 0):
                bad.append(f"{kind}[{i}] '{str(o.get('text'))[:20]}' timing {o.get('start')}..{o.get('end')} outside 0..{d}")
            if kind == "overlay" and o.get("style") not in tl.get("styles", {}):
                bad.append(f"overlay[{i}] style {o.get('style')!r} is not defined")
    return bad


# ---------------- ASS ----------------

def _ass_time(t):
    t = max(0.0, t)
    cs = int(round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def _ass_text(text):
    return str(text).replace("{", "(").replace("}", ")").replace("\n", "\\N")


def write_ass(tl, path):
    styles = tl["styles"]
    lines = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {tl['canvas']['width']}", f"PlayResY: {tl['canvas']['height']}",
             "WrapStyle: 0", "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
             "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
             "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding"]
    for name, s in styles.items():
        lines.append(f"Style: {name},{s['font']},{s['size']},{s['primary']},&H000000FF,{s['outline_color']},{s['back']},{-1 if s.get('bold') else 0},0,0,0,"
                     f"100,100,0,0,{s['border_style']},{s['outline']},{s['shadow']},{s['align']},{s['margin_l']},{s['margin_r']},{s['margin_v']},1")
    lines += ["", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    for c in tl.get("captions", {}).get("cues", []):
        tags = ('{\\pos(%d,%d)}' % tuple(c['pos'])) if tl.get('concept_snapshot') and c.get('pos') else ''
        lines.append(f"Dialogue: 1,{_ass_time(c['start'])},{_ass_time(c['end'])},captions,,0,0,0,,{tags}{_ass_text(c['text'])}")
    for o in tl.get("overlays", []):
        if tl.get('concept_snapshot') and o.get('rounded_plate'):
            import vif_brand
            x,y,w,h = o['roi']
            color = vif_brand.ass_color(tl['brand_render']['palette']['accent'])
            shape = vif_brand.rounded_path(w,h)
            lines.append(f"Dialogue: 2,{_ass_time(o['start'])},{_ass_time(o['end'])},cta,,0,0,0,,"
                         f"{{\\an7\\pos({x},{y})\\p1\\bord0\\shad0\\1c{color}}}{shape}{{\\p0}}")
        tags = ""
        if o.get("pos"):
            tags += f"\\pos({int(o['pos'][0])},{int(o['pos'][1])})"
        if o.get("fade"):
            tags += f"\\fad({int(o['fade'][0])},{int(o['fade'][1])})"
        layer = 3 if o["style"] in ("hook", "cta") else 2
        lines.append(f"Dialogue: {layer},{_ass_time(o['start'])},{_ass_time(o['end'])},{o['style']},,0,0,0,,{'{' + tags + '}' if tags else ''}{_ass_text(o['text'])}")
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------- render ----------------

def _fit_chain(fit, i):
    if fit == "blur_fill":
        return (f"split=2[a{i}][b{i}];[a{i}]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=28:2,eq=brightness=-0.10[bg{i}];"
                f"[b{i}]scale={W}:{H}:force_original_aspect_ratio=decrease[fg{i}];[bg{i}][fg{i}]overlay=(W-w)/2:(H-h)/2,setsar=1")
    if fit == "blur_full":
        return f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=60:3,eq=brightness=-0.30:saturation=0.6,setsar=1"
    return f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1"


def audio_mix_graph(tl, offset=0):
    """The exact pre-normalization mix, shared by measurement and final render."""
    args,chains,labels=[],[],[]
    for j,a in enumerate(tl.get('audio',[])):
        dur=a['out']-a['in'];fade=min(.015,dur/4);ms=int(round(a['at']*1000))
        args += ['-ss',f"{a['in']:.3f}",'-t',f'{dur:.3f}','-i',tl['sources'][a['src']]['path']]
        chains.append(f'[{offset+j}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,'
                      f"afade=t=in:d={fade:.3f},afade=t=out:st={max(0,dur-fade):.3f}:d={fade:.3f},adelay={ms}:all=1,volume={a.get('gain_db',0)}dB[a{j}]")
        labels.append(f'[a{j}]')
    if labels:
        chains.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0:duration=longest,apad=whole_dur={tl['duration']:.3f},atrim=0:{tl['duration']:.3f}[amix]")
    return args,chains


def audio_normalization(args, chains):
    """Avoid loudnorm's NaN on decoded AAC silence; normal mixes keep the old filter."""
    cmd=['ffmpeg','-v','info','-nostdin',*args,'-filter_complex',
         ';'.join([*chains,'[amix]volumedetect[volume]']),'-map','[volume]','-f','null','-']
    try:
        result=subprocess.run(cmd,capture_output=True,text=True,encoding='utf-8',errors='replace')
    except OSError as exc:
        raise TimelineError(f'ffmpeg mix measurement unavailable: {exc}') from exc
    peak=re.findall(r'max_volume:\s*(-?inf|[-+]?\d+(?:\.\d+)?)\s*dB',result.stderr)
    if result.returncode or not peak or float(peak[-1])==float('inf'):
        raise TimelineError('ffmpeg mix peak measurement failed: '+result.stderr[-800:])
    return 'anull' if float(peak[-1])<=-70 else 'loudnorm=I=-16:TP=-1.5:LRA=11'


def render(tl, out_dir, log=None) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    bad = validate_timeline(tl)
    if bad:
        raise TimelineError("timeline invalid: " + "; ".join(bad[:6]))
    write_json(out_dir / "timeline.json", tl)
    fonts = out_dir / "fonts"
    fonts.mkdir(exist_ok=True)
    if tl.get('concept_snapshot'):
        import vif_brand
        vif_brand.copy_fonts(tl, fonts)
    for name in {s["font"] for s in tl["styles"].values()}:
        for f in FONT_FILES.get(name, []):
            if Path(f).exists() and not (fonts / Path(f).name).exists():
                shutil.copyfile(f, fonts / Path(f).name)
    write_ass(tl, out_dir / "timeline.ass")
    fps = tl["canvas"]["fps"]
    D = tl["duration"]
    args, chains, vlabels, n = [], [], [], 0
    for i, v in enumerate(tl["video"]):
        src = tl["sources"][v["src"]]
        dur = v["out"] - v["in"]
        frames = max(1, int(round(dur * fps)))
        motion = v.get("motion")
        if src["kind"] == "color":
            args += ["-f", "lavfi", "-t", f"{dur:.3f}", "-i", f"color=c={src['color']}:s={W}x{H}:r={fps}"]
            body = "setsar=1"
        elif src["kind"] == "image" and motion:
            args += ["-i", src["path"]]
            a, b = motion["from"], motion["to"]
            body = (_fit_chain(v["fit"], i) + f",scale={W * 2}:{H * 2},zoompan=z='{a}+({b}-{a})*on/{max(1, frames - 1)}':"
                    f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={fps}")
        elif src["kind"] == "image":
            args += ["-loop", "1", "-framerate", str(fps), "-t", f"{dur:.3f}", "-i", src["path"]]
            body = _fit_chain(v["fit"], i)
        else:
            args += ["-ss", f"{v['in']:.3f}", "-t", f"{dur:.3f}", "-i", src["path"]]
            body = _fit_chain(v["fit"], i)
        chains.append(f"[{n}:v]{body},fps={fps},tpad=stop_mode=clone:stop_duration={dur:.3f},trim=end_frame={frames},setpts=PTS-STARTPTS,format=yuv420p[v{i}]")
        vlabels.append(f"[v{i}]")
        n += 1
    chains.append(f"{''.join(vlabels)}concat=n={len(vlabels)}:v=1:a=0[vcat]")
    has_text = bool(tl.get("overlays") or tl.get("captions", {}).get("cues"))
    chains.append("[vcat]subtitles=timeline.ass:fontsdir=fonts[vout]" if has_text else "[vcat]null[vout]")
    has_audio=bool(tl.get('audio'))
    if has_audio:
        normalization=audio_normalization(*audio_mix_graph(tl))
        audio_args,audio_chains=audio_mix_graph(tl,n)
        args+=audio_args;chains+=audio_chains
        chains.append(f'[amix]{normalization},aresample=48000[aout]')
    video = out_dir / f"{tl['id']}.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", *args, "-filter_complex", ";".join(chains), "-map", "[vout]"]
    if has_audio:
        cmd += ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
    else:
        cmd += ["-an"]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-profile:v", "high", "-pix_fmt", "yuv420p", "-r", str(fps), "-g", str(fps * 2),
            "-movflags", "+faststart", "-t", f"{D:.3f}", video.name]
    (out_dir / "render_cmd.json").write_text(json.dumps(cmd, ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        r = subprocess.run(cmd, cwd=out_dir, capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError as exc:
        raise TimelineError(f'ffmpeg render unavailable: {exc}') from exc
    if r.returncode != 0:
        raise TimelineError(f"ffmpeg render failed ({r.returncode}): {r.stderr.strip()[-800:]}")
    return {"video": str(video), "timeline": str(out_dir / "timeline.json"), "ass": str(out_dir / "timeline.ass"), "stderr": r.stderr.strip()[-400:]}


def render_audio_mix(tl, out_wav) -> str:
    """The timeline's audio alone (16 kHz mono wav) — what ASR listens to before captions exist."""
    args, chains, labels = [], [], []
    for j, a in enumerate(tl.get("audio", [])):
        dur = a["out"] - a["in"]
        args += ["-ss", f"{a['in']:.3f}", "-t", f"{dur:.3f}", "-i", tl["sources"][a["src"]]["path"]]
        chains.append(f"[{j}:a]aresample=16000,aformat=channel_layouts=mono,atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,adelay={int(round(a['at'] * 1000))}:all=1[a{j}]")
        labels.append(f"[a{j}]")
    if not labels:
        raise TimelineError("timeline has no audio")
    chains.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0:duration=longest,atrim=0:{tl['duration']:.3f}[m]")
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", *args, "-filter_complex", ";".join(chains), "-map", "[m]", "-ar", "16000", "-ac", "1", str(out_wav)], check=True)
    except (OSError,subprocess.CalledProcessError) as exc:
        raise TimelineError(f'ffmpeg audio mix unavailable: {exc}') from exc
    return str(out_wav)


# ---------------- package ----------------

def sources_digest(rd, tl):
    """Same canonical, verified media evidence used by bind_qa's source hash."""
    import hf_cli as H
    from core import read_json
    from vif_assets import canonical_index, digest
    bdir = Path(rd).parent.parent
    batch = read_json(bdir / 'batch.json', {}) or {}
    if not batch.get('concept_bridge'):
        raise ValueError('concept source batch is missing')
    journal = H.J.load_jobs(bdir, H._mini(batch))
    media = read_json(bdir / 'media.json', {}) or {}
    sources = {}
    for item in batch['items']:
        if item.get('output_id') != tl['id']: continue
        source = batch['items'][canonical_index(batch['items'], item['index'])]
        record = media.get(str(source['index']))
        H.verify_source(bdir, source, record, journal)
        sources[str(source['index'])] = dict(job_id=record['job_id'], sha256=record['sha256'])
    if not sources:
        raise ValueError('concept sources are missing')
    return digest(sources)


def qa_fresh(rd, tl, qa):
    from vif_assets import digest
    if not qa:
        return False
    try:
        if (qa.get('video_sha256') != sha256_file(Path(rd) / f"{tl['id']}.mp4")
                or qa.get('timeline_sha256') != digest(tl)):
            return False
        if tl.get('concept_snapshot'):
            return bool(qa.get('sources_sha256')) and qa['sources_sha256'] == sources_digest(rd, tl)
        return True
    except (OSError, ValueError, KeyError):
        return False


def package(render_dirs, dest, title, statics=(), extra=None) -> dict:
    """dest/videos/<id>/(mp4, timeline.json, qa.json, contact.jpg, captions.srt, script.txt) + statics/ + manifest.json + gallery.html + zip."""
    dest = Path(dest)
    if dest.exists() and (not dest.is_dir() or any(dest.iterdir())):
        raise TimelineError(f"package destination is not empty: {dest}")
    (dest / "videos").mkdir(parents=True, exist_ok=True)
    man = {"title": title, "created": now_iso(), "videos": [], "statics": [], "extra": extra or {}, 'approved': [], 'excluded': []}
    for rd in map(Path, render_dirs):
        tl = load_timeline(rd / "timeline.json")
        qa = json.loads((rd / "qa.json").read_text(encoding="utf-8")) if (rd / "qa.json").exists() else None
        states = (qa or {}).get('states', {})
        fresh = qa_fresh(rd, tl, qa)
        from production import text_qa_policy
        policy = tl.get('concept_snapshot', {}).get('controls', tl)
        text_check = text_qa_policy(policy, (qa or {}).get('text_check'),
                                   [o.get('text', '') for o in tl.get('overlays', [])],
                                   [o.get('text', '') for o in tl.get('captions', {}).get('cues', [])],
                                   tl.get('labels', []), require_evidence=True)
        if qa is not None:
            qa['text_check'] = text_check
        states = dict(states, text=text_check.get('status', 'UNVERIFIED'))
        approved = fresh and bool(qa and qa.get('pass')) and all(states.get(k) == 'PASS' for k in ('technical','copy','semantic','text','human'))
        if approved:
            man['approved'].append(tl['id'])
        else:
            man['excluded'].append({'id':tl['id'], 'states':states, 'reason':'FAIL/UNVERIFIED' if fresh else 'qa_stale'})
        # Concept previews stay in their render directory; approved export contains
        # only evidence-complete results. Legacy review packages retain their layout.
        if (tl.get('concept_snapshot') and not approved) or text_check.get('forbidden_text'):
            continue
        vd = dest / "videos" / tl["id"]
        vd.mkdir(parents=True, exist_ok=True)
        mp4 = rd / f"{tl['id']}.mp4"
        shutil.copyfile(mp4, vd / mp4.name)
        for name in ("timeline.json", "timeline.ass", "qa.json", "contact.jpg", "asr_words.json", "caption_alignment.json", "inputs.json"):
            if (rd / name).exists():
                shutil.copyfile(rd / name, vd / name)
        if qa is not None:
            qa.update(states=states, approved=approved)
            if text_check.get('status') != 'PASS':
                qa['pass'] = False
            write_json(vd / 'qa.json', qa)
        with open(vd / "captions.srt", "w", encoding="utf-8") as fh:
            for k, c in enumerate(tl.get("captions", {}).get("cues", []), 1):
                f = lambda t: f"{int(t // 3600):02d}:{int(t // 60 % 60):02d}:{int(t % 60):02d},{int(round((t % 1) * 1000)) % 1000:03d}"
                fh.write(f"{k}\n{f(c['start'])} --> {f(c['end'])}\n{c['text']}\n\n")
        (vd / "script.txt").write_text("\n".join(f"[{l['beat']}] {l['text']}" for l in tl.get("script", {}).get("lines", [])) + "\n", encoding="utf-8")
        p = probe(vd / mp4.name)
        man["videos"].append({"id": tl["id"], "title": tl["title"], "template": tl["template"], "file": f"videos/{tl['id']}/{mp4.name}",
                              "sha256": sha256_file(vd / mp4.name), "bytes": (vd / mp4.name).stat().st_size, "duration": p.get("duration"),
                              "video": p.get("video"), "audio": p.get("audio"), "rehearsal": tl.get("rehearsal", False),
                              "disclosure": tl.get("disclosure", ""), "labels": tl.get("labels", []),
                              "qa_pass": fresh and bool(qa and qa.get("pass")), "qa_failed_checks": [c["name"] for c in (qa or {}).get("checks", []) if not c["ok"]],
                              'qa_states':states, 'approved':approved,
                              "sources": [{"sid": sid, "path": s.get("path"), "kind": s["kind"], "sha256": s.get("sha256"), "provenance": s.get("provenance")}
                                          for sid, s in tl["sources"].items()],
                              "script": tl.get("script", {}).get("lines", [])})
    if statics:
        (dest / "statics").mkdir(exist_ok=True)
        for s in map(Path, statics):
            shutil.copyfile(s, dest / "statics" / s.name)
            pr = probe(s)
            man["statics"].append({"file": f"statics/{s.name}", "source": str(s), "sha256": sha256_file(s), "width": (pr.get("video") or {}).get("width"),
                                   "height": (pr.get("video") or {}).get("height")})
    write_json(dest / "manifest.json", man)
    cards = []
    for v in man["videos"]:
        warn = f"<p class='rh'>{html.escape(v['disclosure'])}</p>" if v["rehearsal"] else ""
        qa = "QA pass" if v["qa_pass"] else "QA FAIL: " + ", ".join(v["qa_failed_checks"])
        cards.append(f"<div class='c'>{warn}<video src='{html.escape(v['file'])}' controls playsinline preload='metadata'></video>"
                     f"<h3>{html.escape(v['title'])}</h3><p>{html.escape(v['template'])} · {v['duration'] and round(v['duration'], 2)} s · {html.escape(qa)}</p>"
                     f"<p class='s'>{'<br>'.join(html.escape(l['text']) for l in v['script'])}</p>"
                     f"<p><a href='{html.escape(str(Path(v['file']).parent))}/contact.jpg'>contact sheet</a> · <a href='{html.escape(str(Path(v['file']).parent))}/timeline.json'>timeline.json</a></p></div>")
    for s in man["statics"]:
        cards.append(f"<div class='c'><img src='{html.escape(s['file'])}'><p>{html.escape(Path(s['file']).name)}</p></div>")
    (dest / "gallery.html").write_text(
        "<!doctype html><meta charset='utf-8'><title>" + html.escape(title) + "</title><style>body{font-family:system-ui;background:#0d1630;color:#eee;padding:20px}"
        ".g{display:flex;flex-wrap:wrap;gap:18px}.c{width:300px;background:#16224a;padding:10px;border-radius:8px}video,img{width:100%}"
        ".rh{background:#b8860b;color:#000;font-weight:700;padding:6px}.s{font-size:12px;color:#bcd}a{color:#9cf}</style>"
        f"<h1>{html.escape(title)}</h1><div class='g'>{''.join(cards)}</div>", encoding="utf-8")
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", title).strip("_") or "package"
    zpath = dest / f"{slug}.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(dest.rglob("*")):
            if f.is_file() and f != zpath:
                z.write(f, f.relative_to(dest).as_posix())
    return {"manifest": str(dest / "manifest.json"), "gallery": str(dest / "gallery.html"), "zip": str(zpath)}


# ---------------- CLI ----------------

def register(sp, common):
    s = sp.add_parser("render"); common(s)
    s.add_argument("--timeline", required=True, help="timeline.json (edit it, then render again)")
    s.add_argument("--dest", help="render dir (default: the timeline's folder)")
    s.set_defaults(fn=cmd_render)
    s = sp.add_parser("timeline"); common(s)
    s.add_argument("--template", required=True, choices=["talking_presenter", "montage", "chat", "text_motion", "living_static"], help='render template ID')
    s.add_argument("--inputs", required=True, help="inputs JSON (clips/voice/stills/backdrop/static, script, words, hook, cta, labels, id)")
    s.add_argument("--dest", required=True, help='local destination directory or file')
    s.set_defaults(fn=cmd_timeline)
    s = sp.add_parser("qa"); common(s)
    s.add_argument("--render", required=True, help="render dir with timeline.json and <id>.mp4")
    s.add_argument("--asr", action="store_true", help="run local ASR (faster-whisper via uv) on the rendered file")
    s.add_argument('--review', help='hash-bound human review JSON; missing view stays UNVERIFIED')
    s.set_defaults(fn=cmd_qa)
    s = sp.add_parser("asr"); common(s)
    s.add_argument("--media", required=True, help='local media file'); s.add_argument("--dest", required=True, help='local destination directory or file')
    s.set_defaults(fn=cmd_asr)
    s = sp.add_parser("package"); common(s)
    s.add_argument("--renders", required=True, help="comma-separated render dirs"); s.add_argument("--dest", required=True, help='local destination directory or file')
    s.add_argument("--title", required=True, help='package or asset title'); s.add_argument("--statics", help="comma-separated static image files")
    s.set_defaults(fn=cmd_package)


def cmd_timeline(a):
    inputs = json.loads(Path(a.inputs).read_text(encoding="utf-8-sig"))
    tl = build_timeline(a.template, inputs, a.dest)
    print(f"-> {Path(a.dest) / 'timeline.json'} ({tl['duration']} s, {len(tl['video'])} shots, {len(tl['captions']['cues'])} captions)")
    return 0


def cmd_render(a):
    tl = load_timeline(a.timeline)
    try:
        res = render(tl, a.dest or Path(a.timeline).parent)
    except TimelineError as e:
        print(str(e), file=sys.stderr)
        return 3
    print(f"-> {res['video']}")
    return 0


def cmd_qa(a):
    import vif_qa as Q
    rd = Path(a.render)
    tl = load_timeline(rd / "timeline.json")
    words = None
    if a.asr:
        words = Q.run_asr(rd / f"{tl['id']}.mp4", rd / "asr_final.json")["words"]
    review = json.loads(Path(a.review).read_text(encoding='utf-8')) if a.review else None
    qa = Q.qa_video(rd / f"{tl['id']}.mp4", tl, asr_words=words, review=review)
    Q.save_qa(qa, rd)
    for c in qa["checks"]:
        print(f"{'ok ' if c['ok'] else 'FAIL'} {c['name']}: {c.get('value')}")
    print("QA PASS" if qa["pass"] else "QA FAIL")
    return 0 if qa["pass"] else 4


def cmd_asr(a):
    import vif_qa as Q
    r = Q.run_asr(a.media, Path(a.dest))
    print(f"-> {a.dest} ({len(r['words'])} words, language {r.get('language')})")
    return 0


def cmd_package(a):
    try:
        res = package([x for x in a.renders.split(",") if x], a.dest, a.title, [x for x in (a.statics or "").split(",") if x])
    except TimelineError as exc:
        print(str(exc), file=sys.stderr)
        return 4
    print(f"-> {res['gallery']}\n-> {res['zip']}")
    return 0
