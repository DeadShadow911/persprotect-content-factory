# -*- coding: utf-8 -*-
"""Podcast video assembly: voices, animatic, final edit, QA, contact sheet (lesson 12).

Usage (these functions are called by a CLI or tested directly):
  voices(plan, out, voices, tts) -> voices_doc
  animatic(plan, frames, voices_doc, out, hook, cta, render) -> result
  assemble(plan, clips, out, hook, cta, asr, render, screen) -> result
  qa_final(result, plan, reader) -> qa_result
  sheet(video, dest, every, runner) -> path
  register(sub, common) -> add subcommands
"""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from core import now_iso, write_json  # noqa: E402
import vif_edit  # noqa: E402

# ---------------------------------------------------------------------------
# defaults
# ---------------------------------------------------------------------------

DEFAULT_VOICES = {"A": "en-US-AndrewNeural", "B": "en-US-JennyNeural"}
DEFAULT_RATE = "-4%"
TTS_PACKAGE = "edge-tts==7.3.1"
ASR_PACKAGE = "faster-whisper"

HOOK_STYLE = {
    "font": "Arial", "size": 66, "bold": True,
    "primary": "&H00141414", "outline_color": "&H00FFFFFF",
    "back": "&H00FFFFFF", "border_style": 3, "outline": 24,
    "shadow": 0, "align": 8, "margin_l": 90, "margin_r": 90,
    "margin_v": 130,
}

