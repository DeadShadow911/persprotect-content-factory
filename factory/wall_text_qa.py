"""Full decode, strict repeated OCR, mobile DOM and time-sampled pixel QA.

Only real default dependencies can emit live PASS. Injected test results retain
their assertions but cannot authorize a verdict or export of a rendered file.
"""
from fractions import Fraction
from collections import Counter
from pathlib import Path
import math
import re
import subprocess

from core import read_json, write_json, state_lock
from anim_compile import Refusal, digest, file_hash
from wall_text import ROOT, local, preset, emoji_spans, validate_spec, load_pack
from wall_text_render import layout_issues


def sample_times(spec, root=ROOT):
    c = spec['canvas']
    last = c['duration_s'] - 1/c['fps']
    return [round(last*f*c['fps'])/c['fps'] for f in preset(root)['sample_fractions']]


def technical(spec, info, decode):
    issues = []
    c = spec['canvas']
    videos = [s for s in info.get('streams', []) if s.get('codec_type') == 'video']
    audios = [s for s in info.get('streams', []) if s.get('codec_type') == 'audio']
    if len(videos) != 1:
        return ['one_video_stream_required']
    v = videos[0]
    for k, wanted in dict(codec_name='h264', pix_fmt='yuv420p', width=1080, height=1920, sample_aspect_ratio='1:1').items():
        if v.get(k) != wanted:
            issues.append('video_' + k)
    try:
        if Fraction(v['avg_frame_rate']) != c['fps'] or Fraction(v['r_frame_rate']) != c['fps']:
            issues.append('video_fps')
        if abs(float(info['format']['duration']) - c['duration_s']) > 1/c['fps']+1e-6:
            issues.append('video_duration')
        if int(v['nb_read_frames']) != round(c['duration_s']*c['fps']):
            issues.append('video_frame_count')
    except (KeyError, ValueError, ZeroDivisionError):
        issues.append('video_timing_evidence_missing')
    if spec['audio'] != 'none' or audios:
        issues.append('unexpected_audio')
    if (not decode or not decode.get('ok') or not decode.get('blank_verified') or
            decode.get('blank_frames') or not decode.get('faststart')):
        issues.append('full_decode_required')
    return issues


def ocr_tokens(value, source):
    """No fuzzy spelling, ASCII folding, dictionary replacement or token loss.

    Sentence punctuation is not a word. An OCR dash/bullet at a word edge is
    noise only when absent from the source; source hyphenated words stay joined.
    Unicode letters are retained, so `cafrbecomeä` cannot turn into `can become`.
    """
    for e in reversed(emoji_spans(value)):
        value = value[:e['start']] + value[e['end']:]
    value, source = value.replace('’', "'").casefold(), source.replace('’', "'").casefold()
    for symbol in '•·|—–‐‑−-':
        if symbol not in source:
            value = value.replace(symbol, ' ')
    joiners = "'" + ''.join(c for c in '-‐‑–—' if c in source)
    return re.findall(r"[^\W_]+(?:[" + re.escape(joiners) + r"][^\W_]+)*|[#•·|—–‐‑−-]", value)


def text_issues(text, lines):
    if lines is None:
        return ['ocr_unavailable']
    # Equality of the complete sequence, not containment or fuzzy similarity:
    # extras, omissions, duplicates and changed numbers are all failures.
    actual = '\n'.join(lines)
    issues = [] if ocr_tokens(text, text) == ocr_tokens(actual, text) else ['paragraph_ocr_mismatch']
    if '#' in actual:
        issues.append('extra_hashtag')
    return issues


def dropout(wanted, actual, clipped=False):
    """A prefix is a dropout only with separately verified edge geometry."""
    at = 0
    for index, token in enumerate(actual):
        while at < len(wanted):
            expected = wanted[at]
            at += 1
            if token == expected or (clipped and index == len(actual)-1 and expected.startswith(token) and token.isalpha()):
                break
        else:
            return False
    return True


