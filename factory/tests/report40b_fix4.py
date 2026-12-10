"""Record Fix-4 tests and integrity honestly, including unavailable real media tests."""
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

def read(name):return json.loads((ROOT/name).read_text(encoding='utf-8'))
def sha(name):
    path=(ROOT/name).resolve()
    if not path.is_relative_to(ROOT.parent):raise ValueError('outside staging b')
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    import lessons
    previous=read('verification40b-fix3.json')
    protected={name:sha(name)==value for name,value in previous['protected_sha256'].items()}
    inputs={name:sha(name)==value for name,value in previous['input_files_sha256'].items()}
    if not all(protected.values()) or not all(inputs.values()):raise ValueError('protected/input bytes changed')
    labels=['full-fix40b-r7','fix40b-r7-final']
    results={label:read('test38-'+label+'.json') for label in labels}
    for label,result in results.items():
        if result['failures'] or result['errors'] or result['unexpected_denied']:raise ValueError('not green: '+label)
    errors=lessons.validate()
    if errors:raise ValueError(errors)
    start=read('verification40b-fix4-run-start.json')['files_sha256']
    changed_during_full=[name for name,value in start.items() if sha(name)!=value]
    final_start=read('verification40b-fix4-final-start.json')['files_sha256']
    if any(sha(name)!=value for name,value in final_start.items()):raise ValueError('tested files changed after final regression started')
    files=['provider_request.py','hf_cli.py','vif_exec.py','vif_plan.py','lesson_models.py','lesson_local.py','lessons_static.py','physical_hook.py',
           'tests/test_fix40b_r7.py','tests/test_fix40b_r6.py','tests/test_hf_cli.py','tests/test_vif_preflight_safety.py','tests/test_lessons_video.py',
           'tests/update40b_fix4_registry.py','tests/report40b_fix4.py','presets/lessons.json',
           'docs/video.md','docs/lessons.md','docs/reference/cli.md','HERMES.md','REPORT-40b.md']
    result=dict(coverage=lessons.coverage(),registry_validation_errors=errors,
                protected_unchanged=protected,input_unchanged=inputs,
                protected_sha256={name:sha(name) for name in protected},
                files_sha256={name:sha(name) for name in files},
                input_files_sha256={name:sha(name) for name in (*previous['input_files_sha256'],'../REVIEW-40-r7.md','BRIEF-40b-fix4.md')},
                test_results=results,red_result=read('test38-fix40b-r7-red-corrected.json'),
                changed_during_full=changed_during_full,
                final_bytes_validation='fix40b-r7-final repeats affected provider/CLI/identity/registry/documentation paths after final edits; complete discovery runs separately',
                final_regression_bytes_unchanged=True,
                environment=read('environment40b-fix4.json'),
                required_real_ffmpeg_suite_complete=False,
                boundary='No live generation, spend, network or live 40a merge. All writes confined to b. Human evidence is not a cryptographic signature.')
    (ROOT/'verification40b-fix4.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (ROOT/'coverage40b-fix4.json').write_text(json.dumps(result['coverage'],ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(tests=results[labels[0]]['tests'],skipped=len(results[labels[0]]['skipped']),coverage=result['coverage']['coverage_pct'],real_ffmpeg=False)))

if __name__=='__main__':main()
