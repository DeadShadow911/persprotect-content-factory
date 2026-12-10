"""Vision review and conservative second opinion for static OCR false failures."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
from core import HERE, load_registry, now_iso, read_json, state_lock, write_json
from cp_runtime import codex_json, config, digest
import textcheck as T
import refs as R

SCORES = ('hook_thumbnail', 'single_focus', 'anatomy', 'kept', 'meaning_match', 'native_ad', 'offer_clarity')
TASTE = tuple(k for k in SCORES if k not in ('anatomy', 'kept'))


def evaluate(answer, item):
    if not isinstance(answer, dict) or set(answer) != {'transcript', 'extra_text', 'scores', 'fix_ru'}:
        raise ValueError('critic must return transcript, extra_text, scores, fix_ru only')
    for field in ('transcript', 'extra_text'):
        if not isinstance(answer[field], list) or any(not isinstance(t, str) for t in answer[field]):
            raise ValueError('critic ' + field + ' must be an array of strings')
    scores = answer['scores']
    if not isinstance(scores, dict) or set(scores) != set(SCORES) or any(type(v) is not int or not 1 <= v <= 5 for v in scores.values()):
        raise ValueError('critic scores must all be integers 1..5')
    if not isinstance(answer['fix_ru'], str):
        raise ValueError('fix_ru must be text')
    exact = T.exact_text(T.expected_strings(item), answer['transcript'])
    from production import forbidden_text
    from prompt_builder import load_presets
    banned = forbidden_text(item, load_presets()['guardrails'], answer['transcript'])
    recommended = exact and not answer['extra_text'] and not banned and scores['anatomy'] >= 4 and scores['kept'] >= 4
    return dict(answer, text_exact=exact, recommended=recommended,
                status='recommended' if recommended else 'hard_defect', rank_score=sum(scores[k] for k in TASTE),
                forbidden_text=banned, checked_at=now_iso())


def recover(check, item, answer, path):
    """Only OCR word joins may be overruled by an independent blind transcript."""
    blind = answer.get('blind_transcript') or {}
    if check.get('status') != 'fail' or blind.get('extra_text') != [] or not T.exact_text(T.expected_strings(item), blind.get('transcript', [])):
        return check
    attempts = check.get('ocr_attempts') or [dict(ocr_lines=check.get('ocr_lines'))]
    readings = [a['ocr_lines'] for a in attempts if a.get('ocr_lines') is not None]
    if not readings or not all(T.recoverable_ocr(T.expected_strings(item), lines) for lines in readings):
        return check
    from production import forbidden_text
    from prompt_builder import load_presets
    if forbidden_text(item, load_presets()['guardrails'], check, blind['transcript']):
        return check
    return dict(check, status='recovered', recovered=True, recovery='vision_exact', ocr_original=check,
                vision_transcript=blind['transcript'], vision_extra_text=[], blind=True,
                expected_sha256=digest(T.expected_strings(item)), image_sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest(),
                checked_at=now_iso())


def critic(bdir, state, root=HERE, runner=codex_json):
    bdir, state = Path(bdir), Path(state)
    batch = read_json(bdir / 'batch.json')
    if not batch:
        raise ValueError('batch.json missing')
    from core import validate_batch
    validate_batch(batch)
    cp = batch.get('cp') or {}
    from cp_runtime import week_id
    doc = read_json(state / 'cp/weeks' / week_id(cp.get('week')) / 'bets.json', {})
    bet = next((b for b in doc.get('bets', []) if b['id'] == cp.get('bet_id')), {})
    results = []
    for item in batch['items']:
        rec = load_registry(state)['items'].get(item['id'], {})
        if rec.get('status') != 'completed' or rec.get('batch_id') != batch['batch_id']:
            continue
        path = (bdir / (rec.get('local_path') or ('img/' + item['id'] + '.png'))).resolve()
        if not path.is_relative_to(bdir.resolve()):
            raise ValueError('image path escapes batch')
        if not path.is_file():
            continue
        from imagecheck import verify_image
        if not verify_image(path)['ok']:
            raise ValueError('critic refuses invalid image: ' + item['id'])
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        previous = rec.get('critic') or {}
        if previous.get('review_version') == 2 and previous.get('image_sha256') == sha and previous.get('request_sha256') == digest(item) and previous.get('bet_sha256') == digest(bet):
            check = rec.get('text_check') or {}
            recovered = recover(check, item, previous, path)
            if recovered != check:
                with state_lock(bdir), state_lock(state):
                    registry = load_registry(state)
                    registry['items'][item['id']]['text_check'] = recovered
                    write_json(state / 'registry.json', registry)
            results.append(previous)
            continue
        check = rec.get('text_check') or T.check_item(item, path)
        if check.get('status') == 'fail' and not check.get('retry_used'):
            check = T.retry_static(item, path, check)
        blind = None
        if check.get('status') == 'fail':
            # No bet, expected text, OCR output or reference images: independent reading.
            blind = runner('Transcribe every visible word in the attached image exactly as printed, including typos, '
                           'single letters, numbers, currency and percent signs. Do not correct or infer text. '
                           'Return JSON with transcript (array of strings) and extra_text (array of uncertain fragments).',
                           [path], state, model=config(root)['critic_model'], effort=config(root).get('critic_effort'))
            if not isinstance(blind, dict) or set(blind) != {'transcript', 'extra_text'} or any(
                    not isinstance(blind[k], list) or any(not isinstance(s, str) for s in blind[k]) for k in blind):
                raise ValueError('blind transcript must contain transcript and extra_text string arrays')
        refs = R.verify_refs(item.get('refs', []), root=root)
        prompt = (Path(root) / 'presets/cp_critic.md').read_text(encoding='utf-8')
        prompt += '\nBET\n' + json.dumps(bet, ensure_ascii=False) + '\nEXACT TEXT\n' + json.dumps(T.expected_strings(item), ensure_ascii=False)
        raw = runner(prompt, [path, *refs], state, model=config(root)['critic_model'], effort=config(root).get('critic_effort'))
        result = evaluate(raw, item)
        if blind is not None:
            result['blind_transcript'] = blind
            if blind['extra_text'] or not T.exact_text(T.expected_strings(item), blind['transcript']):
                result.update(recommended=False, status='hard_defect')
        if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
            raise ValueError('image changed during critic call; review discarded')
        result.update(id=item['id'], image_sha256=sha, request_sha256=digest(item), bet_sha256=digest(bet), review_version=2)
        check = recover(check, item, result, path)
        with state_lock(bdir), state_lock(state):
            registry = load_registry(state)
            target = registry['items'].get(item['id'])
            if target is None or target.get('batch_id') != batch['batch_id']:
                raise ValueError('ingest this batch before critic')
            target['critic'], target['text_check'] = result, check
            # No verdict, approval, copy-policy or risk flag is changed here.
            write_json(state / 'registry.json', registry)
        results.append(result)
    return results
