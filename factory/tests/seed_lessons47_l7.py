"""Wave 47, iteration 4: lesson 7 statuses after the Codex critic (r2) with AST-checked evidence. Idempotent: rewrites L7 rows.

A row the lesson asks for but the factory covers only in part stays `partial` with its reason: fewer than five real options while
three sub-niches wait for Max's decision on quiz filler words; placements outside the static inventory; no calendar in the plan grid;
handwriting the OCR cannot confirm; the lesson's example images not fetched. L7.25 has no route yet.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / 'presets/lessons.json'
T = 'factory.tests.test_brief47.Brief47.'
L = 'factory.tests.test_brief47.LiveRender.'
SCENARIO = 'diagnostic interview → diagnostic plan → diagnostic render (local, 0 кр.) → album → verdict → export | review Max → gen'
QUIZ = T + 'test_quiz_bundle_parses_spreads_variants_placeholders_and_intros'
PIN = T + 'test_live_snapshot_is_the_parse_of_the_saved_bundle_and_is_pinned'
INTERVIEW = T + 'test_interview_one_question_adapted_options_and_final_single_prompt'
ANSWERS = T + 'test_answers_select_combine_modify_custom_skip_and_clarify'
ADAPT = T + 'test_options_adapt_to_every_previous_answer'
SETS = T + 'test_parameter_sets_are_whole_quiz_questions_never_nested_and_open_with_the_first_screen'
CTA = T + 'test_cta_is_a_bank_cta_or_a_check_button_of_the_chosen_funnel'
PROMPT = T + 'test_prompt_carries_every_selected_element_and_nothing_else'
LANG = T + 'test_language_placement_and_constraints_are_enforced'
GATE = T + 'test_final_gate_catches_tampering_and_generated_items_need_max_review'
PLATES = T + 'test_plates_are_registry_art_paper_only_for_a_sheet_and_the_persona_own_photo'
RENDER = T + 'test_local_render_pass_unverified_fail_and_human_text_confirmation'
STYLE = T + 'test_palettes_and_constraints_reach_the_render'
LIVE = L + 'test_live_render_of_all_five_styles'
JUST = ('три подниши (брокеры, кража личности, утечки) ждут решения Max: их первый экран квиза содержит «Just checking how exposed I am», '
        'а слово «just» запрещено линтером досье (presets/diagnostics.json → max_decisions_pending, quiz_lint_exempt_words)')
PLAN = 'diagnostic plan --file spec.json'
RENDERC = 'diagnostic render --batch out/AIF-20261019-001'
INTER = 'diagnostic interview'


def ev(test, function, assertion, observes, requirement):
    return dict(test=test, function=function, assertion=assertion, observes=observes, requirement=requirement)


LIVE_EV = ev(LIVE, 'diagnostic_render.render_batch',
             "self.assertEqual((row['layout']['status'], row['contrast']['status'], row['plate']['status']), ('PASS', 'PASS', 'PASS'), style)",
             "row['layout']['status']", 'живой Chromium: каждый из пяти стилей проходит раскладку, контраст и подложку на настоящем PNG')
RENDER_EV = ev(RENDER, 'diagnostic_render.render_batch', "self.assertEqual(qa['status'], 'PASS')", "qa['status']",
               'проверки локального рендера: техника, раскладка, контраст, подложка, текст по кадру и по вырезкам')
DOCS = ev(STYLE, 'diagnostic_render.html_document', 'self.assertEqual(len(set(docs.values())), 5)', 'docs', 'пять стилей урока — пять разных документов')
ROWS = {
    'L7.1': ([INTER, 'diagnostic quiz'], ['presets/quiz_snapshot.json', 'presets/diagnostics.json'], [SETS, PIN], ['diagnostics.parameter_sets', 'diagnostic_quiz.snapshot'],
             [ev(SETS, 'diagnostics.parameter_sets', "self.assertEqual(s['rows'][0]['id'], Q.first_screen(s['funnel'])['id'])", "s['rows'][0]['id']",
                 'первая строка превью — первый экран воронки без интро, показанный целиком'),
              ev(PIN, 'diagnostic_quiz.snapshot', "self.assertEqual(Q.content_digest(live), Q.REVIEWED)", 'live',
                 'снимок квиза — разбор сохранённого бандла, содержимое закреплено хешем в коде')], 'implemented', True),
    'L7.2': ([INTER], ['presets/diagnostics.json'], [INTERVIEW], ['diagnostics.interview'],
             [ev(INTERVIEW, 'diagnostics.interview', "self.assertEqual((first['key'], first['options']), ('niche', []))", "(first['key'], first['options'])",
                 'один вопрос, без примеров до первого ответа; финала до конца нет')], 'implemented', True),
    'L7.3': ([INTER], ['presets/diagnostics.json'], [INTERVIEW], ['diagnostics.interview'],
             [ev(INTERVIEW, 'diagnostics.interview', "self.assertEqual(more['options'], [])", "more['options']",
                 'новые варианты не повторяют показанные; при исчерпании — пустой список и причина, а не добивка')], 'partial', True,
             'Варианты адаптируются к прошлым ответам и не повторяются, исчерпание названо; ровно пять не всегда: ' + JUST
             + '; у воронок с короткими квизами наборов параметров меньше; языков и площадок в инвентаре меньше пяти.'),
    'L7.4': ([INTER], ['presets/diagnostics.json'], [ANSWERS], ['diagnostics.interview'],
             [ev(ANSWERS, 'diagnostics.interview', "self.assertIn('spam-b:q1,q3,q5', modified['ack'])", "modified['ack']",
                 'изменённый ответ принят; комбинация двух персон — уточнение, свой текст — допущение')], 'implemented', True),
    'L7.5': ([INTER], ['presets/diagnostics.json'], [INTERVIEW, ANSWERS], ['diagnostics.interview'],
             [ev(INTERVIEW, 'diagnostics.interview', "self.assertEqual([o['value'] for o in sub['options']], ['spam_calls', 'scammers', 'fake_sites'])",
                 "sub['options']", 'после ниши — доступные подниши PersProtect, недоступные с причиной')], 'partial', True,
             'Ниша — только PersProtect; доступно 3 подниши из 6, ' + JUST + '.'),
    'L7.6': ([INTER], ['presets/diagnostics.json'], [ADAPT, PLATES], ['diagnostics.candidates'],
             [ev(ADAPT, 'diagnostics.candidates', 'self.assertNotEqual(spam[:5], scam[:5])', 'spam', 'сегменты зависят от подниши; фото — только своей персоны')], 'implemented', True),
    'L7.7': ([INTER], ['presets/hooks.json'], [ADAPT], ['diagnostics.candidates'],
             [ev(ADAPT, 'diagnostics.candidates', 'self.assertNotEqual(a[:5], b[:5])', 'a', 'заголовок — хук банка угла подниши для выбранной персоны')], 'implemented', True),
    'L7.8': ([INTER], ['presets/quiz_snapshot.json'], [SETS, QUIZ], ['diagnostics.parameter_sets', 'diagnostic_quiz.parse'],
             [ev(SETS, 'diagnostics.parameter_sets', "self.assertTrue(3 <= len(s['rows']) <= 7)", "s['rows']", '3–7 вопросов квиза, каждый целиком'),
              ev(QUIZ, 'diagnostic_quiz.parse', "self.assertEqual(a['questions'][1]['options'], ['None', 'A few', '10+'])", "a['questions'][1]['options']",
                 'варианты-подстановки не смешиваются с вариантами ответа')], 'implemented', True),
    'L7.9': ([INTER], ['presets/diagnostics.json'], [CTA], ['diagnostics.cta_pool'],
             [ev(CTA, 'diagnostics.cta_pool', "self.assertNotIn('Continue to my plan', [r['value'] for r in pool])", 'pool',
                 'CTA — строка банка или кнопка проверки этой воронки')], 'implemented', True),
    'L7.10': ([INTER], ['presets/diagnostics.json'], [PROMPT, STYLE], ['diagnostics.render'],
              [ev(PROMPT, 'diagnostics.render', 'self.assertIn(st[field], prompt)', 'prompt', 'восемь свойств стиля доходят до промпта')], 'implemented', True),
    'L7.11': ([INTER], ['presets/diagnostics.json'], [PROMPT, LANG], ['diagnostics.render'],
              [ev(PROMPT, 'diagnostics.render', "self.assertIn('no scores, no percentages', prompt)", 'prompt',
                  'ограничения доходят до промпта; конфликтующие отклоняются; контраст меряется на рендере')], 'implemented', True),
    'L7.12': ([INTER], ['presets/diagnostics.json'], [LANG], ['diagnostics.interview'],
              [ev(LANG, 'diagnostics.interview', "self.assertEqual(res['key'], 'language')", "res['key']",
                  'недоступный язык уточняется; видимый текст — на языке квиза (английский)')], 'implemented', True),
    'L7.13': ([INTER], ['presets/diagnostics.json'], [LANG], ['diagnostics.snapshot_for'],
              [ev(LANG, 'diagnostics.snapshot_for', "self.assertEqual(s['ratio'], '9:16')", "s['ratio']", 'выбранная площадка задаёт точную пропорцию')], 'partial', False,
              '1:1, 4:5 и 9:16 работают по таблице урока; 2:3/3:4/4:3 и 16:9/21:9 вне инвентаря Meta завода — только решением Max (как L5.20).'),
    'L7.14': ([INTER, PLAN], ['presets/diagnostics.json'], [INTERVIEW, GATE], ['diagnostics.interview'],
              [ev(INTERVIEW, 'diagnostics.interview', "self.assertEqual(done['prompt'].count('\\n'), 0)", "done['prompt']",
                  'итог — один английский промпт; генеративная позиция проходит общий шлюз')], 'implemented', True),
    'L7.15': ([PLAN, RENDERC], ['presets/diagnostics.json'], [PROMPT, LIVE], ['diagnostics.render', 'diagnostic_render.render_batch'],
              [ev(PROMPT, 'diagnostics.render', "self.assertIn('Reading order and hierarchy', prompt)", 'prompt', 'иерархия и порядок чтения в промпте'), LIVE_EV],
              'implemented', True),
    'L7.16': ([RENDERC], ['presets/diagnostics.json'], [STYLE], ['diagnostic_render.html_document'],
              [ev(STYLE, 'diagnostic_render.html_document', "self.assertIn('class=\"opt\" data-text=\"Sometimes\"', docs['selector_matrix'])", "docs['selector_matrix']",
                  'каждый вариант ответа — отдельный элемент интерфейса')], 'implemented', True),
    'L7.17': ([PLAN, RENDERC], ['presets/diagnostics.json'], [PROMPT, RENDER], ['diagnostics.render', 'diagnostic_render.render_batch'],
              [ev(PROMPT, 'diagnostics.render', "self.assertEqual(sorted(set(quoted)), sorted(copy_strings(s['copy'])))", 'quoted', 'все видимые фразы в кавычках и только они'),
               RENDER_EV], 'implemented', True),
    'L7.18': ([PLAN], ['presets/diagnostics.json'], [GATE], ['diagnostics.flags'],
              [ev(GATE, 'diagnostics.flags', 'self.assertTrue(D.flags(self.p, bad))', 'D.flags(self.p, bad)', 'подмены и приписки ловятся финальным шлюзом')], 'implemented', True),
    'L7.19': ([RENDERC], ['presets/diagnostics.json'], [STYLE, LIVE], ['diagnostic_render.html_document', 'diagnostic_render.render_batch'], [DOCS, LIVE_EV], 'partial', True,
              'Таблица-план: Excel-сетка вопросов с полями и полосой CTA работает; календарной сетки дней нет — у PersProtect нет согласованного содержания плана, выдумывать его завод не будет.'),
    'L7.20': ([RENDERC], ['presets/diagnostics.json'], [STYLE, LIVE], ['diagnostic_render.html_document', 'diagnostic_render.render_batch'],
              [ev(STYLE, 'diagnostic_render.html_document', "self.assertIn('<table class=\"matrix\">', docs['selector_matrix'])", "docs['selector_matrix']",
                  'селекторы + пустая матрица выбора (ответы двух вопросов квиза) + кнопка'), LIVE_EV], 'implemented', True),
    'L7.21': ([RENDERC], ['presets/diagnostics.json'], [STYLE, LIVE], ['diagnostic_render.html_document', 'diagnostic_render.render_batch'], [DOCS, LIVE_EV], 'partial', True,
              'Рукописная таблица рисуется и проходит раскладку и контраст, но Windows OCR не читает Patrick Hand («texts» → «fexfs»): текст получает FAIL и не экспортируется. Нужен другой лицензированный рукописный шрифт или решение Max о ручной сверке текста.'),
    'L7.22': ([RENDERC], ['assets/anim_art/registry.json'], [PLATES, LIVE], ['diagnostics.snapshot_for', 'diagnostic_render.render_batch'],
              [ev(PLATES, 'diagnostics.snapshot_for', "self.assertIn('woman_55', photo['diagnostic']['plate']['art_id'])", "photo['diagnostic']['plate']['art_id']",
                  'фото-стиль берёт одобренное фото именно этой персоны'), LIVE_EV], 'implemented', True),
    'L7.23': ([RENDERC], ['assets/anim_art/registry.json'], [PLATES, STYLE, LIVE], ['diagnostics.snapshot_for', 'diagnostic_render.render_batch'],
              [ev(PLATES, 'diagnostics.snapshot_for', "self.assertTrue(any(k in sheet['diagnostic']['plate']['art_id'] for k in ('clipboard', 'booklet', 'poster', 'letter', 'notebook')))",
                  "sheet['diagnostic']['plate']['art_id']", 'лист — на бумажном носителе из реестра, CTA напечатан на нём же'), LIVE_EV], 'implemented', True),
    'L7.24': (['diagnostic list'], ['presets/diagnostics.json'], [STYLE], ['diagnostic_render.html_document'], [DOCS], 'partial', False,
              'Пять примеров описаны глазами (urok-7/lesson.md) и стали пятью стилями; файлы картинок не скачивались — нужен «да» Max на загрузку со страницы Notion (критик r2 считает это missing).'),
}


def main():
    data = json.loads(REGISTRY.read_text(encoding='utf-8'))
    by = {r['id']: r for r in data['items']}
    for iid, spec in ROWS.items():
        commands, presets, tests, functions, evidence, status, default = spec[:7]
        row = by[iid]
        row.update(status=status, default_in_mass=default, implementation=dict(commands=commands, presets=presets, tests=tests, functions=functions),
                   evidence=evidence, default_scenario=SCENARIO)
        if len(spec) > 7:
            row['decision'] = spec[7]
        else:
            row.pop('decision', None)
    REGISTRY.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print('updated', len(ROWS))


if __name__ == '__main__':
    main()
