"""Small explicit vocabulary, never an implicit interpretation of a free brief."""
from copy import deepcopy
import re

DEFAULT_SHOW = 'Наблюдаемое действие без обещания результата'
DEFAULT_AVOID = 'Текст, логотипы, читаемый экран, отзыв реального клиента'
AVOID = {
    'phones': (r'\b(?:phone|phones|smartphone|smartphones)\b', 'No phones anywhere.'),
    'hands': (r'\b(?:hand|hands|finger|fingers|fingertip|fingertips|palm)\b', 'No hands anywhere.'),
    'people': (r'\b(?:person|people|demonstrator|demonstrators|human|woman|man|body|shoulders?|sleeve|cuff)\b', 'No people anywhere.'),
    'text': (r'\b(?:text|lettering|captions?|signage)\b', 'No text or lettering anywhere.'),
    'unapproved_text': (None, 'No unapproved lettering.'),
    'logos': (r'\b(?:logos?|watermarks?)\b', 'No logos anywhere.'),
    'readable_screen': (r'\b(?:readable|legible) (?:phone )?screen\b', 'Keep every screen unreadable.'),
    'real_testimonial': (None, 'Synthetic demonstration only; no customer testimonial.'),
}
SHOW = {'observable_action': '', 'sealed_blue_folder': 'sealed blue folder'}
ALIASES = {'phone':'phones', 'телефоны':'phones', 'hands':'hands', 'руки':'hands', 'люди':'people',
           'текст':'text', 'любой текст':'text', 'логотипы':'logos', 'читаемый экран':'readable_screen',
           'отзыв реального клиента':'real_testimonial', 'a sealed blue folder':'sealed_blue_folder',
           'sealed blue folder':'sealed_blue_folder', 'запечатанная синяя папка':'sealed_blue_folder'}


def normalize(b):
    result = dict(show=[], avoid=[], unresolved=[])
    for field, target, vocab in (('must_show','show',SHOW), ('must_avoid','avoid',AVOID)):
        raw = b.get(field)
        if raw == DEFAULT_SHOW and target == 'show':
            values = ['observable_action']
        elif raw == DEFAULT_AVOID and target == 'avoid':
            values = ['unapproved_text','logos','readable_screen','real_testimonial']
        elif isinstance(raw, list):
            values = raw
        elif isinstance(raw, str):
            text = raw.strip().casefold().rstrip('.')
            if text in ('none','нет','n/a','—',''):
                values = []
            elif target == 'avoid':
                text = re.sub(r'^(?:no |без )', '', text)
                text = re.sub(r' anywhere$', '', text)
                values = re.split(r'\s*(?:,|;|\band\b|\bor\b)\s*', text)
            else:
                values = [text]
        else:
            values = [raw]
        for value in values:
            key = value.strip().casefold().rstrip('.') if isinstance(value,str) else None
            key = ALIASES.get(key, key)
            if key not in vocab:
                result['unresolved'].append(dict(field=field, value=deepcopy(value)))
            elif key not in result[target]:
                result[target].append(key)
    return result


def positive_text(shot):
    fields = ('initial','action','end','framing','contact','camera','direction','prop_hand')
    return ' '.join(str(shot.get(k,'')) for k in fields) + ' ' + ' '.join(
        ' '.join(str(segment.get(k,'')) for k in fields) for segment in shot.get('sequence',[]))


def prose(value):
    if isinstance(value,dict):
        return ' '.join(prose(v) for v in value.values())
    if isinstance(value,(list,tuple)):
        return ' '.join(prose(v) for v in value)
    return value if isinstance(value,str) else ''