def clipped_token(attempt, expected, tolerance):
    raw = attempt.get('raw_ocr')
    if not isinstance(raw, dict) or raw.get('schema') != 'windows.ocr-geometry/v1':
        return None
    try:
        words = [word for line in raw['lines'] for word in line['words']]
        word = words[-1]
        actual = ocr_tokens('\n'.join(attempt['ocr_lines']), expected)
        if ocr_tokens(word['text'], expected) != actual[-1:]:
            return None
        x, y, w, h = word['bbox']
        width, height = raw['width'], raw['height']
        if (all(math.isfinite(n) for n in (x,y,w,h,width,height)) and
                0 <= x < width and 0 <= y < height and w > 0 and h > 0 and
                x+w <= width+tolerance and y+h <= height+tolerance and
                (abs(width-x-w) <= tolerance or abs(height-y-h) <= tolerance)):
            return dict(bbox=word['bbox'], image_size=[width,height], tolerance_px=tolerance)
    except (KeyError, IndexError, TypeError, ValueError):
        pass
    return None


def token_deviations(wanted, actual):
    """Minimum-edit token alignment; no spelling guesses or whole-line voting.

    Insertions are anchored AFTER an expected position (-1 means before the
    first word). Count a kind/position once per attempt even for a long span.
    Prefer surplus inserts/deletes on ties, retaining duplicate-word anchors
    when a later word was also misread. A duplicate is also an insertion.
    Replacement events are (kind, position, token); the others (kind, position).
    """
    n, m = len(wanted), len(actual)
    cost = [[0]*(m+1) for _ in range(n+1)]
    for i in range(n, -1, -1):
        for j in range(m, -1, -1):
            if i == n: cost[i][j] = m-j
            elif j == m: cost[i][j] = n-i
            elif wanted[i] == actual[j]: cost[i][j] = cost[i+1][j+1]
            else: cost[i][j] = 1+min(cost[i+1][j+1], cost[i+1][j], cost[i][j+1])
    events, i, j = set(), 0, 0
    while i < n or j < m:
        if i < n and j < m and wanted[i] == actual[j]:
            i += 1; j += 1
            continue
        insert = j < m and cost[i][j] == 1+cost[i][j+1]
        delete = i < n and cost[i][j] == 1+cost[i+1][j]
        replace = i < n and j < m and cost[i][j] == 1+cost[i+1][j+1]
        if insert and (i == n or m-j > n-i or not replace and not delete):
            events.add(('insert', i-1))
            if i and actual[j] == wanted[i-1]: events.add(('duplicate', i-1))
            j += 1
        elif delete and (j == m or n-i > m-j or not replace):
            events.add(('delete', i)); i += 1
        else:
            # The misread token is part of the event: two families reading the
            # same wrong word is evidence; `now` and `Kow` for `how` is OCR noise.
            events.add(('replace', i, actual[j])); i += 1; j += 1
    return events


def junk_token(token):
    """Photo texture read by one family: up to three characters, or a letter-digit
    mix (`-3kn`, `-4Vm` in the live test 02.11). A real word or `#` is never junk."""
    letters = sum(c.isalpha() for c in token)
    digits = sum(c.isdigit() for c in token)
    return token != '#' and (len(token) <= 3 or (letters > 0 and digits > 0 and letters + digits == len(token)))


def spacing_only(wanted, actual):
    """The same letters in the same order, only the gaps differ: `ifa scam` for `if a scam`.

    OCR decides gaps by distance, and the renderer writes the spaces from the exact text, so
    this is a correct reading. Any changed, added or lost letter stays a misread."""
    return bool(wanted) and wanted != actual and ''.join(wanted) == ''.join(actual)


