# -*- coding: utf-8 -*-
"""QA of a rendered VIF video against its timeline: container/codec facts, full decode, black frames, visible cuts at the timeline's
shot boundaries, loudness, speech vs script and captions vs speech (local ASR words), and a contact sheet of actual decoded frames.
Concept qa["pass"] requires technical/copy/semantic/text/human PASS; missing evidence is UNVERIFIED.
Legacy qa["pass"] retains the original technical/caption contract for compatibility, while approved requires all five states."""
from __future__ import annotations

import difflib
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from core import now_iso, write_json  # noqa: E402

HOMOPHONES = [("purse protect", "persprotect"), ("pers protect", "persprotect"), ("perse protect", "persprotect"), ("purseprotect", "persprotect"), ("perseprotect", "persprotect"), ("opt out", "optout")]
ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
ASR_SCRIPT = HERE / "vif_asr.py"


def _num(n: int) -> str:
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ("" if n % 10 == 0 else " " + ONES[n % 10])
    if n < 1000:
        return ONES[n // 100] + " hundred" + ("" if n % 100 == 0 else " " + _num(n % 100))
    return str(n)


def normalize(text: str, homophones=()) -> list:
    t = text.lower().replace("’", "'").replace("-", "")
    t = re.sub(r"\d+", lambda m: " " + _num(int(m.group(0))) + " ", t)
    t = re.sub(r"[^a-z' ]+", " ", t)
    t = " " + " ".join(t.split()) + " "
    for a, b in homophones:
        t = t.replace(" " + " ".join(normalize(a)) + " ", " " + b + " ")
    return t.split()


def _lev(a, b) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def wer(ref: str, hyp: str, homophones=()) -> float:
    r, h = normalize(ref, homophones), normalize(hyp, homophones)
    return round(_lev(r, h) / max(1, len(r)), 4)


def compare_text(script: str, speech: str, homophones=HOMOPHONES) -> dict:
    plain = wer(script, speech)
    w = wer(script, speech, homophones)
    r, h = normalize(script, homophones), normalize(speech, homophones)
    diff = [(op, " ".join(r[i1:i2]), " ".join(h[j1:j2])) for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=r, b=h, autojunk=False).get_opcodes() if op != "equal"]
    return {"wer": w, "wer_without_homophones": plain, "homophones_used": w < plain, "diff": diff[:20]}


def caption_agreement(cues, words) -> dict:
    """Share of caption tokens that the ASR heard inside the caption's own time window (±0.15 s)."""
    total = matched = 0
    bad = []
    for c in cues:
        ct = normalize(c["text"], HOMOPHONES)
        heard = [w for w in words if c["start"] - 0.15 <= (w["s"] + w["e"]) / 2 <= c["end"] + 0.15]
        ht = normalize(" ".join(w["w"] for w in heard), HOMOPHONES)
        m = sum(b.size for b in difflib.SequenceMatcher(a=ct, b=ht, autojunk=False).get_matching_blocks())
        total += len(ct)
        matched += m
        if len(ct) and m / len(ct) < 0.6:
            bad.append({"cue": c["text"], "start": c["start"], "heard": " ".join(w["w"] for w in heard)})
    return {"ratio": round(matched / total, 4) if total else 1.0, "cues": len(cues), "mismatched": bad[:10]}


def probe(path) -> dict:
    import hf_cli
    return hf_cli.ffprobe(path) or {}


def _run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def expected_cuts(tl) -> list:
    """(time, kind) for every shot boundary: 'source' = different source, 'jump' = same source, non-contiguous range."""
    cuts, t = [], 0.0
    for a, b in zip(tl["video"], tl["video"][1:]):
        t += a["out"] - a["in"]
        kind = "source" if a["src"] != b["src"] else ("jump" if abs(a["out"] - b["in"]) > 0.05 else "none")
        if kind != "none":
            cuts.append((round(t, 3), kind))
    return cuts


def scene_changes(path, threshold=0.12) -> list:
    r = _run(["ffmpeg", "-v", "info", "-i", str(path), "-map", "0:v", "-vf", f"scale=270:480,select='gt(scene,{threshold})',showinfo", "-f", "null", "-"])
    return [float(m.group(1)) for m in re.finditer(r"pts_time:([0-9.]+)", r.stderr)]