def prose_conflicts(value, constraints):
    text = prose(value)
    # Mask only a finite negative vocabulary, never an entire sentence: a later
    # positive instruction ("No lettering, but large text...") still conflicts.
    noun = r'(?:(?:unapproved |other |extra |readable )?(?:text|letters?|lettering|captions?|signage|logos?|watermarks?|people|objects?|phones?|hands?))\b'
    text = re.sub(r'\bno\s+'+noun+r'(?:\s*(?:,\s*(?:(?:and|or)\s+)?|(?:and|or)\s+)'+noun+r')*(?:\s+anywhere)?', '', text, flags=re.I)
    text = re.sub(r'\b(?:unreadable|illegible)\s+(?:text|lettering|(?:phone )?screen)\b', '', text, flags=re.I)
    return [key for key in constraints['avoid'] if AVOID[key][0] and
            re.search(AVOID[key][0], text, re.I)]


def conflicts(shot, constraints):
    return prose_conflicts(positive_text(shot), constraints)


def reference_conflicts(refs, constraints):
    # ignore is negative inheritance; file paths, reasons and IDs are metadata.
    return prose_conflicts([{k:r.get(k) for k in ('label','preserve','storyboard')} for r in refs], constraints)


def prepare(ideas, constraints):
    ideas = deepcopy(ideas)
    # This is a concrete supported physical prop, not arbitrary text appended to a prompt.
    if 'sealed_blue_folder' in constraints['show']:
        for s in ideas:
            if s['id'] == 'S04' and 'opaque folder' in s['initial']:
                for field in ('initial','action','end','framing'):
                    s[field] = s[field].replace('an opaque folder','a sealed blue folder').replace(
                        'the folder','the sealed blue folder').replace('half outside','partly beneath')
                s.update(initial_ru='Конверт частично лежит под запечатанной синей папкой',
                         end_ru='Конверт скрыт под запечатанной синей папкой',
                         composition_ru='Конверт и запечатанная синяя папка крупным планом')
    rejected = [s['id'] for s in ideas if conflicts(s, constraints)]
    if rejected:
        # A fixed pack cannot silently sacrifice the required count, story or risk mix.
        raise ValueError('Ограничение must_avoid несовместимо с шотами '+', '.join(rejected)+
                         '. Передайте собственные ideas без запрещённых объектов: '+', '.join(constraints['avoid']))
    return ideas


def required_for(shot, constraints):
    return [SHOW[k] for k in constraints['show'] if SHOW[k] and SHOW[k].casefold() in positive_text(shot).casefold()]


def negative(constraints):
    return ' '.join(AVOID[k][1] for k in constraints['avoid'])


def issues(plan):
    c = normalize(plan['brief'])
    result = []
    if plan['brief'].get('constraints') != c:
        result.append('constraints_changed')
    if 'text' in c['avoid'] and plan['brief']['visible_text']:
        result.append('must_avoid:text')
    result.extend('must_avoid:visual:'+key for key in prose_conflicts(plan['continuity']['visual'],c))
    b = plan['brief']
    edit = b.get('edit') or {}
    result.extend('must_avoid:edit:'+key for key in prose_conflicts(
        [edit.get('operation'),edit.get('ending_state'),b.get('text_surface') if b['visible_text'] else None],c))
    result.extend('must_avoid:reference:'+key for key in reference_conflicts(b['references'],c))
    for s in plan['shots'] + plan['ideas']:
        result.extend('must_avoid:'+key+':'+s['id'] for key in conflicts(s,c))
        if s['audio']['native']:
            audio = s['audio']
            directions = [{k:d.get(k) for k in ('speaker','language','accent','delivery')} for d in audio['dialogue']]
            directions += [audio[k] for k in ('ambience','foley','human_sounds','music')]
            result.extend('must_avoid:audio:'+key for key in prose_conflicts(directions,c))
        for entity in plan['continuity']['entities']:
            if s['id'] in entity['shots'] and (not entity['id'].startswith('PRODUCT') or b['product']['type'] != 'web_service'):
                result.extend('must_avoid:entity:'+key for key in conflicts({'initial':entity['descriptor']},c))
    for key in c['show']:
        phrase = SHOW[key]
        if phrase and not any(all(phrase.casefold() in s[k].casefold() for k in ('initial','end','framing')) for s in plan['shots']):
            result.append('must_show:'+key)
    return result
