"""CLI and storage for reference cards: analyze an image, show, list, compile a prompt."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

try:
    from . import (core, imagecheck, media_cache, reference_adapt, reference_find, reference_library,
                   reference_measure, reference_prompt, reference_video, reference_video_prompt, reference_vision)
    from .reference_card import CardError, validate_image_card
except ImportError:
    import core
    import imagecheck
    import media_cache
    import reference_adapt
    import reference_find
    import reference_library
    import reference_measure
    import reference_prompt
    import reference_video
    import reference_video_prompt
    import reference_vision
    from reference_card import CardError, validate_image_card

HERE = Path(__file__).resolve().parent
SCHEMA = 'persprotect.reference-card/v1'
STANDARD_RATIOS = ('1:1', '4:5', '9:16', '16:9')


def _preset(root, name):
    folder = (Path(root) / 'presets') if root is not None else (HERE / 'presets')
    path = folder / name
    return path if path.exists() else HERE / 'presets' / name


def _signature(data):
    return (data[:8] == b'\x89PNG\r\n\x1a\n' or data[:2] == b'\xff\xd8'
            or (data[:4] == b'RIFF' and data[8:12] == b'WEBP'))


def _format_list_block(state):
    """The format list appended to a vision prompt only when the library is synced."""
    try:
        table = reference_library.format_table(state)
    except (ValueError, OSError):
        return ''
    return ('\n\nFORMAT LIST\n' + table) if table else ''


def _format_rules_for(record, state):
    """Execute rules of the card's primary visual format, when the library is synced."""
    if state is None:
        return None
    card = record.get('card') or {}
    tokens = (card.get('what_it_is') or {}).get('visual_formats') or []
    if not tokens:
        return None
    try:
        return reference_library.format_card(state, tokens[0]).get('execute')
    except (ValueError, OSError):
        return None


def _cards_dir(state):
    return Path(state) / 'reference' / 'cards'


def _load_record(state, card_id):
    path = _cards_dir(state) / (card_id + '.json')
    return core.read_json(path)


CARD_ID_RE = re.compile(r'^[0-9a-f]{6,16}$')


def _resolve(state, prefix):
    prefix = str(prefix or '')
    if not CARD_ID_RE.match(prefix):
        raise ValueError('card id is 6 to 16 hex characters: ' + prefix)
    folder = _cards_dir(state)
    matches = sorted(path.stem for path in folder.iterdir()
                     if path.is_file() and path.suffix == '.json' and path.stem.startswith(prefix)) \
        if folder.exists() else []
    if not matches:
        raise ValueError('unknown reference id: ' + prefix)
    if len(matches) > 1:
        raise ValueError('ambiguous reference id prefix: ' + prefix)
    return matches[0]


def _checks(card, raw, ocr_lines):
    """Evidence that the card really describes the image: OCR coverage and kept zones."""
    words = set()
    for block in card['typography']:
        words.update(re.findall(r'[a-z0-9]+', block['text'].lower()))
    if not ocr_lines:
        share = None
    else:
        ocr = [word for line in ocr_lines for word in re.findall(r'[a-z0-9]+', str(line).lower())
               if sum(letter.isalpha() for letter in word) >= 3]
        share = round(sum(1 for word in ocr if word in words) / len(ocr), 3) if ocr else None
    zones_raw = raw.get('layout', {}).get('zones') if isinstance(raw, dict) else None
    return {'ocr_words_in_card': share, 'zones_kept': len(card['layout']['zones']),
            'zones_raw': len(zones_raw) if isinstance(zones_raw, list) else 0}


def analyze_image(file, *, state, source='', backend=None, model=None, force=False, max_cost=None,
                  http=None, runner=None, root=None, ocr=None):
    path = Path(file)
    data = media_cache.read(path, media_cache.MAX_IMAGE_BYTES)
    if not imagecheck.verify_image(path).get('ok') or not _signature(data):
        raise ValueError('not a valid PNG, JPEG or WebP image: ' + str(path))
    digest = hashlib.sha256(data).hexdigest()
    card_id = digest[:16]
    stored_path = _cards_dir(state) / (card_id + '.json')
    stored = core.read_json(stored_path)
    if stored and stored.get('sha256') == digest and stored.get('schema') == SCHEMA and not force:
        return stored

    measured = reference_measure.measure(path)
    ocr_lines = None
    try:
        ocr_lines = ocr(path) if ocr is not None else __import__('textcheck').ocr(path)
    except Exception:
        ocr_lines = None

    config = reference_vision.load_config(root)
    prompt_text = _preset(root, 'reference_card.md').read_text(encoding='utf-8')
    prompt_text += _format_list_block(state)
    limit = max_cost if max_cost is not None else config.get('vision', {}).get('max_cost_per_run_usd')

    def vision_call(spent=0.0):
        return reference_vision.run(prompt_text, [path], backend=backend, model=model, state=state,
                                    config=config, http=http, runner=runner, kind='image', ref_id=card_id,
                                    spent_so_far=spent, max_cost=limit)

    result = vision_call()
    try:
        card, warnings = validate_image_card(result['json'], measured['width'], measured['height'])
    except CardError:
        first_cost = result.get('cost') or 0.0
        if limit is not None and first_cost >= limit:
            raise
        result = vision_call(first_cost)
        card, warnings = validate_image_card(result['json'], measured['width'], measured['height'])
        result['cost'] = first_cost + (result.get('cost') or 0.0)

    record = {'schema': SCHEMA, 'id': card_id, 'media': 'image', 'sha256': digest, 'file': str(path.resolve()),
              'source': source, 'measured': measured, 'ocr_lines': ocr_lines, 'card': card, 'warnings': warnings,
              'raw_answer': result['json'], 'checks': _checks(card, result['json'], ocr_lines),
              'vision': {'backend': result.get('backend'), 'model': result.get('model'),
                         'provider': result.get('provider'), 'cost': result.get('cost'),
                         'seconds': result.get('seconds'), 'tokens': result.get('tokens')},
              'created_at': core.now_iso()}
    folder = Path(state) / 'reference'
    with core.state_lock(folder):
        core.write_json(_cards_dir(state) / (card_id + '.json'), record)
    return record


def source_brand(source):
    """`competitor:Brand · note:key`, `library:Brand:file`, `runneth:Brand:hash` -> [Brand]."""
    parts = str(source or '').split(':')
    if len(parts) < 2:
        return []
    if parts[0] == 'competitor':
        return [parts[1].split('·')[0].strip()]
    if parts[0] in ('library', 'runneth'):
        brand = parts[1].strip()
        return [brand] if brand else []
    return []


def merged_palette(card, measured, limit=6):
    """Measured colors are facts; the model adds only accents too small to survive the thumbnail."""
    def rgb(value):
        return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))
    out = [row['hex'] for row in (measured or {}).get('palette', []) if row.get('share', 0) >= 0.03]
    for value in card['color']['palette']:
        if all(sum((a - b) ** 2 for a, b in zip(rgb(value), rgb(known))) >= 60 ** 2 for known in out):
            out.append(value)
    return out[:limit] or None


def _text_value(value):
    return value if isinstance(value, str) else ''


def compile_record(record, copy, *, ratio=None, state=None, angle=None, adapted=False):
    """One compile path for the CLI and the production route: real brand list, negatives, measured colors."""
    from prompt_builder import load_presets
    measured = record.get('measured') or {}
    own_ratio = measured.get('ratio')
    ratio = ratio or (own_ratio if own_ratio in STANDARD_RATIOS else '1:1')
    presets = json.loads(_preset(None, 'reference.json').read_text(encoding='utf-8'))
    guard = load_presets()['guardrails']
    presets['style_negatives'] = guard.get('style_negatives')
    heroes = presets.get('heroes') or {}
    hero = heroes.get(angle) or heroes.get('default')
    card = record['card']
    if adapted:
        entry = (record.get('adapted') or {}).get(angle)
        if not entry:
            raise CardError('run reference adapt first')
        fields = entry.get('fields') or {}
        card = reference_adapt.apply(card, fields)
        # The adapted idea already names what is in the frame; a default object would contradict it.
        hero = fields['hero'] if _text_value(fields.get('hero')) else None
    result = reference_prompt.compile_image(card, copy, ratio=ratio, presets=presets,
                                            brands=list(guard.get('forbidden_brands') or []) + source_brand(record.get('source')),
                                            observed_extra=record.get('ocr_lines') or (),
                                            palette=merged_palette(card, measured),
                                            format_rules=_format_rules_for(record, state), hero=hero)
    result['adapted'] = bool(adapted)
    return result


