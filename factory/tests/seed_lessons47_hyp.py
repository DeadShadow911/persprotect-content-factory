"""Wave 47, iteration 5: L6.11 and L7.25 — the lesson's "why it works" as a testable hypothesis (plan + report), AST-checked evidence."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / 'presets/lessons.json'
T = 'factory.tests.test_brief47_hyp.Brief47Hypothesis.'
PLAN = T + 'test_plan_freezes_hook_angle_offer_and_uses_the_project_criterion'
REPORT = T + 'test_report_joins_ad_results_to_registered_lesson_files'
EXPORT = T + 'test_exports_register_lesson_files_for_the_report'


def ev(test, function, assertion, observes, requirement):
    return dict(test=test, function=function, assertion=assertion, observes=observes, requirement=requirement)


COMMON = dict(presets=['presets/criteria.json'], tests=[PLAN, REPORT, EXPORT], functions=['lesson_hypothesis.plan', 'lesson_hypothesis.report'])
ROWS = {
    'L7.25': (['lesson-hypothesis plan --lesson L7 --hook H088 --angle spam_calls --offer ab-spam', 'lesson-hypothesis report --lesson L7',
               'diagnostic export --batch out/AIF-20261019-001'],
              [ev(PLAN, 'lesson_hypothesis.plan', "self.assertEqual([r['format'] for r in plan['rows']], ['diagnostic_preview', 'character_text'])", "plan['rows']",
                  'превью диагностики против контрольного формата при тех же хуке, угле и оффере, правило — критерий проекта'),
               ev(REPORT, 'lesson_hypothesis.report', "self.assertEqual(report['lesson_format']['verdict'], 'meets the winner criterion')", "report['lesson_format']['verdict']",
                  'результаты рекламы связаны с зарегистрированными файлами формата; без данных вывода нет')]),
    'L6.11': (['lesson-hypothesis plan --lesson L6 --hook H075 --angle spam_calls --offer ab-spam', 'lesson-hypothesis report --lesson L6',
               'vif.py emotion-hook export --file card.json --video final.mp4'],
              [ev(PLAN, 'lesson_hypothesis.plan', "self.assertEqual([r['format'] for r in video['rows']], ['emotion_hook', 'ugc_talking_presenter'])", "video['rows']",
                  'эмоциональный хук против контрольного UGC при тех же хуке, угле и оффере'),
               ev(REPORT, 'lesson_hypothesis.report', "self.assertEqual(l6['status'], 'awaiting_results')", "l6['status']",
                  'без контрольной группы сравнение не заявляется')]),
}


DECISION = {
    'L7.25': 'План (хук/угол/оффер заморожены, контроль), отчёт по зарегистрированным файлам с CTR/CPC/CPL/CPA и сопоставимостью окон, черновик '
             'решения для advance работают; заявленная метрика урока — старты квиза и доверие — в данных learn по объявлению не приходит '
             '(not_measured), поэтому гипотеза «почему работает» проверяется только по клику, лиду и покупке. Partial, пока нет стартов квиза по объявлению.',
    'L6.11': 'План, отчёт (реестры state и state-vif, CTR/CPC/CPL/CPA, окна показа) и черновик решения работают; заявленная метрика урока — '
             'удержание 3 с / досмотр — в снимке learn нет (просмотры видео не выгружаются), гипотеза проверяется по клику, лиду и покупке. '
             'Partial, пока нет просмотров видео по объявлению.',
}


def main():
    data = json.loads(REGISTRY.read_text(encoding='utf-8'))
    by = {r['id']: r for r in data['items']}
    for iid, (commands, evidence) in ROWS.items():
        by[iid].update(status='partial', default_in_mass=False, evidence=evidence,
                       implementation=dict(commands=commands, **COMMON),
                       default_scenario='lesson-hypothesis plan → запуск по решению Max → learn fetch → lesson-hypothesis report → lesson-workflow advance (решение Max)',
                       decision=DECISION[iid])
    REGISTRY.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print('updated', len(ROWS))


if __name__ == '__main__':
    main()