def black_segments(path) -> list:
    r = _run(["ffmpeg", "-v", "info", "-i", str(path), "-map", "0:v", "-vf", "blackdetect=d=0.25:pix_th=0.06:pic_th=0.98", "-f", "null", "-"])
    return [(float(a), float(b)) for a, b in re.findall(r"black_start:([0-9.]+) black_end:([0-9.]+)", r.stderr)]


def loudness(path) -> dict:
    r = _run(["ffmpeg", "-v", "info", "-i", str(path), "-map", "0:a", "-af", "volumedetect", "-f", "null", "-"])
    mean = re.search(r"mean_volume: (-?[0-9.]+) dB", r.stderr)
    peak = re.search(r"max_volume: (-?[0-9.]+) dB", r.stderr)
    return {"mean_db": float(mean.group(1)) if mean else None, "max_db": float(peak.group(1)) if peak else None}


def frame_count(path) -> int | None:
    r = _run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", str(path)])
    try:
        return int(r.stdout.strip().split(",")[0])
    except ValueError:
        return None


def contact_sheet(path, tl, dest) -> dict:
    """Actual decoded frames at section middles, right after each cut and at the end, tiled into one jpg (+ timestamps list)."""
    fps = tl["canvas"]["fps"]
    d = tl["duration"]
    times = [0.2] + [round((s["start"] + s["end"]) / 2, 2) for s in tl.get("sections", [])] + [c + 0.12 for c, _ in expected_cuts(tl)]
    times += [o["start"] + 0.3 for o in tl.get("overlays", []) if o["style"] in ("chat_in", "chat_out", "cta")]
    times = sorted({round(min(max(0.0, t), d - 0.1), 2) for t in times + [d - 0.15]})[:24]
    frames = sorted({int(t * fps) for t in times})
    cols = 6 if len(frames) > 4 else len(frames)
    rows = -(-len(frames) // cols)
    sel = "+".join(f"eq(n\\,{f})" for f in frames)
    r = _run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-vf", f"select='{sel}',scale=270:480,tile={cols}x{rows}:padding=4:color=white",
              "-frames:v", "1", "-fps_mode", "vfr", str(dest)])
    return {"path": str(dest), "ok": r.returncode == 0 and Path(dest).exists(), "frames": frames, "times": [round(f / fps, 2) for f in frames], "err": r.stderr[-200:]}


