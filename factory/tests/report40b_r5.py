"""Read final evidence and write a bounded Fix-2 verification manifest; no promotion."""
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def digest_file(name):
    path=(ROOT/name).resolve()
    if not path.is_relative_to(ROOT.parent):raise ValueError('input outside staging b')
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    import lessons
    previous=json.loads((ROOT/'verification40b-fix1.json').read_text(encoding='utf-8'))
    inputs={name:digest_file(name) for name in previous['input_files_sha256']}
    inputs.update({name:digest_file(name) for name in ('../REVIEW-40-r5.md','BRIEF-40b-fix2.md')})
    input_unchanged={name:inputs[name]==value for name,value in previous['input_files_sha256'].items()}
    files=['hf_cli.py','jobs.py','lesson_models.py','lesson_speech.py','video_prompts.py','physical_hook.py',
           'lesson_research.py','lesson_presets.py','presets/lessons.json','docs/lessons.md','docs/money-and-safety.md',
           'docs/reference/cli.md','REPORT-40b.md','tests/test_fix40b_r5.py','tests/test_lessons_video.py',
           'tests/update40b_r5_registry.py','tests/report40b_r5.py']
    unchanged={name:digest_file(name)==value for name,value in previous['files_sha256'].items()
               if name in ('tests/test_brief40b.py','tests/fixtures/prompts38_golden.json','presets/hooks.json','presets/angles.json',
                           'assets/refs/registry.json','assets/music/registry.json','assets/anim_art/registry.json','refs.py','vif_ledger.py')}
    # Protected files not listed in Fix-1 file hashes are pinned by verification40b-before.
    baseline=json.loads((ROOT/'verification40b-before.json').read_text(encoding='utf-8'))
    for name in ('presets/hooks.json','presets/angles.json','tests/fixtures/prompts38_golden.json',
                 'assets/refs/registry.json','assets/music/registry.json','assets/anim_art/registry.json','refs.py','vif_ledger.py'):
        if name in baseline:unchanged[name]=digest_file(name)==baseline[name]
    rows=lessons.registry()['items'];errors=lessons.validate(rows)
    stems=['test38-fix40b-r5-red','test38-fix40b-r5-boundary-red','test38-fix40b-r5-first',
           'test38-fix40b-r5-second','test38-fix40b-r5-mutations','test38-full-fix40b-r5']
    results={stem:json.loads((ROOT/(stem+'.json')).read_text(encoding='utf-8')) for stem in stems}
    final=results[stems[-1]]
    if errors or not all(unchanged.values()) or not all(input_unchanged.values()):raise ValueError('evidence/integrity check failed')
    if final['failures'] or final['errors'] or final['unexpected_denied']:raise ValueError('full suite not green')
    mutations=results['test38-fix40b-r5-mutations']
    if mutations['failures'] or mutations['errors'] or mutations['skipped'] or mutations['unexpected_denied']:raise ValueError('mutation sweep not green')
    result=dict(coverage=lessons.coverage(rows),registry_validation_errors=errors,unchanged=unchanged,
        input_files_sha256=inputs,input_unchanged=input_unchanged,files_sha256={name:digest_file(name) for name in files},
        test_results=results,remaining_partial=['L1.24'],scope='Writes restricted to staging b; offline tests additionally restricted to factory.',
        integration='No merge with live 40a; active_send is conservatively refused, full live protections require integration testing.',
        limitation='No confirmed preset get_cost/result transport or image generator preset. Media integrations retain explicit environment skips.')
    (ROOT/'verification40b-fix2.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (ROOT/'coverage40b-fix2.json').write_text(json.dumps(result['coverage'],ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(coverage=result['coverage']['coverage_pct'],tests=final['tests'],skipped=len(final['skipped']),unchanged=unchanged)))


if __name__=='__main__':main()
