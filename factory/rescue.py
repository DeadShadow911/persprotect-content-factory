# -*- coding: utf-8 -*-
"""Lesson 14: rescue an almost perfect video — diagnose, pick the tool, local fixes;
paid steps are drafted, never sent."""
from __future__ import annotations

import difflib
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from core import read_json, write_json, EXIT_ARGS  # noqa: E402
from lesson_models import sha, digest  # noqa: E402

PRESET = HERE / "presets" / "rescue.json"

# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def catalogue() -> dict:
    return read_json(PRESET)


def _tools_on_path():
    from anim import ensure_ffmpeg
    ensure_ffmpeg()


def _ffmpeg(args):
    _tools_on_path()
    result = subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)],
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode:
        raise ValueError("ffmpeg failed: " + result.stderr[-600:])
    return result


def _ffprobe(path):
    _tools_on_path()
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if result.returncode:
        raise ValueError("ffprobe failed: " + result.stderr[-200:])
    return json.loads(result.stdout)


def pcm_of(video, scratch=None, rate=16000):
    """Mono PCM16 samples of the file's audio, decoded by ffmpeg straight to memory (any path, nothing written)."""
    from array import array
    _tools_on_path()
    result = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", str(rate), "-f", "s16le", "-"],
                            capture_output=True)
    if result.returncode:
        raise ValueError("ffmpeg could not decode the audio: " + result.stderr.decode("utf-8", "replace")[-300:])
    samples = array("h")
    samples.frombytes(result.stdout[:len(result.stdout) // 2 * 2])
    if sys.byteorder != "little":
        samples.byteswap()
    if not samples:
        raise ValueError("no audio samples")
    return rate, samples


# ---------------------------------------------------------------------------
# tools
# ---------------------------------------------------------------------------

def tools(problem=None) -> list:
    """Return tool rows from the preset, optionally filtered by problem.
    Adds `usable_now: bool` = available in ('local','higgsfield')."""
    all_tools = catalogue().get("tools", [])
    result = []
    for t in all_tools:
        if problem is None or t.get("problem") == problem:
            row = dict(t)
            row["usable_now"] = row.get("available") in ("local", "higgsfield")
            result.append(row)
    return result


# ---------------------------------------------------------------------------
# probe
# ---------------------------------------------------------------------------

def probe(video) -> dict:
    """Return dict(duration, width, height, fps, has_audio, audio_codec)."""
    info = _ffprobe(video)
    streams = info.get("streams", [])
    fmt = info.get("format", {})
    duration = float(fmt.get("duration", 0) or 0)
    width = height = fps = None
    has_audio = False
    audio_codec = None
    for s in streams:
        codec_type = s.get("codec_type")
        if codec_type == "video":
            width = s.get("width")
            height = s.get("height")
            fps_raw = s.get("r_frame_rate", "0/1")
            if "/" in fps_raw:
                num, den = fps_raw.split("/")
                try:
                    fps = float(num) / float(den) if float(den) != 0 else None
                except (ValueError, ZeroDivisionError):
                    fps = None
            else:
                try:
                    fps = float(fps_raw)
                except (ValueError, TypeError):
                    fps = None
        elif codec_type == "audio":
            has_audio = True
            audio_codec = s.get("codec_name")
    return {
        "duration": duration,
        "width": width,
        "height": height,
        "fps": fps,
        "has_audio": has_audio,
        "audio_codec": audio_codec,
    }


# ---------------------------------------------------------------------------
# scene_cuts / parse_showinfo
# ---------------------------------------------------------------------------

def scene_cuts(video, threshold: float) -> list:
    """Detect scene cuts via ffmpeg select filter.

    Returns sorted list of cut times (seconds).
    """
    _tools_on_path()
    result = subprocess.run(["ffmpeg", "-hide_banner", "-v", "info", "-i", str(video), "-an",
                             "-vf", f"select='gt(scene,{threshold})',showinfo", "-f", "null", "-"],
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode:
        raise ValueError("ffmpeg scene detection failed: " + result.stderr[-600:])
    return parse_showinfo(result.stderr)


def parse_showinfo(stderr_text: str) -> list:
    """Parse ffmpeg showinfo stderr output for pts_time values.

    Returns sorted list of unique cut times (float seconds).
    """
    times = set()
    for m in re.finditer(r"pts_time:([0-9.]+)", stderr_text):
        try:
            t = float(m.group(1))
            if math.isfinite(t) and t >= 0:
                times.add(t)
        except (ValueError, TypeError):
            continue
    return sorted(times)


# ---------------------------------------------------------------------------
# levels
# ---------------------------------------------------------------------------

def _frame_db(samples, frame_start, frame_end):
    """Compute RMS dB for a frame (PCM16 samples, frame_start/end in sample indices)."""
    chunk = samples[frame_start:frame_end]
    if not len(chunk):
        return None
    rms = math.sqrt(sum(v * v for v in chunk) / len(chunk))
    rms = max(rms, 1)
    return 20.0 * math.log10(rms / 32768.0)


def levels(rate: int, samples, words: list, frame_s: float = 0.05) -> dict:
    """RMS dBFS per frame (default 50 ms).

    Returns dict with speech_db, gap_db, overall_db, silent.
    speech frames = frames inside any word span [w['s'], w['e']].
    gap frames = the rest.
    silent = overall RMS below limits.silence_rms_db.
    Uses median of frame dB values.
    """
    limits = catalogue()["limits"]
    frame_len = int(rate * frame_s)
    total_frames = max(1, len(samples) // frame_len)

    speech_frames = []
    gap_frames = []
    for i in range(total_frames):
        start = i * frame_len
        end = min((i + 1) * frame_len, len(samples))
        if end <= start:
            continue
        frame_start_t = start / rate
        frame_end_t = end / rate
        dB = _frame_db(samples, start, end)
        if dB is None:
            continue
        is_speech = any(
            w["s"] <= frame_end_t and w["e"] >= frame_start_t
            for w in words
        )
        if is_speech:
            speech_frames.append(dB)
        else:
            gap_frames.append(dB)

    def median(vals):
        if not vals:
            return None
        s = sorted(vals)
        n = len(s)
        return s[n // 2] if n % 2 == 1 else (s[n // 2 - 1] + s[n // 2]) / 2.0

    speech_db = median(speech_frames) if speech_frames else None
    gap_db = median(gap_frames) if gap_frames else None

    # overall RMS
    overall_rms = math.sqrt(sum(v * v for v in samples) / len(samples))
    overall_rms = max(overall_rms, 1)
    overall_db = 20.0 * math.log10(overall_rms / 32768.0)

    silent = overall_db < limits["silence_rms_db"]

    # The quiet half of the pauses is the background itself (word tails and breaths sit in the loud half): its level is the noise
    # floor, its spread tells a steady hiss or hum (≈1 dB, measured 23.11.2026) from music, voices or natural room silence (≥4 dB).
    floor = spread = None
    if len(gap_frames) >= 4:
        ordered = sorted(gap_frames)
        floor = ordered[len(ordered) // 5]
        low = ordered[:len(ordered) // 2]
        mean = sum(low) / len(low)
        spread = math.sqrt(sum((x - mean) ** 2 for x in low) / (len(low) - 1))
    return {
        "speech_db": speech_db,
        "gap_db": gap_db,
        "noise_floor_db": floor,
        "gap_spread_db": spread,
        "overall_db": overall_db,
        "silent": silent,
    }


# ---------------------------------------------------------------------------
# script_match
# ---------------------------------------------------------------------------

def _tokens(text: str) -> list:
    """Lowercase \\w+(?:'\\w+)* tokens."""
    return re.findall(r"\w+(?:'\w+)*", text.lower())


def script_match(script: str, words: list) -> dict:
    """Match script tokens against ASR word tokens.

    Returns dict(ratio, missing, extra).
    """
    script_tokens = _tokens(script)
    asr_tokens = _tokens(" ".join(w.get("w", "") for w in words if w.get("w")))

    sm = difflib.SequenceMatcher(a=script_tokens, b=asr_tokens, autojunk=False)
    matched = sum(
        i2 - i1 for op, i1, i2, j1, j2 in sm.get_opcodes() if op == "equal"
    )
    ratio = matched / max(1, len(script_tokens))

    missing = []
    extra = []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "delete":
            missing.extend(script_tokens[i1:i2])
        elif op == "insert":
            extra.extend(asr_tokens[j1:j2])
        elif op == "replace":
            missing.extend(script_tokens[i1:i2])
            extra.extend(asr_tokens[j1:j2])

    return {
        "ratio": ratio,
        "missing": missing,
        "extra": extra,
    }


# ---------------------------------------------------------------------------
# segments (pure)
# ---------------------------------------------------------------------------

def segments(duration: float, cuts: list, max_s: float) -> list:
    """Consecutive ranges covering [0, duration], each at most max_s long; a range ends at the last scene cut inside its window
    when there is one (a lipsync range then never straddles an edit), otherwise at the window end."""
    if duration <= max_s:
        return [[0.0, round(float(duration), 3)]]
    inner = sorted(c for c in cuts if 0 < c < duration)
    result, start = [], 0.0
    while duration - start > 1e-6:
        limit = min(start + max_s, duration)
        inside = [c for c in inner if start + 0.5 < c <= limit]
        stop = limit if limit >= duration else (inside[-1] if inside else limit)
        result.append([round(start, 3), round(stop, 3)])
        start = stop
    return result


# ---------------------------------------------------------------------------
# diagnose
# ---------------------------------------------------------------------------

def diagnose(video, script=None, occluded=None, asr=None, scratch=None, lips=None) -> dict:
    """Build a diagnosis report.

    Returns dict with probe, cuts, asr, levels, script (if script given), problems.
    """
    limits = catalogue()["limits"]
    p = probe(video)
    cuts = scene_cuts(video, limits["scene_threshold"])
    has_audio = p.get("has_audio", False)

    # ASR (local faster-whisper, free); a failure is reported, the rest of the diagnosis still runs
    asr_words, asr_error = None, None
    if asr is not None:
        asr_words = asr if isinstance(asr, list) else asr.get("words", [])
    elif has_audio and scratch is not None:
        Path(scratch).mkdir(parents=True, exist_ok=True)
        try:
            asr_words = run_asr_local(video, Path(scratch) / "asr.json").get("words", [])
        except (RuntimeError, OSError, ValueError) as exc:
            asr_error = str(exc)[-300:]

    # Levels
    lv = None
    if has_audio and asr_words is not None:
        rate, samples = pcm_of(video, scratch / "pcm") if scratch else (None, None)
        if rate is not None:
            lv = levels(rate, samples, asr_words)
    else:
        # Try anyway with just audio presence
        if has_audio and scratch:
            try:
                rate, samples = pcm_of(video, scratch / "pcm")
                lv = levels(rate, samples, asr_words or [])
            except Exception:
                lv = None

    # Script match
    sm = None
    if script is not None and asr_words is not None:
        sm = script_match(script, asr_words)

    # Problems
    problems = []

    # sound: no audio or silent
    if not has_audio or (lv is not None and lv.get("silent")):
        problems.append({
            "problem": "sound",
            "evidence_ru": "Нет звуковой дорожки или она беззвучная",
            "tools": [t["id"] for t in tools("sound")],
        })

    # clean: background too loud
    if has_audio and lv is not None and lv.get("speech_db") is not None and lv.get("gap_db") is not None:
        gap_minus_speech = lv["gap_db"] - lv["speech_db"]
        if gap_minus_speech > -(abs(limits["background_warn_db"])):
            steady = lv.get("gap_spread_db") is not None and lv["gap_spread_db"] <= limits["steady_noise_spread_db"]
            order = (["ffmpeg_denoise", "higgsfield_stems", "demucs", "adobe_podcast"] if steady
                     else ["higgsfield_stems", "demucs", "adobe_podcast", "ffmpeg_denoise"])
            problems.append({
                "problem": "clean",
                "evidence_ru": (f"фон между словами всего на {-gap_minus_speech:.0f} дБ тише речи (нужно не меньше "
                                f"{abs(limits['background_warn_db'])}); " + ("фон ровный — шум или гул, бесплатный шумодав"
                                if steady else "фон гуляет — музыка или голоса, нужны дорожки")),
                "tools": order,
            })

    # lipsync: the factory cannot judge lips itself — a human says lips are off (lips='bad'), or the speech differs from the script
    if lips == "bad" or (sm is not None and sm["ratio"] < limits["script_min_match"]):
        lipsync_tools = []
        if occluded == "yes":
            lipsync_tools = ["pixverse_lipsync", "sync_3"]
        elif cuts:
            lipsync_tools = ["sync_3", "veed_2"]
        else:
            lipsync_tools = ["sync_pro_2", "sync_3"]

        evidence_ru = []
        if lips == "bad":
            evidence_ru.append("человек посмотрел: губы не попадают в речь" + ("; лицо закрыто руками или предметом" if occluded == "yes" else ""))
        if sm is not None and sm["ratio"] < limits["script_min_match"]:
            evidence_ru.append(f"речь расходится со сценарием ({sm['ratio']:.0%} слов): сначала утвердить голос, потом губы")
        evidence_ru = "; ".join(evidence_ru)

        problems.append({
            "problem": "lipsync",
            "evidence_ru": evidence_ru,
            "tools": lipsync_tools,
        })

    # duration_over_lipsync_limit
    duration_over_lipsync_limit = p.get("duration", 0) > limits["lipsync_max_s"]

    # segments
    segs = segments(p.get("duration", 0), cuts, limits["lipsync_max_s"])

    report = {
        "probe": p,
        "cuts": cuts,
        "asr": asr_words or [],
        "asr_error": asr_error,
        "levels": lv,
        "script": sm,
        "problems": problems,
        "lips": lips,
        "occluded": occluded,
        "duration_over_lipsync_limit": duration_over_lipsync_limit,
        "segments": segs,
        "credits": 0,
        "checked_at": catalogue().get("checked_at", ""),
    }
    return report


def run_asr_local(video, dest):
    """Run local ASR on the video, return words dict."""
    import vif_qa
    return vif_qa.run_asr(video, dest)


# ---------------------------------------------------------------------------
# plan
# ---------------------------------------------------------------------------

def plan(problem, video, diagnosis=None, audio=None, voice_id=None, language=None, music=None):
    """Build a rescue plan with ordered steps.

    Returns dict with steps, credits_spent, sends.
    """
    video_path = str(Path(video).resolve())
    steps = []

    if problem == "extract":
        dest = Path(video).with_suffix(".wav")
        steps.append({
            "kind": "local",
            "tool": "ffmpeg_extract",
            "what_ru": "Извлечь звук в WAV",
            "command": f"vif.py rescue extract --video {video} --dest {dest}",
            "gate_ru": "",
        })
    elif problem == "clean":
        steps.append({
            "kind": "local",
            "tool": "ffmpeg_denoise",
            "what_ru": "Убрать ровный шум и гул (ffmpeg highpass + afftdn + loudnorm)",
            "command": f"vif.py rescue clean --video {video} --dest {video}.clean.mp4",
            "gate_ru": "",
        })
        steps.append({
            "kind": "paid",
            "tool": "higgsfield_stems",
            "what_ru": "Разделить на голос и фон (Higgsfield separate_stems)",
            "request": {"tool": "separate_stems", "mode": "two", "path": video_path,
                        "send_via": "Higgsfield MCP separate_stems: файл сначала в песочнице Higgsfield"},
            "gate_ru": "Цена не названа в описании инструмента: узнать до запуска; запуск по «go» Max",
        })
        steps.append({
            "kind": "local",
            "tool": "ffmpeg_mux",
            "what_ru": "Собрать видео с новым голосом (mux)",
            "command": f"vif.py rescue mux --video {video} --audio <vocals.wav> --dest {video}.clean.mp4",
            "gate_ru": "",
        })
    elif problem == "sound":
        if music is not None:
            steps.append({
                "kind": "local",
                "tool": "music_library",
                "what_ru": "Наложить музыку из реестра завода",
                "command": f"vif.py rescue mux --video {video} --music {music} --dest {Path(video).stem}.with_music.mp4",
                "gate_ru": "",
            })
        steps.append({
            "kind": "manual",
            "tool": "kling_video_to_audio",
            "what_ru": "Сгенерировать звук по картинке (Kling video-to-audio)",
            "command": "",
            "gate_ru": "Сайт Kling, аккаунт человека",
        })
        steps.append({
            "kind": "manual",
            "tool": "pixverse_sfx",
            "what_ru": "Звуковые эффекты (Pixverse sound effects)",
            "command": "",
            "gate_ru": "Только fal; ключа нет",
        })
        steps.append({
            "kind": "manual",
            "tool": "cassette_sfx",
            "what_ru": "Звуковые эффекты (CassetteAI)",
            "command": "",
            "gate_ru": "Только fal; ключа нет",
        })
        steps.append({
            "kind": "manual",
            "tool": "freepik_sfx",
            "what_ru": "Звук по описанию (Freepik SoundFX)",
            "command": "",
            "gate_ru": "Аккаунт человека",
        })
    elif problem == "lipsync":
        if audio is None:
            raise ValueError("lipsync needs the approved voice audio (--audio)")

        diag = diagnosis or {}
        seg_list = diag.get("segments", [])
        duration_over = diag.get("duration_over_lipsync_limit", False)
        occluded = diag.get("occluded") == "yes"

        if occluded:
            steps.append({
                "kind": "manual",
                "tool": "pixverse_lipsync",
                "what_ru": "Pixverse Lipsync (справляется, когда лицо часто закрыто руками)",
                "command": "",
                "gate_ru": "Только fal или WaveSpeed; ключа нет",
            })

        params = {"sync_mode": "cut_off"}
        if duration_over:
            params["segments"] = seg_list

        steps.append({
            "kind": "paid",
            "tool": "sync_3",
            "what_ru": "Синхронизация губ (Higgsfield sync_so)",
            "request": {
                "model": "sync_so",
                "medias": [
                    {"role": "input_video", "path": video_path},
                    {"role": "input_audio", "path": str(Path(audio).resolve())},
                ],
                "params": params,
                "send_via": "Higgsfield MCP generate_video после media_upload; консольный путь завода полей input_video/input_audio не знает",
            },
            "gate_ru": "Озвучка утверждена человеком + свежая котировка + «go» Max на сумму",
        })
        steps.append({
            "kind": "local",
            "tool": "check",
            "what_ru": "Проверить результат (check)",
            "command": f"vif.py rescue check --before {video} --after <result>",
            "gate_ru": "",
        })
    elif problem == "voice":
        if voice_id is None:
            raise ValueError("voice change needs --voice-id")
        steps.append({
            "kind": "paid",
            "tool": "voice_change",
            "what_ru": "Смена голоса (Higgsfield voice_change)",
            "request": {
                "model": "voice_change",
                "video": video_path,
                "voice_id": voice_id,
                "voice_type": "preset",
            },
            "gate_ru": "Голос выбран человеком + свежая котировка + «go» Max на сумму",
        })
    elif problem == "translate":
        if language is None:
            raise ValueError("translate needs --language")
        steps.append({
            "kind": "paid",
            "tool": "higgsfield_stems",
            "what_ru": "Отделить речь от фона (separate_stems, speech only)",
            "request": {"tool": "separate_stems", "mode": "two", "path": video_path,
                        "send_via": "Higgsfield MCP separate_stems: файл сначала в песочнице Higgsfield"},
            "gate_ru": "Цена не названа: узнать до запуска; запуск по «go» Max (урок: переводить ролик без музыки)",
        })
        steps.append({
            "kind": "paid",
            "tool": "dub_then_sync",
            "what_ru": "Дубляж ElevenLabs (audio_dubbing)",
            "request": {
                "model": "audio_dubbing",
                "target_language": language,
                "source_language": "en",
            },
            "gate_ru": "Свежая котировка + Max go",
        })
        steps.append({
            "kind": "paid",
            "tool": "sync_so",
            "what_ru": "Синхронизация губ для дублированной речи",
            "request": {
                "model": "sync_so",
                "medias": [
                    {"role": "input_video", "path": video_path},
                    {"role": "input_audio", "path": "<dubbed_speech.wav>"},
                ],
                "params": {"sync_mode": "cut_off"},
            },
            "gate_ru": "Перевод прочитан человеком + свежая котировка + «go» Max на сумму",
        })
        steps.append({
            "kind": "local",
            "tool": "music_library",
            "what_ru": "Вернуть фоновую музыку под переведённую речь (mux)",
            "command": f"vif.py rescue mux --video <synced.mp4> --audio <dubbed_speech.wav> --music <no_vocals.flac> --dest {Path(video).stem}.translated.mp4",
            "gate_ru": "",
        })
        steps.append({
            "kind": "manual",
            "tool": "heygen_translate",
            "what_ru": "HeyGen Translate Video (альтернатива; музыка искажается)",
            "command": "",
            "gate_ru": "Аккаунт HeyGen заводит человек; музыка искажается",
        })
    else:
        raise ValueError(f"unknown problem: {problem}")

    return {
        "steps": steps,
        "credits_spent": 0,
        "sends": False,
    }


# ---------------------------------------------------------------------------
# local actions
# ---------------------------------------------------------------------------

def extract(video, dest):
    """Extract audio to WAV PCM16 48 kHz stereo."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    _ffmpeg(["-i", str(video), "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(dest)])
    return {"path": str(dest), "sha256": sha(dest)}


def clean(video, dest):
    """Copy video, filter audio: highpass, afftdn, loudnorm."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    _ffmpeg([
        "-i", str(video),
        "-af", "highpass=f=80,afftdn=nf=-25,loudnorm=I=-16:TP=-1.5:LRA=11",
        "-c:v", "copy",
        str(dest),
    ])
    return {"path": str(dest), "sha256": sha(dest)}


def music_track(music, draft=False):
    """Music goes into a finished video only as a track of assets/music/registry.json approved by Max; a prototype_only track
    (Mixkit) is allowed for a draft only. An outside file (e.g. a separated no_vocals stem of the same video) passes as is."""
    registry = read_json(HERE / "assets/music/registry.json", {})
    rows = registry.get("items") or registry.get("tracks") or []
    rows = rows if isinstance(rows, list) else list(rows.values())
    name = Path(music).name
    row = next((r for r in rows if r.get("file") == name), None)
    if row is None:
        return dict(file=name, registry=False, status="outside_registry")
    if row.get("status") != "approved" and not draft:
        raise ValueError(f"music {name} is {row.get('status')}: only a Max-approved track goes into a finished video (use --draft for a draft)")
    return dict(file=name, registry=True, status=row.get("status"), track_id=row.get("track_id"))


def mux(video, dest, audio=None, music=None, music_db=-18, draft=False):
    """Replace or mix audio; video stream copied.

    At least one of audio/music required.
    """
    if audio is None and music is None:
        raise ValueError("at least one of --audio or --music required")
    track = music_track(music, draft) if music else None
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    # The picture is never shortened: a short voice is padded with silence, short music loops and fades out at the end.
    duration = probe(video)["duration"]
    gain = 10 ** (music_db / 20)
    fade = f"afade=t=out:st={max(0.0, duration - 1.0):.3f}:d=1"
    args = ["-i", str(video)]
    if audio:
        args += ["-i", str(audio)]
    if music:
        args += ["-stream_loop", "-1", "-i", str(music)]
    if audio and music:
        graph = (f"[1:a]apad[v];[2:a]volume={gain:.6f},{fade}[m];"
                 "[v][m]amix=inputs=2:duration=longest:normalize=0[a]")
    elif audio:
        graph = "[1:a]apad[a]"
    else:
        graph = f"[1:a]volume={gain:.6f},{fade}[a]"
    args += ["-filter_complex", graph, "-map", "0:v:0", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-t", f"{duration:.3f}", str(dest)]
    _ffmpeg(args)
    return {"path": str(dest), "sha256": sha(dest), "music": track, "draft": bool(draft)}


def check(before, after, script=None, allow_length=False, asr_after=None):
    """QA check: length, frame, cuts, audio, script."""
    limits = catalogue()["limits"]
    before_p = probe(before)
    after_p = probe(after)

    checks = []

    # length
    b_dur = before_p.get("duration", 0)
    a_dur = after_p.get("duration", 0)
    diff = abs(a_dur - b_dur)
    length_ok = diff <= limits["length_tolerance_s"] or allow_length
    checks.append({"name": "length", "ok": length_ok, "detail": f"|{a_dur:.3f} - {b_dur:.3f}| = {diff:.3f}s"})

    # frame
    b_w = before_p.get("width")
    b_h = before_p.get("height")
    a_w = after_p.get("width")
    a_h = after_p.get("height")
    frame_ok = (b_w == a_w and b_h == a_h) or (b_w is None and a_w is None)
    checks.append({"name": "frame", "ok": frame_ok, "detail": f"before {b_w}x{b_h}, after {a_w}x{a_h}"})

    # cuts
    b_cuts = scene_cuts(before, limits["scene_threshold"])
    a_cuts = scene_cuts(after, limits["scene_threshold"])
    cuts_ok = abs(len(a_cuts) - len(b_cuts)) <= 1 or allow_length
    checks.append({"name": "cuts", "ok": cuts_ok, "detail": f"before {len(b_cuts)} cuts, after {len(a_cuts)} cuts"})

    # audio: present and not silent
    audio_ok, detail = after_p.get("has_audio", False), "no audio stream"
    if audio_ok:
        try:
            rate, samples = pcm_of(after)
            lv = levels(rate, samples, [])
            audio_ok, detail = not lv["silent"], f"overall {lv['overall_db']:.1f} dBFS"
        except ValueError as exc:
            audio_ok, detail = False, str(exc)
    checks.append({"name": "audio", "ok": audio_ok, "detail": detail})

    # script
    script_ok = True
    if script is not None:
        asr_data = asr_after
        if asr_data is None:
            try:
                asr_data = run_asr_local(after, Path(after).parent / "asr_check.json")
            except Exception:
                asr_data = {"words": []}
        words_list = asr_data.get("words", [])
        sm = script_match(script, words_list)
        script_ok = sm["ratio"] >= limits["script_min_match"]
        checks.append({"name": "script", "ok": script_ok, "detail": f"ratio={sm['ratio']:.3f}"})

    all_ok = all(c["ok"] for c in checks)
    return {
        "checks": checks,
        "status": "PASS" if all_ok else "FAIL",
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _cmd_tools(a):
    result = tools(a.problem)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def _cmd_diagnose(a):
    try:
        video = Path(a.video)
        if not video.is_file():
            raise ValueError(f"video not found: {video}")
        asr_data = None
        if a.asr:
            asr_data = read_json(Path(a.asr))
            if isinstance(asr_data, dict) and "words" in asr_data:
                asr_data = asr_data["words"]
        script_text = None
        if a.script:
            script_text = Path(a.script).read_text(encoding="utf-8")
        occluded = a.occluded
        lips = a.lips
        scratch = Path(a.out) / "rescue_scratch" if a.out else Path.cwd() / "rescue_scratch"
        report = diagnose(str(video), script=script_text, occluded=occluded, asr=asr_data, scratch=scratch, lips=lips)
        if a.save:
            write_json(Path(a.save), report)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError) as e:
        print(str(e), file=sys.stderr)
        return EXIT_ARGS


def _cmd_plan(a):
    try:
        video = Path(a.video)
        if not video.is_file():
            raise ValueError(f"video not found: {video}")
        diagnosis = None
        if a.diagnosis:
            diagnosis = read_json(Path(a.diagnosis))
        result = plan(a.problem, str(video), diagnosis=diagnosis,
                      audio=a.audio, voice_id=a.voice_id,
                      language=a.language, music=a.music)
        if a.save:
            write_json(Path(a.save), result)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError) as e:
        print(str(e), file=sys.stderr)
        return EXIT_ARGS


def _cmd_extract(a):
    try:
        video = Path(a.video)
        if not video.is_file():
            raise ValueError(f"video not found: {video}")
        result = extract(str(video), a.dest)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError) as e:
        print(str(e), file=sys.stderr)
        return EXIT_ARGS


def _cmd_clean(a):
    try:
        video = Path(a.video)
        if not video.is_file():
            raise ValueError(f"video not found: {video}")
        result = clean(str(video), a.dest)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError) as e:
        print(str(e), file=sys.stderr)
        return EXIT_ARGS


def _cmd_mux(a):
    try:
        video = Path(a.video)
        if not video.is_file():
            raise ValueError(f"video not found: {video}")
        result = mux(str(video), a.dest, audio=a.audio, music=a.music, music_db=a.music_db, draft=a.draft)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError) as e:
        print(str(e), file=sys.stderr)
        return EXIT_ARGS


def _cmd_check(a):
    try:
        script_text = None
        if a.script:
            script_text = Path(a.script).read_text(encoding="utf-8")
        result = check(a.before, a.after, script=script_text, allow_length=a.allow_length)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError) as e:
        print(str(e), file=sys.stderr)
        return EXIT_ARGS


def register(sp, common):
    p = sp.add_parser("rescue", help="lesson 14: rescue an almost perfect video — diagnose, pick the tool, local fixes; paid steps are drafted, never sent")
    actions = p.add_subparsers(dest="action", required=True)

    # tools
    t = actions.add_parser("tools", help="list available rescue tools")
    common(t)
    t.add_argument("--problem", help="filter by problem type")
    t.set_defaults(fn=_cmd_tools)

    # diagnose
    d = actions.add_parser("diagnose", help="diagnose video issues")
    common(d)
    d.add_argument("--video", required=True, help="path to video file")
    d.add_argument("--script", help="path to script text file")
    d.add_argument("--lips", choices=["bad", "ok"], help="a human watched the lips: bad = lips do not match the speech")
    d.add_argument("--occluded", choices=["yes", "no"], help="a human watched: the face is covered by hands or objects while speaking")
    d.add_argument("--asr", help="path to existing ASR JSON (skip running ASR)")
    d.add_argument("--save", help="save report to file")
    d.set_defaults(fn=_cmd_diagnose)

    # plan
    pl = actions.add_parser("plan", help="build a rescue plan")
    common(pl)
    pl.add_argument("--problem", required=True, choices=list(catalogue().get("problems", {}).keys()),
                    help="problem to fix")
    pl.add_argument("--video", required=True, help="path to video file")
    pl.add_argument("--diagnosis", help="path to diagnosis JSON")
    pl.add_argument("--audio", help="approved voice audio file (for lipsync)")
    pl.add_argument("--voice-id", help="voice ID (for voice change)")
    pl.add_argument("--language", help="target language code (for translate)")
    pl.add_argument("--music", help="music file (for sound)")
    pl.add_argument("--save", help="save plan to file")
    pl.set_defaults(fn=_cmd_plan)

    # extract
    e = actions.add_parser("extract", help="extract audio to WAV")
    common(e)
    e.add_argument("--video", required=True, help="path to video file")
    e.add_argument("--dest", required=True, help="output WAV path")
    e.set_defaults(fn=_cmd_extract)

    # clean
    c = actions.add_parser("clean", help="denoise audio (highpass + afftdn + loudnorm)")
    common(c)
    c.add_argument("--video", required=True, help="path to video file")
    c.add_argument("--dest", required=True, help="output video path")
    c.set_defaults(fn=_cmd_clean)

    # mux
    m = actions.add_parser("mux", help="replace or mix audio track")
    common(m)
    m.add_argument("--video", required=True, help="path to video file")
    m.add_argument("--dest", required=True, help="output video path")
    m.add_argument("--audio", help="replacement audio file")
    m.add_argument("--music", help="music file to mix")
    m.add_argument("--music-db", type=float, default=-18, help="music gain in dB (default -18)")
    m.add_argument("--draft", action="store_true", help="allow a prototype_only registry track (a draft, never a finished video)")
    m.set_defaults(fn=_cmd_mux)

    # check
    ch = actions.add_parser("check", help="QA check before/after rescue")
    common(ch)
    ch.add_argument("--before", required=True, help="original video path")
    ch.add_argument("--after", required=True, help="result video path")
    ch.add_argument("--script", help="approved script text file")
    ch.add_argument("--allow-length", action="store_true", help="skip length check")
    ch.set_defaults(fn=_cmd_check)