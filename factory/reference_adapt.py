"""Adapt the visual idea of a reference card to our product (BRIEF-55H).

A cheap text model rewrites only the visual description of a reference card so the same
creative idea works for PersProtect. The words on the creative still come only from the
bank, and every adapted value passes the card scrubber again before it can reach a prompt.
"""
from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

try:
    from . import core, reference_vision
    from .reference_card import CardError, drop_branding, scrub
    from .lesson_models import visible_strings
except ImportError:  # pragma: no cover - script mode
    import core
    import reference_vision
    from reference_card import CardError, drop_branding, scrub
    from lesson_models import visible_strings

HERE = Path(__file__).resolve().parent
PRESET = 'reference_adapt.md'
NO_ADAPT_ZONES = ('logo', 'small_line')
VALUE_LIMIT = 200
HERO_WORDS = 12
DIRECTIONS = {
    'spam_calls': 'spam and robocalls',
    'scammers': 'scam calls and fake messages',
    'data_brokers': 'data broker and people-search sites selling personal details',
    'fake_sites': 'fake websites and links',
    'leaks': 'data breaches and leaked passwords',
    'identity_theft': 'identity theft',
}
DEFAULT_DIRECTION = 'personal data exposure'


def direction_words(angle):
    """The plain words of an angle, for the DIRECTION slot of the preset."""
    return DIRECTIONS.get(angle, DEFAULT_DIRECTION)


def _text(value):
    return value if isinstance(value, str) else ''


def fields_of(record):
    """The free visual description of a card, shaped so the model sees exactly what it may rewrite."""
    card = record.get('card') or {}
    if record.get('media') == 'video':
        shots = []
        for shot in card.get('shots') or []:
            shots.append({'n': shot.get('n'), 'subject': _text(shot.get('subject')),
                          'action': _text(shot.get('action')), 'setting': _text(shot.get('setting')),
                          'on_screen': _text(shot.get('on_screen'))})
        look = card.get('look') or {}
        return {'looks_like': _text((card.get('what_it_is') or {}).get('looks_like')),
                'shots': shots, 'texture': _text(look.get('texture')),
                'mood': _text(card.get('mood'))}
    what = card.get('what_it_is') or {}
    product = card.get('product') or {}
    looks = _text(what.get('looks_like'))
    idea = _text(product.get('idea_without_product'))
    if product.get('present') and idea:
        looks = idea
    layout = card.get('layout') or {}
    zones = []
    for zone in layout.get('zones') or []:
        zones.append('' if zone.get('role') in NO_ADAPT_ZONES else _text(zone.get('what')))
    setting = card.get('setting') or {}
    return {'looks_like': looks, 'focal': _text((layout.get('focal_point') or {}).get('what')),
            'eye_path': [_text(item) for item in (layout.get('eye_path') or [])],
            'zones': zones, 'place': _text(setting.get('place')),
            'props': [_text(item) for item in (setting.get('props') or [])],
            'graphics': [_text(item) for item in (card.get('graphics') or [])],
            'texture': _text(card.get('texture')), 'mood': _text(card.get('mood'))}


def _clean_string(value):
    if not isinstance(value, str):
        return ''
    return ' '.join(value.replace('\r', ' ').replace('\n', ' ').split())[:VALUE_LIMIT]


def _clean_hero(value):
    return ' '.join(_clean_string(value).split()[:HERO_WORDS])


def _normalize(value, template):
    """Match the shape of `template`; anything of the wrong type or length becomes empty, never the original."""
    if isinstance(template, dict):
        source = value if isinstance(value, dict) else {}
        return {key: _normalize(source.get(key), sub) for key, sub in template.items()}
    if isinstance(template, list):
        if not isinstance(value, list) or len(value) != len(template):
            return [_normalize(None, sub) for sub in template]
        return [_normalize(value[pos], template[pos]) for pos in range(len(template))]
    if isinstance(template, str):
        return _clean_string(value)
    return template


def _scrub_tree(value, brands):
    if isinstance(value, dict):
        return {key: _scrub_tree(item, brands) for key, item in value.items()}
    if isinstance(value, list):
        return [_scrub_tree(item, brands) for item in value]
    if isinstance(value, str):
        return drop_branding(scrub(_no_visible_text(value), brands))
    return value


def _no_visible_text(text):
    """A value that describes readable words is not a picture; blank it instead of rewriting it."""
    try:
        if visible_strings(text):
            return ''
    except ValueError:
        return ''
    return text


def _has_value(value):
    if isinstance(value, dict):
        return any(_has_value(item) for item in value.values())
    if isinstance(value, list):
        return any(_has_value(item) for item in value)
    return bool(isinstance(value, str) and value.strip())


