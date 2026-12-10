"""Offline overlay QA using the optional Windows en-US OCR engine.

Extra one-character tokens and the UI glyph names below are ignored. Expected
tokens are never filtered. SCREEN copy is deliberately not expected overlay.
"""
from __future__ import annotations

import difflib
import os
import re
import subprocess
import sys
import json
import math
from pathlib import Path

try:
    from .core import EXIT_RESULTS, _batch, load_registry, now_iso, state_lock, write_json
except ImportError:
    from core import EXIT_RESULTS, _batch, load_registry, now_iso, state_lock, write_json

ENGINE = "windows.media.ocr en-US"
UI_NOISE = frozenset({"chevron", "ellipsis", "arrow", "icon", "unknown"})


def expected_strings(item):
    """Copy slots in TEXT OVERLAY order, excluding chat direction instructions."""
    copy = item.get("copy", {})
    result = []
    for key in ("hook", "sub", "explain", "bullets", "story", "cta", "labels"):
        value = copy.get(key)
        values = value if isinstance(value, list) else [value]
        for line in values:
            if line:
                if key == "story" and isinstance(value, list):
                    # Paragraph stories retain their literal copy; bubble directions
                    # are staging instructions, just as in prompt_builder.
                    paragraph = ("story paragraph:" in item.get("prompt", "")
                                 or (not item.get("prompt") and item.get("text_density") == "story"))
                    if not paragraph:
                        line = re.sub(r"^(incoming|outgoing): ", "", line)
                result.append(line)
    if copy.get("tiles"):
        result = [copy["hook"]] + [text for tile in copy["tiles"] for text in [tile["title"], *tile["lines"]]] + [copy["cta"]]
    return result


def ocr(path):
    if os.name != "nt":
        return None
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
             str(Path(__file__).with_name("ocr_windows.ps1")), "-Path", str(Path(path).resolve())],
            capture_output=True, encoding="utf-8-sig", errors="replace", timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode:
        return None
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def ocr_structured(path, language='en-US'):
    if os.name != 'nt':return None
    if not re.fullmatch(r'[a-z]{2}(?:-[A-Z]{2})?',language):raise ValueError('invalid OCR language')
    try:
        r=subprocess.run(['powershell','-NoProfile','-ExecutionPolicy','Bypass','-File',
            str(Path(__file__).with_name('ocr_windows.ps1')),'-Path',str(Path(path).resolve()),'-Structured'] +
            (['-Language',language] if language!='en-US' else []),
            capture_output=True,encoding='utf-8-sig',errors='replace',timeout=60)
        return json.loads(r.stdout) if r.returncode==0 else None
    except (OSError,subprocess.TimeoutExpired,ValueError):return None


def ocr_structured_batch(paths, manifest, language='en-US'):
    """One local PowerShell/WinRT engine for all images, with ordered evidence.

    The JSON manifest avoids Windows command-line limits. A malformed/missing
    response fails closed; individual image failures do not discard its peers.
    """
    paths = [str(Path(path).resolve()) for path in paths]
    if not paths: return []
    if not re.fullmatch(r'[a-z]{2}(?:-[A-Z]{2})?', language): raise ValueError('invalid OCR language')
    if os.name != 'nt': return [None]*len(paths)
    write_json(Path(manifest), dict(schema='windows.ocr-batch-request/v1', paths=paths))
    try:
        r = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
            str(Path(__file__).with_name('ocr_windows.ps1')), '-BatchManifest', str(Path(manifest).resolve()),
            '-Language', language], capture_output=True, encoding='utf-8-sig', errors='replace',
            timeout=max(60, len(paths)*2))
        value = json.loads(r.stdout) if r.returncode == 0 else {}
        rows = value.get('results') if isinstance(value, dict) else None
        if (not isinstance(rows, list) or value.get('schema') != 'windows.ocr-batch/v1' or
                len(rows) != len(paths) or
                any(not isinstance(row, dict) or row.get('path') != path for row, path in zip(rows, paths))):
            return [None]*len(paths)
        return [row['evidence'] if row.get('error') in (None, '') and
                valid_ocr_evidence(row.get('evidence')) else None for row in rows]
    except (OSError, subprocess.TimeoutExpired, ValueError, TypeError, AttributeError):
        return [None]*len(paths)