def reconcile_ocr(expected, attempts, root=ROOT, junk_allowed=False):
    """PASS = exact reads from `ocr_min_exact` independent families, and no wrong
    reading repeated across that many families. Different single misreads of one
    word are noise: the live test 29.10 failed on `now` / `Kow` for `how` while
    three other attempts of two families read the line exactly. A reading that
    differs only in gaps counts as exact (see spacing_only; live 02.11).

    `junk_allowed` applies only to an expected-empty region (outside the text
    lines): a texture-like token (see junk_token) from a single family stays noise. Clip checks
    keep the default: any token forbids claiming a clip has no text.
    """
    p = preset(root)
    minimum = p['ocr_min_exact']
    wanted = ocr_tokens(expected, expected)
    families = {variant: family for family, variants in p['ocr_variant_families'].items() for variant in variants}
    exact, alternatives, clipped = [], [], []
    deviations, count_deviations = {}, {}
    wanted_counts = Counter(wanted)
    for a in attempts:
        if a['ocr_lines'] is None or a.get('error'):
            continue
        actual = ocr_tokens('\n'.join(a['ocr_lines']), expected)
        if not text_issues(expected, a['ocr_lines']) or (spacing_only(wanted, actual) and '#' not in '\n'.join(a['ocr_lines'])):
            exact.append(a)
            continue
        # Only the final word may be clipped. A subsequence cannot establish
        # that every earlier word (and its multiplicity) was actually read.
        prefix = (bool(wanted) and len(actual) == len(wanted) and actual[:-1] == wanted[:-1] and
                  actual[-1] != wanted[-1] and actual[-1].isalpha() and wanted[-1].startswith(actual[-1]))
        edge = clipped_token(a, expected, p['ocr_edge_tolerance_px']) if prefix else None
        if edge:
            clipped.append(dict(variant=a['variant'], geometry=edge))
            continue
        alternatives.append((a['variant'], tuple(actual)))
        deviations[a['variant']] = token_deviations(wanted, actual)
        actual_counts = Counter(actual)
        # A misread word is not an absent word: `missing` votes only when the
        # attempt lost tokens overall. Surplus always votes (duplicates, extras).
        lost = len(actual) < len(wanted)
        count_deviations[a['variant']] = {
            ('surplus' if actual_counts[token] > wanted_counts[token] else 'missing', token)
            for token in wanted_counts.keys() | actual_counts.keys()
            if actual_counts[token] > wanted_counts[token] or (lost and actual_counts[token] < wanted_counts[token])}
    counts = Counter(tokens for _, tokens in alternatives)
    def family_votes(events_by_variant):
        votes = {}
        for variant, events in events_by_variant.items():
            for event in events:
                votes.setdefault(event, set()).add(families.get(variant))
        return votes
    votes = family_votes(deviations)
    repeated = {event for event, voters in votes.items() if len(voters) >= minimum}
    count_votes = family_votes(count_deviations)
    repeated_counts = {event for event, voters in count_votes.items() if len(voters) >= minimum}
    def empty_noise(variant, tokens):
        if not junk_allowed or not all(junk_token(token) for token in tokens):
            return False
        return not any(families.get(other) != families.get(variant) and set(found) & set(tokens)
                       for other, found in alternatives)
    conflicts = [v for v, tokens in alternatives if deviations[v] & repeated or
                 count_deviations[v] & repeated_counts or (not wanted and not empty_noise(v, tokens))]
    noise = [dict(variant=v, tokens=list(tokens)) for v, tokens in alternatives if v not in conflicts]
    issues = ['ocr_conflict'] if conflicts else []
    if any(a['variant'] not in families for a in attempts):
        issues.append('ocr_variant_unknown')
    exact_families = {families.get(a['variant']) for a in exact}
    if wanted and len(exact_families) < minimum:
        issues.append('paragraph_ocr_mismatch')
    # Every required transform/recognition must succeed for this region.
    if any(a['ocr_lines'] is None or a.get('error') for a in attempts):
        issues.append('ocr_unavailable')
    if not attempts or not any(a['ocr_lines'] is not None for a in attempts):
        issues = ['ocr_unavailable']
    return dict(status='FAIL' if issues else 'PASS', issues=issues, conflicts=conflicts,
                recovered=bool(not issues and (clipped or any(a['ocr_lines'] is not None and
                    ocr_tokens('\n'.join(a['ocr_lines']), expected) != wanted and
                    dropout(wanted, ocr_tokens('\n'.join(a['ocr_lines']), expected)) for a in attempts))),
                exact_count=len(exact), exact_families=sorted(f for f in exact_families if f is not None),
                ocr_min_exact=minimum, noise=noise, clipped_tokens=clipped,
                position_deviations=[dict(kind=event[0], position=event[1], **({'token':event[2]} if len(event)>2 else {}),
                    count=len(voters), families=sorted(f for f in voters if f is not None),
                    variants=[v for v, events in deviations.items() if event in events])
                    for event, voters in sorted(votes.items(), key=lambda row: tuple(map(str,row[0])))],
                token_count_deviations=[dict(kind=kind, token=token, count=len(voters),
                    families=sorted(f for f in voters if f is not None),
                    variants=[v for v, events in count_deviations.items() if (kind,token) in events])
                    for (kind,token), voters in sorted(count_votes.items())],
                alternatives=[dict(tokens=list(tokens), count=count) for tokens, count in counts.items()],
                ocr_variant=exact[0]['variant'] if exact else None, ocr_attempts=attempts,
                retry_used=len(attempts)>1)


