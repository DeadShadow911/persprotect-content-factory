"""Wave 47, iterations 7–8: L5.13, L5.14, L7.8 — — interview examples of surfaces adapt to the angle and persona (dossier situations ∩ context cues), AST-checked evidence."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / 'presets/lessons.json'
T = 'factory.tests.test_brief45.Brief45.'
ADAPT = T + 'test_surface_examples_adapt_to_the_angle_and_persona_with_the_reason'
STEPS = T + 'test_interview_eight_steps_memory_vague_answers_and_three_prompts'


def ev(test, function, assertion, observes, requirement):
    return dict(test=test, function=function, assertion=assertion, observes=observes, requirement=requirement)


def main():
    data = json.loads(REGISTRY.read_text(encoding='utf-8'))
    row = next(r for r in data['items'] if r['id'] == 'L5.13')
    row.update(status='implemented', default_in_mass=False,
               implementation=dict(commands=['surface interview --file answers.json'], presets=['presets/surfaces.json'], tests=[STEPS, ADAPT],
                                   functions=['surfaces.interview']),
               evidence=[ev(ADAPT, 'surfaces.interview', "self.assertIn('bills', guardian[0]['audience_fit'])", "guardian[0]['audience_fit']",
                            'примеры поверхностей шага 4 ранжируются по словам ситуаций персоны и угла из досье, у каждого — причина'),
                         ev(ADAPT, 'surfaces.interview', "self.assertEqual(len({e['tier'] for e in guardian}), 3)", "len({e['tier'] for e in guardian})",
                            'адаптация не ломает три тира урока')],
               decision='Шаги, память, 3–6 примеров и уточнения работают; примеры шага 4 адаптируются к углу и персоне: поверхности ранжируются по '
                        'совпадению своих и категорийных подсказок (surface_context_cues, categories.context_cues) со словами ситуаций досье, у '
                        'каждой — причина (fit_ru); это чтение уместности, а не обещание результата — результаты приходят из learn.')
    PSY = T + 'test_hook_psychology_specificity_bridge_and_loss_fit_are_read_and_gated'
    FIVE = T + 'test_hooks_cover_five_techniques_fill_shortages_and_pass_the_plan_gates'
    row = next(r for r in data['items'] if r['id'] == 'L5.14')
    row.update(status='implemented', default_in_mass=False,
               implementation=dict(commands=['surface hooks --angle spam_calls --persona woman_55'], presets=['presets/surfaces.json'], tests=[FIVE, PSY],
                                   functions=['surfaces.psychology', 'surfaces.plannable']),
               evidence=[ev(PSY, 'surfaces.psychology', "self.assertEqual(S.psychology(S.catalogue(), scare)['loss_fit'], 'not_the_angle_harm')",
                            "S.psychology(S.catalogue(), scare)['loss_fit']", 'loss aversion оценивается: уместна, только если названа реальная потеря угла'),
                         ev(PSY, 'surfaces.plannable', "self.assertFalse(S.plannable(self.p, scare))", "S.plannable(self.p, scare)",
                            'неуместная loss aversion отклоняется воротами плана, как стыд'),
                         ev(PSY, 'surfaces.psychology', "self.assertEqual(S.psychology(S.catalogue(), bank[hid])['bridge_in_hook'], [], hid)",
                            "S.psychology(S.catalogue(), bank[hid])['bridge_in_hook']", 'отрицание и собственное безуспешное действие зрителя — не мост (проверенная разметка строк банка)')],
               decision='Пять техник — классификация строк банка; психология каждой строки читается детерминированно по маркерам каталога '
                        '(psychology_cues): конкретность — число или названные персональные данные, мост — действие продукта в хуке или CTA только по проверенной разметке строки (reviewed: bridge / pain / result / other; без разметки — unknown, отрицание — negated), '
                        'loss aversion — уместна, только если названа реальная потеря угла (иначе отказ плана), стыд/манипуляция/мат — блок; '
                        'внутри техники конкретные строки идут первыми. Текст не сочиняется и не переписывается.')
    print('updated L5.14')
    SETS = 'factory.tests.test_brief47.Brief47.test_five_parameter_sets_even_from_a_short_quiz'
    row = next(r for r in data['items'] if r['id'] == 'L7.8')
    if SETS not in row['implementation']['tests']:
        row['implementation']['tests'].append(SETS)
        row['evidence'].append(ev(SETS, 'diagnostics.parameter_sets', "self.assertGreaterEqual(len(offered), 5, niche)", 'len(offered)',
                                  'пять разных наборов параметров даже из короткого квиза (пары вопросов воронки, без вложенности)'))
    print('updated L7.8')
    REGISTRY.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print('updated L5.13')


if __name__ == '__main__':
    main()