CTA_STYLE = {
    "font": "Arial", "size": 62, "bold": True,
    "primary": "&H00FFFFFF", "outline_color": "&H00D97A1F",
    "back": "&H00D97A1F", "border_style": 3, "outline": 24,
    "shadow": 0, "align": 2, "margin_l": 120, "margin_r": 120,
    "margin_v": 250,
}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _run_tts(request, out_dir):
    """Default TTS runner: calls explainer_tts.py through uv."""
    out_dir = Path(out_dir)
    req_path = out_dir / "request.json"
    write_json(req_path, request)
    try:
        r = subprocess.run(
            ["uv", "run", "--no-project", "--with", TTS_PACKAGE, "python",
             str(HERE / "explainer_tts.py"), str(req_path), str(out_dir)],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=900,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(f"uv not on PATH: {exc}") from exc
    if r.returncode != 0:
        # Check if NoAudioReceived in stderr
        err = (r.stderr or r.stdout or "").strip()[-600:]
        raise RuntimeError(f"TTS failed: {err}")
    try:
        return json.loads(r.stdout)
    except (ValueError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"TTS summary parse error: {exc}") from exc


def _default_asr(path):
    """Run vif_asr.py via uv, return dict with words."""
    path = Path(path)
    out_json = path.with_suffix(".asr.json")
    try:
        r = subprocess.run(
            ["uv", "run", "--no-project", "--with", ASR_PACKAGE, "python",
             str(HERE / "vif_asr.py"), str(path), str(out_json), "small"],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=900,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(f"uv not on PATH: {exc}") from exc
    if r.returncode != 0:
        raise RuntimeError(f"ASR failed: {(r.stderr or r.stdout).strip()[-600:]}")
    result = json.loads(out_json.read_text(encoding="utf-8"))
    # Normalise words to {w, s, e}
    words = []
    for w in result.get("words", []):
        words.append({"w": w["w"], "s": w["s"], "e": w["e"]})
    return {"words": words}


def _sha256(obj):
    """SHA-256 hex of a JSON-encodable object."""
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return __import__("hashlib").sha256(raw).hexdigest()


def _cover_segments(duration, entries):
    """Split one clip/turn into ordered video segments with cover inserts.

    *entries* — ``[{"image": path, "from": 0.35, "to": 0.9}, ...]`` where
    ``from``/``to`` are fractions of *duration* (0..1).  Returns a list of
    ``{"kind": "clip"|"image", "path": str|None, "start": float, "end": float}``
    covering *duration* with no gaps; segments shorter than 0.25 s are glued
    to a neighbour, and the sum of the segments equals *duration*.
    """
    duration = float(duration or 0.0)
    entries = [e for e in (entries or []) if isinstance(e, dict)]
    if duration <= 0 or not entries:
        return [{"kind": "clip", "path": None, "start": 0.0, "end": duration}]

    def _frac(v, default):
        try:
            return float(v)
        except (TypeError, ValueError):
            return default

    ordered = sorted(entries, key=lambda e: (_frac(e.get("from"), 1.0), _frac(e.get("to"), 1.0)))
    out = []
    cur = 0.0
    for e in ordered:
        f = max(cur, min(duration, _frac(e.get("from"), 0.0) * duration))
        t = max(f, min(duration, _frac(e.get("to"), 1.0) * duration))
        if f - cur > 1e-9:
            out.append({"kind": "clip", "path": None, "start": round(cur, 3), "end": round(f, 3)})
        if t - f > 1e-9:
            out.append({"kind": "image", "path": e.get("image"), "start": round(f, 3), "end": round(t, 3)})
        cur = max(cur, t)
    if duration - cur > 1e-9:
        out.append({"kind": "clip", "path": None, "start": round(cur, 3), "end": round(duration, 3)})
    return _glue_short(out, 0.25)


def _glue_short(segs, min_len):
    """Glue segments shorter than *min_len* seconds into a neighbour (sum kept)."""
    segs = [dict(s) for s in segs]
    if len(segs) < 2:
        return segs
    # Leading short segments are absorbed by the next one (cover starts at 0).
    while len(segs) >= 2 and segs[0]["end"] - segs[0]["start"] < min_len:
        first = segs.pop(0)
        segs[0]["start"] = first["start"]
    # Any other short segment is absorbed by the previous one.
    out = []
    for s in segs:
        if out and s["end"] - s["start"] < min_len:
            out[-1]["end"] = s["end"]
        else:
            out.append(dict(s))
    return out


# ---------------------------------------------------------------------------
# 1. voices
# ---------------------------------------------------------------------------

def voices(plan, out, voices=None, tts=None):
    """Generate TTS audio for every turn in *plan*.

    *voices* — optional dict overriding speaker-to-voice mapping.
    *tts* — callable ``tts(request, out_dir)``; default runs *explainer_tts.py*.
    Returns ``{"turns": [...]}``.
    """
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)

    voice_map = dict(DEFAULT_VOICES)
    if voices:
        voice_map.update(voices)

    # Collect all turns across all clips, preserving order
    all_turns = []
    seen_n = set()
    for clip in plan.get("clips", []):
        for turn in clip.get("turns", []):
            n = turn["n"]
            if n not in seen_n:
                seen_n.add(n)
                all_turns.append(turn)

    # Group by speaker
    by_speaker = {}
    for turn in all_turns:
        by_speaker.setdefault(turn["speaker"], []).append(turn)

    results = []

    for speaker in sorted(by_speaker, key=lambda s: {"A": 0, "B": 1}.get(s, 0)):
        turns = by_speaker[speaker]
        voice = voice_map.get(speaker, DEFAULT_VOICES.get(speaker, "en-US-AndrewNeural"))

        # Determine which turns still need TTS (sidecar .txt with matching text)
        need_tts = []
        for t in turns:
            n = t["n"]
            txt_path = out / f"{n}.txt"
            if txt_path.is_file() and txt_path.read_text(encoding="utf-8").strip() == t["text"].strip():
                # Already voiced with same text — keep existing files
                continue
            need_tts.append(t)

        if need_tts:
            # Build TTS request for this speaker
            lines = [{"i": t["n"] - 1, "text": t["text"]} for t in need_tts]
            request = {"voice": voice, "rate": DEFAULT_RATE, "lines": lines}

            # Retry up to 4 times for missing/NoAudioReceived
            remaining = list(need_tts)
            for attempt in range(4):
                if not remaining:
                    break
                req_lines = [{"i": t["n"] - 1, "text": t["text"]} for t in remaining]
                req = {"voice": voice, "rate": DEFAULT_RATE, "lines": req_lines}
                try:
                    if tts is not None:
                        tts(req, out)
                    else:
                        _run_tts(req, out)
                except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
                    # After last attempt, raise
                    if attempt >= 3:
                        raise ValueError(f"TTS failed after retries: {exc}") from exc
                # Check which files now exist
                still_missing = []
                for t in remaining:
                    mp3_path = out / f"{t['n'] - 1:02d}.mp3"
                    js_path = out / f"{t['n'] - 1:02d}.json"
                    if not mp3_path.is_file() or not js_path.is_file():
                        still_missing.append(t)
                remaining = still_missing

            if remaining:
                raise ValueError(
                    f"TTS failed after retries for turns: "
                    f"{[t['n'] for t in remaining]}"
                )

        # Read results for this speaker's turns
        for t in turns:
            n = t["n"]
            idx = n - 1
            mp3_path = out / f"{idx:02d}.mp3"
            js_path = out / f"{idx:02d}.json"

            if not mp3_path.is_file() or not js_path.is_file():
                raise ValueError(f"Missing TTS output for turn {n}")

            words_data = json.loads(js_path.read_text(encoding="utf-8"))
            words = []
            for w in words_data:
                words.append({
                    "w": w["w"],
                    "s": float(w["t"]),
                    "e": float(w["t"]) + float(w["d"]),
                })

            seconds = round(words[-1]["e"] + 0.2, 3) if words else 0.0

            # Write sidecar .txt for future reuse check
            (out / f"{n}.txt").write_text(t["text"].strip(), encoding="utf-8")

            results.append({
                "n": n,
                "speaker": speaker,
                "text": t["text"],
                "mp3": str(mp3_path),
                "words": words,
                "seconds": seconds,
            })

    # Sort by turn number
    results.sort(key=lambda r: r["n"])

    doc = {"turns": results}
    write_json(out / "voices.json", doc)
    return doc


# ---------------------------------------------------------------------------
# 2. animatic
# ---------------------------------------------------------------------------

def animatic(plan, frames, voices_doc, out, hook, cta=None, render=None, covers=None, styles=None):
    """Build an animatic draft (still frames + voiceovers + captions + overlays).

    *frames* — ``{"cam_A": path, "cam_B": path}`` (may also have ``"master"``).
    *voices_doc* — output of :func:`voices`.
    *hook* — hook overlay text.
    *cta* — optional CTA overlay text.
    *render* — callable ``render(timeline, out_dir)``; default ``vif_edit.render``.
    *covers* — optional ``{clip or turn number: [{"image": path, "from": 0.35,
    "to": 0.9}]}``; on those fractions of a turn the still frame is replaced
    by the cover image with a light push-in. Sound is not interrupted.
    Returns ``{"video": str, "duration": float, "kind": "animatic", "paid": False}``.
    """
    from anim import ensure_ffmpeg
    ensure_ffmpeg()
    if render is None:
        render = vif_edit.render

    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)

    voice_by_n = {t["n"]: t for t in voices_doc["turns"]}

    # Build segments: one per turn
    segments = []  # each: start, end, image, voice, turn
    current = 0.0
    for clip in plan.get("clips", []):
        ff = clip.get("first_frame", "cam_A")
        for turn in clip.get("turns", []):
            vt = voice_by_n.get(turn["n"])
            if vt is None:
                raise ValueError(f"voices doc missing turn {turn['n']}")
            seg_dur = vt["seconds"] + 0.12
            # Resolve image
            img = _resolve_frame(frames, ff, turn["speaker"], plan.get("production", "turns"))
            clip_num = clip.get("number")
            cover_entries = (covers or {}).get(clip_num)
            if cover_entries is None and len(clip.get("turns", [])) == 1:
                cover_entries = (covers or {}).get(turn["n"])
            segments.append({
                "start": round(current, 3),
                "end": round(current + seg_dur, 3),
                "image": img,
                "voice": vt,
                "turn": turn,
                "covers": [dict(c) for c in (cover_entries or [])],
            })
            current += seg_dur

    total_duration = round(current, 3)

    # Build timeline
    sha_short = plan.get("sha256", "000000000000")[:12]
    tl = vif_edit._new(
        {"id": f"POD-{sha_short}-animatic", "title": plan.get("title", "Podcast")},
        "talking_presenter",
    )
    tl["duration"] = total_duration

    # Styles: override hook, captions, cta
    tl["styles"]["hook"] = dict(HOOK_STYLE)
    # captions: default + size=82, outline=7, margin_v=430
    tl["styles"]["captions"]["size"] = 82
    tl["styles"]["captions"]["outline"] = 7
    tl["styles"]["captions"]["margin_v"] = 430
    if cta:
        tl["styles"]["cta"] = dict(CTA_STYLE)
    tl["styles"].update(styles or {})

    # Sections
    hook_end = min(4.5, sum(s["voice"]["seconds"] for s in segments[:2]))
    hook_end = round(hook_end, 3)
    if (styles or {}).get("hook", {}).get("align") == 2:
        hook_end = round(segments[0]["voice"]["seconds"], 3)
    # Find CTA section: start of first CTA turn, end of last CTA turn
    cta_start = total_duration
    cta_end = total_duration
    if cta:
        for s in segments:
            if s["turn"].get("role") == "cta":
                if s["start"] < cta_start:
                    cta_start = s["start"]
                if s["end"] > cta_end:
                    cta_end = s["end"]
    if not cta or cta_start >= total_duration:
        cta_start = total_duration
        cta_end = total_duration

    tl["sections"] = [
        {"name": "hook", "start": 0.0, "end": hook_end},
        {"name": "body", "start": hook_end, "end": cta_start},
        {"name": "cta", "start": cta_start, "end": cta_end},
    ]

    # Hook overlay
    hook_text = hook
    if len(hook_text) > 26:
        # Wrap to two lines at space nearest to middle
        mid = len(hook_text) // 2
        best_pos = -1
        best_dist = len(hook_text)
        for m in re.finditer(r"\s", hook_text):
            d = abs(m.start() - mid)
            if d < best_dist:
                best_dist = d
                best_pos = m.start()
        if best_pos > 0:
            hook_text = hook_text[:best_pos] + "\n" + hook_text[best_pos + 1:]
    tl["overlays"].append({
        "text": hook_text,
        "start": 0.0,
        "end": round(min(hook_end, total_duration), 3),
        "style": "hook",
    })

    # CTA overlay — only on turns with role='cta'
    if cta:
        for s in segments:
            if s["turn"].get("role") == "cta":
                tl["overlays"].append({
                    "text": cta,
                    "start": s["start"],
                    "end": s["end"],
                    "style": "cta",
                })

    # Add video, audio, captions per segment
    for seg in segments:
        img = seg["image"]
        if img is None:
            raise ValueError(f"No frame image for turn {seg['turn']['n']}")
        dur = round(seg["end"] - seg["start"], 3)
        # Motion: odd -> push_in, even -> pull_out (based on segment index in animatic)
        seg_idx = segments.index(seg)
        if seg_idx % 2 == 0:
            frame_motion = {"type": "push_in", "from": 1.0, "to": 1.05}
        else:
            frame_motion = {"type": "pull_out", "from": 1.05, "to": 1.0}

        cover_entries = seg.get("covers") or []
        if cover_entries:
            for vseg in _cover_segments(dur, cover_entries):
                if vseg["kind"] == "image":
                    if not vseg.get("path"):
                        raise ValueError(f"cover image missing for turn {seg['turn']['n']}")
                    cover_sid = vif_edit._add_source(tl, vseg["path"], "image")
                    tl["video"].append({
                        "src": cover_sid,
                        "in": 0.0,
                        "out": round(vseg["end"] - vseg["start"], 3),
                        "fit": "cover",
                        "motion": {"type": "push_in", "from": 1.0, "to": 1.04},
                    })
                else:
                    sid = vif_edit._add_source(tl, img, "image")
                    tl["video"].append({
                        "src": sid,
                        "in": 0.0,
                        "out": round(vseg["end"] - vseg["start"], 3),
                        "fit": "cover",
                        "motion": frame_motion,
                    })
        else:
            sid = vif_edit._add_source(tl, img, "image")
            tl["video"].append({
                "src": sid,
                "in": 0.0,
                "out": dur,
                "fit": "cover",
                "motion": frame_motion,
            })

        # Audio
        mp3_path = seg["voice"]["mp3"]
        audio_sid = vif_edit._add_source(tl, mp3_path, "audio")
        tl["audio"].append({
            "src": audio_sid,
            "in": 0.0,
            "out": seg["voice"]["seconds"],
            "at": seg["start"],
        })

        # Captions
        words = seg["voice"]["words"]
        cues = vif_edit.captions_from_words(words, max_words=4, max_chars=24)
        for c in cues:
            c["start"] = round(c["start"] + seg["start"], 3)
            c["end"] = round(c["end"] + seg["start"], 3)
        tl["captions"]["cues"].extend(cues)

    if (styles or {}).get("hook", {}).get("align") == 2:
        tl["captions"]["cues"] = [c for c in tl["captions"]["cues"] if c["start"] >= hook_end - 0.05]

    # Render
    result = render(tl, out)
    result["duration"] = total_duration
    result["kind"] = "animatic"
    result["paid"] = False

    write_json(out / "animatic.json", result)
    return result