def read_crop(file, expected, engine, runner, root=ROOT):
    from wall_text_ocr import OCRBatch
    batch = OCRBatch(runner, engine, root)
    result = batch.add(file, expected)
    batch.finish()
    return result


def paragraph_ocr(file, text, layout, engine, runner, root=ROOT, batch=None):
    """Read tight DOM line boxes; audit every pixel outside their union."""
    import static_edit_pixels as P
    from wall_text_ocr import OCRBatch
    standalone = batch is None
    batch = batch if batch is not None else OCRBatch(runner, engine, root)
    image = P.read(file)
    w, h, pixels = image
    scale = w/1080
    lines, texts = layout.get('lines', []), layout.get('line_texts', [])
    if not lines or len(lines) != len(texts) or ' '.join(' '.join(texts).split()) != ' '.join(text.split()):
        return dict(status='FAIL', issues=['dom_line_text_changed'], lines=[], extra=None)
    margin = preset(root)['ocr_line_padding_em'] * layout['nominal_font_px']
    results, boxes = [], []
    masked = bytearray(pixels)
    for index, (expected, (x,y,bw,bh)) in enumerate(zip(texts, lines)):
        left, right = max(0, math.floor((x-margin)*scale)), min(w, math.ceil((x+bw+margin)*scale))
        top, bottom = max(0, math.floor((y-margin)*scale)), min(h, math.ceil((y+bh+margin)*scale))
        # Adjacent baselines can be closer than two expanded glyph boxes.
        if index:
            a = lines[index-1]
            top = max(top, round((a[1]+a[3]+y)/2*scale))
        if index+1 < len(lines):
            bottom = min(bottom, round((y+bh+lines[index+1][1])/2*scale))
        if right <= left or bottom <= top:
            return dict(status='FAIL', issues=['ocr_crop_geometry'], lines=results, extra=None)
        crop = file.with_name(file.stem+f'.line-{index}.png')
        box = [left, top, right-left, bottom-top]
        boxes.append(box)
        P.write(crop, P.crop(image, box))
        checked = batch.add(crop, expected, source=file, box=box)
        checked['box'] = box
        results.append(checked)
        for yy in range(top, bottom):
            masked[(yy*w+left)*4:(yy*w+right)*4] = bytes([0,0,0,255])*(right-left)
    outside = file.with_name(file.stem+'.outside.png')
    P.write(outside, (w, h, masked))
    extra = batch.add(outside, '', junk_allowed=True)
    result = dict(status='UNVERIFIED', issues=['ocr_pending'], lines=results, extra=extra,
                  masked_boxes=boxes, frame_sha256=file_hash(file))
    def finish():
        issues = [i for row in results for i in row['issues']]
        if extra['status'] != 'PASS': issues.append('extra_text_or_ocr_unavailable')
        result.update(status='FAIL' if issues else 'PASS', issues=sorted(set(issues)))
    batch.callbacks.append(finish)
    if standalone: batch.finish()
    return result


def provenance(spec, manifest, folder, root=ROOT):
    validate_spec(spec, root)
    from wall_text import text_sha
    folder = local(folder)
    if (manifest.get('schema') != 'persprotect.wall-text-render/v1' or manifest.get('spec_sha256') != digest(spec) or
            manifest.get('text_sha256') != text_sha(spec['text']) or manifest.get('source_sha256') != spec['background']['sha256']):
        raise Refusal('render_binding_changed')
    for field, name in (('media_sha256', 'output.mp4'), ('background_sha256', 'background.mp4'),
                        ('emoji_mask_sha256', 'emoji-mask.png'),
                        ('backdrop_sha256', 'backdrop.png'), ('layer_sha256', 'layer.png'),
                        ('mask_sha256', 'glyph-mask.png'), ('layout_sha256', 'layout.json')):
        if not (folder/name).is_file() or manifest.get(field) != file_hash(folder/name):
            raise Refusal('render_file_changed', name)
    return True


def luminance(rgb):
    c = [v/255/12.92 if v/255 <= .04045 else ((v/255+.055)/1.055)**2.4 for v in rgb[:3]]
    return .2126*c[0] + .7152*c[1] + .0722*c[2]


def percentile_value(values, percentile):
    ordered = sorted(values)
    return ordered[math.floor((len(ordered)-1)*percentile)] if ordered else 0


