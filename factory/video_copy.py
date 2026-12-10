# -*- coding: utf-8 -*-
"""Копия трендового ролика (BRIEF-56D): разбор карточки образца, план на наших словах,
бесплатный черновик и монтаж с вставками поверх речи. Никакой сети и никаких денег:
всё внешнее (ffmpeg, ASR, TTS) подставляется аргументами runner/render/asr/tts.
Подключение к `vif.py vcopy` делает Claude через register(sp, common).
"""
from __future__ import annotations

import json
import math
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from core import read_json, write_json  # noqa: E402
import podcast  # noqa: E402
import podcast_assemble  # noqa: E402

DEFAULT_STATE = HERE / 'state'

CARD_RE = re.compile(r'^[0-9a-f]{6,16}$')


# ---------------------------------------------------------------------------
# разбор карточки образца
# ---------------------------------------------------------------------------

def load_card(card_id, root=HERE):
    """Читает reference-карточку `state/reference/cards/<card_id>.json`.

    *root* — папка завода (по умолчанию здесь), карточки лежат в
    ``<root>/state/reference/cards/``. Нет файла — ValueError.
    """
    path = Path(root) / 'state' / 'reference' / 'cards' / f'{card_id}.json'
    if not path.is_file():
        raise ValueError(f'no reference card {card_id!r}: {path}')
    card = read_json(path)
    if not isinstance(card, dict):
        raise ValueError(f'reference card {card_id!r} is not a JSON object: {path}')
    return card


def shots_of(card):
    """Список сцен карточки: n, start, end, seconds, purpose, action, on_screen, kind."""
    raw = (card.get('card') or {}).get('shots') or []
    out = []
    for s in raw:
        action = str(s.get('action') or '')
        kind = 'talk' if re.search(r'\b(speak|talk|say)(s|ing)?\b', action, re.IGNORECASE) else 'insert'
        start = float(s.get('start') or 0.0)
        end = float(s.get('end') or start)
        out.append({
            'n': s.get('n'),
            'start': start,
            'end': end,
            'seconds': round(max(0.0, end - start), 3),
            'purpose': s.get('purpose') or '',
            'action': action,
            'on_screen': s.get('on_screen') or '',
            'kind': kind,
        })
    return out


def rhythm(shots, duration):
    """Ритм образца: duration, shots, cuts_per_10s, talk_share, insert_share, first_cut, hook_seconds."""
    duration = float(duration or 0.0)
    talk = sum(s['seconds'] for s in shots if s.get('kind') == 'talk')
    talk_share = round(talk / duration, 3) if duration > 0 else 0.0
    insert_share = round(1.0 - talk_share, 3)
    cuts = max(0, len(shots) - 1)
    cuts_per_10s = round(cuts / duration * 10.0, 3) if duration > 0 else 0.0
    first_cut = float(shots[0]['end']) if shots else duration
    hooks = [s for s in shots if s.get('purpose') == 'hook']
    hook_seconds = float(hooks[-1]['end']) if hooks else first_cut
    return {
        'duration': round(duration, 3),
        'shots': len(shots),
        'cuts_per_10s': cuts_per_10s,
        'talk_share': talk_share,
        'insert_share': insert_share,
        'first_cut': round(first_cut, 3),
        'hook_seconds': round(hook_seconds, 3),
    }


# ---------------------------------------------------------------------------
# new: разбор в проект
# ---------------------------------------------------------------------------

def new(id_, card_id, state):
    """Заводит проект `<state>/vcopy/<id>/`: пишет source.json и sheet.jpg."""
    state = Path(state)
    work = state / 'vcopy' / id_
    source_path = work / 'source.json'
    existing = read_json(source_path, {})
    if isinstance(existing, dict) and existing.get('card_id') and existing.get('card_id') != card_id:
        raise ValueError(
            f'vcopy {id_!r} already exists with card {existing["card_id"]!r}, not {card_id!r}'
        )
    if isinstance(existing, dict) and existing.get('card_id') == card_id:
        return existing

    card = load_card(card_id)
    shots = shots_of(card)
    duration = float((card.get('measured') or {}).get('duration') or 0.0)
    source = {
        'id': id_,
        'card_id': card_id,
        'file': card.get('file') or '',
        'sha256': card.get('sha256') or '',
        'duration': duration,
        'shots': shots,
        'rhythm': rhythm(shots, duration),
        'speech_text': (card.get('speech') or {}).get('text') or '',
        'source': card.get('source') or '',
    }
    write_json(source_path, source)

    sheet_dest = work / 'sheet.jpg'
    try:
        source['sheet'] = contact_sheet(card.get('frames') or [], shots, sheet_dest)
    except Exception as exc:  # PIL может отсутствовать в копии — лист тогда соберёт Claude
        source['sheet_error'] = f'sheet.jpg not built: {exc}'
    return source


