"""Lesson 8 only: exact slices, natural boundaries and two independent clocks."""
import math
import re

WORD = re.compile(r"[^\W_]+(?:['’\-][^\W_]+)*", re.UNICODE)
TABLE = ((7, 3), (9, 4), (12, 5), (14, 6), (16, 7), (19, 8), (21, 9), (24, 10))
WEAK_END = set('a an the to of in on at for with by from and or but is are was were be been can could should would will have has had do does not'.split())


def words(text):
    return len(WORD.findall(text))


def kling_duration(count, vocalization=0):
    if type(count) is not int or count < 1 or type(vocalization) not in (int, float) or not math.isfinite(vocalization) or vocalization < 0:
        raise ValueError('positive word count and nonnegative vocalization duration required')
    base = next((duration for limit, duration in TABLE if count <= limit), None)
    if base is None or math.ceil(base + vocalization) > 10:
        raise ValueError('lesson 8 Kling exceeds 24 words / 10 seconds; split exact speech')
    return math.ceil(base + vocalization)


def seedance_duration(text, delivery='natural', lead=0.75, tail=0.75):
    rates = {'reflective': 1.8, 'natural': 2.1, 'energetic': 2.4}
    if delivery not in rates or not (0.5 <= lead <= 1 and 0.5 <= tail <= 1):
        raise ValueError('Seedance requires known delivery and 0.5–1 second entrance/exit')
    duration = max(4, math.ceil(words(text) / rates[delivery] + lead + tail))
    if duration > 15:
        raise ValueError('Seedance speech exceeds 15 seconds; split, never accelerate')
    return dict(duration=duration, speech_start=lead, speech_end=round(lead + words(text) / rates[delivery], 3),
                wps=rates[delivery], tail=tail)


def boundary_kind(text, offset):
    left, right = text[:offset].rstrip(), text[offset:].lstrip()
    if not right:
        return 'end'
    bare = left.rstrip('\"”»)]’\'')
    # A period in an abbreviation is not a sentence boundary (U.S., Dr., e.g.).
    abbreviation = re.search(r'(?:\b(?:[A-Za-z]\.){2,}|\b(?:Mr|Mrs|Ms|Dr|Prof|St|vs|etc)\.)$', bare, re.I)
    if not abbreviation and re.search(r'(?:[.!?。！？…])$', bare):
        return 'sentence'
    if re.search(r'[;,，；—–:]$', left):
        return 'clause'
    # A conjunction introduces a spoken clause; do not break the product name.
    if right.split()[0].lower() in {'and', 'but', 'because', 'while', 'when', 'then', 'so', 'which', 'и', 'но', 'когда'}:
        last = WORD.findall(left)
        if last and last[-1].lower() not in WEAK_END:
            return 'clause'
    return None


def split_exact(text, limit=24, fits=None):
    """Dynamic programming chooses complete sentences, then clauses; never N-word chopping.

    Trailing whitespace belongs to the preceding slice. An indivisible overlong
    clause fails with a request for approved punctuation/adaptation, never lost text.
    """
    if not isinstance(text, str) or not text.strip() or words(text) == 0:
        raise ValueError('exact spoken text required')
    cuts = [0] + [m.end() for m in re.finditer(r'\s+', text) if boundary_kind(text, m.end())]
    if cuts[-1] != len(text):
        cuts.append(len(text))
    best = {len(text): (0, [])}
    for start in reversed(cuts[:-1]):
        options = []
        for end in cuts:
            if end <= start or end not in best:
                continue
            piece = text[start:end]
            count = words(piece)
            if not 0 < count <= limit or (fits and not fits(piece)):
                continue
            # Prefer sentence endings, avoid a tiny last chunk, prefer 6–8 s parts.
            penalty = 100 + (0 if boundary_kind(text, end) in ('sentence', 'end') else 8)
            penalty += max(0, 5-count)*12 + abs(17-count)*0.15
            score, rest = best[end]
            options.append((penalty + score, [(start, end), *rest]))
        if options:
            best[start] = min(options, key=lambda row: row[0])
    if 0 not in best:
        raise ValueError('no natural clause boundary fits; approve a split/adaptation, exact speech was not shortened')
    result = [text[start:end] for start, end in best[0][1]]
    if ''.join(result) != text:
        raise ValueError('lossless split invariant failed')
    return result


def split_speech(speech, models, fits=None):
    mode = speech.get('mode')
    if mode not in ('short', 'split', 'voiceover', 'mixed'):
        raise ValueError('speech mode: short / split / voiceover / mixed')
    rows = speech.get('segments')
    if not isinstance(rows, list) or not rows:
        raise ValueError('exact ordered speech segments required')
    source = speech.get('text')
    if not isinstance(source, str) or ''.join(r.get('text', '') for r in rows) != source:
        raise ValueError('speech segments do not reconstruct the exact source')
    kling = any(m.startswith('kling') for m in models)
    limit = 24 if kling else math.floor((15 - 1.5) * {'reflective': 1.8, 'natural': 2.1, 'energetic': 2.4}.get(speech.get('delivery', 'natural'), 0))
    out, offset = [], 0
    for i, row in enumerate(rows):
        delivery = row.get('delivery')
        if delivery not in ('ON CAMERA', 'VOICEOVER'):
            raise ValueError('every segment needs ON CAMERA or VOICEOVER')
        if mode != 'mixed' and delivery != ('VOICEOVER' if mode == 'voiceover' else 'ON CAMERA'):
            raise ValueError('segment contradicts the selected speech mode')
        if i:
            boundary = boundary_kind(source, offset)
            if delivery != rows[i-1]['delivery'] and boundary != 'sentence':
                raise ValueError('cannot change delivery mid-sentence')
            if boundary not in ('sentence', 'clause'):
                raise ValueError('segment ends without a natural phrase boundary')
        for piece in split_exact(row['text'], limit, (lambda t: fits(t, row)) if fits else None):
            part = dict(number=len(out)+1, text=piece, start=offset, end=offset+len(piece), role=row['role'], delivery=delivery,
                        mouth='speaking' if delivery == 'ON CAMERA' else 'closed', timings={})
            if kling:
                vocalization = speech.get('vocalization_seconds', 0) if not out else 0
                part['timings']['kling'] = dict(duration=kling_duration(words(piece), vocalization), speech_start=vocalization,
                                                vocalization_seconds=vocalization)
            if 'seedance_2_0' in models:
                part['timings']['seedance'] = seedance_duration(piece, speech.get('delivery', 'natural'))
            out.append(part)
            offset += len(piece)
    if mode == 'short' and len(out) != 1:
        raise ValueError('short line does not fit; explicitly select split mode')
    if ''.join(p['text'] for p in out) != source:
        raise ValueError('speech reconstruction failed')
    return out
