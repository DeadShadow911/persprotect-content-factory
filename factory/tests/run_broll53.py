"""Offline regression entry point; all scratch/logs are inside this staging tree."""
import json
import os
import re
from pathlib import Path
import socket
import sys
import tempfile
import time
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT.parent))
scratch=ROOT/'.tmp53'
scratch.mkdir(exist_ok=True)
tempfile.tempdir=str(scratch)
os.environ.update(TEMP=str(scratch),TMP=str(scratch),VIF_HF_CLI='__disabled__',FACTORY_CODEX_BIN='__disabled__',
                  PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8')


def forbidden_network(*args,**kwargs):
    raise AssertionError('BRIEF-53: no network allowed')


socket.socket.connect=forbidden_network
socket.create_connection=forbidden_network

MODULES=('test_broll','test_broll_gate','test_lessons53_guard','test_lessons52_guard','test_lessons51_guard',
         'test_docs','test_hermes_manual','test_lessons_coverage','test_lessons_physical','test_lessons_video',
         'test_lessons_safety','test_brief51_ugc','test_brief51_ugc_b','test_brief51_fix2','test_brief51_fix5',
         'test_copy_policy','test_chatgpt_exec','test_vif_ledger','test_wall_text','test_wall_text_fix1',
         'test_wall_text_fix2','test_wall_text_fix3','test_wall_text_fix4','test_brief49_kling',
         'test_fix40b_r7','test_fix40b_r8','test_fix40b_r9','test_fix40b_r10')


def main():
    from provider_request import file_sha
    protected=[ROOT/name for name in ('wall_text_render.py','wall_text_qa.py','wall_text_ocr.py','textcheck.py','ocr_windows.ps1',
                                      'presets/wall_text.json','REPORT-52-L10A.md')]
    protected+=list((ROOT/'tests').glob('test_wall_text*.py'))
    before={str(p.relative_to(ROOT)):file_sha(p) for p in protected}
    args=sys.argv[1:]
    label='offline'
    if args and args[0].startswith('--label='):
        label=args.pop(0).split('=',1)[1]
        if not re.fullmatch('[a-z0-9-]+',label):raise ValueError('invalid test log label')
    selected=args or MODULES
    suite=unittest.defaultTestLoader.loadTestsFromNames(['factory.tests.'+name for name in selected])
    folder=ROOT/'test53-results';folder.mkdir(exist_ok=True)
    start=time.monotonic()
    with (folder/(label+'-tests.log')).open('w',encoding='utf-8') as log:
        result=unittest.TextTestRunner(stream=log,verbosity=2).run(suite)
    after={str(p.relative_to(ROOT)):file_sha(p) for p in protected}
    summary=dict(tests=result.testsRun,failures=len(result.failures),errors=len(result.errors),skipped=len(result.skipped),
                 success=result.wasSuccessful() and before==after,seconds=round(time.monotonic()-start,2),modules=list(selected),
                 protected_unchanged=before==after,protected_sha256=after,
                 skipped_tests=[dict(test=str(test),reason=reason) for test,reason in result.skipped])
    (folder/(label+'-tests.json')).write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k not in ('modules','protected_sha256','skipped_tests')},ensure_ascii=False))
    if not result.wasSuccessful():
        print('\n'.join(text for _,text in result.failures+result.errors))
    return 0 if summary['success'] else 1


if __name__=='__main__':raise SystemExit(main())