def valid_ocr_evidence(value):
    """Validate geometry before extracting text; malformed empty is not absence.

    Keep the legacy string/list OCR interfaces unchanged. This contract is for
    structured wall-text transport, including injected structured test evidence.
    """
    def number(n):
        return type(n) in (int, float) and math.isfinite(n)
    if (not isinstance(value, dict) or value.get('schema') != 'windows.ocr-geometry/v1' or
            value.get('error') not in (None, '') or not isinstance(value.get('lines'), list) or
            any(not number(value.get(k)) or value[k] <= 0 for k in ('width', 'height'))):
        return False
    for line in value['lines']:
        if (not isinstance(line, dict) or not isinstance(line.get('text'), str) or
                not isinstance(line.get('words'), list) or line.get('error') not in (None, '')):
            return False
        if line['text'].strip() and not line['words']:
            return False
        for word in line['words']:
            if not isinstance(word, dict) or not isinstance(word.get('text'), str):
                return False
            box = word.get('bbox')
            if (not isinstance(box, list) or len(box) != 4 or not all(number(n) for n in box) or
                    min(box[:2]) < 0 or min(box[2:]) <= 0):
                return False
        if ' '.join(line['text'].split()) != ' '.join(' '.join(w['text'] for w in line['words']).split()):
            return False
    return True


def token_key(tok):
    # The only authorized OCR pair. No numeric/monetary/critical-token folding.
    return 'ai' if tok == 'al' else tok


def evidence_lines(evidence):
    return [l['text'] for l in evidence['lines']] if isinstance(evidence,dict) else evidence


def subsequence(actual, wanted):
    it=iter(wanted)
    return all(any(v==w for w in it) for v in actual)


def compare_spatial(regions, evidence, *, scale=1):
    """Assign each OCR word once to a DOM role-line; reading order between roles is irrelevant.

    Tight expanded glyph rectangles, never a whole card/photo/rail. Orphans and
    ambiguous assignments remain conflicts even when another retry drops them.
    """
    if not isinstance(evidence,dict) or evidence.get('schema')!='windows.ocr-geometry/v1':
        return dict(status='UNVERIFIED',issues=['structured OCR geometry required'],ocr_lines=evidence_lines(evidence),
                    contradiction=False,reason='missing_geometry')
    lines=[]
    for region in regions:
        for index,line in enumerate(region.get('lines',[])):
            lines.append(dict(id=region['id'],index=index,**line,words=[]))
    if not lines:
        return dict(status='UNVERIFIED',issues=['DOM role-line boxes required'],ocr_lines=evidence_lines(evidence),contradiction=False)
    issues=[];mapping=[]
    import math
    for line in evidence.get('lines',[]):
        if not line.get('words') and tokens(line.get('text','')):
            issues.append(dict(type='missing_word_geometry',text=line['text']));continue
        for word in line.get('words',[]):
            b=word.get('bbox')
            if not isinstance(b,list) or len(b)!=4 or any(type(v) not in (float,int) or not math.isfinite(v) for v in b) or min(b[2:])<=0:
                issues.append(dict(type='invalid_word_bbox',word=word));continue
            x,y,w,h=[v/scale for v in b];box=[x,y,w,h]
            hits=[]
            for target in lines:
                tx,ty,tw,th=target['bbox'];pad=target.get('padding_px',8)
                overlap=max(0,min(x+w,tx+tw+pad)-max(x,tx-pad))*max(0,min(y+h,ty+th+pad)-max(y,ty-pad))
                if overlap/(w*h)>=.80:hits.append(target)
            if len(hits)!=1:
                issues.append(dict(type='orphan_word' if not hits else 'ambiguous_word',text=word['text'],bbox=box));continue
            target=hits[0];target['words'].append(dict(text=word['text'],bbox=box))
            mapping.append(dict(text=word['text'],bbox=box,id=target['id'],line=target['index']))
    checked=[];contradiction=bool(issues);ambiguous=False
    for line in lines:
        ordered=sorted(line['words'],key=lambda w:w['bbox'][0])
        wanted=tokens(line['text'])
        label_pair=line['id'].startswith('label_') and 'ai' in wanted
        actual=[token_key(t) if label_pair else t for word in ordered for t in tokens(word['text'])]
        conflict=not subsequence(actual,wanted)
        repeat=bool(actual) and actual!=wanted and len(set(wanted))!=len(wanted)
        contradiction|=conflict;ambiguous|=repeat
        checked.append(dict(id=line['id'],line=line['index'],bbox=line['bbox'],expected=line['text'],
                            actual=actual,tolerances=['AI↔Al'] if label_pair and any('al' in tokens(word['text']) for word in ordered) else [],
                            status='PASS' if actual==wanted else 'UNVERIFIED' if conflict or repeat else 'FAIL'))
    status='UNVERIFIED' if contradiction or ambiguous else 'PASS' if all(c['status']=='PASS' for c in checked) else 'FAIL'
    return dict(status=status,issues=issues,ocr_lines=evidence_lines(evidence),contradiction=contradiction,
                ambiguous=ambiguous,role_lines=checked,word_mapping=mapping,
                tolerances=[dict(id=c['id'],pair='AI↔Al') for c in checked if c['tolerances']])


