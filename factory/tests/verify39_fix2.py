"""Read-only coverage/run guard, except explicit snapshot/report artifacts inside factory."""
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import lessons


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def sources():
    files=list(ROOT.glob('*.py'))+list((ROOT/'tests').glob('*.py'))
    for folder,pattern in [('executors','*.py'),('creative_control','*.py'),('presets','*.json'),('docs','*.md')]:
        files.extend((ROOT/folder).rglob(pattern))
    files += [ROOT/'HERMES.md',ROOT/'tests/fixtures/lessons39-prompts.json']
    return {p.relative_to(ROOT).as_posix():digest(p) for p in sorted(files)}


def executed(log):
    # unittest descriptions may continue on the next line; match each complete
    # test entry through the next method or separator, requiring a final ok.
    found={}
    for m in re.finditer(r'^(test_\w+) \((factory\.tests\.[\w.]+)\)(.*?)(?=^test_\w+ \(|^={5,}|^-{5,}|\Z)',log,re.M|re.S):
        method,owner,body=m.groups()
        name=owner if owner.endswith('.'+method) else owner+'.'+method
        found[name]=bool(re.search(r'(?:\.\.\. |^)ok\s*$',body,re.M))
    return found


def verify_runs(rows,run,standard,run_log,standard_log,before,after):
    if before!=after:raise ValueError('sources changed since the test snapshot')
    if run['tests']!=standard['tests']:raise ValueError('discovery counts differ')
    bindings=[(r['id'],e['test']) for r in rows if r['status']=='implemented' for e in r['evidence']]
    for data,log in [(run,run_log),(standard,standard_log)]:
        if any(data[k] for k in ('failures','errors','unexpected_denied')):raise ValueError('unsuccessful or unsafe test run')
        tests=executed(log)
        if len(tests)!=data['tests']:raise ValueError('incomplete discovery log')
        skipped={s['test'] for s in data['skipped']}
        for lesson,test in bindings:
            if not tests.get(test) or test in skipped:raise ValueError('evidence did not pass: '+lesson+' '+test)
    if run['skipped']!=standard['skipped']:raise ValueError('skip lists differ')
    return dict(implemented_evidence_entries=len(bindings),executed_evidence_tests=len({t for _,t in bindings}),
                evidence_tests_skipped=[],guard_errors=[],coverage=lessons.coverage(rows),source_sha256=after)


def main():
    folder=ROOT/'tests/fixtures';snapshot=folder/'lessons39-fix2-tested-sources.json'
    if sys.argv[1:] == ['--snapshot']:
        snapshot.write_text(json.dumps(sources(),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print('source snapshot recorded');return
    errors=lessons.validate()
    if errors:raise ValueError(errors)
    paths=['test38-full39-fix2-final.json','test39-fix2-standard.json']
    data=[json.loads((ROOT/p).read_text(encoding='utf-8-sig')) for p in paths]
    for p in paths:
        if (ROOT/p).stat().st_mtime<snapshot.stat().st_mtime:raise ValueError('stale run: '+p)
    logs=[(ROOT/p.replace('.json','.log')).read_text(encoding='utf-8-sig') for p in paths]
    result=verify_runs(lessons.registry()['items'],*data,*logs,json.loads(snapshot.read_text(encoding='utf-8')),sources())
    result['runs']={p:dict(tests=d['tests'],skipped=len(d['skipped']),failures=len(d['failures']),errors=len(d['errors']),
                           unexpected_denied=len(d['unexpected_denied']),sha256=digest(ROOT/p)) for p,d in zip(paths,data)}
    (folder/'lessons39-fix2-verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='source_sha256'},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