def _resolve_frame(frames, first_frame, speaker, production):
    """Determine the image path for a segment."""
    if first_frame in ("cam_A", "cam_B"):
        return frames.get(first_frame)
    if first_frame == "master":
        return frames.get("master") or frames.get("cam_A")
    # Fallback: series/intone with 'previous_last_frame' etc.
    if production in ("series", "intone"):
        return frames.get("master") or frames.get("cam_A")
    return frames.get("cam_" + speaker, frames.get("cam_A"))


# ---------------------------------------------------------------------------
# 3. assemble
# ---------------------------------------------------------------------------

def assemble(plan, clips, out, hook, cta=None, asr=None, render=None, screen=None, covers=None, styles=None):
    """Assemble final podcast from real video clips.

    *clips* — ``[{"number": N, "path": str}, ...]`` in plan order.
    *asr* — callable ``asr(video_path)`` returning ``{"words": [{"w","s","e"}]}``.
    *render* — callable ``render(timeline, out_dir)``.
    *screen* — optional product image path. Replaces video in CTA clips.
    *covers* — optional ``{clip number: [{"image": path, "from": 0.35, "to": 0.9}]}``;
    on those fractions of the clip the picture is replaced by a still cover image
    with a light push-in, while the audio keeps running. *screen* is only used
    for clips that have no covers.
    Returns ``{"video": str, "duration": float, "kind": "final", "cues": [...], "clips": [...]}``.
    """
    from anim import ensure_ffmpeg
    ensure_ffmpeg()
    if render is None:
        render = vif_edit.render
    if asr is None:
        asr = _default_asr

    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)

    clip_map = {c["number"]: c for c in clips}
    production = plan.get("production", "turns")

    # Build timeline
    sha_short = plan.get("sha256", "000000000000")[:12]
    tl = vif_edit._new(
        {"id": f"POD-{sha_short}-final", "title": plan.get("title", "Podcast")},
        "talking_presenter",
    )

    # Styles: same as animatic
    tl["styles"]["hook"] = dict(HOOK_STYLE)
    tl["styles"]["captions"]["size"] = 82
    tl["styles"]["captions"]["outline"] = 7
    tl["styles"]["captions"]["margin_v"] = 430
    if cta:
        tl["styles"]["cta"] = dict(CTA_STYLE)
    tl["styles"].update(styles or {})

    # Process each clip in plan order
    current_time = 0.0
    clip_results = []
    all_captions = []
    hook_overlay_added = False
    cta_clip_regions = []  # (start, end) for cta overlays

    for plan_clip in plan.get("clips", []):
        clip_n = plan_clip["number"]
        clip_info = clip_map.get(clip_n)
        if clip_info is None:
            raise ValueError(f"Clip {clip_n} is in plan but not provided in clips argument")
        clip_path = Path(clip_info["path"])
        if not clip_path.is_file():
            raise ValueError(f"Clip file not found: {clip_path}")

        # Concatenate turn texts for this clip
        script_text = " ".join(t["text"] for t in plan_clip["turns"])

        # Run ASR
        asr_result = asr(str(clip_path))
        words = asr_result.get("words", [])

        # Align script
        from vif_qa import HOMOPHONES
        aligned = vif_edit.align_script(script_text, words, HOMOPHONES)
        if aligned.get("mismatches"):
            mm = aligned["mismatches"]
            raise ValueError(
                f"clip {clip_n}: speech differs from the approved line: "
                f"{json.dumps(mm, ensure_ascii=False)}"
            )
        aligned_words = aligned["words"]

        # Determine clip end
        if production == "turns":
            # End at last word + 0.25, capped at file duration
            probe_result = vif_edit.probe(str(clip_path))
            file_dur = probe_result.get("duration", 1e9) or 1e9
            if aligned_words:
                clip_end = min(round(aligned_words[-1]["e"] + 0.25, 3), file_dur)
            else:
                clip_end = 0.0
        else:
            clip_end = plan_clip.get("duration", 0.0)

        # Determine if this clip needs screen replacement
        has_cta = any(t.get("role") == "cta" for t in plan_clip["turns"])
        use_screen = screen and has_cta

        # Cover inserts for this clip (clip number, or turn number for a single-turn clip)
        cover_entries = (covers or {}).get(clip_n)
        if cover_entries is None and len(plan_clip.get("turns", [])) == 1:
            cover_entries = (covers or {}).get(plan_clip["turns"][0]["n"])
        cover_entries = cover_entries or []

        if cover_entries:
            # Video: clip segments with still cover images; sound from the clip is untouched
            for vseg in _cover_segments(clip_end, cover_entries):
                if vseg["kind"] == "image":
                    if not vseg.get("path"):
                        raise ValueError(f"cover image missing for clip {clip_n}")
                    img_sid = vif_edit._add_source(tl, vseg["path"], "image")
                    tl["video"].append({
                        "src": img_sid,
                        "in": 0.0,
                        "out": round(vseg["end"] - vseg["start"], 3),
                        "fit": "cover",
                        "motion": {"type": "push_in", "from": 1.0, "to": 1.04},
                    })
                else:
                    vid_sid = vif_edit._add_source(tl, str(clip_path))
                    tl["video"].append({
                        "src": vid_sid,
                        "in": round(vseg["start"], 3),
                        "out": round(vseg["end"], 3),
                        "fit": "cover",
                        "motion": None,
                    })
        elif use_screen:
            # Video: screen image (fit cover)
            img_sid = vif_edit._add_source(tl, screen, "image")
            tl["video"].append({
                "src": img_sid,
                "in": 0.0,
                "out": clip_end,
                "fit": "cover",
                "motion": None,
            })
        else:
            # Video: from clip file
            vid_sid = vif_edit._add_source(tl, str(clip_path))
            tl["video"].append({
                "src": vid_sid,
                "in": 0.0,
                "out": clip_end,
                "fit": "cover",
                "motion": None,
            })

        # Audio: always from the clip file
        audio_sid = None
        for sid, s in tl["sources"].items():
            if s.get("path") == str(clip_path.resolve()):
                audio_sid = sid
                break
        if audio_sid is None:
            audio_sid = vif_edit._add_source(tl, str(clip_path), "video")
        tl["audio"].append({
            "src": audio_sid,
            "in": 0.0,
            "out": clip_end,
            "at": round(current_time, 3),
        })

        # Captions: use aligned words (script spelling)
        cues = vif_edit.captions_from_words(aligned_words, max_words=4, max_chars=24)
        for c in cues:
            c["start"] = round(c["start"] + current_time, 3)
            c["end"] = round(c["end"] + current_time, 3)
        all_captions.extend(cues)

        # Hook overlay (on first clip only) — will be adjusted after total_duration known
        if not hook_overlay_added and hook:
            hook_text_formatted = hook
            if len(hook_text_formatted) > 26:
                mid = len(hook_text_formatted) // 2
                best_pos = -1
                best_dist = len(hook_text_formatted)
                for m in re.finditer(r"\s", hook_text_formatted):
                    d = abs(m.start() - mid)
                    if d < best_dist:
                        best_dist = d
                        best_pos = m.start()
                if best_pos > 0:
                    hook_text_formatted = hook_text_formatted[:best_pos] + "\n" + hook_text_formatted[best_pos + 1:]
            # Save hook info for later adjustment after total_duration known
            hook_overlay_added = {"text": hook_text_formatted}

        # Track CTA clip regions
        if has_cta:
            cta_clip_regions.append((current_time, current_time + clip_end))

        # Clip result
        clip_results.append({
            "number": clip_n,
            "in": 0.0,
            "out": round(clip_end, 3),
            "at": round(current_time, 3),
        })

        current_time += clip_end

    total_duration = round(current_time, 3)
    tl["duration"] = total_duration

    # Apply captured captions
    tl["captions"]["cues"] = all_captions

    # Sections
    # Hook section: first min(4.5, duration of first two turns)
    # Estimate from plan: if first clip has speech_seconds, use it divided by turn count
    first_two_dur = 0.0
    turn_count = 0
    for pc in plan.get("clips", []):
        speech_sec = pc.get("speech_seconds", pc.get("duration", 3.0))
        turns_in_clip = len(pc.get("turns", []))
        for turn in pc.get("turns", []):
            if turn_count >= 2:
                break
            # Estimate per-turn seconds from clip's speech_seconds
            est = speech_sec / max(turns_in_clip, 1)
            first_two_dur += est
            turn_count += 1
        if turn_count >= 2:
            break
    hook_end = round(min(4.5, first_two_dur), 3)
    if (styles or {}).get("hook", {}).get("align") == 2:
        hook_end = round(clip_results[0]["out"] - clip_results[0]["in"], 3)
        all_captions = [c for c in all_captions if c["start"] >= hook_end - 0.05]
        tl["captions"]["cues"] = all_captions

    # Find CTA region from tracked clip regions
    cta_start = total_duration
    cta_end = total_duration
    if cta:
        for cs, ce in cta_clip_regions:
            if cs < cta_start:
                cta_start = cs
            if ce > cta_end:
                cta_end = ce
    if not cta or cta_start >= total_duration:
        cta_start = total_duration
        cta_end = total_duration

    tl["sections"] = [
        {"name": "hook", "start": 0.0, "end": hook_end},
        {"name": "body", "start": hook_end, "end": cta_start},
        {"name": "cta", "start": cta_start, "end": cta_end},
    ]

    # Now adjust hook overlay end time
    if isinstance(hook_overlay_added, dict):
        hook_end_adj = round(min(hook_end, total_duration), 3)
        tl["overlays"].append({
            "text": hook_overlay_added["text"],
            "start": 0.0,
            "end": hook_end_adj,
            "style": "hook",
        })

    # Add CTA overlays
    if cta:
        for cs, ce in cta_clip_regions:
            tl["overlays"].append({
                "text": cta,
                "start": cs,
                "end": round(ce, 3),
                "style": "cta",
            })

    # Validate timeline
    bad = vif_edit.validate_timeline(tl)
    if bad:
        raise ValueError(f"timeline invalid: {'; '.join(bad[:6])}")

    # Render
    result = render(tl, out)
    result["duration"] = total_duration
    result["overlays"] = tl["overlays"]
    result["kind"] = "final"
    result["cues"] = all_captions
    result["clips"] = clip_results

    write_json(out / "assembly.json", result)
    return result


