"""Record completed Fix-3 evidence, bounded to staging b; no services or promotion."""
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def sha(name):
    path=(ROOT/name).resolve()
    if not path.is_relative_to(ROOT.parent):raise ValueError('outside staging b')
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(name):return json.loads((ROOT/name).read_text(encoding='utf-8'))


def main():
    import lessons
    previous=read('verification40b-fix2.json')
    baseline={**read('verification40b-before.json'),**read('verification40b-fix1.json')['files_sha256']}
    protected=['tests/test_brief40b.py','presets/hooks.json','presets/angles.json',
               'tests/fixtures/prompts38_golden.json','refs.py','vif_ledger.py']
    unchanged={name:sha(name)==baseline[name] for name in protected}
    inputs={name:sha(name) for name in previous['input_files_sha256']}
    input_unchanged={name:inputs[name]==value for name,value in previous['input_files_sha256'].items()}
    inputs.update({name:sha(name) for name in ('../REVIEW-40-r3.md','../REVIEW-40-r6.md','BRIEF-40b-fix3.md')})
    files=['provider_request.py','copy_bank.py','hf_cli.py','static_exec.py','executors/chatgpt_codex.py',
           'lesson_models.py','lesson_speech.py','lesson_research.py','lesson_voice.py','video_prompts.py','physical_hook.py',
           'presets/lessons.json','docs/lessons.md','docs/money-and-safety.md','docs/development.md','docs/statics.md',
           'docs/reference/cli.md','HERMES.md','EXECUTOR.md','REPORT-40b.md','tests/test_fix40b_r6.py',
           'tests/test_hf_cli.py','tests/test_vif_concept_bridge.py','tests/test_vif_preflight_safety.py','tests/test_lessons_video.py','tests/test_review36.py',
           'tests/update40b_fix3_registry.py','tests/probe40b_fix3_red.py','tests/report40b_fix3.py']
    green=('full-fix3-complete','fix3-final-targeted','fix3-final-checks','fix3-sequence','fix3-transport-guard',
           'fix3-money-regression','fix3-copied-refs','fix3-last-targeted','fix3-docs-final')
    results={name:read('test38-'+name+'.json') for name in (*green,'fix3-red-r6-mutations')}
    for name in green:
        result=results[name]
        if result['failures'] or result['errors'] or result['unexpected_denied']:raise ValueError('not green: '+name)
    final=results[green[0]]
    prior_skips={row['test'] for row in previous['test_results']['test38-full-fix40b-r5']['skipped']}
    if {row['test'] for row in final['skipped']}!=prior_skips:raise ValueError('full-suite skip set changed')
    if final['tests']!=previous['test_results']['test38-full-fix40b-r5']['tests']+16:raise ValueError('full discovery count changed')
    red=results['fix3-red-r6-mutations']
    red_methods={name.split(' (')[0] for name in red['failures']}
    if red['tests']!=6 or len(red_methods)!=6 or red['errors'] or red['unexpected_denied']:raise ValueError('mutation probe did not detect every reconstructed defect')
    rows=lessons.registry()['items'];errors=lessons.validate(rows)
    if errors or not all(unchanged.values()) or not all(input_unchanged.values()):raise ValueError('integrity/evidence failure')
    started=(ROOT/'test38-full-fix3-complete.log').stat().st_ctime
    modified_implementation=[name for name in files if name.endswith('.py') and not name.startswith('tests/')
                             and (ROOT/name).stat().st_mtime>started]
    if modified_implementation:raise ValueError('implementation changed during final suite: '+str(modified_implementation))
    start_hashes=read('verification40b-fix3-run-start.json')['files_sha256']
    if any(sha(name)!=value for name,value in start_hashes.items()):raise ValueError('code/test bytes changed during final full suite')
    result=dict(coverage=lessons.coverage(rows),registry_validation_errors=errors,unchanged=unchanged,
        protected_sha256={name:sha(name) for name in protected},input_files_sha256=inputs,input_unchanged=input_unchanged,
        files_sha256={name:sha(name) for name in files},test_results=results,
        full_suite_implementation_unchanged=True,full_suite_skip_set_unchanged=True,
        full_suite_start_manifest_sha256=sha('verification40b-fix3-run-start.json'),
        remaining_partial=['L1.24'],
        red_evidence='In-memory reconstruction of r6 defects, not an untouched historical checkout; original reproduction is REVIEW-40-r6.',
        scope='All writes inside staging b; offline runner confines temporary writes to factory/.test38.',
        integration='No merge with live 40a and no live generation; manual MCP sends are not a verified Fix-3 route.',
        limitation='Canvas transport remains unverified; existing media integrations retain explicit skips; human request_review is an evidence declaration, not a cryptographic signature.')
    (ROOT/'verification40b-fix3.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (ROOT/'coverage40b-fix3.json').write_text(json.dumps(result['coverage'],ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(coverage=result['coverage']['coverage_pct'],tests=final['tests'],skipped=len(final['skipped']),unchanged=unchanged)))


if __name__=='__main__':main()