def tokens(text):
    # Strip punctuation, retaining internal censorship stars (F*CK).
    return re.findall(r"[^\W_]+(?:\*+[^\W_]+)*", text.casefold(), re.UNICODE)


def similarity(a, b):
    # Windows frequently confuses C/G (the measured CET/GET example).
    # Apply this OCR confusion before the required 0.75 character alignment.
    if a == b:
        return 1.0
    if min(len(a), len(b)) <= 2:
        return 0.0
    return max(difflib.SequenceMatcher(None, a, b).ratio(),
               difflib.SequenceMatcher(None, a.replace("c", "g"), b.replace("c", "g")).ratio())


def compare(expected, ocr_lines):
    if ocr_lines is None:
        return {"status": "unavailable", "issues": [], "ocr_lines": None}
    if isinstance(expected, str):
        expected = [expected]
    wanted = [word for line in expected for word in tokens(line)]
    headline = len(tokens(expected[0])) if expected else 0
    actual = [word for line in ocr_lines for word in tokens(line)]
    line_numbers = [n for n, line in enumerate(ocr_lines) for _ in tokens(line)]
    # Canonicalise fuzzy pairs, then align complete word sequences (not lines).
    canonical = []
    for word in actual:
        best = max(wanted, key=lambda w: similarity(w, word), default=word)
        canonical.append(best if similarity(best, word) >= .75 else word)
    matcher = difflib.SequenceMatcher(None, wanted, canonical, autojunk=False)
    issues, missing, extra = [], [], []
    matched, headline_lines = set(), set()
    for tag, i, j, a, b in matcher.get_opcodes():
        if tag == "equal":
            matched.update(range(a, b))
            headline_lines.update(line_numbers[a + offset] for offset in range(j - i) if i + offset < headline)
        else:
            missing.extend((pos, wanted[pos]) for pos in range(i, j))
            extra.extend((pos, actual[pos], i) for pos in range(a, b))
    # OCR scans spatially: a label or CTA can precede a sibling copy slot.
    # Pair displaced words one-to-one as order issues, not lost/added words.
    displaced = []
    for lost in list(missing):
        found = next((x for x in extra if canonical[x[0]] == lost[1]
                      and not ((x[0] > 0 and actual[x[0] - 1] == x[1])
                               or (x[0] + 1 < len(actual) and actual[x[0] + 1] == x[1]))), None)
        if found is not None:
            missing.remove(lost)
            extra.remove(found)
            matched.add(found[0])
            displaced.append(lost[1])
    for pos, word in missing:
        issues.append({"type": "missing_word", "word": word,
                       "section": "headline" if pos < headline else "rest"})
    for pos, word, at in extra:
        section = "headline" if at < headline or (at == headline and line_numbers[pos] in headline_lines) else "rest"
        duplicate = word in wanted and ((pos > 0 and actual[pos - 1] == word and pos - 1 in matched)
                     or (pos + 1 < len(actual) and actual[pos + 1] == word and pos + 1 in matched)
                     or (pos > 0 and actual[pos - 1] == word))
        if duplicate:
            issues.append({"type": "duplicated_word", "word": word,
                           "section": section})
        elif len(word) > 1 and word not in UI_NOISE:
            issues.append({"type": "extra_word", "word": word,
                           "section": section})
    if displaced:
        issues.append({"type": "order", "words": sorted(set(displaced))})
    bad_head = sum(x["type"] in ("missing_word", "extra_word") and x["section"] == "headline"
                   for x in issues if "section" in x)
    bad_rest = sum(x["type"] in ("missing_word", "extra_word") and x["section"] == "rest"
                   for x in issues if "section" in x)
    failed = any(x["type"] == "duplicated_word" for x in issues) or bad_head > 0 or bad_rest > 2
    return {"status": "fail" if failed else "pass", "issues": issues, "ocr_lines": ocr_lines}


