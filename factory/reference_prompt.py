"""Pure compiler: a validated reference card plus approved copy becomes one image prompt.

Every card free-text value is scrubbed; the compiled prompt must expose exactly the
approved lettering as visible text and nothing else.
"""
from __future__ import annotations

import math
import re

try:
    from .reference_card import BRANDING_RE, CardError, drop_branding, observed_strings, scrub
    from .lesson_models import visible_strings
except ImportError:
    from reference_card import BRANDING_RE, CardError, drop_branding, observed_strings, scrub
    from lesson_models import visible_strings

MEDIUM_WORDS = {'photo': 'a realistic photograph', 'phone_screenshot': 'a flat screenshot of a phone screen',
                'app_ui_mockup': 'a clean app or website interface mockup', 'document': 'a photographed paper document',
                'handwritten_note': 'a handwritten note on paper', 'illustration': 'a flat illustration',
                'comic': 'a comic panel drawing', 'render_3d': 'a 3D render', 'collage': 'a cut-and-paste collage',
                'text_on_color': 'large type on a plain color background', 'meme': 'a plain internet meme image',
                'chart_or_table': 'a simple chart or table', 'mixed': 'a mix of photo and graphic elements'}
RATIO_WORDS = {'1:1': 'Square 1:1', '4:5': 'Vertical 4:5', '9:16': 'Tall vertical 9:16', '16:9': 'Wide 16:9'}
STRUCTURE_WORDS = {'full_bleed_photo': 'the picture fills the whole frame',
                   'band_top': 'a picture with a solid band across the top',
                   'band_bottom': 'a picture with a solid band across the bottom',
                   'split_vertical': 'two panels side by side', 'split_horizontal': 'two panels stacked',
                   'grid': 'a grid of tiles', 'centered_text': 'words centered on a plain field',
                   'card_on_background': 'one card or sheet lying over a background',
                   'screenshot_full': 'the screen content fills the whole frame',
                   'object_in_scene': 'the words sit on a real object inside the scene',
                   'list': 'a vertical list of items', 'other': 'arranged as in the areas below'}
ROLE_WORDS = {'headline': 'main words', 'subhead': 'second line of words', 'body': 'smaller words',
              'cta': 'button or call to action', 'hero': 'main picture', 'product': 'product',
              'logo': 'small mark', 'ui': 'interface elements', 'badge': 'small badge',
              'background': 'background', 'small_line': 'small line at the edge', 'object': 'object'}
SHOT_WORDS = {'extreme_close': 'extreme close-up', 'close': 'close-up', 'medium': 'medium shot',
              'wide': 'wide shot', 'flat_lay': 'flat lay from above', 'screen': 'straight-on view of a screen',
              'none': ''}
ANGLE_WORDS = {'eye_level': 'eye level', 'low': 'low angle', 'high': 'high angle', 'overhead': 'overhead',
               'pov': 'first-person view', 'none': ''}
DOF_WORDS = {'shallow': 'shallow depth of field, background soft', 'deep': 'everything in focus', 'none': ''}
DEVICE_WORDS = {'phone_candid': 'looks shot on a phone, candid', 'pro_camera': 'looks shot on a professional camera',
                'scan': 'flat scan', 'screen': 'pixel-clean screen capture', 'render': 'computer-generated', 'none': ''}
TIME_WORDS = {'day': 'daylight', 'dusk': 'dusk', 'night': 'night', 'indoor_warm': 'warm indoor light',
              'indoor_cool': 'cool indoor light', 'studio': 'studio', 'none': ''}
GAZE_WORDS = {'camera': 'looking into the camera', 'away': 'looking away',
              'down_at_device': 'looking down at the device in hand', 'closed': 'eyes closed', 'none': ''}

SLOTS = ('headline', 'subhead', 'body', 'cta')


