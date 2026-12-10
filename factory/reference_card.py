"""Pure reference-card model: constants, validation, normalization and scrubbing.

The vision model output is untrusted input. Shape is tolerated, the stored card is
strict: exact keys, enum values, clamped numbers and scrubbed free text.
"""
from __future__ import annotations

import re

MEDIUM = ('photo', 'phone_screenshot', 'app_ui_mockup', 'document', 'handwritten_note', 'illustration',
          'comic', 'render_3d', 'collage', 'text_on_color', 'meme', 'chart_or_table', 'mixed')
NATIVE = ('designed_ad', 'organic_post', 'system_message', 'paper_document', 'news_item', 'real_world_object')
STRUCTURE = ('full_bleed_photo', 'band_top', 'band_bottom', 'split_vertical', 'split_horizontal', 'grid',
             'centered_text', 'card_on_background', 'screenshot_full', 'object_in_scene', 'list', 'other')
ZONE_ROLE = ('headline', 'subhead', 'body', 'cta', 'hero', 'product', 'logo', 'ui', 'badge',
             'background', 'small_line', 'object')
GAZE = ('camera', 'away', 'down_at_device', 'closed', 'none')
TIME = ('day', 'dusk', 'night', 'indoor_warm', 'indoor_cool', 'studio', 'none')
SHOT = ('extreme_close', 'close', 'medium', 'wide', 'flat_lay', 'screen', 'none')
ANGLE = ('eye_level', 'low', 'high', 'overhead', 'pov', 'none')
DOF = ('shallow', 'deep', 'none')
DEVICE = ('phone_candid', 'pro_camera', 'scan', 'screen', 'render', 'none')
CONTRAST = ('low', 'medium', 'high')
TYPE_ROLE = ('headline', 'subhead', 'body', 'cta', 'label', 'logo', 'ui', 'small_line')
WEIGHT = ('regular', 'medium', 'bold', 'black')
CASE = ('upper', 'lower', 'sentence', 'title', 'mixed')
AWARENESS = ('unaware', 'problem_aware', 'solution_aware', 'product_aware', 'most_aware')

TOP_KEYS = ('summary_ru', 'what_it_is', 'product', 'layout', 'subject', 'setting', 'camera', 'light', 'color',
            'typography', 'graphics', 'texture', 'mood', 'strategy')

ALIASES = {
    '3d_render': 'render_3d', 'screenshot': 'phone_screenshot', 'ui_mockup': 'app_ui_mockup',
    'caption': 'small_line', 'button': 'cta', 'sub_headline': 'subhead', 'subheadline': 'subhead',
    'main_headline': 'headline', 'call_to_action': 'cta', 'photograph': 'photo', 'medium_shot': 'medium',
    'wide_shot': 'wide', 'close_up': 'close', 'extreme_close_up': 'extreme_close',
}

ENUM_DEFAULTS = {MEDIUM: 'mixed', STRUCTURE: 'other', NATIVE: 'designed_ad', ZONE_ROLE: 'object',
                 TYPE_ROLE: 'label', WEIGHT: 'regular', CASE: 'mixed', CONTRAST: 'medium',
                 AWARENESS: 'problem_aware'}

QUOTE_CHARS = '"“”«»`'
NA_WORDS = ('n/a', 'na', 'none', 'none visible', 'not visible', 'not applicable', 'unknown', 'unspecified',
            'empty', 'nothing', 'no music', '-')
NAME_RE = re.compile(r'[\s-]+')
FORMAT_TOKEN_RE = re.compile(r'^[a-z0-9][a-z0-9-]{0,60}$')
BRANDING_RE = re.compile(r'\b(?:logo|logos|watermark|app store|play store|google play|store[- ]badges?|media badges?|emblem)\b', re.I)
# Zero-width and format characters can hide a name or a brand inside an otherwise innocent word.
ZERO_WIDTH_RE = re.compile('[\u200b-\u200f\u202a-\u202e\u2060\ufeff\u00ad]')
# Unicode quotes that the model may emit instead of the ASCII ones already handled.
QUOTE_MAP = {ord('‘'): "'", ord('’'): "'", ord('‚'): "'", ord('‛'): "'",
             ord('„'): '"', ord('‟'): '"', ord('″'): '"'}