def template_record(record, *, ratio=None, angle=None, adapted=False):
    """The same compile path without our words: a word-free template of the reference structure."""
    from prompt_builder import load_presets
    measured = record.get('measured') or {}
    own_ratio = measured.get('ratio')
    ratio = ratio or (own_ratio if own_ratio in STANDARD_RATIOS else '1:1')
    presets = json.loads(_preset(None, 'reference.json').read_text(encoding='utf-8'))
    guard = load_presets()['guardrails']
    presets['style_negatives'] = guard.get('style_negatives')
    card = record['card']
    if adapted:
        entry = (record.get('adapted') or {}).get(angle)
        if not entry:
            raise CardError('run reference adapt first')
        card = reference_adapt.apply(card, entry.get('fields') or {})
    return reference_prompt.compile_template(card, ratio=ratio, presets=presets,
                                             brands=list(guard.get('forbidden_brands') or []) + source_brand(record.get('source')),
                                             observed_extra=record.get('ocr_lines') or (),
                                             palette=merged_palette(card, measured))


def _video_compile_inputs():
    from prompt_builder import load_presets
    presets = json.loads(_preset(None, 'reference.json').read_text(encoding='utf-8'))
    guard = load_presets()['guardrails']
    presets['style_negatives'] = guard.get('style_negatives')
    return presets, list(guard.get('forbidden_brands') or [])


def _video_brands(record, presets, guard_brands):
    return list(guard_brands) + source_brand(record.get('source'))


def _video_summary(record):
    measured = record['measured']
    card = record['card']
    what = card['what_it_is']
    hint = reference_video_prompt.recipe_hint(card)
    lines = ['Card: %s (%s)' % (record['id'], record.get('source') or 'no source'),
             'Media: video, %.2f s, %sx%s (%s)' % (measured['duration'], measured['width'],
                                                   measured['height'], measured['ratio']),
             'Shots: %d' % len(measured.get('shots') or []),
             'Format: %s, looks like: %s' % (what['format'], what['looks_like']),
             'Recipe hint: %s (%s)' % (hint['recipe'], hint['why']),
             'Summary: %s' % card['summary_ru']]
    if record.get('warnings'):
        lines.append('Warnings: %d' % len(record['warnings']))
    return '\n'.join(lines)


def _video_slots(record):
    speech = record.get('speech_by_shot') or []
    out = []
    for shot in record['card']['shots']:
        words = speech[shot['n'] - 1] if shot['n'] - 1 < len(speech) else ''
        out.append({'n': shot['n'], 'role': shot['purpose'], 'text': shot.get('action') or '',
                    'words': len(words.split()), 'chars': len(words), 'start': shot['start'],
                    'end': shot['end'], 'screen': shot.get('on_screen') or '',
                    'camera_move': shot.get('camera_move')})
    return out


def _ensure_adapt(record, angle, state, max_cost=None):
    """Run the adaptation once when it is missing; the one stderr line states the cost."""
    entry = (record.get('adapted') or {}).get(angle)
    if entry:
        return entry
    config = None
    if max_cost is not None:
        config = reference_vision.load_config()
        config['adapt'] = dict(config.get('adapt') or {}, max_cost_per_run_usd=max_cost)
    entry = reference_adapt.adapt(record, angle=angle, state=state, config=config)
    print('reference adapt: %s, cost %.4f USD' % (angle, entry.get('cost') or 0.0), file=sys.stderr)
    return entry


def _adapted_card(record, angle, state, *, force=False):
    """The card with the stored adaptation applied, plus the adapted hero when there is one."""
    entry = (record.get('adapted') or {}).get(angle) or {}
    fields = entry.get('fields') or {}
    card = reference_adapt.apply(record['card'], fields)
    return card, (_text_value(fields.get('hero')) or None)


def _video_prompt(a, record):
    lines = []
    for spec in getattr(a, 'line', None) or []:
        parts = str(spec).split(':', 2)
        if len(parts) != 3 or parts[0] not in ('speech', 'screen'):
            raise ValueError('--line must be speech|screen:CLIP:HOOK, got ' + str(spec))
        role, clip_text, hook = parts
        try:
            clip = int(clip_text)
        except ValueError:
            raise ValueError('--line clip must be a number, got ' + clip_text)
        text = reference_prompt.bank_copy(hook)['headline']
        lines.append({'role': role, 'clip': clip, 'text': text})
    presets, guard_brands = _video_compile_inputs()
    hero = (presets.get('heroes') or {}).get('default')
    if getattr(a, 'adapt', False):
        angle = getattr(a, 'angle', None) or 'default'
        _ensure_adapt(record, angle, a.state)
        card, adapted_hero = _adapted_card(record, angle, a.state)
        if adapted_hero:
            hero = adapted_hero
        record = dict(record, card=card)
    return reference_video_prompt.compile_video(
        record, {'lines': lines}, model=getattr(a, 'video_model', None) or 'kling3_0', ratio=a.ratio,
        presets=presets, brands=_video_brands(record, presets, guard_brands),
        format_rules=_format_rules_for(record, getattr(a, 'state', None)),
        hero=hero)


def _video_template(a, record):
    presets, guard_brands = _video_compile_inputs()
    hero = (presets.get('heroes') or {}).get('default')
    if getattr(a, 'adapt', False):
        angle = getattr(a, 'angle', None) or 'default'
        _ensure_adapt(record, angle, a.state)
        card, adapted_hero = _adapted_card(record, angle, a.state)
        if adapted_hero:
            hero = adapted_hero
        record = dict(record, card=card)
    return reference_video_prompt.template_video(
        record, model=getattr(a, 'video_model', None) or 'kling3_0', ratio=a.ratio,
        presets=presets, brands=_video_brands(record, presets, guard_brands),
        hero=hero)


def _print_video_pack(result):
    print('Prompt pack: model %s, ratio %s' % (result['model'], result['ratio']))
    print('Recipe hint: %s (%s)' % (result['recipe']['recipe'], result['recipe']['why']))
    for clip in result['clips']:
        seconds = '%s s' % clip.get('target_seconds')
        if clip.get('duration') != clip.get('target_seconds'):
            seconds += ' -> %s s' % clip['duration']
        print('\nClip %d: shots %s, %s-%s s, %s, route %s, kind %s, purpose %s%s%s' % (
            clip['clip'], ','.join(str(n) for n in clip['shots']), clip['start'], clip['end'], seconds,
            clip.get('route'), clip.get('kind'), clip['purpose'],
            ', multi-shot' if clip['multi_shot'] else '', ', stretched' if clip['stretched'] else ''))
        if clip.get('frame_prompt'):
            print('Frame prompt:\n' + clip['frame_prompt'])
        if clip.get('motion_prompt'):
            print('Motion prompt:\n' + clip['motion_prompt'])
        if clip.get('overlay_lines'):
            print('Overlay lines: ' + '; '.join(clip['overlay_lines']))
        if clip.get('needs_copy'):
            print('Needs copy.')
        if clip['problems']:
            print('Problems: ' + '; '.join(clip['problems']))
    if result.get('dropped_clips'):
        print('\nDropped clips: ' + ', '.join(str(row['clip']) for row in result['dropped_clips']))
    if result.get('unfilled'):
        print('Unfilled clips: ' + ', '.join(str(n) for n in result['unfilled']))


def _summary(record):
    card = record['card']
    what = card['what_it_is']
    lines = ['Card: %s (%s)' % (record['id'], record.get('source') or 'no source'),
             'Media: %s, %sx%s (%s)' % (record.get('media'), record['measured']['width'],
                                        record['measured']['height'], record['measured']['ratio']),
             'Medium: %s, looks like: %s' % (what['medium'], what['looks_like']),
             'Structure: %s' % card['layout']['structure'],
             'Summary: %s' % card['summary_ru'],
             'Lettering: %d' % len(card['typography'])]
    if record.get('warnings'):
        lines.append('Warnings: %d' % len(record['warnings']))
    checks = record.get('checks')
    if checks:
        lines.append('Checks: OCR words in card %s, zones kept %d of %d' % (
            checks.get('ocr_words_in_card'), checks.get('zones_kept'), checks.get('zones_raw')))
    return '\n'.join(lines)


def _print_json(value):
    print(json.dumps(value, ensure_ascii=False, indent=1))