# A zone that exists only to hold words the new image does not have would invite the generator to invent them.
WORD_ZONES = {'headline': 'headline', 'subhead': 'subhead', 'body': 'body', 'cta': 'cta'}
NO_WORD_ZONES = ('logo', 'small_line')
TEMPLATE_ROLE_WORDS = {'headline': 'main words', 'subhead': 'second line of words', 'body': 'smaller words',
                       'cta': 'button or call to action', 'label': 'small label', 'ui': 'interface words',
                       'small_line': 'small line'}


def _tidy(text):
    """One period, no doubled separators: the small wording rules for compiled lines."""
    text = re.sub(r'\s+', ' ', text).strip()
    text = re.sub(r'(?:\s*,\s*)+', ', ', text)
    text = re.sub(r'\.\s*\.+', '.', text)
    text = re.sub(r'\s+([.,])', r'\1', text)
    return text


def _as_strings(value):
    if isinstance(value, (list, tuple)):
        return list(value)
    return [value]


def _iou(a, b):
    """Intersection over union of two [left, top, right, bottom] percent boxes."""
    if not a or not b:
        return 0.0
    left, top = max(a[0], b[0]), max(a[1], b[1])
    right, bottom = min(a[2], b[2]), min(a[3], b[3])
    if right <= left or bottom <= top:
        return 0.0
    inter = (right - left) * (bottom - top)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union else 0.0


def _new_size(size_pct, ref_chars, text_chars):
    if not size_pct or not ref_chars or not text_chars:
        return 0.0
    return round(size_pct * min(1.0, math.sqrt(ref_chars / text_chars)), 1)


def _fit(role, text, ref_chars, size_pct, new_size, cap=None):
    words = len(text.split())
    return {'role': role, 'text_chars': len(text), 'ref_chars': ref_chars, 'size_pct': size_pct,
            'new_size_pct': new_size, 'too_long': bool(ref_chars) and len(text) > 2 * ref_chars,
            'words': words, 'cap_words': cap, 'over_cap': bool(cap) and words > cap}


CAP_ROLE_WORDS = {'note': ('note',), 'headline': ('headline',), 'subhead': ('line', 'bubble'),
                  'body': ('line', 'bubble'), 'cta': ('cta', 'anchor')}


def word_cap(caps, role):
    """First number after `≤` in the first cap row whose element mentions the role's word."""
    candidates = CAP_ROLE_WORDS.get(str(role or '').lower(), (str(role or '').lower(),))
    for row in caps or []:
        element = str(row.get('element') or '').lower()
        if not any(word and word in element for word in candidates):
            continue
        match = re.search(r'≤\s*(\d+)', str(row.get('cap') or ''))
        if match:
            return int(match.group(1))
    return None


def clean_rules_line(line, brands, observed):
    """One anatomy line, scrubbed; empty when it still shows words or branding."""
    value = drop_branding(scrub(str(line), brands, observed))
    if not value:
        return ''
    try:
        if visible_strings(value):
            return ''
    except ValueError:
        return ''
    return value


SELLER_WORDS = re.compile(r'\b(product|products|brand|offer|price|discount|logo|cta|hook|headline|benefit|claim|payoff)\b', re.I)


def format_section(format_rules, brands, observed, dropped, name='FORMAT'):
    """Build the FORMAT section text; None when nothing survives. Appends `name` to dropped."""
    if not format_rules:
        return None
    token_words = str(format_rules.get('token') or '').replace('-', ' ').strip()
    protect = drop_branding(scrub(str(format_rules.get('protect') or ''), brands, observed))
    try:
        if protect and visible_strings(protect):
            protect = ''
    except ValueError:
        protect = ''
    head = ''
    if token_words:
        head = 'FORMAT: %s.' % token_words
    if protect:
        head = (head + ' It must hold: ' + protect) if head else 'FORMAT: It must hold: ' + protect
    lines = []
    for line in (format_rules.get('anatomy_lines') or format_rules.get('anatomy') or []):
        value = clean_rules_line(line, brands, observed)
        # Lines about the seller's product and offer contradict the fixed lettering of the new image.
        if value and len(value.split()) >= 4 and not SELLER_WORDS.search(value):
            lines.append('- ' + value)
        if len(lines) >= 5:
            break
    parts = ([head] if head else []) + lines
    if not parts:
        if name not in dropped:
            dropped.append(name)
        return None
    text = '\n'.join(parts)
    try:
        unsafe = bool(visible_strings(text))
    except ValueError:
        unsafe = True
    if unsafe:
        parts = [('FORMAT: %s.' % token_words) if token_words else '']
        parts = [part for part in parts if part]
        if not parts:
            if name not in dropped:
                dropped.append(name)
            return None
    return '\n'.join(parts)