MULTI_NAME_RE = re.compile(r'\b[A-Z][a-z]+(?:[ -]+[A-Z][a-z]+)+\b')
MIXED_CASE_RE = re.compile(r'\b[a-zA-Z]*[a-z][A-Z][a-zA-Z]*\b')
ALL_CAPS_RE = re.compile(r'\b[A-Z]{4,}\b')
LONE_NAME_RE = re.compile(r'(?<=[a-z,;:] )[A-Z][a-z]{2,}\b')


class CardError(ValueError):
    pass


def _norm_enum(value, allowed, warnings, field):
    text = NAME_RE.sub('_', str(value).strip().lower())
    text = ALIASES.get(text, text)
    if text in allowed:
        return text
    default = ENUM_DEFAULTS.get(allowed, 'none')
    warnings.append(f'{field}: unknown value {value!r} -> {default}')
    return default


def _free(value, warnings, field, limit=200):
    if not isinstance(value, str):
        if value not in (None, ''):
            warnings.append(f'{field}: not a string -> ""')
        return ''
    text = ' '.join(value.split())
    return text[:limit]


def _hex_color(value):
    if not isinstance(value, str):
        return None
    text = value.strip().lower()
    if re.fullmatch(r'#[0-9a-f]{3}', text):
        return '#' + ''.join(c * 2 for c in text[1:])
    if re.fullmatch(r'#[0-9a-f]{6}', text):
        return text
    return None


