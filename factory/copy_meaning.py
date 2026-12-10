"""Проверка смысла текста креатива: понятна ли боль, ведёт ли она к бесплатной проверке почты, не обещаем ли лишнего.

Запретные слова ловит линтер. Этот модуль отвечает на другой вопрос: логична ли фраза для человека, который видит рекламу впервые.
Судит модель без контекста сборки; основание — presets/product_truth.json (досье). Вердикт модели — подсказка человеку, а не одобрение.
"""
from __future__ import annotations

import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TRUTH = ROOT / 'presets' / 'product_truth.json'
MODEL = 'deepseek/deepseek-v4-flash'
URL = 'https://openrouter.ai/api/v1/chat/completions'
PROBLEMS = {
    'unclear_pain': 'не понятно, какая проблема',
    'no_bridge': 'проблема не связана с проверкой почты',
    'over_promise': 'обещание шире продукта',
    'wrong_product': 'описывает то, чего продукт не делает',
    'viewer_fact': 'утверждает факт о зрителе',
    'confusing': 'фраза не читается или шутка непонятна',
    'wrong_audience': 'не для нашей аудитории или обращение по возрасту',
    'tone': 'пугает или обвиняет читателя',
}


def truth(path=TRUTH):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    if data.get('schema') != 'persprotect.product-truth/v1':
        raise ValueError('copy_meaning: неизвестная схема')
    return data


def language(path=ROOT / 'presets' / 'product_language.json'):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    return dict(functions=data['functions'], by_direction=data['by_direction'], cta=data['cta'], proof=data['proof'], timing=data['timing'])


def prompt(items, t=None):
    t = t or truth()
    types = '\n'.join(f'- {k}' for k in PROBLEMS)
    lines = '\n'.join(json.dumps(dict(id=i['id'], direction=i['d'], format=i.get('format', ''), text=i['text']), ensure_ascii=False) for i in items)
    return f"""You are a strict direct-response editor. You judge ad copy for PersProtect. Below are the facts about the product. Judge only against them.

WHAT IT IS: {t['what_it_is']}
FREE STEP: {t['free_step']}
PAID: {t['paid_step']}
AUDIENCE: {t['audience']}
NOT TRUE: {' '.join(t['not_true'])}
HOW EACH PROBLEM CONNECTS TO THE FREE EMAIL CHECK: {json.dumps(t['bridges'], ensure_ascii=False)}
STANDARD: {t['must_have']}
FACT RULE: {t['fact_rule']}
LIVE PRODUCT WORDING, allowed as written, never flag it as wrong_product or over_promise: {json.dumps(language(), ensure_ascii=False)}

Read each ad as the audience would, seeing it once, in two seconds, knowing nothing about the product. The text is what is printed on the image, including the call to action.
Problem types, use only these:
{types}
Score 1 to 5: 5 is clear and logical, 3 is usable but weak, 1 makes no sense. Be strict; a clever line that needs thinking is at most 3. Do not reward length.
For anything below 4 write a short "why" in Russian and a "fix": a better English line of the same length and form, with no new facts, using may or a question for anything about the viewer.
Answer with JSON only: {{"items":[{{"id":"...","score":1,"problems":["..."],"why":"...","fix":"..."}}]}}

ADS:
{lines}"""


def _call(text, key, model=MODEL, http=None):
    body = json.dumps(dict(model=model, messages=[dict(role='user', content=text)], temperature=0, response_format=dict(type='json_object'))).encode()
    req = urllib.request.Request(URL, data=body, headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'})
    raw = http(req) if http else urllib.request.urlopen(req, timeout=240).read()
    answer = json.loads(raw)
    content = answer['choices'][0]['message']['content']
    return json.loads(re.sub(r'^```\w*\s*|\s*```$', '', content.strip())), float((answer.get('usage') or {}).get('cost') or 0)


def judge(items, *, key, size=24, http=None, workers=6):
    """Возвращает вердикт на каждый креатив. Несдвоенная партия повторяется один раз; что осталось без ответа, помечается unjudged, а не считается хорошим."""
    t = truth()
    chunks = [items[i:i + size] for i in range(0, len(items), size)]
    spent = [0.0]

    def one(chunk):
        for _ in range(2):
            try:
                data, cost = _call(prompt(chunk, t), key, http=http)
                spent[0] += cost
                got = {str(x.get('id')): x for x in data.get('items', [])}
                if all(c['id'] in got for c in chunk):
                    return got
            except Exception:  # noqa: BLE001 - сеть и разбор ответа: повтор, потом unjudged
                continue
        return {}
    with ThreadPoolExecutor(workers) as ex:
        results = list(ex.map(one, chunks))
    merged = {k: v for r in results for k, v in r.items()}
    out = []
    for i in items:
        v = merged.get(i['id'])
        out.append(dict(i, score=None, problems=[], why='нет ответа модели', fix='', unjudged=True) if v is None else
                    dict(i, score=int(v.get('score') or 0), problems=[p for p in v.get('problems', []) if p in PROBLEMS], why=v.get('why', ''), fix=v.get('fix', '')))
    return out, spent[0]


def summary(rows):
    by = {}
    for r in rows:
        by.setdefault(r.get('c', '?'), []).append(r)
    lines = []
    judged = [r for r in rows if r.get('score')]
    lines.append(f'Проверено {len(judged)} из {len(rows)}. Слабых (ниже 4): {sum(r["score"] < 4 for r in judged)}.')
    for c, rs in sorted(by.items(), key=lambda kv: sum((x.get('score') or 0) for x in kv[1]) / len(kv[1])):
        ok = [x['score'] for x in rs if x.get('score')]
        lines.append(f'{c}: средняя {sum(ok) / max(1, len(ok)):.1f}, слабых {sum(s < 4 for s in ok)} из {len(rs)}')
    return '\n'.join(lines)


def cmd_meaning(a):
    from reference_vision import load_key
    items = json.loads(Path(a.input).read_text(encoding='utf-8'))
    key = load_key()
    if not key:
        print('нет ключа OpenRouter', file=sys.stderr)
        return 3
    rows, cost = judge(items, key=key)
    Path(a.output).write_text(json.dumps(rows, ensure_ascii=False, indent=0), encoding='utf-8')
    print(summary(rows))
    print(f'Потрачено ${cost:.4f}. Вердикт модели — подсказка: решение за человеком. Файл: {a.output}')
    return 0 if all(r.get('score') for r in rows) else 2


def register(actions):
    p = actions.add_parser('meaning', help='check that ad copy makes sense for the product: pain, bridge to the free email check, no over-promise')
    p.add_argument('--input', required=True, help='JSON list of items with id, d (direction), text')
    p.add_argument('--output', required=True, help='where to write the verdicts')
    p.set_defaults(fn=cmd_meaning)