# ---------------------------------------------------------------------------
# 4. QA final
# ---------------------------------------------------------------------------

def qa_final(result, plan, reader=None):
    """QA the assembled video.

    *reader* — callable for OCR engine (passed as ``engine`` to ``check_frame``).
    Returns ``{"ok": bool, "checks": [...], "needs_human": [...]}``.
    """
    from anim import ensure_ffmpeg
    ensure_ffmpeg()
    from textcheck import check_frame

    video_path = result.get("video", "")
    if not video_path or not Path(video_path).is_file():
        return {
            "ok": False,
            "checks": [{"name": "file_exists", "ok": False, "detail": f"video not found: {video_path}"}],
            "needs_human": ["голос и губы слушает человек", "лица одинаковы во всех клипах"],
        }

    checks = []

    # 1. Probe: 1080×1920, has audio, duration match ±0.2
    try:
        probe = vif_edit.probe(video_path)
    except Exception as exc:
        probe = {}
    video_info = probe.get("video", {}) if isinstance(probe.get("video"), dict) else {}
    w = video_info.get("width")
    h = video_info.get("height")
    dur = probe.get("duration", 0) or 0
    has_audio = bool(probe.get("audio"))

    probe_ok = (w == 1080 and h == 1920) and has_audio and abs(dur - result.get("duration", 0)) <= 0.2
    detail_parts = []
    if w != 1080 or h != 1920:
        detail_parts.append(f"resolution {w}x{h} != 1080x1920")
    if not has_audio:
        detail_parts.append("no audio stream")
    if abs(dur - result.get("duration", 0)) > 0.2:
        detail_parts.append(f"duration {dur:.2f}s vs expected {result.get('duration', 0):.2f}s")
    checks.append({
        "name": "probe",
        "ok": probe_ok,
        "detail": "; ".join(detail_parts) if detail_parts else "OK",
    })

    # 2. Captions: check each caption middle
    cues = result.get("cues", [])
    caption_ok = 0
    caption_total = 0
    caption_missed = []
    for cue in cues:
        t = (cue["start"] + cue["end"]) / 2
        roi = [0, 1120, 1080, 500]  # captions region
        dest = Path(video_path).parent / f"qa_cap_{cue['start']:.2f}.png"
        try:
            ck = check_frame(video_path, t, roi, cue["text"], dest, engine=reader)
            ok = ck.get("status") == "PASS" if isinstance(ck, dict) else bool(ck) if not isinstance(ck, dict) else False
        except Exception:
            ok = False
        if ok:
            caption_ok += 1
        else:
            caption_missed.append(cue["text"])
        caption_total += 1

    checks.append({
        "name": "captions",
        "ok": caption_ok == caption_total,
        "detail": f"{caption_ok}/{caption_total} captions read" + (": не прочитано " + " | ".join(caption_missed) if caption_missed else ""),
    })

    # 3. Hook plate
    hook_text = None
    # Look in overlays; fallback to result keys
    for ov in result.get("overlays", []):
        if ov.get("style") == "hook":
            hook_text = ov["text"]
            break
    if hook_text is None and "hook" in result:
        hook_text = result["hook"]
    if hook_text:
        t = 1.0
        roi = [0, 120, 1080, 420]
        dest = Path(video_path).parent / "qa_hook.png"
        try:
            ck = check_frame(video_path, t, roi, hook_text.replace("\n", " "), dest, engine=reader)
            hook_ok = ck.get("status") == "PASS" if isinstance(ck, dict) else bool(ck) if not isinstance(ck, dict) else False
        except Exception:
            hook_ok = False
        checks.append({
            "name": "hook",
            "ok": hook_ok,
            "detail": "hook text read" if hook_ok else "hook text NOT read",
        })
    else:
        checks.append({
            "name": "hook",
            "ok": True,
            "detail": "no hook overlay",
        })

    overall_ok = all(c["ok"] for c in checks)

    return {
        "ok": overall_ok,
        "checks": checks,
        "needs_human": [
            "голос и губы слушает человек",
            "лица одинаковы во всех клипах",
        ],
    }