def _number(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            return None
    return None


def _clamp(value, low, high):
    return max(low, min(high, value))


def _block(raw, key, warnings):
    value = raw.get(key)
    if not isinstance(value, dict):
        warnings.append(f'missing block {key}')
        return {}
    return value


def _bool(value, default=False):
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.strip().lower() in ('true', 'false'):
        return value.strip().lower() == 'true'
    return default


def _product(raw, warnings):
    """The thing being sold: present, what it is, whether physical, and the idea with it removed."""
    value = raw.get('product')
    if not isinstance(value, dict):
        warnings.append('missing block product')
        return {'present': False, 'what': '', 'physical': False, 'idea_without_product': ''}
    what = _na_free(value.get('what'), warnings, 'product.what')
    present = _bool(value.get('present'), False)
    if present and not what:
        warnings.append('product.what empty')
    return {'present': present, 'what': what, 'physical': _bool(value.get('physical'), present),
            'idea_without_product': _na_free(value.get('idea_without_product'), warnings,
                                             'product.idea_without_product')}


def _focal_point(value, warnings):
    what = ''
    if isinstance(value, (list, tuple)):
        coords = list(value)
    elif isinstance(value, dict):
        coords = [value.get('x'), value.get('y')]
        what = _na_free(value.get('what'), warnings, 'layout.focal_point.what')
    else:
        warnings.append('layout.focal_point missing -> 50,50')
        return {'x': 50, 'y': 50, 'what': ''}
    x, y = _number(coords[0] if len(coords) > 0 else None), _number(coords[1] if len(coords) > 1 else None)
    if x is None or y is None:
        warnings.append('layout.focal_point missing -> 50,50')
        return {'x': 50, 'y': 50, 'what': ''}
    if x <= 1 and y <= 1 and (x > 0 or y > 0):
        x, y = x * 100, y * 100
    return {'x': _clamp(x, 0, 100), 'y': _clamp(y, 0, 100), 'what': what}


def normalize_box(values, width=None, height=None, warnings=None):
    """One box -> [left, top, right, bottom] percent ints, or None. Tolerates x,y,w,h and pixels."""
    if not isinstance(values, (list, tuple)) or len(values) != 4:
        return None
    nums = [_number(part) for part in values]
    if any(n is None for n in nums):
        return None
    if all(n <= 1 for n in nums):
        nums = [n * 100 for n in nums]
    if any(n > 100 for n in nums):
        if not width or not height:
            return None
        nums = [nums[0] / width * 100, nums[1] / height * 100,
                nums[2] / width * 100, nums[3] / height * 100]
    left, top, right, bottom = nums
    if right > left and bottom > top:
        pass
    elif left + right <= 100 and top + bottom <= 100 and right > 0 and bottom > 0:
        left, top, right, bottom = left, top, left + right, top + bottom
        if warnings is not None:
            warnings.append('box read as x,y,w,h')
    else:
        return None
    left, top, right, bottom = (round(_clamp(v, 0, 100)) for v in (left, top, right, bottom))
    if not (right > left and bottom > top):
        return None
    return [left, top, right, bottom]


def _zones(value, warnings, width=None, height=None):
    if not isinstance(value, list):
        return []
    out = []
    for pos, zone in enumerate(value):
        if not isinstance(zone, dict):
            warnings.append(f'layout.zones[{pos}] is not an object; dropped')
            continue
        box = normalize_box(zone.get('box', zone.get('box_pct')), width, height, warnings)
        if box is None:
            warnings.append(f'layout.zones[{pos}] has no usable box; dropped')
            continue
        out.append({'role': _norm_enum(zone.get('role'), ZONE_ROLE, warnings, f'layout.zones[{pos}].role'),
                    'box': box,
                    'what': _na_free(zone.get('what'), warnings, f'layout.zones[{pos}].what')})
        if len(out) >= 12:
            break
    return out


def _typography(value, warnings, width=None, height=None):
    if not isinstance(value, list):
        return []
    out = []
    for pos, block in enumerate(value):
        if not isinstance(block, dict):
            warnings.append(f'typography[{pos}] is not an object; dropped')
            continue
        text = block.get('text', block.get('text_verbatim'))
        if not isinstance(text, str) or not text.strip():
            continue
        size = _number(block.get('size_pct'))
        out.append({'role': _norm_enum(block.get('role'), TYPE_ROLE, warnings, f'typography[{pos}].role'),
                    'text': text.strip(),
                    'font_look': _na_free(block.get('font_look'), warnings, f'typography[{pos}].font_look'),
                    'weight': _norm_enum(block.get('weight'), WEIGHT, warnings, f'typography[{pos}].weight'),
                    'case': _norm_enum(block.get('case'), CASE, warnings, f'typography[{pos}].case'),
                    'color': _hex_color(block.get('color')) or '',
                    'on_background': _na_free(block.get('on_background'), warnings, f'typography[{pos}].on_background'),
                    'position': _na_free(block.get('position'), warnings, f'typography[{pos}].position'),
                    'box': normalize_box(block.get('box', block.get('box_pct')), width, height, warnings),
                    'size_pct': _clamp(size, 0, 100) if size is not None else 0})
        if len(out) >= 30:
            break
    return out


def _graphics(value, warnings):
    if not isinstance(value, list):
        return []
    out = []
    for pos, item in enumerate(value):
        if isinstance(item, str):
            text = _free(item, warnings, f'graphics[{pos}]')
        elif isinstance(item, dict):
            text = ' '.join(_free(v, warnings, f'graphics[{pos}]') for v in item.values() if isinstance(v, str))
            text = ' '.join(text.split())
        else:
            text = ''
        if text and not _is_na(text):
            out.append(text)
        if len(out) >= 12:
            break
    return out


def _props(value, warnings):
    if not isinstance(value, list):
        return []
    out = []
    for pos, item in enumerate(value):
        text = _na_free(item, warnings, f'setting.props[{pos}]')
        if text:
            out.append(text)
        if len(out) >= 12:
            break
    return out


def _is_na(text):
    return text.strip().lower().rstrip('.') in NA_WORDS


def _na_free(value, warnings, field):
    text = _free(value, warnings, field)
    return '' if _is_na(text) else text


def _tokens(value, warnings, field):
    """Up to two lowercase format tokens from the public library; junk dropped."""
    if value is None:
        return []
    if not isinstance(value, list):
        warnings.append(f'{field}: not a list -> []')
        return []
    out = []
    for item in value:
        if len(out) >= 2:
            break
        if not isinstance(item, str):
            warnings.append(f'{field}: junk {item!r} dropped')
            continue
        text = item.strip().lower()
        if FORMAT_TOKEN_RE.match(text):
            out.append(text)
        else:
            warnings.append(f'{field}: junk {item!r} dropped')
    return out


def validate_image_card(raw, width=None, height=None):
    if not isinstance(raw, dict) or not isinstance(raw.get('what_it_is'), dict) or not isinstance(raw.get('layout'), dict):
        raise CardError('model answer must be an object with what_it_is and layout objects')
    warnings = []
    medium_raw = raw['what_it_is'].get('medium')
    structure_raw = raw['layout'].get('structure')
    if not (isinstance(medium_raw, str) and medium_raw.strip()):
        raise CardError('what_it_is.medium is required')
    if not (isinstance(structure_raw, str) and structure_raw.strip()):
        raise CardError('layout.structure is required')

    known = set(TOP_KEYS)
    unknown = [key for key in raw if key not in known]
    if unknown:
        warnings.append('unknown keys dropped: ' + ', '.join(sorted(map(str, unknown))))

    what = _block(raw, 'what_it_is', warnings)
    layout = _block(raw, 'layout', warnings)
    subject = _block(raw, 'subject', warnings)
    setting = _block(raw, 'setting', warnings)
    camera = _block(raw, 'camera', warnings)
    light = _block(raw, 'light', warnings)
    color = _block(raw, 'color', warnings)
    strategy = _block(raw, 'strategy', warnings)

    palette = []
    for item in (color.get('palette') if isinstance(color.get('palette'), list) else []):
        hexed = _hex_color(item)
        if hexed:
            palette.append(hexed)
        if len(palette) >= 6:
            break

    present_raw = subject.get('present')
    who = _na_free(subject.get('who'), warnings, 'subject.who')
    if isinstance(present_raw, bool):
        present = present_raw
    elif isinstance(present_raw, str) and present_raw.strip().lower() in ('true', 'false'):
        present = present_raw.strip().lower() == 'true'
    elif present_raw is None:
        present = bool(who)
    else:
        present = bool(who)

    if present:
        gaze = _norm_enum(subject.get('gaze'), GAZE, warnings, 'subject.gaze')
        subject_out = {'present': True, 'who': who,
                       'age_range': _na_free(subject.get('age_range'), warnings, 'subject.age_range'),
                       'pose': _na_free(subject.get('pose'), warnings, 'subject.pose'),
                       'expression': _na_free(subject.get('expression'), warnings, 'subject.expression'),
                       'gaze': gaze,
                       'hands': _na_free(subject.get('hands'), warnings, 'subject.hands')}
    else:
        subject_out = {'present': False, 'who': '', 'age_range': '', 'pose': '', 'expression': '',
                       'gaze': 'none', 'hands': ''}

    text_area = _number(layout.get('text_area_pct'))
    eye_path = []
    for item in (layout.get('eye_path') if isinstance(layout.get('eye_path'), list) else []):
        value = _na_free(item, warnings, 'layout.eye_path')
        if value:
            eye_path.append(value)
        if len(eye_path) >= 5:
            break

    card = {
        'summary_ru': _free(raw.get('summary_ru'), warnings, 'summary_ru', 400),
        'what_it_is': {'medium': _norm_enum(medium_raw, MEDIUM, warnings, 'what_it_is.medium'),
                       'looks_like': _na_free(what.get('looks_like'), warnings, 'what_it_is.looks_like'),
                       'native_feel': _norm_enum(what.get('native_feel'), NATIVE, warnings, 'what_it_is.native_feel'),
                       'visual_formats': _tokens(what.get('visual_formats'), warnings, 'what_it_is.visual_formats')},
        'product': _product(raw, warnings),
        'layout': {'structure': _norm_enum(structure_raw, STRUCTURE, warnings, 'layout.structure'),
                   'focal_point': _focal_point(layout.get('focal_point'), warnings),
                   'eye_path': eye_path,
                   'zones': _zones(layout.get('zones'), warnings, width, height),
                   'text_area_pct': _clamp(text_area, 0, 100) if text_area is not None else 0},
        'subject': subject_out,
        'setting': {'place': _na_free(setting.get('place'), warnings, 'setting.place'),
                    'time_of_day': _norm_enum(setting.get('time_of_day'), TIME, warnings, 'setting.time_of_day'),
                    'props': _props(setting.get('props'), warnings)},
        'camera': {'shot_size': _norm_enum(camera.get('shot_size'), SHOT, warnings, 'camera.shot_size'),
                   'angle': _norm_enum(camera.get('angle'), ANGLE, warnings, 'camera.angle'),
                   'lens_look': _na_free(camera.get('lens_look'), warnings, 'camera.lens_look'),
                   'depth_of_field': _norm_enum(camera.get('depth_of_field'), DOF, warnings, 'camera.depth_of_field'),
                   'device_look': _norm_enum(camera.get('device_look'), DEVICE, warnings, 'camera.device_look')},
        'light': {'type': _na_free(light.get('type'), warnings, 'light.type'),
                  'direction': _na_free(light.get('direction'), warnings, 'light.direction'),
                  'contrast': _norm_enum(light.get('contrast'), CONTRAST, warnings, 'light.contrast')},
        'color': {'palette': palette, 'grade': _na_free(color.get('grade'), warnings, 'color.grade')},
        'typography': _typography(raw.get('typography'), warnings, width, height),
        'graphics': _graphics(raw.get('graphics'), warnings),
        'texture': _na_free(raw.get('texture'), warnings, 'texture'),
        'mood': _na_free(raw.get('mood'), warnings, 'mood'),
        'strategy': {'awareness': _norm_enum(strategy.get('awareness'), AWARENESS, warnings, 'strategy.awareness'),
                     'pain': _na_free(strategy.get('pain'), warnings, 'strategy.pain'),
                     'mechanic': _na_free(strategy.get('mechanic'), warnings, 'strategy.mechanic'),
                     'why_it_stops': _na_free(strategy.get('why_it_stops'), warnings, 'strategy.why_it_stops')},
    }
    return card, warnings


def observed_strings(card):
    return [block['text'] for block in card.get('typography', []) if block.get('text')]


_QUOTED = re.compile(r'''"[^"]*"|“[^”]*”|«[^»]*»|(?<!\w)'[^']*'(?!\w)''', re.S)
_BRAND_CACHE = {}


def _brand_re(brands):
    words = sorted({str(b).strip() for b in brands if str(b).strip()}, key=len, reverse=True)
    if not words:
        return None
    key = tuple(words)
    if key not in _BRAND_CACHE:
        _BRAND_CACHE[key] = re.compile(r'\b(?:' + '|'.join(re.escape(w) for w in words) + r')\b', re.I)
    return _BRAND_CACHE[key]


def scrub(text, brands=(), observed=()):
    if not isinstance(text, str):
        return ''
    # A zero-width or format character must never glue a name together; it becomes a break.
    value = ZERO_WIDTH_RE.sub(' ', text).replace('\u00a0', ' ')
    value = value.translate(QUOTE_MAP)
    value = _QUOTED.sub(' ', value)
    value = re.sub('[' + re.escape(QUOTE_CHARS) + ']', ' ', value)
    for phrase in sorted({str(o) for o in observed if len(str(o)) > 2}, key=len, reverse=True):
        value = re.sub(r'(?<!\w)' + re.escape(phrase) + r'(?!\w)', ' ', value, flags=re.I)
    pattern = _brand_re(brands)
    if pattern:
        value = pattern.sub(' ', value)
    value = drop_names(value)
    value = re.sub(r'\$\s?\d[\d,.]*', ' ', value)
    value = re.sub(r'\b\d+\+', ' ', value)
    value = re.sub(r'\b\d+%', ' ', value)
    value = re.sub(r'\bcaption\b', 'small line', value, flags=re.I)
    value = re.sub(r'\b(?:text|label|sign|headline)\s*[:=]', ' ', value, flags=re.I)
    value = re.sub(r'\b(sign|label|text|headline)\s+(says|reads)\b', r'\1 with marks', value, flags=re.I)
    value = re.sub(r'(?:(?<=\s)|^)-(?=\w)', '', value.lstrip())
    value = re.sub(r'\(\s*\)', ' ', value)
    value = ' '.join(value.split())
    return value.strip(',;:-–— ')


def drop_names(text):
    """Remove name-like tokens from free, descriptive text.

    Free text is lowercase and descriptive by the vision prompt's own rules, so a Title-case word,
    a mixed-case token, an all-caps run or a name after a comma is a leaked brand or person.
    """
    if not isinstance(text, str):
        return ''
    value = MULTI_NAME_RE.sub(' ', text)
    value = MIXED_CASE_RE.sub(' ', value)
    value = ALL_CAPS_RE.sub(' ', value)
    value = LONE_NAME_RE.sub(' ', value)
    return ' '.join(value.split())


def drop_branding(text):
    """Remove words that name a logo, watermark or an app store from a free-text value."""
    if not isinstance(text, str):
        return ''
    return ' '.join(BRANDING_RE.sub(' ', text).split())