def check_item(item, path):
    if item.get('kind') == 'external_image':
        from external_images import strict_ocr
        try:
            return strict_ocr(item, path)
        except (ValueError, OSError) as exc:
            # Persist a failed recheck so an earlier approve cannot keep shipping.
            return dict(status='fail', issues=[dict(type='external_text', words=[str(exc)])],
                        ocr_lines=[], external_exact=False, checked_at=now_iso(), engine=ENGINE)
    comparison = compare_grid(item, ocr(path)) if item.get("copy", {}).get("tiles") else compare(expected_strings(item), ocr(path))
    from production import text_qa_policy
    checked = text_qa_policy(item, comparison, item.get('copy', {}), item.get('prompt', ''))
    if checked['status'] == 'FAIL':
        checked['status'] = 'fail'
        checked['issues'] = [dict(type='forbidden_text', words=checked['forbidden_text'])
                             if issue == 'forbidden_text' else issue for issue in checked['issues']]
    checked = {**checked, "checked_at": now_iso(), "engine": ENGINE}
    return retry_static(item, path, checked) if checked['status'] == 'fail' else checked


def exact_text(expected, actual):
    """Static vision equality: token normalization only, no OCR fuzzy matching."""
    return [t for s in expected for t in strict_tokens(s)] == [t for s in actual for t in strict_tokens(s)]


def strict_tokens(text):
    # Money and percentages are claims, not decorative punctuation.
    return re.findall(r"[^\W_]+(?:\*+[^\W_]+)*|[$%]", text.casefold(), re.UNICODE)


def recoverable_ocr(expected, actual):
    if actual is None:
        return False
    want = [t for s in expected for t in strict_tokens(s)]
    got = [t for s in actual for t in strict_tokens(s)]
    # Never let a second opinion erase duplicate words, names or numbers.
    if any(got[i] == got[i-1] and got.count(got[i]) > want.count(got[i]) for i in range(1, len(got))):
        return False
    if [t for t in got if any(c.isdigit() for c in t) or t in ('$','%')] != [t for t in want if any(c.isdigit() for c in t) or t in ('$','%')]:
        return False
    a, b = ''.join(want), ''.join(got)
    if not a or not b:
        return False
    if a == b:
        return True  # only word boundaries differ
    # An arbitrary one-letter edit can hide actual typos (CALLE) or a doubled
    # one-letter word (ISAA). Only unchanged letters with OCR joins may recover.
    return False


def grid_noise_only(first, attempts):
    """Every issue is an extra token of up to three characters that no other reading of the same image repeats.

    Live 02.11.2026: `Ioc` once, `Bloc` twice for a finger over the word Block on a phone button. A real word, a repeated
    token or a missing word stays a failure, and at least one other reading must exist."""
    others = [a['ocr_lines'] for a in attempts if a['variant'] != 'original' and a.get('ocr_lines') is not None]
    issues = first.get('issues') or []
    if not others or not issues or any(i.get('type') != 'extra_word' or len(str(i.get('word'))) > 3 for i in issues):
        return False
    seen = {t for lines in others for line in lines for t in tokens(line)}
    return not any(i['word'] in seen for i in issues)