# ---------------------------------------------------------------------------
# 5. sheet
# ---------------------------------------------------------------------------

def sheet(video, dest, every=4, runner=None):
    """Create a contact sheet image from a video.

    *runner* — callable ``runner(cmd, ...)`` with same interface as ``subprocess.run``.
    Returns *dest* path.
    """
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if runner is None:
        runner = subprocess.run

    # Probe video to get duration
    try:
        probe_result = vif_edit.probe(video)
    except Exception:
        probe_result = {}
    duration = probe_result.get("duration", 10.0) or 10.0
    n_frames = max(1, int(duration / every))
    n_cols = 8
    n_rows = (n_frames + n_cols - 1) // n_cols  # ceil division

    fps_val = 1.0 / every
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-i", str(video),
        "-vf", f"fps={fps_val},scale=270:-1,tile={n_cols}x{n_rows}",
        "-frames:v", "1",
        str(dest),
    ]
    try:
        runner(cmd, capture_output=True, timeout=300)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f"sheet ffmpeg failed: {exc}") from exc
    return str(dest)


# ---------------------------------------------------------------------------
# CLI registration
# ---------------------------------------------------------------------------

def register(sub, common):
    """Add assembly subcommands to the ``podcast`` subparsers *sub*.

    *common* — callable that adds ``--out`` and ``--state`` to a subparser.
    """

    # voices
    vp = sub.add_parser("voices", help="generate TTS audio for all turns")
    common(vp)
    vp.add_argument("--file", required=True, help="plan.json path")
    vp.add_argument("--voice-a", default=None, help="voice ID for speaker A")
    vp.add_argument("--voice-b", default=None, help="voice ID for speaker B")
    vp.set_defaults(fn=_cmd_voices)

    # animatic
    ap = sub.add_parser("animatic", help="build animatic draft from stills")
    common(ap)
    ap.add_argument("--file", required=True, help="plan.json path")
    ap.add_argument("--frames", required=True, help="frames JSON (cam_A/cam_B paths)")
    ap.add_argument("--voices", required=True, help="voices.json path")
    ap.add_argument("--hook", required=True, help="hook overlay text")
    ap.add_argument("--cta", default=None, help="CTA overlay text")
    ap.set_defaults(fn=_cmd_animatic)

    # assemble
    asp = sub.add_parser("assemble", help="assemble final podcast from video clips")
    common(asp)
    asp.add_argument("--file", required=True, help="plan.json path")
    asp.add_argument("--clips", required=True, help="clips JSON path")
    asp.add_argument("--hook", required=True, help="hook overlay text")
    asp.add_argument("--cta", default=None, help="CTA overlay text")
    asp.add_argument("--screen", default=None, help="product screen image path")
    asp.set_defaults(fn=_cmd_assemble)

    # qa
    qp = sub.add_parser("qa", help="QA the assembled video")
    common(qp)
    qp.add_argument("--file", required=True, help="assembly.json path")
    qp.add_argument("--plan", required=True, help="plan.json path")
    qp.set_defaults(fn=_cmd_qa)

    # sheet
    shp = sub.add_parser("sheet", help="create contact sheet from video")
    common(shp)
    shp.add_argument("--video", required=True, help="video path")
    shp.add_argument("--dest", required=True, help="output image path")
    shp.set_defaults(fn=_cmd_sheet)


