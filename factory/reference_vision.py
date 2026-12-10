"""Vision backends for the reference card: OpenRouter HTTP and Codex, plus the spend ledger.

Untrusted answers are parsed strictly; spend is journalled, keys are never printed.
"""
from __future__ import annotations

import base64
import json
import os
import re
import time
from pathlib import Path

try:
    from . import core, reference_measure
except ImportError:
    import core
    import reference_measure

HERE = Path(__file__).resolve().parent
URL = 'https://openrouter.ai/api/v1/chat/completions'


class VisionError(RuntimeError):
    def __init__(self, message, cost=0.0):
        super().__init__(message)
        self.cost = float(cost or 0.0)


def load_config(root=None):
    path = (Path(root) / 'presets/reference.json') if root is not None else HERE / 'presets/reference.json'
    if not path.exists():
        path = HERE / 'presets/reference.json'
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)


def load_key():
    env = os.environ.get('OPENROUTER_API_KEY')
    if env and env.strip():
        return env.strip()
    path = Path.home() / '.openrouter' / 'key'
    if path.exists():
        try:
            return path.read_text(encoding='utf-8-sig').strip()
        except OSError:
            return None
    return None


def parse_json(text):
    if not isinstance(text, str) or not text.strip():
        raise VisionError('empty model answer')
    value = re.sub(r'^```[A-Za-z0-9_-]*\s*', '', text.strip())
    value = re.sub(r'\s*```$', '', value).strip()
    start, end = value.find('{'), value.rfind('}')
    if start < 0 or end <= start:
        raise VisionError('no JSON object in model answer')
    try:
        parsed = json.loads(value[start:end + 1])
    except ValueError as exc:
        raise VisionError('invalid JSON in model answer: ' + str(exc)[:200])
    if not isinstance(parsed, dict):
        raise VisionError('model answer is not a JSON object')
    return parsed


def _default_http(url, body, headers, timeout):
    import urllib.error
    import urllib.request
    payload = json.dumps(body).encode('utf-8')
    backoff = [5, 10, 20]
    for attempt in range(4):
        request = urllib.request.Request(url, data=payload, headers=headers, method='POST')
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode('utf-8'))
        except urllib.error.HTTPError as exc:
            status = exc.code
            detail = exc.read().decode('utf-8', 'replace')[:300]
            if (status in (408, 429) or status >= 500) and attempt < 3:
                time.sleep(backoff[attempt])
                continue
            raise VisionError(f'HTTP {status}: {detail}')
        except OSError as exc:
            if attempt < 3:
                time.sleep(backoff[attempt])
                continue
            raise VisionError(str(exc)[:300])
    raise VisionError('http retries exhausted')


def _cost(response):
    usage = response.get('usage') or {}
    value = usage.get('cost', response.get('cost'))
    return float(value) if isinstance(value, (int, float)) else None


def call_openrouter(prompt, images, *, config, http=None, budget=None):
    vision = config.get('vision', config)
    key = load_key()
    if not key:
        raise VisionError('no OpenRouter key')
    call = http or _default_http
    headers = {'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json',
               'X-Title': 'persprotect-factory'}
    content = [{'type': 'text', 'text': prompt}]
    for path in images:
        data, mime = reference_measure.prepare_image(path, vision.get('max_side_px', 1600))
        content.append({'type': 'image_url',
                        'image_url': {'url': 'data:%s;base64,%s' % (mime, base64.b64encode(data).decode())}})

    def attempt(max_tokens):
        body = {'model': vision.get('model'), 'messages': [{'role': 'user', 'content': content}],
                'max_tokens': max_tokens, 'temperature': 0.1,
                'response_format': {'type': 'json_object'},
                'reasoning': {'effort': vision.get('reasoning_effort')},
                'usage': {'include': True}}
        return call(URL, body, headers, vision.get('timeout_s', 300))

    started = time.monotonic()
    response = attempt(vision.get('max_tokens', 9000))
    costs = [_cost(response)]
    message = (response.get('choices') or [{}])[0].get('message') or {}
    text = message.get('content')
    try:
        parsed = parse_json(text)
    except VisionError:
        # Reasoning can eat the budget: no content, or JSON cut off in the middle.
        spent = sum(cost for cost in costs if cost is not None)
        if budget is not None and spent >= budget:
            raise VisionError('spend limit reached after a failed answer', cost=spent)
        try:
            response = attempt(vision.get('retry_max_tokens', 14000))
        except VisionError as exc:
            costs.append(getattr(exc, 'cost', None))
            raise VisionError(str(exc), cost=sum(cost for cost in costs if cost is not None))
        costs.append(_cost(response))
        message = (response.get('choices') or [{}])[0].get('message') or {}
        try:
            parsed = parse_json(message.get('content'))
        except VisionError as exc:
            raise VisionError(str(exc), cost=sum(cost for cost in costs if cost is not None))
    known = [c for c in costs if c is not None]
    usage = response.get('usage') or {}
    return {'json': parsed, 'cost': sum(known) if known else None,
            'model': response.get('model'), 'provider': response.get('provider'),
            'seconds': round(time.monotonic() - started, 3),
            'tokens': usage.get('total_tokens')}


def _default_codex(prompt, images, state, model=None):
    import cp_runtime
    return cp_runtime.codex_json(prompt, images, state, model=model)


def call_codex(prompt, images, *, state, config, runner=None):
    vision = config.get('vision', config)
    run_call = runner or _default_codex
    started = time.monotonic()
    answer = run_call(prompt, [str(p) for p in images], state, model=vision.get('model'))
    parsed = answer if isinstance(answer, dict) else parse_json(answer)
    return {'json': parsed, 'cost': None, 'model': 'codex-subscription', 'provider': 'codex',
            'seconds': round(time.monotonic() - started, 3), 'tokens': None}


def _ledger(state, result, kind, ref_id, failed=False):
    folder = Path(state) / 'reference'
    folder.mkdir(parents=True, exist_ok=True)
    line = {'ts': core.now_iso(), 'backend': result.get('backend'), 'model': result.get('model'),
            'provider': result.get('provider'), 'cost': result.get('cost'), 'tokens': result.get('tokens'),
            'seconds': result.get('seconds'), 'kind': kind, 'ref_id': ref_id}
    if failed:
        line['failed'] = True
    with open(folder / 'spend.jsonl', 'a', encoding='utf-8', newline='\n') as fh:
        fh.write(json.dumps(line, ensure_ascii=False) + '\n')


def run(prompt, images, *, backend=None, model=None, state, config=None, http=None, runner=None,
        kind='image', ref_id=None, spent_so_far=0.0, max_cost=None):
    config = config or load_config()
    vision = config.get('vision', config)
    backend = backend or vision.get('backend') or 'openrouter'
    if max_cost is not None and spent_so_far >= max_cost:
        raise VisionError('spend limit reached')
    budget = (max_cost - spent_so_far) if max_cost is not None else None
    if model:
        config = dict(config, vision=dict(vision, model=model))
    try:
        if backend == 'codex':
            result = call_codex(prompt, images, state=state, config=config, runner=runner)
            result['backend'] = 'codex'
        else:
            result = call_openrouter(prompt, images, config=config, http=http, budget=budget)
            result['backend'] = 'openrouter'
    except VisionError as exc:
        if getattr(exc, 'cost', 0.0) > 0:
            _ledger(state, {'backend': backend, 'model': vision.get('model'), 'provider': None,
                            'cost': exc.cost, 'tokens': None, 'seconds': None}, kind, ref_id, failed=True)
        raise
    _ledger(state, result, kind, ref_id)
    return result