def contrast(image, mask, boxes, minimum, percentile=.1, background=None, backdrop=None, darken=0):
    """Per-line lower-decile glyph/adjacent-background contrast, actual pixels.

    Shadow uses decoded background + rendered local backdrop UNDER each glyph.
    Other styles sample the supporting stroke/box around glyphs. Both aggregate
    the low percentile, including neighbors; never the mean or best neighbor.
    """
    w, h, pixels = image
    if mask[:2] != (w, h):
        return dict(status='FAIL', issues=['contrast_mask_dimensions'])
    if background and (background[:2] != (w,h) or backdrop is None or backdrop[:2] != (w,h)):
        return dict(status='FAIL', issues=['contrast_background_dimensions'])
    alpha = mask[2]
    rows = []
    for x, y, bw, bh in boxes:
        ratios = []
        for yy in range(max(1, math.ceil(y)), min(h-1, math.floor(y+bh)), 3):
            for xx in range(max(1, math.ceil(x)), min(w-1, math.floor(x+bw)), 3):
                pos = (yy*w+xx)*4
                if alpha[pos+3] < 230:
                    continue
                fg = luminance(pixels[pos:pos+3])
                if background:
                    a = backdrop[2][pos+3]/255
                    bg = luminance([backdrop[2][pos+c]*a + background[2][pos+c]*(1-darken)*(1-a) for c in range(3)])
                    ratios.append((max(fg,bg)+.05)/(min(fg,bg)+.05))
                    continue
                neighbors = []
                # Nearest non-glyph ring measures the actual stroke/box. A
                # distant sample beyond a black outline is not its supporting
                # background; choosing the darkest distant neighbor is wrong too.
                for radius in range(1, 9):
                    for dx, dy in ((0,radius),(0,-radius),(radius,0),(-radius,0),
                                   (radius,radius),(radius,-radius),(-radius,radius),(-radius,-radius)):
                        nx, ny = xx+dx, yy+dy
                        if not (0 <= nx < w and 0 <= ny < h):
                            continue
                        q = (ny*w+nx)*4
                        if alpha[q+3] > 15:
                            continue
                        bg = luminance(pixels[q:q+3])
                        neighbors.append((max(fg, bg)+.05)/(min(fg, bg)+.05))
                    if neighbors:
                        break
                if neighbors:
                    ratios.append(percentile_value(neighbors, percentile))
        rows.append(percentile_value(ratios, percentile))
    return dict(status='PASS' if rows and min(rows) >= minimum else 'FAIL', per_line=rows, minimum=minimum,
                percentile=percentile, background_method='under_glyph' if background else 'glyph_ring')


def emoji_pixels(text, image, layer, under, regions, darken, glyph=None):
    expected = [e['text'] for e in emoji_spans(text)]
    if [e['text'] for e in regions] != expected:
        return ['emoji_region_missing']
    if not expected:
        return []
    glyph = glyph or layer
    if image[:2] != layer[:2] or image[:2] != under[:2] or image[:2] != glyph[:2]:
        return ['emoji_dimensions']
    w, h, frame = image
    overlay, bg = layer[2], under[2]
    issues = []
    for region in regions:
        x, y, bw, bh = region['box']
        count = mismatch = 0
        for yy in range(max(0, math.ceil(y)), min(h, math.floor(y+bh))):
            for xx in range(max(0, math.ceil(x)), min(w, math.floor(x+bw))):
                q = (yy*w+xx)*4
                a = overlay[q+3]/255
                if a < .85 or glyph[2][q+3] < 220:
                    continue
                wanted = [overlay[q+c]*a + bg[q+c]*(1-darken)*(1-a) for c in range(3)]
                count += 1
                mismatch += max(abs(frame[q+c]-wanted[c]) for c in range(3)) > 55
        if count < 12 or mismatch/max(1, count) > .15:
            issues.append('emoji_pixels_missing_or_changed')
    return issues


def extract(media, time, dest, runner, mobile=False, mobile_width=360):
    args = ['ffmpeg', '-v', 'error', '-ss', str(time), '-i', str(media), '-frames:v', '1']
    if mobile:
        args += ['-vf', f'scale={mobile_width}:{round(mobile_width*1920/1080)}:flags=lanczos']
    runner(args + ['-y', str(dest)])
    return dest


def qa_one(spec, folder, root=ROOT, runner=None, engine=None, prober=None):
    # Public dependency injection keeps its original UNVERIFIED semantics.
    # Only qa_batch owns and shares the internally populated evidence cache.
    return _qa_one(spec, folder, root, runner, engine, prober)