def _cmd_video(a):
    transcript = getattr(a, 'transcript', None)
    transcript_file = getattr(a, 'transcript_file', None)
    if transcript_file:
        transcript = Path(transcript_file).read_text(encoding='utf-8')
    kwargs = {'state': a.state, 'source': a.source or '', 'backend': a.backend, 'model': a.model,
              'force': a.force, 'max_cost': a.max_cost}
    if transcript is not None:
        kwargs['transcript'] = transcript
    elif getattr(a, 'no_asr', False):
        kwargs['asr'] = lambda *args, **kw: None
    record = reference_video.analyze_video(a.file, **kwargs)
    if a.json:
        _print_json(record)
    else:
        print(_video_summary(record))
    return 0


def _cmd_image(a):
    record = analyze_image(a.file, state=a.state, source=a.source or '', backend=a.backend, model=a.model,
                           force=a.force, max_cost=a.max_cost)
    if a.json:
        _print_json(record)
    else:
        print(_summary(record))
    return 0


def _cmd_show(a):
    card_id = _resolve(a.state, a.id)
    record = _load_record(a.state, card_id)
    if a.json:
        _print_json(record)
    elif record.get('media') == 'video':
        print(_video_summary(record))
    else:
        print(_summary(record))
    return 0


def _cmd_list(a):
    folder = _cards_dir(a.state)
    rows = []
    for path in sorted(folder.glob('*.json')) if folder.exists() else []:
        record = core.read_json(path)
        if record:
            rows.append(record)
    if a.json:
        _print_json(rows)
    else:
        for record in rows:
            if record.get('media') == 'video':
                what = record['card']['what_it_is']
                print('%s  video  %d shots  %s  %s  %s' % (
                    record['id'], len(record['measured'].get('shots') or []), what['format'],
                    what['looks_like'], record.get('source') or ''))
                continue
            print('%s  %s  %s  %s  %s' % (record['id'], record.get('media'),
                                          record['card']['what_it_is']['medium'],
                                          record['card']['what_it_is']['looks_like'],
                                          record.get('source') or ''))
    return 0


def _print_gaps(result):
    """Tell a person when the reference structure was not filled, without polluting the prompt."""
    lines = ['too long: %s, %d characters for %d in the reference' % (
        row['role'], row['text_chars'], row['ref_chars']) for row in result.get('fit', []) if row.get('too_long')]
    lines += ['unfilled %s slot, %d words in the reference' % (slot['role'], slot['words'])
              for slot in result.get('unfilled_slots', [])]
    lines += ['%s: %d words, cap %d%s' % (row['role'], row['words'], row['cap_words'],
                                          ' (over cap)' if row.get('over_cap') else '')
              for row in result.get('fit', []) if row.get('cap_words')]
    if not lines:
        return
    print('The reference structure is not fully filled:', file=sys.stderr)
    for line in lines:
        print('  ' + line, file=sys.stderr)


