"""Run affected offline regressions with MiniDossier and minimal context sections.

This staging copy omits the historical dossier snapshot. The selected regressions
exercise compilers/transport, not the real dossier's content. No production file
is replaced and no live research/source test is silently run against the mini.
The original run38 network/process/write guards and ffmpeg marks remain active.
"""
import os
from pathlib import Path
import runpy
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT.parent), str(ROOT), str(ROOT/'tests')]
sys.dont_write_bytecode = True
from factory.tests.test_dossier_index import MINI

scratch = ROOT/'.test51'
scratch.mkdir(exist_ok=True)
fixture = scratch/'mini-dossier-fixture.md'
context_sections = '''
## 1. Synthetic test context
No real product evidence; this fixture only supplies parser fields to transport tests.

## 4. Synthetic test journey
**Triggers ("last straw"):**
- Test trigger.
**First action:** Test action.
**How they compare:** Test comparison.
**Enough proof:** Test proof.
**Decision moment:** Test decision.
**Last-minute drop-off:** Test friction.

## 8. Synthetic test objections
No advertising copy supplied.

## 10. Synthetic test triggers
Transport regression fixture only.

'''
original_person = re.search(r'### Persona 1.*?(?=## 11\.)', MINI, re.S)[0]
transformation = '\n**Transformation map — synthetic test fixture**\n| Dimension | Before | After |\n|---|---|---|\n' + ''.join(
    f'| {dimension} | Synthetic test before | Synthetic test after |\n'
    for dimension in ('What they do', 'How they feel', 'What they say', 'Their day'))
person = original_person + transformation + '\n'
people = ''.join(person.replace('Persona 1', f'Persona {n}').replace('— P1', f'— P{n}') for n in range(2, 5))
chains = ''.join(f'- **Feature: Test phone request {n}**\n'
                 '  → "Test step one" → "Test step two" → "Test step three"\n'
                 '  **Emotional payoff: Test reasoning only**\n' for n in range(6))
context_sections = context_sections.replace('No real product evidence; this fixture only supplies parser fields to transport tests.', chains)
text = MINI.replace(original_person, person).replace('## 11. Marketing angles', people+context_sections+'## 11. Marketing angles')
text = text.replace('- A phone face-down at dawn.', '- A phone face-down at dawn.\n'*9)
fixture.write_text(text, encoding='utf-8')
os.environ['FACTORY_DOSSIER'] = str(fixture)
MODULES = [
    'factory.tests.test_brief51_edit', 'factory.tests.test_brief51_fix2', 'factory.tests.test_brief51_edit_live',
    'factory.tests.test_export', 'factory.tests.test_outputs', 'factory.tests.test_vif_edit',
    'factory.tests.test_brief38', 'factory.tests.test_fix38', 'factory.tests.test_fix38_r2',
    'factory.tests.test_brief51_ugc', 'factory.tests.test_docs', 'factory.tests.test_hermes_manual',
    'factory.tests.test_brief51_ugc_b', 'factory.tests.test_lessons51_guard',
    'factory.tests.test_brief49_kling', 'factory.tests.test_brief47_l6', 'factory.tests.test_brief50_voice_video',
    'factory.tests.test_lessons_video', 'factory.tests.test_lessons_safety', 'factory.tests.test_lessons_coverage',
    'factory.tests.test_fix40b_r6', 'factory.tests.test_fix40b_r7', 'factory.tests.test_fix40b_r8',
    'factory.tests.test_fix40b_r9', 'factory.tests.test_fix39_evidence',
    'factory.tests.test_chatgpt_exec', 'factory.tests.test_copy_policy', 'factory.tests.test_brief47_hyp',
    'factory.tests.test_imagecheck', 'factory.tests.test_imagecheck_plte', 'factory.tests.test_textcheck',
    'factory.tests.test_lint', 'factory.tests.test_static_formats41',
]
if any(m not in MODULES and not any(m.startswith(x+'.') for x in MODULES) for m in sys.argv[2:]):
    raise ValueError('runner is restricted to the declared fixture-independent affected regressions')
sys.argv = [str(ROOT/'tests/run38.py'), sys.argv[1] if len(sys.argv)>1 else 'l8a-green', *(sys.argv[2:] or MODULES)]
runpy.run_path(str(ROOT/'tests/run38.py'), run_name='__main__')