def retry_static(item, path, first, engine=None, transform=None):
    """OCR x2 then x2+contrast; transformed files are temporary batch-local copies."""
    import tempfile
    engine = engine or ocr
    path = Path(path)
    if first.get('forbidden_text'):
        return first  # a second reading must not erase an explicit forbidden caption
    expected = expected_strings(item)
    attempts = [dict(variant='original', ocr_lines=first.get('ocr_lines'))]
    if not path.is_file():
        return dict(first, retry_used=False)
    with tempfile.TemporaryDirectory(prefix='ocr-retry-', dir=path.parent) as folder:
        for name, vf in (('x2', 'scale=iw*2:ih*2:flags=lanczos'), ('contrast_x2', 'scale=iw*2:ih*2:flags=lanczos,eq=contrast=1.5')):
            dest = Path(folder) / (name + '.png')
            try:
                if transform is not None:
                    transform(path, dest, vf)
                else:
                    r = subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-y', '-i', str(path), '-vf', vf, str(dest)],
                                       capture_output=True, timeout=60)
                    if r.returncode:
                        raise ValueError('OCR transform failed')
                lines = engine(dest)
                attempts.append(dict(variant=name, ocr_lines=lines))
            except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
                attempts.append(dict(variant=name, ocr_lines=None, error=str(exc)))
    checked = dict(first, retry_used=True, ocr_attempts=attempts)
    exact = next((a for a in attempts[1:] if a['ocr_lines'] is not None and exact_text(expected, a['ocr_lines'])), None)
    if exact and all(recoverable_ocr(expected, a['ocr_lines']) for a in attempts if a['ocr_lines'] is not None):
        checked.update(status='pass', recovered=True, recovery='ocr_retry_exact', ocr_original=first, ocr_lines=exact['ocr_lines'], issues=[])
    elif item.get('copy', {}).get('tiles') and grid_noise_only(first, attempts):
        checked.update(status='pass', recovered=True, recovery='ocr_retry_noise', ocr_original=first, issues=[],
                       noise_words=[i['word'] for i in first['issues']])
    from production import text_qa_policy
    checked = text_qa_policy(item, checked)
    if checked['status'] == 'FAIL':
        checked['status'] = 'fail'
        checked['issues'] = [dict(type='forbidden_text', words=checked.get('forbidden_text', []))
                             if issue == 'forbidden_text' else issue for issue in checked.get('issues', [])]
    return checked


def valid_recovery(item, path):
    import hashlib
    from cp_runtime import digest
    check = item.get('text_check') or {}
    if check.get('status') != 'recovered' or check.get('recovery') != 'vision_exact' or check.get('vision_extra_text') != [] or not check.get('blind'):
        return False
    try:
        return (check.get('expected_sha256') == digest(expected_strings(item)) and
                check.get('image_sha256') == hashlib.sha256(Path(path).read_bytes()).hexdigest() and
                exact_text(expected_strings(item), check.get('vision_transcript', [])))
    except OSError:
        return False


def issue_summary(check):
    return "; ".join((f"{x['word'].upper()} {x['word'].upper()}" if x["type"] == "duplicated_word"
                      else x["type"] + ": " + x.get("word", ", ".join(x.get("words", []))))
                     for x in sorted(check.get("issues", []), key=lambda x: x["type"] != "duplicated_word"))


def cmd_textcheck(a):
    b, bdir, state = _batch(a), Path(a.batch), Path(a.state)
    try:
        with state_lock(bdir), state_lock(state):
            registry = load_registry(state)
            for item in b["items"]:
                rec = registry["items"].get(item["id"])
                if rec is None or rec.get("batch_id") != b["batch_id"]:
                    continue
                if a.force or not rec.get("text_check"):
                    path = bdir / (rec.get("local_path") or "img/" + item["id"] + ".png")
                    safe = path.resolve().is_relative_to(bdir.resolve())
                    rec["text_check"] = check_item(item, path) if safe and path.is_file() else {
                        **compare(expected_strings(item), None), "checked_at": now_iso(), "engine": ENGINE}
                check = rec["text_check"]
                print(f"{item['id']} · {check['status']} · {issue_summary(check)}")
            write_json(state / "registry.json", registry)
            try:
                from .outputs import _write_approved
            except ImportError:
                from outputs import _write_approved
            _write_approved(b, bdir, registry)
    except (OSError, ValueError, TimeoutError) as exc:
        print(str(exc), file=sys.stderr)
        return EXIT_RESULTS
    try:
        from .outputs import _regenerate
    except ImportError:
        from outputs import _regenerate
    _regenerate(a, bdir)
    return 0