def slots(card):
    """Every typography block in reading order, without our words: the visible structure."""
    out = []
    for number, block in enumerate(card.get('typography') or [], 1):
        text = block.get('text') or ''
        out.append({'n': number, 'role': block.get('role'), 'text': text, 'words': len(text.split()),
                    'chars': len(text), 'font_look': block.get('font_look'), 'weight': block.get('weight'),
                    'case': block.get('case'), 'color': block.get('color'), 'size_pct': block.get('size_pct'),
                    'box': block.get('box'), 'position': block.get('position')})
    return out


def _build(card, copy, *, ratio, presets, brands, observed_extra, palette, template,
           format_rules=None, caps=None, hero=None):
    presets = presets or {}
    copy = dict(copy or {})
    typography = card.get('typography') or []
    logos = [b['text'] for b in typography if b.get('role') == 'logo']
    brand_list = list(brands) + list(presets.get('extra_brands') or []) + logos
    product = card.get('product') or {}
    product_present = bool(product.get('present'))
    product_what = str(product.get('what') or '').strip() if product_present else ''
    product_words = [word for word in re.findall(r'[A-Za-z]+', product_what) if len(word) >= 5]
    # One common word on the ad (Phone, Address) stays usable in a description; a phrase of the ad never does.
    observed = [text for text in list(observed_strings(card)) + list(observed_extra or []) if len(str(text).split()) >= 3]
    if template:
        observed = [text for text in list(observed_strings(card)) + list(observed_extra or []) if len(str(text)) > 2]
    if product_what:
        # The reference's product must be scrubbed from every other free text, whatever its word count.
        observed = list(observed) + [product_what]
    dropped, visible, sections, unfilled, unfilled_slots, fit = [], [], {}, [], [], []

    def sc(value, name):
        out = drop_branding(scrub(value, brand_list, observed))
        if hero and product_present:
            out = re.sub(r'\bthe product\b', 'the main object', out, flags=re.I)
        if not out and value and name not in dropped:
            dropped.append(name)
        return out

    def free(value, keep):
        return value if keep else ''

    looks_value = card['what_it_is']['looks_like']
    if product_present and product.get('idea_without_product'):
        looks_value = product['idea_without_product']
    looks = sc(looks_value, 'what_it_is.looks_like')
    focal = card['layout']['focal_point']
    focal_what = sc(focal.get('what', ''), 'layout.focal_point.what')
    eyes = [sc(item, 'layout.eye_path') for item in card['layout']['eye_path']]
    eyes = [item for item in eyes if item]

    def zone_is_product(zone):
        if not product_present:
            return False
        if zone['role'] == 'product':
            return True
        return bool(product_what) and product_what.lower() in str(zone.get('what') or '').lower()

    zones = []
    for zone in card['layout']['zones']:
        if template:
            if zone['role'] in NO_WORD_ZONES:
                continue
            zones.append(dict(zone, what=sc(zone.get('what', ''), 'layout.zones.what')))
            continue
        product_hit = zone_is_product(zone)
        slot = WORD_ZONES.get(zone['role'])
        if zone['role'] in NO_WORD_ZONES or (slot and not copy.get(slot)):
            dropped.append('layout.zones.' + zone['role'])
            continue
        what = zone.get('what', '')
        if what and BRANDING_RE.search(what):
            if 'layout.zones.what' not in dropped:
                dropped.append('layout.zones.what')
            what = ''
        what = sc(what, 'layout.zones.what')
        # An area with nothing left to say would be filled by the generator with something invented.
        if not what and zone['role'] not in WORD_ZONES and zone['role'] != 'hero' and not product_hit:
            dropped.append('layout.zones.' + zone['role'])
            continue
        zones.append(dict(zone, what=what, _product=product_hit))

    # A reference may carry no headline block at all (a sticky note tagged `label`). The largest
    # remaining words block stands in for the headline, is consumed, and names its zone.
    fallback_block = None
    if copy.get('headline') and not any(b.get('role') == 'headline' for b in typography):
        needed = set()
        for role in ('subhead', 'body'):
            value = copy.get(role)
            if value:
                strings = [text for text in _as_strings(value) if text]
                blocks = [b for b in typography if b.get('role') == role]
                for block in blocks[:len(strings)]:
                    needed.add(id(block))
        candidates = [b for b in typography
                      if b.get('role') in ('label', 'body', 'subhead') and id(b) not in needed]
        if candidates:
            fallback_block = max(candidates, key=lambda b: b.get('size_pct') or 0)
            box = fallback_block.get('box')
            best, best_iou = None, 0.0
            for zone in zones:
                value = _iou(zone['box'], box)
                if value > best_iou:
                    best, best_iou = zone, value
            if best is not None and best_iou > 0.3:
                best['_main_words'] = True

    subject = card['subject']
    who = sc(subject['who'], 'subject.who')
    age_range = sc(subject['age_range'], 'subject.age_range')
    if age_range:
        numbers = re.findall(r'\d+', age_range)
        if numbers and int(numbers[-1]) < presets.get('min_subject_age', 45):
            age_range = presets.get('subject_age', '50-65')
            if 'subject.age_range' not in dropped:
                dropped.append('subject.age_range')
    pose = sc(subject['pose'], 'subject.pose')
    expression = sc(subject['expression'], 'subject.expression')
    hands = sc(subject['hands'], 'subject.hands')
    place = sc(card['setting']['place'], 'setting.place')
    setting_props = []
    for prop in card['setting']['props']:
        if BRANDING_RE.search(prop):
            if 'setting.props' not in dropped:
                dropped.append('setting.props')
            continue
        if product_words and any(re.search(r'\b' + re.escape(word) + r'\b', prop, re.I) for word in product_words):
            if 'setting.props' not in dropped:
                dropped.append('setting.props')
            continue
        value = sc(prop, 'setting.props')
        if value:
            setting_props.append(value)
    lens_look = sc(card['camera']['lens_look'], 'camera.lens_look')
    light_type = sc(card['light']['type'], 'light.type')
    light_direction = sc(card['light']['direction'], 'light.direction')
    grade = sc(card['color']['grade'], 'color.grade')
    graphics = []
    for item in card['graphics']:
        if BRANDING_RE.search(item):
            if 'graphics' not in dropped:
                dropped.append('graphics')
            continue
        if product_words and any(re.search(r'\b' + re.escape(word) + r'\b', item, re.I) for word in product_words):
            if 'graphics' not in dropped:
                dropped.append('graphics')
            continue
        value = sc(item, 'graphics')
        if value:
            graphics.append(value)

    def add(name, lines):
        rendered = []
        for line in lines:
            text = line(True)
            if not text:
                continue
            text = _tidy(text)
            if name != 'LETTERING':
                try:
                    unsafe = bool(visible_strings(text))
                except ValueError:
                    unsafe = True
                if unsafe:
                    text = _tidy(line(False))
                    if name not in dropped:
                        dropped.append(name)
            if text:
                rendered.append(text)
        if rendered:
            sections[name] = '\n'.join(rendered)

    audience = (presets.get('audience_line') or '').strip()
    medium_word = MEDIUM_WORDS.get(card['what_it_is']['medium'], MEDIUM_WORDS['mixed'])

    def head1(keep):
        return '%s Facebook feed ad image%s.' % (RATIO_WORDS.get(ratio, ratio), ' ' + audience if audience else '')

    def head2(keep):
        what = free(looks, keep)
        return 'It is %s: %s.' % (medium_word, what) if what else 'It is %s.' % medium_word

    def head3(keep):
        return 'It must look like the thing it shows, not like a designed ad template.'

    head = [head1, head2] + ([head3] if card['what_it_is']['native_feel'] != 'designed_ad' else [])
    add('HEAD', head)

    _format_text = format_section(format_rules, brand_list, observed, dropped)
    if _format_text:
        sections['FORMAT'] = _format_text
    # A chat screen or a billboard has nothing to replace: a main object there would only confuse the generator.
    if product_present and hero and (product.get('physical') or any(zone.get('role') == 'product' for zone in card['layout']['zones'])):
        sections['MAIN OBJECT'] = 'MAIN OBJECT: %s.' % hero

    layout_word = STRUCTURE_WORDS.get(card['layout']['structure'], STRUCTURE_WORDS['other'])

    def layout_main(keep):
        text = 'LAYOUT: %s. First point of attention at about %d%% from the left and %d%% from the top' % (
            layout_word, round(focal['x']), round(focal['y']))
        what = free(focal_what, keep)
        text += ': %s.' % what if what else '.'
        moves = eyes if keep else []
        if moves:
            text += ' The eye moves: ' + ', then '.join(moves) + '.'
        return text

    def zone_line(zone):
        def line(keep):
            box = zone['box']
            if zone.get('_product'):
                word = 'main object'
            elif zone.get('_main_words'):
                word = 'main words'
            else:
                word = ROLE_WORDS.get(zone['role'], ROLE_WORDS['object'])
            text = '- %s, from %d,%d to %d,%d percent' % (word, box[0], box[1], box[2], box[3])
            what = hero if zone.get('_product') else free(zone['what'], keep)
            if what:
                text += ': ' + what
            return text
        return line

    add('LAYOUT', [layout_main] + [zone_line(zone) for zone in zones])

    def subject_line(keep):
        if not subject['present']:
            return ''
        first = ', '.join(part for part in [free(who, keep), ('age ' + free(age_range, keep)) if age_range else ''] if part)
        clauses = [first + '.'] if first else []
        for value in (free(pose, keep), free(expression, keep)):
            if value:
                clauses.append(value + '.')
        gaze = GAZE_WORDS.get(subject['gaze'], '')
        if gaze:
            clauses.append(gaze + '.')
        if free(hands, keep):
            clauses.append(free(hands, keep) + '.')
        head_line = 'SUBJECT: a new adult, not any person from an earlier image.'
        return head_line + (' ' + ' '.join(clauses) if clauses else '')

    add('SUBJECT', [subject_line])

    def setting_line(keep):
        clauses = []
        place_value = free(place, keep)
        if place_value:
            clauses.append(place_value + '.')
        time_word = TIME_WORDS.get(card['setting']['time_of_day'], '')
        if time_word and time_word.lower() not in place_value.lower():
            clauses.append(time_word + '.')
        props = [free(prop, keep) for prop in setting_props] if keep else []
        props = [prop for prop in props if prop]
        if props:
            clauses.append('Props: ' + ', '.join(props) + '.')
        return 'SETTING: ' + ' '.join(clauses) if clauses else ''

    add('SETTING', [setting_line])

    def camera_line(keep):
        camera = card['camera']
        parts = [SHOT_WORDS.get(camera['shot_size'], ''), ANGLE_WORDS.get(camera['angle'], ''),
                 free(lens_look, keep), DOF_WORDS.get(camera['depth_of_field'], ''),
                 DEVICE_WORDS.get(camera['device_look'], '')]
        parts = [part for part in parts if part]
        return 'CAMERA: ' + ', '.join(parts) + '.' if parts else ''

    add('CAMERA', [camera_line])

    def light_line(keep):
        parts = [free(light_type, keep), free(light_direction, keep), card['light']['contrast'] + ' contrast']
        parts = [part for part in parts if part]
        return 'LIGHT: ' + ', '.join(parts) + '.' if parts else ''

    add('LIGHT', [light_line])

    def color_line(keep):
        color = card['color']
        parts = []
        colors = palette if palette is not None else color['palette']
        if colors:
            parts.append('main colors ' + ', '.join(colors))
        if free(grade, keep):
            parts.append(free(grade, keep))
        return 'COLOR: ' + ', '.join(parts) + '.' if parts else ''

    add('COLOR', [color_line])

    def pick_headline():
        blocks = [block for block in typography if block.get('role') == 'headline']
        return max(blocks, key=lambda block: block['size_pct']) if blocks else None

    def style_words(block, new_size, smaller=False):
        fragments = []
        font_look = sc(block['font_look'], 'typography.font_look')
        if font_look:
            fragments.append(font_look)
        fragments.append('%s, %s letters' % (block['weight'], block['case']))
        if block['color']:
            fragments.append('color ' + block['color'])
        on_background = sc(block['on_background'], 'typography.on_background')
        if on_background:
            fragments.append('on ' + on_background)
        box = block.get('box')
        if box:
            fragments.append('in the area from %d,%d to %d,%d percent' % (box[0], box[1], box[2], box[3]))
        else:
            position = sc(block['position'], 'typography.position')
            if position:
                fragments.append(position)
        if new_size > 0:
            fragments.append('about %g%% of image height' % new_size)
        if smaller:
            fragments.append('smaller')
        return ', '.join(fragments)

    def letter_line(text, style):
        return '- "%s" - %s.' % (text, style) if style else '- "%s".' % text

    def lettering_image():
        lines = []

        def role_blocks(role):
            blocks = [block for block in typography
                      if block.get('role') == role and block is not fallback_block]
            if role == 'headline' and not blocks and fallback_block is not None:
                blocks = [fallback_block]
            return blocks

        for role in SLOTS:
            value = copy.get(role)
            if not value:
                continue
            strings = [text for text in _as_strings(value) if text]
            if not strings:
                continue
            blocks = role_blocks(role)
            if role == 'headline' and len(strings) == 1 and len(blocks) > 1:
                block = max(blocks, key=lambda item: item['size_pct'])
                ref_chars = sum(len(item['text']) for item in blocks)
                text = strings[0]
                new_size = _new_size(block['size_pct'], ref_chars, len(text))
                lines.append(letter_line(text, style_words(block, new_size)))
                fit.append(_fit(role, text, ref_chars, block['size_pct'], new_size,
                                word_cap(caps, role)))
                visible.append(text)
                continue
            for index, text in enumerate(strings):
                if index < len(blocks):
                    block = blocks[index]
                elif blocks:
                    block = blocks[-1]
                else:
                    block = None
                if block is not None:
                    ref_chars = len(block['text'])
                    new_size = _new_size(block['size_pct'], ref_chars, len(text))
                    style = style_words(block, new_size)
                    size_pct = block['size_pct']
                elif role == 'cta':
                    ref_chars, new_size, size_pct = 0, 0.0, 0
                    style = 'a clear button at the bottom of the image'
                else:
                    head = pick_headline()
                    ref_chars, new_size = 0, 0.0
                    size_pct = head['size_pct'] if head else 0
                    style = style_words(head, 0.0, smaller=True) if head else ''
                lines.append(letter_line(text, style))
                fit.append(_fit(role, text, ref_chars, size_pct, new_size, word_cap(caps, role)))
                visible.append(text)
            if len(strings) < len(blocks):
                for block in blocks[len(strings):]:
                    unfilled_slots.append({'role': role, 'words': len(block['text'].split())})
        return lines

    def lettering_template():
        lines = []
        for block in typography:
            role = block.get('role')
            if role == 'logo':
                continue
            words = len(block['text'].split())
            placeholder = TEMPLATE_ROLE_WORDS.get(role, ROLE_WORDS.get(role, 'words'))
            size = block['size_pct']
            style = style_words(block, size if size else 0.0)
            label = '%s, up to %d words' % (placeholder, words)
            lines.append('- [%s] - %s.' % (label, style) if style else '- [%s].' % label)
        return lines

    lettering = lettering_template() if template else lettering_image()
    if lettering:
        sections['LETTERING'] = '\n'.join(
            ['LETTERING: use only these lines, spelled character for character:'] + lettering)

    def graphics_line(keep):
        items = graphics if keep else []
        return 'GRAPHICS: ' + ', '.join(items) + '.' if items else ''

    add('GRAPHICS', [graphics_line])

    def texture_line(keep):
        value = free(sc(card['texture'], 'texture'), keep)
        return 'TEXTURE: %s.' % value if value else ''

    add('TEXTURE', [texture_line])

    def mood_line(keep):
        value = free(sc(card['mood'], 'mood'), keep)
        return 'MOOD: %s.' % value if value else ''

    add('MOOD', [mood_line])

    def rules_line(keep):
        text = 'RULES:'
        body = ' '.join(str(rule) for rule in (presets.get('rules') or []))
        if body:
            text += ' ' + body
        if presets.get('style_negatives'):
            text += ' ' + str(presets['style_negatives'])
        return text

    add('RULES', [rules_line])

    seen_roles = []
    for block in typography:
        if block is fallback_block:
            continue
        if block.get('role') and block['role'] not in seen_roles:
            seen_roles.append(block['role'])
    for role in seen_roles:
        if role in SLOTS + ('label', 'ui', 'small_line', 'logo') and not copy.get(role) and role not in unfilled:
            unfilled.append(role)

    visible = list(dict.fromkeys(visible))
    prompt = '\n'.join(sections.values())
    if not template:
        try:
            leaked = visible_strings(prompt)
        except ValueError:
            leaked = None
        if leaked != visible:
            raise CardError('compiled prompt does not expose exactly the approved lettering')
    return {'prompt': prompt, 'visible_text': visible, 'dropped': dropped, 'unfilled_roles': unfilled,
            'unfilled_slots': unfilled_slots, 'fit': fit, 'sections': sections}