# ---------------------------------------------------------------------------
# contact_sheet
# ---------------------------------------------------------------------------

def _pil_font(size):
    sys.path.insert(0, str(HERE / 'vendor'))
    from PIL import ImageFont
    for cand in (r'C:\Windows\Fonts\arial.ttf',
                 '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'):
        try:
            return ImageFont.truetype(cand, size)
        except OSError:
            continue
    return ImageFont.load_default()


def contact_sheet(frames, shots, dest, runner=None):
    """Лист для глаз: по кадру на сцену (ближе всего к середине сцены), 8 в ряду,
    ширина кадра 240, подпись `№ начало–конец purpose`. *runner* не нужен —
    кадры уже лежат в карточке; оставлен для единообразия интерфейса."""
    sys.path.insert(0, str(HERE / 'vendor'))
    from PIL import Image, ImageDraw

    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)

    picks = []
    for s in shots:
        mid = (float(s['start']) + float(s['end'])) / 2.0
        best = min(frames, key=lambda f: abs(float(f.get('t', 0.0)) - mid))
        picks.append((best, s))

    if not picks:
        raise ValueError('no shots to draw a contact sheet from')

    cols = 8
    cell_w = 240
    label_h = 26
    heights = []
    for best, _ in picks:
        with Image.open(best['path']) as im:
            w, h = im.size
        heights.append(max(1, round(cell_w * h / max(1, w))))
    cell_h = max(heights)
    rows = max(1, math.ceil(len(picks) / cols))
    sheet = Image.new('RGB', (cols * cell_w, rows * (cell_h + label_h)), 'white')
    draw = ImageDraw.Draw(sheet)
    font = _pil_font(label_h - 8)
    for i, (best, s) in enumerate(picks):
        im = Image.open(best['path']).convert('RGB')
        im.thumbnail((cell_w, cell_h))
        x = (i % cols) * cell_w
        y = (i // cols) * (cell_h + label_h)
        sheet.paste(im, (x, y))
        tag = f"№{s.get('n', '?')} {float(s['start']):.1f}–{float(s['end']):.1f} {s.get('purpose', '')}".strip()
        draw.text((x + 4, y + cell_h + 2), tag, fill='black', font=font)
    sheet.save(dest, quality=85)
    return str(dest)


# ---------------------------------------------------------------------------
# validate_plan
# ---------------------------------------------------------------------------

def _norm_tokens(text):
    return re.findall(r'[a-z0-9]+', str(text or '').lower())


def _plan_length(plan):
    lines = plan.get('lines') or []
    total = sum(podcast.turn_seconds(l.get('text', ''), 'natural')
                for l in lines if isinstance(l, dict) and l.get('text'))
    if len(lines) > 1:
        total += 0.15 * (len(lines) - 1)
    return total


def _source_duration(source):
    if isinstance(source, dict):
        d = source.get('duration')
        if isinstance(d, (int, float)):
            return float(d)
        m = source.get('measured')
        if isinstance(m, dict) and isinstance(m.get('duration'), (int, float)):
            return float(m['duration'])
    return 0.0


def _source_shots(source):
    if isinstance(source, dict) and isinstance(source.get('shots'), list) and source['shots']:
        return source['shots']
    try:
        return shots_of(source)
    except Exception:
        return []


def _source_speech(source):
    if isinstance(source, dict):
        t = source.get('speech_text')
        if isinstance(t, str) and t:
            return t
        sp = source.get('speech')
        if isinstance(sp, dict) and isinstance(sp.get('text'), str):
            return sp['text']
    return ''


def _source_brand(source):
    if not isinstance(source, dict):
        return ''
    raw = str(source.get('source') or '')
    parts = raw.split(':')
    if len(parts) >= 3 and parts[0].strip().lower() == 'competitor':
        return parts[1].strip()
    return ''


def validate_plan(plan, source):
    """Проверки плана Claude против образца: список {"name","ok","detail"}.
    Не бросает ничего, кроме битого JSON-типа (plan не объект / lines не массив)."""
    if not isinstance(plan, dict):
        raise ValueError('plan must be a JSON object')
    lines = plan.get('lines')
    if not isinstance(lines, list):
        raise ValueError('plan.lines must be a JSON array')

    checks = []

    # frames_exist
    frames = plan.get('frames')
    if not isinstance(frames, dict) or not frames:
        checks.append({'name': 'frames_exist', 'ok': False,
                       'detail': 'frames отсутствуют или не объект {"cam_A": "путь"}'})
    else:
        missing = [k for k, v in frames.items() if not (v and Path(str(v)).is_file())]
        checks.append({
            'name': 'frames_exist',
            'ok': not missing,
            'detail': ('не найдены: ' + ', '.join(missing)) if missing
                      else f'все {len(frames)} кадров на месте',
        })

    # covers_exist
    missing = []
    total = 0
    for i, line in enumerate(lines, 1):
        for c in (line.get('covers') if isinstance(line, dict) else None) or []:
            total += 1
            p = c.get('image') if isinstance(c, dict) else None
            if not p or not Path(str(p)).is_file():
                missing.append(f'реплика {i}: {p!r}')
    checks.append({
        'name': 'covers_exist',
        'ok': not missing,
        'detail': ('не найдены: ' + '; '.join(missing)) if missing
                  else ('нет вставок' if total == 0 else f'все {total} вставок на месте'),
    })

    # covers_in_range
    bad = []
    for i, line in enumerate(lines, 1):
        spans = []
        for c in (line.get('covers') if isinstance(line, dict) else None) or []:
            if not isinstance(c, dict):
                bad.append(f'реплика {i}: вставка не объект')
                continue
            try:
                f, t = float(c.get('from')), float(c.get('to'))
            except (TypeError, ValueError):
                bad.append(f'реплика {i}: from/to не числа')
                continue
            if not (0.0 <= f < t <= 1.0):
                bad.append(f'реплика {i}: {f}..{t} вне 0≤from<to≤1')
            else:
                spans.append((f, t))
        spans.sort()
        for (a, b), (c0, d0) in zip(spans, spans[1:]):
            if b > c0:
                bad.append(f'реплика {i}: вставки пересекаются ({a}..{b} и {c0}..{d0})')
    checks.append({'name': 'covers_in_range', 'ok': not bad,
                   'detail': '; '.join(bad) if bad else 'границы и пересечения ок'})

    # length_close
    sample = _source_duration(source)
    ours = _plan_length(plan)
    ok_len = sample > 0 and abs(ours - sample) <= 0.35 * sample
    deviation = (abs(ours - sample) / sample * 100.0) if sample else 0.0
    checks.append({
        'name': 'length_close',
        'ok': ok_len,
        'detail': f'наш черновик ~{ours:.1f}с, образец {sample:.1f}с (отклонение {deviation:.0f}%)',
    })

    # rhythm_close
    sample_scenes = len(_source_shots(source))
    ours_changes = len(lines) + sum(len((l.get('covers') if isinstance(l, dict) else None) or [])
                                    for l in lines)
    ok_rhythm = sample_scenes > 0 and ours_changes >= 0.6 * sample_scenes
    checks.append({
        'name': 'rhythm_close',
        'ok': ok_rhythm,
        'detail': f'у нас {ours_changes} смен (реплики + вставки), в образце {sample_scenes} сцен',
    })

    # hook_first
    first = lines[0] if lines else {}
    ok_hook = bool(lines) and isinstance(first, dict) and first.get('role') == 'hook'
    checks.append({'name': 'hook_first', 'ok': ok_hook,
                   'detail': 'первая реплика — hook' if ok_hook
                   else 'первая реплика не начинается с role=hook'})

    # no_copied_words
    sample_seq = ' '.join(_norm_tokens(_source_speech(source)))
    found = []
    if len(sample_seq) >= 7:  # минимум 4 слова плюс пробелы
        for line in lines:
            if not isinstance(line, dict):
                continue
            toks = _norm_tokens(line.get('text', ''))
            for j in range(len(toks) - 3):
                quad = ' '.join(toks[j:j + 4])
                if quad in sample_seq and quad not in found:
                    found.append(quad)
    checks.append({
        'name': 'no_copied_words',
        'ok': not found,
        'detail': ('совпало 4 слова подряд: ' + ' | '.join(found)) if found
                  else 'в репликах нет 4 слов подряд из образца',
    })

    # no_brand
    brand = _source_brand(source)
    if not brand:
        checks.append({'name': 'no_brand', 'ok': True, 'detail': 'бренд образца не определён'})
    else:
        hay = ' '.join([
            str(plan.get('hook') or ''),
            str(plan.get('cta') or ''),
        ] + [str(l.get('text', '')) for l in lines if isinstance(l, dict)])
        ok_brand = brand.lower() not in hay.lower()
        checks.append({
            'name': 'no_brand',
            'ok': ok_brand,
            'detail': f'бренд {brand!r} не упомянут' if ok_brand else f'упомянут бренд {brand!r}',
        })

    return checks


# ---------------------------------------------------------------------------
# to_brief / covers_of
# ---------------------------------------------------------------------------

def to_brief(plan, approval=None):
    """Бриф для podcast.build_plan: только известные поля, production='turns'."""
    brief = {
        'format': plan.get('format'),
        'setting': plan.get('setting'),
        'model': plan.get('model'),
        'ratio': plan.get('ratio'),
        'direction': plan.get('direction'),
        'people': plan.get('people'),
        'production': 'turns',
        'turns': [
            {
                'speaker': l.get('speaker'),
                'text': l.get('text'),
                'role': l.get('role'),
                'emotion': l.get('emotion') or 'calm',
            }
            for l in plan.get('lines', [])
            if isinstance(l, dict)
        ],
    }
    if approval is not None:
        brief['copy_approval'] = approval
    return brief


def covers_of(plan):
    """{номер реплики с 1: вставки} только для непустых covers."""
    result = {}
    for i, line in enumerate(plan.get('lines', []), start=1):
        if not isinstance(line, dict):
            continue
        cs = line.get('covers') or []
        if cs:
            result[i] = [dict(c) for c in cs]
    return result


# ---------------------------------------------------------------------------
# animatic / compare / status
# ---------------------------------------------------------------------------

def _project_files(id_, state):
    work = Path(state) / 'vcopy' / id_
    source = read_json(work / 'source.json')
    plan = read_json(work / 'plan.json')
    if not isinstance(source, dict):
        raise ValueError(f'for {id_!r} there is no source.json: run `vcopy new` first')
    if not isinstance(plan, dict):
        raise ValueError(f'for {id_!r} there is no plan.json: Claude должен написать план')
    return work, source, plan


def animatic(id_, state, voices=None, tts=None, render=None):
    """Собирает бесплатный черновик: TTS + кадры + вставки, без денег."""
    work, source, plan = _project_files(id_, state)
    built = podcast.build_plan(to_brief(plan))
    frames = plan.get('frames')
    if not isinstance(frames, dict):
        raise ValueError('plan.frames должен быть объектом {"cam_A": "путь к кадру"}')
    out = work / 'animatic'
    voices_doc = podcast_assemble.voices(built, out, voices=voices, tts=tts)
    result = podcast_assemble.animatic(
        built, frames, voices_doc, out,
        hook=plan.get('hook') or '',
        cta=plan.get('cta'),
        covers=covers_of(plan),
        render=render,
        styles=plan.get('styles'),
    )
    return result


def assemble(id_, state, clips, asr=None, render=None):
    """Монтаж настоящих клипов: те же вставки, плашки и подписи, что в черновике."""
    work, source, plan = _project_files(id_, state)
    built = podcast.build_plan(to_brief(plan, plan.get('copy_approval')))
    return podcast_assemble.assemble(built, clips, work / 'final', hook=plan.get('hook') or '', cta=plan.get('cta'),
                                     asr=asr, render=render, covers=covers_of(plan), styles=plan.get('styles'))


COMPARE_FRACTIONS = (0.03, 0.15, 0.3, 0.45, 0.6, 0.72, 0.85, 0.97)


def _probe_duration(path):
    try:
        import vif_edit
        info = vif_edit.probe(path)
        d = (info or {}).get('duration')
        return float(d) if d else None
    except Exception:
        return None


def compare(id_, ours, state, runner=None):
    """Лист compare.jpg: сверху 8 кадров образца, снизу 8 кадров нашего ролика
    на тех же долях длины + ритм образца и длительность/доля вставок у нас."""
    sys.path.insert(0, str(HERE / 'vendor'))
    from PIL import Image, ImageDraw

    if runner is None:
        runner = subprocess.run

    work, source, plan = _project_files(id_, state)
    ours = Path(ours)
    if not ours.is_file():
        raise ValueError(f'video not found: {ours}')

    sample_video = source.get('file') or ''
    sample_dur = float(source.get('duration') or 0.0)
    our_dur = _probe_duration(str(ours)) or _plan_length(plan)

    tmp = work / 'compare_frames'
    tmp.mkdir(parents=True, exist_ok=True)

    def _row(video, dur, prefix):
        row = []
        if not (video and Path(video).is_file() and dur > 0):
            return [None] * len(COMPARE_FRACTIONS)
        for i, frac in enumerate(COMPARE_FRACTIONS):
            dest = tmp / f'{prefix}_{i}.jpg'
            if not dest.is_file():
                cmd = ['ffmpeg', '-v', 'error', '-y', '-ss', f'{frac * dur:.3f}',
                       '-i', str(video), '-frames:v', '1', '-q:v', '3', str(dest)]
                try:
                    runner(cmd, capture_output=True, timeout=300)
                except Exception:
                    pass
            row.append(dest if dest.is_file() else None)
        return row

    sample_row = _row(sample_video, sample_dur, 'sample')
    our_row = _row(str(ours), our_dur, 'ours')

    cell_w, cell_h = 240, 426
    label_h = 30
    cols = len(COMPARE_FRACTIONS)
    sheet = Image.new('RGB', (cols * cell_w, label_h + cell_h + label_h + cell_h), 'white')
    draw = ImageDraw.Draw(sheet)
    font = _pil_font(max(label_h - 12, 12))

    def _draw_row(row, y, label):
        draw.text((12, y - label_h + 8), label, fill='black', font=font)
        for i, p in enumerate(row):
            x = i * cell_w
            if p is None:
                draw.rectangle([x, y, x + cell_w, y + cell_h], fill='lightgray')
                draw.text((x + 8, y + cell_h // 2), f'{COMPARE_FRACTIONS[i]:.2f}',
                          fill='black', font=font)
                continue
            im = Image.open(p).convert('RGB')
            im.thumbnail((cell_w, cell_h))
            sheet.paste(im, (x, y))

    _draw_row(sample_row, label_h, 'образец')
    _draw_row(our_row, label_h + cell_h + label_h, 'наша')

    sheet_path = work / 'compare.jpg'
    sheet.save(sheet_path, quality=85)

    lines = plan.get('lines') or []
    covered = 0.0
    for line in lines:
        if not isinstance(line, dict):
            continue
        for c in line.get('covers') or []:
            try:
                covered += max(0.0, float(c.get('to', 1.0)) - float(c.get('from', 0.0)))
            except (TypeError, ValueError):
                pass
    insert_share = round(covered / len(lines), 3) if lines else 0.0

    return {
        'path': str(sheet_path),
        'sample': {'rhythm': source.get('rhythm') or rhythm(source.get('shots') or [], sample_dur)},
        'ours': {'duration': round(our_dur, 2), 'insert_share': insert_share},
    }


def status(id_, state):
    """Простыми русскими словами: что готово и следующая команда."""
    state = Path(state)
    work = state / 'vcopy' / id_
    ready = []
    if (work / 'source.json').is_file():
        ready.append('образец разобран: source.json и sheet.jpg')
    if (work / 'plan.json').is_file():
        ready.append('план реплик написан: plan.json')
    if (work / 'brief.json').is_file():
        ready.append('бриф собран: brief.json')
    if (work / 'animatic' / 'animatic.json').is_file():
        ready.append('черновик собран: animatic/animatic.json')
    if (work / 'compare.jpg').is_file():
        ready.append('лист сравнения готов: compare.jpg')

    if not ready:
        return {
            'id': id_,
            'готово': [],
            'следующая_команда': f'vcopy new {id_} --card <card_id>',
        }
    if not (work / 'plan.json').is_file():
        next_cmd = f'Claude смотрит sheet.jpg и пишет plan.json для {id_}'
    elif not (work / 'brief.json').is_file():
        next_cmd = f'vcopy brief {id_} --dest brief.json'
    elif not (work / 'animatic' / 'animatic.json').is_file():
        next_cmd = f'vcopy animatic {id_}'
    elif not (work / 'compare.jpg').is_file():
        next_cmd = f'vcopy check {id_}; потом vcopy compare {id_} --video <наш mp4>'
    else:
        next_cmd = 'монтаж настоящих клипов: vif.py podcast package'
    return {'id': id_, 'готово': ready, 'следующая_команда': next_cmd}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _fail(cmd, exc):
    print(f'vcopy {cmd}: {exc}', file=sys.stderr)
    return 3


def cmd_new(args):
    try:
        result = new(args.id, args.card, Path(args.state))
    except (ValueError, OSError) as e:
        return _fail('new', e)
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


def cmd_check(args):
    try:
        _, source, plan = _project_files(args.id, args.state)
        checks = validate_plan(plan, source)
    except (ValueError, OSError) as e:
        return _fail('check', e)
    print(json.dumps(checks, ensure_ascii=False, indent=1))
    return 0 if all(c['ok'] for c in checks) else 3


def cmd_brief(args):
    try:
        _, _, plan = _project_files(args.id, args.state)
        brief = to_brief(plan)
        write_json(Path(args.dest), brief)
    except (ValueError, OSError) as e:
        return _fail('brief', e)
    print(json.dumps(brief, ensure_ascii=False, indent=1))
    return 0


def cmd_animatic(args):
    try:
        result = animatic(args.id, Path(args.state))
    except (ValueError, OSError, KeyError, RuntimeError) as e:
        return _fail('animatic', e)
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


def cmd_compare(args):
    try:
        result = compare(args.id, args.video, Path(args.state))
    except (ValueError, OSError, KeyError, RuntimeError) as e:
        return _fail('compare', e)
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


def cmd_assemble(args):
    try:
        clips = json.loads(Path(args.clips).read_text(encoding='utf-8'))
        result = assemble(args.id, Path(args.state), clips)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        return _fail('assemble', exc)
    print(json.dumps({k: result.get(k) for k in ('video', 'duration', 'kind')}, ensure_ascii=False, indent=1))
    return 0


def cmd_status(args):
    try:
        result = status(args.id, Path(args.state))
    except (ValueError, OSError) as e:
        return _fail('status', e)
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


def register(sp, common):
    """Регистрирует `vif.py vcopy`; *sp* — общий подпарсер vif, *common* добавляет --out/--state."""
    p = sp.add_parser('vcopy', help='копия трендового ролика: разбор, черновик, вставки; ничего платного')
    actions = p.add_subparsers(dest='action', required=True)

    nw = actions.add_parser('new', help='разобрать карточку образца в проект')
    common(nw)
    nw.set_defaults(state=str(DEFAULT_STATE))
    nw.add_argument('id', help='id проекта vcopy')
    nw.add_argument('--card', required=True, help='id карточки образца (reference card)')
    nw.set_defaults(fn=cmd_new)

    ch = actions.add_parser('check', help='проверить план реплик против образца')
    common(ch)
    ch.set_defaults(state=str(DEFAULT_STATE))
    ch.add_argument('id', help='имя проекта vcopy')
    ch.set_defaults(fn=cmd_check)

    an = actions.add_parser('animatic', help='собрать бесплатный черновик с вставками')
    common(an)
    an.set_defaults(state=str(DEFAULT_STATE))
    an.add_argument('id', help='имя проекта vcopy')
    an.set_defaults(fn=cmd_animatic)

    cp = actions.add_parser('compare', help='лист сравнения образца и нашего ролика')
    common(cp)
    cp.set_defaults(state=str(DEFAULT_STATE))
    cp.add_argument('id', help='имя проекта vcopy')
    cp.add_argument('--video', required=True, help='наш готовый mp4')
    cp.set_defaults(fn=cmd_compare)

    br = actions.add_parser('brief', help='выгрузить бриф для podcast.build_plan')
    common(br)
    br.set_defaults(state=str(DEFAULT_STATE))
    br.add_argument('id', help='имя проекта vcopy')
    br.add_argument('--dest', default='brief.json', help='куда писать brief.json')
    br.set_defaults(fn=cmd_brief)

    am = actions.add_parser('assemble', help='монтаж настоящих клипов с теми же вставками и плашками')
    common(am)
    am.set_defaults(state=str(DEFAULT_STATE))
    am.add_argument('id', help='имя проекта vcopy')
    am.add_argument('--clips', required=True, help='clips JSON: список {number, path}')
    am.set_defaults(fn=cmd_assemble)

    st = actions.add_parser('status', help='что готово и следующая команда')
    common(st)
    st.set_defaults(state=str(DEFAULT_STATE))
    st.add_argument('id', help='имя проекта vcopy')
    st.set_defaults(fn=cmd_status)

    import video_text
    video_text.register(actions, common)