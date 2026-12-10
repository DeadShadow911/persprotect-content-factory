"""Explicit production controls, separate from creative variation axes."""
import copy
import hashlib
import json
import re
from functools import lru_cache

DEFAULTS = dict(prompt_rev=2, disclosure='omit', refs=[])


def controls(presets):
    return copy.deepcopy(presets.get('_production', DEFAULTS))


def request_key(item):
    return (item['prompt'], item.get('model'), tuple((r['sha256'], r['role']) for r in item.get('refs', [])))


def configure(presets, prompt_rev=None, disclosure=None, refs=None, parent=None):
    source = (parent or {}).get('effective_snapshot') or parent or {}
    rev = prompt_rev if prompt_rev is not None else source.get('prompt_rev', 1) if parent else 2
    mode = disclosure or source.get('disclosure', 'omit')
    if rev not in (1, 2, 3) or mode not in ('omit', 'allow'):
        raise ValueError('invalid prompt revision or disclosure')
    result = dict(presets)
    result['_like_parent'] = copy.deepcopy(parent)
    result['_disclosure_explicit'] = disclosure is not None
    # A fieldless historical parent keeps its authored labels, but does not gain
    # the explicit allow permission required by delivery QA.
    result['_preserve_legacy_labels'] = bool(parent and rev == 1 and 'disclosure' not in source and disclosure is None
                                             and any(not label.startswith('Source:') for label in source.get('copy', {}).get('labels', [])))
    result['_production'] = dict(prompt_rev=rev, disclosure=mode,
                                 refs=copy.deepcopy(refs if refs is not None else source.get('refs', [])))
    return result


def cli_controls(a, presets, parent=None):
    from refs import resolve
    values, grid = getattr(a, 'ref', None), getattr(a, 'grid_style_ref', None)
    refs = resolve(values, grid, presets) if values or grid else None
    return configure(presets, getattr(a, 'prompt_rev', None), getattr(a, 'disclosure', None), refs, parent)


def add_arguments(parser, refs=True, disclosure=True):
    if disclosure:
        parser.add_argument('--disclosure', choices=['omit', 'allow'], help='allow explicitly restores template disclosure; default omit')
    if refs:
        parser.add_argument('--ref', action='append', help='R001[:layout|style|identity]; repeat up to 3 images')
        parser.add_argument('--grid-style-ref', help='explicit grid reference image, e.g. G01 or G02')
        parser.add_argument('--prompt-rev', type=int, choices=[1, 2, 3], help='prompt revision; explore 3, ordinary plans 2, follow-ups inherit')


@lru_cache(maxsize=8192)
def normalize(text):
    from textcheck import token_key
    # Join only an explicit end-of-line hyphen, never independent copy fields.
    text = re.sub(r'(?<=\w)[-\u00ad\u2010]\s*\n\s*(?=\w)', '', str(text))
    text = re.sub(r'(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])', ' ', text)
    words = ' '.join(token_key(w) for w in re.findall(r'[^\W_]+', text.casefold()))
    return re.sub(r'\ba i\b', 'ai', words)


def ocr_groups(value):
    """Each OCR result is one image/frame; never merge different result records."""
    for lines, _ in _ocr_records(value):
        yield lines


def _ocr_records(value, expected=None):
    if isinstance(value, dict):
        expected = value.get('expected', expected)
        lines = value.get('ocr_lines')
        if isinstance(lines, list) and all(isinstance(s, str) for s in lines):
            yield lines, expected
        for key, child in value.items():
            if key != 'ocr_lines':
                yield from _ocr_records(child, expected)
    elif isinstance(value, list):
        for child in value:
            yield from _ocr_records(child, expected)


def visible_policy_version(guardrails=None):
    if guardrails is None:
        from prompt_builder import load_presets
        guardrails = load_presets()['guardrails']
    phrases = sorted({normalize(s) for s in guardrails.get('forbidden_visible', [])})
    sha = hashlib.sha256(json.dumps(phrases, ensure_ascii=False).encode('utf-8')).hexdigest()
    return 'forbidden-visible-v3:' + sha


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from strings(v)


@lru_cache(maxsize=16384)
def _ocr_similarity(a, b):
    from textcheck import similarity
    # I/l confusion is local to disclosure detection, never numeric/copy QA.
    return similarity(a.replace('l', 'i'), b.replace('l', 'i'))


@lru_cache(maxsize=8192)
def _contains_phrase(text, phrase):
    if phrase.replace(' ', '') in text.replace(' ', ''):
        return True
    actual, wanted = text.split(), phrase.split()
    for start in range(len(actual) - len(wanted) + 1):
        scores = [_ocr_similarity(a, b) for a, b in zip(actual[start:], wanted)]
        if min(scores) >= .75:
            return True
    return False


def _extra_ocr(lines, expected):
    """Subtract each expected occurrence once; preserve all remaining word order."""
    wanted = normalize(' '.join(strings(expected))).split()
    actual = normalize('\n'.join(lines)).split()
    # Exact matches first, so an OCR typo cannot consume a later exact word.
    remaining = []
    for word in actual:
        if word in wanted:
            wanted.remove(word)
        else:
            remaining.append(word)
    extras = []
    for word in remaining:
        best = max(wanted, key=lambda w: _ocr_similarity(w, word), default='')
        if best and _ocr_similarity(best, word) >= .75:
            wanted.remove(best)
        else:
            extras.append(word)
    return ' '.join(extras)


def forbidden_text(item, guardrails, *texts):
    if item.get('disclosure') == 'allow':
        return []
    normalized = {normalize(t) for text in texts for t in strings(text)}
    for text in texts:
        for lines, expected in _ocr_records(text):
            for width in (2, 3):
                normalized.update(normalize('\n'.join(lines[i:i + width]))
                                  for i in range(len(lines) - width + 1))
            expected = expected if expected is not None else item.get('copy')
            if expected:
                normalized.add(_extra_ocr(lines, expected))
    return [phrase for phrase in guardrails.get('forbidden_visible', [])
            if any(_contains_phrase(t, normalize(phrase)) for t in normalized)]


def check_submission(items, guardrails):
    """Refuse the whole batch before quota, recovery, journal or executor calls."""
    from prompt_builder import GuardrailError
    blocked = [f"{it['id']}: {', '.join(hits)}" for it in items
               if (hits := forbidden_text(it, guardrails, it.get('copy', {}), it.get('prompt', '')))]
    if blocked:
        raise GuardrailError('forbidden_text: ' + '; '.join(blocked)
                             + '; re-plan with --prompt-rev 2 or explicitly authorize --disclosure allow')


def text_qa_policy(item, checked, *visible, require_evidence=False):
    from prompt_builder import load_presets
    guardrails = load_presets()['guardrails']
    checked = dict(checked or {})
    hits = forbidden_text(item, guardrails, checked, *visible)
    checked['visible_policy_version'] = visible_policy_version(guardrails)
    if hits:
        checked = dict(checked, status='FAIL', forbidden_text=hits,
                       issues=list(checked.get('issues', [])) + ['forbidden_text'])
    elif require_evidence and str(checked.get('status', '')).upper() == 'PASS' and not list(ocr_groups(checked)):
        checked.update(status='UNVERIFIED', policy_reason='saved OCR unavailable; repeat text QA')
    return checked