def _cmd_voices(args):
    try:
        plan = json.loads(Path(args.file).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"error reading plan: {e}", file=sys.stderr)
        return 3
    out_root = Path(args.out)
    sha_short = plan.get("sha256", _sha256(plan))[:12]
    out_dir = out_root / f"POD-{sha_short}"
    voices_map = {}
    if args.voice_a:
        voices_map["A"] = args.voice_a
    if args.voice_b:
        voices_map["B"] = args.voice_b
    try:
        doc = voices(plan, out_dir, voices=voices_map or None)
    except (ValueError, OSError, KeyError) as e:
        print(f"{type(e).__name__}: {e}", file=sys.stderr)
        return 3
    print(json.dumps(doc, ensure_ascii=False, indent=1))
    return 0


def _cmd_animatic(args):
    try:
        plan = json.loads(Path(args.file).read_text(encoding="utf-8"))
        frames = json.loads(Path(args.frames).read_text(encoding="utf-8"))
        voices_doc = json.loads(Path(args.voices).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"error reading input: {e}", file=sys.stderr)
        return 3
    out_root = Path(args.out)
    sha_short = plan.get("sha256", _sha256(plan))[:12]
    out_dir = out_root / f"POD-{sha_short}"
    try:
        result = animatic(plan, frames, voices_doc, out_dir, args.hook, cta=args.cta)
    except (ValueError, OSError, KeyError) as e:
        print(f"{type(e).__name__}: {e}", file=sys.stderr)
        return 3
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


