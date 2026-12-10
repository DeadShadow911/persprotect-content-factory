"""Wave 48 (19.10.2026): Max's decisions «разрешаю» — closed surfaces opened (L5.3, L5.4, L5.7), 2:3 and 16:9 (L5.20, L7.13), «just» in
verbatim quiz strings (L7.3, L7.5), a handwriting font the OCR can read (L7.21). AST-checked evidence bound to the new tests."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / 'presets/lessons.json'
T45 = 'factory.tests.test_brief45.Brief45.'
T47 = 'factory.tests.test_brief47.Brief47.'
LIVE = 'factory.tests.test_brief47.LiveRender.'
SURF = T45 + 'test_needs_max_decision_surfaces_are_refused_until_decided'
RAT5 = T45 + 'test_ratios_2x3_and_16x9_by_renderer'
SUBS = T47 + 'test_interview_one_question_adapted_options_and_final_single_prompt'
RAT7 = T47 + 'test_editorial_2x3_and_banner_16x9_placements'
HAND = LIVE + 'test_live_render_of_all_five_styles'
DECIDED = 'Max 19.10.2026: «разрешаю»'


def ev(test, function, assertion, observes, requirement):
    return dict(test=test, function=function, assertion=assertion, observes=observes, requirement=requirement)


OPEN = ev(SURF, 'surfaces.plan', "self.assertEqual(self.plan3(surfaces=[sid])['items'][0]['surface_id'], sid)", "self.plan3(surfaces=[sid])['items'][0]['surface_id']",
          'поверхность открыта датированным решением Max и планируется')
GATE = ev(SURF, 'surfaces.usable', "self.assertFalse(S.usable(undecided, S.get(sid, planning=False)))", "S.usable(undecided, S.get(sid, planning=False))",
          'без датированного решения Max поверхность по-прежнему закрыта (политика в коде)')
ROWS = {
    'L5.3': (dict(commands=['surface plan --hook H001 --surfaces system_dialog'], functions=['surfaces.plan', 'surfaces.usable'], tests=[SURF]), [OPEN, GATE],
             'Все пять интерфейсов урока: заметки, пост, диалог/SMS, системное окно и push (последние два открыты решением Max 19.10.2026, риск модерации Meta принят им).'),
    'L5.4': (dict(commands=['surface plan --hook H001 --surfaces store_receipt'], functions=['surfaces.plan', 'surfaces.usable'], tests=[SURF]), [OPEN, GATE],
             'Все семь бытовых носителей, включая чек (решение Max 19.10.2026; на чеке только хук, промпт запрещает любые другие буквы и цифры).'),
    'L5.7': (dict(commands=['surface plan --hook H001 --surfaces back_skin'], functions=['surfaces.plan', 'surfaces.usable'], tests=[SURF]), [OPEN, GATE],
             'Ладони, предплечье, одежда, спина, живот, ноги и лицо (тело открыто решением Max 19.10.2026; несовместимость с no_face по-прежнему отказ).'),
    'L5.20': (dict(commands=['surface plan --hook H001 --surfaces fridge_sticky --ratio 2:3', 'surface plan --hook H001 --surfaces fridge_sticky --ratio 16:9 --model nano_banana_2'],
                   functions=['surfaces.plan'], tests=[RAT5]),
              [ev(RAT5, 'surfaces.plan', "self.assertEqual(wide['items'][0]['ratio'], '16:9')", "wide['items'][0]['ratio']", '16:9 планируется там, где генератор рисует его точно (Nano Banana 2)')],
              '1:1, 4:5, 9:16 и (решение Max 19.10.2026) 2:3 и 16:9; ChatGPT не шире 3:2 — для 16:9 честный отказ с указанием Nano Banana 2; оверлей — базовые три.'),
    'L7.3': (dict(commands=['diagnostic interview --file answers.json'], functions=['diagnostics.interview'], tests=[SUBS]),
             [ev(SUBS, 'diagnostics.interview', "self.assertEqual(sub['unavailable'], [])", "sub['unavailable']", 'на шаге подниши недоступных вариантов больше нет')],
             'Варианты адаптируются к прошлым ответам и не повторяются, исчерпание названо; «just» в строках квиза разрешён Max 19.10.2026 — '
             'шаг подниши теперь даёт 5+1. Ровно пять не везде: язык — один исполнимый (испанский не согласован), площадок у стиля 2–4 (по таблице урока '
             'и проверке рендера); варианты сверх исполнимых завод не выдумывает.'),
    'L7.5': (dict(commands=['diagnostic interview --file answers.json'], functions=['diagnostics.interview'], tests=[SUBS]),
             [ev(SUBS, 'diagnostics.interview', "self.assertEqual([o['value'] for o in more['options']], ['leaks'])", "[o['value'] for o in more['options']]",
                 'доступны все шесть поднишей PersProtect (шестая — на следующей странице)')],
             'Ниша — PersProtect, все шесть поднишей доступны (решение Max 19.10.2026 о слове «just» в строках квиза).'),
    'L7.13': (dict(commands=['diagnostic plan --file spec.json'], functions=['diagnostics.item_for'], tests=[RAT7]),
              [ev(RAT7, 'diagnostics.item_for', "self.assertEqual(tall['ratio'], '2:3')", "tall['ratio']", 'инфографика 2:3 доступна'),
               ev(RAT7, 'diagnostics.item_for', "self.assertEqual(D.item_for(self.p, wide, 'generated', 'nano_banana_2')['ratio'], '16:9')",
                  "D.item_for(self.p, wide, 'generated', 'nano_banana_2')['ratio']", 'баннер 16:9 — локально или Nano Banana 2')],
              '1:1, 4:5, 9:16 и (решение Max 19.10.2026) 2:3 и 16:9 (16:9 — таблица-план; ChatGPT для 16:9 — отказ); точная пропорция в итоге. '
              'Пяти комбинаций площадка × пропорция у одного стиля нет (2–4: остальные не собираются, проверено рендером); 3:4/4:3/21:9 Max не добавлял.'),
    'L7.21': (dict(commands=['diagnostic render --batch out/AIF-20261019-001'], functions=['diagnostic_render.render_batch'], tests=[HAND]),
              [ev(HAND, 'diagnostic_render.render_batch', "self.assertEqual(rows['handwritten_table']['text']['status'], 'PASS')",
                  "rows['handwritten_table']['text']['status']", 'рукописная таблица проходит текстовый QA (Delius, OFL)')],
              'Рукописная таблица набрана Delius (OFL, скачан с разрешения Max 19.10.2026): из 16 проверенных рукописных шрифтов Windows OCR читает только Delius и Itim.'),
}


PARTIAL = {'L7.3', 'L7.13'}       # critic 48-r1: «ровно пять» is not met on every step; nothing is invented to fill it


def main():
    data = json.loads(REGISTRY.read_text(encoding='utf-8'))
    by = {r['id']: r for r in data['items']}
    for iid, (impl, evidence, decision) in ROWS.items():
        old = by[iid]['implementation']
        by[iid].update(status='partial' if iid in PARTIAL else 'implemented', evidence=evidence, decision=decision,
                       implementation=dict(old, commands=impl['commands'], functions=impl['functions'], tests=impl['tests']))
    REGISTRY.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print('updated', len(ROWS))


if __name__ == '__main__':
    main()
