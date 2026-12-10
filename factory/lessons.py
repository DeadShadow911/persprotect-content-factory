"""Local lesson inventory. Exclusions stay in the coverage denominator."""
from __future__ import annotations
import ast
import contextlib
import io
import json
from pathlib import Path
import re
import shlex

from core import read_json
HERE=Path(__file__).resolve().parent

REGISTRY = HERE / 'presets/lessons.json'
STATUSES = {'implemented', 'partial', 'missing', 'decided_out'}


def registry():
    return read_json(REGISTRY, {'items': []})


def coverage(rows=None, lesson=None):
    rows = registry()['items'] if rows is None else rows
    if lesson is not None:
        key = 'L'+str(lesson) if str(lesson).isdigit() else str(lesson).upper()
        rows = [r for r in rows if r['id'].split('.')[0] == key]
    def count(items):
        counts = {s: sum(r['status']==s for r in items) for s in sorted(STATUSES)}
        points = counts['implemented'] + counts['partial']/2
        defaults = sum(r.get('default_in_mass',False) and r['status']=='implemented' for r in items)
        return dict(total=len(items), **counts, points=points, defaults=defaults,
                    coverage_pct=round(100*points/len(items),2) if items else 0,
                    default_pct=round(100*defaults/len(items),2) if items else 0)
    return dict(**count(rows), lessons={k: count([r for r in rows if r['id'].startswith(k+'.')])
                for k in sorted({r['id'].split('.')[0] for r in rows})})


def validate(rows=None):
    """Parse command lines, inspect test ASTs without running tests, check exact source lines."""
    rows = registry()['items'] if rows is None else rows
    import factory as F
    if not hasattr(F, 'build_parser'): from factory import factory as F
    parsers = {'factory': F.build_parser()}
    errors, seen = [], set()
    for row in rows:
        iid=row.get('id','?')
        def bad(message): errors.append(iid+': '+message)
        if not re.fullmatch(r'(?:L[0-9]+|KL|SD|CALL)\.\d+',iid) or iid in seen: bad('invalid/duplicate id')
        seen.add(iid)
        if row.get('status') not in STATUSES: bad('invalid status')
        if not row.get('title_ru') or type(row.get('default_in_mass')) is not bool: bad('title/default required')
        if row.get('status') in ('partial','decided_out') and not row.get('decision','').strip(): bad('decision required')
        try:
            name, line = row['source'].rsplit(':',1)
            path = HERE/name
            if not path.is_file() or not (1 <= int(line) <= len(path.read_text(encoding='utf-8-sig').splitlines())):
                bad('source line does not exist')
        except (KeyError,ValueError,OSError): bad('invalid source')
        evidence=row.get('implementation',{})
        if not all(isinstance(evidence.get(k),list) for k in ('commands','presets','tests')):
            bad('implementation needs command/preset/test lists'); continue
        if row.get('status')=='implemented' and (not evidence['tests'] or not (evidence['commands'] or evidence['presets'])):
            bad('implemented requires executable evidence and test')
        for name in evidence['presets']:
            if not (HERE/name).is_file() or not (HERE/name).resolve().is_relative_to(HERE): bad('missing/local preset: '+name)
        for command in evidence['commands']:
            try:
                argv=shlex.split(command)
                kind='factory'
                if argv[0] in ('factory.py','vif.py'):
                    kind=argv.pop(0).split('.')[0]
                if kind=='vif' and kind not in parsers:
                    import vif
                    parsers[kind]=vif.full_parser()
                with contextlib.redirect_stderr(io.StringIO()): parsed=parsers[kind].parse_args(argv)
                if not callable(getattr(parsed,'fn',None)): bad('command lacks handler: '+command)
            except (ValueError,IndexError,SystemExit): bad('command does not parse: '+command)
        for name in evidence['tests']:
            try:
                module, cls, method=name.rsplit('.',2)
                path=HERE.parent / (module.replace('.','/')+'.py')
                tree=ast.parse(path.read_text(encoding='utf-8-sig'))
                node=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name==cls)
                test=next(n for n in node.body if isinstance(n,ast.FunctionDef) and n.name==method and n.name.startswith('test_'))
            except (OSError,StopIteration,ValueError,SyntaxError): bad('test missing: '+name)
        if row.get('status')=='implemented':
            from lesson_evidence import check
            for error in check(row):bad(error)
    return errors


def cmd(a):
    if a.action=='coverage' and getattr(a,'variety',False):
        from static_formats import variety
        print(json.dumps(variety(),ensure_ascii=False,indent=2));return 0
    rows=registry()['items']
    if a.action=='coverage':
        errors=validate(rows)
        if errors:
            print(json.dumps(dict(error='coverage evidence guard failed',errors=errors),ensure_ascii=False,indent=2));return 3
    if a.action=='show':
        row=next((r for r in rows if r['id']==a.id),None)
        if row is None:
            print('Unknown lesson id: '+a.id); return 3
        print(json.dumps(row,ensure_ascii=False,indent=2)); return 0
    if a.action=='gaps':
        data=[r for r in rows if r['status']!='implemented']
    else: data=coverage(rows,a.lesson)
    if a.json: print(json.dumps(data,ensure_ascii=False,indent=2))
    elif a.action=='gaps':
        for r in data: print(f"{r['id']} · {r['status']} · {r['title_ru']} · {r.get('decision','')}")
    else:
        for key,value in data['lessons'].items():
            print(f"{key}: {value['points']:g}/{value['total']} = {value['coverage_pct']}%; по умолчанию {value['default_pct']}%")
        print(f"Всего: {data['coverage_pct']}%; по умолчанию {data['default_pct']}% (исключения входят в знаменатель)")
    return 0


def register(sp):
    p=sp.add_parser('lessons',help='local lesson inventory and evidence-based coverage')
    sub=p.add_subparsers(dest='action',required=True)
    for name in ('coverage','gaps','show'):
        s=sub.add_parser(name,help={'coverage':'weighted coverage including exclusions','gaps':'unfinished or excluded techniques','show':'show evidence for one lesson item'}[name])
        if name=='show': s.add_argument('id',help='lesson item ID, e.g. L1.13')
        else: s.add_argument('--json',action='store_true',help='structured report')
        if name=='coverage':
            s.add_argument('--lesson',help='0–7, KL, SD or CALL')
            s.add_argument('--variety',action='store_true',help='execution dimensions versus lessons; weighted score unchanged')
        s.set_defaults(fn=cmd)