def _cmd_assemble(args):
    try:
        plan = json.loads(Path(args.file).read_text(encoding="utf-8"))
        clips = json.loads(Path(args.clips).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"error reading input: {e}", file=sys.stderr)
        return 3
    out_root = Path(args.out)
    sha_short = plan.get("sha256", _sha256(plan))[:12]
    out_dir = out_root / f"POD-{sha_short}"
    try:
        result = assemble(plan, clips, out_dir, args.hook, cta=args.cta, screen=args.screen)
    except (ValueError, OSError, KeyError) as e:
        print(f"{type(e).__name__}: {e}", file=sys.stderr)
        return 3
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


def _cmd_qa(args):
    try:
        assembly = json.loads(Path(args.file).read_text(encoding="utf-8"))
        plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"error reading input: {e}", file=sys.stderr)
        return 3
    try:
        result = qa_final(assembly, plan)
    except (ValueError, OSError, KeyError) as e:
        print(f"{type(e).__name__}: {e}", file=sys.stderr)
        return 3
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


def _cmd_sheet(args):
    try:
        result = sheet(args.video, args.dest)
    except (ValueError, OSError, KeyError, RuntimeError) as e:
        print(f"{type(e).__name__}: {e}", file=sys.stderr)
        return 3
    print(json.dumps({"path": result}, ensure_ascii=False, indent=1))
    return 0