def compare_frame(expected, ocr_lines):
    """Video ROI contract. Exact active copy, no static UI_NOISE/fuzzy exemptions."""
    if ocr_lines is None:
        return {'status': 'UNVERIFIED', 'issues': ['Windows OCR unavailable'], 'ocr_lines': None}
    wanted = tokens(expected.replace('\\N', ' '))
    actual = [t for line in ocr_lines for t in tokens(line)]
    # VIDEO ONLY: Windows OCR reads Geist's I as l or 1 (AI-generated ->
    # Al-generated). Normalize this case-insensitive confusion class symmetrically.
    # Keep exact token order/count, including headings and duplicated words.
    # Only short tokens (<= 3 chars, e.g. the label word "AI") get the I/l/1 tolerance;
    # critical copy words such as "email" stay exact, so a real "EMALL" typo still fails.
    key = token_key if re.search(r'\bAI-generated\b',expected) else lambda tok:tok
    want_key = wanted
    actual_key = [key(t) for t in actual]
    issues = []
    if want_key != actual_key:
        for op,i,j,a,b in difflib.SequenceMatcher(None,want_key,actual_key,autojunk=False).get_opcodes():
            if op != 'equal':
                issues.append({'type': 'duplicated_word' if any(t in want_key for t in actual_key[a:b]) and op=='insert'
                               else 'text_mismatch', 'expected':wanted[i:j], 'actual':actual[a:b]})
    return {'status':'FAIL' if issues else 'PASS', 'issues':issues, 'ocr_lines':ocr_lines,
            'tolerances':['AI↔Al'] if re.search(r'\bAI-generated\b',expected) and 'al' in actual else []}


# Windows OCR misses some text a person reads easily: light glyphs on a dark fill at
# small sizes (white CTA at 360 px) and very tall lines (~110 px poster hooks). Robust mode
# retries the SAME crop at other scales / inverted; expected tokens and the exact-match
# rule never change, and the variant that matched is recorded.
OCR_VARIANTS = (('x2', 'scale=iw*2:-1:flags=lanczos'), ('x0.5', 'scale=iw/2:-1:flags=area'),
                ('inv_x2', 'format=gray,negate,scale=iw*2:-1:flags=lanczos'))