def _qa_one(spec, folder, root=ROOT, runner=None, engine=None, prober=None, ocr_cache=None):
    from anim_render import run_ffmpeg
    from anim_qa import probe, decode_evidence
    from textcheck import ocr_structured
    from wall_text_ocr import OCRBatch
    import static_edit_pixels as P
    injected = runner is not None or engine is not None or prober is not None
    runner, engine, prober = runner or run_ffmpeg, engine or ocr_structured, prober or probe
    folder = local(folder)
    manifest = read_json(folder/'render.json')
    provenance(spec, manifest, folder, root)
    live = not injected and manifest.get('live') is True
    layout = read_json(folder/'layout.json')
    issues = layout_issues(spec, layout, root)
    if spec.get('font_px') is None:
        issues.append('pack_font_unfitted')
    media = folder/'output.mp4'
    info = prober(media)
    decoded = decode_evidence(media, runner)
    issues += technical(spec, info, decoded)
    mask, layer = P.read(folder/'glyph-mask.png'), P.read(folder/'layer.png')
    checks = []
    p = preset(root)
    frames = folder/'qa-frames'
    frames.mkdir(exist_ok=True)
    batch = OCRBatch(runner, engine, root, ocr_cache)
    for n, t in enumerate(sample_times(spec, root)):
        file = extract(media, t, frames/f'{n}.png', runner)
        text_check = paragraph_ocr(file, spec['text'], layout['desktop'], engine, runner, root, batch=batch)
        frame_issues = []
        mobile = extract(media, t, frames/f'{n}-mobile.png', runner, True, p['mobile_ocr_width'])
        # It is the encoded desktop raster downscaled to a phone, so crop with
        # desktop coordinates; mobile DOM remains an independent layout gate.
        mobile_check = paragraph_ocr(mobile, spec['text'], layout['desktop'], engine, runner, root, batch=batch)
        batch.transform_frame()
        image = P.read(file)
        under = None
        if spec['style'] == 'shadow' or emoji_spans(spec['text']):
            under = extract(folder/'background.mp4', t, frames/f'{n}-under.png', runner)
        supporting = dict(background=P.read(under), backdrop=P.read(folder/'backdrop.png'),
                          darken=p['styles'][spec['style']]['darken']) if spec['style'] == 'shadow' else {}
        measured = contrast(image, mask, layout['desktop']['lines'], p['contrast_min'], p['contrast_percentile'], **supporting)
        if measured['status'] != 'PASS':
            frame_issues.append('low_contrast')
        if emoji_spans(spec['text']):
            frame_issues += emoji_pixels(spec['text'], image, layer, P.read(under), layout['desktop']['emoji'],
                                         p['styles'][spec['style']]['darken'], P.read(folder/'emoji-mask.png'))
        checks.append(dict(time_s=t, issues=frame_issues, ocr=text_check, mobile_ocr=mobile_check,
                           contrast=measured, frame_sha256=file_hash(file),
                           frame=str(file.relative_to(folder)), mobile_frame=str(mobile.relative_to(folder))))
    batch.finish()
    for check in checks:
        check['issues'] += check['ocr']['issues'] + ['mobile_'+s for s in check['mobile_ocr']['issues']]
        issues.extend(check['issues'])
    provenance(spec, manifest, folder, root)
    result = dict(status='FAIL' if issues else 'PASS' if live else 'UNVERIFIED', live=live,
                  issues=sorted(set(issues)), render_sha256=digest(manifest), samples=checks,
                  full_decode=decoded, technical=info, zones_status=spec['zones']['status'], ocr_work=batch.stats,
                  note='technical PASS is not human approval; platform overlay zones remain unverified')
    write_json(folder/'qa.json', result)
    return result


def qa_batch(batch, root=ROOT):
    b = local(batch)
    data = load_pack(b, root)
    with state_lock(b):
        results = []
        ocr_cache = {}
        for s in data['specs']:
            (b/s['id']/'verdict.json').unlink(missing_ok=True)
            try:
                result = _qa_one(s, b/s['id'], root, ocr_cache=ocr_cache)
            except (ValueError, OSError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
                result = dict(status='FAIL', live=False, issues=[str(exc)])
                write_json(b/s['id']/'qa.json', result)
            results.append(dict(id=s['id'], **result))
    status = 'FAIL' if any(r['status'] == 'FAIL' for r in results) else 'UNVERIFIED' if any(r['status'] != 'PASS' for r in results) else 'PASS'
    return dict(status=status, results=results)