def compile_image(card, copy, *, ratio='1:1', presets=None, brands=(), observed_extra=(), palette=None,
                  format_rules=None, hero=None):
    copy = dict(copy or {})
    for key, value in copy.items():
        for text in _as_strings(value):
            if not isinstance(text, str):
                raise CardError('copy value must be a string: ' + str(key))
            if '"' in text:
                raise CardError('copy value contains a double quote: ' + str(key))
    typography = card.get('typography') or []
    if not copy.get('headline') and (typography or copy):
        raise CardError('headline copy is required')
    return _build(card, copy, ratio=ratio, presets=presets, brands=brands,
                  observed_extra=observed_extra, palette=palette, template=False,
                  format_rules=format_rules, caps=(format_rules or {}).get('caps'), hero=hero)


def compile_template(card, *, ratio='1:1', presets=None, brands=(), observed_extra=(), palette=None):
    result = _build(card, {}, ratio=ratio, presets=presets, brands=brands,
                    observed_extra=observed_extra, palette=palette, template=True)
    return {'prompt': result['prompt'], 'slots': slots(card)}


def bank_copy(hook_id, *, sub=None, cta=None, body=None, presets=None):
    if presets is None:
        from prompt_builder import load_presets
        presets = load_presets()
    hook = next((item for item in presets['hooks'] if item.get('id') == hook_id), None)
    if hook is None or not hook.get('use', True) or hook.get('status') == 'draft' or hook.get('route') == 'wall_text':
        raise CardError('hook is not available in the bank: ' + str(hook_id))
    from copy_bank import fragments
    bank = fragments(presets)
    for name, value in (('sub', sub), ('cta', cta)):
        if value is not None and value not in bank:
            raise CardError('text is not in the bank: ' + str(value))
    for value in (body if isinstance(body, list) else [body]):
        if value is not None and value not in bank:
            raise CardError('text is not in the bank: ' + str(value))
    copy = {'headline': hook['text']}
    if sub is not None:
        copy['subhead'] = sub
    if cta is not None:
        copy['cta'] = cta
    if body is not None:
        copy['body'] = body
    return copy
