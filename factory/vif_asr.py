# -*- coding: utf-8 -*-
"""Local ASR for VIF QA/captions: faster-whisper with an already cached model (local_files_only, no download), word timestamps.
Run through uv so the factory itself stays stdlib-only:
  uv run --no-project --with faster-whisper python factory/vif_asr.py <media> <out.json> [small|base]
Output: {"media", "model", "language", "language_probability", "text", "words": [{w, s, e, p}], "segments": [...], "status"}."""
import json
import shutil
import subprocess
import sys
import numpy
from pathlib import Path

from faster_whisper import WhisperModel


def main(media, out, size="small"):
    # decode with ffmpeg to 16 kHz mono float32 (faster-whisper's own PyAV decoder breaks with newer PyAV releases)
    pcm = subprocess.run([shutil.which("ffmpeg"), "-v", "error", "-i", str(media), "-vn", "-ar", "16000", "-ac", "1", "-f", "f32le", "-"],
                         check=True, capture_output=True).stdout
    audio = numpy.frombuffer(pcm, dtype=numpy.float32)
    model = WhisperModel(size, device="cpu", compute_type="int8", local_files_only=True)
    segs, info = model.transcribe(audio, language="en", task="transcribe", beam_size=5, word_timestamps=True, vad_filter=False)
    words, segments = [], []
    for s in segs:
        segments.append({"start": round(s.start, 3), "end": round(s.end, 3), "text": s.text.strip(), "avg_logprob": s.avg_logprob,
                         "no_speech_prob": s.no_speech_prob})
        for w in s.words or []:
            words.append({"w": w.word.strip(), "s": round(w.start, 3), "e": round(w.end, 3), "p": round(w.probability, 3)})
    rec = {"media": str(media), "model": f"faster-whisper {size} (local cache)", "language": info.language,
           "language_probability": info.language_probability, "text": " ".join(w["w"] for w in words), "words": words, "segments": segments,
           "status": "machine ASR, unverified verbatim"}
    Path(out).write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:4])