def robust_compare(path, expected, engine=None, *, allow_downscale=False, readiness=None, regions=None):
    """Bounded OCR evidence, never discard an earlier contradiction.

    Downscale is an explicit full-size-hook capability granted by the caller
    after independent size/layout checks. The default forbids it.
    """
    import hashlib
    engine = engine or (ocr_structured if regions is not None else ocr)
    path = Path(path)
    def attempt(p, name, transform):
        try:
            raw=engine(p)
            scale=2 if name in ('x2','inv_x2') else .5 if name=='x0.5' else 1
            got = compare_spatial(regions,raw,scale=scale) if regions is not None else compare_frame(expected,evidence_lines(raw))
            got['raw_ocr']=raw
            error = 'OCR engine unavailable' if got['ocr_lines'] is None else None
        except Exception as exc:
            got = compare_frame(expected, None)
            error = type(exc).__name__ + ': ' + str(exc)
        return dict(got, lines=got['ocr_lines'], variant=name, transform=transform, error=error,
                    image_sha256=hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None,
                    token_count=None if got['ocr_lines'] is None else
                    sum(len(tokens(line)) for line in got['ocr_lines']))
    first = attempt(path, 'original', 'identity')
    attempts = [first]
    if first['status'] in ('FAIL','UNVERIFIED') and first['ocr_lines'] is not None and (readiness is None or readiness.get('status') == 'PASS'):
        variants = [v for v in OCR_VARIANTS if v[0] != 'x0.5' or allow_downscale]
    else:
        variants = []
    for name, vf in variants:
        var = path.with_name(f'{path.stem}.{name}{path.suffix}')
        try:
            r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(path), '-vf', vf, str(var)],
                               capture_output=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired) as exc:
            attempts.append(dict(status='UNVERIFIED', issues=[], ocr_lines=None, lines=None,token_count=None,
                                 variant=name, transform=vf, error=type(exc).__name__ + ': ' + str(exc)))
            continue
        if r.returncode != 0 or not var.exists():
            attempts.append(dict(status='UNVERIFIED', issues=[], ocr_lines=None, lines=None,token_count=None,
                                 variant=name, transform=vf, error='transform failed: ' +
                                 (r.stderr.decode(errors='replace') if isinstance(r.stderr, bytes) else str(r.stderr))))
            continue
        attempts.append(attempt(var, name, vf))
    counts = {a['token_count'] for a in attempts if a['token_count'] is not None}
    wanted = tokens(expected.replace(chr(92) + 'N', ' '))
    # Evidence vs absence (REVIEW-26 §6): an attempt that reads only part of the line (its tokens are an
    # in-order subsequence of the expected tokens, empty included) is a dropout, not a contradiction, so a
    # later exact read may count as recovered. An attempt with any token outside that subsequence (extra
    # word, duplicate, substitution such as SCAMS/90) is contradicting evidence and blocks PASS, whichever
    # attempt saw it; a later dropout never erases it.
    key = token_key if re.search(r'\bAI-generated\b',expected) else lambda tok:tok
    want_keys = wanted
    def contradicts(a):
        if a['ocr_lines'] is None:
            return False
        if regions is not None:return a.get('contradiction',False)
        it = iter(want_keys)
        return not all(any(k == w for w in it) for k in (key(x) for line in a['ocr_lines'] for x in tokens(line)))
    ambiguous=any(a.get('ambiguous',False) for a in attempts) if regions is not None else any(
        a['ocr_lines'] and len(set(want_keys))!=len(want_keys) and
        [key(t) for line in a['ocr_lines'] for t in tokens(line)]!=want_keys for a in attempts)
    conflict = any(contradicts(a) for a in attempts) or ambiguous
    chosen = next((a for a in attempts if a['status'] == 'PASS'), first)
    checked = dict(chosen)
    if conflict:
        checked.update(status='UNVERIFIED', reason='ocr_conflict',
                       issues=[{'type': 'ocr_conflict', 'token_counts': sorted(counts),
                               'contradicting': [a['variant'] for a in attempts if contradicts(a)]}])
    if readiness is not None and readiness.get('status') != 'PASS':
        checked.update(status=readiness.get('status', 'UNVERIFIED'), reason='readability_gate',
                       issues=readiness.get('issues', []))
    if regions is not None and any(a['status']=='UNVERIFIED' and not a.get('contradiction') and not a.get('ambiguous') for a in attempts):
        checked.update(status='UNVERIFIED',reason='missing_geometry_or_attempt')
    checked.update(ocr_original=first, ocr_attempts=attempts, ocr_tried=attempts[1:],
                   ocr_variant=chosen['variant'], recovered=chosen is not first and not conflict,
                   retry_used=bool(attempts[1:]), checked_at=now_iso(), engine=ENGINE,
                   engine_version='Windows.Media.Ocr/en-US; OS ' + (str(sys.getwindowsversion()) if hasattr(sys,'getwindowsversion') else sys.platform),
                   crop_sha256=hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None,
                   expected_sha256=hashlib.sha256(expected.encode('utf-8')).hexdigest())
    return checked