def _brands():
    try:
        return list(reference_vision.load_config().get('extra_brands') or [])
    except Exception:  # noqa: BLE001 - a missing preset never blocks validation
        return []


def validate_adaptation(raw, fields):
    """Untrusted model answer -> safe adapted fields. Wrong shapes blank, they never fall back."""
    source = raw if isinstance(raw, dict) else {}
    out = _normalize(source, dict(fields or {}))
    out['hero'] = _clean_hero(source.get('hero'))
    out = _scrub_tree(out, _brands())
    if not _has_value(out):
        raise CardError('adapted answer has no usable value')
    return out


def _prompt_text():
    return (HERE / 'presets' / PRESET).read_text(encoding='utf-8')


def _call_config(config, block):
    return dict(config or {}, vision=dict(block or {}))


def _store(state, record, angle, entry):
    folder = Path(state) / 'reference'
    path = folder / 'cards' / (str(record.get('id')) + '.json')
    with core.state_lock(folder):
        current = core.read_json(path)
        if isinstance(current, dict):
            current.setdefault('adapted', {})[angle] = entry
            core.write_json(path, current)
        else:
            core.write_json(path, record)


def adapt(record, *, angle, state, http=None, config=None, spent_so_far=0.0, force=False):
    """One cheap text call rewrites the visual idea; the result is stored under `adapted[angle]`."""
    stored = (record.get('adapted') or {}).get(angle)
    if stored and not force:
        return stored
    config = config if config is not None else reference_vision.load_config()
    block = config.get('adapt') or {}
    fields = fields_of(record)
    prompt = (_prompt_text().replace('DIRECTION', direction_words(angle))
              + '\n\n' + json.dumps(fields, ensure_ascii=False))
    result = reference_vision.run(prompt, [], config=_call_config(config, block), state=state, http=http,
                                  kind='adapt', ref_id=record.get('id'), spent_so_far=spent_so_far,
                                  max_cost=block.get('max_cost_per_run_usd'))
    validated = validate_adaptation(result.get('json'), fields)
    entry = {'fields': validated, 'model': result.get('model'), 'cost': result.get('cost'),
             'created_at': core.now_iso()}
    record.setdefault('adapted', {})[angle] = entry
    _store(state, record, angle, entry)
    return entry


def _list_of_strings(value):
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str)]


def _empty_blanks(value):
    """An adapted free-text value replaces the reference text even when it is empty."""
    return _text(value)


def _apply_image(out, fields):
    idea = _text((out.get('product') or {}).get('idea_without_product'))
    looks = _empty_blanks(fields.get('looks_like')) or idea
    out['what_it_is']['looks_like'] = looks
    if isinstance(out.get('product'), dict):
        out['product']['idea_without_product'] = looks
    out['layout']['focal_point']['what'] = _empty_blanks(fields.get('focal'))
    out['layout']['eye_path'] = [item for item in _list_of_strings(fields.get('eye_path')) if item]
    zones = fields.get('zones') if isinstance(fields.get('zones'), list) else []
    for pos, zone in enumerate(out['layout'].get('zones') or []):
        zone['what'] = _empty_blanks(zones[pos]) if pos < len(zones) else ''
    setting = out.get('setting')
    if isinstance(setting, dict):
        setting['place'] = _empty_blanks(fields.get('place'))
        setting['props'] = _list_of_strings(fields.get('props'))
    out['graphics'] = _list_of_strings(fields.get('graphics'))
    out['texture'] = _empty_blanks(fields.get('texture'))
    out['mood'] = _empty_blanks(fields.get('mood'))
    return out


def _apply_video(out, fields):
    out['what_it_is']['looks_like'] = _empty_blanks(fields.get('looks_like'))
    shots = fields.get('shots') if isinstance(fields.get('shots'), list) else []
    for pos, shot in enumerate(out.get('shots') or []):
        source = shots[pos] if pos < len(shots) and isinstance(shots[pos], dict) else {}
        shot['subject'] = _empty_blanks(source.get('subject'))
        shot['action'] = _empty_blanks(source.get('action'))
        shot['setting'] = _empty_blanks(source.get('setting'))
        shot['on_screen'] = _empty_blanks(source.get('on_screen'))
    out.setdefault('look', {})['texture'] = _empty_blanks(fields.get('texture'))
    return out


def apply(card, adapted_fields):
    """A deep copy of the card with its free visual text replaced by the adapted text."""
    out = deepcopy(card)
    fields = adapted_fields if isinstance(adapted_fields, dict) else {}
    if isinstance(out.get('shots'), list):
        return _apply_video(out, fields)
    return _apply_image(out, fields)
