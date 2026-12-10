"""Explainer frames in Chromium -> ffmpeg (H.264 + the voice track) and a textless poster (30.10.2026).

The browser is the one anim uses (anim_render.ChromiumStates: Playwright from competitors/.venv, file:// only, network aborted),
so fonts and pictures come from the factory. Frame i is the template's render(i / fps); before the frames, every caption chunk is
checked in the DOM at its middle (exact text, fully visible, inside the frame and its band, its scene fully visible).
All external work is injectable for tests.
"""
from __future__ import annotations

import contextlib
import subprocess
import threading
from pathlib import Path

from anim_compile import Refusal, file_hash
from core import EXIT_RESULTS, write_json

# Screenshots are full-range BT.601 JPEG; web video is limited-range BT.709, else some phones play it washed out.
ENCODING = ['-vf', 'scale=in_range=pc:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p',
            '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-c:v', 'libx264', '-preset', 'slow', '-crf', '20']
# Bump when frame capture or the caption check changes: with ENCODING it is part of the render key, so every batch renders again.
RENDER_VERSION = 2
RENDER_TIMEOUT_S = 1800      # one format; a stuck encoder is killed, the batch lock is released


def run_ffmpeg(args):
    return subprocess.run([str(a) for a in args], check=True, capture_output=True, timeout=900)


@contextlib.contextmanager
def chromium(batch):
    from anim_render import ChromiumStates
    states = ChromiumStates(batch, check_music=False)
    try:
        states.__enter__()
    except ImportError as exc:
        raise Refusal('browser', f'Playwright is not available ({exc}); the factory takes it from competitors/.venv', EXIT_RESULTS) from exc
    except Exception as exc:  # playwright.Error: no browser executable, launch failure
        raise Refusal('browser', f'Chromium did not start: {exc}', EXIT_RESULTS) from exc
    try:
        yield states
    finally:
        states.__exit__(None, None, None)


def open_page(states, template_dir, size, tl, fmt):
    page = states.browser.new_page()
    page.set_viewport_size({'width': size['width'], 'height': size['height']})
    page.goto((Path(template_dir) / 'template.html').as_uri())
    loaded = page.evaluate('([tl, fmt]) => load(tl, fmt)', [tl, fmt])
    if not loaded.get('fonts'):
        raise Refusal('fonts', 'Geist / Geist Mono did not load from factory/assets/fonts', EXIT_RESULTS)
    missing = sorted({it['scene'] for it in tl['items']} - set(loaded.get('scenes') or []))
    if missing:
        raise Refusal('template_scenes', 'no animation for ' + ', '.join(missing), EXIT_RESULTS)
    return page


def shown(text):
    """What the template draws for a caption: a non-breaking hyphen (not in Geist) becomes a hyphen inside a no-wrap word."""
    return text.replace('‑', '-')


def caption_checks(page, tl):
    rows = []
    for it in tl['items']:
        for cap in it['caps']:
            t = round((cap['start'] + cap['end']) / 2, 3)
            got = page.evaluate('t => probe(t)', t)
            scene = got['scenes'].get(it['scene'], 0)
            rows.append({'t': t, 'scene': it['scene'], 'want': cap['text'], 'got': got['cap'], 'fits': bool(got.get('cap_fits')),
                         'cap_opacity': round(got['cap_opacity'], 3), 'scene_opacity': round(scene, 3),
                         'ok': got['cap'] == shown(cap['text']) and bool(got.get('cap_fits')) and got['cap_opacity'] > .95 and scene > .95})
    return rows


def preview(batch, template_dir, size, tl, fmt, times, states=None):
    out = Path(batch) / 'preview'
    out.mkdir(exist_ok=True)
    files = []
    with (states or chromium)(batch) as st:
        page = open_page(st, template_dir, size, tl, fmt)
        for t in times:
            if not 0 <= t <= tl['total']:
                raise Refusal('preview_time', f'{t} s is outside 0..{tl["total"]} s', 3)
            page.evaluate('t => render(t)', t)
            path = out / f'{fmt}-t{t:06.2f}.png'
            page.screenshot(path=str(path))
            files.append(str(path))
    return files


def encode(page, enc, frames, fps, timeout_s):
    """Pipe frames into the encoder; a watchdog kills it after timeout_s, so a stuck ffmpeg cannot hang the batch forever.
    Returns (exit code, why it stopped early or None)."""
    stop = threading.Event()
    watchdog = threading.Timer(timeout_s, lambda: (stop.set(), enc.kill()))
    watchdog.start()
    why = None
    try:
        for i in range(frames):
            page.evaluate('t => render(t)', i / fps)
            try:
                enc.stdin.write(page.screenshot(type='jpeg', quality=94))
            except OSError as exc:      # the encoder died or was killed
                why = type(exc).__name__
                break
    finally:
        watchdog.cancel()
        try:
            enc.stdin.close()
        except OSError:
            pass
        try:
            code = enc.wait(timeout=120)
        except subprocess.TimeoutExpired:
            enc.kill()
            code = enc.wait()
    if stop.is_set():
        why = f'timeout after {timeout_s} s'
    return code, why


def render_format(batch, template_dir, size, tl, fmt, key, states=None, runner=run_ffmpeg, encoder=subprocess.Popen, timeout_s=RENDER_TIMEOUT_S):
    """One format: caption checks, frames -> silent H.264, mux with voice.wav, poster JPEG; report in render/<fmt>.json."""
    batch = Path(batch)
    work = batch / 'render'
    work.mkdir(exist_ok=True)
    fps, total = tl['fps'], tl['total']
    frames = int(round(total * fps))
    silent, final = work / f'{fmt}-silent.mp4', batch / f'explainer-{fmt}.mp4'
    poster_png, poster = work / f'poster-{fmt}.png', batch / f'poster-{fmt}.jpg'
    log_path = work / f'{fmt}-ffmpeg.log'
    with (states or chromium)(batch) as st:
        page = open_page(st, template_dir, size, tl, fmt)
        checks = caption_checks(page, tl)
        with open(log_path, 'wb') as log:
            enc = encoder(['ffmpeg', '-v', 'error', '-y', '-f', 'image2pipe', '-framerate', str(fps), '-i', '-', *ENCODING,
                           '-r', str(fps), str(silent)], stdin=subprocess.PIPE, stderr=log)
            code, why = encode(page, enc, frames, fps, timeout_s)
        if code or why:
            raise Refusal('render_failed', f'ffmpeg exit {code}' + (f' ({why})' if why else '') + f'; see {log_path}', EXIT_RESULTS)
        page.evaluate('() => showPoster()')
        page.screenshot(path=str(poster_png))
    runner(['ffmpeg', '-v', 'error', '-y', '-i', silent, '-i', batch / 'voice.wav', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '128k',
            '-shortest', '-movflags', '+faststart', final])
    runner(['ffmpeg', '-v', 'error', '-y', '-i', poster_png, '-q:v', '3', poster])
    silent.unlink(missing_ok=True)
    report = {'format': fmt, 'key': key, 'version': RENDER_VERSION, 'frames': frames, 'fps': fps, 'size': size, 'captions': checks,
              'mp4': final.name, 'mp4_sha256': file_hash(final), 'poster': poster.name, 'poster_sha256': file_hash(poster)}
    write_json(work / f'{fmt}.json', report)
    return report