def qa_video(path, tl, asr_words=None, script_text=None, review=None, ocr_engine=None) -> dict:
    import hf_cli
    path = Path(path)
    out_dir = path.parent
    if not path.is_file() or not shutil.which('ffmpeg') or not shutil.which('ffprobe'):
        return {'video':str(path),'checked_at':now_iso(),'pass':False,'approved':False,'checks':[],
                'states':{k:'UNVERIFIED' for k in ('technical','copy','semantic','text','human')},
                'error':'Rendered file or ffmpeg/ffprobe unavailable','probe':{},'contact_sheet':None,'contact_times':[]}
    checks = []

    def check(name, ok, value=None, expected=None):
        checks.append({"name": name, "ok": bool(ok), "value": value, "expected": expected})
    p = probe(path)
    v, a = p.get("video") or {}, p.get("audio")
    fps = tl["canvas"]["fps"]
    check("codec_h264", v.get("codec") == "h264", v.get("codec"), "h264")
    check("pix_fmt_yuv420p", v.get("pix_fmt") == "yuv420p", v.get("pix_fmt"), "yuv420p")
    check("size_1080x1920", (v.get("width"), v.get("height")) == (tl["canvas"]["width"], tl["canvas"]["height"]), f"{v.get('width')}x{v.get('height')}", "1080x1920")
    check("fps_30", v.get("fps") is not None and abs(v["fps"] - fps) < 0.01, v.get("fps"), fps)
    dur = p.get("duration") or 0
    check("duration", abs(dur - tl["duration"]) <= 0.1 + 1 / fps, round(dur, 3), tl["duration"])
    if tl.get("audio"):
        check("audio_aac", bool(a) and a.get("codec") == "aac" and a.get("sample_rate") == 48000, a, "aac 48000")
        lv = loudness(path)
        check("audio_level", lv["mean_db"] is not None and lv["mean_db"] > -35 and (lv["max_db"] or 0) <= 0.0, lv, "mean > -35 dB, no clipping")
    else:
        check("no_audio_expected", a is None, a, "no audio stream")
    ok, why = hf_cli.decodes(path)
    check("full_decode", ok, why or "decoded every frame without errors")
    n = frame_count(path)
    check("frame_count", n is not None and abs(n - round(tl["duration"] * fps)) <= 2, n, round(tl["duration"] * fps))
    blacks = black_segments(path)
    check("no_black_frames", not blacks, blacks)
    cuts = expected_cuts(tl)
    changes = scene_changes(path)
    detail = [{"at": t, "kind": k, "detected": any(abs(c - t) <= 0.1 + 1 / fps for c in changes)} for t, k in cuts]
    src_cuts = [d for d in detail if d["kind"] == "source"]
    check("cuts_visible", all(d["detected"] for d in src_cuts), {"cuts": detail, "scene_changes": [round(c, 2) for c in changes][:40]},
          "every cut between different sources shows a scene change within one frame (same-source jump cuts are reported only)")
    cues = tl.get("captions", {}).get("cues", [])
    spoken = script_text if script_text is not None else (tl.get("script") or {}).get("spoken", "")
    speech_expected = bool(tl.get("audio")) and bool(spoken.strip())
    if speech_expected or cues:
        if asr_words is None:
            check("asr_available", False, "no ASR words supplied; run `vif.py qa --asr`", "ASR of the rendered audio")
        else:
            heard = " ".join(w["w"] for w in asr_words)
            if speech_expected:
                cmp_ = compare_text(spoken, heard)
                check("script_match_speech", cmp_["wer"] <= 0.15, cmp_, "WER <= 0.15 (brand homophones listed, not hidden)")
            if cues:
                ag = caption_agreement(cues, asr_words)
                check("captions_match_speech", ag["ratio"] >= 0.85, ag, ">= 85% of caption words heard inside their cue window")
            elif speech_expected:
                check("captions_present", False, "speech without captions", "burned captions from the real speech")
    if cues:
        check("captions_within_duration", all(c["end"] <= tl["duration"] + 0.05 for c in cues), len(cues))
    sheet = contact_sheet(path, tl, out_dir / "contact.jpg")
    check("contact_sheet", sheet["ok"], sheet["times"])
    if tl.get('concept_snapshot') and asr_words:
        check('first_word_within_0_5s', asr_words[0]['s'] <= .5, asr_words[0]['s'], '<=0.5s')
    result = {"video": str(path), "checked_at": now_iso(), "pass": all(c["ok"] for c in checks), "checks": checks, "probe": p,
            "contact_sheet": sheet["path"], "contact_times": sheet["times"], "rehearsal": tl.get("rehearsal", False), "disclosure": tl.get("disclosure", "")}
    copy_names = {'asr_available','script_match_speech','captions_match_speech','captions_present','captions_within_duration'}
    result['states'] = {'technical':'PASS' if all(c['ok'] for c in checks if c['name'] not in copy_names) else 'FAIL',
                        'copy':'UNVERIFIED','semantic':'UNVERIFIED','text':'UNVERIFIED','human':'UNVERIFIED'}
    if tl.get('concept_snapshot'):
        import vif_brand as B
        import vif_edit as E
        speech = B.speech_check(tl['concept_output'], asr_words)
        result['speech_check'] = speech
        result['states']['copy'] = speech['status']
        if speech['status']=='PASS' and any(not c['ok'] for c in checks if c['name'] in copy_names):
            result['states']['copy'] = 'FAIL'
        invalid = E.validate_timeline(tl)
        result['timeline_issues'] = invalid
        if invalid: result['states']['semantic'] = 'FAIL'
        text = rendered_text(path,tl,ocr_engine)
        result['text_check'] = text
        result['states']['text'] = text['status']
        result['review'] = validate_review(review,path,tl)
        target = tl['concept_snapshot']['controls']['duration_target_s']
        result['warnings'] = ([f'Measured duration {dur:.3f}s differs from target {target}s by >2s; human review required']
                              if abs(dur-target)>2 else [])
        for key in ('human','semantic'):
            if result['states'][key] != 'FAIL': result['states'][key] = result['review'][key]
        result['pass'] = all(s=='PASS' for s in result['states'].values())
    result['approved'] = all(s=='PASS' for s in result['states'].values())
    return result


