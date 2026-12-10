"""Lesson 7 grounding: an offline snapshot of the live PersProtect quizzes (questions, options, buttons).

The quiz definitions ship in the public site bundle. A human saves that JS file; `diagnostic quiz-import` parses it here and writes
a candidate snapshot for review. The factory never fetches it and never overwrites presets/quiz_snapshot.json: the reviewed snapshot
is replaced only in a development task, and its canonical content digest is pinned in this module (`REVIEWED`), so an edited JSON is
refused at every read — a hash stored inside the same editable file would prove nothing.

Parsing is structural: a small reader for the JavaScript object literals of the bundle (objects, arrays, single/double/back-quoted
strings, numbers, `!0`/`!1`, identifiers) resolves `...spread` from earlier assignments, so a funnel built as `{...base, funnel: "x"}`
inherits the base questions. Questions are read from `blocks[].questions[]` only; per-question `variants` are kept apart; a question
whose text or options carry a personalization placeholder (`{poss}`) is marked and never previewed.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from core import HERE, read_json

SNAPSHOT = HERE / 'presets/quiz_snapshot.json'
# sha256 of json.dumps(snapshot['funnels'], sort_keys=True, ensure_ascii=False) for the reviewed snapshot (wave 47, 19.10.2026).
REVIEWED = 'ff87a367063c5a4878b011067aacd11c2970b88295241af907d009d5c74984e7'
IDENT = re.compile(r'[A-Za-z_$][\w$]*')
ASSIGN = re.compile(r'([A-Za-z_$][\w$]*)=\{')
PLACEHOLDER = re.compile(r'\{[A-Za-z_]+\}')
BUTTON_KEYS = ('cta', 'button', 'ctaText', 'buttonText')


class Spread:
    def __init__(self, name):
        self.name = name


class Ref:
    def __init__(self, name):
        self.name = name


class Reader:
    """Just enough of JavaScript literal syntax for the quiz bundle; anything else raises ValueError."""

    def __init__(self, text, pos):
        self.s, self.i = text, pos

    def ws(self):
        while self.i < len(self.s) and self.s[self.i] in ' \t\r\n':
            self.i += 1

    def value(self):
        self.ws()
        c = self.s[self.i]
        if c == '{':
            return self.obj()
        if c == '[':
            return self.arr()
        if c in '"\'`':
            return self.string()
        if c == '!' and self.s[self.i + 1] in '01':
            self.i += 2
            return self.s[self.i - 1] == '0'
        m = re.compile(r'-?\d+(?:\.\d+)?').match(self.s, self.i)
        if m:
            self.i = m.end()
            return float(m.group()) if '.' in m.group() else int(m.group())
        m = IDENT.match(self.s, self.i)
        if m:
            self.i = m.end()
            name = m.group()
            if name in ('true', 'false'):
                return name == 'true'
            if name == 'null':
                return None
            if name == 'void':
                self.ws(); self.value()
                return None
            self.ws()
            if self.i < len(self.s) and self.s[self.i] in '(.[?':   # calls, member access, ternaries: not copy, skipped whole
                self.skip()
                return None
            return Ref(name)
        raise ValueError('unexpected ' + repr(c) + ' at ' + str(self.i))

    def skip(self):
        """Consume a non-literal expression up to the next ',' or closing bracket at its own depth."""
        depth = 0
        while self.i < len(self.s):
            c = self.s[self.i]
            if c in '"\'`':
                self.string()
                continue
            if c in '([{':
                depth += 1
            elif c in ')]}':
                if depth == 0:
                    return
                depth -= 1
            elif c == ',' and depth == 0:
                return
            self.i += 1

    def string(self):
        q = self.s[self.i]
        self.i += 1
        out, start = [], self.i
        while True:
            c = self.s[self.i]
            if c == '\\':
                self.i += 2
                continue
            if q == '`' and c == '$' and self.s[self.i + 1] == '{':
                depth = 0
                while True:
                    ch = self.s[self.i]
                    depth += ch == '{'
                    depth -= ch == '}'
                    self.i += 1
                    if depth == 0 and ch == '}':
                        break
                continue
            if c == q:
                raw = self.s[start:self.i]
                self.i += 1
                return unescape(raw)
            self.i += 1

    def key(self):
        self.ws()
        c = self.s[self.i]
        if c in '"\'':
            return self.string()
        if c == '[':
            raise ValueError('computed key')
        m = IDENT.match(self.s, self.i) or re.compile(r'\d+').match(self.s, self.i)
        if not m:
            raise ValueError('bad key at ' + str(self.i))
        self.i = m.end()
        return m.group()

    def obj(self):
        self.i += 1
        out = {}
        spreads = []
        while True:
            self.ws()
            if self.s[self.i] == '}':
                self.i += 1
                break
            if self.s.startswith('...', self.i):
                self.i += 3
                m = IDENT.match(self.s, self.i)
                if not m:
                    raise ValueError('spread of a non-identifier')
                self.i = m.end()
                if self.s[self.i] in '.([':            # a member or call spread is not a local literal: skipped
                    self.skip()
                else:
                    spreads.append((len(out), Spread(m.group())))
            else:
                k = self.key()
                self.ws()
                if self.s[self.i] == ':':
                    self.i += 1
                    out[k] = self.value()
                elif self.s[self.i] in ',}':
                    out[k] = Ref(k)                   # shorthand property
                else:
                    raise ValueError('method or getter at ' + str(self.i))
            self.ws()
            if self.s[self.i] == ',':
                self.i += 1
        if spreads:
            out['__spreads__'] = spreads
        return out

    def arr(self):
        self.i += 1
        out = []
        while True:
            self.ws()
            if self.s[self.i] == ']':
                self.i += 1
                return out
            if self.s.startswith('...', self.i):     # array spread of an outside value: not quiz copy, skipped
                self.i += 3
                self.skip()
            else:
                out.append(self.value())
            self.ws()
            if self.s[self.i] == ',':
                self.i += 1


def unescape(raw):
    """JavaScript string escapes, including surrogate pairs written as two \\u escapes."""
    out, i = [], 0
    simple = {'n': '\n', 't': '\t', 'r': '\r', 'b': '\b', 'f': '\f', 'v': '\v', '0': '\0'}
    while i < len(raw):
        c = raw[i]
        if c != '\\':
            out.append(c)
            i += 1
            continue
        n = raw[i + 1]
        if n in simple:
            out.append(simple[n])
            i += 2
        elif n == 'x':
            out.append(chr(int(raw[i + 2:i + 4], 16)))
            i += 4
        elif n == 'u' and raw[i + 2] == '{':
            j = raw.index('}', i)
            out.append(chr(int(raw[i + 3:j], 16)))
            i = j + 1
        elif n == 'u':
            out.append(chr(int(raw[i + 2:i + 6], 16)))
            i += 6
        elif n in '\r\n':
            i += 2                                    # line continuation
        else:
            out.append(n)
            i += 2
    return ''.join(out).encode('utf-16', 'surrogatepass').decode('utf-16')


def resolve(value, env, seen=()):
    if isinstance(value, dict):
        out = {}
        spreads = dict(value.get('__spreads__', []))
        keys = [k for k in value if k != '__spreads__']
        for n in range(len(keys) + 1):
            if n in spreads:
                name = spreads[n].name
                if name in seen or name not in env:
                    raise ValueError('unresolved spread ' + name)
                base = resolve(env[name], env, seen + (name,))
                if isinstance(base, dict):
                    out.update(base)
            if n < len(keys):
                out[keys[n]] = resolve(value[keys[n]], env, seen)
        return out
    if isinstance(value, list):
        return [resolve(v, env, seen) for v in value]
    if isinstance(value, Ref):
        return None                                   # an identifier value (image path variable, etc.) is not quiz copy
    return value


def buttons_of(value, out):
    if isinstance(value, dict):
        for k, v in value.items():
            if k in BUTTON_KEYS and isinstance(v, str):
                out.append(v)
            elif k != 'variants':
                buttons_of(v, out)
    elif isinstance(value, list):
        for v in value:
            buttons_of(v, out)
    return out


def question_row(q):
    opts = [o if isinstance(o, str) else (o or {}).get('text') for o in q.get('options') or []]
    row = dict(id=q['id'], text=q.get('text'), options=[o for o in opts if isinstance(o, str)])
    if q.get('multi'):
        row['multi'] = True
    if any(PLACEHOLDER.search(t or '') for t in [row['text'], *row['options']]):
        row['placeholder'] = True
    if q.get('variants'):
        row['variants'] = sorted(q['variants'])     # alternative wordings for other answers: never mixed into this question
    if q.get('intro') or q['id'] == 'intro':
        row['intro'] = True
    return row


def parse(js, source_url, captured_at):
    env, funnels = {}, {}
    for m in ASSIGN.finditer(js):
        try:
            obj = Reader(js, m.end() - 1).value()
        except (ValueError, IndexError):
            continue
        env[m.group(1)] = obj
        try:
            full = resolve(obj, env)
        except ValueError:
            continue
        key = full.get('funnel')
        if not isinstance(key, str) or not isinstance(full.get('blocks'), list) or key in funnels:
            continue
        questions = [question_row(q) for b in full['blocks'] if isinstance(b, dict) for q in (b.get('questions') or [])
                     if isinstance(q, dict) and isinstance(q.get('id'), str)]
        if not questions:
            continue
        funnels[key] = dict(label=full.get('label') or key, no_intro=bool(full.get('noIntro')), questions=questions,
                            buttons=list(dict.fromkeys(buttons_of(full, []))))
    if not funnels:
        raise ValueError('no quiz funnels found in this file (expected the public quiz bundle)')
    return dict(source_url=source_url, captured_at=captured_at, js_sha256=hashlib.sha256(js.encode('utf-8')).hexdigest(),
                note='Parsed offline from the public site bundle; questions/options/buttons are the live quiz copy.', funnels=funnels)


def content_digest(data):
    return hashlib.sha256(json.dumps(data['funnels'], sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()


def snapshot():
    data = read_json(SNAPSHOT, None)
    if not isinstance(data, dict) or not isinstance(data.get('funnels'), dict) or not data['funnels']:
        raise ValueError('presets/quiz_snapshot.json missing or empty')
    if content_digest(data) != REVIEWED:
        raise ValueError('presets/quiz_snapshot.json differs from the reviewed snapshot pinned in diagnostic_quiz.REVIEWED; '
                         'replace it only in a development task (quiz-import → review → new pin)')
    return data


def funnel(key):
    data = snapshot()['funnels']
    if key not in data:
        raise ValueError('unknown quiz funnel ' + str(key) + '; known: ' + ', '.join(sorted(data)))
    return data[key]


def question(key, qid):
    row = next((q for q in funnel(key)['questions'] if q['id'] == qid), None)
    if row is None:
        raise ValueError(f'{key} has no question {qid}')
    return row


def first_screen(key):
    """The first screen the visitor sees: only for a funnel without an intro screen is it the first question (otherwise None)."""
    f = funnel(key)
    if not f.get('no_intro') or f['questions'][0].get('intro'):
        return None
    return f['questions'][0]


def import_file(path, source_url, captured_at):
    js = Path(path).read_text(encoding='utf-8')
    fresh = parse(js, source_url, captured_at)
    try:
        current = snapshot()
    except ValueError:
        current = {'funnels': (read_json(SNAPSHOT, None) or {}).get('funnels', {})}
    diff = {}
    for key in sorted(set(fresh['funnels']) | set(current['funnels'])):
        a, b = current['funnels'].get(key), fresh['funnels'].get(key)
        if a != b:
            diff[key] = 'added' if a is None else 'removed' if b is None else 'changed'
    return dict(snapshot=fresh, diff=diff, js_sha256=fresh['js_sha256'], content_sha256=content_digest(fresh),
                note='Review the diff; presets/quiz_snapshot.json is replaced only in a development task, together with the new REVIEWED pin.')