def check_frame(media, time_s, roi, expected, dest, engine=None, robust=False,
                allow_downscale=False, readiness=None, media_sha256=None, regions=None):
    """Decode actual rendered pixels, crop overlay ROI, then run Windows OCR."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    x,y,w,h = map(int,roi)
    ok=False
    try:
        r = subprocess.run(['ffmpeg','-v','error','-y','-ss',str(time_s),'-i',str(media),
                            '-vf',f'crop={w}:{h}:{x}:{y}', '-frames:v','1',str(dest)],
                           capture_output=True,timeout=60)
        ok = r.returncode==0 and dest.exists()
        if robust and ok:
            checked = robust_compare(dest, expected, engine, allow_downscale=allow_downscale, readiness=readiness,regions=regions)
        else:
            checked = compare_frame(expected, (engine or ocr)(dest) if ok else None)
        if not ok:
            checked['error'] = 'decode/crop failed: ' + (r.stderr.decode(errors='replace') if isinstance(r.stderr,bytes) else str(r.stderr))
    except (OSError,subprocess.TimeoutExpired) as exc:
        checked = dict(compare_frame(expected, None), error=type(exc).__name__ + ': ' + str(exc))
    if 'ocr_original' not in checked:
        original=dict(checked,lines=checked['ocr_lines'],variant='original',transform='identity',error=checked.get('error'),
                      token_count=None if checked['ocr_lines'] is None else sum(len(tokens(line)) for line in checked['ocr_lines']))
        checked.update(ocr_original=original,ocr_attempts=[original],ocr_variant='original',retry_used=False,
                       crop_sha256=__import__('hashlib').sha256(dest.read_bytes()).hexdigest() if ok else None,
                       expected_sha256=__import__('hashlib').sha256(expected.encode('utf-8')).hexdigest(),
                       engine_version='Windows.Media.Ocr/en-US; OS '+(str(sys.getwindowsversion()) if hasattr(sys,'getwindowsversion') else sys.platform),
                       checked_at=now_iso())
    if readiness is not None and readiness.get('status') != 'PASS':
        checked.update(status=readiness.get('status', 'UNVERIFIED'), reason='readability_gate', issues=readiness.get('issues', []))
    return dict(checked, time_s=time_s, roi=list(roi),
                frame=str(dest), expected=expected, engine=ENGINE,
                media_sha256=media_sha256 or (__import__('hashlib').sha256(Path(media).read_bytes()).hexdigest() if Path(media).is_file() else None))



def compare_grid(item, ocr_lines):
    from collections import Counter
    if ocr_lines is None:
        return dict(status='unavailable', issues=[], ocr_lines=None)
    titles = [tile['title'] for tile in item['copy']['tiles']]
    clean = []
    for line in ocr_lines:
        # The model may number card titles; an icon beside the number reads as a crumb (`E 4. YOUR EMAIL`), never a word.
        candidate = re.sub(r'^\s*(?:[^\w\s]*\w{0,2}[^\w\s]*\s+)?[1-6][.,)]\s*', '', line)
        if candidate != line and any(tokens(candidate)[:len(tokens(t))] == tokens(t) for t in titles):
            line = candidate
        clean.append(line)
    wanted = Counter(t for s in expected_strings(item) for t in tokens(s))
    actual = Counter(t for s in clean for t in tokens(s))
    issues = [dict(type='missing_word', word=t) for t in (wanted-actual).elements()]
    extra = list((actual-wanted).elements())
    # Authored prop text (names on a card, phone UI, a stamp) is drawn on props by design; the recipe the item was
    # planned with lists it, so only that text is tolerated. Any other extra word still fails.
    recipe = (item.get('effective_snapshot') or {}).get('grid_recipe') or {}
    props = {t for s in recipe.get('prop_text', []) for t in tokens(s)}
    if props:
        # ponytail: single letters are tolerated as OCR crumbs around props (icons, cut text); a real stray word is longer.
        def tolerated(t):
            return (t in props or (len(t) == 1 and t.isalpha())
                    or (recipe.get('prop_numbers') and re.fullmatch(r'\d{1,4}|[s5]{3}', t) is not None))
        prop_words = [t for t in extra if tolerated(t)]
        extra = [t for t in extra if not tolerated(t)]
    else:
        prop_words = []
    issues += [dict(type='extra_word', word=t) for t in extra]
    result = dict(status='fail' if issues else 'pass', issues=issues, ocr_lines=ocr_lines)
    if prop_words:
        result['prop_words'] = prop_words
    return result


def _line_angle(points):
    """Наклон прямой (наименьшие квадраты) по точкам (x, y): градусы от горизонтали."""
    n = len(points)
    if n < 2:
        return 0.0
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    if abs(sxx) < 1e-9:
        return 90.0
    return math.degrees(math.atan2(sxy, sxx))


def line_tilts(evidence, min_words=4):
    """Наклон строк в градусах по низу слов, наименьшие квадраты. Строка берётся, если в ней не меньше min_words слов. Возвращает [dict(text, angle)]."""
    out = []
    for line in (evidence or {}).get('lines') or []:
        words = line.get('words') or []
        if len(words) < min_words:
            continue
        points = []
        for wd in words:
            b = wd.get('bbox')
            if not b or len(b) != 4:
                continue
            x, y, w, h = b
            points.append((x + w / 2.0, y + h))
        if len(points) < min_words:
            continue
        out.append({'text': str(line.get('text') or ''), 'angle': round(_line_angle(points), 2)})
    return out


def tilted_lines(evidence, limit=3.0, min_words=4):
    """Строки, наклонённые больше limit; строка учитывается, только если у неё не меньше min_words слов."""
    return [row for row in line_tilts(evidence, min_words=min_words)
            if abs(row['angle']) > limit]