def _cmd_prompt(a):
    card_id = _resolve(a.state, a.id)
    record = _load_record(a.state, card_id)
    if not record:
        raise KeyError('unknown reference id: ' + a.id)
    if record.get('media') == 'video':
        result = _video_prompt(a, record)
        if getattr(a, 'save', None):
            Path(a.save).write_text(json.dumps(result, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        if a.json:
            _print_json(result)
        else:
            _print_video_pack(result)
        return 0
    copy = reference_prompt.bank_copy(a.hook, sub=a.sub, cta=a.cta, body=getattr(a, 'body', None))
    from prompt_builder import load_presets
    hook = next((item for item in load_presets().get('hooks', []) if item.get('id') == a.hook), None)
    angle = (hook or {}).get('angle')
    if getattr(a, 'adapt', False):
        angle = angle or getattr(a, 'angle', None) or 'default'
        _ensure_adapt(record, angle, a.state, getattr(a, 'max_cost', None))
        result = compile_record(record, copy, ratio=a.ratio, state=a.state, angle=angle, adapted=True)
    else:
        result = compile_record(record, copy, ratio=a.ratio, state=a.state, angle=angle)
    if a.save:
        Path(a.save).write_text(result['prompt'] + '\n', encoding='utf-8')
    if a.json:
        _print_json(result)
    else:
        print(result['prompt'])
        _print_gaps(result)
    return 0


def _cmd_adapt(a):
    card_id = _resolve(a.state, a.id)
    record = _load_record(a.state, card_id)
    if not record:
        raise KeyError('unknown reference id: ' + a.id)
    max_cost = getattr(a, 'max_cost', None)
    config = None
    if max_cost is not None:
        config = reference_vision.load_config()
        config['adapt'] = dict(config.get('adapt') or {}, max_cost_per_run_usd=max_cost)
    entry = reference_adapt.adapt(record, angle=getattr(a, 'angle', None) or 'default', state=a.state,
                                  force=getattr(a, 'force', False), config=config)
    if a.json:
        _print_json(entry)
        return 0
    for key, value in entry['fields'].items():
        if isinstance(value, list):
            for pos, item in enumerate(value):
                if isinstance(item, dict):
                    print('%s[%d]: %s' % (key, pos, ', '.join('%s=%s' % (k, v) for k, v in item.items())))
                else:
                    print('%s[%d]: %s' % (key, pos, item))
        else:
            print('%s: %s' % (key, value))
    return 0


def _cmd_slots(a):
    card_id = _resolve(a.state, a.id)
    record = _load_record(a.state, card_id)
    if not record:
        raise KeyError('unknown reference id: ' + a.id)
    if record.get('media') == 'video':
        rows = _video_slots(record)
        if a.json:
            _print_json(rows)
            return 0
        for row in rows:
            print('%d. %s, %.2f-%.2f s, %d words: %s' % (
                row['n'], row['role'], row['start'], row['end'], row['words'], row['text']))
        return 0
    rows = reference_prompt.slots(record['card'])
    if a.json:
        _print_json(rows)
        return 0
    for row in rows:
        style = ', '.join(str(value) for value in (row['font_look'], row['weight'], row['case'], row['color']) if value)
        if row['size_pct']:
            style += (', ' if style else '') + 'about %g%% of image height' % row['size_pct']
        if row['box']:
            style += (', ' if style else '') + 'area %d,%d to %d,%d' % tuple(row['box'])
        print('%d. %s, %d words, %d chars: %s%s' % (row['n'], row['role'], row['words'], row['chars'], row['text'],
                                                    (' [' + style + ']') if style else ''))
    return 0


def _cmd_template(a):
    card_id = _resolve(a.state, a.id)
    record = _load_record(a.state, card_id)
    if not record:
        raise KeyError('unknown reference id: ' + a.id)
    if record.get('media') == 'video':
        result = _video_template(a, record)
        if getattr(a, 'save', None):
            Path(a.save).write_text(json.dumps(result, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        if a.json:
            _print_json(result)
        else:
            _print_video_pack(result)
        return 0
    if getattr(a, 'adapt', False):
        _ensure_adapt(record, getattr(a, 'angle', None) or 'default', a.state, getattr(a, 'max_cost', None))
    result = template_record(record, ratio=a.ratio, angle=getattr(a, 'angle', None) or 'default',
                             adapted=bool(getattr(a, 'adapt', False)))
    if a.save:
        Path(a.save).write_text(result['prompt'] + '\n', encoding='utf-8')
    if a.json:
        _print_json(result)
    else:
        print(result['prompt'])
    return 0


def _cmd_plan(a):
    import meaning
    import reference_make
    passed = meaning.gate(getattr(a, 'meaning', ''), getattr(a, 'no_meaning', ''))
    card_id = _resolve(a.state, a.id)
    record = _load_record(a.state, card_id)
    if not record:
        raise KeyError('unknown reference id: ' + a.id)
    hooks = []
    if a.hook:
        hooks.append(a.hook)
    hooks += [part.strip() for part in (a.hooks or '').split(',') if part.strip()]
    copies = reference_make.copies_from_args(hooks=hooks, sub=a.sub, cta=a.cta, body=a.body,
                                             approved_file=a.approved_copy)
    if not copies:
        raise ValueError('one of --hook, --hooks or --approved-copy is required')
    if len(copies) > reference_make.MAX_ITEMS:
        raise ValueError('at most %d items per plan' % reference_make.MAX_ITEMS)
    adapted = bool(getattr(a, 'adapt', False))
    if adapted:
        for entry in copies:
            if not entry.get('angle'):
                entry['angle'] = getattr(a, 'angle', None) or 'default'
            _ensure_adapt(record, entry['angle'], a.state, getattr(a, 'max_cost', None))
    batch = reference_make.plan(record, copies, out=a.out, state=a.state, ratio=a.ratio, with_ref=a.with_ref,
                                adapted=adapted)
    batch.update(passed)
    batch_file = Path(a.out) / batch['batch_id'] / 'batch.json'
    if batch_file.is_file():
        stored = json.loads(batch_file.read_text(encoding='utf-8'))
        stored.update(passed)
        batch_file.write_text(json.dumps(stored, ensure_ascii=False, indent=1), encoding='utf-8')
    if a.json:
        _print_json(batch)
        return 0
    bdir = Path(a.out) / batch['batch_id']
    print('Batch: ' + str(bdir))
    for item in batch['items']:
        print('\n%s  %s' % (item['id'], item['ratio']))
        print(item['prompt'])
        for row in item['reference_card']['fit']:
            if row.get('too_long'):
                print('too_long: %s, %d characters for %d in the reference' % (
                    row['role'], row['text_chars'], row['ref_chars']))
        for slot in item['reference_card']['unfilled_slots']:
            print('unfilled_slot: %s, %d words in the reference' % (slot['role'], slot['words']))
    print('\nNext: reference review --batch %s --reviewer NAME --evidence TEXT' % bdir)
    print('Then: reference check --batch %s' % bdir)
    print('Then: gen --batch %s --confirm-images %d' % (bdir, len(batch['items'])))
    return 0


def _cmd_review(a):
    import reference_make
    result = reference_make.review(a.batch, a.state, a.reviewer, a.evidence, a.id or None)
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


def _cmd_check(a):
    import reference_make
    result = reference_make.check(a.batch)
    if a.json:
        _print_json(result)
        return 0 if not result['bad'] else 3
    if not result['bad']:
        print('ok: %d item(s), no reasons' % result['items'])
        return 0
    for item_id, reasons in result['bad'].items():
        print(item_id)
        for reason in reasons:
            print('  ' + reason)
    return 3


def _compare_line(result):
    text = '%s -> %s: score %d, level %s' % (result.get('ref_id'), result.get('new_id'),
                                             result['score'], result['level'])
    if result['blockers']:
        text += ', blockers: ' + ', '.join(result['blockers'])
    return text


def _cmd_compare(a):
    import reference_compare
    expected = tuple(a.expected or ())
    if a.batch:
        rows = reference_compare.compare_batch(a.batch, state=a.state, expected=expected, backend=a.backend,
                                               model=a.model, max_cost=a.max_cost)
        if a.json:
            _print_json(rows)
            return 0
        for row in rows:
            if row.get('missing') or row.get('skipped'):
                print('%s: %s' % (row.get('item_id'), row.get('reason')))
                continue
            print(_compare_line(row))
            for line in row['differences_ru']:
                print('  ' + line)
        return 0
    if not (a.ref_id and a.image):
        raise ValueError('give <ref-id> and <image>, or --batch DIR')
    result = reference_compare.compare_files(a.ref_id, a.image, state=a.state, expected=expected,
                                             backend=a.backend, model=a.model, max_cost=a.max_cost)
    if a.json:
        _print_json(result)
        return 0
    print(_compare_line(result))
    for line in result['differences_ru']:
        print('  ' + line)
    print(result['note'])
    return 0


def _cmd_variety(a):
    import reference_compare
    paths = [str(path) for path in (a.files or [])]
    if a.batch:
        paths += [str(path) for path in reference_compare.batch_images(a.batch, state=a.state) if path.is_file()]
    if not paths:
        raise ValueError('give FILE... or --batch DIR')
    result = reference_compare.variety(paths, threshold=a.threshold)
    if a.json:
        _print_json(result)
        return 0
    print(result['note_ru'])
    for group in result['groups']:
        print('group: ' + ', '.join(group))
    for row in result['closest']:
        print('closest: %s ~ %s = %.3f' % (row['a'], row['b'], row['similarity']))
    return 0


def _find_tables(a):
    if any(getattr(a, name, None) is not None for name in ('direction', 'angle', 'format')):
        return reference_find.label_tables()
    return None


def _row_vid(row):
    """The library/Runneth view label: Вид for saved pages, Формат only for the competitor base."""
    if row.get('source') in ('library', 'runneth'):
        return 'Вид:', list(row.get('vf') or row.get('tags') or [])
    return 'Формат:', list(row.get('formats_ru') or [])


def _find_lines(rows):
    lines = []
    for pos, row in enumerate(rows, 1):
        label, values = _row_vid(row)
        head = '%d. %s  %s  %s' % (pos, row.get('id'), row.get('brand') or '', row.get('media') or '')
        if values:
            head += '  %s %s' % (label, ', '.join(str(value) for value in values))
        hook = row.get('hook') or ''
        if hook:
            head += '  ' + str(hook)
        lines.append(head)
        lines.append('   %s' % (row.get('why') or reference_find.why(row)))
    return lines


def _cmd_find(a):
    source = getattr(a, 'source', None) or 'adradar'
    query = getattr(a, 'query', None)
    rows = []
    if source in ('adradar', 'all', 'everything'):
        if query:
            try:
                ready = reference_find.semantic_ready()
            except Exception:  # noqa: BLE001 - the clear message comes from adradar_rows
                ready = False
            if not ready:
                print('meaning index not ready; plain word filter used', file=sys.stderr)
        rows += reference_find.adradar_rows(query=query)
    if source in ('own', 'all', 'everything'):
        rows += reference_find.own_rows(min_purchases=getattr(a, 'min_purchases', 2))
    if source in ('refs', 'all', 'everything'):
        rows += reference_find.registry_rows()
    if source in ('cards', 'all', 'everything'):
        rows += reference_find.card_rows(a.state)
    if source in ('library', 'everything'):
        rows += reference_find.library_rows(a.state)
    if source in ('runneth', 'everything'):
        rows += reference_find.runneth_rows(a.state)
    rows = reference_find.apply_filters(
        rows, media=getattr(a, 'media', None), query=query, direction=getattr(a, 'direction', None),
        angle=getattr(a, 'angle', None), fmt=getattr(a, 'format', None), brand=getattr(a, 'brand', None),
        min_days=getattr(a, 'min_days', None), live=True if getattr(a, 'live', False) else None,
        kept=True if getattr(a, 'kept', False) else None, niches=getattr(a, 'niches', 'ours') or 'ours',
        medium=getattr(a, 'medium', None), tables=_find_tables(a),
        vf=getattr(a, 'vf', None), category=getattr(a, 'category', None), season=getattr(a, 'season', None),
        offer=getattr(a, 'offer', None), fit=getattr(a, 'fit', None), any_fit=getattr(a, 'any_fit', False))
    picked = reference_find.pick(rows, limit=getattr(a, 'limit', 12),
                                 per_brand=getattr(a, 'per_brand', 2), per_format=getattr(a, 'per_format', 3))
    if getattr(a, 'save', None):
        Path(a.save).write_text(json.dumps(picked, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    if getattr(a, 'sheet', None):
        Path(a.sheet).write_text(reference_find.sheet_html(picked, title='Референсы'), encoding='utf-8')
        print('sheet: ' + a.sheet)
    if getattr(a, 'json', False):
        _print_json(picked)
    else:
        for line in _find_lines(picked):
            print(line)
    return 0


def _take_lookup(a):
    if getattr(a, 'from_file', None):
        rows = json.loads(Path(a.from_file).read_text(encoding='utf-8'))
        if not isinstance(rows, list):
            raise ValueError('--from-file must contain a JSON list of rows')
        return rows
    rid = str(a.id)
    if rid.startswith('L:'):
        return reference_find.library_rows(a.state)
    if rid.startswith('N:'):
        return reference_find.runneth_rows(a.state)
    if rid.startswith('a_'):
        return reference_find.adradar_rows()
    if re.fullmatch(r'R\d{3,}', rid):
        return reference_find.registry_rows()
    return reference_find.own_rows(min_purchases=0)


def _take_kind(row, source_kind):
    if source_kind:
        return source_kind
    rid = str(row.get('id') or '')
    if rid.startswith('L:'):
        return 'library'
    if rid.startswith('N:'):
        return 'runneth'
    if rid.startswith('a_'):
        return 'adradar'
    if re.fullmatch(r'R\d{3,}', rid):
        return 'refs'
    return 'own'


def _adradar_metadata(row):
    return {'brand': row.get('brand'), 'creative_key': row.get('id'), 'days': row.get('days'),
            'format': (row.get('formats') or [None])[0], 'direction': (row.get('directions') or [None])[0],
            'angle': (row.get('angles') or [None])[0], 'text': row.get('hook'),
            'observed_at': core.now_iso()}


def _vision_cost(record):
    return ((record or {}).get('vision') or {}).get('cost') or 0.0


def _take_library_row(row, kind, *, state, backend=None, model=None, force=False, max_cost=None):
    url = str(row.get('url') or '')
    if not url:
        raise ValueError('no media url for ' + str(row.get('id')))
    path = reference_library.download(url, reference_library.library_dir(state) / 'files')
    media = 'video' if path.suffix.lower() in ('.mp4', '.mov') else 'image'
    key = str(row.get('id'))[2:]
    source = kind + ':' + str(row.get('brand') or '') + ':' + key
    if media == 'video':
        record = reference_video.analyze_video(str(path), state=state, source=source, backend=backend,
                                               model=model, force=force, max_cost=max_cost)
    else:
        record = analyze_image(str(path), state=state, source=source, backend=backend, model=model,
                               force=force, max_cost=max_cost)
    return {'id': record['id'], 'record': record, 'kind': media, 'cost': _vision_cost(record)}


def take_row(row, *, state, source_kind=None, backend=None, model=None, force=False, max_cost=None):
    """Turn one picked row into a reference card; register AdRadar files read-only first."""
    import refs as refs_mod
    kind = _take_kind(row, source_kind)
    if kind in ('library', 'runneth'):
        return _take_library_row(row, kind, state=state, backend=backend, model=model, force=force,
                                 max_cost=max_cost)
    if row.get('media') == 'video' and row.get('video'):
        if kind == 'adradar':
            source = 'competitor:%s:%s' % (row.get('brand'), row.get('id'))
            if row.get('still') and Path(row['still']).is_file():
                refs_mod.add(row['still'], ['layout', 'style'], source, metadata=_adradar_metadata(row))
        else:
            source = ('own:' if kind == 'own' else 'refs:') + str(row.get('name') or row.get('id'))
        record = reference_video.analyze_video(row['video'], state=state, source=source,
                                               transcript=row.get('transcript'), backend=backend, model=model,
                                               force=force, max_cost=max_cost)
        return {'id': record['id'], 'record': record, 'kind': 'video', 'cost': _vision_cost(record)}
    path = row.get('still')
    if not path or not Path(path).is_file():
        raise ValueError('no usable file for ' + str(row.get('id')))
    if kind == 'adradar':
        source = 'competitor:%s:%s' % (row.get('brand'), row.get('id'))
        refs_mod.add(path, ['layout', 'style'], source, metadata=_adradar_metadata(row))
    elif kind == 'refs':
        source = 'refs:' + str(row.get('id'))
    else:
        source = 'own:' + str(row.get('name') or row.get('id'))
    record = analyze_image(path, state=state, source=source, backend=backend, model=model, force=force,
                           max_cost=max_cost)
    return {'id': record['id'], 'record': record, 'kind': 'image', 'cost': _vision_cost(record)}


def _cmd_take(a):
    rid = getattr(a, 'id', None)
    if not rid:
        if not (getattr(a, 'from_file', None) and getattr(a, 'top', None)):
            raise ValueError('give a reference id, or --from-file with --top')
        rows = _take_lookup(a)[:a.top]
    else:
        rows = _take_lookup(a)
        if getattr(a, 'top', None):
            rows = rows[:a.top]
        else:
            rows = [row for row in rows if str(row.get('id')) == str(rid)]
            if not rows:
                raise ValueError('unknown reference id: ' + str(rid))
    limit = a.max_cost if getattr(a, 'max_cost', None) is not None else 0.25
    spent = 0.0
    done = []
    for row in rows:
        if spent >= limit:
            print('spend limit reached: %.2f of %.2f USD; stopped' % (spent, limit), file=sys.stderr)
            break
        try:
            result = take_row(row, state=a.state, source_kind=getattr(a, 'source_kind', None),
                              backend=getattr(a, 'backend', None), model=getattr(a, 'model', None),
                              force=getattr(a, 'force', False), max_cost=limit - spent)
        except (ValueError, OSError, RuntimeError, KeyError) as exc:
            print('take failed for %s: %s' % (row.get('id'), exc), file=sys.stderr)
            continue
        spent += result['cost']
        done.append(result)
        if not getattr(a, 'json', False):
            if result['kind'] == 'video':
                print(_video_summary(result['record']))
            else:
                print(_summary(result['record']))
    if getattr(a, 'json', False):
        _print_json([result['record'] for result in done])
    return 0


def _cmd_library(a):
    action = getattr(a, 'library_action', None)
    if action == 'sync':
        result = reference_library.sync(a.state)
        if a.json:
            _print_json(result)
        else:
            print('formats: %d, documents: %d, missing: %d, entries: %d' % (
                result['formats'], result['documents'], len(result['missing']), result['entries']))
        return 0
    if action == 'index-runneth':
        result = reference_library.index_runneth(a.state, getattr(a, 'pages', None))
        if a.json:
            _print_json(result)
        else:
            print('ads: %d, images: %d, videos: %d, pages: %d, %.3f s' % (
                result['ads'], result['images'], result['videos'], result['pages'], result['seconds']))
        return 0
    print('unknown library action', file=sys.stderr)
    return 3


def _cmd_formats(a):
    rows = reference_library.formats(a.state)
    fit = getattr(a, 'fit', None)
    if fit:
        rows = [row for row in rows if row['fit'] == fit]
    if a.json:
        _print_json(rows)
        return 0
    for row in rows:
        print('%s  %s  %s' % (row['token'], row['fit'], row['what'][:100]))
    return 0


def _cmd_format(a):
    card = reference_library.format_card(a.state, a.token)
    if a.json:
        _print_json(card)
        return 0
    ex = card['execute']
    cl = card['classify']
    print('FORMAT: %s' % card['token'])
    print('What it is: %s' % card['what'])
    print('Fit: %s%s' % (card['fit'], (' — ' + card['why']) if card['why'] else ''))
    if cl['must_be_true']:
        print('Must all be true:')
        for line in cl['must_be_true']:
            print('  - ' + line)
    if cl['quick_test']:
        print('Quick test: %s' % cl['quick_test'])
    if cl['confused_with']:
        print('Confused with: %s' % ', '.join(cl['confused_with']))
    if ex['strongest_for']:
        print('Strongest for: %s' % ex['strongest_for'])
    if ex['protect']:
        print('Protect: %s' % ex['protect'])
    if ex['anatomy']:
        print('Anatomy:')
        for line in ex['anatomy']:
            print('  - ' + line)
    if ex['rules']:
        print('Build rules:')
        for line in ex['rules']:
            print('  - ' + line)
    if ex['caps']:
        print('Caps:')
        for row in ex['caps']:
            print('  - %s: %s' % (row['element'], row['cap']))
    if ex['qa']:
        print('QA:')
        for line in ex['qa']:
            print('  - ' + line)
    print('Examples: %d' % len(card['examples']))
    for entry in card['examples'][:5]:
        print('  ' + entry['file'])
    return 0


def _match_words(row):
    return ' '.join(str(row.get(key) or '') for key in ('formats', 'formats_ru', 'hook', 'summary')).lower()


def _direction_match(row, direction):
    if direction is None:
        return True
    values = {str(value).lower() for value in (row.get('directions') or [])}
    values |= {str(value).lower() for value in (row.get('directions_ru') or [])}
    return str(direction).lower() in values


def spread_rows(fmt_rows, entries, competitor_rows, runneth, *, media, direction=None, query=None,
                per_format=2, limit=12):
    """Max's method: one row per format, with library, competitor and Runneth examples."""
    out = []
    for fmt in fmt_rows:
        token = fmt.get('token')
        if fmt.get('fit') not in ('yes', 'risk'):
            continue
        library = [entry for entry in entries
                   if token in (entry.get('formats') or []) and entry.get('media') == media][:per_format]
        if not library:
            continue
        words = [word for word in str(query or token.replace('-', ' ')).lower().split() if word]
        competitors = []
        for row in competitor_rows:
            if media == 'video' and row.get('media') not in ('video', 'video_still_only'):
                continue
            if media == 'image' and row.get('media') not in ('image', 'carousel'):
                continue
            if not _direction_match(row, direction):
                continue
            haystack = _match_words(row)
            if any(word in haystack for word in words):
                competitors.append(row)
            if len(competitors) >= per_format:
                break
        matches = []
        key = token.lower().replace('-', ' ')
        for row in runneth:
            tags = [str(tag).lower().replace('-', ' ').replace('_', ' ') for tag in (row.get('tags') or [])]
            if key in tags:
                matches.append(row)
            if len(matches) >= per_format:
                break
        out.append({'token': token, 'what': fmt.get('what'), 'fit': fmt.get('fit'), 'why': fmt.get('why') or '',
                    'library': library, 'competitors': competitors, 'runneth': matches})
    out.sort(key=lambda row: (-(len(row['library']) + len(row['competitors']) + len(row['runneth'])), row['token']))
    return out[:limit]


def _spread_pic(url, word, video=False):
    url = html_escape(url)
    if video:
        tag = '<video class="pic" src="%s#t=1" preload="metadata" controls></video>' % url
    else:
        tag = '<img class="pic" src="%s" alt="">' % url
    return '<figure>%s<figcaption>%s</figcaption></figure>' % (tag, html_escape(word))


def _spread_sheet(rows, state, dest, direction=''):
    blocks = []
    for row in rows:
        protect = ''
        try:
            protect = reference_library.format_card(state, row['token'])['execute'].get('protect') or ''
        except (ValueError, OSError):
            protect = ''
        pics = []
        for entry in row['library']:
            pics.append(_spread_pic(entry['url'], 'библиотека'))
        for entry in row['runneth']:
            pics.append(_spread_pic(entry['url'], 'Runneth', video=entry.get('media') == 'video'))
        for entry in row['competitors']:
            if entry.get('still'):
                pics.append(_spread_pic(str(entry['still']), 'конкурент'))
        if row.get('fit') == 'yes':
            fit_word = 'подходит'
        else:
            fit_word = 'осторожно: ' + (row.get('why') or row.get('fit') or '')
        blocks.append('<section><h2>%s</h2><p>%s</p><p>%s</p><p>%s</p><div class="grid">%s</div></section>' % (
            html_escape(row['token']), html_escape(fit_word), html_escape(str(row.get('what') or '')),
            html_escape(protect), ''.join(pics)))
    summary = '<p class="summary">Боль: %s. Видов: %d.</p>' % (html_escape(direction), len(rows))
    page = '<!doctype html><html lang="ru"><head><meta charset="utf-8"><title>Форматы</title>' \
           '<style>body{font:15px system-ui;padding:16px}.grid{display:flex;flex-wrap:wrap;gap:8px}' \
           'figure{margin:0}figcaption{font-size:12px;color:#555}' \
           '.pic{max-width:220px;max-height:220px}</style></head><body>%s%s</body></html>' % (
               summary, ''.join(blocks))
    Path(dest).write_text(page, encoding='utf-8')


def html_escape(value):
    import html as html_mod
    return html_mod.escape(str(value), quote=True)


def _cmd_spread(a):
    fmt_rows = reference_library.formats(a.state)
    entries = reference_library.entries(a.state)
    try:
        competitors = reference_find.adradar_rows(query=a.query)
    except Exception:  # noqa: BLE001 - the competitor base may be absent
        competitors = []
    runneth = reference_find.runneth_rows(a.state)
    rows = spread_rows(fmt_rows, entries, competitors, runneth, media=a.media, direction=a.direction,
                       query=a.query, per_format=a.per_format, limit=a.limit)
    if getattr(a, 'save', None):
        Path(a.save).write_text(json.dumps(rows, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    if getattr(a, 'sheet', None):
        _spread_sheet(rows, a.state, a.sheet, getattr(a, 'direction', '') or '')
        print('sheet: ' + a.sheet)
    if a.json:
        _print_json(rows)
    else:
        for row in rows:
            print('%s  %s  %s' % (row['token'], row['fit'], str(row.get('what') or '')[:100]))
            for entry in row['library']:
                print('  библиотека: %s' % entry['file'])
            for entry in row['competitors']:
                print('  конкурент: %s' % entry.get('id'))
            for entry in row['runneth']:
                print('  Runneth: %s' % entry.get('brand'))
    return 0


CAPABILITY_STEPS = [
    ('find', 'найти референсы: конкурентная база, свои креативы, библиотека, Runneth'),
    ('take', 'разобрать референс в карточку через vision'),
    ('show', 'показать сохранённую карточку'),
    ('slots', 'показать блоки текста карточки'),
    ('template', 'собрать шаблон промпта без наших слов'),
    ('plan', 'собрать батч reference_copy: карточка плюс банк-копия'),
    ('review', 'человек читает точные промпты и подписывает'),
    ('check', 'повторить гейты отправки без отправки'),
    ('gen', 'сгенерировать картинки по согласию'),
    ('compare', 'сравнить новую картинку с карточкой'),
    ('variety', 'насколько картинки разные'),
]
MONEY_RU = ('Разбор: около 1 цента за картинку и 1-3 цента за ролик. '
            'Поиск, шаблон, план, проверка, variety бесплатны. Генерация только через gen по согласию.')


def _competitor_creatives():
    """How many creatives the read-only competitor base holds; None when it is missing."""
    try:
        base = reference_find.adradar_root()
        modules = reference_find.load_modules(base)
        conn = reference_find.open_readonly(base)
        try:
            return len(modules.creative_library._creatives(conn) or [])
        finally:
            conn.close()
    except Exception:  # noqa: BLE001 - a missing competitor base never breaks the report
        return None


def _spend_usd(state):
    path = Path(state) / 'reference' / 'spend.jsonl'
    total = 0.0
    if not path.exists():
        return 0.0
    for line in path.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        cost = row.get('cost')
        if isinstance(cost, (int, float)):
            total += float(cost)
    return round(total, 4)


def capabilities(state):
    """What the reference tool can use right now; a missing source is reported, never raised."""
    info = {}
    creatives = _competitor_creatives()
    info['competitor_base'] = creatives is not None
    info['competitor_creatives'] = creatives
    try:
        import refs as refs_mod
        info['registry'] = len(refs_mod.registry().get('items', []))
    except Exception:  # noqa: BLE001
        info['registry'] = 0
    folder = _cards_dir(state)
    info['cards'] = len(list(folder.glob('*.json'))) if folder.exists() else 0
    meta = core.read_json(reference_library.library_dir(state) / 'meta.json', {}) or {}
    info['library_synced_at'] = meta.get('fetched_at')
    try:
        info['formats'] = len(reference_library.formats(state))
    except Exception:  # noqa: BLE001
        info['formats'] = int(meta.get('formats') or 0)
    try:
        info['runneth_rows'] = len(reference_library.runneth_rows(state))
    except Exception:  # noqa: BLE001
        info['runneth_rows'] = 0
    try:
        info['openrouter_key'] = bool(reference_vision.load_key())
    except Exception:  # noqa: BLE001
        info['openrouter_key'] = False
    try:
        # The same lookup the measuring code uses: the Hermes-bundled build counts as found.
        from anim import ensure_ffmpeg
        ensure_ffmpeg()
    except Exception:  # noqa: BLE001 - a missing helper only means the plain PATH lookup below decides
        pass
    info['ffmpeg'] = bool(shutil.which('ffmpeg'))
    info['spend_usd'] = _spend_usd(state)
    info['steps'] = [{'name': name, 'ru': line} for name, line in CAPABILITY_STEPS]
    info['money_ru'] = MONEY_RU
    return info


def _capabilities_text(info):
    if info['competitor_base']:
        head = 'Конкурентная база: найдена, %d креативов' % info['competitor_creatives']
    else:
        head = 'Конкурентная база: не найдена'
    lines = [head,
             'Реестр: %d' % info['registry'],
             'Карточки: %d' % info['cards'],
             'Библиотека: %s, видов %d' % (info['library_synced_at'] or 'не синхронизирована', info['formats']),
             'Runneth: %d строк' % info['runneth_rows'],
             'Ключ OpenRouter: %s' % ('есть' if info['openrouter_key'] else 'нет'),
             'ffmpeg: %s' % ('есть' if info['ffmpeg'] else 'нет'),
             'Потрачено: $%.4f' % info['spend_usd'],
             'Команды:']
    lines += ['  %s — %s' % (step['name'], step['ru']) for step in info['steps']]
    lines.append(info['money_ru'])
    return '\n'.join(lines)


def _cmd_capabilities(a):
    info = capabilities(a.state)
    if getattr(a, 'json', False):
        _print_json(info)
    else:
        print(_capabilities_text(info))
    return 0


def cmd(a):
    try:
        if a.reference_action == 'find':
            return _cmd_find(a)
        if a.reference_action == 'take':
            return _cmd_take(a)
        if a.reference_action == 'image':
            return _cmd_image(a)
        if a.reference_action == 'video':
            return _cmd_video(a)
        if a.reference_action == 'show':
            return _cmd_show(a)
        if a.reference_action == 'list':
            return _cmd_list(a)
        if a.reference_action == 'prompt':
            return _cmd_prompt(a)
        if a.reference_action == 'adapt':
            return _cmd_adapt(a)
        if a.reference_action == 'slots':
            return _cmd_slots(a)
        if a.reference_action == 'template':
            return _cmd_template(a)
        if a.reference_action == 'plan':
            return _cmd_plan(a)
        if a.reference_action == 'review':
            return _cmd_review(a)
        if a.reference_action == 'check':
            return _cmd_check(a)
        if a.reference_action == 'compare':
            return _cmd_compare(a)
        if a.reference_action == 'variety':
            return _cmd_variety(a)
        if a.reference_action == 'library':
            return _cmd_library(a)
        if a.reference_action == 'formats':
            return _cmd_formats(a)
        if a.reference_action == 'format':
            return _cmd_format(a)
        if a.reference_action == 'spread':
            return _cmd_spread(a)
        if a.reference_action == 'capabilities':
            return _cmd_capabilities(a)
        print('unknown reference action', file=sys.stderr)
        return 3
    except (ValueError, OSError, RuntimeError, KeyError) as exc:
        print(str(exc), file=sys.stderr)
        return 3


def register(sp, common):
    parser = sp.add_parser('reference', help='decompose any image or video into a strict card and compile a generation prompt from it')
    actions = parser.add_subparsers(dest='reference_action', required=True)

    find = actions.add_parser('find', help='find a varied short list of real references worth copying the structure of')
    find.add_argument('--source', choices=['adradar', 'own', 'refs', 'cards', 'library', 'runneth', 'all', 'everything'],
                      default='adradar',
                      help='where to look: competitor base, our creatives, the registry, stored cards, the public library, '
                           'the Runneth library, all merged (all/everything adds library and runneth)')
    find.add_argument('--media', choices=['image', 'video'], help='only images (and carousels) or only videos')
    find.add_argument('--query', help='free text a row must match, or a meaning search over the competitor base')
    find.add_argument('--direction', help='Направление id or Russian or English name')
    find.add_argument('--angle', help='Угол id or Russian or English name')
    find.add_argument('--format', help='Формат slug, code, Russian or English name')
    find.add_argument('--vf', help='visual format token of the public library, or a Runneth tag')
    find.add_argument('--category', help='Runneth category, a case-insensitive substring')
    find.add_argument('--season', help='library file season, e.g. bfcm or evergreen')
    find.add_argument('--offer', help='library file offer, e.g. amount-off')
    find.add_argument('--fit', choices=['yes', 'no', 'person', 'risk'],
                      help='library rows only: keep rows whose first format has this fit')
    find.add_argument('--any-fit', dest='any_fit', action='store_true',
                      help='library rows: also keep formats that do not fit the service')
    find.add_argument('--brand', help='brand name to keep')
    find.add_argument('--min-days', type=int, help='keep only creatives displayed at least this many days')
    find.add_argument('--live', action='store_true', help='keep only creatives still running')
    find.add_argument('--kept', action='store_true', help='keep only long-running creatives')
    find.add_argument('--niches', choices=['ours', 'other', 'all'], default='ours',
                      help='ours: other niches dropped, other: only them, all: both')
    find.add_argument('--medium', help='card medium or video format to keep')
    find.add_argument('--limit', type=int, default=12, help='maximum number of references to return')
    find.add_argument('--per-brand', type=int, default=2, help='at most this many rows from one brand')
    find.add_argument('--per-format', type=int, default=3, help='at most this many rows with one first Формат')
    find.add_argument('--min-purchases', type=int, default=2,
                      help='own creatives: keep only those with at least this many purchases')
    find.add_argument('--sheet', help='write a self-contained HTML sheet of the picked references here')
    find.add_argument('--save', help='write the picked rows as JSON so take can read them')
    find.add_argument('--json', action='store_true', help='print the picked rows as JSON')
    common(find)
    find.set_defaults(fn=cmd)

    take = actions.add_parser('take', help='turn one picked reference into a reference card')
    take.add_argument('id', nargs='?', help='reference id from find: a_... competitor, R123 registry, else our creative')
    take.add_argument('--from-file', dest='from_file', help='JSON list written by find --save to look the row up in')
    take.add_argument('--source-kind', choices=['adradar', 'own', 'refs'], help='override how the row is treated')
    take.add_argument('--top', type=int, help='take the first N rows of --from-file, one shared spend limit')
    take.add_argument('--backend', choices=['openrouter', 'codex'], help='vision backend to use')
    take.add_argument('--model', help='vision model id to request')
    take.add_argument('--force', action='store_true', help='ignore a stored card for the same file and call vision again')
    take.add_argument('--max-cost', type=float, help='spend cap in USD shared by every row taken')
    take.add_argument('--json', action='store_true', help='print the stored records as JSON')
    common(take)
    take.set_defaults(fn=cmd)

    image = actions.add_parser('image', help='measure and decompose one local image into a reference card')
    image.add_argument('file', help='local PNG, JPEG or WebP image to decompose')
    image.add_argument('--source', help='where this image came from, for the record')
    image.add_argument('--backend', choices=['openrouter', 'codex'], help='vision backend to use')
    image.add_argument('--model', help='vision model id to request')
    image.add_argument('--force', action='store_true', help='ignore a stored card for the same file and call vision again')
    image.add_argument('--max-cost', type=float, help='maximum spend in USD for this run')
    image.add_argument('--json', action='store_true', help='print the stored record as JSON')
    common(image)
    image.set_defaults(fn=cmd)

    video = actions.add_parser('video', help='split a local video into shots and decompose it into a reference card')
    video.add_argument('file', help='local MP4 or MOV video to decompose')
    video.add_argument('--source', help='where this video came from, for the record')
    video.add_argument('--transcript', help='known transcript text for the whole video; skips ASR')
    video.add_argument('--transcript-file', help='read the known transcript from this file; skips ASR')
    video.add_argument('--no-asr', action='store_true', help='do not run speech recognition for this video')
    video.add_argument('--backend', choices=['openrouter', 'codex'], help='vision backend to use')
    video.add_argument('--model', help='vision model id to request')
    video.add_argument('--force', action='store_true', help='ignore a stored card for the same file and call vision again')
    video.add_argument('--max-cost', type=float, help='maximum spend in USD for this run')
    video.add_argument('--json', action='store_true', help='print the stored record as JSON')
    common(video)
    video.set_defaults(fn=cmd)

    show = actions.add_parser('show', help='print one stored reference card')
    show.add_argument('id', help='card id or a unique prefix of at least 6 characters')
    show.add_argument('--json', action='store_true', help='print the stored record as JSON')
    common(show)
    show.set_defaults(fn=cmd)

    listing = actions.add_parser('list', help='list every stored reference card')
    listing.add_argument('--json', action='store_true', help='print every stored record as JSON')
    common(listing)
    listing.set_defaults(fn=cmd)

    prompt = actions.add_parser('prompt', help='compile a generation prompt from a stored card and bank copy')
    prompt.add_argument('id', help='card id or a unique prefix of at least 6 characters')
    prompt.add_argument('--hook', help='approved bank hook id, e.g. H001')
    prompt.add_argument('--sub', help='approved bank subhead text')
    prompt.add_argument('--cta', help='approved bank call to action text')
    prompt.add_argument('--body', action='append', help='approved bank body text, repeat once per line')
    prompt.add_argument('--line', action='append', help='video card: ROLE:CLIP:HOOK with ROLE speech or screen')
    prompt.add_argument('--ratio', help='output ratio for the new image, e.g. 1:1')
    prompt.add_argument('--video-model', default='kling3_0', help='video model for a video card pack, e.g. kling3_0')
    prompt.add_argument('--adapt', action='store_true',
                        help='adapt the visual idea to our product first, with a small extra spend')
    prompt.add_argument('--angle', help='direction of the ad for --adapt, e.g. spam_calls')
    prompt.add_argument('--max-cost', type=float, help='spend cap in USD for the automatic adaptation')
    prompt.add_argument('--save', help='write the compiled prompt to this file')
    prompt.add_argument('--json', action='store_true', help='print the compiled prompt and its metadata as JSON')
    common(prompt)
    prompt.set_defaults(fn=cmd)

    slot = actions.add_parser('slots', help='list the typography blocks of a stored card, with no copy added')
    slot.add_argument('id', help='card id or a unique prefix of at least 6 characters')
    slot.add_argument('--json', action='store_true', help='print the slots as JSON')
    common(slot)
    slot.set_defaults(fn=cmd)

    template = actions.add_parser('template', help='compile a word-free template prompt from a stored card')
    template.add_argument('id', help='card id or a unique prefix of at least 6 characters')
    template.add_argument('--ratio', help='output ratio for the new image, e.g. 1:1')
    template.add_argument('--video-model', default='kling3_0', help='video model for a video card template, e.g. kling3_0')
    template.add_argument('--adapt', action='store_true',
                          help='adapt the visual idea to our product first, with a small extra spend')
    template.add_argument('--angle', help='direction of the ad for --adapt, e.g. spam_calls')
    template.add_argument('--max-cost', type=float, help='spend cap in USD for the automatic adaptation')
    template.add_argument('--save', help='write the template prompt to this file')
    template.add_argument('--json', action='store_true', help='print the template prompt and its slots as JSON')
    common(template)
    template.set_defaults(fn=cmd)

    plan = actions.add_parser('plan', help='plan a reference_copy batch: the card compiles the prompt, bank copy fills the slots')
    plan.add_argument('id', help='card id or a unique prefix of at least 6 characters')
    plan.add_argument('--hook', help='approved bank hook id, e.g. H001')
    plan.add_argument('--hooks', help='comma-separated bank hook ids; combined with --hook')
    plan.add_argument('--sub', help='approved bank subhead text')
    plan.add_argument('--cta', help='approved bank call to action text')
    plan.add_argument('--body', action='append', help='approved bank body text, repeat once per line')
    plan.add_argument('--approved-copy', dest='approved_copy',
                      help='JSON file of a copy Max approved in chat: reviewer, evidence, copy, angle')
    plan.add_argument('--ratio', help='output ratio for the new image, e.g. 1:1')
    plan.add_argument('--with-ref', dest='with_ref', help='registry id, e.g. R123, sent as a layout reference only')
    plan.add_argument('--adapt', action='store_true',
                      help='adapt the visual idea to our product first, with a small extra spend')
    plan.add_argument('--angle', help='direction of the ad for --adapt, e.g. spam_calls')
    plan.add_argument('--max-cost', type=float, help='spend cap in USD for the automatic adaptation')
    plan.add_argument('--meaning', default='', help='meaning card approved by a human (factory.py meaning)')
    plan.add_argument('--no-meaning', default='', help='skip the meaning review: the reason is written into the batch')
    plan.add_argument('--json', action='store_true', help='print the planned batch as JSON')
    common(plan)
    plan.set_defaults(fn=cmd)

    adapt = actions.add_parser('adapt', help='rewrite the visual idea of a stored reference for our product')
    adapt.add_argument('id', help='card id or a unique prefix of at least 6 characters')
    adapt.add_argument('--angle', help='direction of the ad, e.g. spam_calls')
    adapt.add_argument('--force', action='store_true', help='ignore a stored adaptation and call the model again')
    adapt.add_argument('--max-cost', type=float, help='spend cap in USD for this run')
    adapt.add_argument('--json', action='store_true', help='print the adapted fields as JSON')
    common(adapt)
    adapt.set_defaults(fn=cmd)

    review = actions.add_parser('review', help='record the human reading of the exact prompts of a reference_copy batch')
    review.add_argument('--batch', required=True, help='reference_copy batch directory')
    review.add_argument('--reviewer', required=True, help='Max (or another human), never an agent')
    review.add_argument('--evidence', required=True, help='the words of the human who read the exact prompts (at least 12 characters)')
    review.add_argument('--id', action='append', help='review only this item id; repeatable, default all items')
    common(review)
    review.set_defaults(fn=cmd)

    check = actions.add_parser('check', help='repeat the send-time gates of a reference_copy batch without sending')
    check.add_argument('--batch', required=True, help='reference_copy batch directory')
    check.add_argument('--json', action='store_true', help='print the reasons as JSON')
    common(check)
    check.set_defaults(fn=cmd)

    compare = actions.add_parser('compare', help='compare a new image against a stored reference card')
    compare.add_argument('ref_id', nargs='?', help='stored card id or its first 6 characters (see reference list)')
    compare.add_argument('image', nargs='?', help='local PNG, JPEG or WebP image to compare')
    compare.add_argument('--batch', help='compare every item of a reference_copy batch that has a local image')
    compare.add_argument('--expected', action='append', help='expected visible text; repeatable, excluded from the copied list')
    compare.add_argument('--backend', choices=['openrouter', 'codex'], help='vision backend to use')
    compare.add_argument('--model', help='vision model id to request')
    compare.add_argument('--max-cost', dest='max_cost', type=float, help='maximum spend in USD for this run')
    compare.add_argument('--json', action='store_true', help='print the comparison as JSON')
    common(compare)
    compare.set_defaults(fn=cmd)

    variety = actions.add_parser('variety', help='how visually different a set of images is; union-find over similar pairs')
    variety.add_argument('files', nargs='*', help='local image files to measure')
    variety.add_argument('--batch', help='use the local images of this reference_copy batch')
    variety.add_argument('--threshold', type=float, default=0.68, help='pair similarity at or above which two images form one group')
    variety.add_argument('--json', action='store_true', help='print the groups as JSON')
    common(variety)
    variety.set_defaults(fn=cmd)

    library = actions.add_parser('library', help='the public format library and the saved Runneth pages')
    lib_actions = library.add_subparsers(dest='library_action', required=True)
    lib_sync = lib_actions.add_parser('sync', help='fetch the public format repository index and documents')
    lib_sync.add_argument('--json', action='store_true', help='print the fetched counts as JSON')
    common(lib_sync)
    lib_sync.set_defaults(fn=cmd)
    lib_index = lib_actions.add_parser('index-runneth', help='walk the saved Runneth pages into one file of ad rows')
    lib_index.add_argument('--pages', help='root folder of the saved pages, containing library/')
    lib_index.add_argument('--json', action='store_true', help='print the indexed counts as JSON')
    common(lib_index)
    lib_index.set_defaults(fn=cmd)

    formats = actions.add_parser('formats', help='list the public library formats with our judgment of fit')
    formats.add_argument('--fit', choices=['yes', 'no', 'person', 'risk'], help='only formats with this fit')
    formats.add_argument('--json', action='store_true', help='print the format rows as JSON')
    common(formats)
    formats.set_defaults(fn=cmd)

    one_format = actions.add_parser('format', help='read one public library format: classify, execute, examples')
    one_format.add_argument('token', help='format token, e.g. post-it')
    one_format.add_argument('--json', action='store_true', help='print the format card as JSON')
    common(one_format)
    one_format.set_defaults(fn=cmd)

    spread = actions.add_parser('spread', help="Max's method: one row per fitting format, with library, competitor and Runneth examples")
    spread.add_argument('--media', choices=['image', 'video'], required=True, help='examples must exist for this media')
    spread.add_argument('--direction', required=True, help='Направление for the competitor examples')
    spread.add_argument('--query', help='free text for the competitor and Runneth examples')
    spread.add_argument('--per-format', type=int, default=2, help='at most this many examples per source per format')
    spread.add_argument('--limit', type=int, default=12, help='maximum number of formats to return')
    spread.add_argument('--sheet', help='write a self-contained HTML sheet of the formats here')
    spread.add_argument('--save', help='write the format rows as JSON')
    spread.add_argument('--json', action='store_true', help='print the format rows as JSON')
    common(spread)
    spread.set_defaults(fn=cmd)

    caps = actions.add_parser('capabilities', help='what the reference tool can use right now')
    caps.add_argument('--json', action='store_true', help='print the report as JSON')
    common(caps)
    caps.set_defaults(fn=cmd)