def stable_samples(o, fps=30):
    fades = o.get('fade',[0,0])
    start = o['start'] + fades[0]/1000 + 1/fps
    end = o['end'] - fades[1]/1000 - 1/fps
    # Quantize strictly inside the stable interval; never sample the next cue.
    lo,hi = math.ceil(start*fps),math.floor(end*fps)
    if lo>hi: return []
    return [n/fps for n in (lo,(lo+hi)//2,hi)]


def rendered_text(path, tl, engine=None):
    """Every active overlay and caption: start/middle/end ROI, plus source pixels."""
    import textcheck as T
    items = list(tl.get('overlays',[]))+list(tl.get('captions',{}).get('cues',[]))
    checks = []
    dest = Path(path).parent/'ocr_frames'
    for i,o in enumerate(items):
        times = stable_samples(o,tl['canvas']['fps'])
        if not o.get('roi') or not times:
            checks.append({'status':'UNVERIFIED','expected':o['text'],'issues':['Missing ROI/stable frame window']})
            continue
        for j,t in enumerate(times):
            checks.append(dict(T.check_frame(path,t,o['roi'],o['text'],dest/f'overlay-{i}-{j}.png',engine), kind=o.get('style','caption'), index=i))
    sources = []
    used = {v['src'] for v in tl['video']}
    for sid in sorted(used):
        s = tl['sources'][sid]
        if s['kind']=='color': continue
        windows = [v for v in tl['video'] if v['src']==sid]
        if s['kind']=='image':
            times = [0.0]
        else:
            times = sorted({t for v in windows for t in (v['in']+.1,(v['in']+v['out'])/2,max(v['in'],v['out']-.1))})
        for j,t in enumerate(times):
            frame = dest/f'source-{sid}-{j}.png'
            frame.parent.mkdir(parents=True,exist_ok=True)
            r = _run(['ffmpeg','-v','error','-y','-ss',str(t),'-i',s['path'],'-vf',
                      'scale=1080:1920:force_original_aspect_ratio=decrease','-frames:v','1',str(frame)])
            lines = (engine or T.ocr)(frame) if r.returncode==0 and frame.exists() else None
            sources.append(dict(T.compare_frame('',lines),source=sid,time_s=t,frame=str(frame)))
    all_checks = checks+sources
    state = ('FAIL' if any(c['status']=='FAIL' for c in all_checks) else
             'UNVERIFIED' if not all_checks or any(c['status']=='UNVERIFIED' for c in all_checks) else 'PASS')
    from production import text_qa_policy
    policy = tl.get('concept_snapshot', {}).get('controls', tl)
    return text_qa_policy(policy, {'status':state,'overlays':checks,'sources':sources,'engine':T.ENGINE})


def validate_review(review,path,tl):
    """Human and final semantics require a dated, hash-bound full viewing record."""
    import vif_edit as E
    from vif_assets import digest
    missing = {'human':'UNVERIFIED','semantic':'UNVERIFIED','reason':'No verified full human view'}
    if not review: return missing
    if (review.get('video_sha256') != E.sha256_file(path) or review.get('timeline_sha256') != digest(tl)
            or not review.get('reviewer') or not review.get('reviewed_at')):
        return dict(missing,reason='Review missing reviewer/date or bound to different media/timeline')
    if review.get('verdict') in ('reject','rework'):
        return {'human':'FAIL','semantic':'FAIL','reason':review.get('reason','Human rejected')}
    semantic = all(review.get(k) is True for k in ('identity','performance','scene','broll','honesty'))
    viewed = all(review.get(k) is True for k in ('full_video','with_audio','phone_readability','lip_sync'))
    return {'human':'PASS' if review.get('verdict')=='approve' and viewed else 'UNVERIFIED',
            'semantic':'PASS' if semantic and viewed else 'UNVERIFIED','record':review}


def save_qa(qa, out_dir) -> str:
    write_json(Path(out_dir) / "qa.json", qa)
    return str(Path(out_dir) / "qa.json")


def run_asr(media, dest, model="small", timeout=1800) -> dict:
    """Local faster-whisper (cached model, no download) through uv in an isolated env; words with timestamps -> dest JSON."""
    dest = Path(dest)
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    r = subprocess.run(["uv", "run", "--no-project", "--with", "faster-whisper", "python", str(ASR_SCRIPT), str(media), str(dest), model],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=timeout)
    if r.returncode != 0 or not dest.exists():
        raise RuntimeError(f"ASR failed ({r.returncode}): {r.stderr.strip()[-500:]}")
    return json.loads(dest.read_text(encoding="utf-8"))
